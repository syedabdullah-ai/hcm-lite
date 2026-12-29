from datetime import datetime, timedelta
from jose import jwt
from fastapi import HTTPException
from passlib.context import CryptContext
from app.config import settings

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_pw(p: str) -> str:
    if not 1 <= len(p.encode()) <= 72:
        raise HTTPException(422, "Password must be 1-72 UTF-8 bytes")
    return pwd.hash(p)

def check_pw(p: str, h: str) -> bool:
    if not 1 <= len(p.encode()) <= 72:
        return False
    try:
        return pwd.verify(p, h)
    except (ValueError, TypeError):
        return False

def make_token(data: dict) -> str:
    data = {**data, "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MIN)}
    return jwt.encode(data, settings.JWT_SECRET, algorithm="HS256")

def read_token(t: str) -> dict:
    return jwt.decode(t, settings.JWT_SECRET, algorithms=["HS256"], options={"require_exp": True, "require_sub": True})