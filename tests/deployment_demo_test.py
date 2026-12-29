"""Hosted demo integration checks. Never connects to Atlas or real HR records."""
import asyncio
import os
from pathlib import Path
import secrets
import sys
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
passwords = {role: secrets.token_urlsafe(24) for role in ("ADMIN", "HR", "EMPLOYEE")}
os.environ.update(
    PUBLIC_DEMO="true",
    MONGO_URL="mongodb://localhost/hcm_demo",
    JWT_SECRET=secrets.token_urlsafe(48),
    CORS_ORIGINS="https://demo.example.com",
    DEMO_ADMIN_EMAIL="admin@example.com",
    DEMO_ADMIN_PASSWORD=passwords["ADMIN"],
    DEMO_HR_PASSWORD=passwords["HR"],
    DEMO_EMPLOYEE_PASSWORD=passwords["EMPLOYEE"],
    AI_API_KEY="", FACE_TEMPLATE_KEY="", REQUIRE_FACE="false",
)
os.environ.pop("VERCEL", None)
import httpx
from mongomock_motor import AsyncMongoMockClient
import app.database as database

database.db = AsyncMongoMockClient().hcm_demo
from app.main import app
from app.demo import seed_demo
from app.security import make_token
from bson import ObjectId

async def main():
    db = database.db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://api.example.com") as c:
        # No lifespan event was triggered, so this tests serverless first-request init.
        health = await c.get("/api/health")
        assert health.json() == {"ok": True, "publicDemo": True}, health.text
        assert health.headers["cache-control"] == "no-store"
        assert (await c.get("/api/setup/status")).json() == {"setupComplete": True, "publicDemo": True}
        assert (await c.post("/api/setup", content=b"not-json")).status_code == 403
        assert "cv2" not in sys.modules and "numpy" not in sys.modules
        print("PASS: serverless bootstrap, no public setup, no biometric dependencies")
        opt = {"Access-Control-Request-Method":"POST", "Access-Control-Request-Headers":"authorization,content-type"}
        allow = await c.options("/api/auth/login", headers={**opt,"Origin":"https://demo.example.com"})
        assert allow.status_code == 200 and allow.headers["access-control-allow-origin"] == "https://demo.example.com"
        deny = await c.options("/api/auth/login", headers={**opt,"Origin":"https://not-allowed.example.org"})
        assert deny.status_code == 400 and "access-control-allow-origin" not in deny.headers
        print("PASS: exact-origin CORS and no-store")
        async def login(role):
            r = await c.post("/api/auth/login", json={"email":f"{role}@example.com","password":passwords[role.upper()]})
            assert r.status_code == 200, r.text
            assert r.json()["role"] == role
            return {"Authorization":"Bearer "+r.json()["token"]}
        admin, hr, employee = [await login(role) for role in ("admin","hr","employee")]
        assert (await c.get("/api/admin/users", headers=employee)).status_code == 403
        invalid = {"Authorization":"Bearer "+make_token({"sub":"not-object-id","role":"admin"})}
        assert (await c.get("/api/auth/me", headers=invalid)).status_code == 401
        assert (await c.get("/api/auth/me")).status_code == 401
        print("PASS: private role logins, unauthorized and malformed tokens rejected")
        for path in (
            "/api/attendance/check-in", "/api/attendance/check-in-camera",
            "/api/attendance/faces/000000000000000000000028", "/api/employees/import",
        ):
            r = await c.post(path, content=b"garbage", headers=admin)
            assert r.status_code == 403, (path, r.status_code)
        assert not await db.face_templates.find_one({})
        assert (await c.get("/api/attendance/policy", headers=employee)).json()["publicDemo"]
        sample = {"position":"inside","avatar":"sample-a"}
        assert (await c.post("/api/attendance/demo-check-in", json=sample, headers=employee)).status_code == 403
        assert (await c.get("/api/auth/me",headers=employee)).json()["must_enroll_face"]
        assert (await c.get("/api/employees",headers=employee)).status_code == 403
        assert (await c.post("/api/attendance/demo-enroll",json={"consent":True,"avatar":"sample-a"},headers=hr)).status_code == 403
        assert (await c.post("/api/attendance/demo-enroll",json={"consent":False,"avatar":"sample-a"},headers=employee)).status_code == 422
        assert (await c.post("/api/attendance/demo-enroll",json={"consent":True,"avatar":"sample-a","photo":"not allowed"},headers=employee)).status_code == 422
        assert (await c.post("/api/attendance/demo-enroll",json={"consent":True,"avatar":"sample-a"},headers=employee)).status_code == 200
        assert (await c.post("/api/attendance/demo-enroll",json={"consent":True,"avatar":"sample-b"},headers=employee)).status_code == 409
        for rejected, status in [({"avatar":"sample-b"},403),({"position":"outside"},403),({"position":"boundary"},400),({"lat":0},422)]:
            r = await c.post("/api/attendance/demo-check-in",json={**sample,**rejected},headers=employee)
            assert r.status_code == status, r.text
        assert not await db.attendance.find_one({})
        r = await c.post("/api/attendance/demo-check-in",json=sample,headers=employee)
        assert r.status_code == 200 and r.json()["simulated"], r.text
        assert (await c.post("/api/attendance/demo-check-in",json=sample,headers=employee)).status_code == 409
        assert not await db.face_templates.find_one({})
        row = await db.attendance.find_one({})
        assert row["source"] == "demo-simulated" and not {"accuracyM","distanceM","face_similarity","face_verified"} & set(row)
        print("PASS: no camera/GPS/CSV ingestion, synthetic check-in only")
        me = (await c.get("/api/auth/me", headers=employee)).json()
        create = {"full_name": "Demo QA", "email":"qa@example.com", "code":"DEMO-002","join_date":"2026-01-01","basic_salary":50000}
        for invalid_fields in ({"email":"someone@real-domain.com"},{"phone":"99999999999"}, {"address":"not allowed"}, {"gender":"not allowed"}, {"full_name":"Not a demo"}):
            r = await c.post("/api/employees", json={**create,**invalid_fields}, headers=admin)
            assert r.status_code == 422, r.text
        assert (await c.post("/api/employees",json=create,headers=hr)).status_code == 403
        r = await c.post("/api/employees", json=create, headers=admin)
        assert r.status_code == 200, r.text
        other_id = r.json()["employee_id"]
        assert (await c.get("/api/employees/"+other_id, headers=employee)).status_code == 403
        assert (await c.put("/api/employees/"+me["id"], json={"phone":"not allowed"}, headers=employee)).status_code == 422
        assert (await c.post("/api/admin/users",headers=admin,json={"email":"someone@real-domain.com","role":"hr","password":secrets.token_urlsafe(24)})).status_code == 422
        settings = (await c.get("/api/admin/settings", headers=admin)).json()
        assert (await c.put("/api/admin/settings",json={**settings,"office_lat":1.0},headers=admin)).status_code == 422
        assert (await c.put("/api/admin/settings",json={**settings,"office_lat":0.001,"radius_m":300},headers=hr)).status_code == 403
        changed = await c.put("/api/admin/settings",json={**settings,"office_lat":0.001,"radius_m":300},headers=admin)
        assert changed.status_code == 200, changed.text
        assert (await c.get("/api/attendance/policy",headers=employee)).json()["radius"] == 300
        print("PASS: admin-only provisioning and fictional geofence, no contacts/location, employee scope")
        run_id = ObjectId()
        await db.payroll_runs.insert_one({"_id":run_id,"month":"2026-01","status":"draft"})
        await db.payslips.insert_one({"employee_id":me["id"],"month":"2026-01","run_id":str(run_id),"net":1234})
        assistant = await c.post("/api/ai/chat",json={"message":"my payslip"},headers=employee)
        assert assistant.status_code == 200 and assistant.json()["ai"] is False
        assert "1234" not in assistant.json()["answer"] and "No payslip" in assistant.json()["answer"], assistant.text
        assert not await db.ai_logs.find_one({})
        print("PASS: offline role-scoped assistant never exposes payroll drafts or stores prompts")
        # Resetting a user invalidates the old JWT before the temporary password can be changed.
        hr_id = (await c.get("/api/auth/me", headers=hr)).json()["id"]
        reset = await c.post(f"/api/admin/users/{hr_id}/reset", headers=admin)
        assert reset.status_code == 200, reset.text
        assert (await c.get("/api/auth/me",headers=hr)).status_code == 401
        temp = await c.post("/api/auth/login",json={"email":"hr@example.com","password":reset.json()["temp_password"]})
        ht = {"Authorization":"Bearer "+temp.json()["token"]}
        changed = await c.post("/api/auth/change-password",json={"new_password":secrets.token_urlsafe(24)},headers=ht)
        assert changed.status_code == 200 and changed.json()["token"], changed.text
        assert (await c.get("/api/auth/me", headers=ht)).status_code == 401
        assert (await c.get("/api/auth/me",headers={"Authorization":"Bearer "+changed.json()["token"]})).status_code == 200
        hr = {"Authorization":"Bearer "+changed.json()["token"]}
        profile = "/api/attendance/faces/" + me["id"]
        assert (await c.get(profile,headers=hr)).json() == {"enrolled":True,"simulated":True}
        assert (await c.delete(profile,headers=hr)).status_code == 403
        assert (await c.delete(profile,headers=admin)).status_code == 200
        assert (await c.get("/api/auth/me",headers=employee)).status_code == 401
        employee = await login("employee")
        assert (await c.get("/api/auth/me",headers=employee)).json()["must_enroll_face"]
        print("PASS: admin-only enrollment reset, JWT revocation, and forced reenrollment")
        before = await db.users.find_one({"role":"admin"})
        await seed_demo(db)
        after = await db.users.find_one({"role":"admin"})
        assert before["passwordHash"] == after["passwordHash"]
        bad = AsyncMongoMockClient().hcm_demo
        await bad.employees.insert_one({"fictional_test_marker":True})
        try:
            await seed_demo(bad)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Populated non-demo database must be rejected")
        assert not await bad.users.find_one({})
        print("PASS: idempotent bootstrap, refuses populated non-demo databases")
    print("All hosted demo integration checks passed.")

asyncio.run(main())
