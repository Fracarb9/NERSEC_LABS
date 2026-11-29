from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

last_token = ""

class OnionServiceHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        global last_token
        path = urlparse(self.path).path
        # GET / -> 200
        if path == "/":
            self.send_response(200)
            self.end_headers()

        # GET /claim -> last receive token in plain text
        elif path == "/claim":
            body = last_token.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        global last_token
        path = urlparse(self.path).path

        # POST /claim -> save the body plain text and response 200
        if path == "/claim":
            content_length = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(content_length)
            last_token = body_bytes.decode("utf-8")

            self.send_response(200)
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()


class ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    server = ReusableHTTPServer(("0.0.0.0", 8090), OnionServiceHandler)
    print("Server HTTP listening on 0.0.0.0:8090...")
    server.serve_forever()