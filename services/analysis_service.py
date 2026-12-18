"""Orchestration service combining Incident DB, Hindsight Memory, and Groq AI Analysis."""

from __future__ import annotations

from typing import Any

from config import Config
from services import incident_service
from services.ai_service import AIService
from services.hindsight_service import HindsightService


class AnalysisService:
    """Coordinates Hindsight recall/reflect/retain with Groq incident analysis."""

    def __init__(
        self,
        config: Config,
        hindsight_service: HindsightService | None = None,
        ai_service: AIService | None = None,
    ) -> None:
        self.config = config
        self.hindsight = hindsight_service or HindsightService(config)
        self.ai = ai_service or AIService(config)

    def run_investigation(
        self,
        incident_pk: int,
        tenant_id: str,
        use_memory: bool = True,
    ) -> dict[str, Any]:
        """Execute incident investigation: Hindsight recall/reflect -> Groq analysis -> save."""
        incident = incident_service.get_incident(
            self.config.DATABASE_PATH, incident_pk, tenant_id
        )
        if not incident:
            raise ValueError("Incident not found for this tenant.")

        bank_id = self.hindsight.bank_id_for_tenant(tenant_id)
        recalled_memories: list[dict[str, Any]] = []
        hindsight_reflection = ""
        memory_warnings: list[str] = []

        if use_memory:
            recall_res = self.hindsight.recall_similar_incidents(tenant_id, incident)
            incident_service.log_memory_activity(
                db_path=self.config.DATABASE_PATH,
                tenant_id=tenant_id,
                operation="RECALL",
                bank_id=bank_id,
                status=recall_res["status"],
                summary=recall_res["summary"],
                incident_pk=incident["id"],
                incident_id=incident["incident_id"],
                details={
                    "recalled_count": len(recall_res["memories"]),
                    "error": recall_res.get("error"),
                },
            )
            if recall_res["ok"]:
                recalled_memories = recall_res["memories"]
            elif recall_res.get("error"):
                memory_warnings.append(recall_res["summary"])

            if recalled_memories:
                reflect_res = self.hindsight.reflect_on_history(tenant_id, incident)
                incident_service.log_memory_activity(
                    db_path=self.config.DATABASE_PATH,
                    tenant_id=tenant_id,
                    operation="REFLECT",
                    bank_id=bank_id,
                    status=reflect_res["status"],
                    summary=reflect_res["summary"],
                    incident_pk=incident["id"],
                    incident_id=incident["incident_id"],
                    details={
                        "based_on": reflect_res.get("based_on", []),
                        "error": reflect_res.get("error"),
                    },
                )
                if reflect_res["ok"]:
                    hindsight_reflection = reflect_res["text"]
                elif reflect_res.get("error"):
                    memory_warnings.append(reflect_res["summary"])

        ai_res = self.ai.analyze_incident(
            incident=incident,
            recalled_memories=recalled_memories if use_memory else [],
            hindsight_reflection=hindsight_reflection if use_memory else "",
        )
        if not ai_res["ok"] or not ai_res["analysis"]:
            return {
                "ok": False,
                "error": ai_res["error"],
                "warnings": memory_warnings,
                "analysis": None,
            }

        analysis_payload = dict(ai_res["analysis"])
        analysis_payload["analysis_mode"] = (
            "memory_augmented" if (use_memory and recalled_memories) else "initial_no_memory"
        )
        analysis_payload["recalled_memories"] = recalled_memories
        analysis_payload["hindsight_reflection"] = hindsight_reflection

        saved = incident_service.save_analysis(
            db_path=self.config.DATABASE_PATH,
            incident_pk=incident["id"],
            tenant_id=tenant_id,
            analysis_data=analysis_payload,
        )

        if incident["status"] == "Open":
            incident_service.update_incident_status(
                self.config.DATABASE_PATH, incident["id"], tenant_id, "Investigating"
            )

        return {
            "ok": True,
            "error": None,
            "warnings": memory_warnings,
            "analysis": saved,
        }

    def verify_and_retain_outcome(
        self,
        incident_pk: int,
        tenant_id: str,
        analysis_id: int | None,
        findings: str,
        root_cause: str,
        resolution_steps: str,
        outcome_status: str,
        recommendation_useful: int | None,
        root_cause_confirmed: int | None,
        resolution_successful: int | None,
        analyst_notes: str,
        retain_memory: bool = True,
    ) -> dict[str, Any]:
        """Save analyst feedback & outcome in SQLite, then retain into Hindsight."""
        updated_incident = incident_service.record_incident_outcome(
            db_path=self.config.DATABASE_PATH,
            incident_pk=incident_pk,
            tenant_id=tenant_id,
            findings=findings,
            root_cause=root_cause,
            resolution_steps=resolution_steps,
            outcome_status=outcome_status,
            new_status="Resolved",
        )

        feedback_preview = {
            "recommendation_useful": recommendation_useful,
            "root_cause_confirmed": root_cause_confirmed,
            "resolution_successful": resolution_successful,
            "analyst_notes": analyst_notes,
        }

        retain_result = {
            "ok": False,
            "status": "SKIPPED",
            "bank_id": self.hindsight.bank_id_for_tenant(tenant_id),
            "document_id": "",
            "summary": "Retain skipped by analyst option.",
            "error": None,
        }

        if retain_memory:
            retain_result = self.hindsight.retain_incident_experience(
                tenant_id=tenant_id,
                incident=updated_incident,
                feedback=feedback_preview,
            )
            incident_service.log_memory_activity(
                db_path=self.config.DATABASE_PATH,
                tenant_id=tenant_id,
                operation="RETAIN",
                bank_id=retain_result["bank_id"],
                status=retain_result["status"],
                summary=retain_result["summary"],
                incident_pk=updated_incident["id"],
                incident_id=updated_incident["incident_id"],
                details={
                    "document_id": retain_result.get("document_id", ""),
                    "items_count": retain_result.get("items_count"),
                    "operation_id": retain_result.get("operation_id"),
                    "error": retain_result.get("error"),
                },
            )

        saved_feedback = incident_service.save_feedback(
            db_path=self.config.DATABASE_PATH,
            incident_pk=updated_incident["id"],
            tenant_id=tenant_id,
            analysis_id=analysis_id,
            recommendation_useful=recommendation_useful,
            root_cause_confirmed=root_cause_confirmed,
            resolution_successful=resolution_successful,
            analyst_notes=analyst_notes,
            retained_to_hindsight=bool(retain_result.get("ok")),
            hindsight_document_id=retain_result.get("document_id", ""),
        )

        return {
            "incident": updated_incident,
            "feedback": saved_feedback,
            "retain_result": retain_result,
        }

    def answer_followup_question(
        self,
        incident_pk: int,
        tenant_id: str,
        question: str,
    ) -> dict[str, Any]:
        """Answer an analyst follow-up question using live Hindsight recall + Groq."""
        incident = incident_service.get_incident(
            self.config.DATABASE_PATH, incident_pk, tenant_id
        )
        if not incident:
            raise ValueError("Incident not found for this tenant.")

        analyses = incident_service.get_analyses_for_incident(
            self.config.DATABASE_PATH, incident_pk, tenant_id
        )
        latest_analysis = analyses[0] if analyses else None

        bank_id = self.hindsight.bank_id_for_tenant(tenant_id)
        recall_res = self.hindsight.recall_similar_incidents(
            tenant_id,
            {
                **incident,
                "observations": f"{incident.get('observations', '')}\nQuestion: {question}".strip(),
            },
        )
        incident_service.log_memory_activity(
            db_path=self.config.DATABASE_PATH,
            tenant_id=tenant_id,
            operation="RECALL",
            bank_id=bank_id,
            status=recall_res["status"],
            summary=f"Follow-up Q&A recall for {incident['incident_id']}: {recall_res['summary']}",
            incident_pk=incident["id"],
            incident_id=incident["incident_id"],
            details={"recalled_count": len(recall_res["memories"]), "question": question[:120]},
        )

        recalled_memories = recall_res["memories"] if recall_res["ok"] else []
        reflection_text = ""
        if recalled_memories:
            reflect_res = self.hindsight.reflect_on_history(tenant_id, incident)
            if reflect_res["ok"]:
                reflection_text = reflect_res["text"]

        ai_res = self.ai.answer_followup(
            incident=incident,
            question=question,
            recalled_memories=recalled_memories,
            hindsight_reflection=reflection_text,
            latest_analysis=latest_analysis,
        )
        return {
            **ai_res,
            "recalled_count": len(recalled_memories),
            "recalled_memories": recalled_memories,
            "memory_status": recall_res["status"],
        }
