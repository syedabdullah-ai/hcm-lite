from datetime import datetime
from bson import ObjectId
from app.database import db

def _safe(obj):
    """Make audit payloads JSON-serializable (ObjectId/datetime → str)."""
    if isinstance(obj, dict):
        return {k: _safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_safe(v) for v in obj]
    if isinstance(obj, ObjectId):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)

async def log_audit(actor, action, entity, entity_id=None, before=None, after=None):
    """Append-only audit log. Never raises — audit must not break the main flow."""
    try:
        if isinstance(actor, dict):
            actor_id = str(actor.get("_id", ""))
            actor_email = actor.get("email", "")
            actor_role = actor.get("role", "")
        else:
            actor_id, actor_email, actor_role = str(actor), "", ""
        await db.audit_logs.insert_one({
            "actor": actor_id,
            "actor_email": actor_email,
            "actor_role": actor_role,
            "action": action,
            "entity": entity,
            "entity_id": str(entity_id) if entity_id is not None else None,
            "before": _safe(before),
            "after": _safe(after),
            "at": datetime.utcnow(),
        })
    except Exception:
        pass
