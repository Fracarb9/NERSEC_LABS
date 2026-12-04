import os
import secrets
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from flask import Flask, jsonify, make_response, request
from werkzeug.serving import make_server

# Absolute paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERT_FILE = os.path.join(BASE_DIR, "server.crt")
KEY_FILE = os.path.join(BASE_DIR, "server.key")
CA_FILE = os.path.join(BASE_DIR, "ca.crt")

# HTTPS SERVER + SESSIONS (port 8443)
app = Flask(__name__)
sessions = {}  # token map -> username


@app.route("/", methods=["GET"])
def index():
    return "OK", 200


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    user = data.get("user")
    password = data.get("password")

    if user and password == "netsec":
        token = secrets.token_hex(16)
        sessions[token] = user
        resp = make_response(jsonify({"status": "logged in"}), 200)
        # Mandatory Flags requests
        resp.set_cookie("session_id", token, secure=True, httponly=True)
        return resp

    return "", 401


@app.route("/me", methods=["GET"])
def me():
    token = request.cookies.get("session_id")
    if token and token in sessions:
        return jsonify({"user": sessions[token]}), 200
    return "", 401


def run_https_8443():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)

    server = make_server("0.0.0.0", 8443, app, ssl_context=ctx, threaded=True)
    print("Server HTTPS listening on port 8443...")
    server.serve_forever()

# mTLS SERVER (port 8444)
class MTLSHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/whoami":
            # self.connection here is the ssl.SSLSocket object
            cert = self.connection.getpeercert()
            if not cert:
                self.send_response(401)
                self.end_headers()
                return

            # Extraction the Common Name (CN) from the ASN.1 structure of the subject
            cn = ""
            for rdn in cert.get("subject", ()):
                for key, value in rdn:
                    if key == "commonName":
                        cn = value
                        break

            body = cn.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()



def run_mtls_8444():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)

    # Require a client certificate signed by the course CA
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(cafile=CA_FILE)

    httpd = ThreadingHTTPServer(("0.0.0.0", 8444), MTLSHandler)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    print("Server mTLS listenig on port 8444...")
    httpd.serve_forever()


if __name__ == "__main__":
    t1 = threading.Thread(target=run_https_8443, daemon=True)
    t2 = threading.Thread(target=run_mtls_8444, daemon=True)

    t1.start()
    t2.start()

    try:
        t1.join()
        t2.join()
    except KeyboardInterrupt:
        print("Stop.")