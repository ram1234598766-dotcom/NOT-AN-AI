"""Optional visible Chrome search. Requires Playwright and installed Chrome."""
import argparse
import asyncio
import json
from urllib.parse import quote, urlsplit, parse_qs, urljoin, urldefrag
import re
import ipaddress
import socket
import threading

# A local HTTP server may receive concurrent requests. Never open multiple
# visible Chrome windows for simultaneous automatic research calls.
_RESEARCH_LOCK = threading.Lock()
NO_EVIDENCE = "No relevant readable excerpts were found."
CHALLENGE_TEXT = r"unusual traffic|not a robot|verify you are human|captcha"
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
    """Accept only valid external HTTPS result URLs; malformed links are ignored."""
    try:
        url = urljoin("https://www.google.com", raw)
        p = urlsplit(url)
        if p.hostname in ("www.google.com", "google.com") and p.path == "/url":
            url = parse_qs(p.query).get("q", [""])[0]
            p = urlsplit(url)
        host = p.hostname.casefold().rstrip(".") if p.hostname else ""
        if (p.scheme != "https" or p.username or p.password or not host
                or p.port not in (None, 443) or host == "google.com"
                or host.endswith(".google.com") or host == "localhost"
                or host.endswith((".localhost", ".local", ".internal"))):
            return ""
        try:
            if not ipaddress.ip_address(host).is_global:
                return ""
        except ValueError:
            pass
        # Fragments identify sections, not independent sources.
        return urldefrag(url).url
    except (ValueError, UnicodeError):
        return ""

def source_category(raw_url):
    """Classify the registrable host by its public-sector/academic suffix only.

    This is a domain-label hint, not proof that a page is authoritative or accurate.
    """
    try:
        host = urlsplit(raw_url).hostname
        host = host.casefold().rstrip(".") if host else ""
    except ValueError:
        return "general"
    if any(host == suffix or host.endswith("." + suffix)
           for suffix in ("gov", "gov.in", "nic.in")):
        return "government-domain"
    if any(host == suffix or host.endswith("." + suffix)
           for suffix in ("edu", "ac.in", "edu.in", "ac.uk")):
        return "academic-domain"
    return "general"

def coverage_report(results, question):
    """Describe observed search coverage without scoring truth or source quality."""
    terms = topic_terms(question)
    found = set()
    hosts = set()
    origins = {"search": 0, "page": 0, "unknown": 0}
    categories = {"government-domain": 0, "academic-domain": 0, "general": 0}
    for result in results:
        snippet = result.get("snippet", "")
        if snippet:
            found.update(terms & topic_terms(snippet))
            origin = result.get("snippet_origin", "unknown")
            origins[origin if origin in ("search", "page") else "unknown"] += 1
        url = result.get("url", "")
        try:
            host = (urlsplit(url).hostname or "").casefold().rstrip(".")
            host = host[4:] if host.startswith("www.") else host
        except ValueError:
            host = ""
        if host:
            hosts.add(host)
            categories[source_category(url)] += 1
    return {
        "topic_terms_found": sorted(found),
        "topic_terms_total": len(terms),
        "result_excerpts": sum(bool(row.get("snippet")) for row in results),
        "distinct_domains": len(hosts),
        "excerpt_origins": origins,
        "domain_label_counts": categories,
    }


