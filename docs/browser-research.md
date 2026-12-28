# Experimental Chrome research

Install Playwright with `python -m pip install playwright` and install Google Chrome separately.

Search only:

```bash
python browser_research.py "your question" --limit 3
```

Optional third-party page visits:

```bash
python browser_research.py "your question" --limit 3 --read-pages
```

Search sends the question to Google. Page visits contact third-party sites and may disclose your IP address. Do not submit private information. Google may restrict automated searches; stop when challenged. This module is experimental, not connected to the chat server, and must not be exposed as a public endpoint. Public-address checks are not a complete DNS rebinding defense. Results are extractive excerpts, not verified answers.

Structured research output also includes cautious material-type hints such as research-publication candidate, review/synthesis candidate, dataset/record candidate, or news/commentary candidate. These are inferred from visible titles, URL paths, hostnames, and excerpt wording; they do not verify that a work is original research, peer reviewed, independent, authoritative, or accurate. An unclear label is retained when there is not enough visible evidence.

Structured source signals also report cross-domain exact-excerpt overlap and similar-title overlap. These are visible-text relationships that may suggest syndication or shared material, but they can also arise from common wording or coincidence. They do not establish copying, publisher ownership, editorial independence, or independent corroboration.


Original-record locator hints identify recognizable DOI, arXiv, PubMed, clinical-trial, and dataset/record URL patterns, or identifiers mentioned in excerpts. They are intended to help a researcher locate a potentially relevant underlying record. They do not confirm that the record is the original work, supports a secondary report, or is authoritative or accurate. The tool does not automatically claim a secondary report's cited document is its source unless that relationship is directly visible.


Citation-trail hints list only HTTPS URLs and DOI identifiers explicitly visible in a search excerpt. When a visible reference also appears among the current search results, the metadata records that match. These are direct textual observations, not verified bibliographic links: they do not prove that the target supports the report, is the original work, or was consulted by the author. The tool does not infer citations from similar titles or shared topics.

When a visible DOI identifier matches the title, URL, or excerpt of another current search result, the citation trail records that result and links to its landing page. Matching is based on the explicit identifier (or exact canonical URL), not broad topic similarity. This is a candidate target match only; it does not verify that the landing page resolves correctly, that the document supports the citing statement, or that the citing author consulted it.
Citation identifier matching requires the complete visible identifier with token boundaries; a longer identifier that merely contains the same character sequence is not treated as a match. This reduces accidental substring matches but is still a textual comparison, not bibliographic verification. The citing result itself is excluded from target matching, so an identifier repeated only in its own excerpt is not presented as a separate matching source.
Citation trails also count distinct returned result URLs that contain the explicit URL or complete DOI identifier, and list up to five matching domains. Duplicate result URLs are counted once. This is a search-result visibility count only: multiple results, including results on different domains, are not independent corroboration and do not establish that any result supports the cited statement.
Only candidates with URLs that pass the research tool's HTTPS/public-host URL checks are eligible citation-result matches; malformed or disallowed result links are ignored. A missing URL may still be treated as excerpt-only metadata, but it cannot provide a clickable matched-result destination. For transparency, the citation trail also retains up to five distinct matched-result summaries with title, safe URL, domain, and the mechanical match basis (canonical URL or visible identifier). The interface links to additional returned matches when present. These summaries explain why a result was included; they do not assess relevance, bibliographic validity, source independence, or claim support.


Citation trails display at most eight explicit URL/DOI references per excerpt. The metadata reports the full detected count and how many entries were omitted, so a compact display is not mistaken for a complete bibliography. Detection remains limited to identifiers visibly present in the excerpt.
Saved research collection PDFs also include the bounded visible-reference list, excerpt context, candidate-result match counts/domains, and any omitted-reference count when that metadata is present. The export rejects inconsistent totals (visible entries plus omitted entries must equal the detected total when both counts are supplied), so a malformed saved trail cannot silently misstate how many references were detected. The export labels these as references visible in excerpts rather than verified citations, and preserves the limitation that match counts are retrieval visibility only, not independent corroboration.

PDF exports make eligible HTTPS source URLs, visible citation URLs, and candidate-result URLs clickable annotations. Non-HTTPS, credential-bearing, or nonstandard-port URLs remain readable text but are not emitted as clickable links. Link annotations are navigation conveniences only; they do not verify the destination or strengthen the evidence represented by the citation trail.
