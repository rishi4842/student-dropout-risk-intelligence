"""Controlled Multi-Step Agent Orchestrator & Action Plan Generator (Phase 9).

Architectural Invariants:
1. Fixed 8-Step Deterministic Sequence in Plain Code:
   Step 1: LOAD_STUDENT_CONTEXT (Enforces requesting advisor caseload permissions)
   Step 2: READ_LATEST_PREDICTION (Reads stored prediction; strictly NEVER rescores silently)
   Step 3: READ_SHAP_FACTORS (Filters protected attributes from feature attributions)
   Step 4: RETRIEVE_POLICIES (Hybrid semantic/lexical RAG retrieval over published regulations)
   Step 5: CHECK_ELIGIBILITY (Deterministic catalogue rule matching)
   Step 6: DRAFT_ACTION_PLAN (Drafts integrated action plan with grounded rationales)
   Step 7: SAVE_PENDING_PLAN (Persists ActionPlan strictly with status 'pending_review')
   Step 8: STOP_AND_NOTIFY (Completes run and halts at advisor human review gate)
2. Zero Autonomous Action:
   The agent holds NO write permission except creating a draft ActionPlan. It cannot approve
   interventions, send messages, change risk scores, or modify student records.
3. Immutable Step Audit:
   Every step is persisted in `agent_steps` and `agent_runs` with inputs and outputs.
"""
import datetime
import json
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.core.auth import record_audit_log, verify_student_access
from backend.db.models import (
    ActionPlan,
    AgentRun,
    AgentStep,
    Intervention,
    InterventionType,
    RiskPrediction,
    Student,
    User,
)
from backend.services.intervention_service import (
    get_intervention_catalogue,
    seed_default_intervention_types,
)
from backend.services.knowledge_service import search_knowledge_base
from src.domain import COURSE_MAP


