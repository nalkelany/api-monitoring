import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class MockAPIHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/healthy":
            self.send_response(200)
            self._send_json({"status": "healthy"})

        elif self.path == "/not-found":
            self.send_response(404)
            self._send_json({"error": "not found"})

        elif self.path == "/delay":
            time.sleep(3)
            self.send_response(200)
            self._send_json({"status": "delayed"})

        else:
            self.send_response(404)
            self._send_json({"error": "unknown endpoint"})

    def _send_json(self, data):
        body = json.dumps(data).encode("utf-8")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(format % args)


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8000),
        MockAPIHandler,
    )
    print("Mock API listening on port 8000")
    server.serve_forever()
