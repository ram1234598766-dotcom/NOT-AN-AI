"""Deterministic browser smoke tests for the static workspace.
Run with a static server on 127.0.0.1:8765 and Playwright Chromium installed.
API responses are mocked; this suite does not test the Python server.
"""
import unittest
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

BASE = "http://127.0.0.1:8765"

@unittest.skipIf(sync_playwright is None, 'Install Playwright to run browser tests')
class WorkspaceBrowserTests(unittest.TestCase):
    def setUp(self):
        self.p = sync_playwright().start()
        self.addCleanup(self.p.stop)
        self.browser = self.p.chromium.launch()
        self.addCleanup(self.browser.close)
        self.page = self.browser.new_page()
        self.errors = []
        self.asks = []
        self.fail_next_ask = False
        self.search_results = [{"conversation": 1, "snippet": "Saved arithmetic"}]
        self.history_rows = []
        self.saved_sources = []
        self.collections = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.route("**/api/**", self.api)
        self.page.goto(BASE, wait_until="domcontentloaded")
        self.page.locator("#chats button").first.wait_for()
        self.page.locator("#messages h1").wait_for()

    def api(self, route):
        request = route.request
        url = request.url
        if "/api/health" in url:
            data = {"ok": True, "service": "not-an-ai", "database": "ok"}
        elif "/api/update" in url:
            data = {"ok": False, "message": "No updates"}
        elif "/api/history" in url:
            data = self.history_rows
        elif "/api/search" in url:
            data = self.search_results
        elif "/api/saved-sources" in url:
            if request.method == "GET":
                data = self.saved_sources
            else:
                payload = request.post_data_json
                if payload.get("action") == "delete":
                    self.saved_sources = [item for item in self.saved_sources if item["id"] != payload.get("id")]
                    data = {"ok": True, "deleted": True}
                elif payload.get("action") == "bulk-progress":
                    for item in self.saved_sources:
                        if item["id"] in payload["ids"]:
                            item["read_at"] = 2 if payload["read"] else None
                    data = {"ok": True, "updated": len(payload["ids"]), "read": payload["read"]}
                elif payload.get("action") == "update":
                    item = next(item for item in self.saved_sources if item["id"] == payload["id"])
                    item["note"] = payload.get("note", "")
                    item["read_at"] = (item.get("read_at") or 2) if payload.get("read") else None
                    if "tags" in payload:
                        item["tags"] = payload["tags"]
                    data = {"ok": True, "source": {**item, "id": str(item["id"])}}
                else:
                    item = {"id": 1, "title": payload["title"], "url": payload["url"], "text": payload.get("text", ""), "created": 1, "note": "", "read_at": None, "provenance": payload.get("provenance") or {}, "tags": [], "collections": []}
                    self.saved_sources = [item]
                    data = {"ok": True, "source": item}
        elif "/api/collections/" in url and url.split("?")[0].endswith("/export.pdf"):
            route.fulfill(status=200, headers={"Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="physics-revision.pdf"'}, body=b"%PDF-1.4\n%%EOF\n")
            return
        elif "/api/collections" in url:
            if request.method == "GET":
                data = self.collections
            else:
                payload = request.post_data_json
                if payload.get("action", "create") == "create":
                    item = {"id": 7, "name": payload["name"], "description": payload.get("description", ""), "sources": []}
                    self.collections = [item]
                    data = {"ok": True, "id": 7}
                elif payload.get("action") == "update":
                    item = next(item for item in self.collections if item["id"] == payload["collection_id"])
                    item["name"] = payload["name"]
                    item["description"] = payload.get("description", "")
                    data = {"ok": True}
                elif payload.get("action") == "add":
                    source = next(item for item in self.saved_sources if item["id"] == payload["source_id"])
                    item = next(item for item in self.collections if item["id"] == payload["collection_id"])
                    if not any(entry["id"] == source["id"] for entry in item["sources"]):
                        item["sources"].append(source)
                    data = {"ok": True, "action": "add"}
                elif payload.get("action") == "remove":
                    item = next(item for item in self.collections if item["id"] == payload["collection_id"])
                    item["sources"] = [entry for entry in item["sources"] if entry["id"] != payload["source_id"]]
                    data = {"ok": True, "action": "remove"}
                elif payload.get("action") == "bulk-tags":
                    collection = next(item for item in self.collections if item["id"] == payload["collection_id"])
                    updated = []
                    for source in collection["sources"]:
                        if source["id"] in payload["source_ids"]:
                            tags = list(source.get("tags", []))
                            tag = " ".join(payload["tag"].strip().split()).casefold()
                            if payload.get("operation", "add") == "remove":
                                tags = [value for value in tags if value.casefold() != tag]
                            elif tag not in tags:
                                tags.append(tag)
                            source["tags"] = tags
                            updated.append({"id": source["id"], "tags": tags})
                    data = {"ok": True, "updated": updated, "count": len(updated), "operation": payload.get("operation", "add")}
                elif payload.get("action") == "delete":
                    self.collections = []
                    data = {"ok": True, "deleted": True}
        elif "/api/ask" in url:
            self.asks.append(request.post_data_json)
            if self.fail_next_ask:
                self.fail_next_ask = False
                route.fulfill(status=503, json={"error": "temporary_unavailable", "message": "The local service is temporarily unavailable."})
                return
            if request.post_data_json.get("q", "").startswith("/research"):
                data = {"answer": "Research summary", "sources": [{"title": "Zebra encyclopedia entry", "url": "https://en.wikipedia.org/wiki/Example", "text": "A concise source excerpt for testing the evidence panel.", "provenance": {"query": "example topic", "retrieved_at": "2026-12-28T12:00:00+00:00", "published_at": "2026-10-12", "snippet_origin": "page", "source_category": "academic-domain", "evidence_signal": {"claim_type": "explanatory-or-supporting-detail", "classification_basis": "A causal connector was detected; this is not verification.", "note": "Language-pattern classification only; it does not establish truth.", "publication_date_assessment": "older-than-one-year", "source_material_hint": "research-publication-candidate", "source_material_basis": "Research-publication wording was detected.", "source_material_note": "Candidate hint only; does not confirm primary-source status.", "exact_excerpt_match_domains": ["two.example"], "similar_title_domains": ["two.example"], "relationship_note": "Overlap is descriptive; it does not establish copying or independence.", "original_record_locator_hint": "direct-record-url-candidate", "original_record_identifiers": [], "original_record_locator_note": "Locator hints do not confirm the original work.", "explicit_citation_references": [{"url": "https://doi.org/10.1234/example.2026", "relationship": "explicit-url-in-excerpt", "matched_search_result": True, "matched_title": "Underlying study", "matched_search_result_url": "https://publisher.example/article/42", "match_basis": "visible-identifier", "matched_search_result_count": 2, "matched_search_result_domains": ["publisher.example", "mirror.example"], "matched_search_results": [{"title": "Underlying study", "url": "https://publisher.example/article/42", "domain": "publisher.example", "match_basis": "visible-identifier"}, {"title": "Underlying study mirror", "url": "https://mirror.example/record/42", "domain": "mirror.example", "match_basis": "visible-identifier"}], "reference_context": "The report cites DOI 10.1234/example.2026 in its methods section."}], "explicit_citation_references_omitted": 3, "explicit_citation_trail_note": "Visible references do not prove that the target supports the report."}}, "evidence_signal": {"claim_type": "explanatory-or-supporting-detail", "classification_basis": "A causal connector was detected; this is not verification.", "note": "Language-pattern classification only; it does not establish truth.", "publication_date_assessment": "older-than-one-year", "source_material_hint": "research-publication-candidate", "source_material_basis": "Research-publication wording was detected.", "source_material_note": "Candidate hint only; does not confirm primary-source status.", "exact_excerpt_match_domains": ["two.example"], "similar_title_domains": ["two.example"], "relationship_note": "Overlap is descriptive; it does not establish copying or independence.", "original_record_locator_hint": "direct-record-url-candidate", "original_record_identifiers": [], "original_record_locator_note": "Locator hints do not confirm the original work.", "explicit_citation_references": [{"url": "https://doi.org/10.1234/example.2026", "relationship": "explicit-url-in-excerpt", "matched_search_result": True, "matched_title": "Underlying study", "matched_search_result_url": "https://publisher.example/article/42", "match_basis": "visible-identifier", "matched_search_result_count": 2, "matched_search_result_domains": ["publisher.example", "mirror.example"], "matched_search_results": [{"title": "Underlying study", "url": "https://publisher.example/article/42", "domain": "publisher.example", "match_basis": "visible-identifier"}, {"title": "Underlying study mirror", "url": "https://mirror.example/record/42", "domain": "mirror.example", "match_basis": "visible-identifier"}], "reference_context": "The report cites DOI 10.1234/example.2026 in its methods section."}], "explicit_citation_trail_note": "Visible references do not prove that the target supports the report."}}, {"title": "Alpha research notes", "url": "https://docs.example.org/research", "text": "A second useful excerpt."}, {"title": "Middle archive", "url": "https://archive.example.net/topic", "text": "An archived source excerpt."}], "possible_disagreements": [{"type": "possible-contextual-difference", "signal": "opposing terms: increases / decreases", "context_signals": {"first": ["2022", "adults"], "second": ["2025", "children"], "shared": [], "first_only": ["2022", "adults"], "second_only": ["2025", "children"], "differs": True}, "comparison_signals": {"shared_topic_terms": ["example", "topic"], "different_hosts": ["one.example", "two.example"]}, "statements": [{"text": "Example topic performance increases for adults in 2022.", "url": "https://one.example/a", "host": "one.example"}, {"text": "Example topic performance decreases for children in 2025.", "url": "https://two.example/b", "host": "two.example"}], "caveat": "Different visible contexts; these claims may not be directly comparable. Heuristic only."}], "mode": "Wikipedia research"}
            else:
                data = {"answer": "Local result", "sources": [], "mode": "offline"}
        elif "/api/conversations" in url:
            data = {"id": 2} if request.method == "POST" else [{"id": 1, "title": "First chat"}, {"id": 2, "title": "Second chat"}]
        else:
            route.fulfill(status=404, json={"error": "Unexpected request"})
            return
        route.fulfill(json=data)

    def test_accent_control_contrast_in_both_themes(self):
        """Computed text/background contrast must meet WCAG AA for normal text."""
        p = self.page
        selectors = [
            "#new", '#toolbar button[data-tool="/research "]', "#form button",
            "#approveUpdate", ".skip-link",
        ]
        measure = r"""selectors => {
            const luminance = value => {
                const rgb = value.match(/[\d.]+/g).slice(0, 3).map(Number);
                const linear = rgb.map(v => {
                    v /= 255;
                    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
                });
                return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
            };
            return selectors.map(selector => {
                const style = getComputedStyle(document.querySelector(selector));
                const a = luminance(style.color), b = luminance(style.backgroundColor);
                return [selector, (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), style.color, style.backgroundColor];
            });
        }"""
        for motion in ("no-preference", "reduce"):
            p.emulate_media(reduced_motion=motion)
            for light in (False, True):
                if p.evaluate("document.body.classList.contains('light')") != light:
                    p.locator("#theme").click()
                self.assertEqual(p.evaluate("document.body.classList.contains('light')"), light)
                p.evaluate("Promise.all(Array.from(document.querySelectorAll('button, .skip-link')).flatMap(el => el.getAnimations()).map(a => a.finished))")
                for selector, ratio, color, background in p.evaluate(measure, selectors):
                    self.assertGreaterEqual(ratio, 4.5, f"{selector} in {'light' if light else 'dark'} theme: {ratio:.2f} ({color} on {background})")
            p.reload()
            self.assertTrue(p.evaluate("document.body.classList.contains('light')"))
    
    def test_muted_text_and_focus_tokens_meet_contrast_targets(self):
        """Muted text reaches 4.5:1 and focus indicators reach 3:1 in both themes."""
        p = self.page
        measure = r"""() => {
            const luminance = value => {
                let rgb;
                if (value.startsWith("#")) {
                    let hex = value.slice(1);
                    if (hex.length === 3) hex = [...hex].map(v => v + v).join("");
                    rgb = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
                } else {
                    rgb = value.match(/[0-9.]+/g).slice(0, 3).map(Number);
                }
                const linear = rgb.map(v => {
                    v /= 255;
                    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
                });
                return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
            };
            const ratio = (a, b) => {
                const x = luminance(a), y = luminance(b);
                return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
            };
            const root = getComputedStyle(document.body);
            const muted = root.getPropertyValue("--muted").trim();
            const focus = root.getPropertyValue("--focus").trim();
            const panel = root.getPropertyValue("--panel").trim();
            const background = root.getPropertyValue("--bg").trim();
            return {
                mutedPanel: ratio(muted, panel),
                mutedBackground: ratio(muted, background),
                focusPanel: ratio(focus, panel),
                focusBackground: ratio(focus, background),
                labels: ["#counter", "#privacy", "#connectionStatus"].map(selector => {
                    const el = document.querySelector(selector);
                    return el ? getComputedStyle(el).color : null;
                }),
                expectedMuted: (() => {
                    const probe = document.createElement("span");
                    probe.style.color = muted;
                    document.body.append(probe);
                    const color = getComputedStyle(probe).color;
                    probe.remove();
                    return color;
                })()
            };
        }"""
        for light in (False, True):
            if p.evaluate("document.body.classList.contains('light')") != light:
                p.locator("#theme").click()
            result = p.evaluate(measure)
            theme = "light" if light else "dark"
            self.assertGreaterEqual(result["mutedPanel"], 4.5,
                                    f"muted text on panel in {theme} theme")
            self.assertGreaterEqual(result["mutedBackground"], 4.5,
                                    f"muted text on page in {theme} theme")
            self.assertGreaterEqual(result["focusPanel"], 3,
                                    f"focus indicator on panel in {theme} theme")
            self.assertGreaterEqual(result["focusBackground"], 3,
                                    f"focus indicator on page in {theme} theme")
            self.assertTrue(all(result["labels"]),
                            f"representative muted labels must exist in {theme} theme")
            self.assertTrue(all(color == result["expectedMuted"] for color in result["labels"]),
                            f"representative labels must use the muted theme token in {theme} theme")
        self.assertFalse(self.errors)

    def test_offline_submission_and_reuse(self):
        p = self.page
        p.locator("#offlineOnly").check()
        p.locator("#input").fill("2+3")
        p.locator("#form button").click()
        p.get_by_text("Local result").wait_for()
        self.assertEqual(self.asks[0]["q"], "/offline 2+3")
        self.assertEqual(p.locator("#messages").get_attribute("aria-busy"), "false")
        p.get_by_role("button", name="Reuse message").click()
        self.assertEqual(p.locator("#input").input_value(), "/offline 2+3")
        self.assertFalse(self.errors)

    def test_conversation_search_and_draft(self):
        p = self.page
        p.locator("#input").fill("Draft text")
        p.locator("#saveDraft").click()
        p.locator("#input").fill("")
        p.locator("#restoreDraft").click()
        self.assertEqual(p.locator("#input").input_value(), "Draft text")
        p.locator("#search").fill("arithmetic")
        p.get_by_role("button", name="Saved arithmetic").wait_for()
        p.locator("#search").press("Escape")
        self.assertEqual(p.locator("#search").input_value(), "")
        self.assertFalse(self.errors)

    def test_conversation_search_empty_state_is_actionable(self):
        p = self.page
        self.search_results = []
        p.locator("#search").fill("nothing matches")
        p.get_by_text("No matching messages. Try another phrase or clear the search to browse conversations.").wait_for()
        self.assertFalse(self.errors)

    def test_switching_conversations_preserves_each_draft(self):
        p = self.page
        p.evaluate("localStorage.setItem('draft:2', 'Second chat saved draft')")
        p.locator("#input").fill("First chat unsaved draft")
        p.get_by_role("button", name="Second chat").click()
        p.wait_for_function("localStorage.getItem('draft:1') === 'First chat unsaved draft'")
        self.assertEqual(p.locator("#input").input_value(), "Second chat saved draft")
        p.get_by_role("button", name="First chat").click()
        self.assertEqual(p.locator("#input").input_value(), "First chat unsaved draft")
        self.assertFalse(self.errors)

    def test_switching_conversations_preserves_whitespace_draft(self):
        p = self.page
        p.locator("#input").fill("   ")
        p.get_by_role("button", name="Second chat").click()
        p.wait_for_function("localStorage.getItem('draft:1') === '   '")
        self.assertEqual(p.locator("#input").input_value(), "")
        p.get_by_role("button", name="First chat").click()
        p.wait_for_function("document.querySelector('#input').value === '   '")
        self.assertEqual(p.locator("#input").input_value(), "   ")
        self.assertFalse(self.errors)

    def test_new_conversation_and_toolbar(self):
        p = self.page
        p.locator("#new").click()
        p.get_by_role("button", name="Second chat").wait_for()
        p.wait_for_function("localStorage.getItem('activeChat') === '2'")
        p.get_by_role("button", name="Second chat").and_(p.locator('[aria-current="true"]')).wait_for()
        p.locator('[data-tool="/summarize "]').click()
        self.assertEqual(p.locator("#input").input_value(), "/summarize ")
        self.assertEqual(p.locator("#chats button").nth(1).get_attribute("aria-current"), "true")
        self.assertFalse(self.errors)

    def test_local_service_and_browser_network_status(self):
        p = self.page
        p.get_by_text("Local service: Ready").wait_for()
        p.get_by_text("Browser network: Online").wait_for()
        p.evaluate("Object.defineProperty(navigator, 'onLine', {configurable:true,value:false}); window.dispatchEvent(new Event('offline'))")
        p.get_by_text("Browser network: Offline").wait_for()
        p.evaluate("Object.defineProperty(navigator, 'onLine', {configurable:true,value:true}); window.dispatchEvent(new Event('online'))")
        p.get_by_text("Browser network: Online").wait_for()
        self.assertFalse(self.errors)

    def test_research_reply_renders_inspectable_source_cards(self):
        p = self.page
        p.locator("#input").fill("/research example topic")
        p.locator("#form button").click()
        p.get_by_text("Research summary").wait_for()
        panel = p.locator("details.source-panel")
        panel.locator("summary").click()
        self.assertEqual(panel.locator("summary").inner_text(), "Sources (3)")
        self.assertEqual(panel.locator(".source-list > li > a.source-title-link").all_inner_texts(), ["Zebra encyclopedia entry", "Alpha research notes", "Middle archive"])
        self.assertEqual(panel.locator(".source-host").first.inner_text().lower(), "en.wikipedia.org")
        self.assertIn("concise source excerpt", panel.locator("p").first.inner_text())
        self.assertIn("language signal: explanatory or supporting detail", panel.locator(".source-evidence-label").first.inner_text().lower())
        self.assertIn("does not establish truth", panel.locator(".source-evidence-note").first.inner_text())
        self.assertIn("publication date: older than one year", panel.locator(".source-date-signal").first.inner_text().lower())
        self.assertIn("material-type hint: research publication candidate", panel.locator(".source-material-hint").first.inner_text().lower())
        self.assertIn("does not confirm primary-source status", panel.locator(".source-material-note").first.inner_text().lower())
        self.assertIn("1 exact-excerpt domain match", panel.locator(".source-overlap-hint").first.inner_text().lower())
        self.assertIn("does not establish copying or independence", panel.locator(".source-overlap-note").first.inner_text().lower())
        self.assertIn("original-record locator: direct record url candidate", panel.locator(".source-record-locator").first.inner_text().lower())
        self.assertIn("do not confirm the original work", panel.locator(".source-record-note").first.inner_text().lower())
        self.assertIn("explicit references visible in excerpt", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("matched search result: underlying study", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("match basis: visible identifier", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("visible in 2 distinct returned results", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("publisher.example, mirror.example", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("also found: underlying study mirror (visible identifier)", [link.inner_text().lower() for link in panel.locator(".source-citation-trail a").all()])
        self.assertIn("https://mirror.example/record/42", [link.get_attribute("href") for link in panel.locator(".source-citation-trail a").all()])
        self.assertIn("excerpt context: the report cites doi 10.1234/example.2026", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertIn("do not prove", panel.locator(".source-citation-trail-note").first.inner_text().lower())
        self.assertIn("3 additional visible references omitted", panel.locator(".source-citation-trail").first.inner_text().lower())
        self.assertEqual(panel.locator("a").first.get_attribute("target"), "_blank")
        self.assertEqual(panel.locator("a").first.get_attribute("rel"), "noopener noreferrer")
        comparisons = p.locator("details.comparison-panel")
        comparisons.locator("summary").click()
        self.assertIn("Possible context difference", comparisons.inner_text())
        self.assertIn("shared topic terms: example, topic", comparisons.inner_text().lower())
        self.assertIn("first: 2022", comparisons.inner_text())
        self.assertIn("second: children", comparisons.inner_text())
        self.assertEqual(comparisons.locator("a").count(), 2)
        panel.locator(".source-filter").fill("docs.example.org")
        self.assertEqual(panel.locator("summary").inner_text(), "Sources (1 of 3)")
        self.assertEqual(panel.locator("li:visible a.source-title-link").all_inner_texts(), ["Alpha research notes"])
        panel.locator(".source-filter").fill("")
        panel.locator(".source-sort").select_option("title")
        self.assertEqual(panel.locator("li:visible a.source-title-link").all_inner_texts(), ["Alpha research notes", "Middle archive", "Zebra encyclopedia entry"])
        panel.locator(".source-sort").select_option("domain")
        self.assertEqual([host.lower() for host in panel.locator("li:visible .source-host").all_inner_texts()], ["archive.example.net", "docs.example.org", "en.wikipedia.org"])
        self.assertFalse(self.errors)

    def test_research_sources_can_be_saved_and_managed(self):
        p = self.page
        p.locator("#input").fill("/research example topic")
        p.locator("#form button").click()
        p.get_by_text("Research summary").wait_for()
        p.locator("details.source-panel summary").click()
        p.locator(".save-source").first.click()
        p.get_by_role("button", name="Saved locally").wait_for()
        p.locator("#savedSourcesButton").click()
        p.get_by_role("heading", name="Saved research sources").wait_for()
        p.get_by_text("1 source saved locally.").wait_for()
        self.assertEqual(self.saved_sources[0]["provenance"]["query"], "example topic")
        self.assertIn("research query: example topic", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("excerpt origin: page", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("language signal: explanatory or supporting detail", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("citation 1 match basis: visible identifier", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("citation 1 visible in 2 distinct returned results", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("citation 1 excerpt context: the report cites doi 10.1234/example.2026", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertIn("additional explicit references omitted from compact list: 3", p.locator("#savedSourcesList .saved-source-provenance").inner_text().lower())
        self.assertEqual(p.locator("#savedSourcesList a").inner_text(), "Zebra encyclopedia entry")
        p.locator("#savedSourceSearch").fill("wikipedia")
        self.assertTrue(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourceSearch").fill("not-a-matching-site")
        self.assertFalse(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourceSearch").fill("")
        p.locator("#savedSourceSelectVisible").check()
        self.assertFalse(p.locator("#savedSourceBulkApply").is_disabled())
        p.locator("#savedSourceBulkAction").select_option("read")
        p.locator("#savedSourceBulkApply").click()
        p.get_by_text("Updated reading progress for 1 source.").wait_for()
        p.locator("#savedSourceSelectVisible").check()
        p.locator("#savedSourceBulkAction").select_option("unread")
        p.locator("#savedSourceBulkApply").click()
        p.get_by_text("Updated reading progress for 1 source.").wait_for()
        p.locator("#savedSourceSearch").fill("")
        p.get_by_role("button", name="Open reader").click()
        p.get_by_role("heading", name="Research reader").wait_for()
        p.locator("#readerNote").fill("Compare this with another reference.")
        p.locator("#readerTags").fill("physics, mechanics, exam prep")
        p.locator("#readerSave").click()
        p.get_by_text("Notes saved locally.").wait_for()
        p.locator("#readerRead").click()
        p.get_by_text("Marked as read.").wait_for()
        p.locator("#readerClose").click()
        p.locator("#savedSourceSearch").fill("mechanics")
        self.assertTrue(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourceSearch").fill("not-a-tag")
        self.assertFalse(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourceSearch").fill("")
        p.locator("#savedSourceTagFilter").select_option("physics")
        self.assertTrue(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourceTagFilter").select_option("")
        self.assertTrue(p.locator("#savedSourcesList .saved-source").is_visible())
        p.locator("#savedSourcesList button", has_text="Remove").click()
        p.get_by_text("No saved sources yet. Save a source from a research reply.").wait_for()
        self.assertFalse(self.errors)

    def test_saved_source_sorting_and_collection_filter(self):
        self.saved_sources = [
            {"id": 11, "title": "Zebra mechanics", "url": "https://example.org/zebra", "text": "Motion notes", "created": 100, "note": "", "read_at": 300, "tags": ["physics"], "collections": ["Physics"]},
            {"id": 12, "title": "Alpha algebra", "url": "https://example.org/alpha", "text": "Equation notes", "created": 300, "note": "", "read_at": None, "tags": ["math"], "collections": ["Mathematics"]},
            {"id": 13, "title": "Middle motion", "url": "https://example.org/middle", "text": "Force notes", "created": 200, "note": "", "read_at": 400, "tags": ["physics"], "collections": ["Physics", "Revision"]},
        ]
        p = self.page
        p.locator("#savedSourcesButton").click()
        p.get_by_role("heading", name="Saved research sources").wait_for()
        rows = p.locator("#savedSourcesList .saved-source:visible a")
        self.assertEqual(rows.all_inner_texts(), ["Alpha algebra", "Middle motion", "Zebra mechanics"])
        p.locator("#savedSourceSort").select_option("oldest")
        self.assertEqual(rows.all_inner_texts(), ["Zebra mechanics", "Middle motion", "Alpha algebra"])
        p.locator("#savedSourceSort").select_option("title")
        self.assertEqual(rows.all_inner_texts(), ["Alpha algebra", "Middle motion", "Zebra mechanics"])
        p.locator("#savedSourceSort").select_option("recent-read")
        self.assertEqual(rows.all_inner_texts(), ["Middle motion", "Zebra mechanics", "Alpha algebra"])
        p.locator("#savedSourceReadFilter").select_option("unread")
        self.assertEqual(rows.all_inner_texts(), ["Alpha algebra"])
        p.locator("#savedSourceReadFilter").select_option("read")
        self.assertEqual(rows.all_inner_texts(), ["Middle motion", "Zebra mechanics"])
        p.locator("#savedSourceReadFilter").select_option("")
        self.assertEqual(rows.count(), 3)
        p.locator("#savedSourceSelectVisible").check()
        p.locator("#savedSourceCollectionFilter").select_option("Physics")
        self.assertEqual(rows.all_inner_texts(), ["Middle motion", "Zebra mechanics"])
        self.assertIn("2 visible sources selected", p.locator("#savedSourceBulkStatus").inner_text())
        alpha_checkbox = p.locator("#savedSourcesList .saved-source", has_text="Alpha algebra").locator(".saved-source-select")
        self.assertFalse(alpha_checkbox.is_checked())
        p.locator("#savedSourceTagFilter").select_option("physics")
        self.assertEqual(rows.all_inner_texts(), ["Middle motion", "Zebra mechanics"])
        p.locator("#savedSourceCollectionFilter").select_option("")
        self.assertEqual(rows.count(), 2)
        p.locator("#savedSourceClearFilters").click()
        self.assertEqual(rows.count(), 3)
        self.assertIn("2 visible sources selected", p.locator("#savedSourceBulkStatus").inner_text())
        p.locator("#savedSourceSearch").fill("no-such-result")
        self.assertEqual(rows.count(), 0)
        self.assertIn("No saved sources match", p.locator("#savedSourceResults").inner_text())
        p.locator("#savedSourceClearFilters").click()
        p.locator("#savedSourceCollectionFilter").select_option("Physics")
        self.assertEqual(rows.count(), 2)
        p.locator("#savedSourceSort").select_option("title")
        reader_button = p.locator("#savedSourcesList .saved-source", has_text="Middle motion").locator("button", has_text="Open reader")
        reader_button.scroll_into_view_if_needed()
        self.assertTrue(reader_button.is_visible(), "reader action should be visible in the filtered source row")
        reader_button.click()
        p.get_by_role("heading", name="Research reader").wait_for()
        self.assertEqual(p.locator("#readerPosition").inner_text(), "Source 1 of 2")
        self.assertTrue(p.locator("#readerPrevious").is_disabled())
        self.assertFalse(p.locator("#readerNext").is_disabled(), "reader navigation stayed disabled: position="+p.locator("#readerPosition").inner_text()+"; note="+repr(p.locator("#readerNote").input_value())+"; tags="+repr(p.locator("#readerTags").input_value()))
        p.locator("#readerNote").fill("Draft reading note")
        self.assertTrue(p.locator("#readerNext").is_disabled())
        self.assertTrue(p.locator("#readerClose").is_disabled())
        self.assertIn("Save changes before navigating", p.locator("#readerPosition").inner_text())
        p.keyboard.press("Escape")
        self.assertTrue(p.locator("#readerDialog").evaluate("(dialog) => dialog.open"))
        self.assertIn("Save your changes before closing", p.locator("#readerStatus").inner_text())
        p.locator("#readerSave").click()
        p.get_by_text("Notes saved locally.").wait_for()
        self.assertFalse(p.locator("#readerNext").is_disabled(), "reader navigation after save stayed disabled: position="+p.locator("#readerPosition").inner_text()+"; note="+repr(p.locator("#readerNote").input_value())+"; tags="+repr(p.locator("#readerTags").input_value())+"; rows="+repr(p.locator("#savedSourcesList .saved-source:visible").all_inner_texts()))
        p.locator("#readerTags").fill("physics, saved-on-progress")
        p.locator("#readerRead").click()
        p.get_by_text("Marked as unread.").wait_for()
        self.assertEqual(p.locator("#readerTags").input_value(), "physics, saved-on-progress")
        self.assertEqual(p.locator("#readerPosition").inner_text(), "Source 1 of 2")
        self.assertFalse(p.locator("#readerNext").is_disabled())
        p.locator("#readerNext").click()
        self.assertEqual(p.locator("#readerPosition").inner_text(), "Source 2 of 2")
        p.keyboard.press("ArrowLeft")
        self.assertEqual(p.locator("#readerPosition").inner_text(), "Source 1 of 2")
        self.assertFalse(self.errors)

    def test_research_collections_create_add_and_export(self):
        p = self.page
        p.locator("#collectionsButton").click()
        p.get_by_role("heading", name="Research collections").wait_for()
        p.locator("#collectionName").fill("Physics revision")
        p.locator("#collectionDescription").fill("Mechanics references")
        p.get_by_role("button", name="Create collection").click()
        p.get_by_role("button", name="Physics revision · 0 sources").wait_for()
        p.locator("#closeCollections").click()
        p.locator("#input").fill("/research example topic")
        p.locator("#form button").click()
        p.get_by_text("Research summary").wait_for()
        p.locator("details.source-panel summary").click()
        p.locator(".save-source").first.click()
        p.get_by_role("button", name="Saved locally").wait_for()
        p.locator("#collectionsButton").click()
        p.get_by_role("button", name="Physics revision · 0 sources").click()
        p.locator("#collectionSourceSelect").select_option("1")
        p.get_by_role("button", name="Add source").click()
        p.locator("#collectionSources a", has_text="Zebra encyclopedia entry").wait_for()
        p.locator("#collectionEditDetails summary").click()
        p.locator("#collectionEditDescription").fill("Mechanics references and worked examples")
        p.locator("#collectionEditForm button").click()
        p.get_by_text("Collection details saved locally.").wait_for()
        self.assertEqual(p.locator("#collectionDetailTitle").inner_text(), "Physics revision")
        self.assertEqual(p.locator("#collectionDetailDescription").inner_text(), "Mechanics references and worked examples")
        self.assertEqual(p.locator("#collectionSources .saved-source").count(), 1)
        collection_provenance = p.locator("#collectionSources .saved-source-provenance")
        self.assertIn("research query: example topic", collection_provenance.inner_text().lower())
        self.assertIn("excerpt origin: page", collection_provenance.inner_text().lower())
        p.locator("#collectionSearch").fill("zebra")
        self.assertTrue(p.locator("#collectionSearch").evaluate("(el) => typeof el.oninput === 'function'"))
        p.evaluate("updateCollectionSearch()")
        search_state = p.evaluate("({status:document.querySelector('#collectionSearchStatus').textContent, rows:[...document.querySelectorAll('#collectionSources .saved-source')].map(row=>({search:row.dataset.search,text:row.textContent,hidden:row.hidden})), query:document.querySelector('#collectionSearch').value})")
        self.assertEqual(search_state["status"], "1 of 1 sources match.", msg=str(search_state))
        self.assertTrue(p.locator("#collectionSources .saved-source").is_visible())
        p.locator("#collectionSearch").fill("no-match")
        p.evaluate("updateCollectionSearch()")
        self.assertFalse(p.locator("#collectionSources .saved-source").is_visible())
        p.locator("#collectionSearch").fill("wikipedia")
        p.evaluate("updateCollectionSearch()")
        self.assertTrue(p.locator("#collectionSources .saved-source").is_visible())
        p.locator(".collection-source-select").check()
        p.locator("#collectionBulkTag").fill("exam prep")
        p.locator("#collectionBulkTagForm button").click()
        p.wait_for_function("['Updated tags on 1 selected source.','Could not update selected tags. Check the tag and selection, then retry.'].includes(document.querySelector('#collectionBulkStatus').textContent)", timeout=3000)
        bulk_status = p.locator("#collectionBulkStatus").inner_text()
        self.assertEqual(bulk_status, "Updated tags on 1 selected source.", msg=bulk_status)
        self.assertIn("exam prep", p.locator("#collectionSources .saved-source small:not(.saved-source-provenance)").inner_text().lower())
        p.locator(".collection-source-select").check()
        p.locator("#collectionBulkOperation").select_option("remove")
        p.locator("#collectionBulkTagForm button").click()
        p.wait_for_function("['Updated tags on 1 selected source.','Could not update selected tags. Check the tag and selection, then retry.'].includes(document.querySelector('#collectionBulkStatus').textContent)", timeout=3000)
        bulk_status = p.locator("#collectionBulkStatus").inner_text()
        self.assertEqual(bulk_status, "Updated tags on 1 selected source.", msg=bulk_status)
        self.assertIn("no tags", p.locator("#collectionSources .saved-source small:not(.saved-source-provenance)").inner_text().lower())
        p.locator("#exportIncludeTags").uncheck()
        p.locator("#exportIncludeExcerpts").uncheck()
        p.locator("#exportIncludeNotes").check()
        with p.expect_download(timeout=5000) as markdown_download:
            p.get_by_role("button", name="Export collection as Markdown").click()
        markdown_text = Path(markdown_download.value.path()).read_text(encoding="utf-8")
        self.assertIn("Research query: example topic", markdown_text)
        self.assertIn("Excerpt origin: page", markdown_text)
        with p.expect_download(timeout=5000) as download_info:
            p.locator("#collectionExportPdf").click()
        self.assertEqual(download_info.value.suggested_filename, "physics-revision.pdf")
        p.get_by_text("PDF download prepared.").wait_for()
        self.assertFalse(self.errors)

    def test_mobile_conversation_drawer_open_close_and_focus(self):
        p = self.page
        p.set_viewport_size({"width": 390, "height": 844})
        toggle = p.locator("#toggle")
        toggle.click()
        self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
        self.assertTrue(p.locator("#sidebarScrim").is_visible())
        self.assertTrue(p.locator("#sidebar").is_visible())
        p.wait_for_function("document.activeElement.id === 'search'")
        self.assertEqual(p.evaluate("document.activeElement.id"), "search")
        p.keyboard.press("Shift+Tab")
        p.wait_for_function("document.activeElement.id === 'renameChat'")
        p.keyboard.press("Shift+Tab")
        p.wait_for_function("document.activeElement.id === 'pinChat'")
        p.keyboard.press("Shift+Tab")
        p.wait_for_function("document.activeElement.id === 'deleteChat'")
        p.keyboard.press("Shift+Tab")
        p.wait_for_function("document.activeElement.id === 'new'")
        p.keyboard.press("Shift+Tab")
        p.wait_for_function("document.activeElement.textContent === 'Second chat'")
        p.keyboard.press("Tab")
        p.wait_for_function("document.activeElement.id === 'new'")
        p.keyboard.press("Escape")
        self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
        self.assertFalse(p.locator("#sidebarScrim").is_visible())
        self.assertEqual(p.evaluate("document.activeElement.id"), "toggle")
        toggle.click()
        p.locator("#sidebarScrim").click(position={"x": 350, "y": 300})
        self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
        self.assertFalse(self.errors)

    def test_command_palette_keyboard_search_and_selection(self):
        p = self.page
        p.keyboard.press("Control+k")
        self.assertTrue(p.locator("#commandPalette").evaluate("(e) => e.open"))
        p.locator("#paletteSearch").fill("statistics")
        p.get_by_role("button", name="Statistics Workspace tool").click()
        self.assertFalse(p.locator("#commandPalette").evaluate("(e) => e.open"))
        self.assertEqual(p.locator("#input").input_value(), "/stats ")
        p.keyboard.press("Control+k")
        p.locator("#paletteSearch").press("Escape")
        self.assertFalse(p.locator("#commandPalette").evaluate("(e) => e.open"))
        self.assertFalse(self.errors)

    def test_settings_and_command_guide(self):
        p = self.page
        p.locator("#settings").click()
        self.assertTrue(p.locator("#settingsDialog").evaluate("(e) => e.open"))
        p.locator("#closeSettings").click()
        p.locator("#helpTools").click()
        self.assertTrue(p.locator("#guideTitle").is_visible())
        p.get_by_role("button", name="Close").click()
        self.assertFalse(self.errors)


    def test_reload_hydrates_active_history_and_draft(self):
        p = self.page
        self.history_rows = [
            {"role": "user", "content": "7*8", "sources": [], "mode": None},
            {"role": "assistant", "content": "56", "sources": [], "mode": "local calculator", "comparisons": [{"type": "possible-contextual-difference", "signal": "opposing terms", "context_signals": {"first": ["2022"], "second": ["2025"], "shared": [], "first_only": ["2022"], "second_only": ["2025"], "differs": True}, "comparison_signals": {"shared_topic_terms": ["example"], "different_hosts": ["one.example", "two.example"]}, "statements": [{"text": "First statement", "url": "https://one.example/a", "host": "one.example"}, {"text": "Second statement", "url": "https://two.example/b", "host": "two.example"}], "caveat": "Heuristic only."}]},
        ]
        p.evaluate("localStorage.setItem('draft:1', 'unfinished draft')")
        p.reload()
        p.locator("#chats button").first.wait_for()
        self.assertEqual(p.locator("#messages article.assistant div").last.inner_text(), "56")
        comparison_panel = p.locator("details.comparison-panel")
        comparison_panel.locator("summary").click()
        self.assertIn("Possible context difference", comparison_panel.inner_text())
        self.assertIn("First statement", comparison_panel.inner_text())
        self.assertEqual(p.locator("#input").input_value(), "unfinished draft")
        self.assertTrue(p.locator("#form button").is_enabled())
        self.assertFalse(self.errors)

    def test_narrow_screen_reflow_and_forced_colors(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 720})
        p.wait_for_timeout(100)
        dimensions = p.evaluate("""() => ({
            viewport: document.documentElement.clientWidth,
            document: document.documentElement.scrollWidth,
            body: document.body.scrollWidth
        })""")
        self.assertLessEqual(
            dimensions["document"], dimensions["viewport"],
            f"320px layout should not create page-level horizontal overflow: {dimensions}"
        )
        p.emulate_media(forced_colors="active")
        focus = p.locator("#input")
        focus.wait_for(state="visible")
        focus.focus()
        outline = focus.evaluate("(el) => getComputedStyle(el).outlineStyle")
        self.assertNotEqual(outline, "none", "keyboard focus must remain visible in forced-colors mode")

    def test_narrow_viewport_keyboard_focus_remains_visible(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 720})
        p.locator("#input").wait_for(state="visible")
        p.locator("#input").focus()
        p.keyboard.press("Shift+Tab")
        p.keyboard.press("Tab")
        composer = p.locator("#input")
        self.assertTrue(composer.evaluate("(el) => el.matches(':focus-visible')"))
        rect = composer.bounding_box()
        self.assertIsNotNone(rect)
        self.assertGreater(rect["width"], 0)
        self.assertGreater(rect["height"], 0)
        self.assertGreaterEqual(rect["x"], 0)
        self.assertGreaterEqual(rect["y"], 0)
        self.assertLessEqual(rect["x"] + rect["width"], 320)
        self.assertLessEqual(rect["y"] + rect["height"], 720)
        composer.fill("first line")
        p.keyboard.press("Shift+Enter")
        p.keyboard.insert_text("second line")
        self.assertEqual(composer.input_value(), "first line\nsecond line")
        self.assertEqual(len(self.asks), 0)
        self.assertEqual(p.locator("#messages article.user").count(), 0)
        composer.fill("")
        p.keyboard.press("Tab")
        send = p.locator("#form button").first
        self.assertTrue(send.evaluate("(el) => el.matches(':focus-visible')"))
        send_rect = send.bounding_box()
        self.assertIsNotNone(send_rect)
        self.assertGreater(send_rect["width"], 0)
        self.assertGreater(send_rect["height"], 0)
        self.assertGreaterEqual(send_rect["x"], 0)
        self.assertGreaterEqual(send_rect["y"], 0)
        self.assertLessEqual(send_rect["x"] + send_rect["width"], 320)
        self.assertLessEqual(send_rect["y"] + send_rect["height"], 720)
        p.keyboard.press("Tab")
        offline = p.locator("#offlineOnly")
        self.assertTrue(offline.evaluate("(el) => el.matches(':focus-visible')"))
        offline_rect = offline.bounding_box()
        self.assertIsNotNone(offline_rect)
        self.assertGreater(offline_rect["width"], 0)
        self.assertGreater(offline_rect["height"], 0)
        self.assertGreaterEqual(offline_rect["x"], 0)
        self.assertGreaterEqual(offline_rect["y"], 0)
        self.assertLessEqual(offline_rect["x"] + offline_rect["width"], 320)
        self.assertLessEqual(offline_rect["y"] + offline_rect["height"], 720)
        self.assertFalse(offline.is_checked())
        p.keyboard.press("Space")
        self.assertTrue(offline.is_checked())
        p.keyboard.press("Space")
        self.assertFalse(offline.is_checked())
        self.assertFalse(self.errors)

    def test_reduced_motion_disables_conversation_smooth_scrolling(self):
        p = self.page
        messages = p.locator("#messages")
        self.assertEqual(messages.evaluate("(el) => getComputedStyle(el).scrollBehavior"), "smooth")
        p.emulate_media(reduced_motion="reduce")
        self.assertEqual(messages.evaluate("(el) => getComputedStyle(el).scrollBehavior"), "auto")
        self.assertEqual(messages.evaluate("(el) => getComputedStyle(el).transitionDuration"), "0s")
        self.assertFalse(self.errors)

    def test_latest_control_returns_focus_before_hiding(self):
        p = self.page
        p.emulate_media(reduced_motion="reduce")
        p.evaluate("""() => {
            const m = document.querySelector('#messages');
            m.scrollTop = m.scrollHeight;
            document.querySelector('#jump').hidden = false;
        }""")
        jump = p.locator('#jump')
        jump.focus()
        p.keyboard.press("Enter")
        jump.wait_for(state="hidden")
        self.assertEqual(p.evaluate("document.activeElement.id"), "messages")
        self.assertFalse(self.errors)

    def test_latest_control_tracks_real_scroll_geometry(self):
        p = self.page
        p.emulate_media(reduced_motion="reduce")
        p.evaluate("""() => {
            const m = document.querySelector('#messages');
            m.style.cssText = 'height:160px;max-height:160px;flex:0 0 160px;overflow:auto';
            for (let i = 0; i < 12; i++) {
                const article = document.createElement('article');
                article.textContent = 'Conversation message ' + i;
                article.style.cssText = 'height:80px;min-height:80px';
                m.append(article);
            }
            m.scrollTop = 0;
            m.dispatchEvent(new Event('scroll'));
        }""")
        p.locator('#jump').wait_for(state="visible")
        p.evaluate("""() => {
            const m = document.querySelector('#messages');
            m.scrollTop = m.scrollHeight;
            m.dispatchEvent(new Event('scroll'));
        }""")
        p.locator('#jump').wait_for(state="hidden")
        self.assertFalse(self.errors)

    def test_conversation_is_exposed_as_a_polite_live_region(self):
        p = self.page
        messages = p.locator("#messages")
        self.assertEqual(messages.get_attribute("aria-live"), "polite")
        self.assertEqual(messages.get_attribute("tabindex"), "-1")
        self.assertEqual(messages.get_attribute("aria-busy"), "false")
        self.assertFalse(self.errors)

    def test_live_region_marks_request_busy_until_response_is_rendered(self):
        p = self.page
        messages = p.locator('#messages')
        p.evaluate('''() => {
            const messages = document.querySelector('#messages');
            window.busyStates = [];
            new MutationObserver(records => {
                for (const record of records) {
                    window.busyStates.push({
                        value: record.target.getAttribute('aria-busy'),
                        answer: record.target.textContent.includes('Local result')
                    });
                }
            }).observe(messages, {attributes: true, attributeFilter: ['aria-busy']});
        }''')
        p.locator('#input').fill('Explain 2+3')
        p.locator('#form button').click()
        p.get_by_text('Local result').wait_for()
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        states = p.evaluate('window.busyStates')
        self.assertEqual([state['value'] for state in states], ['true', 'false'])
        self.assertTrue(states[-1]['answer'], 'busy must clear after the answer is rendered')
        self.assertEqual(messages.get_attribute('aria-live'), 'polite')
        self.assertFalse(self.errors)

    def test_success_preserves_new_draft_typed_while_request_is_pending(self):
        p = self.page
        p.evaluate("""() => {
            const originalFetch = window.fetch;
            window.fetch = function(url, options) {
                if (url === '/api/ask') {
                    return new Promise((resolve, reject) => {
                        window.releaseAsk = () => originalFetch.call(window, url, options).then(resolve, reject);
                    });
                }
                return originalFetch.call(window, url, options);
            };
        }""")
        p.locator("#input").fill("First request")
        p.locator("#form button").click()
        p.wait_for_function("typeof window.releaseAsk === 'function'")
        p.locator("#input").fill("New draft while waiting")
        p.locator("#saveDraft").click()
        self.assertTrue(p.locator("#saveDraft").evaluate("(element) => element === document.activeElement"))
        p.evaluate("window.releaseAsk()")
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        self.assertEqual(p.locator("#input").input_value(), "New draft while waiting")
        self.assertEqual(p.evaluate("localStorage.getItem('draft:1')"), "New draft while waiting")
        self.assertTrue(p.locator("#saveDraft").evaluate("(element) => element === document.activeElement"))
        self.assertFalse(self.errors)

    def test_success_preserves_whitespace_draft_typed_while_request_is_pending(self):
        p = self.page
        p.evaluate("""() => {
            const originalFetch = window.fetch;
            window.fetch = function(url, options) {
                if (url === '/api/ask') {
                    return new Promise((resolve, reject) => {
                        window.releaseAsk = () => originalFetch.call(window, url, options).then(resolve, reject);
                    });
                }
                return originalFetch.call(window, url, options);
            };
        }""")
        p.locator("#input").fill("First request")
        p.locator("#form button").click()
        p.wait_for_function("typeof window.releaseAsk === 'function'")
        p.locator("#input").fill("   ")
        p.locator("#saveDraft").click()
        p.evaluate("window.releaseAsk()")
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        self.assertEqual(p.locator("#input").input_value(), "   ")
        self.assertEqual(p.evaluate("localStorage.getItem('draft:1')"), "   ")
        self.assertTrue(p.locator("#saveDraft").evaluate("(element) => element === document.activeElement"))
        self.assertFalse(self.errors)

    def test_failed_request_clears_live_region_busy_after_error_rendered(self):
        p = self.page
        messages = p.locator("#messages")
        p.evaluate("""() => {
            const messages = document.querySelector('#messages');
            window.busyStates = [];
            new MutationObserver(records => {
                for (const record of records) {
                    window.busyStates.push({
                        value: record.target.getAttribute('aria-busy'),
                        error: record.target.textContent.includes('The local service is temporarily unavailable.')
                    });
                }
            }).observe(messages, {attributes: true, attributeFilter: ['aria-busy']});
        }""")
        self.fail_next_ask = True
        p.locator("#input").fill("Explain 2+3")
        p.locator("#form button").click()
        p.get_by_role("button", name="Retry last request").wait_for(state="visible")
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        states = p.evaluate("window.busyStates")
        self.assertEqual([state["value"] for state in states], ["true", "false"])
        self.assertTrue(states[-1]["error"], "busy must clear after the error is rendered")
        self.assertEqual(messages.get_attribute("aria-live"), "polite")
        self.assertFalse(self.errors)

    def test_api_error_falls_back_when_readable_message_is_missing(self):
        responses = iter([
            {"message": "   ", "error": "temporary_unavailable"},
            {"message": {"unexpected": True}, "error": 42},
            {},
        ])

        def reject(route):
            route.fulfill(status=503, json=next(responses))

        self.page.route("**/api/ask", reject)
        messages = self.page.evaluate("""async () => {
            const result = [];
            for (let i = 0; i < 3; i++) {
                try { await api('/api/ask', {q: 'test'}); }
                catch (error) { result.push(error.message); }
            }
            return result;
        }""")
        self.assertEqual(messages, [
            "temporary_unavailable",
            "Request failed (HTTP 503).",
            "Request failed (HTTP 503).",
        ])
        self.assertFalse(self.errors)

    def test_api_reports_unreadable_server_response_without_crashing(self):
        self.page.route(
            "**/api/ask",
            lambda route: route.fulfill(
                status=502, content_type="text/html", body="<html>Bad gateway</html>"
            ),
        )
        message = self.page.evaluate("""async () => {
            try { await api('/api/ask', {q: 'test'}); }
            catch (error) { return error.message; }
        }""")
        self.assertEqual(message, "Server returned an unreadable response (HTTP 502).")
        self.assertFalse(self.errors)

    def test_network_failure_preserves_draft_and_allows_retry(self):
        p = self.page
        p.route("**/api/ask", lambda route: route.abort("connectionfailed"), times=1)
        p.locator("#input").fill("Explain 2+3")
        p.locator("#form button").click()
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        self.assertEqual(p.locator("#input").input_value(), "Explain 2+3")
        self.assertEqual(p.locator("#messages").get_attribute("aria-busy"), "false")
        retry.click()
        p.get_by_text("Local result").wait_for()
        self.assertTrue(retry.is_hidden())
        self.assertEqual(p.locator("#messages").get_attribute("aria-busy"), "false")
        self.assertFalse(self.errors)

    def test_keyboard_only_network_failure_recovery(self):
        p = self.page
        composer = p.locator("#input")
        p.route("**/api/ask", lambda route: route.abort("connectionfailed"), times=1)
        composer.focus()
        composer.fill("Explain 2+3")
        composer.press("Enter")
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        self.assertEqual(composer.input_value(), "Explain 2+3")
        composer.focus()
        p.keyboard.press("Shift+Tab")
        self.assertTrue(retry.evaluate("(el) => el.matches(':focus-visible')"))
        p.keyboard.press("Enter")
        p.get_by_text("Local result").wait_for()
        p.wait_for_function("document.activeElement.id === 'input'")
        self.assertTrue(retry.is_hidden())
        self.assertEqual(composer.input_value(), "")
        self.assertEqual(p.locator("#messages").get_attribute("aria-busy"), "false")
        self.assertFalse(self.errors)

    def test_keyboard_retry_after_repeated_network_failures(self):
        p = self.page
        composer = p.locator("#input")
        messages = p.locator("#messages")
        p.route("**/api/ask", lambda route: route.abort("connectionfailed"), times=2)
        composer.focus()
        composer.fill("Explain 2+3")
        composer.press("Enter")
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        composer.focus()
        p.keyboard.press("Shift+Tab")
        p.keyboard.press("Enter")
        retry.wait_for(state="visible")
        p.wait_for_function("document.querySelector('#messages').getAttribute('aria-busy') === 'false'")
        self.assertEqual(composer.input_value(), "Explain 2+3")
        self.assertEqual(messages.locator("article.user").count(), 1)
        composer.focus()
        p.keyboard.press("Shift+Tab")
        self.assertTrue(retry.evaluate("(el) => el.matches(':focus-visible')"))
        retry.evaluate("""el => el.addEventListener('click', () => {
            window.retryStartFocus = document.activeElement.id;
        }, {once: true})""")
        p.keyboard.press("Enter")
        self.assertEqual(p.evaluate("window.retryStartFocus"), "input",
                         "retry must move focus before its button is hidden")
        p.get_by_text("Local result").wait_for()
        p.wait_for_function("document.activeElement.id === 'input'")
        self.assertEqual(composer.input_value(), "")
        self.assertEqual(messages.get_attribute("aria-busy"), "false")
        self.assertEqual(messages.get_attribute("aria-live"), "polite")
        self.assertEqual(messages.locator("article.user").count(), 1)
        self.assertTrue(retry.is_hidden())
        self.assertFalse(self.errors)

    def test_repeated_network_failures_do_not_duplicate_user_messages(self):
        p = self.page
        p.route("**/api/ask", lambda route: route.abort("connectionfailed"), times=2)
        p.locator("#input").fill("Explain 2+3")
        p.locator("#form button").click()
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        retry.click()
        retry.wait_for(state="visible")
        self.assertEqual(p.locator("#messages article.user").get_by_text("Explain 2+3", exact=True).count(), 1)
        self.assertEqual(p.locator("#input").input_value(), "Explain 2+3")
        retry.click()
        p.get_by_text("Local result").wait_for()
        self.assertEqual(p.locator("#messages article.user").get_by_text("Explain 2+3", exact=True).count(), 1)
        self.assertTrue(retry.is_hidden())
        self.assertFalse(self.errors)

    def test_edited_draft_after_failure_creates_new_message(self):
        p = self.page
        p.route("**/api/ask", lambda route: route.abort("connectionfailed"), times=1)
        composer = p.locator("#input")
        composer.fill("Explain 2+3")
        p.locator("#form button").click()
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        self.assertEqual(composer.input_value(), "Explain 2+3")
        composer.fill("Explain 3+4")
        p.locator("#form button").click()
        p.get_by_text("Local result").wait_for()
        messages = p.locator("#messages article.user")
        self.assertEqual(messages.count(), 2)
        self.assertEqual(messages.get_by_text("Explain 2+3", exact=True).count(), 1)
        self.assertEqual(messages.get_by_text("Explain 3+4", exact=True).count(), 1)
        self.assertTrue(retry.is_hidden())
        self.assertFalse(self.errors)

    def test_reflow_at_200_percent_equivalent_viewport(self):
        p = self.page
        # A 640 CSS-pixel viewport approximates a 1280px desktop at 200% zoom.
        p.set_viewport_size({"width": 640, "height": 900})
        p.locator("#messages").evaluate("""el => {
            const article = document.createElement("article");
            article.className = "user";
            article.textContent = "Long content ".repeat(120) + "https://example.invalid/" + "segment".repeat(80);
            el.append(article);
        }""")
        p.wait_for_timeout(50)
        metrics = p.evaluate("""() => ({
            viewport: document.documentElement.clientWidth,
            page: document.documentElement.scrollWidth,
            composer: document.querySelector("#form").getBoundingClientRect().toJSON(),
            input: document.querySelector("#input").getBoundingClientRect().toJSON(),
            submit: document.querySelector("#form button").getBoundingClientRect().toJSON()
        })""")
        self.assertLessEqual(metrics["page"], metrics["viewport"],
                             "200%-equivalent reflow must not create page-level horizontal scrolling")
        for control in ("composer", "input", "submit"):
            rect = metrics[control]
            self.assertGreaterEqual(rect["left"], 0, f"{control} should not be clipped on the left")
            self.assertLessEqual(rect["right"], metrics["viewport"],
                                 f"{control} should remain within the viewport")
        self.assertTrue(p.locator("#input").is_visible())
        self.assertTrue(p.locator("#form button").is_visible())
        self.assertFalse(self.errors)

    def test_skip_link_moves_keyboard_focus_to_conversation(self):
        p = self.page
        p.keyboard.press("Tab")
        skip = p.get_by_role("link", name="Skip to conversation")
        self.assertTrue(skip.evaluate("(el) => el === document.activeElement"),
                        "skip link should be the first keyboard stop")
        p.keyboard.press("Enter")
        messages = p.locator("#messages")
        self.assertTrue(messages.evaluate("(el) => el === document.activeElement"),
                        "skip activation should focus the conversation destination")
        self.assertEqual(messages.get_attribute("tabindex"), "-1")
        self.assertTrue(messages.evaluate("(el) => el.matches(':focus-visible')"))
        self.assertEqual(messages.evaluate("""(el) => {
            const style = getComputedStyle(el);
            return [style.outlineStyle, style.outlineWidth, style.outlineOffset];
        }"""), ["solid", "3px", "-3px"])
        self.assertFalse(self.errors)

    def test_forced_colors_retry_button_has_visible_keyboard_focus(self):
        p = self.page
        p.emulate_media(forced_colors="active")
        p.locator("#input").fill("Explain 2+3")
        self.fail_next_ask = True
        p.locator("#form button").click()
        retry = p.get_by_role("button", name="Retry last request")
        retry.wait_for(state="visible")
        p.locator("#input").press("Shift+Tab")
        self.assertTrue(retry.evaluate("(el) => el.matches(':focus-visible')"),
                        "reverse Tab from the composer should reach the retry control")
        outline = retry.evaluate("""(el) => {
            const style = getComputedStyle(el);
            return [style.outlineStyle, style.outlineWidth, style.outlineOffset];
        }""")
        self.assertEqual(outline, ["solid", "2px", "3px"])
        p.keyboard.press("Tab")
        self.assertTrue(p.locator("#input").evaluate("(el) => el === document.activeElement"),
                        "forward Tab from retry should return to the composer")
        p.keyboard.press("Shift+Tab")
        self.assertTrue(retry.evaluate("(el) => el.matches(':focus-visible')"))
        p.keyboard.press("Enter")
        p.get_by_text("Local result").wait_for()
        self.assertTrue(retry.is_hidden())
        self.assertTrue(p.locator("#input").evaluate("(el) => el === document.activeElement"),
                        "successful keyboard retry should return focus to the composer")
        self.assertEqual(self.asks, [{"q": "Explain 2+3", "conversation": 1}] * 2)
        self.assertFalse(self.errors)

    def test_failed_request_can_be_retried_without_losing_mode_or_draft(self):
        p = self.page
        p.locator('#offlineOnly').check()
        p.locator('#input').fill('Explain 2+3')
        self.fail_next_ask = True
        p.locator('#form button').click()
        p.get_by_role('button', name='Retry last request').wait_for(state='visible')
        self.assertEqual(p.locator('#messages').get_attribute('aria-busy'), 'false')
        self.assertEqual(p.locator('#input').input_value(), 'Explain 2+3')
        p.locator('#offlineOnly').uncheck()
        p.get_by_role('button', name='Retry last request').click()
        p.get_by_text('Local result').wait_for()
        self.assertTrue(p.locator('#offlineOnly').is_checked())
        self.assertEqual([item['q'] for item in self.asks], ['/offline Explain 2+3', '/offline Explain 2+3'])
        self.assertEqual(p.locator('#messages article.user').get_by_text('/offline Explain 2+3', exact=True).count(), 1)
        self.assertEqual(p.get_by_text('Local result', exact=True).count(), 1)
        self.assertEqual(p.locator('#input').input_value(), '')
        self.assertTrue(p.locator('#retryRequest').is_hidden())
        self.assertEqual(p.locator('#messages').get_attribute('aria-busy'), 'false')
        self.assertFalse(self.errors)


    def test_mobile_sidebar_keyboard_trap_and_escape_return_focus(self):
        p = self.page
        p.set_viewport_size({"width": 390, "height": 844})
        toggle = p.locator("#toggle")
        p.get_by_role("button", name="Toggle conversations").click()
        self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
        self.assertTrue(p.locator("body").evaluate("(el) => el.classList.contains('sidebar-open')"))
        p.wait_for_function("document.activeElement.id === 'search'")

        # Tab and Shift+Tab wrap between the drawer's actual first and last controls.
        controls = p.locator("#sidebar").locator(
            'a[href]:visible, button:enabled:visible, input:enabled:visible, '
            'select:enabled:visible, textarea:enabled:visible, [tabindex]:not([tabindex="-1"]):not(:disabled):visible'
        )
        first, last = controls.first, controls.last
        self.assertGreater(controls.count(), 1)
        # Explicitly disabled and hidden controls must not become trap boundaries.
        p.locator("#sidebar").evaluate("""el => {
            for (const attrs of [{disabled: true}, {style: 'visibility:hidden'}]) {
                const button = document.createElement('button');
                button.tabIndex = 0;
                for (const [key, value] of Object.entries(attrs)) {
                    if (key === 'disabled') button.disabled = value;
                    else button.setAttribute(key, value);
                }
                el.append(button);
            }
        }""")
        last.focus()
        p.keyboard.press("Tab")
        self.assertTrue(first.evaluate("(el) => el === document.activeElement"))
        p.keyboard.press("Shift+Tab")
        self.assertTrue(last.evaluate("(el) => el === document.activeElement"))

        p.keyboard.press("Escape")
        self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
        self.assertFalse(p.locator("body").evaluate("(el) => el.classList.contains('sidebar-open')"))
        self.assertEqual(p.evaluate("document.activeElement.id"), "toggle")
        self.assertFalse(self.errors)

    def test_conversation_rename_persists_and_cancel_preserves_title(self):
        import agent
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent, "DB", Path(tmp) / "browser.db"):
            server = agent.BoundedThreadingHTTPServer(("127.0.0.1", 0), agent.Handler, agent.CONFIG.max_concurrent_requests)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                browser = self.p.chromium.launch()
                try:
                    page = browser.new_page()
                    page.goto("http://127.0.0.1:" + str(server.server_port))
                    page.locator("#chats button").first.wait_for()
                    rename = page.get_by_role("button", name="Rename current conversation")
                    rename.click()
                    field = page.get_by_role("textbox", name="Conversation title")
                    field.fill("Physics notes")
                    page.get_by_role("button", name="Save title").click()
                    page.get_by_text("Conversation renamed.").wait_for()
                    self.assertTrue(rename.evaluate("(el) => el === document.activeElement"))
                    page.reload()
                    page.get_by_role("button", name="Physics notes").wait_for()
                    rename.click()
                    field.fill("Discarded title")
                    page.get_by_role("button", name="Cancel").click()
                    self.assertTrue(page.get_by_role("button", name="Physics notes").is_visible())
                    self.assertEqual(page.get_by_role("button", name="Discarded title").count(), 0)
                finally:
                    browser.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_calculation_persists_after_reload(self):
        import agent
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent, "DB", Path(tmp) / "browser.db"):
            server = agent.BoundedThreadingHTTPServer(("127.0.0.1", 0), agent.Handler, agent.CONFIG.max_concurrent_requests)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            browser = self.p.chromium.launch()
            try:
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto("http://127.0.0.1:" + str(server.server_port))
                page.locator("#chats button").first.wait_for()
                page.locator("#messages h1").wait_for()
                page.locator("#offlineOnly").check()
                page.locator("#input").fill("7*8")
                with page.expect_response(lambda response: "/api/ask" in response.url) as response_info:
                    page.locator("#form button").click()
                response = response_info.value
                self.assertEqual(response.status, 200, f"Calculator request failed: {response.text()}; page errors: {errors}")
                self.assertEqual(response.json()["answer"], "56")
                page.get_by_text("56", exact=True).wait_for()
                page.reload()
                page.get_by_text("56", exact=True).wait_for()
                self.assertEqual(errors, [])
            finally:
                try:
                    browser.close()
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join()


    def test_keyboard_focus_indicator_is_rendered_and_contrasting(self):
        """The real keyboard-visible skip-link outline must be visible in both themes."""
        p = self.page
        measure = r"""() => {
            const link = document.querySelector(".skip-link");
            const style = getComputedStyle(link);
            const root = getComputedStyle(document.body);
            const luminance = value => {
                let rgb;
                if (value.startsWith("#")) {
                    let hex = value.slice(1);
                    if (hex.length === 3) hex = [...hex].map(v => v + v).join("");
                    rgb = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
                } else {
                    rgb = value.match(/[0-9.]+/g).slice(0, 3).map(Number);
                }
                const linear = rgb.map(v => {
                    v /= 255;
                    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
                });
                return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
            };
            const contrast = (a, b) => {
                const x = luminance(a), y = luminance(b);
                return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
            };
            return {
                outlineStyle: style.outlineStyle,
                outlineWidth: parseFloat(style.outlineWidth),
                outlineColor: style.outlineColor,
                pageBackground: root.getPropertyValue("--bg").trim(),
                linkBackground: style.backgroundColor
            };
        }""";
        for light in (False, True):
            if p.evaluate("document.body.classList.contains('light')") != light:
                p.locator("#theme").click()
            # Give keyboard navigation a deterministic, unfocused document start.
            # A negative tabindex lets body receive programmatic focus without adding it
            # to the user's sequential tab order; the next Tab must reach the first link.
            p.evaluate("document.body.setAttribute('tabindex','-1');document.body.focus()")
            p.keyboard.press("Tab")
            self.assertTrue(p.locator(".skip-link").evaluate("(el) => el === document.activeElement"),
                            "skip link must be reachable through keyboard tab navigation")
            result = p.evaluate(measure)
            theme = "light" if light else "dark"
            self.assertEqual(result["outlineStyle"], "solid", f"missing keyboard outline in {theme} theme")
            self.assertGreaterEqual(result["outlineWidth"], 3, f"outline too thin in {theme} theme")
            self.assertGreaterEqual(
                self.page.evaluate("""([a,b]) => {
                    const lum = value => {
                        let rgb;
                        if (value.startsWith("#")) {
                            let hex = value.slice(1);
                            if (hex.length === 3) hex = [...hex].map(v => v + v).join("");
                            rgb = [0,2,4].map(i => parseInt(hex.slice(i,i+2),16));
                        } else rgb = value.match(/[0-9.]+/g).slice(0,3).map(Number);
                        const v = rgb.map(n => { n /= 255; return n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4; });
                        return .2126*v[0]+.7152*v[1]+.0722*v[2];
                    };
                    const x=lum(a), y=lum(b);
                    return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);
                }""", [result["outlineColor"], result["pageBackground"]]),
                3, f"focus outline contrast against page in {theme} theme"
            )
            self.assertFalse(self.errors)


if __name__ == "__main__":
    unittest.main()
