from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from bson import ObjectId
from app.database import db
from app.deps import current_user, role_required
from app.audit import log_audit

router = APIRouter(prefix="/api", tags=["comms"])

class AnnouncementIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)

@router.get("/announcements")
async def list_announcements(user=Depends(current_user)):
    out = []
    async for a in db.announcements.find().sort("created_at", -1).limit(50):
        out.append({
            "id": str(a["_id"]),
            "title": a.get("title", ""),
            "body": a.get("body", ""),
            "author": a.get("author", ""),
            "author_role":a.get("author_role",""),
            "created_at": a["created_at"].isoformat() if isinstance(a.get("created_at"), datetime) else a.get("created_at"),
        })
    return out

@router.post("/announcements")
async def create_announcement(body: AnnouncementIn, user=Depends(role_required("admin", "hr"))):
    doc = {"title": body.title.strip(), "body": body.body.strip(),
           "author": user.get("email", ""), "author_role":user["role"], "created_by": str(user["_id"]),
           "created_at": datetime.utcnow()}
    r = await db.announcements.insert_one(doc)
    await log_audit(user, "create", "announcement", r.inserted_id, after={"title": doc["title"]})
    return {"ok": True, "id": str(r.inserted_id)}

@router.get("/notifications")
async def my_notifications(user=Depends(current_user)):
    out = []
    async for n in db.notifications.find({"user_id": str(user["_id"])}).sort("created_at", -1).limit(30):
        out.append({
            "id": str(n["_id"]),
            "title": n.get("title", ""),
            "body": n.get("body", ""),
            "read": n.get("read", False),
            "created_at": n["created_at"].isoformat() if isinstance(n.get("created_at"), datetime) else n.get("created_at"),
        })
    return out

@router.post("/notifications/read-all")
async def mark_all_read(user=Depends(current_user)):
    await db.notifications.update_many({"user_id": str(user["_id"]), "read": False},
                                       {"$set": {"read": True}})
    return {"ok": True}
