from __future__ import annotations

from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(self, status: int, code: str, message: str, **extra) -> None:
        super().__init__(status_code=status, detail={"code": code, "message": message, **extra})


def not_found(what: str = "Resource") -> AppError:
    # Same response whether the object is missing or belongs to another dealer (no existence oracle).
    return AppError(404, "not_found", f"{what} not found")


def forbidden(message: str = "You do not have permission for this action") -> AppError:
    return AppError(403, "forbidden", message)


def conflict(message: str, **extra) -> AppError:
    return AppError(409, "stale", message, **extra)


def rate_limited() -> AppError:
    return AppError(429, "rate_limited", "Too many requests. Please wait a moment and try again.")
