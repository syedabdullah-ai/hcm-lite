from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from bson import ObjectId
from app.database import db
from app.deps import current_user, role_required
from app.rules import get_settings, working_days, parse_date
from app.audit import log_audit

router = APIRouter(prefix="/api/leave", tags=["leave"])

def _oid(s):
    return ObjectId(s) if ObjectId.is_valid(s) else None

async def _type(tid) -> dict | None:
    if not tid:
        return None
    oid = _oid(str(tid))
    return await db.leave_types.find_one({"_id": oid}) if oid else None

def _type_pub(t: dict) -> dict:
    return {"id": str(t["_id"]), "name": t["name"], "quota": t.get("quota", 0),
            "unpaid": t.get("unpaid", False)}

def _req_pub(r: dict) -> dict:
    return {
        "id": str(r["_id"]),
        "employee_id": r.get("employee_id", ""),
        "employee": r.get("employee"),
        "leave_type": r.get("leave_type"),
        "start_date": r.get("start_date", ""),
        "end_date": r.get("end_date", ""),
        "days": r.get("days", 0),
        "status": r.get("status", "pending"),
        "reason": r.get("reason", ""),
        "comment": r.get("comment", ""),
    }

@router.get("/types")
async def types(user=Depends(current_user)):
    return [_type_pub(t) async for t in db.leave_types.find().sort("name", 1)]

@router.get("/balance")
async def balance(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    year_start = f"{date.today().year}-01-01"
    out = []
    async for t in db.leave_types.find().sort("name", 1):
        used = 0
        async for r in db.leave_requests.find({
            "employee_id": user["employee_id"],
            "leave_type.id": str(t["_id"]),
            "status": "approved",
            "start_date": {"$gte": year_start},
        }):
            used += r.get("days", 0)
        out.append({
            "type": t["name"],
            "quota": None if t.get("unpaid") else t.get("quota", 0),
            "used": used,
            "unpaid": t.get("unpaid", False),
            "leave_type_id": str(t["_id"]),
        })
    return out

class ApplyIn(BaseModel):
    leave_type_id: str
    start_date: str
    end_date: str
    reason: str = ""

@router.post("/apply")
async def apply(body: ApplyIn, user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    try:
        start, end = parse_date(body.start_date), parse_date(body.end_date)
    except ValueError:
        raise HTTPException(422, "Dates must be YYYY-MM-DD")
    if end < start:
        raise HTTPException(422, "End date before start date")
    if start < date.today():
        raise HTTPException(422, "Cannot apply for leave in the past")

    t = await _type(body.leave_type_id)
    if not t:
        raise HTTPException(422, "Unknown leave type")

    days = await working_days(start, end)
    if days == 0:
        raise HTTPException(422, "No working days in that range (weekend/holiday only)")

    # overlap with own pending/approved requests
    overlap = await db.leave_requests.find_one({
        "employee_id": user["employee_id"],
        "status": {"$in": ["pending", "approved"]},
        "start_date": {"$lte": body.end_date},
        "end_date": {"$gte": body.start_date},
    })
    if overlap:
        raise HTTPException(422, "Overlaps an existing leave request")

    # balance check (unpaid is unlimited)
    if not t.get("unpaid"):
        used = 0
        year_start = f"{start.year}-01-01"
        async for r in db.leave_requests.find({
            "employee_id": user["employee_id"],
            "leave_type.id": str(t["_id"]),
            "status": "approved",
            "start_date": {"$gte": year_start},
        }):
            used += r.get("days", 0)
        if used + days > t.get("quota", 0):
            raise HTTPException(422, f"Over balance: {t['quota']} quota, {used} used, {days} requested")

    emp = await db.employees.find_one({"_id": _oid(user["employee_id"])}) if user.get("employee_id") else None
    doc = {
        "employee_id": user.get("employee_id", ""),
        "employee": {"full_name": emp.get("full_name", "") if emp else "", "code": emp.get("code", "") if emp else ""},
        "leave_type": _type_pub(t),
        "start_date": body.start_date,
        "end_date": body.end_date,
        "days": days,
        "status": "pending",
        "reason": body.reason,
        "comment": "",
        "created_by": str(user["_id"]),
        "created_at": datetime.utcnow(),
    }
    r = await db.leave_requests.insert_one(doc)
    await log_audit(user, "create", "leave_request", r.inserted_id,
                    after={"type": t["name"], "start": body.start_date, "end": body.end_date, "days": days})
    return {"ok": True, "id": str(r.inserted_id), "days": days}

@router.get("/my")
async def my_requests(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    out = []
    async for r in db.leave_requests.find({"employee_id": user.get("employee_id", "")}).sort("created_at", -1):
        out.append(_req_pub(r))
    return out

@router.delete("/{req_id}")
async def cancel(req_id: str, user=Depends(role_required("employee"))):
    if not _oid(req_id):
        raise HTTPException(404, "Not found")
    r = await db.leave_requests.find_one({"_id": _oid(req_id)})
    if not r:
        raise HTTPException(404, "Not found")
    if r.get("employee_id") != user.get("employee_id"):
        raise HTTPException(403, "Forbidden")
    if r["status"] != "pending":
        raise HTTPException(422, "Only pending requests can be cancelled")
    result = await db.leave_requests.update_one({"_id": _oid(req_id), "status": "pending"},
                                       {"$set": {"status": "cancelled", "cancelled_at": datetime.utcnow()}})
    if not result.modified_count:
        raise HTTPException(422, "Only pending requests can be cancelled")
    await log_audit(user, "cancel", "leave_request", req_id, before={"status": "pending"})
    return {"ok": True}

@router.get("/inbox")
async def inbox(user=Depends(role_required("hr", "admin"))):
    out = []
    async for r in db.leave_requests.find({"status": "pending"}).sort("created_at", 1):
        out.append(_req_pub(r))
    return out

class DecideIn(BaseModel):
    decision: str
    comment: str = ""

@router.post("/{req_id}/decide")
async def decide(req_id: str, body: DecideIn, user=Depends(role_required("hr", "admin"))):
    if body.decision not in ("approved", "rejected"):
        raise HTTPException(422, "decision must be approved or rejected")
    if not _oid(req_id):
        raise HTTPException(404, "Not found")
    r = await db.leave_requests.find_one({"_id": _oid(req_id)})
    if not r:
        raise HTTPException(404, "Not found")
    if r["status"] != "pending":
        raise HTTPException(422, "Already decided")

    result = await db.leave_requests.update_one({"_id": _oid(req_id), "status": "pending"}, {"$set": {
        "status": body.decision,
        "comment": body.comment,
        "decided_by": str(user["_id"]),
        "decided_at": datetime.utcnow(),
    }})
    if not result.modified_count:
        raise HTTPException(422, "Already decided")
    await log_audit(user, body.decision, "leave_request", req_id,
                    before={"status": "pending"}, after={"status": body.decision, "comment": body.comment})

    # notify the employee (M9 — created here, surfaced in Phase 6)
    if r.get("employee_id"):
        u = await db.users.find_one({"employee_id": r["employee_id"]})
        if u:
            await db.notifications.insert_one({
                "user_id": str(u["_id"]),
                "title": f"Leave {body.decision}",
                "body": f"{r['leave_type']['name']} {r['start_date']} → {r['end_date']}: {body.comment or body.decision}",
                "read": False,
                "created_at": datetime.utcnow(),
            })
    return {"ok": True}
