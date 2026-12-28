"""Optional visible Chrome search. Requires Playwright and installed Chrome."""
import argparse
import json
from urllib.parse import quote, urlsplit, parse_qs, urljoin
import re

def source_url(raw):
    url = urljoin("https://www.google.com", raw)
    p = urlsplit(url)
    if p.hostname in ("www.google.com", "google.com") and p.path == "/url":
        url = parse_qs(p.query).get("q", [""])[0]
        p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.hostname == "google.com" or p.hostname.endswith(".google.com"):
        return ""
    return url

def summarize(results, question):
    words = set(re.findall(r"\w+", question.casefold()))
    candidates = []
    for r in results:
        text = r.get("snippet", "")
        for sentence in re.split(r"(?<=[.!?])\\s+", text):
            sentence = " ".join(sentence.split())
            if 25 <= len(sentence) <= 500:
                score = len(words & set(re.findall(r"\\w+", sentence.casefold())))
                if score:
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
    return "\\n".join(output) or "No relevant readable excerpts were found."

def queries(question, limit=3):
    question = " ".join(question.split())[:300]
    if not question:
        raise ValueError("Enter a question")
    return [question, question + " official sources", question + " explanation"][:limit]

def read_sources(browser, results, max_pages=3):
    for result in results[:max_pages]:
        page = browser.new_page()
        try:
            page.goto(result["url"], wait_until="domcontentloaded", timeout=15000)
            page.locator("body").wait_for(timeout=5000)
            text = page.locator("body").inner_text(timeout=5000)
            if text.strip():
                result["snippet"] = text[:12000]
        except Exception:
            pass
        finally:
            page.close()

def research(question, limit=3):
    from playwright.sync_api import sync_playwright
    results, seen = [], set()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)
        try:
            for query in queries(question, limit):
                page = browser.new_page()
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
            read_sources(browser, results)
        finally:
            browser.close()
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    print(summarize(research(args.question, args.limit), args.question))
