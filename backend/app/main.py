import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import setup, auth, employees, attendance, leave, payroll, analytics, ai, comms, admin
from app.database import db
from app.demo import seed_demo

_ready = False
_ready_lock = asyncio.Lock()
logger = logging.getLogger(__name__)

async def initialize_db():
    global _ready
    if _ready:
        return
    async with _ready_lock:
        if _ready:
            return
        if settings.PUBLIC_DEMO:
            # Check the dedicated fictional database before adding any fixture rows.
            await seed_demo(db)
            await db.users.create_index("email", unique=True)
            await db.employees.create_index("code", unique=True)
            await db.login_attempts.create_index("expires_at", expireAfterSeconds=0)
        await db.attendance.create_index([("employee_id", 1), ("date", 1)], unique=True)
        _ready = True

@asynccontextmanager
async def lifespan(app):
    # ASGI platforms that skip lifespan still initialize on the first request.
    await initialize_db()
    yield

app = FastAPI(title="HCM Lite", lifespan=lifespan,
              docs_url=None if settings.PUBLIC_DEMO else "/docs",
              redoc_url=None if settings.PUBLIC_DEMO else "/redoc",
              openapi_url=None if settings.PUBLIC_DEMO else "/openapi.json")

@app.middleware("http")
async def deployment_guard(request: Request, call_next):
    path = request.url.path.rstrip("/")
    method = request.method
    # Reject uploads and real location requests BEFORE parsing any request body.
    if settings.PUBLIC_DEMO and method not in ("GET", "HEAD", "OPTIONS") and (
        path == "/api/setup" or path == "/api/attendance/check-in"
        or path == "/api/attendance/check-in-camera"
        or (path.startswith("/api/attendance/faces/") and method != "DELETE")
        or path == "/api/attendance/enroll-face"
        or path == "/api/employees/import"
    ):
        return JSONResponse({"detail": "Disabled in the fictional public demo."}, status_code=403,
                            headers={"Cache-Control": "no-store"})
    if method != "OPTIONS" and path.startswith("/api/"):
        try:
            await initialize_db()
        except Exception as exc:
            # Don't put DB strings, secrets or exception details in user responses/logs.
            logger.warning("HCM initialization failed (%s)", type(exc).__name__)
            return JSONResponse({"detail": "Backend database is not ready. Contact the owner."}, status_code=503,
                                headers={"Cache-Control": "no-store"})
    response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if settings.PUBLIC_DEMO:
        response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
    return response

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])

for module in (setup, auth, employees, attendance, leave, payroll, analytics, ai, comms, admin):
    app.include_router(module.router)

@app.get("/api/health")
async def health():
    return {"ok": True, "publicDemo": settings.PUBLIC_DEMO}
