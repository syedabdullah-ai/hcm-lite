from app.config import settings
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from pymongo.errors import DuplicateKeyError


from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Form, Query
from datetime import datetime, date, timedelta
from pydantic import BaseModel
from bson import ObjectId
from app.database import db
from app.deps import current_user, role_required, onboarding_user, enrollment_complete
from typing import Literal
from pydantic import ConfigDict
from app.geofence import haversine_m
from app.rules import get_settings, is_weekend, holiday_dates
from app.audit import log_audit

router = APIRouter(prefix="/api/attendance", tags=["attendance"])

def _oid(s):
    return ObjectId(s) if ObjectId.is_valid(s) else None

def _public(a: dict) -> dict:
    return {
        "id": str(a["_id"]),
        "employee_id": a.get("employee_id", ""),
        "date": a.get("date", ""),
        "check_in": a.get("check_in"),
        "check_out": a.get("check_out"),
        "status": a.get("status", ""),
        "source": a.get("source", "web"),
    }

def _status_for(now: datetime, s: dict) -> str:
    office_start = datetime.strptime(s["office_start"], "%H:%M").time()
    late_cutoff = datetime.combine(now.date(), office_start) + timedelta(minutes=s["grace_minutes"])
    return "late" if now > late_cutoff else "present"

# ------------------------------------------------------------- check in/out

