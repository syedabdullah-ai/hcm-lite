"""Server-side dashboard aggregations — every number comes from the database."""
from datetime import date, datetime
from fastapi import APIRouter, Depends, Query
from app.database import db
from app.config import settings
from app.deps import role_required
from app.rules import get_settings, working_days, holiday_dates

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

def _parse(s: str, default: date) -> date:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        return default

async def _dept_employees(department: str = "") -> list[str]:
    """Employee ids, optionally filtered by department (id or name)."""
    q: dict = {"status": "active"}
    if department:
        q["$or"] = [{"department_id": department}, {"department": department}]
    return [str(e["_id"]) async for e in db.employees.find(q, {"_id": 1})]

async def _overlap_leave_days(emp_ids: list[str], frm: date, to: date, dept_types: dict = None) -> tuple[int, dict]:
    """Approved leave days inside [frm, to] (working days only), total and per type."""
    if not emp_ids:
        return 0, {}
    holidays = await holiday_dates()
    s = await get_settings()
    total, per_type = 0, {}
    async for r in db.leave_requests.find({
        "employee_id": {"$in": emp_ids},
        "status": "approved",
        "start_date": {"$lte": to.isoformat()},
        "end_date": {"$gte": frm.isoformat()},
    }):
        a = max(frm, _parse(r["start_date"], frm))
        b = min(to, _parse(r["end_date"], to))
        if b < a:
            continue
        d = await working_days(a, b, s["weekend"], holidays)
        total += d
        tname = r.get("leave_type", {}).get("name", "?")
        per_type[tname] = per_type.get(tname, 0) + d
    return total, per_type

@router.get("/hr")
async def hr_analytics(
    user=Depends(role_required("hr")),
    from_: str = Query("", alias="from"),
    to: str = Query(""),
    department: str = Query(""),
):
    today = date.today()
    frm = _parse(from_, today.replace(day=1))
    to_d = _parse(to, today)
    if to_d < frm:
        frm, to_d = to_d, frm

    s = await get_settings()
    holidays = await holiday_dates()
    emp_ids = await _dept_employees(department)
    headcount = len(emp_ids)

    # attendance records in range
    recs = [r async for r in db.attendance.find(
        {"employee_id": {"$in": emp_ids}, "date": {"$gte": frm.isoformat(), "$lte": to_d.isoformat()}})]
    by_status = {"present": 0, "late": 0, "half_day": 0, "missing_checkout": 0}
    for r in recs:
        st = r.get("status", "present")
        if st == "half_day":
            by_status["half_day"] += 1
        elif r.get("check_in") and not r.get("check_out") and r["date"] < today.isoformat():
            by_status["missing_checkout"] += 1
        elif st in ("present", "late"):
            by_status[st] += 1

    work_days = await working_days(frm, to_d, s["weekend"], holidays)
    expected = work_days * headcount
    leave_days, leave_by_type = await _overlap_leave_days(emp_ids, frm, to_d)
    on_leave = leave_days
    numerator = by_status["present"] + by_status["late"] + by_status["missing_checkout"] + 0.5 * by_status["half_day"]
    denom = max(expected - on_leave, 1)
    attendance_rate = round(numerator / denom * 100, 1)

    present_plus_late = by_status["present"] + by_status["late"]
    late_pct = round(by_status["late"] / present_plus_late * 100, 1) if present_plus_late else 0.0
    absent = max(expected - len(recs) - on_leave, 0)
    absenteeism = round(absent / max(expected, 1) * 100, 1)

    # trend: one bucket per working day in range (cap 31)
    trend = []
    days_list = []
    d = frm
    while d <= to_d:
        days_list.append(d)
        d = date.fromordinal(d.toordinal() + 1)
    for day in days_list[-31:]:
        iso = day.isoformat()
        if day.strftime("%a") in s["weekend"] or iso in holidays:
            continue
        c = {"present": 0, "late": 0, "absent": 0}
        for r in recs:
            if r["date"] == iso:
                if r.get("status") == "late":
                    c["late"] += 1
                else:
                    c["present"] += 1
        c["absent"] = max(headcount - c["present"] - c["late"], 0)
        trend.append({"date": iso, **c})

    # absenteeism by department (whole range)
    absenteeism_by_dept = []
    depts = await db.departments.find({}, {"name": 1}).to_list(length=200)
    for dep in depts:
        ids = [str(e["_id"]) async for e in db.employees.find(
            {"status": "active", "department_id": str(dep["_id"])}, {"_id": 1})]
        if not ids:
            absenteeism_by_dept.append({"department": dep["name"], "rate": 0.0})
            continue
        rec_n = await db.attendance.count_documents(
            {"employee_id": {"$in": ids}, "date": {"$gte": frm.isoformat(), "$lte": to_d.isoformat()}})
        lv, _ = await _overlap_leave_days(ids, frm, to_d)
        exp = work_days * len(ids)
        abs_n = max(exp - rec_n - lv, 0)
        absenteeism_by_dept.append({"department": dep["name"],
                                    "rate": round(abs_n / max(exp, 1) * 100, 1)})

    # leave utilization per type (approved days ÷ quota)
    leave_util = []
    async for t in db.leave_types.find():
        quota = None if t.get("unpaid") else t.get("quota", 0)
        used = leave_by_type.get(t["name"], 0)
        leave_util.append({
            "type": t["name"], "used": used, "quota": quota,
            "pct": None if not quota else round(used / (quota * max(headcount, 1)) * 100, 1),
        })

    # top 5 late-comers in range
    late_counts: dict = {}
    for r in recs:
        if r.get("status") == "late":
            late_counts[r["employee_id"]] = late_counts.get(r["employee_id"], 0) + 1
    top_late = []
    for eid, n in sorted(late_counts.items(), key=lambda x: -x[1])[:5]:
        e = await db.employees.find_one({"_id": __import__("bson").ObjectId(eid)})
        top_late.append({"employee_id": eid,
                         "employee_name": e.get("full_name", "") if e else "",
                         "late_count": n})

    pending_leaves = await db.leave_requests.count_documents({"status": "pending"})
    return {
        "kpi": {
            "headcount": headcount,
            "present_today": by_status["present"] if to_d >= today else None,
            "late_today": by_status["late"] if to_d >= today else None,
            "on_leave_today": 0,
            "attendance_rate": attendance_rate,
            "late_pct": late_pct,
            "absenteeism": absenteeism,
            "pending_leaves": pending_leaves,
        },
        "trend": trend,
        "absenteeism_by_dept": absenteeism_by_dept,
        "leave_utilization": leave_util,
        "top_late": top_late,
        "range": {"from": frm.isoformat(), "to": to_d.isoformat(), "department": department},
    }

