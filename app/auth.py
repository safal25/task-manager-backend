import hmac

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import Settings, get_settings
import secrets

_bearer = HTTPBearer(auto_error=False)
_SALT = "auth-token"


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt=_SALT)


def check_password(password: str, settings: Settings) -> bool:
    return hmac.compare_digest(password.encode(), settings.app_password.encode())


def create_token(settings: Settings) -> str:
    return _serializer(settings).dumps({"sub": "owner"})


def require_token(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> None:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        mcp_key = settings.mcp_api_key
        if mcp_key and secrets.compare_digest(creds.credentials,mcp_key):
            return {"user" : "owner","via" : "mcp"}
        
        _serializer(settings).loads(creds.credentials, max_age=settings.token_max_age_days * 86400)
    except BadSignature:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
