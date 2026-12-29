from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from app.database import db
from app.config import settings
from app.security import hash_pw

router = APIRouter(prefix="/api/setup", tags=["setup"])

class SetupIn(BaseModel):
    company_name: str
    admin_email: EmailStr
    admin_password: str = Field(min_length=6)
    office_lat: float = Field(ge=-85, le=85, allow_inf_nan=False)
    office_lng: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_m: int = Field(default=150, ge=10, le=10000)

@router.get("/status")
async def status():
    admin = await db.users.find_one({"role": "admin"})
    return {"setupComplete": bool(admin), "publicDemo": settings.PUBLIC_DEMO}

@router.post("")
async def setup(body: SetupIn):
    if settings.PUBLIC_DEMO:
        raise HTTPException(403, "Public demo setup is owner-managed")
    if await db.users.find_one({"role": "admin"}):
        raise HTTPException(400, "Already set up")
    await db.settings.insert_one({
        "company_name": body.company_name,
        "office_start": "09:00",
        "grace_minutes": 15,
        "weekend": ["Sat", "Sun"],
        "office_lat": body.office_lat,
        "office_lng": body.office_lng,
        "radius_m": body.radius_m,
        "half_day_hours": 5,
    })
    await db.users.insert_one({
        "email": body.admin_email.lower(),
        "passwordHash": hash_pw(body.admin_password),
        "role": "admin",
        "active": True,
        "must_change_password": False,
    })
    await db.leave_types.insert_many([
        {"name": "Annual", "quota": 14, "unpaid": False},
        {"name": "Sick", "quota": 8, "unpaid": False},
        {"name": "Casual", "quota": 10, "unpaid": False},
        {"name": "Unpaid", "quota": 0, "unpaid": True},
    ])
    return {"ok": True}
