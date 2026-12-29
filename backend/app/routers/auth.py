from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from bson import ObjectId
from app.database import db
from app.security import check_pw, hash_pw, make_token
from app.deps import current_user, authenticated_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

class LoginIn(BaseModel):
    email: EmailStr
    password: str

@router.post("/login")
async def login(body: LoginIn):
    u = await db.users.find_one({"email": body.email.lower()})
    if not u or not check_pw(body.password, u["passwordHash"]):
        raise HTTPException(401, "Invalid credentials")
    if not u.get("active", True):
        raise HTTPException(403, "Account deactivated. Contact HR.")
    return {
        "token": make_token({"sub": str(u["_id"]), "role": u["role"]}),
        "role": u["role"],
        "email": u["email"],
        "must_change_password": u.get("must_change_password", False),
    }

class ChangePwIn(BaseModel):
    new_password: str
    confirm_password: str = ""

@router.post("/change-password")
async def change_pw(body: ChangePwIn, user=Depends(authenticated_user)):
    if len(body.new_password) < 6:
        raise HTTPException(422, "Password must be at least 6 characters")
    if body.confirm_password and body.new_password != body.confirm_password:
        raise HTTPException(422, "Passwords do not match")
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"passwordHash": hash_pw(body.new_password), "must_change_password": False}}
    )
    return {"ok": True}

@router.get("/me")
async def me(user=Depends(current_user)):
    """Logged-in user info; for employees also their profile + late count this month."""
    out = {"id": str(user["_id"]), "email": user["email"], "role": user["role"]}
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
