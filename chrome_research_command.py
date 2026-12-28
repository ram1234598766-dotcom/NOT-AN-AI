"""Explicit, local-only Chrome research command. Never imported by HTTP server."""
import argparse
import json
import browser_research

def run(question, search=None):
    """Return structured, cited search excerpts; search is injectable for tests."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a research question")
    question = question.strip()
    if len(question) > 300:
        raise ValueError("Research question must be at most 300 characters")
    search = browser_research.research if search is None else search
    results = search(question, limit=3, read_pages=False)
    sources = []
    for item in results:
        url = browser_research.source_url(item.get("url", ""))
        if not url or any(source["url"] == url for source in sources):
            continue
        sources.append({"title": item.get("title", "")[:240], "url": url,
                        "text": " ".join(item.get("snippet", "").split())[:1000],
                        "source_category": browser_research.source_category(url)})
        if len(sources) == 10:
            break
    answer = browser_research.summarize(
        [{"url": s["url"], "snippet": s["text"]} for s in sources], question)
    evidence = answer != browser_research.NO_EVIDENCE
    disagreements = browser_research.possible_disagreements(
        [{"url": source["url"], "snippet": source["text"]} for source in sources], question)
    return {"answer": answer, "sources": sources, "evidence": evidence,
            "possible_disagreements": disagreements,
            "mode": "Chrome search excerpts (not independently verified)"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    args = parser.parse_args()
    try:
        result = run(args.question)
    except ImportError:
        parser.exit(2, "Install Playwright and Google Chrome first.\n")
    except Exception:
        parser.exit(1, "Chrome research unavailable or blocked.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
