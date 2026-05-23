from __future__ import annotations

from fastapi import APIRouter

from app.config import settings


router = APIRouter()


@router.get("/health")
def health() -> dict:
    """
    MVP liveness endpoint.

    Notes:
    - Kept deterministic and lightweight (no blocking DB probes by default).
    - Readiness checks can be added behind a separate endpoint/flag in later waves.
    """
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}

