"""Explicit, truthful capability manifest for the local assistant API."""
from dataclasses import asdict, dataclass
from typing import Tuple


@dataclass(frozen=True)
class Capability:
    id: str
    name: str
    category: str
    description: str
    mode: str
    network_required: bool = False


_CAPABILITIES: Tuple[Capability, ...] = (
    Capability("calculator", "Arithmetic", "local", "Evaluate supported arithmetic expressions without executing Python code.", "offline"),
    Capability("knowledge", "Local knowledge", "learning", "Save, find and retrieve notes in the local knowledge store.", "offline"),
    Capability("text-summary", "Text summarization", "text", "Summarize text supplied in a command.", "offline"),
    Capability("text-keywords", "Keyword extraction", "text", "Extract notable terms from supplied text.", "offline"),
    Capability("text-outline", "Text outlining", "text", "Create a simple outline from supplied text.", "offline"),
    Capability("text-diff", "Text comparison", "text", "Compare text and report differences.", "offline"),
    Capability("text-replace", "Text replacement", "text", "Apply supported text replacement operations.", "offline"),
    Capability("document-tools", "Document utilities", "documents", "Run supported text-based document utilities.", "offline"),
    Capability("document-diagnostics", "Document diagnostics", "documents", "Inspect supported document content for diagnostics.", "offline"),
    Capability("report-export", "Report export", "documents", "Prepare supported report output from supplied content.", "offline"),
    Capability("conversation-history", "Conversation history", "workspace", "Create, list, retrieve and delete local conversations.", "offline"),
    Capability("history-search", "History search", "workspace", "Search saved local conversation messages.", "offline"),
    Capability("saved-research-library", "Saved research library", "research", "Save, annotate and track reading progress for research sources locally.", "offline"),
    Capability("research-collections", "Research collections", "research", "Organize saved sources into named local collections and export them as Markdown.", "offline"),
    Capability("study-planner", "Planning", "planning", "Generate a structured plan from a text request.", "offline"),
    Capability("web-search", "Web search report", "research", "Run the configured web-search reporting workflow.", "online", True),
    Capability("wikipedia-research", "Wikipedia research", "research", "Retrieve ranked encyclopedia passages and cache results locally.", "online", True),
)


def list_capabilities():
    """Return a stable, JSON-serializable snapshot; callers cannot mutate the registry."""
    return [asdict(item) for item in _CAPABILITIES]
