import secrets
import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from bson import ObjectId
from app.database import db
from app.config import settings
from app.demo import is_demo_email
from app.security import hash_pw
from app.deps import current_user, role_required
from app.audit import log_audit

router = APIRouter(prefix="/api/admin", tags=["admin"])

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

def parse_weekend(s: str) -> list:
    out = []
    for t in re.findall(r"[A-Za-z]+", s or ""):
        d = t[:3].capitalize()
        if d in DAYS and d not in out:
            out.append(d)
    return out or ["Sat", "Sun"]

def pub(doc: dict) -> dict:
    return {"id": str(doc["_id"]), **{k: v for k, v in doc.items() if k != "_id"}}

# ---------------------------------------------------------------- settings

DEFAULT_SETTINGS = {
    "company_name": "",
    "office_start": "09:00",
    "grace_minutes": 15,
    "weekend": ["Sat", "Sun"],
    "office_lat": 0.0,
    "office_lng": 0.0,
    "radius_m": 150,
    "half_day_hours": 5,
}

class SettingsIn(BaseModel):
    company_name: str = ""
    office_start: str = "09:00"
    grace_minutes: int = Field(default=15, ge=0, le=120)
    weekend: str = "Sat-Sun"
    office_lat: float = Field(ge=-85, le=85, allow_inf_nan=False)
    office_lng: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_m: int = Field(default=150, ge=10, le=10000)

@router.get("/settings")
async def get_settings(user=Depends(role_required("admin", "hr"))):
    s = await db.settings.find_one({})
    if not s:
        return {**DEFAULT_SETTINGS, "weekend": "Sat-Sun"}
    out = {k: v for k, v in s.items() if k != "_id"}
    if isinstance(out.get("weekend"), list):
        out["weekend"] = "-".join(out["weekend"])
    return out

@router.put("/settings")
async def put_settings(body: SettingsIn, user=Depends(role_required("admin"))):
    if settings.PUBLIC_DEMO and not body.company_name.startswith("Demo "):
        raise HTTPException(422, "Use a fictional Demo company and public test landmark, not private employee information.")
    weekend = parse_weekend(body.weekend)
    if not re.match(r"^(?:[01]\d|2[0-3]):[0-5]\d$", body.office_start):
        raise HTTPException(422, "office_start must be HH:MM")
    update = {
        "company_name": body.company_name,
        "office_start": body.office_start,
        "grace_minutes": body.grace_minutes,
        "weekend": weekend,
        "office_lat": body.office_lat,
        "office_lng": body.office_lng,
        "radius_m": body.radius_m,
        "half_day_hours": 5,
        "updated_at": datetime.utcnow(),
        "updated_by": str(user["_id"]),
    }
    before = await db.settings.find_one({})
    await db.settings.update_one({}, {"$set": update}, upsert=True)
    await log_audit(user, "update", "settings", before=before, after=update)
    return {"ok": True}

# ------------------------------------------------- simple name collections

async def _name_list(coll: str):
    return [pub(d) async for d in db[coll].find().sort("name", 1)]

async def _name_create(coll: str, name: str, user):
    name = (name or "").strip()
    if not name:
        raise HTTPException(422, "Name is required")
    if await db[coll].find_one({"name": re.compile(f"^{re.escape(name)}$", re.IGNORECASE)}):
        raise HTTPException(400, "Already exists")
    r = await db[coll].insert_one({"name": name, "created_at": datetime.utcnow()})
    await log_audit(user, "create", coll, r.inserted_id, after={"name": name})
    return {"ok": True, "id": str(r.inserted_id)}

async def _name_delete(coll: str, item_id: str, user, guard_field: str = None):
    if not ObjectId.is_valid(item_id):
        raise HTTPException(404, "Not found")
    if guard_field:
        in_use = await db.employees.count_documents({guard_field: item_id})
        if in_use:
            raise HTTPException(409, f"In use by {in_use} employee(s)")
    before = await db[coll].find_one({"_id": ObjectId(item_id)})
    if not before:
        raise HTTPException(404, "Not found")
    await db[coll].delete_one({"_id": ObjectId(item_id)})
    await log_audit(user, "delete", coll, item_id, before=before)
    return {"ok": True}

# departments

@router.get("/departments")
async def list_departments(user=Depends(role_required("admin", "hr"))):
    return await _name_list("departments")

@router.post("/departments")
async def create_department(body: dict, user=Depends(role_required("admin"))):
    return await _name_create("departments", body.get("name", ""), user)

@router.delete("/departments/{item_id}")
async def delete_department(item_id: str, user=Depends(role_required("admin"))):
    return await _name_delete("departments", item_id, user, guard_field="department_id")

# designations

@router.get("/designations")
async def list_designations(user=Depends(role_required("admin", "hr"))):
    return await _name_list("designations")

@router.post("/designations")
async def create_designation(body: dict, user=Depends(role_required("admin"))):
    return await _name_create("designations", body.get("name", ""), user)

@router.delete("/designations/{item_id}")
async def delete_designation(item_id: str, user=Depends(role_required("admin"))):
    return await _name_delete("designations", item_id, user, guard_field="designation_id")

# leave types

@router.get("/leave-types")
async def list_leave_types(user=Depends(role_required("admin", "hr"))):
    return [pub(d) async for d in db.leave_types.find().sort("name", 1)]

