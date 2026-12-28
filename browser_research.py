"""Optional visible Chrome search. Requires Playwright and installed Chrome."""
import argparse
import json
from urllib.parse import quote, urlsplit

def queries(question, limit=3):
    question = " ".join(question.split())[:300]
    if not question:
        raise ValueError("Enter a question")
    return [question, question + " official sources", question + " explanation"][:limit]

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
                        url = link.get_attribute("href") or ""
                        title = link.locator("h3").inner_text().strip()
                        if urlsplit(url).scheme == "https" and title and url not in seen:
                            seen.add(url)
                            results.append({"title": title, "url": url, "query": query})
                finally:
                    page.close()
        finally:
            browser.close()
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    print(json.dumps(research(args.question, args.limit), ensure_ascii=False, indent=2))
