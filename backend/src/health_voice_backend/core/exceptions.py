"""Domain-specific exception hierarchy.

Centralizing exceptions keeps error handling consistent across adapters,
factories, and FastAPI exception handlers (SRP + DRY).
"""


class HealthVoiceError(Exception):
    """Base exception for all application-level errors."""


class ProviderConfigError(HealthVoiceError):
    """Raised when a configured provider is unsupported or missing credentials."""


class ProviderExecutionError(HealthVoiceError):
    """Raised when an external provider SDK call fails at runtime."""


class ClientSideProviderError(HealthVoiceError):
    """Raised when a browser-managed provider is invoked on the server."""


class GuidelineIngestionError(HealthVoiceError):
    """Raised when a clinical guideline PDF cannot be parsed or ingested."""


class AuthorizationError(HealthVoiceError):
    """Raised when a caller lacks the required RBAC role for an operation."""


class AuthenticationError(HealthVoiceError):
    """Raised when credentials or Bearer session tokens are invalid or expired."""
