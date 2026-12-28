"""Optional visible Chrome search. Requires Playwright and installed Chrome."""
import argparse
import json
from urllib.parse import quote, urlsplit, parse_qs, urljoin
import re
import ipaddress
import socket
import threading

# A local HTTP server may receive concurrent requests. Never open multiple
# visible Chrome windows for simultaneous automatic research calls.
_RESEARCH_LOCK = threading.Lock()
NO_EVIDENCE = "No relevant readable excerpts were found."
STOP_WORDS = frozenset("a an and are as at be by can do does for from how in is it of on or that the this to was what when where which who why will with".split())

def topic_terms(text):
    """Return meaningful query terms; fall back for short stopword-only input."""
    tokens = {word for word in re.findall(r"[^\W_]+", text.casefold()) if not word.isdecimal()}
    return tokens - STOP_WORDS or tokens

def safe_host(url):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        if parsed.scheme != "https" or parsed.port not in (None, 443) or not host or host.casefold() == "localhost":
            return False
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443)}
        return bool(addresses) and all(ipaddress.ip_address(a).is_global for a in addresses)
    except (OSError, ValueError):
        return False

def source_url(raw):
    url = urljoin("https://www.google.com", raw)
    p = urlsplit(url)
    if p.hostname in ("www.google.com", "google.com") and p.path == "/url":
        url = parse_qs(p.query).get("q", [""])[0]
        p = urlsplit(url)
    if p.scheme != "https" or p.username or p.password or not p.hostname or p.hostname == "google.com" or p.hostname.endswith(".google.com"):
        return ""
    return url

def summarize(results, question):
    words = topic_terms(question)
    candidates = []
    for r in results:
        text = r.get("snippet", "")
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            sentence = " ".join(sentence.split())
            if 25 <= len(sentence) <= 500:
                score = len(words & topic_terms(sentence))
                required = min(2, len(words))
                if required and score >= required:
                    candidates.append((score, sentence, r["url"]))
    candidates.sort(key=lambda x: -x[0])
    seen = set()
    output = []
    for score, sentence, url in candidates:
        if sentence.casefold() in seen:
            continue
        seen.add(sentence.casefold())
        output.append(f"{sentence} [{len(output)+1}] {url}")
        if len(output) == 5:
            break
    return "\n".join(output) or NO_EVIDENCE

def queries(question, limit=3):
    question = " ".join(question.split())[:300]
    if not question:
        raise ValueError("Enter a question")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5:
        raise ValueError("Search limit must be between 1 and 5")
    return [question, question + " official sources", question + " explanation"][:limit]

def read_sources(browser, results, max_pages=3):
    for result in results[:max_pages]:
        if not safe_host(result["url"]):
            continue
        page = browser.new_page()
        try:
            page.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).scheme == "https" and safe_host(route.request.url) else route.abort())
            page.goto(result["url"], wait_until="domcontentloaded", timeout=15000)
            page.locator("body").wait_for(timeout=5000)
            text = page.locator("body").inner_text(timeout=5000)
            if text.strip():
                result["snippet"] = text[:12000]
        except Exception:
            pass
        finally:
            page.close()

def _research(question, limit=3, read_pages=False):
    from playwright.sync_api import sync_playwright
    results, seen = [], set()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)
        context = browser.new_context(service_workers="block")
        try:
            for query in queries(question, limit):
                page = context.new_page()
                try:
                    page.goto("https://www.google.com/search?q=" + quote(query), wait_until="domcontentloaded", timeout=20000)
                    page.wait_for_timeout(1500)
                    if page.locator("text=/unusual traffic|not a robot/i").count():
                        break
                    for link in page.locator("a:has(h3)").all()[:5]:
                        url = source_url(link.get_attribute("href") or "")
                        title = link.locator("h3").inner_text().strip()
                        if url and title and url not in seen:
                            seen.add(url)
                            snippet = link.locator("xpath=ancestor::div[.//h3][1]").inner_text().strip()[:1000]
                            results.append({"title": title, "url": url, "query": query, "snippet": snippet})
                finally:
                    page.close()
            if read_pages:
                read_sources(context, results)
        finally:
            browser.close()
    return results

def research(question, limit=3, read_pages=False):
    """Validate first and allow at most one visible Chrome session per process."""
    queries(question, limit)
    if not _RESEARCH_LOCK.acquire(blocking=False):
        raise RuntimeError("Chrome research is already running")
    try:
        return _research(question, limit, read_pages)
    finally:
        _RESEARCH_LOCK.release()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--read-pages", action="store_true", help="Opt in to visiting third-party sources")
    args = parser.parse_args()
    print(summarize(research(args.question, args.limit, args.read_pages), args.question))
