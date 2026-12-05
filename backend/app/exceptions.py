"""
Centralized Domain Exceptions for Individual Faculty Development Summary.

Allows the service layer to raise HTTP-semantic errors without coupling
business logic directly to FastAPI's HTTPException.
"""

from fastapi import status


class AppError(Exception):
    """Base application error carrying an HTTP status code and safe message."""

    def __init__(self, detail: str, status_code: int) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


class BadRequestError(AppError):
    """Raised when input semantics or query parameters are invalid (HTTP 400)."""

    def __init__(self, detail: str = "Invalid request input.") -> None:
        super().__init__(detail=detail, status_code=status.HTTP_400_BAD_REQUEST)


class NotFoundError(AppError):
    """Raised when a requested resource does not exist (HTTP 404)."""

    def __init__(self, detail: str = "Resource not found.") -> None:
        super().__init__(detail=detail, status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppError):
    """Raised on duplicate records or relational conflict constraints (HTTP 409)."""

    def __init__(self, detail: str = "Resource conflict.") -> None:
        super().__init__(detail=detail, status_code=status.HTTP_409_CONFLICT)


class AIServiceUnavailableError(AppError):
    """Raised when external Groq AI service fails or is unconfigured (HTTP 503)."""

    def __init__(self, detail: str = "AI service is currently unavailable.") -> None:
        super().__init__(
            detail=detail, status_code=status.HTTP_503_SERVICE_UNAVAILABLE
        )