class Position(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lng: float = Field(ge=-180, le=180, allow_inf_nan=False)
    accuracyM: float = Field(gt=0, le=200, allow_inf_nan=False)


def check_zone(pos, s):
    distance = haversine_m(pos.lat, pos.lng, s["office_lat"], s["office_lng"])
    if distance > s["radius_m"]:
        raise HTTPException(403, f"Outside office area ({distance:.0f} m from centre)")
    if distance + pos.accuracyM > s["radius_m"]:
        raise HTTPException(400, "Location overlaps the boundary. Move closer or retry with precise GPS.")
    return distance


async def record(doc):
    try:
        return await db.attendance.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Already checked in today")


async def photo_bytes(image):
    content = await image.read(4000001)
    if len(content) > 4000000:
        raise HTTPException(413, "Photo exceeds 4 MB")
    return content


async def enrolled(employee_id):
    return await enrollment_complete(employee_id)


@router.get("/faces/{employee_id}")
async def face_status(employee_id: str, user=Depends(role_required("hr", "admin"))):
    return {"enrolled": await enrolled(employee_id), "simulated": settings.PUBLIC_DEMO}


@router.post("/enroll-face")
async def register_face(images: list[UploadFile] = File(...),
                        consent: bool = Form(False), user=Depends(onboarding_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Only employees enroll their own face")
    employee_id = user["employee_id"]
    if settings.PUBLIC_DEMO:
        raise HTTPException(403, "Face enrollment disabled in public demo")
    try:
        from app import face
    except ImportError:
        raise HTTPException(503, "Install requirements-local.txt for local face verification")
    if not consent or len(images) != 3:
        raise HTTPException(422, "Confirm consent and capture three photos.")
    if not _oid(employee_id) or not await db.employees.find_one({"_id": _oid(employee_id)}):
        raise HTTPException(404, "Employee not found")
    if await enrolled(employee_id):
        raise HTTPException(409, "Already enrolled. Ask Admin to reset enrollment.")
    photos = [await photo_bytes(image) for image in images]
    if len(set(photos)) != 3:
        raise HTTPException(422, "Capture three different photos.")
    token = await run_in_threadpool(face.enroll, employee_id, photos)
    try:
        await db.face_templates.insert_one({"_id": employee_id, "token": token,
                                            "model": face.VERSION, "created_at": datetime.utcnow()})
    except DuplicateKeyError:
        raise HTTPException(409, "Already enrolled. Remove the old template first.")
    await log_audit(user, "face_enrolled", "employee", employee_id, after={"consent": True})
    return {"enrolled": True}


@router.delete("/faces/{employee_id}")
async def remove_face(employee_id: str, user=Depends(role_required("admin"))):
    if not _oid(employee_id) or not await db.employees.find_one({"_id": _oid(employee_id)}):
        raise HTTPException(404, "Employee not found")
    coll = db.demo_enrollments if settings.PUBLIC_DEMO else db.face_templates
    await coll.delete_one({"_id": employee_id})
    # Force fresh login after reset and prevent stale clients bypassing onboarding.
    await db.users.update_one({"employee_id": employee_id}, {"$inc": {"token_version": 1}})
    await log_audit(user, "face_removed", "employee", employee_id)
    return {"enrolled": False}


@router.get("/policy")
async def policy(user=Depends(onboarding_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    active = await enrolled(user["employee_id"])
    s = await get_settings()
    return {"requireFace": True, "enrolled": active, "publicDemo": settings.PUBLIC_DEMO,
            "radius": s["radius_m"],
            **({"officeLat": s["office_lat"], "officeLng": s["office_lng"]} if settings.PUBLIC_DEMO else {})}


class DemoEnrollment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: Literal[True]
    avatar: Literal["sample-a", "sample-b"]


@router.post("/demo-enroll")
async def demo_enroll(body: DemoEnrollment, user=Depends(onboarding_user)):
    if not settings.PUBLIC_DEMO:
        raise HTTPException(404, "Simulated enrollment is not available here")
    if user["role"] != "employee":
        raise HTTPException(403, "Only employees enroll themselves")
    try:
        await db.demo_enrollments.insert_one({"_id": user["employee_id"], "avatar": body.avatar,
                                             "created_at": datetime.utcnow(), "simulated": True})
    except DuplicateKeyError:
        raise HTTPException(409, "Already enrolled. Ask Admin to reset enrollment.")
    await log_audit(user, "demo_enrolled", "employee", user["employee_id"], after={"simulated": True})
    return {"enrolled": True, "simulated": True}


@router.post("/check-in")
async def check_in(pos: Position, user=Depends(onboarding_user)):
    raise HTTPException(403, "Both camera face verification and office location are mandatory")


class DemoCheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar: Literal["sample-a", "sample-b"]
    position: Literal["inside", "outside", "boundary"]


@router.post("/demo-check-in")
async def demo_check_in(body: DemoCheckIn, user=Depends(role_required("employee"))):
    if not settings.PUBLIC_DEMO:
        raise HTTPException(404, "Demo check-in is not available here")
    s = await get_settings()
    enrollment = await db.demo_enrollments.find_one({"_id": user["employee_id"]})
    if not enrollment or enrollment["avatar"] != body.avatar:
        raise HTTPException(403, "Simulated face does not match the enrolled sample")
    # Deterministic fictional sample positions relative to the admin-configured radius.
    radius = s["radius_m"]
    accuracy = min(200, radius * 0.1)
    distance = {"inside": radius * 0.25, "outside": radius * 1.2, "boundary": radius - accuracy/2}[body.position]
    sample = Position(lat=s["office_lat"] + distance / 6371000 * 180 / 3.141592653589793,
                      lng=s["office_lng"], accuracyM=accuracy)
    check_zone(sample, s)
    now = datetime.now()
    doc = {"employee_id": user["employee_id"], "date": now.date().isoformat(),
           "check_in": now, "check_out": None, "source": "demo-simulated",
           "status": _status_for(now, s)}
    r = await record(doc)
    return {"ok": True, "status": doc["status"], "time": now.isoformat(),
            "id": str(r.inserted_id), "simulated": True}

@router.post("/check-out")
async def check_out(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    today = date.today().isoformat()
    rec = await db.attendance.find_one({"employee_id": user["employee_id"], "date": today})
    if not rec:
        raise HTTPException(400, "Check in first")
    if rec.get("check_out"):
        raise HTTPException(409, "Already checked out today")
    s = await get_settings()
    now = datetime.now()
    hours = (now - rec["check_in"]).total_seconds() / 3600
    status = "half_day" if hours < s.get("half_day_hours", 5) else rec.get("status", "present")
    await db.attendance.update_one({"_id": rec["_id"]},
                                   {"$set": {"check_out": now, "status": status}})
    return {"ok": True, "status": status, "time": now.isoformat(),
            "hours": round(hours, 2)}

@router.post("/check-in-camera")
async def check_in_camera(
    image: UploadFile = File(...),
    lat: float = Form(...),
    lng: float = Form(...),
    accuracyM: float = Form(...),
    user=Depends(current_user),
):
    if settings.PUBLIC_DEMO:
        raise HTTPException(403, "Camera and location disabled in public demo")
    if user["role"] != "employee":
        raise HTTPException(403, "Only employees")

    today = date.today().isoformat()
    if await db.attendance.find_one({"employee_id": user["employee_id"], "date": today}):
        raise HTTPException(409, "Already checked in today")

    s = await get_settings()
    try:
        pos = Position(lat=lat, lng=lng, accuracyM=accuracyM)
    except ValueError:
        raise HTTPException(400, "Invalid GPS reading")
    dist = check_zone(pos, s)
    employee_id = user["employee_id"]
    template = await db.face_templates.find_one({"_id": employee_id})
    if not template:
        raise HTTPException(403, "Face not enrolled. Contact HR.")
    try:
        from app import face
    except ImportError:
        raise HTTPException(503, "Install requirements-local.txt for local face verification")
    if template.get("model") != face.VERSION:
        raise HTTPException(403, "Face not enrolled. Contact HR.")
    score = await run_in_threadpool(face.verify, employee_id, template["token"], await photo_bytes(image))
    if not score >= settings.FACE_THRESHOLD:
        await log_audit(user, "face_mismatch", "attendance", employee_id)
        raise HTTPException(403, "Face does not match. Please retry or contact HR.")

    # An Admin reset during verification must invalidate this in-flight result.
    if not await db.face_templates.find_one({"_id": employee_id, "token": template["token"]}, {"_id": 1}):
        raise HTTPException(403, "Enrollment was reset. Enroll again.")
    now = datetime.now()
    await record({
        "employee_id": user["employee_id"],
        "date": today,
        "check_in": now,
        "check_out": None,
        "source": "camera",
        "status": _status_for(now, s),
        "accuracyM": accuracyM,
        "distanceM": dist,
        "face_similarity": score,
        "face_verified": True,
        "face_model": face.VERSION,
    })
    return {
        "ok": True,
        "status": _status_for(now, s),
        "time": now.isoformat(),
        "verified": True,
        "distanceM": round(dist, 1),
    }

# ------------------------------------------------------------------ reads

@router.get("/today")
async def today(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    t = date.today().isoformat()
    a = await db.attendance.find_one({"employee_id": user["employee_id"], "date": t})
    return _public(a) if a else None

@router.get("/me")
async def my_attendance(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    items = []
    async for a in db.attendance.find({"employee_id": user["employee_id"]}).sort("date", -1).limit(60):
        items.append(_public(a))
    return items

@router.get("/my")
async def my_attendance_alias(user=Depends(current_user)):
    return await my_attendance(user)

@router.get("/board")
async def board(day: str = Query(alias="date"), user=Depends(role_required("hr", "admin"))):
    """Daily board: every active employee + their status for the given date."""
    try:
        d = date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "date must be YYYY-MM-DD")
    s = await get_settings()
    holidays = await holiday_dates()
    today_iso = date.today().isoformat()

    recs = {r["employee_id"]: r async for r in db.attendance.find({"date": day})}
    rows = []
    async for e in db.employees.find({"status": "active"}).sort("full_name", 1):
        eid = str(e["_id"])
        rec = recs.get(eid)
        if rec:
            status = rec.get("status", "present")
            if d < date.today() and rec.get("check_in") and not rec.get("check_out"):
                status = "missing_checkout"
        elif day in holidays:
            status = "holiday"
        elif is_weekend(d, s["weekend"]):
            status = "weekend"
        elif day > today_iso:
            status = "scheduled"
        elif await db.leave_requests.find_one({
            "employee_id": eid, "status": "approved",
            "start_date": {"$lte": day}, "end_date": {"$gte": day},
        }):
            status = "on_leave"
        else:
            status = "absent"
        rows.append({
            "id": eid,
            "employee_id": eid,
            "employee_name": e.get("full_name", ""),
            "check_in": rec.get("check_in") if rec else None,
            "check_out": rec.get("check_out") if rec else None,
            "status": status,
        })
    return rows

@router.get("/summary")
async def summary(user=Depends(role_required("hr", "admin"))):
    """HR dashboard KPIs for today + pending leave approvals."""
    today = date.today().isoformat()
    headcount = await db.employees.count_documents({"status": "active"})
    present = late = 0
    async for a in db.attendance.find({"date": today}, {"status": 1}):
        if a["status"] == "late":
            late += 1
        elif a["status"] in ("present", "half_day"):
            present += 1
    on_leave = len(await db.leave_requests.find({
        "status": "approved", "start_date": {"$lte": today}, "end_date": {"$gte": today},
    }).to_list(length=1000))
    pending_leaves = await db.leave_requests.count_documents({"status": "pending"})
    pending_corrections = await db.corrections.count_documents({"status": "pending"})
    return {"headcount": headcount, "present": present, "late": late,
            "on_leave": on_leave, "pending_leaves": pending_leaves,
            "pending_corrections": pending_corrections}

@router.get("/late-comers")
async def late_comers(user=Depends(role_required("hr", "admin"))):
    """Top late-comers this month (aggregate from records, not hardcoded)."""
    month_start = date.today().replace(day=1).isoformat()
    pipeline = [
        {"$match": {"status": "late", "date": {"$gte": month_start}}},
        {"$group": {"_id": "$employee_id", "late_count": {"$sum": 1}}},
        {"$sort": {"late_count": -1}},
        {"$limit": 5},
    ]
    out = []
    async for row in db.attendance.aggregate(pipeline):
        emp = await db.employees.find_one({"_id": _oid(row["_id"])})
        out.append({
            "employee_id": row["_id"],
            "employee_name": emp.get("full_name", "") if emp else "",
            "late_count": row["late_count"],
        })
    return out

# ----------------------------------------------------------- corrections

class CorrectionIn(BaseModel):
    date: str
    check_in: str = ""   # HH:MM
    check_out: str = ""  # HH:MM
    reason: str

@router.post("/corrections")
async def request_correction(body: CorrectionIn, user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    try:
        d = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(422, "date must be YYYY-MM-DD")
    if d > date.today():
        raise HTTPException(422, "Cannot correct a future date")
    if d < date.today() - timedelta(days=30):
        raise HTTPException(422, "Correction window is 30 days")
    if not body.check_in and not body.check_out:
        raise HTTPException(422, "Provide new check-in and/or check-out time")
    if not body.reason.strip():
        raise HTTPException(422, "Reason is required")
    if await db.corrections.find_one({"employee_id": user["employee_id"],
                                      "date": body.date, "status": "pending"}):
        raise HTTPException(422, "A pending correction already exists for that date")

    def hm(t):
        return datetime.combine(d, datetime.strptime(t, "%H:%M").time()) if t else None

    try:
        ci, co = hm(body.check_in), hm(body.check_out)
    except ValueError:
        raise HTTPException(422, "Times must be HH:MM")
    if ci and co and co <= ci:
        raise HTTPException(422, "Check-out must be after check-in")

    doc = {"employee_id": user["employee_id"], "date": body.date,
           "new_check_in": ci, "new_check_out": co, "reason": body.reason.strip(),
           "status": "pending", "created_at": datetime.utcnow()}
    r = await db.corrections.insert_one(doc)
    await log_audit(user, "request", "attendance_correction", r.inserted_id,
                    after={"date": body.date, "reason": doc["reason"]})
    return {"ok": True, "id": str(r.inserted_id)}

@router.get("/corrections")
async def corrections_inbox(user=Depends(role_required("hr", "admin"))):
    out = []
    async for c in db.corrections.find({"status": "pending"}).sort("created_at", 1):
        emp = await db.employees.find_one({"_id": _oid(c["employee_id"])})
        out.append({
            "id": str(c["_id"]),
            "employee_id": c["employee_id"],
            "employee_name": emp.get("full_name", "") if emp else "",
            "date": c["date"],
            "check_in": c["new_check_in"].isoformat() if c.get("new_check_in") else None,
            "check_out": c["new_check_out"].isoformat() if c.get("new_check_out") else None,
            "reason": c.get("reason", ""),
        })
    return out

class CorrectionDecide(BaseModel):
    decision: str
    comment: str = ""

@router.post("/corrections/{cid}/decide")
async def decide_correction(cid: str, body: CorrectionDecide, user=Depends(role_required("hr", "admin"))):
    if body.decision not in ("approved", "rejected"):
        raise HTTPException(422, "decision must be approved or rejected")
    c = await db.corrections.find_one({"_id": _oid(cid)}) if _oid(cid) else None
    if not c:
        raise HTTPException(404, "Not found")
    if c["status"] != "pending":
        raise HTTPException(422, "Already decided")

    if body.decision == "approved":
        s = await get_settings()
        rec = await db.attendance.find_one({"employee_id": c["employee_id"], "date": c["date"]})
        set_fields = {}
        if c.get("new_check_in"):
            set_fields["check_in"] = c["new_check_in"]
        if c.get("new_check_out"):
            set_fields["check_out"] = c["new_check_out"]
        combined = {**(rec or {}), **set_fields}
        if not combined.get("check_in"):
            raise HTTPException(422, "A check-in is required before adding a check-out")
        if combined.get("check_out") and combined["check_out"] <= combined["check_in"]:
            raise HTTPException(422, "Check-out must be after check-in")
        if combined.get("check_in"):
            set_fields["status"] = _status_for(combined["check_in"], s)
            if combined.get("check_out"):
                hours = (combined["check_out"] - combined["check_in"]).total_seconds() / 3600
                if hours < s.get("half_day_hours", 5):
                    set_fields["status"] = "half_day"
        if rec:
            await db.attendance.update_one({"_id": rec["_id"]}, {"$set": set_fields})
        else:
                    await record({"employee_id": c["employee_id"], "date": c["date"],
                          "check_in": set_fields.get("check_in"), "check_out": set_fields.get("check_out"),
                          "status": set_fields.get("status", "present"), "source": "correction"})

    decision = {"status": body.decision, "comment": body.comment,
                "decided_by": str(user["_id"]), "decided_at": datetime.utcnow()}
    await db.corrections.update_one({"_id": c["_id"]}, {"$set": decision})
    await log_audit(user, "attendance_correction", "correction", cid, before=c, after=decision)
    employee = await db.users.find_one({"employee_id": c["employee_id"]})
    if employee:
        await db.notifications.insert_one({"user_id": str(employee["_id"]),
            "title": f"Correction {body.decision}", "body": f"{c['date']}: {body.comment}",
            "read": False, "created_at": datetime.utcnow()})
    return {"ok": True}


@router.get("/corrections/mine")
async def my_corrections(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    rows = db.corrections.find({"employee_id": user["employee_id"]}).sort("created_at", -1)
    return [{"id": str(c["_id"]), "date": c["date"],
             "check_in": c.get("new_check_in"), "check_out": c.get("new_check_out"),
             "reason": c.get("reason", ""), "status": c.get("status", "pending"),
             "comment": c.get("comment", "")} async for c in rows]
