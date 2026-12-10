"""Framework-agnostic domain and application error contracts."""


class AppError(Exception):
    code: str = "app_error"
    http_status: int = 400

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class NotFoundError(AppError):
    code = "resource_not_found"
    http_status = 404


class AuthenticationError(AppError):
    code = "authentication_required"
    http_status = 401


class AuthorizationError(AppError):
    code = "permission_denied"
    http_status = 403


class ValidationError(AppError):
    code = "validation_error"
    http_status = 422


class ConflictError(AppError):
    code = "conflict"
    http_status = 409


class DuplicateResourceError(ConflictError):
    code = "duplicate_resource"


class DomainRuleError(AppError):
    code = "domain_rule_violation"
    http_status = 400


class InvalidStateTransitionError(ConflictError):
    code = "invalid_state_transition"


class ExternalDependencyError(AppError):
    code = "external_dependency_failure"
    http_status = 502


class ServiceUnavailableError(AppError):
    code = "service_unavailable"
    http_status = 503


class RateLimitError(AppError):
    code = "rate_limit_exceeded"
    http_status = 429

    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: int = 60,
        code: str | None = None,
    ) -> None:
        super().__init__(message, code=code)
        self.retry_after_seconds = max(1, int(retry_after_seconds))
