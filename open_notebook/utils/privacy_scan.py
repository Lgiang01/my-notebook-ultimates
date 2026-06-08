SECRET_PATTERNS = (
    "api_key",
    "secret",
    "password",
    "token",
)


def contains_secret_marker(value: str) -> bool:
    normalized = value.lower()
    return any(pattern in normalized for pattern in SECRET_PATTERNS)
