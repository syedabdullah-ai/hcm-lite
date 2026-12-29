from datetime import datetime, timedelta
import hashlib
import hmac
from pymongo import ReturnDocument
from app.config import settings
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from bson import ObjectId
from app.database import db
from app.security import check_pw, hash_pw, make_token
from app.deps import onboarding_user, authenticated_user, enrollment_complete

router = APIRouter(prefix="/api/auth", tags=["auth"])

class LoginIn(BaseModel):
    email: EmailStr
    password: str

@router.post("/login")
async def login(body: LoginIn):
    u = await db.users.find_one({"email": body.email.lower()})
    if settings.PUBLIC_DEMO and u:
        bucket = int(datetime.utcnow().timestamp()) // 900
        key = hmac.new(settings.JWT_SECRET.encode(), f"{u['_id']}:{bucket}".encode(), hashlib.sha256).hexdigest()
        row = await db.login_attempts.find_one_and_update(
            {"_id": key}, {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": datetime.utcnow() + timedelta(minutes=30)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        if row["count"] > 12:
            raise HTTPException(429, "Too many login attempts. Try again later.")
    if not u or not check_pw(body.password, u["passwordHash"]):
        raise HTTPException(401, "Invalid credentials")
    if not u.get("active", True):
        raise HTTPException(403, "Account deactivated. Contact HR.")
    return {
        "token": make_token({"sub": str(u["_id"]), "role": u["role"], "ver": u.get("token_version", 0)}),
        "role": u["role"],
        "email": u["email"],
        "must_change_password": u.get("must_change_password", False),
        "must_enroll_face": u["role"] == "employee" and not await enrollment_complete(u.get("employee_id")),
    }

class ChangePwIn(BaseModel):
    new_password: str
    confirm_password: str = ""
    current_password: str = ""

@router.post("/change-password")
async def change_pw(body: ChangePwIn, user=Depends(authenticated_user)):
    if not user.get("must_change_password") and not check_pw(body.current_password, user["passwordHash"]):
        raise HTTPException(403, "Current password required")
    minimum = 12 if settings.PUBLIC_DEMO else 6
    if len(body.new_password) < minimum:
        raise HTTPException(422, f"Password must be at least {minimum} characters")
    if body.confirm_password and body.new_password != body.confirm_password:
        raise HTTPException(422, "Passwords do not match")
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"passwordHash": hash_pw(body.new_password), "must_change_password": False}, "$inc": {"token_version": 1}}
    )
    version = user.get("token_version", 0) + 1
    return {"ok": True, "token": make_token({"sub": str(user["_id"]), "role": user["role"], "ver": version}),
            "role": user["role"], "email": user["email"], "must_change_password": False,
            "must_enroll_face": user["role"] == "employee" and not await enrollment_complete(user.get("employee_id"))}

@router.get("/me")
async def me(user=Depends(onboarding_user)):
    """Logged-in user info; for employees also their profile + late count this month."""
    out = {"id": str(user["_id"]), "email": user["email"], "role": user["role"],
           "must_enroll_face": user["role"] == "employee" and not await enrollment_complete(user.get("employee_id"))}
    if user["role"] == "employee" and user.get("employee_id"):
        emp = await db.employees.find_one({"_id": ObjectId(user["employee_id"])})
        if emp:
            out.update({
                "id": str(emp["_id"]),
                "code": emp.get("code", ""),
                "full_name": emp.get("full_name", ""),
                "department": emp.get("department", ""),
                "designation": emp.get("designation", ""),
                "join_date": emp.get("join_date", ""),
                "phone": emp.get("phone", ""),
                "address": emp.get("address", ""),
                "status": emp.get("status", "active"),
            })
            month_start = datetime.utcnow().replace(day=1).date().isoformat()
            out["late_count"] = await db.attendance.count_documents({
                "employee_id": user["employee_id"],
                "status": "late",
                "date": {"$gte": month_start},
            })
        else:
            out["late_count"] = 0
    return out
