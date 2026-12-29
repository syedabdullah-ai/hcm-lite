import os
from urllib.parse import urlsplit, parse_qs
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    MONGO_URL: str
    JWT_SECRET: str
    JWT_EXPIRE_MIN: int = Field(default=720, ge=5, le=720)
    AI_API_KEY: str = ""
    AI_MODEL: str = "openai/gpt-oss-120b"
    AI_BASE: str = "https://api.groq.com/openai/v1"
    FACE_TEMPLATE_KEY: str = ""
    FACE_THRESHOLD: float = Field(default=0.45, ge=0.363, le=1)
    REQUIRE_FACE: bool = False
    OFFICE_LAT: float = 24.8607
    OFFICE_LNG: float = 67.0011
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    PUBLIC_DEMO: bool = False
    DEMO_ADMIN_EMAIL: str = "admin@example.com"
    DEMO_ADMIN_PASSWORD: str = ""
    DEMO_HR_PASSWORD: str = ""
    DEMO_EMPLOYEE_PASSWORD: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    @model_validator(mode="after")
    def deployment_safety(self):
        hosted = os.getenv("VERCEL") == "1"
        if hosted and not self.PUBLIC_DEMO:
            raise ValueError("Hosted HCM must explicitly enable PUBLIC_DEMO")
        if not self.PUBLIC_DEMO:
            return self
        if len(self.JWT_SECRET.encode()) < 32 or "change-me" in self.JWT_SECRET.lower():
            raise ValueError("PUBLIC_DEMO needs a unique random JWT_SECRET of at least 32 bytes")
        if not 16 <= len(self.DEMO_ADMIN_PASSWORD.encode()) <= 72:
            raise ValueError("PUBLIC_DEMO needs a private random admin password, 16-72 bytes")
        if self.DEMO_ADMIN_EMAIL.lower() != "admin@example.com":
            raise ValueError("Use the reserved fictional admin@example.com login")
        passwords = [self.DEMO_ADMIN_PASSWORD, self.DEMO_HR_PASSWORD, self.DEMO_EMPLOYEE_PASSWORD]
        supplied = [p for p in passwords if p]
        if any(not 16 <= len(p.encode()) <= 72 for p in supplied) or len(set(supplied)) != len(supplied):
            raise ValueError("Use separate private random passwords of 16-72 bytes for demo accounts")
        db = urlsplit(self.MONGO_URL)
        if db.path.strip("/") != "hcm_demo":
            raise ValueError("PUBLIC_DEMO requires a dedicated hcm_demo database")
        if hosted and (db.scheme != "mongodb+srv" or any(
            key.lower() in ("tls", "ssl") and any(v.lower() == "false" for v in values)
            for key, values in parse_qs(db.query).items()
        )):
            raise ValueError("Hosted demo requires an encrypted MongoDB Atlas URI")
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if not origins or any(
            urlsplit(o).scheme != "https" or not urlsplit(o).netloc or urlsplit(o).path
            or urlsplit(o).query or urlsplit(o).fragment or "*" in o
            for o in origins
        ):
            raise ValueError("PUBLIC_DEMO CORS must list exact HTTPS frontend origins")
        if self.REQUIRE_FACE or self.FACE_TEMPLATE_KEY or self.AI_API_KEY:
            raise ValueError("Public demo must not enable biometric collection or external AI")
        return self


settings = Settings()
