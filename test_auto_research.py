import unittest
from unittest.mock import patch
import agent
import chrome_research_command

class AutomaticResearchTests(unittest.TestCase):
    def test_unknown_question_uses_chrome_without_command(self):
        expected = {"answer": "Search result", "sources": [{"title":"T","url":"https://example.com","text":"Excerpt"}], "mode":"explicit Chrome research"}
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

    def test_chrome_failure_falls_back(self):
        with patch.object(agent.TOOL_REGISTRY, "run_first", return_value=None), patch.object(chrome_research_command, "run", side_effect=RuntimeError("blocked")), patch.object(agent.TOOL_REGISTRY, "run", return_value={"answer":"Fallback","sources":[]}):
            self.assertEqual(agent.answer("unknown topic")["answer"], "Fallback")

if __name__ == "__main__":
    unittest.main()
