from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    MONGO_URL: str
    JWT_SECRET: str
    JWT_EXPIRE_MIN: int = 720
    AI_API_KEY: str = ""
    AI_MODEL: str = "openai/gpt-oss-120b"
    AI_BASE: str = "https://api.groq.com/openai/v1"
    FACE_TEMPLATE_KEY: str = ""
    FACE_THRESHOLD: float = Field(default=0.45, ge=0.363, le=1)
    REQUIRE_FACE: bool = False
    OFFICE_LAT: float = 24.8607
    OFFICE_LNG: float = 67.0011
    CORS_ORIGINS: str = "*"   # comma-separated origins, or *

    class Config:
        env_file = ".env"

settings = Settings()