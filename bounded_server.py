"""Bounded-thread HTTP server for predictable local resource usage."""
from http.server import ThreadingHTTPServer
import threading


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Limit concurrent request handlers and reject excess connections cleanly."""

    daemon_threads = False
    block_on_close = True

    def __init__(self, server_address, request_handler, max_concurrent_requests=8):
        if type(max_concurrent_requests) is not int or not 1 <= max_concurrent_requests <= 64:
            raise ValueError("max_concurrent_requests must be between 1 and 64")
        self._request_slots = threading.BoundedSemaphore(max_concurrent_requests)
        super().__init__(server_address, request_handler)

    def process_request(self, request, client_address):
        if not self._request_slots.acquire(blocking=False):
            try:
                request.sendall(
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Content-Type: application/json; charset=utf-8\r\n"
                    b"Cache-Control: no-store\r\n"
                    b"Connection: close\r\n"
                    b"Content-Length: 66\r\n\r\n"
                    b'{"error":"Server is busy; retry shortly","code":"server_busy"}'
                )
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._request_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()
