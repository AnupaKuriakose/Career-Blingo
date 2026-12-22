"""JWT Authentication routes with SauceDemo-style demo accounts."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)

DEMO_USERS = {
    "alex_rivera": {"password": "blingo123", "role": "candidate", "display_name": "Alex Rivera"},
    "senior_swe": {"password": "blingo123", "role": "candidate", "display_name": "Senior SWE"},
}


class LoginRequest(BaseModel):
    username: str
    password: str


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _jwt_secret() -> bytes:
    settings = get_settings()
    secret = getattr(settings, "jwt_secret", None) or "career-blingo-dev-jwt-secret-change-in-prod-32chars"
    return secret.encode("utf-8")


def create_jwt_token(username: str, role: str, display_name: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    exp = int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp())
    payload = _b64url(json.dumps({"sub": username, "role": role, "name": display_name, "exp": exp}).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def verify_jwt_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="Invalid token format.")
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = _b64url(hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected_sig):
        raise HTTPException(status_code=401, detail="Invalid token signature.")
    payload = json.loads(_b64url_decode(parts[1]))
    if payload.get("exp", 0) < int(datetime.now(timezone.utc).timestamp()):
        raise HTTPException(status_code=401, detail="Token expired.")
    return payload


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(security)) -> dict:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization Bearer token.")
    return verify_jwt_token(creds.credentials)


@router.post("/login")
def login(payload: LoginRequest) -> dict:
    user = DEMO_USERS.get(payload.username.strip())
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_jwt_token(payload.username.strip(), user["role"], user["display_name"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"username": payload.username.strip(), "role": user["role"], "display_name": user["display_name"]},
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {"username": user["sub"], "role": user["role"], "display_name": user["name"]}
