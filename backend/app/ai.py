"""AI service — Groq tool-calling. The model never touches the database directly:
every number comes from the same services/permission checks as the REST API."""
import json
import time
import asyncio
from datetime import date, datetime
import httpx
from app.config import settings
from app.database import db
from app.rules import get_settings, working_days, holiday_dates

GROQ_URL = settings.AI_BASE.rstrip("/") + "/chat/completions"
MAX_SECONDS = 15
RATE_LIMIT = 20          # requests per user per hour
RATE_WINDOW = 3600

_rate: dict[str, list[float]] = {}

def check_rate(user_id: str) -> None:
    now = time.time()
    hits = [t for t in _rate.get(user_id, []) if now - t < RATE_WINDOW]
    if len(hits) >= RATE_LIMIT:
        raise TimeoutError("Rate limit: 20 AI requests per hour. Try again later.")
    hits.append(now)
    _rate[user_id] = hits

# --------------------------------------------------------------- tools

async def _employee_ids(role: str, user: dict, department: str = "") -> list[str] | None:
    """None = not permitted for this role."""
    if role not in ("admin", "hr"):
        return None
    q: dict = {"status": "active"}
    if department:
        q["$or"] = [{"department": department}, {"department_id": department}]
    return [str(e["_id"]) async for e in db.employees.find(q, {"_id": 1})]

async def t_get_headcount(user: dict, department: str = "") -> dict:
    if user["role"] not in ("admin", "hr"):
        return {"error": "Not permitted for your role."}
    ids = await _employee_ids(user["role"], user, department)
    out = {"headcount": len(ids), "department": department or "all"}
    if not department:
        out["by_department"] = [
            {"department": d.get("name", ""), "count": await db.employees.count_documents(
                {"status": "active", "department_id": str(d["_id"])})}
            async for d in db.departments.find()
        ]
    return out

async def t_get_attendance_summary(user: dict, from_: str = "", to: str = "") -> dict:
    if user["role"] not in ("admin", "hr"):
        return {"error": "Not permitted for your role. Ask about your own attendance instead."}
    today = date.today()
    def parse(s, dflt):
        try:
            return date.fromisoformat(s)
        except (ValueError, TypeError):
            return dflt
    frm, to_d = parse(from_, today.replace(day=1)), parse(to, today)
    s = await get_settings()
    holidays = await holiday_dates()
    recs = [r async for r in db.attendance.find(
        {"date": {"$gte": frm.isoformat(), "$lte": to_d.isoformat()}})]
    counts = {"present": 0, "late": 0, "half_day": 0}
    for r in recs:
        st = r.get("status", "present")
        if st in counts:
            counts[st] += 1
        else:
            counts["present"] += 1
    work = await working_days(frm, to_d, s["weekend"], holidays)
    headcount = await db.employees.count_documents({"status": "active"})
    expected = work * headcount
    on_leave = await db.leave_requests.count_documents(
        {"status": "approved", "start_date": {"$lte": to_d.isoformat()}, "end_date": {"$gte": frm.isoformat()}})
    numerator = counts["present"] + counts["late"] + 0.5 * counts["half_day"]
    rate = round(numerator / max(expected - on_leave, 1) * 100, 1)
    return {"range": {"from": frm.isoformat(), "to": to_d.isoformat()}, **counts,
            "records": len(recs), "expected_working_days": expected,
            "on_leave_days": on_leave, "attendance_rate_pct": rate}

async def t_get_late_comers(user: dict, month: str = "") -> dict:
    if user["role"] != "hr":
        return {"error": "Not permitted for your role."}
    month_start = (month + "-01") if month else date.today().replace(day=1).isoformat()
    pipeline = [
        {"$match": {"status": "late", "date": {"$gte": month_start}}},
        {"$group": {"_id": "$employee_id", "late_count": {"$sum": 1}}},
        {"$sort": {"late_count": -1}}, {"$limit": 5},
    ]
    out = []
    async for row in db.attendance.aggregate(pipeline):
        e = await db.employees.find_one({"_id": __import__("bson").ObjectId(row["_id"])})
        out.append({"employee": e.get("full_name", "") if e else row["_id"],
                    "late_days": row["late_count"]})
    return {"month": month or date.today().strftime("%Y-%m"), "top_late": out}

