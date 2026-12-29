# HCM Lite — AI-assisted Human Capital Management

An HCM system built for the **Saylani Hackathon (Challenge: 25 functionalities / 9 modules)**.
FastAPI + MongoDB backend, React (Vite) frontend, **Groq-powered AI assistant**, 3-role RBAC, exact
business rules (payroll math, leave rules), and a **camera + geofence attendance check-in** (bonus).

---

## Stack

| Layer     | Tech |
|-----------|------|
| Backend   | FastAPI, Motor (async MongoDB), Pydantic, python-jose (JWT), passlib/bcrypt, ReportLab (PDF) |
| Database  | MongoDB (local or Atlas) |
| Frontend  | React 19 + Vite, react-router, axios, Recharts |
| AI        | Groq API (OpenAI-compatible tool calling) — model: `openai/gpt-oss-120b` |
| Bonus     | Camera check-in: YuNet detection + SFace verification (OpenCV CPU) + Haversine geofence |

---

## Quick start (judge guide — under 10 minutes)

### Prerequisites
- Python 3.11+ and Node.js 24
- MongoDB running locally (`mongod`) **or** a MongoDB Atlas connection string

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Windows:  |  source venv/bin/activate  # macOS/Linux
pip install -r requirements-local.txt
python download_models.py
copy .env.example .env           # Windows  |  cp .env.example .env      # macOS/Linux
```

For a new installation, generate a persistent secret with the following command. Set FACE_TEMPLATE_KEY in backend/.env or the deployment secret manager. Reuse it on every worker. Losing or replacing this key requires fresh enrollment. Never commit the key.

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Edit `.env`:

```
MONGO_URL=mongodb://localhost:27017/hcm     # or your Atlas URL (DB name must be `hcm`)
JWT_SECRET=replace-with-a-unique-random-secret
AI_API_KEY=gsk_xxx...                       # Groq key — https://console.groq.com
```

> Without `AI_API_KEY` everything still runs; the AI chat politely reports that AI is not configured.

```bash
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs · Health: http://localhost:8000/api/health

### 2. Frontend (new terminal)

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173** (the app talks to `http://localhost:8000` by default;
override with a `VITE_API_URL` env var if needed).

### 3. First-run setup (the judging flow)

1. On a **fresh database**, opening the app redirects you to **First Run Setup**.
2. Enter company name, **admin email + password**, and the office location
   (📍 "Use my current location" fills GPS automatically).
3. Log in as the admin → create HR logins, departments, designations and holidays. Register employees from the Admin menu to create linked logins. HR cannot create employee logins; HR completes the private profile and salary.

### Demo accounts created by the flow

| Role     | How it is created | First login |
|----------|-------------------|-------------|
| Admin    | First-run setup | your own password |
| HR       | Admin → Users & Logins | temp password → forced change |
| Employee | Admin → Register Employee | unique temporary password → forced change → mandatory self-enrollment |

---


### Role boundaries — least privilege

| Role | Allowed | Not allowed |
|---|---|---|
| Admin / owner | System/company settings, office pin + radius, master departments/designations/holidays/leave policy, account provisioning/import, login reset/deactivation, enrollment reset, minimal account directory/security audit, aggregate dashboard (small private salary cohorts suppressed) and independent payroll approval, shared leave inbox/approval/rejection, announcements | HR attendance inboxes or decisions, private HR profile/export, individual salary/payslip details, drafting payroll |
| HR | Routine employee records and export, salary structures, payroll draft generation/details, attendance board/corrections, shared leave inbox/approve/reject, HR analytics, announcements; read master settings and enrollment status | Account creation/import/login reset, email/code mutation, enrollment reset, system settings/geofence mutation, payroll final approval |
| Employee | Own account/password, consented private-mode self-enrollment, own profile/contact fields, face + geofence attendance, own leave requests/cancel pending, own finalized payslips, announcements/notifications | Other employee records, HR decisions, payroll or admin operations |

Admin provisions accounts with salary unset; HR sets the salary before processing. HR drafts payroll, Admin reviews only aggregate totals and independently approves the exact draft revision. Finalized runs cannot be regenerated; partial builds cannot be approved. In a real organization, use a distinct Finance/Payroll approver and independent approval controls. The portfolio demo does not represent employment-grade payroll, tax, biometric or legal compliance.

