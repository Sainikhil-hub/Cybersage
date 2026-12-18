"""Shared route helpers for tenant context and service access."""

from __future__ import annotations

from flask import current_app, session

from services.incident_service import sanitize_tenant_id


def get_active_tenant() -> str:
    """Return the active tenant ID from Flask session, defaulting cleanly."""
    default_tenant = current_app.config["CYBERSAGE_CONFIG"].DEFAULT_TENANT_ID
    raw = session.get("tenant_id", default_tenant)
    try:
        return sanitize_tenant_id(raw, default=default_tenant)
    except ValueError:
        return default_tenant
