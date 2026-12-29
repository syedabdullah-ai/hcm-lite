from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import setup, auth, employees, attendance, leave, payroll, analytics, ai, comms, admin

from contextlib import asynccontextmanager
from app.database import db


@asynccontextmanager
async def lifespan(app):
    await db.attendance.create_index([("employee_id", 1), ("date", 1)], unique=True)
    yield


app = FastAPI(title="HCM Lite", lifespan=lifespan)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(setup.router)
app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(attendance.router)
app.include_router(leave.router)
app.include_router(payroll.router)
app.include_router(analytics.router)
app.include_router(ai.router)
app.include_router(comms.router)
app.include_router(admin.router)

@app.get("/api/health")
async def health():
    return {"ok": True}