async def t_get_leave_summary(user: dict, from_: str = "", to: str = "") -> dict:
    if user["role"] not in ("admin", "hr"):
        return {"error": "Not permitted for your role."}
    today = date.today()
    frm = from_ or today.replace(day=1).isoformat()
    to_d = to or today.isoformat()
    by_type, pending = {}, 0
    async for r in db.leave_requests.find({
        "status": {"$in": ["approved", "pending"]},
        "start_date": {"$lte": to_d}, "end_date": {"$gte": frm}}):
        name = r.get("leave_type", {}).get("name", "?")
        if r["status"] == "approved":
            by_type[name] = by_type.get(name, 0) + r.get("days", 0)
        else:
            pending += 1
    return {"range": {"from": frm, "to": to_d}, "approved_days_by_type": by_type,
            "pending_requests": pending}

async def t_get_my_leave_balance(user: dict) -> dict:
    if user["role"] != "employee":
        return {"error": "This tool is for employees' own balance. HR/Admin should use get_leave_summary."}
    year_start = f"{date.today().year}-01-01"
    out = []
    async for t in db.leave_types.find().sort("name", 1):
        used = 0
        async for r in db.leave_requests.find({
            "employee_id": user.get("employee_id"), "leave_type.id": str(t["_id"]),
            "status": "approved", "start_date": {"$gte": year_start}}):
            used += r.get("days", 0)
        quota = None if t.get("unpaid") else t.get("quota", 0)
        out.append({"type": t["name"], "quota": quota, "used": used,
                    "left": None if quota is None else quota - used,
                    "unpaid": t.get("unpaid", False)})
    return {"year": date.today().year, "balance": out}

async def t_get_payroll_summary(user: dict, month: str = "") -> dict:
    if user["role"] == "employee":
        finalized = [str(r["_id"]) async for r in db.payroll_runs.find({"status": "finalized"}, {"_id": 1})]
        p = await db.payslips.find_one({"employee_id": user.get("employee_id"), "run_id": {"$in": finalized}}, sort=[("month", -1)])
        if not p:
            return {"message": "No payslip yet — payroll has not been finalized."}
        return {"your_latest_payslip": {"month": p.get("month"), "gross": p.get("gross"),
                                        "deductions": p.get("deductions"), "tax": p.get("tax"),
                                        "net": p.get("net")}}
    if user["role"] not in ("admin", "hr"):
        return {"error": "Not permitted."}
    q = {"month": month} if month else {}
    runs = await db.payroll_runs.find(q).sort("month", -1).to_list(length=24)
    return {"runs": [{"month": r["month"], "status": r["status"],
                      "total_gross": r.get("total_gross", 0), "total_net": r.get("total_net", 0)}
                     for r in runs],
            "note": "Tax slabs: 0–600k nil; 5% to 1.2M; 30k+15% to 2.4M; 210k+25% to 3.6M; 510k+35% above."}

async def t_search_employees(user: dict, q: str) -> dict:
    if user["role"] == "admin":
        return {"error": "Use the Admin account directory for identity/security. HR handles operational employee details."}
    if user["role"] == "hr":
        import re as _re
        rx = _re.compile(_re.escape(q), _re.IGNORECASE)
        items = []
        async for e in db.employees.find({"$or": [{"full_name": rx}, {"email": rx}, {"code": rx}]}).limit(10):
            items.append({"name": e.get("full_name"), "code": e.get("code"),
                          "department": e.get("department"), "designation": e.get("designation"),
                          "email": e.get("email")})
        return {"results": items, "count": len(items)}
    # Employees only see themselves — never a colleague's details or salary
    if q.lower() in (user.get("email", "").lower(),
                     (user.get("employee_code") or "").lower()):
        e = await db.employees.find_one({"code": user.get("employee_code")})
        if e:
            return {"results": [{"name": e.get("full_name"), "code": e.get("code"),
                                 "department": e.get("department")}]}
    return {"error": "Employees can only look up their own profile. "
                     "Contact HR for employee records."}

