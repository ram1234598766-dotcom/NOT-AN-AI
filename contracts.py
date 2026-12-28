"""Validated, dependency-free contracts for local tool execution (Python 3.10+)."""
import re
from typing import Callable, Dict, List, Optional, Sequence, TypedDict


class Source(TypedDict, total=False):
    title: str
    url: str
    text: str


class Response(TypedDict):
    answer: str
    sources: List[Source]
    mode: str


class ToolSpec(TypedDict):
    name: str
    handler: Callable[[str], Optional[Response]]
    network: bool


_NAME = re.compile(r"^[a-z][a-z0-9-]{1,63}$")
_SOURCE_FIELDS = frozenset(("title", "url", "text"))


def _validate_response(result: object) -> Optional[Response]:
    if result is None:
        return None
    if not isinstance(result, dict):
        raise TypeError("Tool result must be an object or None")
    required_fields = {"answer", "sources", "mode"}
    if set(result) != required_fields:
        raise ValueError("Tool result must contain exactly answer, sources and mode")
    if not isinstance(result["answer"], str) or not result["answer"].strip():
        raise ValueError("Tool answer must be a nonempty string")
    if not isinstance(result["mode"], str) or not result["mode"].strip():
        raise ValueError("Tool mode must be a nonempty string")
    if not isinstance(result["sources"], list):
        raise TypeError("Tool sources must be a list")
    for source in result["sources"]:
        if not isinstance(source, dict):
            raise TypeError("Each source must be an object")
        if set(source) - _SOURCE_FIELDS:
            raise ValueError("Source contains unsupported fields")
        if any(not isinstance(value, str) for value in source.values()):
            raise TypeError("Source fields must be strings")
    return result  # type: ignore[return-value]


class ToolRegistry:
    """Explicit allow-list; no dynamic imports, discovery or plugin loading."""

    def __init__(self, max_request_chars: int = 20000) -> None:
        if type(max_request_chars) is not int or not 1 <= max_request_chars <= 100000:
            raise ValueError("max_request_chars must be between 1 and 100000")
        self._tools: Dict[str, ToolSpec] = {}
        self._max_request_chars = max_request_chars

    def register(self, spec: ToolSpec) -> None:
        if not isinstance(spec, dict):
            raise TypeError("Tool specification must be an object")
        if set(spec) != {"name", "handler", "network"}:
            raise ValueError("Tool specification requires name, handler and network")
        name = spec["name"]
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ValueError("Tool name must be 2-64 lowercase letters, digits or hyphens")
        if name in self._tools:
            raise ValueError("Tool name must be unique")
        if not callable(spec["handler"]):
            raise TypeError("Tool handler must be callable")
        if type(spec["network"]) is not bool:
            raise TypeError("Tool network flag must be a boolean")
        # Copy the mapping so later caller mutations cannot change registered policy.
        self._tools[name] = {
            "name": name,
            "handler": spec["handler"],
            "network": spec["network"],
        }

    def names(self) -> List[str]:
        """Return registered names in deterministic registration order."""
        return list(self._tools)

    def metadata(self) -> List[dict]:
        """Return read-only discovery metadata without exposing handlers."""
        return [
            {"name": spec["name"], "network_required": spec["network"],
             "mode": "online" if spec["network"] else "offline"}
            for spec in self._tools.values()
        ]

    def run_first(
        self, names: Sequence[str], request: str, offline: bool = False
    ) -> Optional[Response]:
        """Run handlers in order until one returns a validated result."""
        for name in names:
            result = self.run(name, request, offline)
            if result is not None:
                return result
        return None

    def run(self, name: str, request: str, offline: bool = False) -> Optional[Response]:
        if name not in self._tools:
            raise KeyError("Unknown tool: " + str(name))
        if not isinstance(request, str) or not request.strip():
            raise ValueError("Tool request must be a nonempty string")
        if len(request) > self._max_request_chars:
            raise ValueError("Tool request exceeds configured character limit")
        if type(offline) is not bool:
            raise TypeError("offline must be a boolean")
        spec = self._tools[name]
        if offline and spec["network"]:
            raise PermissionError("Network tool disabled in offline mode")
        return _validate_response(spec["handler"](request))
