"""ثبت لاگ حسابرسی از روی request."""
import uuid

from apps.audit.models import AuditLog


def audit(request, action, entity_type, entity_id, summary=""):
    actor = getattr(request, "user", None)
    if actor is not None and not getattr(actor, "is_authenticated", False):
        actor = None
    request_id = getattr(request, "audit_request_id", None) or str(uuid.uuid4())[:8]
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        change_summary=summary,
        request_id=request_id,
    )
