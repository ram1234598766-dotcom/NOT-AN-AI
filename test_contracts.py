import unittest
from contracts import ToolRegistry


def response(answer="ok"):
    return {"answer": answer, "sources": [], "mode": "local"}


class RegistryTests(unittest.TestCase):
    def test_duplicate_rejected(self):
        registry = ToolRegistry()
        spec = {"name": "local", "network": False, "handler": lambda q: None}
        registry.register(spec)
        with self.assertRaises(ValueError):
            registry.register(spec)

    def test_offline_blocks_network_before_handler(self):
        registry = ToolRegistry()
        called = []
        registry.register({"name": "web", "network": True, "handler": lambda q: called.append(q)})
        with self.assertRaises(PermissionError):
            registry.run("web", "query", offline=True)
        self.assertEqual(called, [])

    def test_local_handler_and_result(self):
        registry = ToolRegistry()
        registry.register({"name": "local", "network": False, "handler": lambda q: response(q)})
        self.assertEqual(registry.run("local", "hello", offline=True)["answer"], "hello")

    def test_ordered_dispatch_stops_after_match(self):
        registry = ToolRegistry()
        called = []
        for name, result in [("first", None), ("second", response("found")), ("third", None)]:
            def handler(q, name=name, result=result):
                called.append(name)
                return result
            registry.register({"name": name, "network": False, "handler": handler})
        self.assertEqual(registry.run_first(("first", "second", "third"), "query")["answer"], "found")
        self.assertEqual(called, ["first", "second"])

    def test_offline_dispatch_does_not_call_network_handler(self):
        registry = ToolRegistry()
        registry.register({"name": "web", "network": True, "handler": lambda q: None})
        with self.assertRaises(PermissionError):
            registry.run_first(("web",), "query", offline=True)

    def test_spec_validation(self):
        registry = ToolRegistry()
        invalid = [
            {"name": "", "network": False, "handler": lambda q: None},
            {"name": "UpperCase", "network": False, "handler": lambda q: None},
            {"name": "not valid", "network": False, "handler": lambda q: None},
            {"name": "valid", "network": 1, "handler": lambda q: None},
            {"name": "valid", "network": False, "handler": None},
            {"name": "valid", "network": False},
        ]
        for spec in invalid:
            with self.subTest(spec=spec), self.assertRaises((ValueError, TypeError)):
                registry.register(spec)

    def test_registration_copies_policy(self):
        registry = ToolRegistry()
        spec = {"name": "web", "network": True, "handler": lambda q: response()}
        registry.register(spec)
        spec["network"] = False
        with self.assertRaises(PermissionError):
            registry.run("web", "query", offline=True)

    def test_unknown_tool_rejected(self):
        with self.assertRaises(KeyError):
            ToolRegistry().run("missing", "query")

    def test_request_validation(self):
        registry = ToolRegistry(max_request_chars=4)
        registry.register({"name": "local", "network": False, "handler": lambda q: response()})
        for request in ("", "  ", "12345", None):
            with self.subTest(request=request), self.assertRaises(ValueError):
                registry.run("local", request)
        with self.assertRaises(TypeError):
            registry.run("local", "ok", offline=1)

    def test_request_limit_configuration(self):
        for limit in (0, 100001, True):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                ToolRegistry(max_request_chars=limit)

    def test_invalid_results_rejected(self):
        invalid_results = [
            "not an object",
            {},
            {"answer": "", "sources": [], "mode": "local"},
            {"answer": "ok", "sources": "not a list", "mode": "local"},
            {"answer": "ok", "sources": [1], "mode": "local"},
            {"answer": "ok", "sources": [{"url": 7}], "mode": "local"},
            {"answer": "ok", "sources": [{"extra": "field"}], "mode": "local"},
            {"answer": "ok", "sources": [], "mode": ""},
            {"answer": "ok", "sources": [], "mode": "local", "debug": "unexpected"},
        ]
        for result in invalid_results:
            registry = ToolRegistry()
            registry.register({"name": "local", "network": False, "handler": lambda q, result=result: result})
            with self.subTest(result=result), self.assertRaises((ValueError, TypeError)):
                registry.run("local", "query")

    def test_names_are_deterministic(self):
        registry = ToolRegistry()
        for name in ("local", "web", "planner"):
            registry.register({"name": name, "network": False, "handler": lambda q: None})
        self.assertEqual(registry.names(), ["local", "web", "planner"])


    def test_metadata_exposes_policy_not_handlers(self):
        registry = ToolRegistry()
        registry.register({"name": "local-tool", "handler": lambda q: None, "network": False})
        registry.register({"name": "remote-tool", "handler": lambda q: None, "network": True})
        self.assertEqual(registry.metadata(), [
            {"name": "local-tool", "network_required": False, "mode": "offline"},
            {"name": "remote-tool", "network_required": True, "mode": "online"},
        ])
        self.assertNotIn("handler", registry.metadata()[0])

if __name__ == "__main__":
    unittest.main()
