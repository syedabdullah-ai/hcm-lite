from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.database import db
from app.deps import current_user, role_required
from app import ai

router = APIRouter(prefix="/api/ai", tags=["ai"])

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

@router.post("/chat")
async def chat(body: ChatIn, user=Depends(current_user)):
    try:
        return await ai.chat(user, body.message)
    except RuntimeError as e:  # rate limit / config
        raise HTTPException(429, str(e))

class SummaryIn(BaseModel):
    kpi: dict = {}

@router.post("/summary")
async def summary(body: SummaryIn, user=Depends(role_required("admin", "hr"))):
    if not body.kpi:
        raise HTTPException(422, "kpi payload required")
    return await ai.summary(user, body.kpi)

class SmartLeaveIn(BaseModel):
    text: str = Field(min_length=3, max_length=500)

@router.post("/smart-leave")
async def smart_leave(body: SmartLeaveIn, user=Depends(current_user)):
    if user["role"] != "employee":
        raise HTTPException(403, "Smart leave is for employees")
    try:
        return await ai.smart_leave(user, body.text)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except Exception:
        raise HTTPException(503, "AI could not parse that — please fill the form manually.")

@router.get("/logs")
async def logs(user=Depends(role_required("admin")), limit: int = 50):
    out = []
    async for a in db.ai_logs.find().sort("at", -1).limit(min(limit, 200)):
        a["_id"] = str(a["_id"])
        a["at"] = a["at"].isoformat() if hasattr(a.get("at"), "isoformat") else a.get("at")
        out.append({k:a.get(k) for k in ("_id","at","user_id","role","tools","seconds","ok")})
    return out
