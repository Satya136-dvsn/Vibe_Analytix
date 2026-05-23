from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import hash_password
from app.api.errors import api_error
from app.api.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.api.store import store


router = APIRouter()


@router.post("/register", response_model=TokenResponse)
def register(req: RegisterRequest) -> TokenResponse:
    # Minimal validation; more (email verification, etc.) comes later.
    pw_hash = hash_password(req.password)
    try:
        tenant = store.create_tenant(email=req.email, password_hash=pw_hash)
    except ValueError as e:
        if str(e) == "email_exists":
            raise api_error(code="EMAIL_EXISTS", message="Email already registered.", http_status=409)
        raise api_error(code="REGISTER_FAILED", message="Registration failed.", http_status=400)

    token = store.issue_token(tenant_id=tenant.tenant_id)
    return TokenResponse(access_token=token.token)


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest) -> TokenResponse:
    tenant = store.get_tenant_by_email(req.email)
    if tenant is None:
        raise api_error(code="INVALID_CREDENTIALS", message="Invalid email or password.", http_status=401)
    if tenant.password_hash != hash_password(req.password):
        raise api_error(code="INVALID_CREDENTIALS", message="Invalid email or password.", http_status=401)

    token = store.issue_token(tenant_id=tenant.tenant_id)
    return TokenResponse(access_token=token.token)

