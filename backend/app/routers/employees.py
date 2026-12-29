import secrets
import re
import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query, File, UploadFile
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, date
from bson import ObjectId
from app.database import db
from app.config import settings
from app.demo import validate_demo_employee
from app.security import hash_pw
from app.deps import role_required, current_user, scope
from app.audit import log_audit

router = APIRouter(prefix="/api/employees", tags=["employees"])

class EmployeeIn(BaseModel):
    full_name: str
    email: EmailStr
    code: str
    department_id: str = ""
    designation_id: str = ""
    join_date: str
    basic_salary: float = Field(gt=0)
    phone: str = ""
    address: str = ""
    gender: str = ""

async def _dept_name(dep_id: str) -> str:
    if not dep_id:
        return ""
    try:
        d = await db.departments.find_one({"_id": ObjectId(dep_id)})
        return d["name"] if d else ""
    except Exception:
        return ""

async def _desig_name(des_id: str) -> str:
    if not des_id:
        return ""
    try:
        d = await db.designations.find_one({"_id": ObjectId(des_id)})
        return d["name"] if d else ""
    except Exception:
        return ""

def _public(e: dict) -> dict:
    return {
        "id": str(e["_id"]),
        "code": e.get("code", ""),
        "full_name": e.get("full_name", ""),
        "email": e.get("email", ""),
        "department": e.get("department", ""),
        "designation": e.get("designation", ""),
        "join_date": e.get("join_date", ""),
        "phone": e.get("phone", ""),
        "address": e.get("address", ""),
        "gender": e.get("gender", ""),
        "status": e.get("status", "active"),
        "salary": e.get("salary", {}),
    }

@router.post("")
async def create(body: EmployeeIn, user=Depends(role_required("hr", "admin"))):
    validate_demo_employee(body.model_dump())
    if await db.employees.find_one({"code": body.code}):
        raise HTTPException(400, "Code already exists")
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "Email already exists")

    department = await _dept_name(body.department_id)
    designation = await _desig_name(body.designation_id)

    emp = {
        "code": body.code,
        "full_name": body.full_name,
        "email": body.email.lower(),
        "department_id": body.department_id,
        "department": department,
        "designation_id": body.designation_id,
        "designation": designation,
        "join_date": body.join_date,
        "salary": {"basic": body.basic_salary},
        "phone": body.phone,
        "address": body.address,
        "gender": body.gender,
        "status": "active",
        "created_at": datetime.utcnow(),
    }
    r = await db.employees.insert_one(emp)
    emp_id = str(r.inserted_id)
    temp = secrets.token_urlsafe(16)

    await db.users.insert_one({
        "email": body.email.lower(),
        "passwordHash": hash_pw(temp),
        "role": "employee",
        "employee_id": emp_id,
        "employee_code": body.code,
        "active": True,
        "must_change_password": True,
    })
    return {"ok": True, "employee_id": emp_id, "temp_password": temp}

@router.get("")
async def list_emps(
    user=Depends(current_user),
    q: str = Query(""),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=500),
):
    query: dict = dict(scope(user))
    if user["role"] == "employee":
        if not user.get("employee_id"):
            return {"items": [], "total": 0}
        query = {"_id": ObjectId(user["employee_id"])}
    elif q:
        rx = re.compile(re.escape(q), re.IGNORECASE)
        query["$or"] = [{"full_name": rx}, {"email": rx}, {"code": rx}]

    total = await db.employees.count_documents(query)
    items = []
    cursor = db.employees.find(query).sort("full_name", 1).skip((page - 1) * limit).limit(limit)
    async for e in cursor:
        items.append(_public(e))
    return {"items": items, "total": total}

CSV_COLS = ["full_name", "email", "code", "department", "designation", "join_date", "basic_salary"]
EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

