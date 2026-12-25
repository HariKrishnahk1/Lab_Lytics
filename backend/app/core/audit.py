"""Audit logging utility for security, privacy, and admin break-glass access."""
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.models import AuditLog, User


def write_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    actor: User | None = None,
    actor_role: str | None = None,
    resource_id: str | None = None,
    target_user_id: str | None = None,
    reason: str | None = None,
    request: Request | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    ip_address = None
    if request is not None and request.client is not None:
        ip_address = request.client.host

    role_name = actor_role
    if role_name is None:
        role_name = actor.role.name if (actor and actor.role) else "SYSTEM"

    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=role_name,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        target_user_id=target_user_id,
        reason=reason,
        ip_address=ip_address,
        metadata_json=metadata or {},
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
