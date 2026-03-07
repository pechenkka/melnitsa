from app.core.exceptions import (
    AppException,
    NotFoundError,
    ConflictError,
    ValidationError,
    DatabaseError,
    RateLimitError,
)

def test_not_found_error_status_code() -> None:
    exc = NotFoundError("Lead")
    assert exc.status_code == 404
    assert exc.detail == "Lead not found"

def test_not_found_error_default_entity() -> None:
    exc = NotFoundError()
    assert exc.detail == "Resource not found"

def test_conflict_error() -> None:
    exc = ConflictError("Slug already exists")
    assert exc.status_code == 409
    assert exc.detail == "Slug already exists"

def test_validation_error() -> None:
    exc = ValidationError("Invalid email format")
    assert exc.status_code == 422
    assert exc.detail == "Invalid email format"

def test_database_error_hides_detail() -> None:
    exc = DatabaseError(log_message="Connection refused to MySQL")
    assert exc.status_code == 500
    assert exc.detail == "Internal server error"
    assert exc.log_message == "Connection refused to MySQL"

def test_rate_limit_error() -> None:
    exc = RateLimitError()
    assert exc.status_code == 429
    assert exc.detail == "Too many requests"

def test_app_exception_inherits_http_exception() -> None:
    exc = AppException(status_code=503, detail="Service unavailable")
    assert exc.status_code == 503
    assert exc.detail == "Service unavailable"

def test_log_message_defaults_to_detail() -> None:
    exc = AppException(status_code=500, detail="Something went wrong")
    assert exc.log_message == "Something went wrong"