## What is implemented (brief checklist)

### M1 — Authentication & RBAC ✅
- Email/password login, bcrypt hashing, JWT (12 h default), forced password change on first login
- **3 roles enforced on the server**: `admin`, `hr`, `employee` (every endpoint checks the role — not just the UI)
- Deactivate/reset logins (admin), inactive accounts cannot log in
- Every sensitive action written to an **append-only audit log** (admin can view it)

### M2 — Company & organization setup ✅
- First-run company setup (name, office GPS, geofence radius)
- Company settings: office start time, grace minutes, weekend days, half-day hours
- Departments, designations, holidays, leave types — full CRUD (with "in use" protection)

### M3 — Employee management ✅
- Register employee (creates login + temp password), search + pagination (`{items,total}`)
- Employee 360° profile view (HR), self-service profile (employee can edit only own phone/address)
- **CSV import with dry-run** (row + field + reason error report) and **CSV export**
- Deactivate/reactive with exit date (feeds attrition)

### M4 — Attendance ✅
- One check-in per day (**409** on duplicate), check-out, server-stamped times
- Rules: `late` after office start + grace, `half_day` under 5 hours, `missing_checkout` for past days
- HR daily board for every date (present/late/absent/on_leave/weekend/holiday), summary KPIs, top late-comers
- **Attendance corrections**: employee requests → HR approves/rejects (only HR can edit attendance)

### M5 — Leave ✅
- Leave types with quotas (incl. unlimited **unpaid**), balance per employee
- **Working days only** — weekends and public holidays are skipped
- Validation: past dates, weekend-only ranges, **overlaps** and **over-quota** → `422` with clear message
- Apply → shared HR/Admin inbox → either HR or Admin approves/rejects once with audit actor and comment → employee is notified. Employees may cancel only their own pending requests.
- Cancel own pending request

### M6 — Payroll ✅
- Salary structure: **gross = 1.5 × basic** (HRA 40 %, medical 10 %)
- Monthly run: per-day = gross ÷ working days; deductions = absent days + unpaid leave + 0.5 × half days;
  joiners are prorated; approved leave days are paid
- **Income tax** from annual slabs on gross × 12 (0–600 k nil, 5 % → 1.2 M, 15 % → 2.4 M, 25 % → 3.6 M, 35 % above), monthly = annual ÷ 12
- Draft run → regenerate allowed → **Admin finalizes (locks)** — any later change returns `422`
- Payslips visible to employees only after finalize, with **PDF download** (ReportLab)

### M7 — Dashboards & analytics ✅
- HR dashboard: date-range + department filters, headcount, attendance rate, late %, absenteeism,
  attendance trend, leave utilization, absenteeism by department, top late-comers (Recharts)
- Admin dashboard: attrition YTD, payroll cost, avg salary/tenure, headcount & payroll by department,
  gender split, recent audit feed
- Employee dashboard: week hours vs 40 h, leave balance, last payslip, notifications

### M8 — AI assistant (Groq) ✅
- Chat panel with **7 role-scoped tools** (headcount, attendance, late-comers, leave summary,
  own leave balance, payroll, employee search) — every number comes from the DB, never invented
- **Guardrails**: 15 s timeout, **20 requests/user/hour** (429), every call logged to `ai_logs`,
  tool errors isolated, retry-once JSON validation for Smart Leave, labeled as AI-generated
- **Smart Leave**: plain sentence → validated leave form ("next Monday-Tuesday for sister's wedding")
- **Dashboard summaries**: 3–5 insight bullets from the exact KPI payload shown on screen
- RBAC in AI too: an employee asking about a colleague's salary is politely refused

### M9 — Communication ✅
- Announcements by admin/HR → banner for everyone
- Per-user notifications (leave decisions, attendance corrections, finalized payslips) with "mark all read"

### Attendance and deployment

