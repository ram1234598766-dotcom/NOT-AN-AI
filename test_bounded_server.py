import socket
import threading
import unittest

from http.server import BaseHTTPRequestHandler

from bounded_server import BoundedThreadingHTTPServer


class BlockingHandler(BaseHTTPRequestHandler):
    entered = None
    release = None

    def do_GET(self):
        self.entered.set()
        self.release.wait(3)
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class BoundedServerTests(unittest.TestCase):
    def test_rejects_connections_above_concurrency_limit(self):
        entered = threading.Event()
        release = threading.Event()
        BlockingHandler.entered = entered
        BlockingHandler.release = release
        server = BoundedThreadingHTTPServer(("127.0.0.1", 0), BlockingHandler, 1)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        first = socket.create_connection(server.server_address, timeout=2)
        second = None
        try:
            first.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
            self.assertTrue(entered.wait(2))
            second = socket.create_connection(server.server_address, timeout=2)
            second.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
            response = second.recv(1024)
            self.assertIn(b"503 Service Unavailable", response)
            self.assertIn(b'"code":"server_busy"', response)
        finally:
            release.set()
            first.close()
            if second is not None:
                second.close()
            server.shutdown()
            server.server_close()
            thread.join(3)
        self.assertFalse(thread.is_alive())

    def test_rejects_invalid_limits(self):
        for value in (0, -1, 65, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    BoundedThreadingHTTPServer(("127.0.0.1", 0), BlockingHandler, value)


if __name__ == "__main__":
    unittest.main()
