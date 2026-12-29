"""Idempotent, server-secret-only bootstrap for a dedicated fictional demo DB."""
from datetime import date, datetime, timedelta
from bson import ObjectId
from fastapi import HTTPException
from app.config import settings
from app.security import hash_pw

DEMO_OFFICE_LAT = 0.0
DEMO_OFFICE_LNG = 0.0

def is_demo_email(email):
    return isinstance(email, str) and email.lower().split("@")[-1] in ("example.com", "example.org", "example.net")

def validate_demo_employee(fields):
    if not settings.PUBLIC_DEMO:
        return
    if ("email" in fields and not is_demo_email(fields["email"])) or (
        "full_name" in fields and not str(fields["full_name"]).startswith("Demo ")
    ) or ("code" in fields and not str(fields["code"]).startswith("DEMO-")):
        raise HTTPException(422, "Use fictional Demo names, DEMO- codes and example.com emails only.")
    if fields.get("phone") or fields.get("address") or fields.get("gender"):
        raise HTTPException(422, "Personal contact or gender details are not collected in the public demo.")

def oid(number):
    return ObjectId(f"{number:024x}")

async def seed_demo(db):
    # If someone points the demo at an already-populated DB, fail without overwriting it.
    marker = await db.deployment_meta.find_one({"_id": "fictional-hcm-demo-v1"})
    if not marker:
        for name in await db.list_collection_names():
            if name != "deployment_meta" and await db[name].find_one({}, {"_id": 1}):
                # Another cold worker may already have won the initialization race.
                if not await db.deployment_meta.find_one({"_id": "fictional-hcm-demo-v1"}):
                    raise RuntimeError("Demo bootstrap refuses an existing populated database")
                break
        await db.deployment_meta.update_one({"_id": "fictional-hcm-demo-v1"},
            {"$setOnInsert": {"created_at": datetime.utcnow(), "fictional_only": True}}, upsert=True)

    async def seed(collection, key, payload):
        await db[collection].update_one({"_id": key}, {"$setOnInsert": payload}, upsert=True)

    await seed("settings", oid(1), {
        "company_name": "Demo HCM Studio", "office_start": "09:00",
        "grace_minutes": 15, "weekend": ["Sat", "Sun"],
        "office_lat": DEMO_OFFICE_LAT, "office_lng": DEMO_OFFICE_LNG,
        "radius_m": 150, "half_day_hours": 5,
    })
    for i, (name, quota, unpaid) in enumerate((
        ("Annual", 14, False), ("Sick", 8, False), ("Casual", 10, False), ("Unpaid", 0, True)
    ), 10):
        await seed("leave_types", oid(i), {"name": name, "quota": quota, "unpaid": unpaid})
    for i, name in enumerate(("Demo Operations", "Demo Engineering"), 20):
        await seed("departments", oid(i), {"name": name})
    await seed("designations", oid(30), {"name": "Demo Analyst"})
    joined = (date.today() - timedelta(days=120)).isoformat()
    await seed("employees", oid(40), {
        "code": "DEMO-001", "full_name": "Demo Analyst 01", "email": "employee@example.com",
        "department_id": str(oid(21)), "department": "Demo Engineering",
        "designation_id": str(oid(30)), "designation": "Demo Analyst",
        "join_date": joined, "salary": {"basic": 50000},
        "phone": "", "address": "", "gender": "", "status": "active",
        "created_at": datetime.utcnow(),
    })
    # Never reset a password on cold starts. Rotating a login is an explicit admin action.
    for key, email, role, password in (
        (oid(50), settings.DEMO_ADMIN_EMAIL.lower(), "admin", settings.DEMO_ADMIN_PASSWORD),
        (oid(51), "hr@example.com", "hr", settings.DEMO_HR_PASSWORD),
        (oid(52), "employee@example.com", "employee", settings.DEMO_EMPLOYEE_PASSWORD),
    ):
        if not password or await db.users.find_one({"_id": key}):
            continue
        doc = {"email": email, "passwordHash": hash_pw(password), "role": role,
               "active": True, "must_change_password": False}
        if role == "employee":
            doc.update(employee_id=str(oid(40)), employee_code="DEMO-001")
        await seed("users", key, doc)
