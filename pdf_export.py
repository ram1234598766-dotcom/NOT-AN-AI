"""Dependency-free PDF export for local research collections.

Uses standard PDF Type 1 fonts (Helvetica/WinAnsi) so exports need no network
access or third-party packages. Characters outside WinAnsi are replaced with
a visible question mark rather than corrupting the PDF byte stream.
"""
import re
import textwrap
from urllib.parse import urlsplit


def safe_filename(title):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", str(title).strip()).strip(".-")
    return (name[:80] or "research-collection") + ".pdf"


def _literal(value):
    raw = str(value).encode("cp1252", errors="replace")
    parts = []
    for byte in raw:
        if byte in (40, 41, 92):
            parts.append("\\" + chr(byte))
        elif byte < 32 or byte > 126:
            parts.append("\\%03o" % byte)
        else:
            parts.append(chr(byte))
    return "(" + "".join(parts) + ")"


def _safe_link_url(value):
    """Return an HTTPS URL suitable for a PDF link annotation, or empty text."""
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    try:
        parsed = urlsplit(value)
        if (parsed.scheme.lower() != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443)):
            return ""
        return value
    except ValueError:
        return ""


def render(title, description="", sources=None):
    """Render a small, selectable-text PDF from already-loaded local records."""
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError("Provide a collection title of up to 200 characters")
    if not isinstance(description, str) or len(description) > 1000:
        raise ValueError("Collection description must be up to 1,000 characters")
    if sources is None:
        sources = []
    if not isinstance(sources, list) or len(sources) > 200:
        raise ValueError("PDF export supports up to 200 collection sources")

    pages = []
    page_links = []
    commands = []
    links = []
    y = 744

    def new_page():
        nonlocal commands, links, y
        if commands:
            pages.append("\n".join(commands).encode("latin-1"))
            page_links.append(links)
        commands = []
        links = []
        y = 744

    def write(text, size=10, bold=False, width=None, gap=4, link_url=""):
        nonlocal y
        if not isinstance(text, str):
            text = str(text)
        width = width or (62 if size >= 16 else 88 if size <= 10 else 76)
        wrapped = textwrap.wrap(
            text.replace("\r", " ").replace("\t", " "),
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
        ) or [""]
        safe_link = _safe_link_url(link_url)
        for line in wrapped:
            if y < 58:
                new_page()
            font = "/F2" if bold else "/F1"
            commands.append(
                "BT %s %s Tf 54 %s Td %s Tj ET"
                % (font, size, y, _literal(line))
            )
            if safe_link:
                right = min(558, 54 + len(line) * size * 0.52)
                if right > 54:
                    links.append((safe_link, 54, y - 2, right, y + size))
            y -= size + gap
        if not isinstance(text, str):
            text = str(text)
        width = width or (62 if size >= 16 else 88 if size <= 10 else 76)
        wrapped = textwrap.wrap(
            text.replace("\r", " ").replace("\t", " "),
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
        ) or [""]
        for line in wrapped:
            if y < 58:
                new_page()
            font = "/F2" if bold else "/F1"
            commands.append(
                "BT %s %s Tf 54 %s Td %s Tj ET"
                % (font, size, y, _literal(line))
            )
            y -= size + gap

    write(title.strip(), 18, True, 62, 8)
    if description.strip():
        write(description.strip(), 10, False, 88, 8)
    write("Research collection export · NOT-AN-AI · Stored locally", 9, False, 88, 12)
    if not sources:
        write("No sources are currently included in this collection.", 10)
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            raise ValueError("Each collection source must be an object")
        source_title = source.get("title", "Untitled source")
        url = source.get("url", "")
        note = source.get("note", "")
        excerpt = source.get("text", "")
        tags = source.get("tags", [])
        provenance = source.get("provenance", {})
        if not all(isinstance(value, str) for value in (source_title, url, note, excerpt)):
            raise ValueError("Source fields must be text")
        if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
            raise ValueError("Source tags must be a list of text values")
        if not isinstance(provenance, dict) or any(not isinstance(key, str) for key in provenance):
            raise ValueError("Source provenance must be an object")
        provenance_fields = (("query", "Research query"), ("retrieved_at", "Retrieved"), ("published_at", "Published"), ("snippet_origin", "Excerpt origin"), ("source_category", "Domain category"))
        if any(key in provenance and provenance[key] is not None and (not isinstance(provenance[key], str) or len(provenance[key]) > 300) for key, _ in provenance_fields):
            raise ValueError("Source provenance fields must be short text values")
        evidence = provenance.get("evidence_signal")
        if evidence is not None:
            allowed_evidence = {
                "claim_type", "classification_basis", "note",
                "publication_date_assessment", "publication_date_note",
                "excerpt_assessment", "explicit_citation_references",
                "explicit_citation_reference_count",
                "explicit_citation_references_omitted",
                "explicit_citation_trail_note",
            }
            if not isinstance(evidence, dict) or set(evidence) - allowed_evidence:
                raise ValueError("Source evidence signal is invalid")
            for key, value in evidence.items():
                if key in ("explicit_citation_references", "explicit_citation_reference_count", "explicit_citation_references_omitted"):
                    continue
                if not isinstance(value, str) or len(value) > 500:
                    raise ValueError("Source evidence signal is invalid")
            references = evidence.get("explicit_citation_references", [])
            if not isinstance(references, list) or len(references) > 8:
                raise ValueError("Citation references must be a list of up to eight entries")
            if any(not isinstance(value, int) or isinstance(value, bool) or value < 0
                   for key in ("explicit_citation_reference_count", "explicit_citation_references_omitted")
                   for value in ([evidence[key]] if key in evidence else [])):
                raise ValueError("Citation reference counts must be non-negative integers")
            total_references = evidence.get("explicit_citation_reference_count")
            omitted_references = evidence.get("explicit_citation_references_omitted")
            if (total_references is not None and omitted_references is not None
                    and len(references) + omitted_references != total_references):
                raise ValueError("Citation reference counts are inconsistent")
            if total_references is not None and total_references < len(references):
                raise ValueError("Citation reference total is smaller than the visible list")
            for reference in references:
                allowed_reference = {
                    "url", "identifier", "relationship", "reference_context",
                    "matched_search_result_count", "matched_search_result_domains",
                    "matched_search_results", "matched_search_result", "match_basis",
                    "matched_title", "matched_search_result_url",
                }
                if not isinstance(reference, dict) or set(reference) - allowed_reference:
                    raise ValueError("Citation reference entry is invalid")
                text_fields = allowed_reference - {
                    "matched_search_result_count", "matched_search_result_domains",
                    "matched_search_results", "matched_search_result",
                }
                if any(not isinstance(reference.get(key, ""), str) or len(reference.get(key, "")) > limit
                       for key, limit in (
                           ("url", 2048), ("identifier", 300), ("relationship", 100),
                           ("reference_context", 280), ("match_basis", 100),
                           ("matched_title", 240), ("matched_search_result_url", 2048),
                       )):
                    raise ValueError("Citation reference text is invalid")
                if any(key in reference and not isinstance(reference[key], str)
                       for key in text_fields):
                    raise ValueError("Citation reference text is invalid")
                if "matched_search_result" in reference and not isinstance(reference["matched_search_result"], bool):
                    raise ValueError("Citation match indicator is invalid")
                match_count = reference.get("matched_search_result_count", 0)
                if not isinstance(match_count, int) or isinstance(match_count, bool) or match_count < 0:
                    raise ValueError("Citation match count is invalid")
                domains = reference.get("matched_search_result_domains", [])
                matches = reference.get("matched_search_results", [])
                if (not isinstance(domains, list) or len(domains) > 5
                        or any(not isinstance(domain, str) or len(domain) > 253 for domain in domains)):
                    raise ValueError("Citation match domains are invalid")
                if not isinstance(matches, list) or len(matches) > 5:
                    raise ValueError("Citation match details are invalid")
                for match in matches:
                    if (not isinstance(match, dict)
                            or set(match) - {"title", "url", "domain", "match_basis"}
                            or any(not isinstance(match.get(key, ""), str) or len(match.get(key, "")) > limit
                                   for key, limit in (("title", 240), ("url", 2048), ("domain", 253), ("match_basis", 100)))):
                        raise ValueError("Citation match detail is invalid")
        if len(source_title) > 240 or len(url) > 2048 or len(note) > 4000 or len(excerpt) > 1000 or len(tags) > 12:
            raise ValueError("A source exceeds the supported export limits")
        write("%s. %s" % (index, source_title), 12, True, 76, 3)
        if url:
            write("URL: " + url, 9, False, 94, 2, link_url=url)
        if tags:
            write("Tags: " + ", ".join(tags), 9, False, 94, 2)
        for key, label in provenance_fields:
            value = provenance.get(key)
            if value:
                write(label + ": " + " ".join(value.split()), 9, False, 94, 2)
        if evidence:
            for key, label in (("claim_type", "Language signal"), ("classification_basis", "Classification note"), ("note", "Evidence limitation")):
                value = evidence.get(key)
                if value:
                    write(label + ": " + " ".join(value.split()), 9, False, 94, 2)
            references = evidence.get("explicit_citation_references", [])
            if references:
                write("Explicit references visible in excerpt (not verified citations):", 9, True, 88, 2)
                for reference_index, reference in enumerate(references, 1):
                    target = reference.get("url") or reference.get("identifier") or "Unspecified reference"
                    write("Visible reference %d: %s" % (reference_index, target), 9, False, 88, 2, link_url=reference.get("url", ""))
                    if reference.get("reference_context"):
                        write("Excerpt context: " + reference["reference_context"], 8, False, 94, 2)
                    match_count = reference.get("matched_search_result_count", 0)
                    domains = reference.get("matched_search_result_domains", [])
                    if match_count:
                        detail = "Candidate result matches: " + str(match_count)
                        if domains:
                            detail += " across " + ", ".join(domains)
                        detail += " (retrieval visibility, not independent corroboration)"
                        write(detail, 8, False, 94, 2)
                    matches = reference.get("matched_search_results", [])
                    if matches:
                        for match in matches:
                            detail = match.get("title") or match.get("url") or "Candidate search result"
                            if match.get("url"):
                                detail += " — " + match["url"]
                            if match.get("match_basis"):
                                detail += " (matched by " + match["match_basis"] + ")"
                            write("Candidate result: " + detail, 8, False, 94, 2, link_url=match.get("url", ""))
                    elif reference.get("matched_search_result_url"):
                        write("Candidate result: " + reference.get("matched_title", "Untitled")
                              + " — " + reference["matched_search_result_url"], 8, False, 94, 2,
                              link_url=reference["matched_search_result_url"])
                omitted = evidence.get("explicit_citation_references_omitted", 0)
                total = evidence.get("explicit_citation_reference_count", len(references))
                if omitted:
                    write("%d additional visible reference(s) omitted from this compact list (%d detected)." % (omitted, total), 8, False, 94, 2)
                trail_note = evidence.get("explicit_citation_trail_note", "")
                if trail_note:
                    write("Citation-trail limitation: " + " ".join(trail_note.split()), 8, False, 94, 2)
        if note.strip():
            write("Reading notes: " + note.strip(), 10, False, 88, 3)
        if excerpt.strip():
            write("Excerpt: " + excerpt.strip(), 10, False, 88, 3)
        y -= 7
    if commands:
        pages.append("\n".join(commands).encode("latin-1"))
        page_links.append(links)

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        None,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    page_refs = []
    for page_index, page_commands in enumerate(pages):
        page_number = len(objects) + 1
        stream_number = page_number + 1
        annotations = []
        for target, left, bottom, right, top in page_links[page_index]:
            annotation_number = len(objects) + 2
            annotations.append("%d 0 R" % annotation_number)
            objects.append(
                ("<< /Type /Annot /Subtype /Link /Rect [%.2f %.2f %.2f %.2f] "
                 "/Border [0 0 0] /A << /S /URI /URI %s >> >>"
                 % (left, bottom, right, top, _literal(target))).encode("latin-1")
            )
        page_refs.append("%d 0 R" % page_number)
        annots_entry = " /Annots [%s]" % " ".join(annotations) if annotations else ""
        objects.insert(
            len(objects) - len(annotations),
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                "/Contents %d 0 R%s >>" % (stream_number, annots_entry)
            ).encode("ascii")
        )
        objects.append(
            b"<< /Length %d >>\nstream\n" % len(page_commands)
            + page_commands
            + b"\nendstream"
        )
    objects[1] = (
        "<< /Type /Pages /Kids [%s] /Count %d >>"
        % (" ".join(page_refs), len(page_refs))
    ).encode("ascii")

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(("%d 0 obj\n" % number).encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(("xref\n0 %d\n" % (len(objects) + 1)).encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(("%010d 00000 n \n" % offset).encode("ascii"))
    output.extend(
        (
            "trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, xref_offset)
        ).encode("ascii")
    )
    return bytes(output)
