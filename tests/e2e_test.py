"""HCM Lite — end-to-end test of the full judging flow (fresh install → payroll → AI).

Run:
  1. Start the backend:  cd backend && uvicorn app.main:app --port 8000
  2. Run this script:    python tests/e2e_test.py     (needs: pip install httpx)

IMPORTANT: run it against a FRESH database (no company set up yet) —
it performs the first-run setup itself. It makes ~88 assertions and uses
live AI calls (Groq) for the M8 checks. Exit code 0 = all green.
"""
import asyncio, io, sys
import httpx
import os, textwrap
from pathlib import Path

offline = "--offline" in sys.argv
if not offline:
    raise SystemExit("Run offline against a clean mocked database; use --faces with consented local test images for model inference.")
options = {}
if offline:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    os.environ.update(MONGO_URL="mongodb://localhost/test", JWT_SECRET="test-only", AI_API_KEY="", REQUIRE_FACE="false")
    from mongomock_motor import AsyncMongoMockClient
    import app.database as database
    database.db = AsyncMongoMockClient().test
    from app.main import app
    if "--faces" not in sys.argv:
        import types
        from fastapi import HTTPException
        fixture_face = types.ModuleType("app.face")
        fixture_face.VERSION = "synthetic-test-engine"
        def fake_enroll(employee_id, photos):
            if not all(p.startswith(b"matching") for p in photos):
                raise HTTPException(422, "Synthetic mismatch")
            return "fictional-" + employee_id
        def fake_verify(employee_id, token, photo):
            assert token == "fictional-" + employee_id
            if photo == b"two-faces":
                raise HTTPException(422, "Synthetic invalid photo")
            return 0.9 if photo == b"matching-check" else 0.1
        fixture_face.enroll, fixture_face.verify = fake_enroll, fake_verify
        sys.modules["app.face"] = fixture_face
    # Keep the October payroll and November leave fixtures reproducible.
    from datetime import date, datetime
    class FixtureDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 10, 29)

    class FixtureTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 29, 9, 0, tzinfo=tz)

    for name, module in list(sys.modules.items()):
        if name.startswith("app.routers.") or name == "app.rules":
            if getattr(module, "date", None) is date:
                module.date = FixtureDate
            if getattr(module, "datetime", None) is datetime:
                module.datetime = FixtureTime
    options["transport"] = httpx.ASGITransport(app=app)

BASE = "http://localhost:8000"
PASS, FAIL = 0, 0
def ok(name, cond=True, extra=""):
    global PASS, FAIL
    if cond: PASS += 1; print(f"  PASS  {name}")
    else: FAIL += 1; print(f"  FAIL  {name} {extra}")

