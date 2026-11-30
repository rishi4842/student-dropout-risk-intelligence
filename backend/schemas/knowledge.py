"""Pydantic schemas for RAG Knowledge Base and Policy Citations."""
import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DocumentChunkItem(BaseModel):
    id: int
    section_heading: str
    clause_number: Optional[str] = None
    content: str
    token_count: int


class DocumentVersionItem(BaseModel):
    id: int
    version_tag: str
    effective_date: str
    status: str
    created_at: datetime.datetime
    chunks_count: int


class DocumentItem(BaseModel):
    id: int
    title: str
    category: str
    owner_dept: str
    role_visibility: str
    is_synthetic: bool
    created_at: datetime.datetime
    versions: List[DocumentVersionItem]


class CreateDocumentRequest(BaseModel):
    title: str
    category: str
    owner_dept: Optional[str] = "Academic Affairs"
    role_visibility: Optional[str] = "all"
    version_tag: str = "v1.0"
    effective_date: str
    content: str
    status: Optional[str] = "published"


class CitationItem(BaseModel):
    chunk_id: int
    document_id: int
    document_title: str
    version_tag: str
    category: str
    section_heading: str
    clause_number: Optional[str] = None
    effective_date: str
    content: str
    relevance_score: float
    is_synthetic: bool


class SearchKnowledgeResponse(BaseModel):
    status: str
    query: Optional[str] = None
    count: int = 0
    message: Optional[str] = None
    citations: List[CitationItem] = []
