"""Custom application exception hierarchy for consistent API error envelopes."""

from fastapi import status


class AppError(Exception):
    """Base application exception mapped to `{ "detail", "error_code" }`."""

    def __init__(
        self,
        detail: str,
        error_code: str = "APP_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.error_code = error_code
        self.status_code = status_code


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, detail: str = "Resource not found.") -> None:
        super().__init__(
            detail=detail,
            error_code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ConflictError(AppError):
    """Raised when an operation conflicts with existing resource state."""

    def __init__(self, detail: str = "Resource conflict.") -> None:
        super().__init__(
            detail=detail,
            error_code="RESOURCE_CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
        )


class ValidationError(AppError):
    """Raised when domain validation fails for input data or uploaded files."""

    def __init__(self, detail: str = "Invalid input.") -> None:
        super().__init__(
            detail=detail,
            error_code="VALIDATION_ERROR",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class PayloadTooLargeError(AppError):
    """Raised when an uploaded file exceeds the configured size limit."""

    def __init__(self, detail: str = "Uploaded file exceeds maximum allowed size.") -> None:
        super().__init__(
            detail=detail,
            error_code="FILE_TOO_LARGE",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )
