class AdminModuleError(Exception):
    """Base class for expected administrator module failures."""


class AuthorizationError(AdminModuleError):
    """The caller is not permitted to perform the privileged operation."""


class NotFoundError(AdminModuleError):
    """The requested record does not exist."""


class ConflictError(AdminModuleError):
    """The request conflicts with the current account lifecycle state."""


class ValidationError(AdminModuleError):
    """The request payload is invalid for this operation."""


class ProviderError(AdminModuleError):
    """The authentication provider could not complete the coordinated operation."""
