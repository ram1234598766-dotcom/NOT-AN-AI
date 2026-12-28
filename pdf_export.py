"""Dependency-free PDF export for local research collections.

Uses standard PDF Type 1 fonts (Helvetica/WinAnsi) so exports need no network
access or third-party packages. Characters outside WinAnsi are replaced with
a visible question mark rather than corrupting the PDF byte stream.
"""
import re
import textwrap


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
    commands = []
    y = 744

    def new_page():
        nonlocal commands, y
        if commands:
            pages.append("\n".join(commands).encode("latin-1"))
        commands = []
        y = 744

    def write(text, size=10, bold=False, width=None, gap=4):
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
            allowed_evidence = {"claim_type", "classification_basis", "note", "publication_date_assessment", "publication_date_note", "excerpt_assessment"}
            if not isinstance(evidence, dict) or set(evidence) - allowed_evidence or any(not isinstance(value, str) or len(value) > 500 for value in evidence.values()):
                raise ValueError("Source evidence signal is invalid")
        if len(source_title) > 240 or len(url) > 2048 or len(note) > 4000 or len(excerpt) > 1000 or len(tags) > 12:
            raise ValueError("A source exceeds the supported export limits")
        write("%s. %s" % (index, source_title), 12, True, 76, 3)
        if url:
            write("URL: " + url, 9, False, 94, 2)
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
        if note.strip():
            write("Reading notes: " + note.strip(), 10, False, 88, 3)
        if excerpt.strip():
            write("Excerpt: " + excerpt.strip(), 10, False, 88, 3)
        y -= 7
    if commands:
        pages.append("\n".join(commands).encode("latin-1"))

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        None,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    page_refs = []
    for page_commands in pages:
        page_number = len(objects) + 1
        stream_number = page_number + 1
        page_refs.append("%d 0 R" % page_number)
        objects.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                "/Contents %d 0 R >>" % stream_number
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
