import calendar
import hashlib
from pymongo.errors import DuplicateKeyError
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from bson import ObjectId
from app.database import db
from app.deps import current_user, role_required
from app.rules import get_settings, working_days, holiday_dates, is_weekend
from app.audit import log_audit

router = APIRouter(prefix="/api/payroll", tags=["payroll"])

def _oid(s):
    return ObjectId(s) if ObjectId.is_valid(s) else None

# ------------------------------------------------------------- structures

@router.get("/structure/{emp_id}")
async def get_structure(emp_id: str, user=Depends(role_required("hr"))):
    e = await db.employees.find_one({"_id": _oid(emp_id)}) if _oid(emp_id) else None
    if not e:
        raise HTTPException(404, "Not found")
    basic = e.get("salary", {}).get("basic", 0)
    return {"basic": basic, "hra": round(basic * 0.4, 2), "medical": round(basic * 0.1, 2),
            "gross": round(basic * 1.5, 2)}

class StructureIn(BaseModel):
    basic: float = Field(gt=0, allow_inf_nan=False)

@router.put("/structure/{emp_id}")
async def put_structure(emp_id: str, body: StructureIn, user=Depends(role_required("hr"))):
    if body.basic <= 0:
        raise HTTPException(422, "basic must be > 0")
    e = await db.employees.find_one({"_id": _oid(emp_id)}) if _oid(emp_id) else None
    if not e:
        raise HTTPException(404, "Not found")
    before = e.get("salary", {})
    await db.employees.update_one({"_id": e["_id"]},
                                  {"$set": {"salary": {**before, "basic": body.basic}}})
    await log_audit(user, "update", "salary_structure", emp_id,
                    before=before, after={"basic": body.basic})
    return {"ok": True, "gross": round(body.basic * 1.5, 2)}

# ------------------------------------------------------------ tax & math

def annual_tax(annual: float) -> float:
    """Illustrative slabs: 0–600k; 5% to 1.2M; 30k+15% to 2.4M; 210k+25% to 3.6M; 510k+35% above."""
    if annual <= 600_000:
        return 0.0
    if annual <= 1_200_000:
        return (annual - 600_000) * 0.05
    if annual <= 2_400_000:
        return 30_000 + (annual - 1_200_000) * 0.15
    if annual <= 3_600_000:
        return 210_000 + (annual - 2_400_000) * 0.25
    return 510_000 + (annual - 3_600_000) * 0.35

async def _month_bounds(month: str):
    try:
        year, mon = map(int, month.split("-"))
        m_start = date(year, mon, 1)
        m_end = date(year, mon, calendar.monthrange(year, mon)[1])
    except Exception:
        raise HTTPException(422, "month must be YYYY-MM")
    return m_start, m_end

async def _compute_payslip(emp: dict, m_start: date, m_end: date, s: dict, holidays: set):
    basic = emp.get("salary", {}).get("basic", 0)
    if basic <= 0:
        return None
    try:
        join = date.fromisoformat(emp.get("join_date") or m_start.isoformat())
    except ValueError:
        join = m_start
    pay_start = max(m_start, join)
    if pay_start > m_end:
        return None  # joins after this month

    total_working = await working_days(m_start, m_end, s["weekend"], holidays)
    payable_working = await working_days(pay_start, m_end, s["weekend"], holidays)
    if total_working == 0:
        return None

    emp_id = str(emp["_id"])
    gross = basic * 1.5
    per_day = gross / total_working
    base_pay = per_day * payable_working

    leaves = [r async for r in db.leave_requests.find({
        "employee_id": emp_id, "status": "approved",
        "start_date": {"$lte": m_end.isoformat()},
        "end_date": {"$gte": pay_start.isoformat()},
    })]
    recs = {r["date"]: r async for r in db.attendance.find(
        {"employee_id": emp_id, "date": {"$gte": pay_start.isoformat(), "$lte": m_end.isoformat()}})}

    absent_days = unpaid_days = half_days = 0
    d = pay_start
    while d <= m_end:
        iso = d.isoformat()
        if not is_weekend(d, s["weekend"]) and iso not in holidays:
            covering = next((l for l in leaves if l["start_date"] <= iso <= l["end_date"]), None)
            rec = recs.get(iso)
            if covering:
                if covering.get("leave_type", {}).get("unpaid"):
                    unpaid_days += 1
            elif rec:
                if rec.get("status") == "half_day":
                    half_days += 1
            else:
                absent_days += 1
        d = date.fromordinal(d.toordinal() + 1)

    deduction = per_day * (absent_days + unpaid_days + 0.5 * half_days)
    tax = round(annual_tax(gross * 12) / 12, 2)
    net = round(base_pay - deduction - tax, 2)

    return {
        "employee_id": emp_id,
        "employee_name": emp.get("full_name", ""),
        "employee_code": emp.get("code", ""),
        "basic": round(basic, 2),
        "hra": round(basic * 0.4, 2),
        "medical": round(basic * 0.1, 2),
        "gross": round(gross, 2),
        "working_days": total_working,
        "payable_days": payable_working,
        "absent_days": absent_days,
        "unpaid_days": unpaid_days,
        "half_days": half_days,
        "deductions": round(deduction, 2),
        "tax": tax,
        "net": net,
    }

