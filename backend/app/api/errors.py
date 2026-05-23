from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status


def api_error(
    *,
    code: str,
    message: str,
    http_status: int = status.HTTP_400_BAD_REQUEST,
    details: dict[str, Any] | None = None,
) -> HTTPException:
    """
    Create a deterministic API error envelope.

    Contract:
    {
      "error": {
        "code": "...",
        "message": "...",
        "details": {...}
      }
    }
    """
    return HTTPException(
        status_code=http_status,
        detail={"error": {"code": code, "message": message, "details": details or {}}},
    )

