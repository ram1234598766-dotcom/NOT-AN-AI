"""Explicit, extractive local text tools; never calls a network service."""
import re
from collections import Counter

STOP = set("a an and are as at be by for from has he in is it its of on or that the their this to was were will with".split())
COMMAND = re.compile(r"^/(summarize|keywords|outline)(?:\s+|$)", re.I)

def words(text):
    return re.findall(r"[^\W_]+", text.casefold())

def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

def analyze(command, text):
    if not text.strip():
        return "Paste text after the command."
    tokens = [w for w in words(text) if len(w) > 2 and w not in STOP]
    counts = Counter(tokens)
    if command == "keywords":
        if not counts:
            return "No keywords found."
        return "Keywords (word frequency):\n" + "\n".join(f"{w}: {n}" for w, n in sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:10])
    parts = sentences(text)
    if not parts:
        return "No text found."
    if command == "outline":
        return "Extracted outline (opening words, not generated headings):\n" + "\n".join(f"{i}. {' '.join(words(s)[:8])}" for i, s in enumerate(parts, 1))
    if not counts:
        return "\n".join(parts[:3])
    scored = []
    for i, s in enumerate(parts):
        ws = [w for w in words(s) if w in counts]
        score = sum(counts[w] for w in ws) / max(1, len(words(s)))
        scored.append((-score, i))
    chosen = sorted(i for _, i in sorted(scored)[:min(3, len(parts))])
    return "Extractive summary (original sentences):\n" + " ".join(parts[i] for i in chosen)

def handle(query):
    match = COMMAND.match(query)
    if not match:
        return None
    command = match.group(1).lower()
    text = query[match.end():].strip()
    return {"answer": analyze(command, text), "sources": [], "mode": "local text tools"}
