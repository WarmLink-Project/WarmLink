"""Error codes from section 7.1 of the specification. Raise these anywhere."""


class AppError(Exception):
    status, code, default_message = 500, "INTERNAL_ERROR", "Something went wrong"

    def __init__(self, message: str | None = None, details: list | None = None):
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


def _error(name: str, status: int, code: str, message: str) -> type[AppError]:
    return type(name, (AppError,), {"status": status, "code": code, "default_message": message})


ValidationFailed = _error("ValidationFailed", 400, "VALIDATION_ERROR", "Invalid request data")
IdempotencyKeyRequired = _error("IdempotencyKeyRequired", 400, "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required")
Unauthenticated = _error("Unauthenticated", 401, "UNAUTHENTICATED", "Authentication required")
Forbidden = _error("Forbidden", 403, "FORBIDDEN", "You do not have access to this action")
NotFound = _error("NotFound", 404, "NOT_FOUND", "Record not found")
InvalidState = _error("InvalidState", 409, "INVALID_STATE", "This action is not allowed in the current status")
InvalidTransition = _error("InvalidTransition", 409, "INVALID_TRANSITION", "Delivery status cannot change that way")
StaleVersion = _error("StaleVersion", 409, "STALE_VERSION", "The record changed; reload and try again")
InsufficientInventory = _error("InsufficientInventory", 409, "INSUFFICIENT_INVENTORY", "Not enough stock")
AlreadyExists = _error("AlreadyExists", 409, "ALREADY_EXISTS", "The record already exists")
