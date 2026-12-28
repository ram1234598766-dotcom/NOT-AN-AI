"""Backward-compatible API route normalization helpers."""


def normalize_api_path(path):
    """Map versioned API aliases to their existing implementation routes."""
    if path.startswith("/api/v1/"):
        return "/api/" + path[len("/api/v1/"):]
    return path
