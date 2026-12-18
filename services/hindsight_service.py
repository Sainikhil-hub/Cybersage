"""Genuine Hindsight memory integration (retain, recall, reflect) with tenant isolation."""

from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Callable, Iterator

from hindsight_client import Hindsight

from config import Config


def _sanitize_segment(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-").lower()
    return cleaned or "default"


class HindsightService:
    """Wrapper around the official `hindsight_client.Hindsight` SDK."""

    def __init__(
        self,
        config: Config,
        client_factory: Callable[[str, str | None, float], Any] | None = None,
    ) -> None:
        self.config = config
        self._client_factory = client_factory or (
            lambda base_url, api_key, timeout: Hindsight(
                base_url=base_url,
                api_key=api_key or None,
                timeout=timeout,
            )
        )
        self._ensured_banks: set[str] = set()

    def bank_id_for_tenant(self, tenant_id: str) -> str:
        """Build an isolated Hindsight memory bank ID for a tenant."""
        prefix = _sanitize_segment(self.config.HINDSIGHT_BANK_PREFIX)
        tenant_part = _sanitize_segment(tenant_id)
        return f"{prefix}-{tenant_part}"

    def is_configured(self) -> bool:
        """Return True when Hindsight credentials or local server URL are configured."""
        return self.config.hindsight_configured

    def _get_client(self) -> Any:
        return self._client_factory(
            self.config.HINDSIGHT_BASE_URL,
            self.config.HINDSIGHT_API_KEY,
            self.config.HINDSIGHT_TIMEOUT,
        )

    @contextmanager
    def _open_client(self) -> Iterator[Any]:
        client = self._get_client()
        try:
            yield client
        finally:
            close_fn = getattr(client, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except Exception:
                    pass

    def ensure_bank(self, tenant_id: str) -> tuple[bool, str | None]:
        """Ensure the tenant's isolated Hindsight bank exists with SOC mission settings."""
        if not self.is_configured():
            return False, "HINDSIGHT_API_KEY is not configured."

        bank_id = self.bank_id_for_tenant(tenant_id)
        if bank_id in self._ensured_banks:
            return True, None

        try:
            with self._open_client() as client:
                client.create_bank(
                    bank_id=bank_id,
                    name=f"CyberSage SOC Memory ({tenant_id})",
                    mission=(
                        "Persistent cybersecurity incident response memory bank storing verified "
                        "incident indicators, investigation findings, confirmed root causes, "
                        "remediation actions, and analyst outcomes for this organization."
                    ),
                    retain_mission=(
                        "Extract incident IDs, threat categories, network/account indicators, "
                        "root causes, remediation actions, and outcome verification status."
                    ),
                    reflect_mission=(
                        "Identify recurring threat patterns, compare historical root causes and "
                        "effective remediations, and avoid assuming identical root causes without verification."
                    ),
                )
            self._ensured_banks.add(bank_id)
            return True, None
        except Exception as exc:
            msg = str(exc)
            # If the bank already exists on the server, continue safely.
            if "already exists" in msg.lower() or "409" in msg:
                self._ensured_banks.add(bank_id)
                return True, None
            return False, f"Hindsight bank setup warning: {msg}"

    @staticmethod
    def format_incident_memory(
        incident: dict[str, Any],
        feedback: dict[str, Any] | None = None,
    ) -> str:
        """Format a verified cybersecurity incident into structured Hindsight memory text."""
        indicators = []
        if incident.get("source_ip"):
            indicators.append(f"Source IP: {incident['source_ip']}")
        if incident.get("destination_ip"):
            indicators.append(f"Destination IP: {incident['destination_ip']}")
        if incident.get("affected_entity"):
            indicators.append(f"Affected System/User: {incident['affected_entity']}")
        if incident.get("observations"):
            indicators.append(f"Observations: {incident['observations']}")

        steps = incident.get("resolution_steps_list") or []
        if not steps and incident.get("resolution_steps"):
            steps = [str(incident["resolution_steps"])]
        steps_formatted = (
            "\n".join(f"- {step}" for step in steps)
            if steps
            else "- None recorded"
        )

        feedback_line = ""
        if feedback:
            parts = []
            if feedback.get("recommendation_useful") is not None:
                parts.append(
                    f"AI Recommendation Useful: {'Yes' if feedback['recommendation_useful'] else 'No'}"
                )
            if feedback.get("root_cause_confirmed") is not None:
                parts.append(
                    f"Root Cause Confirmed: {'Yes' if feedback['root_cause_confirmed'] else 'Incorrect'}"
                )
            if feedback.get("resolution_successful") is not None:
                parts.append(
                    f"Resolution Successful: {'Yes' if feedback['resolution_successful'] else 'Unsuccessful'}"
                )
            if feedback.get("analyst_notes"):
                parts.append(f"Analyst Notes: {feedback['analyst_notes']}")
            if parts:
                feedback_line = "\nAnalyst Verification: " + "; ".join(parts)

        sim_label = "Simulated Incident" if incident.get("is_simulated", 1) else "Operational Incident"

        return (
            f"Incident ID: {incident['incident_id']} ({sim_label})\n"
            f"Incident Title: {incident['title']}\n"
            f"Incident Type / Category: {incident['category']}\n"
            f"Severity: {incident['severity']} | Status: {incident['status']}\n"
            f"Timestamp: {incident['timestamp']}\n"
            f"Incident Description: {incident['description']}\n"
            f"Threat Indicators: {'; '.join(indicators) if indicators else 'None specified'}\n"
            f"Investigation Findings: {incident.get('investigation_findings') or 'Pending verification'}\n"
            f"Confirmed Root Cause: {incident.get('confirmed_root_cause') or 'Not yet confirmed'}\n"
            f"Remediation Steps:\n{steps_formatted}\n"
            f"Investigation Outcome: {incident.get('outcome_status') or incident.get('status')}"
            f"{feedback_line}"
        )

    def retain_incident_experience(
        self,
        tenant_id: str,
        incident: dict[str, Any],
        feedback: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Retain a verified incident investigation and outcome in Hindsight."""
        bank_id = self.bank_id_for_tenant(tenant_id)
        if not self.is_configured():
            return {
                "ok": False,
                "status": "SKIPPED",
                "bank_id": bank_id,
                "document_id": "",
                "summary": "Hindsight retain skipped: HINDSIGHT_API_KEY is not configured.",
                "error": "HINDSIGHT_API_KEY is not configured.",
            }

        bank_ok, bank_err = self.ensure_bank(tenant_id)
        if not bank_ok and bank_err:
            # Proceed to retain anyway if bank exists remotely; surface error if retain fails.
            pass

        content = self.format_incident_memory(incident, feedback)
        document_id = f"{tenant_id}:{incident['incident_id']}"
        tags = [
            f"tenant:{_sanitize_segment(tenant_id)}",
            f"category:{_sanitize_segment(incident['category'])}",
            f"severity:{_sanitize_segment(incident['severity'])}",
        ]
        # Hindsight SDK expects dict[str, str] for metadata.
        metadata = {
            "incident_id": str(incident["incident_id"]),
            "tenant_id": str(tenant_id),
            "category": str(incident["category"]),
            "severity": str(incident["severity"]),
            "outcome_status": str(incident.get("outcome_status") or incident.get("status", "")),
            "simulated": "true" if incident.get("is_simulated", 1) else "false",
        }

        try:
            with self._open_client() as client:
                response = client.retain(
                    bank_id=bank_id,
                    content=content,
                    timestamp=incident.get("timestamp") or None,
                    context=f"Verified cybersecurity incident {incident['incident_id']} ({incident['category']})",
                    document_id=document_id,
                    metadata=metadata,
                    tags=tags,
                    update_mode="replace",
                )
            items_count = getattr(response, "items_count", None)
            success = getattr(response, "success", True)
            if not success:
                return {
                    "ok": False,
                    "status": "ERROR",
                    "bank_id": bank_id,
                    "document_id": document_id,
                    "summary": f"Hindsight retain returned success=False for {incident['incident_id']}.",
                    "error": "Hindsight retain operation reported unsuccessful status.",
                }
            return {
                "ok": True,
                "status": "SUCCESS",
                "bank_id": bank_id,
                "document_id": document_id,
                "items_count": items_count,
                "operation_id": getattr(response, "operation_id", None),
                "summary": f"Retained verified investigation for {incident['incident_id']} in bank '{bank_id}'.",
                "error": None,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": "ERROR",
                "bank_id": bank_id,
                "document_id": document_id,
                "summary": f"Hindsight retain failed for {incident['incident_id']}: {exc}",
                "error": str(exc),
            }

    @staticmethod
    def build_recall_query(incident: dict[str, Any]) -> str:
        """Construct a focused recall query for historical SOC incidents."""
        parts = [
            f"Category: {incident.get('category', '')}",
            f"Title: {incident.get('title', '')}",
            f"Description: {incident.get('description', '')[:600]}",
        ]
        if incident.get("affected_entity"):
            parts.append(f"Affected entity: {incident['affected_entity']}")
        if incident.get("source_ip"):
            parts.append(f"Source IP: {incident['source_ip']}")
        if incident.get("observations"):
            parts.append(f"Observations: {incident['observations'][:300]}")
        return (
            "Find similar past cybersecurity incidents, threat patterns, investigation findings, "
            "confirmed root causes, and remediation outcomes:\n" + "\n".join(parts)
        )

    def recall_similar_incidents(
        self,
        tenant_id: str,
        incident: dict[str, Any],
        max_results: int = 5,
    ) -> dict[str, Any]:
        """Recall relevant historical incident memories from Hindsight."""
        bank_id = self.bank_id_for_tenant(tenant_id)
        query = self.build_recall_query(incident)

        if not self.is_configured():
            return {
                "ok": False,
                "status": "SKIPPED",
                "bank_id": bank_id,
                "query": query,
                "memories": [],
                "summary": "Hindsight recall skipped: HINDSIGHT_API_KEY is not configured.",
                "error": "HINDSIGHT_API_KEY is not configured.",
            }

        try:
            with self._open_client() as client:
                response = client.recall(
                    bank_id=bank_id,
                    query=query,
                    max_tokens=4096,
                    budget="mid",
                    include_entities=False,
                )
            raw_results = list(getattr(response, "results", []) or [])
            current_doc_id = f"{tenant_id}:{incident.get('incident_id', '')}"
            memories: list[dict[str, Any]] = []

            for item in raw_results:
                doc_id = getattr(item, "document_id", None)
                if doc_id and doc_id == current_doc_id:
                    continue
                scores = getattr(item, "scores", None)
                relevance_score = None
                if isinstance(scores, dict):
                    for key in ("combined", "score", "similarity", "rerank", "semantic"):
                        if key in scores and isinstance(scores[key], (int, float)):
                            relevance_score = round(float(scores[key]), 4)
                            break
                    if relevance_score is None and scores:
                        numeric_vals = [
                            float(v) for v in scores.values() if isinstance(v, (int, float))
                        ]
                        if numeric_vals:
                            relevance_score = round(numeric_vals[0], 4)

                memories.append(
                    {
                        "id": getattr(item, "id", None),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "type", "memory"),
                        "context": getattr(item, "context", None),
                        "document_id": doc_id,
                        "occurred_start": str(getattr(item, "occurred_start", "") or ""),
                        "mentioned_at": str(getattr(item, "mentioned_at", "") or ""),
                        "metadata": getattr(item, "metadata", None) or {},
                        "tags": getattr(item, "tags", None) or [],
                        "scores": scores if isinstance(scores, dict) else {},
                        "relevance_score": relevance_score,
                    }
                )
                if len(memories) >= max_results:
                    break

            status = "SUCCESS" if memories else "EMPTY"
            summary = (
                f"Recalled {len(memories)} historical memory item(s) from bank '{bank_id}'."
                if memories
                else f"No prior historical memories matched in bank '{bank_id}'."
            )
            return {
                "ok": True,
                "status": status,
                "bank_id": bank_id,
                "query": query,
                "memories": memories,
                "summary": summary,
                "error": None,
            }
        except Exception as exc:
            err_msg = str(exc)
            # Treat 404 bank-not-found on first query as empty memory rather than crash.
            if "not found" in err_msg.lower() or "404" in err_msg:
                return {
                    "ok": True,
                    "status": "EMPTY",
                    "bank_id": bank_id,
                    "query": query,
                    "memories": [],
                    "summary": f"Memory bank '{bank_id}' has no retained incidents yet.",
                    "error": None,
                }
            return {
                "ok": False,
                "status": "ERROR",
                "bank_id": bank_id,
                "query": query,
                "memories": [],
                "summary": f"Hindsight recall error: {err_msg}",
                "error": err_msg,
            }

    def reflect_on_history(
        self,
        tenant_id: str,
        incident: dict[str, Any],
    ) -> dict[str, Any]:
        """Use Hindsight `reflect` to synthesize recurring patterns across past incidents."""
        bank_id = self.bank_id_for_tenant(tenant_id)
        if not self.is_configured():
            return {
                "ok": False,
                "status": "SKIPPED",
                "bank_id": bank_id,
                "text": "",
                "based_on": [],
                "summary": "Hindsight reflect skipped: HINDSIGHT_API_KEY is not configured.",
                "error": "HINDSIGHT_API_KEY is not configured.",
            }

        reflect_query = (
            f"Given the new incident '{incident.get('incident_id')}' "
            f"({incident.get('category')}: {incident.get('title')}), what recurring attack patterns, "
            "root causes, successful remediations, or false-positive lessons appear across our "
            "retained incident history? Explicitly note uncertainties so analysts do not blindly "
            "assume identical root causes."
        )
        try:
            with self._open_client() as client:
                response = client.reflect(
                    bank_id=bank_id,
                    query=reflect_query,
                    budget="low",
                    context=f"SOC reflection for {incident.get('incident_id')}",
                )
            text = (getattr(response, "text", "") or "").strip()
            based_on = getattr(response, "based_on", None) or []
            status = "SUCCESS" if text else "EMPTY"
            return {
                "ok": True,
                "status": status,
                "bank_id": bank_id,
                "text": text,
                "based_on": [str(item) for item in based_on] if isinstance(based_on, list) else [],
                "summary": (
                    f"Hindsight reflection synthesized patterns across bank '{bank_id}'."
                    if text
                    else f"Hindsight reflection returned empty synthesis for bank '{bank_id}'."
                ),
                "error": None,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": "ERROR",
                "bank_id": bank_id,
                "text": "",
                "based_on": [],
                "summary": f"Hindsight reflect error: {exc}",
                "error": str(exc),
            }

    def query_bank_memories(
        self,
        tenant_id: str,
        search_query: str,
        max_results: int = 12,
    ) -> dict[str, Any]:
        """Search retained memories in the tenant's Hindsight bank for the Memory Explorer page."""
        bank_id = self.bank_id_for_tenant(tenant_id)
        if not self.is_configured():
            return {
                "ok": False,
                "status": "SKIPPED",
                "bank_id": bank_id,
                "memories": [],
                "error": "HINDSIGHT_API_KEY is not configured.",
            }
        query = search_query.strip() or "all retained cybersecurity incidents root causes and resolutions"
        try:
            with self._open_client() as client:
                response = client.recall(
                    bank_id=bank_id,
                    query=query,
                    max_tokens=4096,
                    budget="mid",
                )
            items = list(getattr(response, "results", []) or [])[:max_results]
            memories = [
                {
                    "id": getattr(item, "id", None),
                    "text": getattr(item, "text", ""),
                    "type": getattr(item, "type", "memory"),
                    "context": getattr(item, "context", None),
                    "document_id": getattr(item, "document_id", None),
                    "metadata": getattr(item, "metadata", None) or {},
                    "tags": getattr(item, "tags", None) or [],
                    "scores": getattr(item, "scores", None) or {},
                }
                for item in items
            ]
            return {
                "ok": True,
                "status": "SUCCESS" if memories else "EMPTY",
                "bank_id": bank_id,
                "memories": memories,
                "error": None,
            }
        except Exception as exc:
            err_msg = str(exc)
            if "not found" in err_msg.lower() or "404" in err_msg:
                return {
                    "ok": True,
                    "status": "EMPTY",
                    "bank_id": bank_id,
                    "memories": [],
                    "error": None,
                }
            return {
                "ok": False,
                "status": "ERROR",
                "bank_id": bank_id,
                "memories": [],
                "error": err_msg,
            }