# ---------------------------------------------------------------- runs

def _run_pub(r: dict) -> dict:
    return {"id": str(r["_id"]), "month": r["month"], "status": r["status"],
            "total_gross": r.get("total_gross", 0), "total_net": r.get("total_net", 0), "revision":r.get("revision",0)}

@router.get("/runs")
async def runs(user=Depends(role_required("hr", "admin"))):
    return [_run_pub(r) async for r in db.payroll_runs.find().sort("month", -1)]

class RunIn(BaseModel):
    month: str

@router.post("/run")
async def create_run(body: RunIn, user=Depends(role_required("hr"))):
    m_start, m_end = await _month_bounds(body.month)
    existing = await db.payroll_runs.find_one({"month": body.month})
    if existing and existing["status"] == "finalized":
        raise HTTPException(422, "That month is finalized and locked")
    if existing and existing["status"] == "building":
        raise HTTPException(409, "A payroll draft is being generated")

    s = await get_settings()
    holidays = await holiday_dates()

    slips = []
    async for emp in db.employees.find({"status": "active"}).sort("full_name", 1):
        p = await _compute_payslip(emp, m_start, m_end, s, holidays)
        if p:
            slips.append(p)
    if not slips:
        raise HTTPException(422, "No employees with a salary structure to pay")

    total_gross = round(sum(p["gross"] for p in slips), 2)
    total_net = round(sum(p["net"] for p in slips), 2)

    # Claim the month before changing slips. The Admin can only finalize a completed
    # draft, never a partially rebuilt batch, and old approved revisions stay locked.
    if existing:
        run_id = existing["_id"]
        claim = await db.payroll_runs.update_one({"_id":run_id,"status":{"$in":["draft","failed"]}}, {"$set":{
            "status":"building","regenerated_at":datetime.utcnow(),"regenerated_by":str(user["_id"])}})
        if not claim.modified_count:
            raise HTTPException(409,"Payroll changed; reload and retry")
    else:
        run_id = ObjectId(hashlib.sha256(("hcm-payroll:"+body.month).encode()).hexdigest()[:24])
        try:
            await db.payroll_runs.insert_one({"_id":run_id,"month":body.month,"status":"building","revision":0,
                "created_by":str(user["_id"]),"created_at":datetime.utcnow()})
        except DuplicateKeyError:
            raise HTTPException(409,"Payroll changed; reload and retry")
    try:
        await db.payslips.delete_many({"run_id":str(run_id)})
        for p in slips:
            p.update({"run_id":str(run_id),"month":body.month,"created_at":datetime.utcnow()})
        await db.payslips.insert_many(slips)
        await db.payroll_runs.update_one({"_id":run_id,"status":"building"},{"$set":{
            "status":"draft","total_gross":total_gross,"total_net":total_net
        },"$inc":{"revision":1}})
    except Exception:
        await db.payroll_runs.update_one({"_id":run_id,"status":"building"},{"$set":{"status":"failed"}})
        raise HTTPException(503,"Payroll draft did not complete. HR must regenerate before approval.")
    await log_audit(user,"regenerate" if existing else "create","payroll_run",run_id,after={"month":body.month})
    return {"ok":True,"id":str(run_id),"status":"draft","count":len(slips)}

