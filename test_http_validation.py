import io
import unittest

from http_validation import RequestValidationError, read_json_object


class RequestValidationTests(unittest.TestCase):
    def parse(self, body, **headers):
        defaults = {"Content-Length": str(len(body))}
        defaults.update(headers)
        return read_json_object(io.BytesIO(body), defaults, 100)

    def assert_error(self, expected_code, expected_status, body=b"", **headers):
        with self.assertRaises(RequestValidationError) as caught:
            self.parse(body, **headers)
        self.assertEqual(caught.exception.code, expected_code)
        self.assertEqual(caught.exception.status, expected_status)

    def test_reads_valid_json_object(self):
        self.assertEqual(self.parse(b'{"question":"hello"}'), {"question": "hello"})

    def test_rejects_transfer_encoding(self):
        self.assert_error("unsupported_transfer_encoding", 400, b"{}", **{"Transfer-Encoding": "chunked"})

    def test_rejects_missing_or_malformed_content_length(self):
        with self.assertRaises(RequestValidationError) as caught:
            read_json_object(io.BytesIO(b"{}"), {}, 100)
        self.assertEqual(caught.exception.code, "invalid_content_length")
        self.assert_error("invalid_content_length", 400, b"{}", **{"Content-Length": "-1"})
        self.assert_error("invalid_content_length", 400, b"{}", **{"Content-Length": "2x"})

    def test_rejects_empty_body(self):
        self.assert_error("invalid_request", 400, b"", **{"Content-Length": "0"})

    def test_rejects_oversized_body_before_reading(self):
        with self.assertRaises(RequestValidationError) as caught:
            read_json_object(io.BytesIO(b""), {"Content-Length": "101"}, 100)
        self.assertEqual(caught.exception.code, "request_too_large")
        self.assertEqual(caught.exception.status, 413)

    def test_rejects_incomplete_body(self):
        with self.assertRaises(RequestValidationError) as caught:
            read_json_object(io.BytesIO(b"{"), {"Content-Length": "2"}, 100)
        self.assertEqual(caught.exception.code, "incomplete_request")

    def test_rejects_invalid_json_and_non_object_values(self):
        self.assert_error("invalid_json", 400, b"{bad")
        self.assert_error("invalid_json", 400, b"\xff")
        self.assert_error("invalid_request", 400, b"[]")


if __name__ == "__main__":
    unittest.main()
