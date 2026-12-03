class IngestionError(Exception):
    """Base exception for ingestion-stage failures."""


class AuthenticationError(IngestionError):
    """Raised on 401/403 provider responses; non-retriable and halts the task."""


class BudgetExhaustedError(IngestionError):
    """Raised when a provider's daily API credit budget is depleted."""