class ControlledAgentOrchestrator:
    """Fixed 8-step decision support agent that drafts personalized Action Plans."""

    @staticmethod
    def prepare_action_plan(
        student_id: int,
        advisor: User,
        db: Session
    ) -> Dict[str, Any]:
        """Execute the fixed 8-step agent pipeline for a student."""
        # -------------------------------------------------------------
        # STEP 1: LOAD_STUDENT_CONTEXT (RBAC & Caseload Protection)
        # -------------------------------------------------------------
        student = verify_student_access(advisor, student_id, db)

        # Initialize run audit record
        run = AgentRun(
            student_id=student.id,
            advisor_user_id=advisor.id,
            status="running",
            total_steps=0,
            started_at=datetime.datetime.utcnow(),
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        try:
            course_title = COURSE_MAP.get(student.course_id, "Undergraduate Degree")
            sem1 = next((t for t in student.terms if t.semester == 1), None)
            fin = student.financials[0] if student.financials else None

            step1_out = {
                "student_ref": student.student_ref,
                "course": course_title,
                "enrolled_units": sem1.enrolled if sem1 else 6,
                "approved_units": sem1.approved if sem1 else 0,
                "grade_average": sem1.grade if sem1 else 0.0,
                "tuition_debtor": bool(fin and fin.debtor == 1),
                "scholarship_holder": bool(fin and fin.scholarship_holder == 1),
            }
            ControlledAgentOrchestrator._log_step(
                db, run.id, 1, "LOAD_STUDENT_CONTEXT",
                f"Loaded pseudonymous records for student ID {student.id} under advisor caseload.",
                json.dumps(step1_out)
            )

            # -------------------------------------------------------------
            # STEP 2: READ_LATEST_PREDICTION (Never rescore silently)
            # -------------------------------------------------------------
            latest_pred = (
                db.query(RiskPrediction)
                .filter(RiskPrediction.student_id == student.id)
                .order_by(RiskPrediction.id.desc())
                .first()
            )
            if not latest_pred:
                raise ValueError("No historical risk prediction found. Scoring must occur via authorized ML pipeline.")

            step2_out = {
                "prediction_id": latest_pred.id,
                "risk_score": round(latest_pred.risk * 100, 1),
                "risk_tier": latest_pred.tier,
                "model_version": latest_pred.model_version.version_tag if latest_pred.model_version else "v1.0-frozen",
                "computed_at": latest_pred.created_at.isoformat() if latest_pred.created_at else "",
            }
            ControlledAgentOrchestrator._log_step(
                db, run.id, 2, "READ_LATEST_PREDICTION",
                f"Retrieved immutable prediction #{latest_pred.id} (Risk: {step2_out['risk_score']}%, Tier: {step2_out['risk_tier']}).",
                json.dumps(step2_out)
            )

            # -------------------------------------------------------------
            # STEP 3: READ_SHAP_FACTORS (Protected Attribute Filter)
            # -------------------------------------------------------------
            top_risk_drivers = []
            protective_factors = []
            if latest_pred.explanation:
                try:
                    factors = json.loads(latest_pred.explanation.factors_json)
                    for f in factors:
                        feat = f.get("feature", "")
                        # Strict exclusion of protected attributes
                        if any(p.lower() in feat.lower() for p in ["gender", "marital", "nacionality", "international", "special needs"]):
                            continue
                        entry = {
                            "feature": feat,
                            "impact": f.get("impact_label", "Impact"),
                            "shap_value": round(f.get("shap_value", 0.0), 3),
                            "direction": f.get("direction", "increases_risk"),
                        }
                        if f.get("direction") == "increases_risk":
                            top_risk_drivers.append(entry)
                        else:
                            protective_factors.append(entry)
                except Exception:
                    pass

            step3_out = {
                "top_risk_drivers": top_risk_drivers[:4],
                "protective_factors": protective_factors[:2],
                "protected_attributes_excluded": True,
            }
            ControlledAgentOrchestrator._log_step(
                db, run.id, 3, "READ_SHAP_FACTORS",
                f"Parsed {len(top_risk_drivers)} risk drivers and {len(protective_factors)} protective factors. Protected attributes firewalled.",
                json.dumps(step3_out)
            )

            # -------------------------------------------------------------
            # STEP 4: RETRIEVE_POLICIES (Grounding via RAG Engine)
            # -------------------------------------------------------------
            search_query = (
                "tuition arrears debt payment plan emergency relief grant"
                if (fin and fin.debtor == 1)
                else "academic probation peer tutoring special exam season credits"
            )
            rag_res = search_knowledge_base(db, query=search_query, limit=3, min_relevance=0.40)
            citations = []
            for c in rag_res.get("citations", []):
                citations.append({
                    "chunk_id": c["chunk_id"],
                    "document": c["document_title"],
                    "section": c["section_heading"],
                    "clause": c.get("clause_number", "Article 1"),
                    "excerpt": c["content"][:200] + "...",
                })

            step4_out = {"retrieved_citations_count": len(citations), "citations": citations}
            ControlledAgentOrchestrator._log_step(
                db, run.id, 4, "RETRIEVE_POLICIES",
                f"Retrieved {len(citations)} published institutional policy clauses matching risk drivers.",
                json.dumps(step4_out)
            )

            # -------------------------------------------------------------
            # STEP 5: CHECK_ELIGIBILITY (Catalogue Rule Matching)
            # -------------------------------------------------------------
            seed_default_intervention_types(db)
            catalogue = get_intervention_catalogue(db)
            cat_map = {it.code: it for it in catalogue}

            eligible_interventions = []

            # Rule 1: Curricular units approved deficit
            approved_units = sem1.approved if sem1 else 0
            enrolled_units = sem1.enrolled if sem1 else 6
            if approved_units < enrolled_units * 0.5:
                if "TUTORING_PEER" in cat_map:
                    eligible_interventions.append({
                        "type": cat_map["TUTORING_PEER"],
                        "rule_matched": "Approved units below 50% enrollment threshold",
                        "priority": "high",
                    })
                if "ACADEMIC_SKILLS" in cat_map:
                    eligible_interventions.append({
                        "type": cat_map["ACADEMIC_SKILLS"],
                        "rule_matched": "First-year study methodology support",
                        "priority": "medium",
                    })

            # Rule 2: Tuition debt arrears
            if fin and fin.debtor == 1:
                if "EMERGENCY_GRANT" in cat_map:
                    eligible_interventions.append({
                        "type": cat_map["EMERGENCY_GRANT"],
                        "rule_matched": "Active tuition arrears trigger hardship grant review",
                        "priority": "high",
                    })
                if "INSTALLMENT_PLAN" in cat_map:
                    eligible_interventions.append({
                        "type": cat_map["INSTALLMENT_PLAN"],
                        "rule_matched": "Debt arrears eligible for 10-installment restructuring",
                        "priority": "high",
                    })

            # Rule 3: High attrition tier escalation
            if latest_pred.tier == "High":
                if "TUTORING_FACULTY" in cat_map:
                    eligible_interventions.append({
                        "type": cat_map["TUTORING_FACULTY"],
                        "rule_matched": "High risk tier warrants dedicated faculty remediation",
                        "priority": "medium",
                    })

            if not eligible_interventions and "TUTORING_PEER" in cat_map:
                eligible_interventions.append({
                    "type": cat_map["TUTORING_PEER"],
                    "rule_matched": "Baseline proactive academic reinforcement",
                    "priority": "medium",
                })

            step5_out = [
                {"code": ei["type"].code, "title": ei["type"].title, "rule": ei["rule_matched"]}
                for ei in eligible_interventions
            ]
            ControlledAgentOrchestrator._log_step(
                db, run.id, 5, "CHECK_ELIGIBILITY",
                f"Identified {len(eligible_interventions)} eligible intervention types from catalogue rules.",
                json.dumps(step5_out)
            )

            # -------------------------------------------------------------
            # STEP 6: DRAFT_ACTION_PLAN (Synthesize Structured Items)
            # -------------------------------------------------------------
            plan_items = []
            for idx, ei in enumerate(eligible_interventions[:3]):
                it = ei["type"]
                # Match policy citation
                cit = citations[idx % len(citations)] if citations else None
                policy_note = f"Grounding: [{cit['document']}], {cit['section']} ({cit['clause']})" if cit else "Grounding: Institutional Tutoring & Mentoring Regulations"

                plan_items.append({
                    "item_id": idx + 1,
                    "intervention_type_id": it.id,
                    "intervention_code": it.code,
                    "intervention_title": it.title,
                    "category": it.category,
                    "default_duration_weeks": it.default_duration_weeks,
                    "priority": ei["priority"],
                    "rationale": f"Proposed to address: {ei['rule_matched']}. Tailored for student {student.student_ref}.",
                    "policy_grounding": policy_note,
                    "status": "pending",  # pending human advisor review
                })

            plan_summary = (
                f"Automated Action Plan Draft synthesized for student {student.student_ref} "
                f"({course_title}, Risk: {step2_out['risk_score']}%, Tier: {step2_out['risk_tier']}). "
                f"Proposes {len(plan_items)} targeted intervention actions addressing observed curricular "
                f"and financial risk indicators in compliance with institutional regulations."
            )

            ControlledAgentOrchestrator._log_step(
                db, run.id, 6, "DRAFT_ACTION_PLAN",
                f"Drafted {len(plan_items)} structured action plan items with regulatory grounding.",
                json.dumps({"plan_items_count": len(plan_items), "summary": plan_summary})
            )

            # -------------------------------------------------------------
            # STEP 7: SAVE_PENDING_PLAN (Strictly 'pending_review' Status)
            # -------------------------------------------------------------
            action_plan = ActionPlan(
                student_id=student.id,
                agent_run_id=run.id,
                created_by_user_id=advisor.id,
                status="pending_review",  # Hard guarantee: agent cannot self-approve
                summary=plan_summary,
                items_json=json.dumps(plan_items),
                created_at=datetime.datetime.utcnow(),
            )
            db.add(action_plan)
            db.commit()
            db.refresh(action_plan)

            ControlledAgentOrchestrator._log_step(
                db, run.id, 7, "SAVE_PENDING_PLAN",
                f"Persisted ActionPlan #{action_plan.id} with status 'pending_review'.",
                json.dumps({"action_plan_id": action_plan.id, "status": "pending_review"})
            )

            # -------------------------------------------------------------
            # STEP 8: STOP_AND_NOTIFY (Halts at Advisor Review Gate)
            # -------------------------------------------------------------
            run.status = "completed"
            run.total_steps = 8
            run.completed_at = datetime.datetime.utcnow()
            db.commit()

            ControlledAgentOrchestrator._log_step(
                db, run.id, 8, "STOP_AND_NOTIFY",
                "Agent execution halted at human review gate. Action plan awaiting advisor review decision.",
                json.dumps({"status": "ready_for_advisor_review", "action_plan_id": action_plan.id})
            )

            record_audit_log(
                db=db,
                user=advisor,
                action="AGENT_PREPARE_ACTION_PLAN",
                resource_type="action_plan",
                resource_id=str(action_plan.id),
                detail={"run_id": run.id, "student_id": student.id, "items": len(plan_items)},
            )

            return {
                "run_id": run.id,
                "action_plan_id": action_plan.id,
                "status": "pending_review",
                "student_ref": student.student_ref,
                "summary": plan_summary,
                "items": plan_items,
                "total_steps": 8,
                "disclaimer": "AI-Generated Action Plan Draft — Mandatory Human Advisor Review Gate Required",
            }

        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.datetime.utcnow()
            db.commit()
            raise exc

    @staticmethod
    def _log_step(
        db: Session,
        run_id: int,
        step_number: int,
        step_name: str,
        input_summary: str,
        output_summary: str
    ) -> None:
        """Record an immutable step execution trace."""
        step = AgentStep(
            run_id=run_id,
            step_number=step_number,
            step_name=step_name,
            input_summary=input_summary[:500],
            output_summary=output_summary[:2000],
            status="completed",
        )
        db.add(step)
        db.commit()

    @staticmethod
    def review_action_plan(
        plan_id: int,
        decision: str,  # approved, partially_approved, rejected
        justification_note: str,
        item_decisions: List[Dict[str, Any]],
        reviewer: User,
        db: Session
    ) -> Dict[str, Any]:
        """Authorized human advisor review gate: approves, edits, or rejects action plan items.

        Approved items trigger creation of actual verified Intervention records in 'planned' state.
        """
        if len(justification_note.strip()) < 5:
            raise HTTPException(status_code=400, detail="Mandatory review justification note must be at least 5 characters.")

        plan = db.query(ActionPlan).filter(ActionPlan.id == plan_id).first()
        if not plan:
            raise HTTPException(status_code=404, detail=f"ActionPlan #{plan_id} not found.")

        # Verify reviewer caseload permissions
        verify_student_access(reviewer, plan.student_id, db)

        if plan.status != "pending_review":
            raise HTTPException(status_code=400, detail=f"ActionPlan #{plan_id} is already in '{plan.status}' state.")

        # Parse existing items
        try:
            items = json.loads(plan.items_json)
        except Exception:
            items = []

        decisions_map = {d.get("item_id"): d for d in item_decisions}

        created_interventions = []
        now = datetime.datetime.utcnow()

        for item in items:
            item_id = item.get("item_id")
            dec = decisions_map.get(item_id, {})
            item_status = dec.get("status", "approved" if decision == "approved" else "rejected")
            item["status"] = item_status
            item["review_note"] = dec.get("note", justification_note)

            # If item approved, create verified institutional intervention
            if item_status == "approved" and decision in ["approved", "partially_approved"]:
                inv = Intervention(
                    student_id=plan.student_id,
                    intervention_type_id=item["intervention_type_id"],
                    assigned_by_user_id=reviewer.id,
                    status="planned",
                    start_date=now,
                    notes=f"[ActionPlan #{plan.id}] {item.get('rationale')} (Advisor Note: {justification_note})",
                )
                db.add(inv)
                db.flush()
                created_interventions.append(inv.id)

        # Update action plan status
        plan.status = decision
        plan.reviewer_user_id = reviewer.id
        plan.reviewed_at = now
        plan.review_notes = justification_note
        plan.items_json = json.dumps(items)
        db.commit()

        record_audit_log(
            db=db,
            user=reviewer,
            action="REVIEW_ACTION_PLAN",
            resource_type="action_plan",
            resource_id=str(plan.id),
            detail={
                "decision": decision,
                "created_interventions_count": len(created_interventions),
                "interventions": created_interventions,
            },
        )

        return {
            "action_plan_id": plan.id,
            "status": plan.status,
            "reviewed_at": plan.reviewed_at.isoformat(),
            "reviewer_id": reviewer.id,
            "created_interventions_count": len(created_interventions),
            "created_interventions": created_interventions,
        }
