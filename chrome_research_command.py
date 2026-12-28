"""Explicit, local-only Chrome research command. Never imported by HTTP server."""
import argparse
import json
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
import browser_research


def source_key(url):
    """Canonicalize URL identity without dropping meaningful query parameters."""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").casefold().rstrip(".")
    host = host[4:] if host.startswith("www.") else host
    port = parsed.port
    path = parsed.path.rstrip("/") or "/"
    return host, port if port not in (None, 443) else None, path, parsed.query


def safe_source_host(url):
    """Return a normalized host, or an empty string for malformed URLs."""
    try:
        return source_key(url)[0]
    except (TypeError, ValueError):
        return ""


def near_duplicate_domains(source, sources, threshold=0.85):
    """Find other domains with strongly overlapping excerpt sentences.

    This is a lexical similarity hint, not proof of copying or independence.
    """
    host = source_key(source["url"])[0]
    own_sentences = [
        browser_research.topic_terms(sentence)
        for sentence in browser_research.re.split(
            r"(?<=[.!?])\s+", source.get("text", ""))
    ]
    own_sentences = [tokens for tokens in own_sentences if len(tokens) >= 6]
    matches = set()
    for other in sources:
        other_host = source_key(other["url"])[0]
        if not other_host or other_host == host:
            continue
        for sentence in browser_research.re.split(
                r"(?<=[.!?])\s+", other.get("text", "")):
            tokens = browser_research.topic_terms(sentence)
            if len(tokens) < 6:
                continue
            for own in own_sentences:
                union = own | tokens
                similarity = len(own & tokens) / len(union) if union else 0
                if similarity >= threshold:
                    matches.add(other_host)
                    break
            if other_host in matches:
                break
    return len(matches)