class LeaveTypeIn(BaseModel):
    name: str
    quota: int = 0
    unpaid: bool = False

@router.post("/leave-types")
async def create_leave_type(body: LeaveTypeIn, user=Depends(role_required("admin"))):
    if not body.name.strip():
        raise HTTPException(422, "Name is required")
    if not body.unpaid and body.quota < 0:
        raise HTTPException(422, "Quota must be >= 0")
    if await db.leave_types.find_one({"name": re.compile(f"^{re.escape(body.name.strip())}$", re.IGNORECASE)}):
        raise HTTPException(400, "Already exists")
    doc = {"name": body.name.strip(), "quota": body.quota, "unpaid": body.unpaid,
           "created_at": datetime.utcnow()}
    r = await db.leave_types.insert_one(doc)
    await log_audit(user, "create", "leave_types", r.inserted_id, after=doc)
    return {"ok": True, "id": str(r.inserted_id)}

@router.delete("/leave-types/{item_id}")
async def delete_leave_type(item_id: str, user=Depends(role_required("admin"))):
    return await _name_delete("leave_types", item_id, user)

# holidays

@router.get("/holidays")
async def list_holidays(user=Depends(role_required("admin", "hr"))):
    return [pub(d) async for d in db.holidays.find().sort("date", 1)]

class HolidayIn(BaseModel):
    date: str
    name: str

@router.post("/holidays")
async def create_holiday(body: HolidayIn, user=Depends(role_required("admin"))):
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", body.date):
        raise HTTPException(422, "date must be YYYY-MM-DD")
    if not body.name.strip():
        raise HTTPException(422, "Name is required")
    if await db.holidays.find_one({"date": body.date}):
        raise HTTPException(400, "Holiday already exists on this date")
    doc = {"date": body.date, "name": body.name.strip(), "created_at": datetime.utcnow()}
    r = await db.holidays.insert_one(doc)
    await log_audit(user, "create", "holidays", r.inserted_id, after=doc)
    return {"ok": True, "id": str(r.inserted_id)}

@router.delete("/holidays/{item_id}")
async def delete_holiday(item_id: str, user=Depends(role_required("admin"))):
    return await _name_delete("holidays", item_id, user)

# users & logins

@router.get("/users")
async def list_users(user=Depends(role_required("admin"))):
    out = []
    async for u in db.users.find().sort("email", 1):
        out.append({"id": str(u["_id"]), "email": u["email"], "role": u["role"],
                    "active": u.get("active", True)})
    return out

class UserIn(BaseModel):
    email: EmailStr
    role: str
    password: str = Field(min_length=6)

@router.post("/users")
async def create_user(body: UserIn, user=Depends(role_required("admin"))):
    if settings.PUBLIC_DEMO and (not is_demo_email(str(body.email)) or len(body.password) < 12):
        raise HTTPException(422, "Use a fictional example.com email and a temporary password of at least 12 characters.")
    if body.role != "hr":
        raise HTTPException(422, "Create employees through the Admin employee registration page to link their profiles")
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "Email already exists")
    doc = {
        "email": body.email.lower(),
        "passwordHash": hash_pw(body.password),
        "role": body.role,
        "active": True,
        "must_change_password": True,
        "created_at": datetime.utcnow(),
    }
    r = await db.users.insert_one(doc)
    await log_audit(user, "create", "user", r.inserted_id, after={"email": doc["email"], "role": body.role})
    return {"ok": True, "id": str(r.inserted_id)}

@router.post("/users/{user_id}/reset")
async def reset_user(user_id: str, user=Depends(role_required("admin"))):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(404, "Not found")
    target = await db.users.find_one({"_id": ObjectId(user_id)})
    if not target:
        raise HTTPException(404, "Not found")
    temp = secrets.token_urlsafe(16)
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"passwordHash": hash_pw(temp), "must_change_password": True}, "$inc": {"token_version": 1}},
    )
    await log_audit(user, "reset_password", "user", user_id, before={"email": target["email"]})
    return {"ok": True, "temp_password": temp}

@router.post("/users/{user_id}/deactivate")
async def deactivate_user(user_id: str, user=Depends(role_required("admin"))):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(404, "Not found")
    if str(user["_id"]) == user_id:
        raise HTTPException(422, "You cannot deactivate your own account")
    target = await db.users.find_one({"_id": ObjectId(user_id)})
    if not target:
        raise HTTPException(404, "Not found")
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"active": False}})
    await log_audit(user, "deactivate", "user", user_id, before={"email": target["email"], "active": True})
    return {"ok": True}

# audit log (viewer lives in Phase 6; endpoint provided here)

@router.get("/audit")
async def audit_log(user=Depends(role_required("admin")), limit: int = 100):
    from app.audit import _safe
    out = []
    async for a in db.audit_logs.find().sort("at", -1).limit(min(limit, 500)):
        a["_id"] = str(a["_id"])
        a["at"] = a["at"].isoformat() if isinstance(a.get("at"), datetime) else a.get("at")
        # Preserve audit trail metadata but never expose raw salary, comments, prompts,
        # biometric or personal field values through the Admin audit API.
        out.append(_safe({k: a.get(k) for k in ("_id","at","actor","actor_email","actor_role","action","entity","entity_id")}))
    return out
