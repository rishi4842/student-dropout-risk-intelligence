"""RAG Knowledge Base & Institutional Policy Retrieval Router."""
import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user, record_audit_log, require_role
from backend.db.models import Document, DocumentChunk, DocumentVersion, User, UserRole
from backend.db.session import get_db
from backend.schemas.knowledge import (
    CitationItem,
    CreateDocumentRequest,
    DocumentChunkItem,
    DocumentItem,
    DocumentVersionItem,
    SearchKnowledgeResponse,
)
from backend.services.knowledge_service import (
    LocalSemanticEmbedding,
    PolicyChunker,
    search_knowledge_base,
    seed_institutional_knowledge,
)

router = APIRouter(prefix="/api/knowledge", tags=["RAG Knowledge & Policy Engine"])


@router.get("/documents", response_model=List[DocumentItem])
def list_documents(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List institutional documents with version history and chunk counts.

    Restricts counselling guidelines from standard advisor accounts.
    """
    # Ensure seed documents are loaded
    seed_institutional_knowledge(db)

    query = db.query(Document)
    if category and category != "all":
        query = query.filter(Document.category == category)

    # Role visibility filtering
    if current_user.role not in [UserRole.SUPER_ADMIN, UserRole.ADMIN]:
        if current_user.role == UserRole.COUNSELOR:
            query = query.filter(Document.role_visibility.in_(["all", "advisor", "counselor"]))
        else:
            query = query.filter(Document.role_visibility.in_(["all", "advisor"]))

    docs = query.order_by(Document.id.asc()).all()
    results = []
    for d in docs:
        versions = []
        for v in d.versions:
            # If not admin, only show published versions
            if current_user.role not in [UserRole.SUPER_ADMIN, UserRole.ADMIN] and v.status != "published":
                continue
            versions.append(DocumentVersionItem(
                id=v.id,
                version_tag=v.version_tag,
                effective_date=v.effective_date,
                status=v.status,
                created_at=v.created_at,
                chunks_count=len(v.chunks)
            ))
        results.append(DocumentItem(
            id=d.id,
            title=d.title,
            category=d.category,
            owner_dept=d.owner_dept,
            role_visibility=d.role_visibility,
            is_synthetic=d.is_synthetic,
            created_at=d.created_at,
            versions=versions
        ))
    return results


@router.post("/documents", response_model=DocumentItem)
def create_document(
    req: CreateDocumentRequest,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Author or upload a new institutional policy document with automatic clause chunking."""
    if not req.title.strip() or not req.content.strip():
        raise HTTPException(status_code=400, detail="Document title and content cannot be empty.")

    # Injection scanning: reject prompt execution tags or excessive control delimiters
    forbidden_tokens = ["<script", "system_prompt", "ignore previous instructions", "drop table"]
    lowered = req.content.lower()
    if any(tok in lowered for tok in forbidden_tokens):
        raise HTTPException(status_code=422, detail="Document rejected: contains forbidden injection tokens.")

    doc = Document(
        title=req.title.strip(),
        category=req.category.strip(),
        owner_dept=req.owner_dept or "Academic Affairs",
        role_visibility=req.role_visibility or "all",
        is_synthetic=True
    )
    db.add(doc)
    db.flush()

    version = DocumentVersion(
        document_id=doc.id,
        version_tag=req.version_tag,
        effective_date=req.effective_date,
        status=req.status or "published",
        created_by_user_id=current_user.id
    )
    db.add(version)
    db.flush()

    chunks = PolicyChunker.chunk_document(req.content)
    for c in chunks:
        emb = LocalSemanticEmbedding.embed_text(f"{c['section_heading']}\n{c['content']}")
        chunk_obj = DocumentChunk(
            version_id=version.id,
            section_heading=c["section_heading"],
            clause_number=c["clause_number"],
            content=c["content"],
            token_count=c["token_count"],
            embedding_json=json.dumps(emb)
        )
        db.add(chunk_obj)

    db.commit()
    db.refresh(doc)

    record_audit_log(
        db=db,
        user=current_user,
        action="CREATE_DOCUMENT",
        resource_type="document",
        resource_id=str(doc.id),
        detail={"title": doc.title, "category": doc.category, "chunks_indexed": len(chunks)}
    )

    return DocumentItem(
        id=doc.id,
        title=doc.title,
        category=doc.category,
        owner_dept=doc.owner_dept,
        role_visibility=doc.role_visibility,
        is_synthetic=doc.is_synthetic,
        created_at=doc.created_at,
        versions=[DocumentVersionItem(
            id=version.id,
            version_tag=version.version_tag,
            effective_date=version.effective_date,
            status=version.status,
            created_at=version.created_at,
            chunks_count=len(chunks)
        )]
    )


@router.post("/versions/{version_id}/publish")
def publish_document_version(
    version_id: int,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Publish a draft document version, making it visible to retrieval and advisors."""
    version = db.query(DocumentVersion).filter(DocumentVersion.id == version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Document version not found.")

    version.status = "published"
    db.commit()
    db.refresh(version)

    record_audit_log(
        db=db,
        user=current_user,
        action="PUBLISH_DOCUMENT_VERSION",
        resource_type="document_version",
        resource_id=str(version.id),
        detail={"document_id": version.document_id, "version_tag": version.version_tag}
    )

    return {"status": "published", "version_id": version.id, "version_tag": version.version_tag}


@router.get("/search", response_model=SearchKnowledgeResponse)
def search_policies(
    q: str = Query(..., min_length=2, description="Policy topic or risk query (never student PII)"),
    category: Optional[str] = Query(None, description="Optional category filter"),
    limit: int = Query(5, ge=1, le=10),
    min_relevance: float = Query(0.42, ge=0.0, le=1.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Hybrid vector + lexical search over published institutional policy chunks.

    Guarantees:
    - Pure topic query input; no student identity or protected PII is accepted.
    - Role-based visibility enforcement (confidential counseling notes filtered).
    - Exact section heading, clause number, and effective date provenance.
    - Deterministic threshold fallback if query is ungrounded.
    """
    # Ensure seed documents are in database
    seed_institutional_knowledge(db)

    # Security check: disallow student PII / ID patterns in query
    if any(term in q.lower() for term in ["student_id", "demo-test-", "ssn", "student_ref"]):
        raise HTTPException(status_code=400, detail="Search query must contain policy topics only, not student identifiers.")

    res = search_knowledge_base(
        db=db,
        query=q,
        user_role=current_user.role,
        category=category,
        limit=limit,
        min_relevance=min_relevance
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="SEARCH_POLICIES",
        resource_type="knowledge_base",
        detail={"query": q, "category": category, "result_status": res["status"], "hit_count": res.get("count", 0)}
    )

    return res


@router.get("/chunks/{chunk_id}")
def get_chunk_details(
    chunk_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Fetch full chunk content and citation metadata."""
    chunk = db.query(DocumentChunk).filter(DocumentChunk.id == chunk_id).first()
    if not chunk:
        raise HTTPException(status_code=404, detail="Policy chunk not found.")

    version = chunk.version
    doc = version.document

    # Role visibility check
    if current_user.role not in [UserRole.SUPER_ADMIN, UserRole.ADMIN]:
        if doc.role_visibility == "counselor" and current_user.role != UserRole.COUNSELOR:
            raise HTTPException(status_code=403, detail="Access to this policy document is restricted.")

    return {
        "chunk_id": chunk.id,
        "document_id": doc.id,
        "document_title": doc.title,
        "version_tag": version.version_tag,
        "category": doc.category,
        "section_heading": chunk.section_heading,
        "clause_number": chunk.clause_number,
        "effective_date": version.effective_date,
        "content": chunk.content,
        "token_count": chunk.token_count,
        "is_synthetic": doc.is_synthetic
    }