@router.get("/admin")
async def admin_analytics(user=Depends(role_required("admin"))):
    today = date.today()
    year_start = date(today.year, 1, 1)

    active = await db.employees.count_documents({"status": "active"})
    exited = await db.employees.count_documents(
        {"status": "inactive", "exit_date": {"$gte": year_start.isoformat()}})
    avg_headcount = (active + (active + exited)) / 2 if exited else active
    attrition = round(exited / avg_headcount * 100, 1) if avg_headcount else 0.0

    # payroll cost: sum over this year's runs
    runs = await db.payroll_runs.find({"month": {"$gte": today.year.__str__()}}).to_list(length=100)
    payroll_cost = round(sum(r.get("total_gross", 0) for r in runs), 2)
    payroll_by_month = [{"month": r["month"], "gross": r.get("total_gross", 0),
                         "net": r.get("total_net", 0), "status": r.get("status", "")}
                        for r in sorted(runs, key=lambda r: r["month"])]

    # avg salary by department & designation (gross = 1.5 × basic)
    by_dept, by_desig = {}, {}
    gender_split = {"male": 0, "female": 0, "other": 0, "unspecified": 0}
    tenure_months = []
    async for e in db.employees.find({"status": "active"}):
        gross = e.get("salary", {}).get("basic", 0) * 1.5
        dep = e.get("department") or "—"
        des = e.get("designation") or "—"
        by_dept.setdefault(dep, []).append(gross)
        by_desig.setdefault(des, []).append(gross)
        g = (e.get("gender") or "").lower()
        if g in ("male", "m"):
            gender_split["male"] += 1
        elif g in ("female", "f"):
            gender_split["female"] += 1
        elif g:
            gender_split["other"] += 1
        else:
            gender_split["unspecified"] += 1
        try:
            jd = date.fromisoformat(e.get("join_date") or today.isoformat())
            tenure_months.append((today - jd).days / 30.44)
        except ValueError:
            pass

    def avg(lst):
        return round(sum(lst) / len(lst), 2) if lst else 0.0

    # Suppress small-cohort averages in private mode to avoid revealing an individual's salary.
    salary_values = [g for v in by_dept.values() for g in v]
    can_show = lambda values: settings.PUBLIC_DEMO or len(values) >= 3
    avg_salary = avg(salary_values) if can_show(salary_values) else None
    headcount_by_dept = [{"department": k, "headcount": len(v)} for k, v in sorted(by_dept.items())]
    payroll_by_dept = [{"department": k, "avg_gross": avg(v)} for k, v in sorted(by_dept.items()) if can_show(v)]
    avg_salary_by_desig = [{"designation": k, "avg_gross": avg(v)} for k, v in sorted(by_desig.items()) if can_show(v)]

    audit_feed = []
    async for a in db.audit_logs.find().sort("at", -1).limit(10):
        audit_feed.append({"action": a.get("action"), "entity": a.get("entity"),
                           "actor_email": a.get("actor_email", ""),
                           "at": a["at"].isoformat() if isinstance(a.get("at"), datetime) else a.get("at")})

    return {
        "kpi": {
            "headcount": active,
            "attrition_ytd": attrition,
            "payroll_cost": payroll_cost,
            "avg_salary": avg_salary,
            "avg_tenure_months": avg(tenure_months),
        },
        "headcount_by_dept": headcount_by_dept,
        "payroll_by_dept": payroll_by_dept,
        "payroll_by_month": payroll_by_month,
        "avg_salary_by_designation": avg_salary_by_desig,
        "gender_split": gender_split,
        "audit_feed": audit_feed,
    }
