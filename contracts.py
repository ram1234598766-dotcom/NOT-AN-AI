"""Dependency-free contracts for future tool integrations (Python 3.10+)."""
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TypedDict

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

class ToolRegistry:
    """Explicit registration order; no dynamic plugin loading."""
    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if not spec['name'] or spec['name'] in self._tools:
            raise ValueError('Tool name must be nonempty and unique')
        self._tools[spec['name']] = spec

    def run_first(self, names: Sequence[str], request: str, offline: bool = False) -> Optional[Response]:
        """Run handlers in order until one returns a result."""
        for name in names:
            result = self.run(name, request, offline)
            if result is not None:
                return result
        return None

    def run(self, name: str, request: str, offline: bool = False) -> Optional[Response]:
        spec = self._tools[name]
        if offline and spec['network']:
            raise PermissionError('Network tool disabled in offline mode')
        return spec['handler'](request)