@router.post("/import")
async def import_csv(
    file: UploadFile = File(...),
    dry_run: bool = Query(True),
    user=Depends(role_required("hr", "admin")),
):
    """CSV import with dry-run error report: row + field + reason."""
    if settings.PUBLIC_DEMO:
        raise HTTPException(403, "CSV upload disabled in public demo")
    raw = await file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(413, "CSV exceeds 2 MB")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "File must be UTF-8 encoded CSV")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(422, "Empty CSV")
    missing = [c for c in CSV_COLS if c not in reader.fieldnames]
    if missing:
        raise HTTPException(422, f"Missing columns: {', '.join(missing)}")

    dept_names = {d["name"].lower(): str(d["_id"]) async for d in db.departments.find()}
    desig_names = {d["name"].lower(): str(d["_id"]) async for d in db.designations.find()}
    seen_codes, seen_emails = set(), set()
    errors, valid_rows = [], []

    for i, row in enumerate(reader, start=2):  # header = row 1
        row_errs = []
        for c in CSV_COLS:
            if not (row.get(c) or "").strip():
                row_errs.append(f"{c}: required")
        email = (row.get("email") or "").strip().lower()
        code = (row.get("code") or "").strip()
        if email and not EMAIL_RX.match(email):
            row_errs.append("email: invalid format")
        if email and (email in seen_emails or await db.users.find_one({"email": email})):
            row_errs.append("email: already exists")
        if code and (code in seen_codes or await db.employees.find_one({"code": code})):
            row_errs.append("code: already exists")
        dep = (row.get("department") or "").strip()
        if dep and dep.lower() not in dept_names:
            row_errs.append(f"department: unknown '{dep}'")
        des = (row.get("designation") or "").strip()
        if des and des.lower() not in desig_names:
            row_errs.append(f"designation: unknown '{des}'")
        jd = (row.get("join_date") or "").strip()
        if jd:
            try:
                date.fromisoformat(jd)
            except ValueError:
                row_errs.append("join_date: must be YYYY-MM-DD")
        sal = (row.get("basic_salary") or "").strip()
        if sal:
            try:
                if float(sal) <= 0:
                    row_errs.append("basic_salary: must be > 0")
            except ValueError:
                row_errs.append("basic_salary: must be a number")

        if row_errs:
            errors.append({"row": i, "errors": row_errs})
        else:
            seen_codes.add(code)
            seen_emails.add(email)
            valid_rows.append(row)

    if dry_run:
        return {"dry_run": True, "valid": len(valid_rows), "errors": errors, "created": 0}

    credentials = []
    created = 0
    for row in valid_rows:
        email = row["email"].strip().lower()
        code = row["code"].strip()
        dep = row["department"].strip()
        des = row["designation"].strip()
        emp = {
            "code": code,
            "full_name": row["full_name"].strip(),
            "email": email,
            "department_id": dept_names.get(dep.lower(), ""),
            "department": dep,
            "designation_id": desig_names.get(des.lower(), ""),
            "designation": des,
            "join_date": row["join_date"].strip(),
            "salary": {"basic": float(row["basic_salary"])},
            "phone": "", "address": "",
            "status": "active",
            "created_at": datetime.utcnow(),
        }
        temp = secrets.token_urlsafe(16)
        r = await db.employees.insert_one(emp)
        await db.users.insert_one({
            "email": email,
            "passwordHash": hash_pw(temp),
            "role": "employee",
            "employee_id": str(r.inserted_id),
            "employee_code": code,
            "active": True,
            "must_change_password": True,
        })
        credentials.append({"email": email, "password": temp})
        created += 1
    await log_audit(user, "csv_import", "employees", after={"created": created})
    return {"dry_run": False, "valid": len(valid_rows), "errors": errors, "created": created, "credentials": credentials}

@router.get("/export")
async def export_csv(user=Depends(role_required("hr", "admin"))):
    from fastapi.responses import StreamingResponse
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLS + ["phone", "address", "status"])
    async for e in db.employees.find().sort("full_name", 1):
        w.writerow([e.get("full_name", ""), e.get("email", ""), e.get("code", ""),
                    e.get("department", ""), e.get("designation", ""), e.get("join_date", ""),
                    e.get("salary", {}).get("basic", ""), e.get("phone", ""),
                    e.get("address", ""), e.get("status", "active")])
    buf.seek(0)
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=employees.csv"},
    )

@router.get("/{emp_id}")
async def get_emp(emp_id: str, user=Depends(current_user)):
    if not ObjectId.is_valid(emp_id):
        raise HTTPException(404, "Not found")
    if user["role"] == "employee" and user.get("employee_id") != emp_id:
        raise HTTPException(403, "Forbidden")
    e = await db.employees.find_one({"_id": ObjectId(emp_id)})
    if not e:
        raise HTTPException(404, "Not found")
    return _public(e)

@router.put("/{emp_id}")
async def update_emp(emp_id: str, body: dict, user=Depends(current_user)):
    if not ObjectId.is_valid(emp_id):
        raise HTTPException(404, "Not found")
    e = await db.employees.find_one({"_id": ObjectId(emp_id)})
    if not e:
        raise HTTPException(404, "Not found")

    # Employees may edit only their own phone & address
    if user["role"] == "employee":
        if user.get("employee_id") != emp_id:
            raise HTTPException(403, "Forbidden")
        allowed = {k: v for k, v in body.items() if k in ("phone", "address")}
    elif user["role"] in ("hr", "admin"):
        allowed = {k: v for k, v in body.items() if k in (
            "full_name", "phone", "address", "department_id", "designation_id",
            "join_date", "status", "email", "code", "gender",
        )}
        if "department_id" in allowed:
            allowed["department"] = await _dept_name(allowed.pop("department_id"))
        if "designation_id" in allowed:
            allowed["designation"] = await _desig_name(allowed.pop("designation_id"))
        if "email" in allowed:
            allowed["email"] = allowed["email"].lower()
        # status change ⇄ exit date (feeds attrition)
        if allowed.get("status") == "inactive" and not e.get("exit_date"):
            allowed["exit_date"] = datetime.utcnow().date().isoformat()
        if allowed.get("status") == "active":
            allowed["exit_date"] = None
    else:
        raise HTTPException(403, "Forbidden")

    if not allowed:
        raise HTTPException(422, "No editable fields")
    validate_demo_employee(allowed)
    await db.employees.update_one({"_id": ObjectId(emp_id)}, {"$set": allowed})
    return {"ok": True}
