from datetime import datetime, timedelta
from jose import jwt
from passlib.context import CryptContext
from app.config import settings

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_pw(p: str) -> str:
    return pwd.hash(p)

def check_pw(p: str, h: str) -> bool:
    return pwd.verify(p, h)

def make_token(data: dict) -> str:
    data = {**data, "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MIN)}
    return jwt.encode(data, settings.JWT_SECRET, algorithm="HS256")

def read_token(t: str) -> dict:
    return jwt.decode(t, settings.JWT_SECRET, algorithms=["HS256"])