@router.get("/run/{run_id}")
async def run_detail(run_id: str, user=Depends(role_required("hr"))):
    r = await db.payroll_runs.find_one({"_id": _oid(run_id)}) if _oid(run_id) else None
    if not r:
        raise HTTPException(404, "Not found")
    slips = []
    async for p in db.payslips.find({"run_id": str(r["_id"])}).sort("employee_name", 1):
        p["_id"] = str(p["_id"])
        p.pop("run_id", None)
        slips.append(p)
    return {**_run_pub(r), "payslips": slips}

class ApprovalIn(BaseModel):
    revision: int = Field(ge=0)


@router.post("/run/{run_id}/finalize")
async def finalize(run_id: str, body: ApprovalIn, user=Depends(role_required("admin"))):
    r = await db.payroll_runs.find_one({"_id": _oid(run_id)}) if _oid(run_id) else None
    if not r:
        raise HTTPException(404, "Not found")
    if r["status"] != "draft":
        raise HTTPException(422, "Only completed draft runs can be finalized")
    if body.revision != r.get("revision",0):
        raise HTTPException(409,"Payroll has changed; review the latest totals before approving")
    query={"_id":r["_id"],"status":"draft"}
    if body.revision == 0:
        query["$or"]=[{"revision":0},{"revision":{"$exists":False}}]
    else:
        query["revision"]=body.revision
    result = await db.payroll_runs.update_one(query, {"$set": {
        "status": "finalized", "finalized_by": str(user["_id"]), "finalized_at": datetime.utcnow(),
    }})
    if not result.modified_count:
        raise HTTPException(422, "Payroll draft changed; refresh before approving")
    await log_audit(user, "finalize", "payroll_run", run_id,
                    before={"status": "draft"}, after={"status": "finalized", "month": r["month"]})

    async for p in db.payslips.find({"run_id": str(r["_id"])}, {"employee_id": 1}):
        u = await db.users.find_one({"employee_id": p["employee_id"]})
        if u:
            await db.notifications.insert_one({
                "user_id": str(u["_id"]),
                "title": f"Payslip {r['month']}",
                "body": f"Payroll for {r['month']} is finalized — your payslip is ready.",
                "read": False,
                "created_at": datetime.utcnow(),
            })
    return {"ok": True}

# ------------------------------------------------------------- payslips

@router.get("/my-payslips")
async def my_payslips(user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Employees only")
    finalized = [str(r["_id"]) async for r in db.payroll_runs.find({"status": "finalized"}, {"_id": 1})]
    if not finalized:
        return []
    out = []
    async for p in db.payslips.find({"employee_id": user.get("employee_id", ""),
                                     "run_id": {"$in": finalized}}).sort("month", -1):
        out.append({"id": str(p["_id"]), "month": p.get("month", ""),
                    "gross": p.get("gross", 0), "deductions": p.get("deductions", 0),
                    "tax": p.get("tax", 0), "net": p.get("net", 0)})
    return out

@router.get("/payslip/{payslip_id}/pdf")
async def payslip_pdf(payslip_id: str, user=Depends(role_required("hr", "employee"))):
    if not _oid(payslip_id):
        raise HTTPException(404, "Not found")
    p = await db.payslips.find_one({"_id": _oid(payslip_id)})
    if not p:
        raise HTTPException(404, "Not found")
    if user["role"] == "employee" and p.get("employee_id") != user.get("employee_id"):
        raise HTTPException(403, "Forbidden")
    run = await db.payroll_runs.find_one({"_id": _oid(p["run_id"])})
    if not run or run["status"] != "finalized":
        raise HTTPException(409, "Payslip not available until payroll is finalized")

    from app.pdf import make_payslip_pdf
    s = await get_settings()
    return make_payslip_pdf(p, s.get("company_name", "HCM Lite"))
