
class ApiError(Exception):
    """Base exception untuk kesalahan API."""

    status_code = 500
    error_code = "INTERNAL_ERROR"

    def __init__(self, message, details=None):
        super().__init__(message)

        self.message = message
        self.details = details or []


class ValidationError(ApiError):
    """Input tidak memenuhi aturan validasi."""

    status_code = 400
    error_code = "VALIDATION_ERROR"


class NotFoundError(ApiError):
    """Data yang diminta tidak ditemukan."""

    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(ApiError):
    """Terjadi konflik data, seperti ID duplikat."""

    status_code = 409
    error_code = "CONFLICT"