TOOLS_SPEC = [
    {"type": "function", "function": {
        "name": "get_headcount",
        "description": "Active employee headcount, optionally for one department.",
        "parameters": {"type": "object", "properties": {"department": {"type": ["string", "null"]}},
                       "required": []}}},
    {"type": "function", "function": {
        "name": "get_attendance_summary",
        "description": "Present/late/half-day counts and attendance rate for a date range.",
        "parameters": {"type": "object", "properties": {
            "from": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
            "to": {"type": ["string", "null"], "description": "YYYY-MM-DD"}}, "required": []}}},
    {"type": "function", "function": {
        "name": "get_late_comers",
        "description": "Top 5 employees with the most late arrivals in a month.",
        "parameters": {"type": "object", "properties": {
            "month": {"type": ["string", "null"], "description": "YYYY-MM"}}, "required": []}}},
    {"type": "function", "function": {
        "name": "get_leave_summary",
        "description": "Approved leave days by type and pending requests in a range.",
        "parameters": {"type": "object", "properties": {
            "from": {"type": ["string", "null"]}, "to": {"type": ["string", "null"]}}, "required": []}}},
    {"type": "function", "function": {
        "name": "get_my_leave_balance",
        "description": "The calling employee's own leave balance for this year.",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "get_payroll_summary",
        "description": "Payroll runs (HR/Admin) or the employee's own latest payslip.",
        "parameters": {"type": "object", "properties": {"month": {"type": ["string", "null"]}},
                       "required": []}}},
    {"type": "function", "function": {
        "name": "search_employees",
        "description": "Search the employee directory by name, email or code.",
        "parameters": {"type": "object", "properties": {"q": {"type": ["string", "null"]}},
                       "required": []}}},
]

def _arg(args: dict, key: str) -> str:
    """Tool args may legitimately be null → normalize to empty string."""
    return str(args.get(key) or "")

async def run_tool(name: str, args: dict, user: dict) -> dict:
    try:
        if name == "get_headcount":
            return await t_get_headcount(user, _arg(args, "department"))
        if name == "get_attendance_summary":
            return await t_get_attendance_summary(user, _arg(args, "from"), _arg(args, "to"))
        if name == "get_late_comers":
            return await t_get_late_comers(user, _arg(args, "month"))
        if name == "get_leave_summary":
            return await t_get_leave_summary(user, _arg(args, "from"), _arg(args, "to"))
        if name == "get_my_leave_balance":
            return await t_get_my_leave_balance(user)
        if name == "get_payroll_summary":
            return await t_get_payroll_summary(user, _arg(args, "month"))
        if name == "search_employees":
            return await t_search_employees(user, _arg(args, "q"))
        return {"error": f"Unknown tool {name}"}
    except Exception as e:  # tool failure must never crash the chat
        return {"error": "Unable to complete this tool request."}

# ------------------------------------------------------------ prompting

async def system_prompt(user: dict) -> str:
    s = await get_settings()
    types = [t async for t in db.leave_types.find()]
    type_lines = "\n".join(
        f"- {t['name']}: quota {'unlimited (unpaid)' if t.get('unpaid') else str(t.get('quota', 0)) + ' days/year'}"
        for t in types)
    role = user["role"]
    scope_line = {
        "admin": "You may read aggregate company headcount, attendance, leave and payroll totals. HR handles named operational employee details and attendance corrections. HR and Admin may decide leave in the shared inbox. Admin independently approves payroll; tools cannot mutate records.",
        "hr": "You have access to HR data (employees, attendance, leave, payroll) via tools.",
        "employee": "You can ONLY access your own data. Never reveal another employee's salary "
                    "or personal details — politely refuse. Use get_my_leave_balance for your own leave.",
    }[role]
    return f"""You are the HCM Lite assistant for {s['company_name'] or 'the company'}. Answer briefly and only from tool results or the policy below. If you do not know, say you don't know. Never invent numbers.

POLICY (source of truth):
- Office start: {s['office_start']}, grace {s['grace_minutes']} min (late after that). Weekend: {', '.join(s['weekend'])}. Half day: under {s['half_day_hours']} hours.
- One check-in per day; server stamps the time. Attendance statuses: present, late, half_day, absent, missing_checkout, on_leave.
- Leave types: {type_lines}. Working days only (weekends and public holidays are skipped). Overlapping or over-quota requests are rejected.
- Payroll: gross = 1.5 × basic (HRA 40%, medical 10%). Per day = gross ÷ working days. Deductions: absent days + unpaid leave + 0.5 × half days. Joiners are prorated. Annual tax slabs on gross×12: 0–600k nil; 5% to 1.2M; 30k+15% to 1.2M→2.4M; 210k+25% to 3.6M; 510k+35% above. Monthly tax = annual ÷ 12. Only Admin can finalize (lock) a payroll run.
- {scope_line}
- Answers must be labeled as AI-generated when asked; the UI adds that label itself."""

async def _llm(messages: list, tools: list | None = None) -> dict:
    body = {"model": settings.AI_MODEL, "messages": messages, "temperature": 0.2}
    if tools:
        body["tools"] = tools
    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.post(GROQ_URL, headers={
            "Authorization": f"Bearer {settings.AI_API_KEY}",
            "Content-Type": "application/json",
        }, json=body)
        r.raise_for_status()
        return r.json()

# ------------------------------------------------------------- public API

async def chat(user: dict, message: str) -> dict:
    """Tool-calling loop, 15 s budget, rate-limited, logged to ai_logs."""
    if settings.PUBLIC_DEMO:
        q = message.lower()
        role = user["role"]
        choices = (
            (("headcount", "how many employees", "staff"), "get_headcount"),
            (("late",), "get_late_comers"),
            (("attendance",), "get_attendance_summary"),
            (("leave", "holiday"), "get_my_leave_balance" if role == "employee" else "get_leave_summary"),
            (("salary", "payroll", "payslip"), "get_payroll_summary"),
        )
        selected = next((tool for keywords, tool in choices if any(word in q for word in keywords)), None)
        if role == "employee" and selected not in ("get_my_leave_balance", "get_payroll_summary"):
            return {"answer": "Ask about your own leave balance or finalized payslip. Company data is private.", "tools_used": [], "ai": False}
        if not selected:
            return {"answer": "Demo assistant: ask about headcount, attendance, leave or payroll. No external AI is used.", "tools_used": [], "ai": False}
        if role == "admin" and selected == "get_late_comers":
            selected = "get_attendance_summary"
        result = await run_tool(selected, {}, user)
        if role == "employee" and selected == "get_payroll_summary":
            answer = "Your own finalized payslip only: " + json.dumps(result, default=str)
        else:
            answer = "Fictional demo data: " + json.dumps(result, default=str)
        return {"answer": answer, "tools_used": [selected], "ai": False}
    if not settings.AI_API_KEY:
        return {"answer": "AI is not configured on this server (AI_API_KEY missing). "
                          "Set it in the backend environment.", "tools_used": []}
    uid = str(user["_id"])
    try:
        check_rate(uid)
    except TimeoutError as e:
        raise RuntimeError(str(e))

    started = time.time()
    tools_used = []
    try:
        answer = await asyncio.wait_for(
            _chat_loop(user, message, tools_used), timeout=MAX_SECONDS)
    except asyncio.TimeoutError:
        answer = ("I couldn't finish in 15 seconds — please try a simpler question "
                  "or check the dashboard for the same numbers.")
        await _log(uid, user.get("role", ""), message, answer, tools_used, time.time() - started, False)
        return {"answer": answer, "tools_used": tools_used}
    except Exception as e:
        answer = f"AI request failed ({type(e).__name__}). Please try again in a moment."
        await _log(uid, user.get("role", ""), message, answer, tools_used, time.time() - started, False)
        return {"answer": answer, "tools_used": tools_used}

    await _log(uid, user.get("role", ""), message, answer, tools_used, time.time() - started, True)
    return {"answer": answer, "tools_used": tools_used}

async def _chat_loop(user: dict, message: str, tools_used: list) -> str:
    messages = [
        {"role": "system", "content": await system_prompt(user)},
        {"role": "user", "content": message},
    ]
    for _ in range(4):  # bounded tool iterations
        resp = await _llm(messages, tools=TOOLS_SPEC)
        msg = resp["choices"][0]["message"]
        if msg.get("tool_calls"):
            messages.append(msg)
            for tc in msg["tool_calls"]:
                fn = tc["function"]
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = await run_tool(fn["name"], args, user)
                tools_used.append(fn["name"])
                messages.append({"role": "tool", "tool_call_id": tc["id"],
                                 "content": json.dumps(result, default=str)})
            continue
        return msg.get("content") or "I couldn't produce an answer — please rephrase."
    return "I couldn't complete that answer within the tool budget — please rephrase."

async def smart_leave(user: dict, text: str) -> dict:
    """Sentence → validated JSON for the leave form; retry once on invalid output."""
    if settings.PUBLIC_DEMO:
        raise RuntimeError("Public demo uses manual leave forms; external AI is disabled.")
    if not settings.AI_API_KEY:
        raise RuntimeError("AI is not configured (AI_API_KEY missing).")
    types = [t async for t in db.leave_types.find()]
    type_list = ", ".join(f"{t['name']} (id {t['_id']})" for t in types)
    sys = (f"Today is {date.today().isoformat()}. Convert the user's leave request into JSON only. "
           f"Available leave types: {type_list}. Output strictly: "
           '{"leave_type_id": "...", "type": "...", "start_date": "YYYY-MM-DD", '
           '"end_date": "YYYY-MM-DD", "reason": "..."}. '
           "Dates must be real upcoming dates (weekdays preferred but keep requested dates). "
           "No markdown, no commentary.")
    messages = [{"role": "system", "content": sys}, {"role": "user", "content": text}]
    started = time.time()
    for attempt in range(2):
        resp = await _llm(messages)
        raw = resp["choices"][0]["message"].get("content", "")
        data = _parse_json(raw)
        if data and _validate_leave(data, types):
            await _log(str(user["_id"]), user.get("role", ""), text,
                       json.dumps(data, default=str), ["smart_leave"],
                       time.time() - started, True)
            return data
        messages.append({"role": "assistant", "content": raw})
        messages.append({"role": "user",
                         "content": "That was not valid JSON matching the schema. Output only the JSON object."})
    await _log(str(user["_id"]), user.get("role", ""), text,
               "could not parse valid leave JSON", ["smart_leave"],
               time.time() - started, False)
    raise ValueError("Could not parse a valid leave request — please fill the form manually.")

def _parse_json(raw: str) -> dict | None:
    try:
        s = raw.strip()
        if s.startswith("```"):
            s = s.split("```")[1]
            if s.startswith("json"):
                s = s[4:]
        start, end = s.find("{"), s.rfind("}")
        if start == -1 or end == -1:
            return None
        return json.loads(s[start:end + 1])
    except (json.JSONDecodeError, IndexError):
        return None

def _validate_leave(data: dict, types: list) -> bool:
    try:
        date.fromisoformat(data["start_date"])
        date.fromisoformat(data["end_date"])
    except (KeyError, ValueError, TypeError):
        return False
    if date.fromisoformat(data["end_date"]) < date.fromisoformat(data["start_date"]):
        return False
    tid = str(data.get("leave_type_id", ""))
    if not any(str(t["_id"]) == tid for t in types):
        # resolve by name instead
        name = str(data.get("type", "")).lower()
        match = next((t for t in types if t["name"].lower() == name), None)
        if not match:
            return False
        data["leave_type_id"] = str(match["_id"])
        data["type"] = match["name"]
    else:
        data["type"] = next(t["name"] for t in types if str(t["_id"]) == tid)
    data.setdefault("reason", "")
    return True

async def summary(user: dict, kpi: dict) -> dict:
    """3–5 insight bullets from the exact KPI JSON the dashboard already shows."""
    if settings.PUBLIC_DEMO or not settings.AI_API_KEY:
        return {"bullets": _fallback_bullets(kpi), "ai": False}
    sys = ("You are an HR analytics assistant. Using ONLY the KPI numbers provided, write 3-5 short "
           "insight bullets (one line each). Do not invent data. Mention exact numbers. "
           "No preamble, no markdown — one bullet per line starting with '• '.")
    messages = [{"role": "system", "content": sys},
                {"role": "user", "content": json.dumps(kpi, default=str)}]
    started = time.time()
    try:
        resp = await asyncio.wait_for(_llm(messages), timeout=MAX_SECONDS)
        text = resp["choices"][0]["message"].get("content", "")
        bullets = [b.lstrip("•- ").strip() for b in text.splitlines() if b.strip()]
        if not bullets:
            raise ValueError("empty")
        await _log(str(user["_id"]), user.get("role", ""), "[dashboard summary]",
                   " • ".join(bullets[:5]), ["summary"], time.time() - started, True)
        return {"bullets": bullets[:5], "ai": True}
    except Exception:
        fb = _fallback_bullets(kpi)
        await _log(str(user["_id"]), user.get("role", ""), "[dashboard summary]",
                   "fallback (AI unavailable): " + " • ".join(fb), ["summary"],
                   time.time() - started, False)
        return {"bullets": fb, "ai": False}

def _fallback_bullets(kpi: dict) -> list:
    b = []
    for key, label in (("headcount", "Headcount"), ("attendance_rate", "Attendance rate"),
                       ("late_pct", "Late %"), ("absenteeism", "Absenteeism"),
                       ("pending_leaves", "Pending leave approvals"),
                       ("payroll_cost", "Payroll cost"), ("attrition_ytd", "Attrition YTD"),
                       ("avg_salary", "Avg salary")):
        if key in kpi and kpi[key] is not None:
            b.append(f"{label}: {kpi[key]}")
    return b[:5] or ["No KPI data available for this filter."]

async def _log(uid, role, message, answer, tools, secs, ok):
    try:
        await db.ai_logs.insert_one({
            "user_id": uid, "role": role, "message": message, "answer": answer,
            "tools": tools, "seconds": round(secs, 2), "ok": ok, "at": datetime.utcnow(),
        })
    except Exception:
        pass
