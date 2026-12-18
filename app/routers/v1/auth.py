from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import check_password, create_token
from app.config import Settings, get_settings
from app.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, settings: Settings = Depends(get_settings)) -> TokenResponse:
    if not check_password(body.password, settings):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect password")
    return TokenResponse(access_token=create_token(settings))
