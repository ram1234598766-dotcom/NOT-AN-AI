"""Bounded, deterministic document diagnostics. No network or external packages."""
import re
from collections import Counter

MAX_CHARS = 19000

def tokens(text):
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)?", text, re.UNICODE)

def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

def validate(text):
    if not text.strip() or len(text) > MAX_CHARS:
        raise ValueError("Provide 1 to 19,000 characters of document text")

def stats(text):
    validate(text)
    words = tokens(text)
    parts = sentences(text)
    unique = {w.casefold() for w in words}
    counts = Counter(w.casefold() for w in words)
    return ("Document statistics\n"
            f"Characters: {len(text)}\nWords: {len(words)}\n"
            f"Unique words: {len(unique)}\nSentences: {len(parts)}\n"
            f"Nonempty lines: {sum(bool(x.strip()) for x in text.splitlines())}\n"
            "Most frequent words: " + ", ".join(f"{w} ({n})" for w,n in counts.most_common(10)))

def duplicates(text):
    validate(text)
    seen = {}
    groups = []
    for i, part in enumerate(sentences(text), 1):
        key = " ".join(w.casefold() for w in tokens(part))
        if not key:
            continue
        if key not in seen:
            seen[key] = [part, [i]]
        else:
            seen[key][1].append(i)
    for part, positions in seen.values():
        if len(positions) > 1:
            groups.append(f"Sentences {', '.join(map(str,positions))}: {part}")
    return "Exact token-normalized repeats (not semantic similarity):\n" + ("\n".join(groups) if groups else "No repeated sentences.")

def concordance(query, text):
    validate(text)
    if not query.strip() or len(query)>200:
        raise ValueError("Provide a search phrase of 1 to 200 characters")
    pattern = re.compile(re.escape(query.strip()), re.I)
    lines=[]
    total=0
    for match in pattern.finditer(text):
        total+=1
        if len(lines)<15:
            start=max(0,match.start()-60)
            end=min(len(text),match.end()+60)
            snippet=" ".join(text[start:end].split())
            lines.append(f"{match.start()}: {snippet}")
    return f"Literal matches: {total} (showing at most 15)\n" + ("\n".join(lines) if lines else "No literal matches.")

def handle(command):
    head, _, rest = command.partition(" ")
    key=head.casefold()
    if key not in ("/stats","/duplicates","/concordance"):
        return None
    if key=="/concordance":
        query, sep, text=rest.partition("\n")
        if not sep:
            raise ValueError("Use /concordance PHRASE followed by a newline and document text")
        answer=concordance(query,text)
    else:
        answer=stats(rest) if key=="/stats" else duplicates(rest)
    return {"answer":answer,"sources":[],"mode":"Local document diagnostics"}