async def main():
    global PASS, FAIL
    if offline:
        await database.db.attendance.create_index([("employee_id", 1), ("date", 1)], unique=True)
    async with httpx.AsyncClient(base_url=BASE, timeout=60, **options) as c:
        # ---------- M1 first-run setup ----------
        r = await c.get("/api/setup/status"); ok("setup status false", r.json()["setupComplete"] is False)
        r = await c.post("/api/setup", json={"company_name": "Test Corp", "admin_email": "admin@t.com",
            "admin_password": "admin123", "office_lat": 24.8607, "office_lng": 67.0011, "radius_m": 150})
        ok("POST /setup", r.status_code == 200, r.text)
        r = await c.get("/api/setup/status"); ok("setup status true", r.json()["setupComplete"] is True)
        r = await c.post("/api/setup", json={"company_name": "x", "admin_email": "a@b.com",
            "admin_password": "admin123", "office_lat": 1, "office_lng": 1, "radius_m": 150})
        ok("second setup rejected", r.status_code == 400)

        # ---------- M1 login ----------
        r = await c.post("/api/auth/login", json={"email": "admin@t.com", "password": "wrong"})
        ok("bad login 401", r.status_code == 401)
        r = await c.post("/api/auth/login", json={"email": "admin@t.com", "password": "admin123"})
        ok("admin login", r.status_code == 200 and r.json()["role"] == "admin", r.text)
        AT = {"Authorization": f"Bearer {r.json()['token']}"}
        r = await c.get("/api/auth/me", headers=AT); ok("admin /me", r.json()["role"] == "admin")

        # ---------- M2 org setup ----------
        for name in ["IT", "Operations"]:
            r = await c.post("/api/admin/departments", json={"name": name}, headers=AT)
            ok(f"create dept {name}", r.status_code == 200, r.text)
        for name in ["Developer", "Manager"]:
            r = await c.post("/api/admin/designations", json={"name": name}, headers=AT)
            ok(f"create desig {name}", r.status_code == 200, r.text)
        r = await c.get("/api/admin/departments", headers=AT)
        DEPS = {d["name"]: d["id"] for d in r.json()}
        r = await c.get("/api/admin/designations", headers=AT)
        DES = {d["name"]: d["id"] for d in r.json()}
        r = await c.post("/api/admin/holidays", json={"date": "2026-11-05", "name": "Test Holiday"}, headers=AT)
        ok("create holiday", r.status_code == 200, r.text)
        r = await c.get("/api/admin/leave-types", headers=AT)
        ok("leave types seeded", len(r.json()) >= 4, r.text)
        r = await c.get("/api/admin/settings", headers=AT)
        ok("settings readable", r.json()["company_name"] == "Test Corp", r.text)
        r = await c.put("/api/admin/settings", json={"company_name": "Test Corp Renamed",
            "office_start": "09:00", "grace_minutes": 15, "weekend": "Sat-Sun",
            "office_lat": 24.8607, "office_lng": 67.0011, "radius_m": 150}, headers=AT)
        ok("settings update", r.status_code == 200, r.text)

        # ---------- M1 HR login ----------
        r = await c.post("/api/admin/users", json={"email": "hr@t.com", "role": "hr", "password": "hrpass1"}, headers=AT)
        ok("create HR login", r.status_code == 200, r.text)
        r = await c.post("/api/auth/login", json={"email": "hr@t.com", "password": "hrpass1"})
        ok("HR login", r.status_code == 200 and r.json()["role"] == "hr")
        HT = {"Authorization": f"Bearer {r.json()['token']}"}
        r = await c.get("/api/employees", headers=HT)
        ok("temporary account restricted", r.status_code == 403)
        r = await c.post("/api/auth/change-password", json={"new_password": "hrpass2"}, headers=HT)
        ok("HR changes initial password", r.status_code == 200)
        old_HT = HT
        HT = {"Authorization": f"Bearer {r.json()['token']}"}
        r = await c.get("/api/auth/me", headers=old_HT)
        ok("old HR token revoked after password change", r.status_code == 401)
        r = await c.post("/api/auth/login", json={"email": "hr@t.com", "password": "wrong"})
        ok("HR wrong password 401", r.status_code == 401, r.text)

        # ---------- M3 register employees ----------
        emps = []
        for i, (nm, sal) in enumerate([("Ali Raza", 100000), ("Sara Khan", 120000)]):
            r = await c.post("/api/employees", json={"full_name": nm, "email": f"emp{i}@t.com",
                "code": f"EMP{i+1}", "department_id": DEPS["IT"], "designation_id": DES["Developer"],
                "join_date": "2026-10-01"},
                headers=AT)
            if i == 0: initial_password = r.json()["temp_password"]
            ok(f"register {nm}", r.status_code == 200 and r.json().get("temp_password"), r.text)
            emps.append(r.json())
            assert (await c.put("/api/payroll/structure/"+r.json()["employee_id"],json={"basic":sal},headers=HT)).status_code==200
        r = await c.get("/api/employees?q=ali&page=1&limit=20", headers=HT)
        ok("search paging shape", r.json()["total"] == 1 and r.json()["items"][0]["full_name"] == "Ali Raza", r.text)
        r = await c.get("/api/employees?q=&page=1&limit=20", headers=HT)
        ok("list all", r.json()["total"] == 2)
        r = await c.post("/api/employees", json={"full_name": "X", "email": "emp0@t.com",
            "code": "EMP1", "department_id": DEPS["IT"], "designation_id": DES["Developer"],
            "join_date": "2026-10-01", "basic_salary": 1}, headers=HT)
        ok("HR cannot create employee account", r.status_code == 403)

        # CSV dry-run (one good + one bad row)
        csv = ("full_name,email,code,department,designation,join_date\n"
               "Hassan Ali,hassan@t.com,EMP9,IT,Developer,2026-10-01\n"
               "Bad Row,bad-email,EMP10,IT,Developer,2026-13-45\n")
        r = await c.post("/api/employees/import?dry_run=true",
                         files={"file": ("t.csv", io.BytesIO(csv.encode()), "text/csv")}, headers=AT)
        j = r.json()
        ok("csv dry-run", r.status_code == 200 and j["valid"] == 1 and len(j["errors"]) == 1, r.text)
        ok("csv errors detailed", "email" in j["errors"][0]["errors"][0] or "join_date" in j["errors"][0]["errors"][0], str(j))
        r = await c.post("/api/employees/import?dry_run=false",
                         files={"file": ("t.csv", io.BytesIO(csv.encode()), "text/csv")}, headers=AT)
        ok("csv import created 1", r.json()["created"] == 1, r.text)
        imported=(await c.get("/api/employees?q=hassan",headers=HT)).json()["items"][0]["id"]
        ok("HR sets imported salary",(await c.put("/api/payroll/structure/"+imported,json={"basic":90000},headers=HT)).status_code==200)
        ok("Admin cannot export private HR records",(await c.get("/api/employees/export",headers=AT)).status_code==403)
        r = await c.get("/api/employees/export", headers=HT)
        ok("csv export", r.status_code == 200 and "Hassan" in r.text)

        # ---------- M1 employee first sign-in ----------
        r = await c.post("/api/auth/login", json={"email": "emp0@t.com", "password": initial_password})
        j = r.json()
        ok("employee login + must change", r.status_code == 200 and j["must_change_password"] is True, r.text)
        ET = {"Authorization": f"Bearer {j['token']}"}
        r = await c.post("/api/auth/change-password", json={"new_password": "newpass1"}, headers=ET)
        ok("change password", r.status_code == 200, r.text)
        r = await c.post("/api/auth/login", json={"email": "emp0@t.com", "password": "newpass1"})
        j = r.json(); ET = {"Authorization": f"Bearer {j['token']}"}
        ok("relogin without flag", j["must_change_password"] is False)

        # Employee enrollment mandatory; exercise synthetic test engine by default.
        ok("first login requires enrollment", j["must_enroll_face"] is True)
        r = await c.get("/api/employees", headers=ET)
        ok("unenrolled employee blocked", r.status_code == 403)
        position = dict(lat=24.8607, lng=67.0011, accuracyM=10)
        url = "/api/attendance/enroll-face"
        reset_url = "/api/attendance/faces/" + emps[0]["employee_id"]
        if "--faces" in sys.argv:
            from cryptography.fernet import Fernet
            from app.config import settings
            settings.FACE_TEMPLATE_KEY = Fernet.generate_key().decode()
            root = Path(__file__).resolve().parents[1] / ".deps/faces"
            def sample(n):
                return (n, (root / n).read_bytes(), "image/jpeg")
            files = [("images", sample(n)) for n in ("enroll-1.jpg", "enroll-2.jpg", "enroll-3.jpg")]
            mismatch = files[:2] + [("images", sample("other.jpg"))]
            matching, other, two = sample("verify.jpg"), sample("other.jpg"), sample("two-faces.jpg")
        else:
            def sample(n):
                return (n+".jpg", n.encode(), "image/jpeg")
            files = [("images", sample(n)) for n in ("matching-1","matching-2","matching-3")]
            mismatch = files[:2]+[("images", sample("other"))]
            matching, other, two = sample("matching-check"), sample("other"), sample("two-faces")
        for actor, consent, samples, wanted in [
            (AT, True, files, 403), (HT, True, files, 403),
            (ET, False, files, 422), (ET, True, mismatch, 422),
            (ET, True, files, 200), (ET, True, files, 409),
        ]:
            r = await c.post(url, headers=actor, files=samples, data={"consent": str(consent)})
            ok(f"mandatory self enrollment {wanted}", r.status_code == wanted, r.text)
        r = await c.get(reset_url, headers=HT)
        ok("HR enrollment status only", r.status_code == 200 and r.json()["enrolled"])
        r = await c.delete(reset_url, headers=HT)
        ok("HR cannot reset enrollment", r.status_code == 403)

        # employee scope
        r = await c.get("/api/employees", headers=ET)
        ok("employee sees only self", r.json()["total"] == 1 and r.json()["items"][0]["code"] == "EMP1", r.text)
        other_id = None
        r = await c.get("/api/employees?q=sara", headers=HT)
        other_id = r.json()["items"][0]["id"]
        r = await c.get(f"/api/employees/{other_id}", headers=ET)
        ok("employee blocked from other profile", r.status_code == 403, r.text)
        admin_view=(await c.get("/api/employees/"+other_id,headers=AT)).json()
        ok("Admin account view redacts private fields",not {"salary","phone","address","gender","join_date"}&set(admin_view))
        ok("Admin cannot edit HR profile",(await c.put("/api/employees/"+other_id,json={"full_name":"No"},headers=AT)).status_code==403)
        ok("HR cannot desync linked identity",(await c.put("/api/employees/"+other_id,json={"email":"other@t.com"},headers=HT)).status_code==403)
        ok("HR can edit routine profile",(await c.put("/api/employees/"+other_id,json={"phone":"test"},headers=HT)).status_code==200)
        ok("Employee cannot update another profile",(await c.put("/api/employees/"+other_id,json={"phone":"test"},headers=ET)).status_code==403)
        r = await c.get("/api/admin/settings", headers=ET)
        ok("employee blocked from settings", r.status_code == 403)
        r = await c.get("/api/admin/users", headers=ET)
        ok("employee blocked from users", r.status_code == 403)
        r = await c.post("/api/payroll/run", json={"month": "2026-10"}, headers=ET)
        ok("employee blocked from payroll", r.status_code == 403)

        # ---------- M4 mandatory camera + geofence ----------
        r = await c.get("/api/attendance/today", headers=ET); ok("today null initially", r.json() is None, r.text)
        r = await c.post("/api/attendance/check-in", headers=ET, json=position)
        ok("no GPS-only fallback", r.status_code == 403, r.text)
        for photo, gps, wanted in [
            (matching, {**position,"lat":25}, 403),
            (matching, {**position,"accuracyM":180}, 400),
            (matching, {**position,"accuracyM":0}, 400),
            (two, position, 422), (other, position, 403), (matching, position, 200),
        ]:
            r = await c.post("/api/attendance/check-in-camera", headers=ET, data=gps, files={"image":photo})
            ok(f"camera + zone gate {wanted}", r.status_code == wanted, r.text)
        r = await c.get("/api/attendance/today", headers=ET)
        ok("today has check_in", r.json()["check_in"] is not None)
        r = await c.post("/api/attendance/check-in-camera", headers=ET, data=position, files={"image":matching})
        ok("duplicate camera check-in rejected", r.status_code == 409)
        # correction flow
        r = await c.post("/api/attendance/corrections", json={"date": "2026-10-26",
            "check_in": "08:45", "check_out": "17:30", "reason": "Forgot to check in"}, headers=ET)
        ok("correction request", r.status_code == 200, r.text)
        cid = r.json()["id"]
        r = await c.get("/api/attendance/corrections", headers=HT)
        ok("HR sees corrections", len(r.json()) == 1, r.text)
        for actor,name in [(AT,"Admin"),(ET,"employee")]:
            ok(name+" cannot see corrections inbox",(await c.get("/api/attendance/corrections",headers=actor)).status_code==403)
            ok(name+" cannot decide corrections",(await c.post(f"/api/attendance/corrections/{cid}/decide",json={"decision":"approved"},headers=actor)).status_code==403)
        r = await c.post(f"/api/attendance/corrections/{cid}/decide",
                         json={"decision": "approved", "comment": "ok"}, headers=HT)
        ok("approve correction", r.status_code == 200, r.text)
        r = await c.get("/api/attendance/me", headers=ET)
        ok("correction created record", any(x["date"] == "2026-10-26" for x in r.json()), r.text)

        # ---------- M5 leave ----------
        r = await c.get("/api/leave/types", headers=ET); ok("leave types for emp", len(r.json()) >= 4)
        r = await c.get("/api/leave/balance", headers=ET)
        bal = r.json(); ok("balance shape", any(b["type"] == "Casual" for b in bal), r.text)
        r = await c.post("/api/leave/apply", json={"leave_type_id": bal[0]["leave_type_id"],
            "start_date": "2026-11-02", "end_date": "2026-11-05", "reason": "wedding"}, headers=ET)
        ok("apply leave (Nov 5 is a holiday -> 3 wd)", r.status_code == 200 and r.json()["days"] == 3, r.text)
        lid = r.json()["id"]
        r = await c.post("/api/leave/apply", json={"leave_type_id": bal[0]["leave_type_id"],
            "start_date": "2026-11-03", "end_date": "2026-11-04", "reason": "dup"}, headers=ET)
        ok("overlap 422", r.status_code == 422, r.text)
        r = await c.post("/api/leave/apply", json={"leave_type_id": bal[0]["leave_type_id"],
            "start_date": "2026-11-09", "end_date": "2026-11-09", "reason": "sat"}, headers=ET)
        # 2026-11-09 is a Monday — should succeed; test weekend-only separately
        ok("single day leave", r.status_code == 200, r.text)
        rejected_id = r.json()["id"]
        r = await c.post("/api/leave/apply", json={"leave_type_id": bal[0]["leave_type_id"],
            "start_date": "2026-11-07", "end_date": "2026-11-08", "reason": "weekend"}, headers=ET)
        ok("weekend-only 422", r.status_code == 422, r.text)
        r = await c.get("/api/leave/inbox", headers=ET)
        ok("Employee cannot see leave inbox", r.status_code == 403)
        for decision in ("approved", "rejected"):
            r = await c.post(f"/api/leave/{lid}/decide",json={"decision":decision},headers=ET)
            ok(f"Employee cannot decide leave ({decision})",r.status_code==403)
        ok("Admin sees shared leave inbox",(await c.get("/api/leave/inbox",headers=AT)).status_code==200)
        r = await c.delete(f"/api/leave/{lid}", headers=AT)
        ok("Admin cannot bypass leave decision by cancellation", r.status_code == 403)
        r = await c.delete(f"/api/leave/{lid}", headers=HT)
        ok("HR must decide, not cancel employee leave", r.status_code == 403)
        r = await c.get("/api/leave/inbox", headers=HT)
        ok("HR inbox", len(r.json()) >= 2, r.text)
        r = await c.post(f"/api/leave/{lid}/decide", json={"decision": "approved", "comment": "enjoy"}, headers=HT)
        ok("HR approves", r.status_code == 200, r.text)
        r = await c.post(f"/api/leave/{rejected_id}/decide", json={"decision":"rejected","comment":"Not available"}, headers=HT)
        ok("HR rejects", r.status_code == 200, r.text)
        sick=next(b["leave_type_id"] for b in bal if b["type"]=="Sick")
        for d,decision in [("2026-11-16","approved"),("2026-11-17","rejected")]:
            r=await c.post("/api/leave/apply",json={"leave_type_id":sick,"start_date":d,"end_date":d},headers=ET)
            decision_id=r.json()["id"]
            r=await c.post(f"/api/leave/{decision_id}/decide",json={"decision":decision},headers=AT)
            ok("Admin "+decision,r.status_code==200,r.text)
            ok("HR cannot overwrite Admin decision",(await c.post(f"/api/leave/{decision_id}/decide",json={"decision":"approved"},headers=HT)).status_code==422)

        r = await c.post(f"/api/leave/{lid}/decide", json={"decision":"rejected"}, headers=HT)
        ok("Decided leave cannot be overwritten", r.status_code == 422)
        r = await c.get("/api/leave/my",headers=ET)
        ok("Employee sees both own decisions", {x["status"] for x in r.json()} >= {"approved","rejected"})
        r = await c.post("/api/leave/apply", json={"leave_type_id":bal[0]["leave_type_id"],"start_date":"2026-11-12","end_date":"2026-11-12"},headers=ET)
        own_id=r.json()["id"]
        r = await c.delete(f"/api/leave/{own_id}",headers=ET)
        ok("Employee can cancel their own pending leave",r.status_code==200)
        r = await c.get("/api/leave/balance", headers=ET)
        used = [b for b in r.json() if b["type"] == "Annual"][0]["used"]
        ok("balance updated", used == 3, r.text)
        r = await c.post("/api/leave/apply", json={"leave_type_id": bal[0]["leave_type_id"],
            "start_date": "2026-11-10", "end_date": "2026-11-30", "reason": "long"}, headers=ET)
        ok("over-balance 422", r.status_code == 422, r.text)
        r = await c.get("/api/notifications", headers=ET)
        ok("leave notification", any("Leave approved" in n["title"] for n in r.json()), r.text)

        # ---------- M4 HR board + summary ----------
        r = await c.get("/api/attendance/board?date=2026-10-27", headers=HT)
        ok("board rows", len(r.json()) >= 3, r.text)
        r = await c.get("/api/attendance/summary", headers=HT)
        j = r.json(); ok("summary kpis", j["headcount"] >= 3 and "pending_leaves" in j, r.text)
        r = await c.get("/api/attendance/late-comers", headers=HT)
        ok("late-comers list", r.status_code == 200, r.text)

        ok("Admin cannot see individual attendance board",(await c.get("/api/attendance/board?date=2026-10-27",headers=AT)).status_code==403)
        ok("Admin cannot see named latecomers",(await c.get("/api/attendance/late-comers",headers=AT)).status_code==403)
        ok("Admin retains aggregate attendance",(await c.get("/api/attendance/summary",headers=AT)).status_code==200)
        # ---------- M6 payroll ----------
        r = await c.get("/api/payroll/structure/" + other_id, headers=HT)
        ok("get structure", r.status_code == 200 and r.json()["basic"] == 120000, r.text)
        r = await c.put("/api/payroll/structure/" + other_id, json={"basic": 150000}, headers=HT)
        ok("update structure", r.status_code == 200, r.text)
        r = await c.post("/api/payroll/run", json={"month": "2026-10"}, headers=HT)
        ok("create run", r.status_code == 200 and r.json()["count"] >= 3, r.text)
        run_id = r.json()["id"]
        r = await c.get(f"/api/payroll/run/{run_id}", headers=HT)
        det = r.json()
        ok("run detail payslips", det["status"] == "draft" and len(det["payslips"]) >= 3, r.text)
        slip = det["payslips"][0]
        ok("gross = 1.5 x basic", abs(slip["gross"] - slip["basic"] * 1.5) < 0.01, str(slip))
        revision=det["revision"]
        ok("Admin cannot read employee salary",(await c.get("/api/payroll/structure/"+other_id,headers=AT)).status_code==403)
        ok("Admin cannot edit employee salary",(await c.put("/api/payroll/structure/"+other_id,json={"basic":1},headers=AT)).status_code==403)
        ok("Admin cannot create payroll draft",(await c.post("/api/payroll/run",json={"month":"2026-10"},headers=AT)).status_code==403)
        ok("Admin cannot read individual draft slips",(await c.get(f"/api/payroll/run/{run_id}",headers=AT)).status_code==403)
        runs=(await c.get("/api/payroll/runs",headers=AT)).json()
        ok("Admin may review aggregate payroll totals",runs[0]["revision"]==revision and "payslips" not in runs[0])
        ok("Stale approval revision rejected",(await c.post(f"/api/payroll/run/{run_id}/finalize",headers=AT,json={"revision":revision+1})).status_code==409)
        r = await c.post(f"/api/payroll/run/{run_id}/finalize", headers=HT,json={"revision":revision})
        ok("HR cannot finalize", r.status_code == 403, r.text)
        r = await c.post(f"/api/payroll/run/{run_id}/finalize", headers=AT,json={"revision":revision})
        ok("admin finalize", r.status_code == 200, r.text)
        r = await c.post(f"/api/payroll/run/{run_id}/finalize", headers=AT,json={"revision":revision})
        ok("double finalize 422", r.status_code == 422, r.text)
        r = await c.post("/api/payroll/run", json={"month": "2026-10"}, headers=HT)
        ok("regenerate over finalized blocked", r.status_code == 422, r.text)
        r = await c.get("/api/payroll/my-payslips", headers=ET)
        ok("employee payslips", len(r.json()) >= 1 and r.json()[0]["net"] > 0, r.text)
        pid = r.json()[0]["id"]
        r = await c.get(f"/api/payroll/payslip/{pid}/pdf", headers=ET)
        ok("payslip PDF", r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:100])
        r = await c.get(f"/api/payroll/payslip/{pid}/pdf", headers=AT)
        ok("Admin cannot fetch individual PDF", r.status_code == 403)
        ok("HR may access finalized PDF",(await c.get(f"/api/payroll/payslip/{pid}/pdf",headers=HT)).status_code==200)

        # ---------- M7 analytics ----------
        r = await c.get("/api/analytics/hr", headers=HT)
        j = r.json(); ok("hr analytics", "kpi" in j and "trend" in j and "leave_utilization" in j, str(j)[:200])
        ok("attendance rate number", isinstance(j["kpi"]["attendance_rate"], (int, float)))
        r = await c.get("/api/analytics/hr?department=" + DEPS["IT"], headers=HT)
        ok("dept filter", r.status_code == 200, r.text)
        ok("Admin cannot load HR operational dashboard",(await c.get("/api/analytics/hr",headers=AT)).status_code==403)
        r = await c.get("/api/analytics/admin", headers=AT)
        j = r.json(); ok("admin analytics", j["kpi"]["headcount"] >= 3 and "headcount_by_dept" in j, str(j)[:200])
        r = await c.get("/api/analytics/admin", headers=HT)
        ok("HR blocked from admin analytics", r.status_code == 403)

        # ---------- M9 comms & audit ----------
        r = await c.post("/api/announcements", json={"title": "Office party", "body": "Friday 5pm"}, headers=AT)
        ok("post announcement", r.status_code == 200, r.text)
        r = await c.get("/api/announcements", headers=ET)
        ok("employee reads announcement", any(a["title"] == "Office party" for a in r.json()))
        r = await c.get("/api/admin/audit", headers=AT)
        j = r.json()
        ok("Audit response hides confidential values",all("before" not in item and "after" not in item for item in r.json()))
        ok("audit log entries", len(j) >= 5 and all("action" in a for a in j), str(len(j)))
        r = await c.get("/api/admin/audit", headers=HT)
        ok("HR blocked from audit", r.status_code == 403)

        if not offline:
            # ---------- M8 AI ----------
            r = await c.post("/api/ai/chat", json={"message": "How many active employees are there?"}, headers=HT)
            j = r.json()
            ok("AI chat answers from tools", r.status_code == 200 and j.get("tools_used"), r.text[:300])
            print("       AI:", (j.get("answer") or "")[:220].replace("\n", " "))
            r = await c.post("/api/ai/chat", json={"message": "What is Sara Khan's salary?"}, headers=ET)
            j = r.json()
            ans = (j.get("answer") or "").lower()
            ok("AI refuses colleague salary to employee", r.status_code == 200 and
               ("sorry" in ans or "can't" in ans or "cannot" in ans or "not allowed" in ans or "refuse" in ans or "only" in ans),
               r.text[:300])
            print("       AI:", (j.get("answer") or "")[:220].replace("\n", " "))
            r = await c.post("/api/ai/chat", json={"message": "How many sick leaves do I have left this year?"}, headers=ET)
            j = r.json()
            ok("AI own balance", r.status_code == 200 and ("sick" in (j.get("answer") or "").lower() or j.get("tools_used")), r.text[:300])
            print("       AI:", (j.get("answer") or "")[:220].replace("\n", " "))
            r = await c.post("/api/ai/smart-leave", json={"text": "I need next Monday and Tuesday off for my sister's wedding"}, headers=ET)
            j = r.json()
            ok("smart leave JSON", r.status_code == 200 and j.get("start_date") and j.get("leave_type_id"), r.text[:300])
            print("       JSON:", j)
            r = await c.post("/api/ai/summary", json={"kpi": {"headcount": 3, "attendance_rate": 92.5,
                "late_pct": 8, "absenteeism": 5, "pending_leaves": 1}}, headers=HT)
            j = r.json()
            ok("AI summary bullets", r.status_code == 200 and 1 <= len(j.get("bullets", [])) <= 5, r.text[:300])
            print("       BULLETS:", j.get("bullets"))
            r = await c.post("/api/ai/summary", json={"kpi": {"headcount": 3}}, headers=ET)
            ok("employee blocked from summary", r.status_code == 403)
            r = await c.get("/api/ai/logs", headers=AT)
            ok("ai logs recorded", len(r.json()) >= 4, r.text[:200])

        # ---------- RBAC extras ----------
        r = await c.delete(reset_url, headers=AT)
        ok("Admin resets enrollment", r.status_code == 200)
        r = await c.get("/api/auth/me", headers=ET)
        ok("employee old token revoked after reset", r.status_code == 401)
        r = await c.post("/api/admin/users", json={"email": "x@y.com", "role": "hr", "password": "pass123"}, headers=HT)
        ok("HR cannot create users", r.status_code == 403)
        r = await c.post("/api/admin/departments", json={"name": "Nope"}, headers=HT)
        ok("HR cannot create departments", r.status_code == 403)

    print(f"\n===== RESULT: {PASS} passed, {FAIL} failed =====")
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