def summarize(results, question):
    """Extract relevant sentences and group exact matches across distinct hosts.

    Exact excerpt repetition across domains is not independent corroboration; pages
    may copy or syndicate the same text, and repetition does not establish truth.
    """
    words = topic_terms(question)
    # Require both a minimum overlap and proportional coverage for longer
    # questions; otherwise two incidental terms can admit a largely unrelated page.
    required = min(len(words), max(2, (len(words) + 3) // 4))
    grouped = {}
    for result in results:
        text = result.get("snippet", "")
        url = result.get("url", "")
        try:
            host = (urlsplit(url).hostname or "").casefold().rstrip(".")
            host = host[4:] if host.startswith("www.") else host
        except ValueError:
            host = ""
        if not host:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            sentence = " ".join(sentence.split())
            if not 25 <= len(sentence) <= 500:
                continue
            score = len(words & topic_terms(sentence))
            if not required or score < required:
                continue
            coverage = score / len(words)
            key = sentence.casefold()
            entry = grouped.setdefault(key, {"score": score, "coverage": coverage, "sentence": sentence, "hosts": {}})
            entry["hosts"].setdefault(host, url)
    def evidence_rank(item):
        # Deterministic, explainable ranking: topic coverage first, then useful
        # detail, then distinct hosts. Length is capped so verbosity alone
        # cannot dominate; exact repeats remain grouped, not treated as truth.
        content_terms = topic_terms(item["sentence"])
        detail = min(len(content_terms), 40)
        length_band = min(len(item["sentence"]), 240)
        # Distinct-host recurrence is a weak diversity signal, so use it only
        # after topical coverage and detail, but before sentence length.
        return (-item["coverage"], -item["score"], -detail, -len(item["hosts"]),
                -length_band, item["sentence"].casefold())

    candidates = sorted(grouped.values(), key=evidence_rank)
    output = []
    for item in candidates[:5]:
        urls = list(item["hosts"].values())[:3]
        citations = "; ".join(urls)
        note = (f" (identical excerpt found on {len(item['hosts'])} distinct domains; may be syndicated, not independent corroboration)"
                if len(item["hosts"]) > 1 else "")
        output.append(f"{item['sentence']} [{len(output)+1}] {citations}{note}")
    if not output:
        return NO_EVIDENCE
    profile = coverage_report(results, question)
    origins = profile["excerpt_origins"]
    labels = profile["domain_label_counts"]
    origin_text = ", ".join(f"{key}: {value}" for key, value in origins.items() if value) or "not recorded"
    label_text = ", ".join(f"{key}: {value}" for key, value in labels.items() if value) or "not classified"
    found = len(profile["topic_terms_found"])
    total = profile["topic_terms_total"]
    output.append(
        f"\nResearch coverage (descriptive, not a quality score): "
        f"{found}/{total} query terms observed across {profile['result_excerpts']} excerpts "
        f"from {profile['distinct_domains']} distinct domains. "
        f"Excerpt origin — {origin_text}. Domain labels — {label_text}. "
        "Primary-source status is not assessed; domain labels do not establish authority or accuracy."
    )
    return "\n".join(output)


_DISAGREEMENT_PAIRS = (
    ("increase", "decrease"), ("increases", "decreases"),
    ("increased", "decreased"), ("increasing", "decreasing"),
    ("higher", "lower"), ("high", "low"),
    ("positive", "negative"), ("safe", "unsafe"),
    ("effective", "ineffective"), ("true", "false"),
    ("present", "absent"), ("supports", "opposes"),
    ("support", "oppose"), ("causes", "prevents"),
)

def context_qualifiers(sentence):
    """Extract visible qualifiers that can change how two claims compare."""
    text = sentence.casefold()
    values = set(re.findall(
        r"\b(?:19|20)\d{2}\b|\b\d+(?:\.\d+)?\s*(?:%|percent|°c|°f|celsius|fahrenheit|kg|g|mg|km|m|cm|mm|seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b",
        text))
    for label, pattern in (
        ("conditional", r"\b(?:if|when|under|during|without|with|only|unless)\b"),
        ("population", r"\b(?:adults?|children|infants?|students?|patients?|men|women|older adults?|young people)\b"),
        ("setting", r"\b(?:in vitro|in vivo|laboratory|clinical|field study|simulation)\b"),
    ):
        if re.search(pattern, text):
            values.add(label)
    return values


def possible_disagreements(results, question, limit=3):
    """Return cautious lexical disagreement hints, never semantic verdicts."""
    words = topic_terms(question)
    required = min(2, len(words))
    if not required or not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        return []
    statements = []
    for result in results:
        url = result.get("url", "")
        try:
            host = (urlsplit(url).hostname or "").casefold().rstrip(".")
            host = host[4:] if host.startswith("www.") else host
        except ValueError:
            continue
        if not host:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", result.get("snippet", "")):
            sentence = " ".join(sentence.split())
            tokens = topic_terms(sentence)
            if 25 <= len(sentence) <= 500 and len(words & tokens) >= required:
                statements.append({"text": sentence, "url": url, "host": host,
                                   "tokens": tokens})
    hints = []
    seen = set()
    for index, left in enumerate(statements):
        left_words = set(re.findall(r"[^\W_]+", left["text"].casefold()))
        for right in statements[index + 1:]:
            if left["host"] == right["host"] or left["text"].casefold() == right["text"].casefold():
                continue
            right_words = set(re.findall(r"[^\W_]+", right["text"].casefold()))
            opposing = next(((a, b) for a, b in _DISAGREEMENT_PAIRS
                             if (a in left_words and b in right_words)
                             or (b in left_words and a in right_words)), None)
            if not opposing:
                continue
            key = tuple(sorted((left["text"].casefold(), right["text"].casefold())))
            if key in seen:
                continue
            seen.add(key)
            left_context = context_qualifiers(left["text"])
            right_context = context_qualifiers(right["text"])
            context_differs = left_context != right_context
            hints.append({
                "type": ("possible-contextual-difference" if context_differs
                         else "possible-disagreement"),
                "signal": f"opposing terms: {opposing[0]} / {opposing[1]}",
                "context_signals": {
                    "first": sorted(left_context),
                    "second": sorted(right_context),
                    "shared": sorted(left_context & right_context),
                    "first_only": sorted(left_context - right_context),
                    "second_only": sorted(right_context - left_context),
                    "differs": context_differs,
                },
                "comparison_signals": {
                    "shared_topic_terms": sorted(left["tokens"] & right["tokens"] & words),
                    "shared_context_count": len(left_context & right_context),
                    "context_difference_count": len(left_context ^ right_context),
                    "different_hosts": [left["host"], right["host"]],
                },
                "statements": [
                    {"text": left["text"], "url": left["url"], "host": left["host"]},
                    {"text": right["text"], "url": right["url"], "host": right["host"]},
                ],
                "caveat": (
                    "Visible dates, units, conditions, populations, or settings differ; "
                    "these claims may not be directly comparable. Heuristic only."
                    if context_differs else
                    "Lexical heuristic only; context may explain the difference."
                ),
            })
            if len(hints) >= limit:
                return hints
    return hints

def queries(question, limit=3):
    """Build deterministic, intent-aware variants while retaining the exact question first."""
    question = " ".join(question.split())[:300]
    if not question:
        raise ValueError("Enter a question")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5:
        raise ValueError("Search limit must be between 1 and 5")
    lowered = question.casefold()
    if re.search(r"\b(?:compare|comparison|difference|differences|versus|vs)\b", lowered):
        intent_variant = question + " comparison key differences"
    elif re.search(r"\b(?:latest|current|today|recent|updated|updates)\b", lowered):
        intent_variant = question + " latest updates"
    elif re.search(r"\b(?:how|process|steps|procedure|workflow)\b", lowered):
        intent_variant = question + " how it works step by step"
    elif re.search(r"\b(?:why|cause|causes|reason|reasons)\b", lowered):
        intent_variant = question + " causes and reasons"
    else:
        intent_variant = question + " explanation"
    candidates = [question, question + " official sources", intent_variant,
                  question + " primary research", question + " detailed guide"]
    variants = []
    seen = set()
    for candidate in candidates:
        key = " ".join(candidate.casefold().split())
        if key not in seen:
            seen.add(key)
            variants.append(candidate)
        if len(variants) == limit:
            break
    return variants

async def read_sources(browser, results, max_pages=3):
    async def route_request(route):
        url = route.request.url
        allowed = urlsplit(url).scheme == "https" and await asyncio.to_thread(safe_host, url)
        await (route.continue_() if allowed else route.abort())

    async def read_one(result):
        if not await asyncio.to_thread(safe_host, result["url"]):
            return
        page = None
        try:
            page = await browser.new_page()
            await page.route("**/*", route_request)
            await page.goto(result["url"], wait_until="domcontentloaded", timeout=15000)
            # A verification page is not evidence from the destination.
            if await has_challenge(page):
                return
            text = await page.locator("body").inner_text(timeout=5000)
            if text.strip():
                result["snippet"] = text[:12000]
                result["snippet_origin"] = "page"
        except Exception:
            # Keep the original search excerpt when a page cannot be read.
            return
        finally:
            if page is not None:
                await page.close()

    # The caller bounds this optional work; preserve result order in-place.
    await asyncio.gather(*(read_one(result) for result in results[:max_pages]))

def choose_excerpt(candidates, title):
    """Select bounded result-card text, never a heading alone."""
    heading = " ".join(title.split())
    for candidate in candidates:
        text = " ".join(candidate.split())
        if len(text) > 2000 or not text.startswith(heading):
            continue
        remainder = text[len(heading):].lstrip(" -–—|")
        if len(remainder) >= 25:
            return remainder[:1000]
    return ""

async def result_excerpt(link, title):
    """Inspect nearby result-card containers, stopping before page-wide text."""
    candidates = await link.evaluate("""(element) => {
        const texts = [];
        for (let node = element, i = 0; node && i < 5; node = node.parentElement, i++) {
            const text = node.innerText || "";
            if (text.length > 2000) break;
            texts.push(text);
        }
        return texts;
    }""")
    return choose_excerpt(candidates, title)

async def has_challenge(page):
    """Detect known verification pages without attempting to bypass them."""
    return bool(await page.locator(f"text=/{CHALLENGE_TEXT}/i").count())

async def search_tab(context, query):
    """Search one visible tab; a failed or challenged tab contributes no results."""
    from playwright.async_api import Error
    page = await context.new_page()
    try:
        await page.goto("https://www.google.com/search?q=" + quote(query),
                        wait_until="domcontentloaded", timeout=20000)
        # Check before waiting so a verification page is not mistaken for a slow search.
        if await has_challenge(page):
            return []
        try:
            await page.locator("a:has(h3)").first.wait_for(timeout=8000)
        except Error:
            return []
        if await has_challenge(page):
            return []
        results = []
        for link in (await page.locator("a:has(h3)").all())[:5]:
            try:
                url = source_url(await link.get_attribute("href") or "")
                title = (await link.locator("h3").inner_text()).strip()
                if url and title:
                    snippet = await result_excerpt(link, title)
                    results.append({"title": title, "url": url, "query": query, "snippet": snippet,
                                    "snippet_origin": "search"})
            except Error:
                continue
        return results
    except Error:
        return []
    finally:
        await page.close()

def merge_results(batches):
    """Deduplicate in query order, regardless of tab completion order."""
    seen, results = set(), []
    for batch in batches:
        for result in batch:
            if result["url"] not in seen:
                seen.add(result["url"])
                results.append(result)
    return results

def successful_batches(batches):
    """Keep successful lists, skip ordinary failures, and propagate control exceptions."""
    successful = []
    for batch in batches:
        if isinstance(batch, BaseException) and not isinstance(batch, Exception):
            raise batch
        if isinstance(batch, list):
            successful.append(batch)
    return successful

async def gather_searches(context, search_queries, search_fn=None):
    """Run independent tabs concurrently and retain successful result batches."""
    if search_fn is None:
        search_fn = search_tab
    batches = await asyncio.gather(
        *(search_fn(context, query) for query in search_queries),
        return_exceptions=True,
    )
    return successful_batches(batches)

async def _research_async(question, limit=3, read_pages=False):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome", headless=False)
        try:
            context = await browser.new_context(service_workers="block")
            batches = await gather_searches(context, queries(question, limit))
            results = merge_results(batches)
            if read_pages:
                await read_sources(context, results)
            return results
        finally:
            await browser.close()

def _research(question, limit=3, read_pages=False):
    return asyncio.run(_research_async(question, limit, read_pages))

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
