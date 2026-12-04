import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, unquote, urlparse

# Key-Value / In-memory store for the notes
notes_db = {}
note_id_counter = 1


class MiniAPIRequestHandler(BaseHTTPRequestHandler):

    # Manage GET requests
    def do_GET(self):
        global notes_db
        parsed_url = urlparse(self.path)
        path = parsed_url.path

        # Basic routing: GET / -> 200
        if path == "/":
            self.send_response(200)
            self.end_headers()
            return

        # JSON echo: GET /echo?msg=<text> -> 200 {"msg": "<text>"}
        elif path == "/echo":
            query_params = parse_qs(parsed_url.query)
            msg_list = query_params.get("msg", [""])
            msg_text = msg_list[0] if msg_list else ""

            body = json.dumps({"msg": msg_text}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        # GET /notes/<id>
        elif path.startswith("/notes/"):
            note_id_str = path[len("/notes/") :]
            if not note_id_str.isdigit():
                self.send_error_response(404)
                return

            note_id = int(note_id_str)
            if note_id not in notes_db:
                self.send_error_response(404)
                return

            body = json.dumps(
                {"id": note_id, "text": notes_db[note_id]}
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        # Every other unknown path
        else:
            self.send_error_response(404)

    # Manage POST requests
    def do_POST(self):
        global notes_db, note_id_counter
        parsed_url = urlparse(self.path)

        if parsed_url.path == "/notes":
            # Verify Content-Type
            content_type = self.headers.get("Content-Type", "")
            if content_type != "application/json":
                self.send_error_response(415)
                return

            # Read the Body
            content_length = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(content_length)

            # Parse the JSON
            try:
                data = json.loads(body_bytes.decode("utf-8"))
            except Exception:
                self.send_error_response(400)
                return

            if not isinstance(data, dict) or "text" not in data:
                self.send_error_response(400)
                return

            text_val = data["text"]
            if not isinstance(text_val, str):
                self.send_error_response(400)
                return

            # save the note
            current_id = note_id_counter
            notes_db[current_id] = text_val
            note_id_counter += 1

            res_body = json.dumps({"id": current_id}).encode("utf-8")
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(res_body)))
            self.end_headers()
            self.wfile.write(res_body)
            return
        else:
            self.send_error_response(404)

    # Manage DELETE request
    def do_DELETE(self):
        global notes_db
        parsed_url = urlparse(self.path)
        path = parsed_url.path

        if path.startswith("/notes/"):
            note_id_str = path[len("/notes/") :]
            if not note_id_str.isdigit():
                self.send_error_response(404)
                return

            note_id = int(note_id_str)
            if note_id not in notes_db:
                self.send_error_response(404)
                return

            # Remove the note
            del notes_db[note_id]
            self.send_response(204)
            self.end_headers()
            return
        else:
            self.send_error_response(404)

    # manage unsupported methods on /notes (e.g. PUT)
    def do_PUT(self):
        if urlparse(self.path).path.startswith("/notes"):
            self.send_error_response(405)
        else:
            self.send_error_response(404)

    # Helper to send error response
    def send_error_response(self, code):
        self.send_response(code)
        self.end_headers()


def run(port=8080):
    server_address = ("0.0.0.0", port)
    httpd = HTTPServer(server_address, MiniAPIRequestHandler)
    print(f"Server HTTP listening on port {port}...")
    httpd.serve_forever()


if __name__ == "__main__":
    run()