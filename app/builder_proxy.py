"""Per-job API gateway. A caller inside the jail never receives an API key."""

import http.client
import http.server
import json
import socket
import socketserver
import sys
import threading
from contextlib import contextmanager


class Gateway(socketserver.UnixStreamServer):
    def handle_error(self, *args):
        self.failure = "provider unavailable"


class Request(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        server = self.server
        length = int(self.headers.get("Content-Length", "0"))
        if (
            self.path != "/v1/responses"
            or not 0 < length <= 4_000_000
            or self.headers.get("Transfer-Encoding")
            or server.remaining <= 0
        ):
            self.send_error(403)
            return
        body = self.rfile.read(length)
        obj = json.loads(body)
        if (
            obj.get("model") != server.model
            or obj.get("store")
            or any(
                t.get("type")
                in (
                    "web_search",
                    "web_search_preview",
                    "mcp",
                    "code_interpreter",
                    "image_generation",
                )
                for t in obj.get("tools", [])
            )
        ):
            self.send_error(403)
            return
        obj["store"] = False
        body = json.dumps(obj).encode()
        server.remaining -= 1
        conn = http.client.HTTPSConnection("api.openai.com", timeout=90)
        try:
            conn.request(
                "POST",
                "/v1/responses",
                body,
                {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + server.key,
                    "Accept": "text/event-stream",
                },
            )
            response = conn.getresponse()
            if response.status != 200:
                server.failure = {
                    401: "authentication failed",
                    403: "permission required",
                    429: "rate limited",
                }.get(response.status, "provider unavailable")
                server.remaining = 0
                self.send_error(response.status)
                return
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "text/event-stream" if obj.get("stream") else "application/json",
            )
            self.end_headers()
            total = 0
            while chunk := response.read1(65536):
                total += len(chunk)
                if total > 8_000_000:
                    raise ValueError
                self.wfile.write(chunk)
        finally:
            conn.close()


@contextmanager
def gateway(path, key, model):
    with Gateway(str(path), Request) as server:
        server.key = key
        server.model = model
        server.remaining = 32
        server.failure = None
        thread = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield server
        finally:
            # A cancelled job must not wait for an in-flight provider response.
            threading.Thread(target=server.shutdown, daemon=True).start()


class Relay(socketserver.BaseRequestHandler):
    """Bridge a private loopback connection to the single bound Unix socket."""

    def handle(self):
        import select

        with socket.socket(socket.AF_UNIX) as peer:
            peer.connect("/gateway")
            while True:
                ready, _, _ = select.select([peer, self.request], [], [], 100)
                if not ready:
                    return
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    (peer if source is self.request else self.request).sendall(data)


if __name__ == "__main__":
    # Only runs inside the disconnected PID, mount and network namespaces.
    import os
    import subprocess

    with socketserver.ThreadingTCPServer(("127.0.0.1", 17841), Relay) as relay:
        relay.daemon_threads = True
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        os.mkdir("/session/home", 0o700)
        sys.exit(subprocess.call(sys.argv[1:]))
