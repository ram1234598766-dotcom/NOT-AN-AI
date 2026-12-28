"""Strict HTTP JSON request parsing shared by API handlers."""
import json


class RequestValidationError(ValueError):
    """A safe client-input error with an HTTP status and stable API code."""

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.status = status


def read_json_object(stream, headers, max_bytes):
    """Read exactly one bounded JSON object from an HTTP request body."""
    if headers.get("Transfer-Encoding"):
        raise RequestValidationError(
            "unsupported_transfer_encoding",
            "Transfer-Encoding is not supported",
        )

    raw_length = headers.get("Content-Length")
    if raw_length is None or not raw_length.isascii() or not raw_length.isdigit():
        raise RequestValidationError("invalid_content_length", "Invalid Content-Length")
    try:
        length = int(raw_length)
    except ValueError:
        raise RequestValidationError("invalid_content_length", "Invalid Content-Length") from None

    if length <= 0:
        raise RequestValidationError("invalid_request", "Request body is required")
    if length > max_bytes:
        raise RequestValidationError(
            "request_too_large",
            "Request body exceeds {:,} bytes".format(max_bytes),
            413,
        )

    raw = stream.read(length)
    if len(raw) != length:
        raise RequestValidationError("incomplete_request", "Request body was incomplete")
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RequestValidationError(
            "invalid_json", "Request body must contain valid JSON"
        ) from None
    if not isinstance(payload, dict):
        raise RequestValidationError("invalid_request", "Expected a JSON object")
    return payload
