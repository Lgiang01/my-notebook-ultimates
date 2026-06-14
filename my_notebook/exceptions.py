class MyNotebookError(Exception):
    """Base exception class for My Notebook errors."""
    pass


class OpenNotebookError(MyNotebookError):
    """Base exception class for Open Notebook compatibility."""
    pass


class DatabaseOperationError(OpenNotebookError):
    """Raised when a database operation fails."""
    pass


class UnsupportedTypeException(OpenNotebookError):
    """Raised when an unsupported type is provided."""
    pass


class InvalidInputError(OpenNotebookError):
    """Raised when invalid input is provided."""
    pass


class NotFoundError(OpenNotebookError):
    """Raised when a requested resource is not found."""
    pass


class AuthenticationError(OpenNotebookError):
    """Raised when there's an authentication problem."""
    pass


class ConfigurationError(OpenNotebookError):
    """Raised when there's a configuration problem."""
    pass


class SecurityError(OpenNotebookError):
    """Raised when a security validation or quality gate check fails."""
    pass


class ExternalServiceError(OpenNotebookError):
    """Raised when an external service (e.g., AI model) fails."""
    pass


class RateLimitError(OpenNotebookError):
    """Raised when a rate limit is exceeded."""
    pass


class FileOperationError(OpenNotebookError):
    """Raised when a file operation fails."""
    pass


class NetworkError(OpenNotebookError):
    """Raised when a network operation fails."""
    pass


class NoTranscriptFound(OpenNotebookError):
    """Raised when no transcript is found for a video."""
    pass


class DatabaseUnavailableError(MyNotebookError):
    """Raised when the local database cannot be reached."""
    pass