- Set the office centre in First Run or Admin > Company Settings by tapping the map or choosing Use my location. Set a radius of 10 to 10,000 metres and save. Tiles come from OpenStreetMap. Review its tile usage policy before public rollout.
- Employee check-in requires both an enrolled matching face and a browser position. The server requires positive accuracy up to 200 m and distance plus accuracy within the radius. Browser GPS can be spoofed. Check-out remains independent of GPS. HR-approved corrections are distinct audited manual exceptions, not verified check-ins.
- Admin creates the linked employee account and communicates its unique temporary password privately. Employee changes it and is forced into self-enrollment (three clear camera views with explicit consent). The account is restricted until enrollment. Photos are processed in memory; the separate face_templates collection stores an encrypted averaged embedding bound to that employee ID. HR and Admin can see status only. Admin can reset enrollment, invalidating the old session and requiring fresh enrollment. Restrict template access and set retention rules for backups.
- No GPS-only fallback: mandatory enrollment and both checks are enforced on the backend regardless of legacy REQUIRE_FACE setting. A user who does not consent may sign out and contact the administrator. Establish an appropriate non-biometric alternative and consent/retention policy before any real employment use. Do not deploy real biometric data to the public portfolio demo.
- Run download_models.py from the backend environment during deployment. It verifies SHA-256 hashes for [YuNet](https://huggingface.co/opencv/face_detection_yunet) (MIT) and [SFace](https://huggingface.co/opencv/face_recognition_sface) (Apache 2.0). Model files are excluded from Git. Inference runs on the backend, with no external biometric API.
- FACE_THRESHOLD defaults to 0.45 cosine similarity. This is a starting setting, not a probability. Evaluate genuine and impostor comparisons on consented staff data in target lighting before rollout. No presentation attack detection is included. A photo or replay could pass. Do not rely on this alone for fraud prevention.
- Use Python 3.12 and Node 24. Configure a private MongoDB database and strong JWT_SECRET. Before upgrading, resolve duplicate employee_id/date records. Startup builds a unique attendance index and will fail on duplicates.
- Run first setup privately before exposing the service. Set the API host timezone to the office timezone (for example Asia/Karachi). Serve frontend/dist over HTTPS with SPA fallback to index.html and proxy /api to the backend. For split hosting set VITE_API_URL at build time and restrict CORS_ORIGINS to the frontend origin.
- Existing accounts created with shared temporary passwords should be reset. Review previously issued sessions and rotate the JWT secret before launch.

### Business-rule error codes (as required)
- `409` — already checked in, duplicate code/email/holiday, double finalize
- `422` — leave overlap / over-balance / weekend-only / bad dates, regenerate finalized payroll
- `403` — role violations, outside geofence, face mismatch
- `401` — bad or missing token · `429` — AI rate limit

---

## Testing

Run from the repository root with the backend virtual environment activated.

    python -m pip install mongomock-motor==0.0.36
    python tests/e2e_test.py --offline
    cd frontend
    npm ci
    npm run lint
    npm run build
    node ui-test.mjs

The default offline test uses a deterministic synthetic face-engine double; it validates authorization, enrollment and mandatory verification gates, not ML accuracy. For a private real-model smoke test only, provide consented local test images enroll-1.jpg, enroll-2.jpg, enroll-3.jpg, verify.jpg (same person), other.jpg (another consenting tester), and two-faces.jpg in .deps/faces at the project root. Install requirements-local.txt, download the hash-verified models, then run python tests/e2e_test.py --offline --faces. Never commit the photos. This smoke test cannot establish population accuracy.

The offline suite uses in-memory MongoDB and fixed fixture dates. It skips live AI. The UI suite needs Google Chrome and mocks APIs, location and external map requests. Verify real tiles, device permissions, indoor GPS and database startup in staging. The suite writes only to a mocked database. Never test against a production employee database.

## Project structure

```
backend/
  app/
    main.py        # router wiring, CORS
    config.py      # env settings
    security.py    # bcrypt + JWT
    deps.py        # auth + role guards
    rules.py       # shared business rules (working days, settings)
    ai.py          # Groq service: tools, guardrails, smart leave, summaries
    audit.py       # append-only audit helper
    pdf.py         # payslip PDF
    face.py        # server-side face verification
    routers/       # setup auth employees attendance leave payroll analytics ai comms admin
  models/          # downloaded ONNX weights
  .env.example
frontend/
  src/
    pages/         # admin / hr / employee pages
    components/    # AI chat, smart leave, camera check-in, banner, stat cards
    context/       # auth state
tests/e2e_test.py  # API integration tests
```

## Not done / known limitations

- No email/SMS delivery — notifications are in-app only
- Payslip tax is illustrative (slab math), not a certified tax filing calculation
- Test camera and location on HTTPS devices before rollout.
- Single-tenant (one company per database), no pagination on HR tables beyond employees


## Free hosted portfolio demo (not a real HR installation)

The hosted deployment is an account-gated fictional demonstration. It deliberately disables actual GPS, face/camera enrollment, employee CSV upload, contact/gender details, and external Groq AI. The local/private installation supports mandatory actual face-and-location attendance and optional Groq; use separate private MongoDB and key. Never load real employee records or use the demo for attendance, salary, taxes, or employment decisions.

### Backend: Vercel FastAPI

Import the repository into Vercel, select **`backend`** as root and the FastAPI preset. The supported `app/main.py` entrypoint exports `app`. Python is pinned to 3.12; `requirements.txt` is the slim hosted dependency set (no OpenCV/NumPy). No custom build or output directory. The Dockerfile is an alternative for a suitable container host. A local installation with optional camera support uses `requirements-local.txt` instead.

Configure these **backend-only** environment variables in the hosting service before deploying (never put values in Git or Vite):

- `PUBLIC_DEMO=true` (required on Vercel).
- `MONGO_URL`: TLS-enabled MongoDB Atlas connection URI for a separate **empty** database named `hcm_demo` with a dedicated least-privilege database user. Do not connect an existing production or HR database.
- `JWT_SECRET`: independently generated 32+ byte random value; `JWT_EXPIRE_MIN=60` recommended.
- `CORS_ORIGINS`: the exact HTTPS Netlify production origin without a trailing slash. Never use a wildcard.
- `DEMO_ADMIN_EMAIL=admin@example.com`, `DEMO_ADMIN_PASSWORD`: independently generated private 16–72 byte random password. Optional `DEMO_HR_PASSWORD` and `DEMO_EMPLOYEE_PASSWORD` are separate private random passwords for fictional `hr@example.com` and `employee@example.com` accounts. Never publish test passwords in a repository or frontend.
- Leave `AI_API_KEY`, `FACE_TEMPLATE_KEY` empty and `REQUIRE_FACE=false`.

Generate passwords/secrets privately, for example with Python's `secrets.token_urlsafe(32)`, using the host's secret manager. On first request the backend initializes the dedicated fictional demo database and indexes idempotently. First-run public setup is blocked; existing credentials are never reset by cold starts. Admin creates additional fictional HR and employee accounts (Demo names, DEMO- codes, example.com emails). First employee login requires simulated enrollment of sample identity A or B. Admin configures a fictional office pin and radius on the interactive OpenStreetMap map (select a public landmark; no device GPS), and the employee tests simulated face match and inside/outside/boundary location cases. The demo stores only a sample identifier and simulated attendance, never real photos, embeddings or visitor coordinates. Existing demo passwords/data are not reset; a previously unenrolled demo user completes the simulation on next login. The rule-based demo assistant reads permitted fictional figures and doesn't transmit prompts externally. Hosted readiness: `GET /api/health` should return `{"ok":true,"publicDemo":true}` only after the DB is ready.

**Network access:** Vercel Hobby functions use dynamic egress; there is no published fixed allowlist. See [Vercel Static IPs](https://vercel.com/docs/networking/static-ips) and [Atlas IP access lists](https://www.mongodb.com/docs/atlas/security/ip-access-list/). Do not open an existing or real HR database to the internet. A truly network-restricted deployment requires a host with authorized, stable outbound addresses (not the Hobby static-IP feature). Confirm the networking approach before provisioning an Atlas cluster; no broad allowlist is configured by this repo. Vercel Hobby limits and personal/noncommercial requirements apply.

### Frontend: Netlify

Root `netlify.toml` builds `frontend`, sets public-demo mode, disables camera/geolocation via browser permissions policy and redirects SPA routes. Set the public build variable `VITE_API_URL=https://<actual-backend-origin>` in Netlify; it contains no credentials. Set the backend CORS value to the exact resulting frontend origin. Deploy and test login, role authorization, simulated attendance and payroll with fictional data. The owner controls credentials; no default public login is provided.

### Deployment tests

```sh
# Run against in-memory mock databases only (no real Atlas writes):
pip install -r backend/requirements.txt mongomock-motor
python tests/deployment_demo_test.py
python tests/e2e_test.py --offline
cd frontend && npm ci && npm run lint && VITE_PUBLIC_DEMO=true VITE_API_URL=https://demo.example.com npm run build
```
