from fastapi import Depends, HTTPException, Header
from bson import ObjectId
from app.database import db
from app.security import read_token

async def authenticated_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "No token")
    try:
        payload = read_token(authorization.split(" ")[1])
    except Exception:
        raise HTTPException(401, "Bad token")
    if not isinstance(payload.get("sub"), str) or not ObjectId.is_valid(payload["sub"]):
        raise HTTPException(401, "Bad token")
    user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
    if not user or user.get("role") not in ("admin", "hr", "employee"):
        raise HTTPException(401, "User not found")
    if payload.get("ver", 0) != user.get("token_version", 0):
        raise HTTPException(401, "Session expired; sign in again")
    if not user.get("active", True):
        raise HTTPException(403, "Account inactive")
    return user

async def onboarding_user(user=Depends(authenticated_user)):
    if user.get("must_change_password"):
        raise HTTPException(403, "Change your temporary password first")
    if user.get("role") == "employee" and not user.get("employee_id"):
        raise HTTPException(403, "Employee profile missing. Contact HR.")
    return user


async def enrollment_complete(employee_id):
    from app.config import settings
    coll = db.demo_enrollments if settings.PUBLIC_DEMO else db.face_templates
    return bool(await coll.find_one({"_id": employee_id}, {"_id": 1}))


async def current_user(user=Depends(onboarding_user)):
    if user["role"] == "employee" and not await enrollment_complete(user["employee_id"]):
        raise HTTPException(403, "Complete face enrollment first")
    return user


def role_required(*roles):
    async def checker(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Forbidden")
        return user
    return checker

def scope(user) -> dict:
    """Employee → own rows only. Admin/HR → all."""
    if user["role"] == "employee":
        return {"employee_id": user.get("employee_id")}
    return {}