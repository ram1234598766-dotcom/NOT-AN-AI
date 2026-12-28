import unittest

from api_routes import normalize_api_path


class ApiRouteTests(unittest.TestCase):
    def test_versioned_routes_alias_existing_routes(self):
        cases = (
            ("/api/v1/health", "/api/health"),
            ("/api/v1/ask", "/api/ask"),
            ("/api/v1/conversations", "/api/conversations"),
            ("/api/v1/history", "/api/history"),
        )
        for path, expected in cases:
            with self.subTest(path=path):
                self.assertEqual(normalize_api_path(path), expected)

    def test_non_versioned_and_unrelated_paths_are_unchanged(self):
        for path in ("/", "/api/health", "/api/v2/health", "/other/api/v1/health"):
            with self.subTest(path=path):
                self.assertEqual(normalize_api_path(path), path)

    def test_only_prefix_is_rewritten(self):
        self.assertEqual(
            normalize_api_path("/api/v1/health/details"),
            "/api/health/details",
        )


if __name__ == "__main__":
    unittest.main()
