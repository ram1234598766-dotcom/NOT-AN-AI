import unittest
from unittest.mock import patch
import agent
import chrome_research_command

class AutomaticResearchTests(unittest.TestCase):
    def test_unknown_question_uses_chrome_without_command(self):
        expected = {"answer": "Search result", "sources": [{"title":"T","url":"https://example.com","text":"Excerpt"}], "mode":"Chrome search excerpts","evidence":True}
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", return_value=expected) as search:
            self.assertEqual(agent.answer("unknown research topic"), expected)
            search.assert_called_once_with("unknown research topic")

    def test_offline_does_not_launch_chrome(self):
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run") as search:
            result = agent.answer("/offline unknown research topic")
            self.assertEqual(result["mode"], "offline only")
            search.assert_not_called()

    def test_empty_chrome_results_fall_back(self):
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", return_value={"sources":[]}), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer":"Fallback","sources":[]}) as fallback:
            self.assertEqual(agent.answer("unknown topic")["answer"], "Fallback")
            fallback.assert_called_once_with("wikipedia-research", "unknown topic", False)

    def test_irrelevant_chrome_sources_fall_back(self):
        chrome = {"answer":"No relevant readable excerpts were found.","sources":[{"title":"Other","url":"https://example.com","text":"Unrelated"}],"evidence":False}
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", return_value=chrome), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer":"Fallback","sources":[]}) as fallback:
            self.assertEqual(agent.answer("quantum physics")["answer"], "Fallback")
            fallback.assert_called_once_with("wikipedia-research", "quantum physics", False)


    def test_chrome_sources_without_explicit_evidence_fall_back(self):
        chrome = {"answer": "Possibly relevant", "sources": [{"title": "T", "url": "https://example.com", "text": "Text"}]}
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", return_value=chrome), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer": "Fallback", "sources": []}) as fallback:
            self.assertEqual(agent.answer("unknown topic")["answer"], "Fallback")
            fallback.assert_called_once_with("wikipedia-research", "unknown topic", False)

    def test_chrome_evidence_flag_must_be_true(self):
        for evidence in (False, None, 1, "true"):
            with self.subTest(evidence=evidence):
                chrome = {"answer": "Maybe", "sources": [{"url": "https://example.com"}], "evidence": evidence}
                with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", return_value=chrome), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer": "Fallback", "sources": []}) as fallback:
                    self.assertEqual(agent.answer("unknown topic")["answer"], "Fallback")
                    fallback.assert_called_once_with("wikipedia-research", "unknown topic", False)

    def test_chrome_failure_falls_back(self):
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", side_effect=RuntimeError("blocked")), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer":"Fallback","sources":[]}):
            self.assertEqual(agent.answer("unknown topic")["answer"], "Fallback")

if __name__ == "__main__":
    unittest.main()
