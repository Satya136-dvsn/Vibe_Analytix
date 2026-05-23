from __future__ import annotations

import hashlib

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.errors import api_error
from app.api.store import store
from app.config import settings
import redis.asyncio as redis
from datetime import datetime, timezone

_bearer = HTTPBearer(auto_error=False)

redis_client = redis.from_url(settings.redis_url, decode_responses=True)


def hash_password(password: str) -> str:
    # MVP placeholder (replace with passlib/bcrypt later).
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_current_tenant_id(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials:
        raise api_error(code="UNAUTHENTICATED", message="Missing bearer token.", http_status=401)

    token = store.get_token(creds.credentials)
    if token is None:
        raise api_error(code="UNAUTHENTICATED", message="Invalid token.", http_status=401)

    tenant = store.get_tenant_by_id(token.tenant_id)
    if tenant is None:
        raise api_error(code="UNAUTHENTICATED", message="Unknown tenant.", http_status=401)

    return tenant.tenant_id


async def check_rate_limit(tenant_id: str = Depends(get_current_tenant_id)) -> str:
    """Enforce daily rate limits per tenant based on their tier using Redis."""
    tenant = store.get_tenant_by_id(tenant_id)
    if not tenant:
        raise api_error(code="UNAUTHENTICATED", message="Unknown tenant.", http_status=401)
        
    tier = tenant.tier.value if hasattr(tenant.tier, "value") else tenant.tier
    if tier == "PREMIUM":
        limit = settings.rate_limit_premium_per_day
    elif tier == "FREE":
        limit = settings.rate_limit_free_per_day
    else:
        limit = settings.rate_limit_guest_per_day
        
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"rate_limit:{tenant_id}:{today}"
    
    # Increment counter
    current = await redis_client.incr(key)
    if current == 1:
        # Expire after 24 hours + 1 hour buffer
        await redis_client.expire(key, 25 * 3600)
        
    if current > limit:
        raise api_error(
            code="RATE_LIMIT_EXCEEDED",
            message=f"Daily limit of {limit} jobs reached for your tier.",
            http_status=429,
            details={"tier": tier, "limit": limit}
        )
        
    return tenant_id