def original_record_locator_hint(title, url, text):
    """Spot common scholarly/record identifiers without claiming source primacy."""
    host = source_key(url)[0]
    excerpt = " ".join((title + " " + text).split())
    doi_matches = browser_research.re.findall(
        r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", excerpt, flags=browser_research.re.I)
    doi_matches = [value.rstrip(".,;:)") for value in doi_matches]
    arxiv_matches = browser_research.re.findall(
        r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?\b", excerpt, flags=browser_research.re.I)
    record_hosts = (
        "doi.org", "arxiv.org", "pubmed.ncbi.nlm.nih.gov",
        "clinicaltrials.gov", "data.gov", "zenodo.org", "osf.io",
    )
    direct_record = any(host == domain or host.endswith("." + domain)
                        for domain in record_hosts)
    if direct_record:
        kind = "direct-record-url-candidate"
        basis = "The result URL uses a recognizable identifier or record-host pattern."
    elif doi_matches or arxiv_matches:
        kind = "identifier-mentioned-in-excerpt"
        basis = "A DOI or arXiv-style identifier appears in visible title or excerpt text."
    else:
        kind = "no-recognized-record-locator"
        basis = "No recognized DOI, arXiv identifier, or record-host pattern was detected."
    return {
        "original_record_locator_hint": kind,
        "original_record_identifiers": sorted(set(doi_matches + arxiv_matches))[:5],
        "original_record_locator_basis": basis,
        "original_record_locator_note": (
            "Locator hints can help find a potentially relevant record. They do not "
            "confirm that it is the original work, that it supports the report, or "
            "that it is authoritative or accurate."
        ),
    }




def citation_target_matches(reference_url, identifier, sources, exclude_url=""):
    """Return distinct current results matching an explicit URL or identifier."""
    target_key = source_key(reference_url) if reference_url else None
    excluded_key = source_key(exclude_url) if exclude_url else None
    normalized_identifier = (identifier or "").casefold().strip()
    matches = []
    seen = set()
    for candidate in sources:
        if not isinstance(candidate, dict):
            continue
        candidate_url = candidate.get("url", "")
        candidate_key = None
        if candidate_url:
            if not isinstance(candidate_url, str):
                continue
            safe_candidate_url = browser_research.source_url(candidate_url)
            if not safe_candidate_url:
                continue
            candidate_url = safe_candidate_url
            try:
                candidate_key = source_key(candidate_url)
            except (TypeError, ValueError):
                continue
        if excluded_key and candidate_key == excluded_key:
            continue
        url_match = bool(target_key and candidate_key == target_key)
        identifier_match = citation_identifier_visible(normalized_identifier, candidate)
        if not url_match and not identifier_match:
            continue
        identity = candidate_key or (
            candidate.get("title", ""),
            candidate.get("text", ""),
        )
        if identity in seen:
            continue
        seen.add(identity)
        matches.append(candidate)
    return matches


def citation_target_match(reference_url, identifier, sources, exclude_url=""):
    """Return the first matching result for legacy single-result displays."""
    matches = citation_target_matches(reference_url, identifier, sources, exclude_url)
    return matches[0] if matches else None

def citation_match_details(reference_url, identifier, matches):
    """Return a bounded, display-safe summary of distinct citation match candidates."""
    details = []
    for candidate in matches[:5]:
        url = browser_research.source_url(candidate.get("url", ""))
        if not url:
            continue
        details.append({
            "title": candidate.get("title", "") if isinstance(candidate.get("title", ""), str) else "",
            "url": url,
            "domain": safe_source_host(url),
            "match_basis": citation_match_basis(reference_url, identifier, candidate),
        })
    return details


def citation_reference_context(text, start, end, max_chars=280):
    """Return bounded sentence context around a visible citation token."""
    if not isinstance(text, str) or not text:
        return ""
    start = max(0, min(len(text), start))
    end = max(start, min(len(text), end))
    left_boundaries = list(browser_research.re.finditer(
        r"(?<=[.!?])\s+", text[:start]))
    left = left_boundaries[-1].end() if left_boundaries else 0
    right_match = browser_research.re.search(
        r"(?<=[.!?])\s+", text[end:])
    right = end + right_match.start() if right_match else len(text)
    context = " ".join(text[left:right].split()).strip()
    if len(context) <= max_chars:
        return context
    token_start = max(0, start - left)
    token_end = max(token_start, end - left)
    before = max(0, token_start - max_chars // 2)
    after = min(len(context), token_end + max_chars // 2)
    if after - before > max_chars:
        after = before + max_chars
    if token_end > after:
        after = token_end
        before = max(0, after - max_chars)
    excerpt = context[before:after].strip()
    if before:
        excerpt = "…" + excerpt
    if after < len(context):
        excerpt += "…"
    return excerpt[:max_chars]


def citation_identifier_visible(identifier, candidate):
    """Match an identifier as a complete token, not a substring of another ID."""
    normalized = (identifier or "").casefold().strip()
    if not normalized or not isinstance(candidate, dict):
        return False
    visible = " ".join(
        value for value in (
            candidate.get("url", ""),
            candidate.get("title", ""),
            candidate.get("text", ""),
        ) if isinstance(value, str)
    )
    pattern = (
        r"(?<![A-Z0-9])" + browser_research.re.escape(normalized)
        + r"(?![A-Z0-9])"
    )
    return bool(browser_research.re.search(
        pattern, visible, flags=browser_research.re.I))


def citation_match_basis(reference_url, identifier, candidate):
    """Describe the observable basis for a citation-to-result match."""
    candidate_url = candidate.get("url", "")
    if reference_url and candidate_url:
        try:
            if source_key(reference_url) == source_key(candidate_url):
                return "canonical-url"
        except ValueError:
            pass
    if citation_identifier_visible(identifier, candidate):
        return "visible-identifier"
    return "unspecified"


def explicit_citation_trail(source, sources):
    """Extract only URLs/identifiers explicitly visible in an excerpt."""
    text = source.get("text", "") if isinstance(source.get("text", ""), str) else ""
    url_matches = browser_research.re.finditer(
        r"https://[^\s<>\"']+", text, flags=browser_research.re.I)
    doi_matches = browser_research.re.finditer(
        r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", text,
        flags=browser_research.re.I)
    references = []
    seen = set()
    for match in url_matches:
        raw = match.group(0)
        cleaned = raw.rstrip(".,;:!?)\u005d}")
        safe_url = browser_research.source_url(cleaned)
        if not safe_url:
            continue
        key = source_key(safe_url)
        if not key or key in seen or key == source_key(source.get("url", "")):
            continue
        seen.add(key)
        matched_candidates = citation_target_matches(
            safe_url, "", sources, source.get("url", ""))
        matched = matched_candidates[0] if matched_candidates else None
        matched_domains = sorted({
            safe_source_host(item.get("url", ""))
            for item in matched_candidates if safe_source_host(item.get("url", ""))
        })
        references.append({
            "url": safe_url,
            "matched_search_result_count": len(matched_candidates),
            "matched_search_result_domains": matched_domains[:5],
            "matched_search_results": citation_match_details(safe_url, "", matched_candidates),
            "reference_context": citation_reference_context(
                text, match.start(), match.start() + len(cleaned)),
            "relationship": "explicit-url-in-excerpt",
            "matched_search_result": bool(matched),
            "match_basis": citation_match_basis(safe_url, "", matched) if matched else "",
            "matched_title": matched.get("title", "") if matched else "",
            "matched_search_result_url": matched.get("url", "") if matched else "",
        })
    for match in doi_matches:
        raw = match.group(0)
        identifier = raw.rstrip(".,;:)")
        safe_url = "https://doi.org/" + identifier
        key = source_key(safe_url)
        if key in seen:
            continue
        seen.add(key)
        matched_candidates = citation_target_matches(
            safe_url, identifier, sources, source.get("url", ""))
        matched = matched_candidates[0] if matched_candidates else None
        matched_domains = sorted({
            source_key(item.get("url", ""))[0]
            for item in matched_candidates if item.get("url")
        })
        references.append({
            "url": safe_url,
            "matched_search_result_count": len(matched_candidates),
            "matched_search_result_domains": matched_domains[:5],
            "matched_search_results": citation_match_details(safe_url, identifier, matched_candidates),
            "reference_context": citation_reference_context(
                text, match.start(), match.start() + len(identifier)),
            "relationship": "doi-identifier-in-excerpt",
            "identifier": identifier,
            "matched_search_result": bool(matched),
            "match_basis": citation_match_basis(safe_url, identifier, matched) if matched else "",
            "matched_title": matched.get("title", "") if matched else "",
            "matched_search_result_url": matched.get("url", "") if matched else "",
        })
    return {
        "explicit_citation_references": references[:8],
        "explicit_citation_reference_count": len(references),
        "explicit_citation_references_omitted": max(0, len(references) - 8),
        "explicit_citation_trail_note": (
            "Only URLs and DOI identifiers visible in the excerpt are listed; at most "
            "eight are displayed. A visible reference does not prove that the target "
            "supports the report, is the original work, or was actually consulted "
            "by its author."
        ),
    }


def source_relationship_signals(source, sources):
    """Describe visible cross-domain overlap; never infer publisher relationships."""
    own_host = source_key(source["url"])[0]
    own_title = browser_research.topic_terms(source.get("title", ""))
    own_sentences = {
        " ".join(sentence.casefold().split())
        for sentence in browser_research.re.split(
            r"(?<=[.!?])\s+", source.get("text", ""))
        if len(browser_research.topic_terms(sentence)) >= 6
    }
    exact_excerpt_hosts = set()
    similar_title_hosts = set()
    for other in sources:
        other_host = source_key(other["url"])[0]
        if not other_host or other_host == own_host:
            continue
        other_title = browser_research.topic_terms(other.get("title", ""))
        if len(own_title) >= 3 and len(other_title) >= 3:
            union = own_title | other_title
            if union and len(own_title & other_title) / len(union) >= 0.75:
                similar_title_hosts.add(other_host)
        other_sentences = {
            " ".join(sentence.casefold().split())
            for sentence in browser_research.re.split(
                r"(?<=[.!?])\s+", other.get("text", ""))
            if len(browser_research.topic_terms(sentence)) >= 6
        }
        if own_sentences & other_sentences:
            exact_excerpt_hosts.add(other_host)
    return {
        "exact_excerpt_match_domains": sorted(exact_excerpt_hosts),
        "exact_excerpt_match_domain_count": len(exact_excerpt_hosts),
        "similar_title_domains": sorted(similar_title_hosts),
        "similar_title_domain_count": len(similar_title_hosts),
        "relationship_note": (
            "Cross-domain excerpt and title overlaps are descriptive clues only. "
            "They may reflect syndication, shared source material, common wording, "
            "or coincidence; they do not establish copying, ownership, or independence."
        ),
    }


def publication_date_signal(value, today=None):
    """Describe an ISO publication date without treating recency as credibility."""
    if not isinstance(value, str) or not value.strip():
        return {"publication_age_days": None, "publication_date_assessment": "not-provided"}
    try:
        published = date.fromisoformat(value.strip()[:10])
    except (TypeError, ValueError):
        return {"publication_age_days": None, "publication_date_assessment": "unparseable"}
    current = today or date.today()
    age = (current - published).days
    if age < 0:
        assessment = "future-dated"
    elif age <= 30:
        assessment = "within-30-days"
    elif age <= 365:
        assessment = "within-one-year"
    else:
        assessment = "older-than-one-year"
    return {"publication_age_days": age, "publication_date_assessment": assessment}


def classify_excerpt(text):
    """Conservatively label excerpt language, never its truth."""
    if not isinstance(text, str) or not text.strip():
        return {"claim_type": "unclassified", "classification_basis": "No excerpt text is available."}
    value = " ".join(text.casefold().split())

    def contains_marker(markers):
        # Whole-word matching avoids treating "never-ending" as an absolute claim.
        return any(
            browser_research.re.search(
                r"(?<![a-z0-9-])" + browser_research.re.escape(marker) + r"(?![a-z0-9-])",
                value,
            )
            for marker in markers
        )

    opinion = (
        "i recommend", "i think", "in my opinion", "we recommend",
        "should", "ought to", "the best", "must", "need to",
        "is preferable", "are preferable",
    )
    explanatory = (
        "because", "therefore", "as a result", "due to", "which means",
        "this means", "leads to", "results in", "caused by", "consequently",
    )
    verification = (
        "always", "never", "guaranteed", "proves", "cures", "eliminates",
        "will definitely", "will", "100%", "100 percent", "everyone",
        "no one", "impossible", "certainly", "risk-free", "cannot fail",
    )
    if contains_marker(opinion):
        kind, basis = "recommendation-or-opinion", "Opinion or prescriptive wording was detected."
    elif contains_marker(verification):
        kind, basis = "requires-verification", "Absolute, predictive, or unusually strong wording was detected."
    elif contains_marker(explanatory):
        kind, basis = "explanatory-or-supporting-detail", "A causal or explanatory connector was detected."
    else:
        kind, basis = "factual-sounding-claim", "The excerpt reads as a descriptive statement; this is not verification."
    return {"claim_type": kind, "classification_basis": basis}
def source_material_hint(title, url, text):
    """Suggest a material type from visible metadata; never assert primary-source status."""
    title_text = title if isinstance(title, str) else ""
    url_text = url if isinstance(url, str) else ""
    excerpt = text if isinstance(text, str) else ""
    combined = " ".join((title_text, url_text, excerpt)).casefold()
    path = browser_research.urlsplit(url_text).path.casefold() if url_text else ""
    host = (browser_research.urlsplit(url_text).hostname or "").casefold() if url_text else ""
    if (browser_research.re.search(r"\b(?:dataset|data set|raw data|statistics|open data|data repository)\b", combined)
            or browser_research.re.search(r"/(?:dataset|datasets|data|statistics)(?:/|$)", path)):
        kind = "dataset-or-record-candidate"
        basis = "Dataset, data-record, or statistics wording/path was detected."
    elif (browser_research.re.search(r"\b(?:news|breaking|press release|editorial|opinion|commentary|explainer|blog)\b", combined)
          or browser_research.re.search(r"/(?:news|press-release|opinion|editorial|blog|blogs)(?:/|$)", path)):
        kind = "news-or-commentary-candidate"
        basis = "News, commentary, press-release, or explainer wording/path was detected."
    elif (browser_research.re.search(r"\b(?:research article|original research|research paper|clinical trial|case report|study participants|methods and results)\b", combined)
          or any(token in host for token in ("arxiv.org", "pubmed.ncbi.nlm.nih.gov", "doi.org", "biorxiv.org", "medrxiv.org"))):
        kind = "research-publication-candidate"
        basis = "Research-publication wording or a scholarly-publication host was detected."
    elif browser_research.re.search(r"\b(?:review article|systematic review|meta-analysis|literature review)\b", combined):
        kind = "review-or-synthesis-candidate"
        basis = "Review or evidence-synthesis wording was detected."
    else:
        kind = "unclear"
        basis = "No sufficiently specific material-type marker was detected."
    return {
        "source_material_hint": kind,
        "source_material_basis": basis,
        "source_material_note": "Heuristic metadata and wording only. A candidate label does not confirm original research, peer review, editorial independence, or primary-source status.",
    }


def source_signals(sources, question):
    """Expose observable research signals; deliberately do not score trustworthiness."""
    terms = browser_research.topic_terms(question)
    sentence_hosts = {}
    for source in sources:
        for sentence in browser_research.re.split(
                r"(?<=[.!?])\s+", source.get("text", "")):
            normalized = " ".join(sentence.casefold().split())
            if normalized:
                host = browser_research.urlsplit(source["url"]).hostname or ""
                host = host.casefold().rstrip(".")
                host = host[4:] if host.startswith("www.") else host
                sentence_hosts.setdefault(normalized, set()).add(host)
    signals = []
    for source in sources:
        matched = sorted(terms & browser_research.topic_terms(source.get("text", "")))
        host = browser_research.urlsplit(source["url"]).hostname or ""
        host = host.casefold().rstrip(".")
        host = host[4:] if host.startswith("www.") else host
        matching_hosts = set()
        for sentence in browser_research.re.split(
                r"(?<=[.!?])\s+", source.get("text", "")):
            normalized = " ".join(sentence.casefold().split())
            if normalized and terms & browser_research.topic_terms(sentence):
                matching_hosts.update(sentence_hosts.get(normalized, set()))
        matching_hosts.discard(host)
        signals.append({
            "url": source["url"],
            "matched_topic_terms": matched,
            "topic_term_count": len(matched),
            "excerpt_characters": len(source.get("text", "")),
            **classify_excerpt(source.get("text", "")),
            **source_material_hint(source.get("title", ""), source.get("url", ""), source.get("text", "")),
            **original_record_locator_hint(source.get("title", ""), source.get("url", ""), source.get("text", "")),
            **explicit_citation_trail(source, sources),
            "claim_type_note": "Language-pattern classification only; it does not establish truth, reliability, completeness, or independent corroboration.",
            "excerpt_assessment": (
                "empty" if not source.get("text", "").strip() else
                "short" if len(source.get("text", "").strip()) < 80 else
                "topic-relevant" if len(matched) >= min(2, len(terms)) else
                "low-topic-overlap"
            ),
            "domain_hint": source.get("source_category", "general"),
            **publication_date_signal((source.get("provenance") or {}).get("published_at")),
            "publication_date_note": "Publication dates may be missing, unparseable, or supplied by search metadata; recency is not a measure of credibility or accuracy.",
            "matching_domains_in_results": len(matching_hosts),
            "near_duplicate_excerpt_domains": near_duplicate_domains(source, sources),
            **source_relationship_signals(source, sources),
            "similarity_note": "Near-duplicate matches use token Jaccard similarity >= 0.85 across excerpts; this is a heuristic, not proof of copying or source independence.",
            "limitations": "Signals describe this search result, not source credibility or factual accuracy.",
        })
    return signals

def run(question, search=None):
    """Return structured, cited search excerpts; search is injectable for tests."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a research question")
    question = question.strip()
    if len(question) > 300:
        raise ValueError("Research question must be at most 300 characters")
    search = browser_research.research if search is None else search
    results = search(question, limit=3, read_pages=False)
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sources = []
    seen_urls = set()
    for item in results:
        url = browser_research.source_url(item.get("url", ""))
        key = source_key(url) if url else None
        if not url or key in seen_urls:
            continue
        seen_urls.add(key)
        category = browser_research.source_category(url)
        published_at = item.get("published_at")
        if not isinstance(published_at, str) or len(published_at) > 80:
            published_at = None
        snippet_origin = item.get("snippet_origin", "search")
        if snippet_origin not in ("search", "page"):
            snippet_origin = "search"
        sources.append({
            "title": item.get("title", "")[:240],
            "url": url,
            "text": " ".join(item.get("snippet", "").split())[:1000],
            "source_category": category,
            "provenance": {
                "query": question,
                "retrieved_at": retrieved_at,
                "published_at": published_at,
                "snippet_origin": snippet_origin,
                "source_category": category,
            },
        })
        if len(sources) == 10:
            break
    answer = browser_research.summarize(
        [{"url": s["url"], "snippet": s["text"]} for s in sources], question)
    evidence = answer != browser_research.NO_EVIDENCE
    disagreements = browser_research.possible_disagreements(
        [{"url": source["url"], "snippet": source["text"]} for source in sources], question)
    signals = source_signals(sources, question)
    for source, signal in zip(sources, signals):
        source["evidence_signal"] = {
            "claim_type": signal["claim_type"],
            "classification_basis": signal["classification_basis"],
            "note": signal["claim_type_note"],
            "publication_date_assessment": signal["publication_date_assessment"],
            "publication_date_note": signal["publication_date_note"],
            "excerpt_assessment": signal["excerpt_assessment"],
            "source_material_hint": signal["source_material_hint"],
            "source_material_basis": signal["source_material_basis"],
            "source_material_note": signal["source_material_note"],
            "original_record_locator_hint": signal["original_record_locator_hint"],
            "original_record_identifiers": signal["original_record_identifiers"],
            "original_record_locator_basis": signal["original_record_locator_basis"],
            "original_record_locator_note": signal["original_record_locator_note"],
            "explicit_citation_references": signal["explicit_citation_references"],
            "explicit_citation_reference_count": signal["explicit_citation_reference_count"],
            "explicit_citation_references_omitted": max(0, int(signal["explicit_citation_reference_count"]) - len(signal["explicit_citation_references"])),
            "explicit_citation_trail_note": signal["explicit_citation_trail_note"],
            "exact_excerpt_match_domains": signal["exact_excerpt_match_domains"],
            "similar_title_domains": signal["similar_title_domains"],
            "relationship_note": signal["relationship_note"],
        }
        source["provenance"]["evidence_signal"] = source["evidence_signal"]
    distinct_hosts = set()
    category_counts = {}
    for source in sources:
        host = browser_research.urlsplit(source["url"]).hostname or ""
        host = host.casefold().rstrip(".")
        host = host[4:] if host.startswith("www.") else host
        if host:
            distinct_hosts.add(host)
        category = source.get("source_category", "general")
        category_counts[category] = category_counts.get(category, 0) + 1
    source_diversity = {
        "source_count": len(sources),
        "distinct_host_count": len(distinct_hosts),
        "domain_category_counts": category_counts,
        "note": "Host counts are normalized for www aliases only; related subdomains or publishers may still be counted separately. Domain categories are hints, not quality ratings."
    }
    return {"answer": answer, "sources": sources, "source_signals": signals,
            "source_diversity": source_diversity,
            "evidence": evidence, "possible_disagreements": disagreements,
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
