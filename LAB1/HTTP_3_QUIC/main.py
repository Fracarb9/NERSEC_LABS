import asyncio
import hashlib
import os
import ssl
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
from urllib.parse import urlparse
from aioquic.asyncio import QuicConnectionProtocol, serve
from aioquic.h3.connection import H3_ALPN, H3Connection
from aioquic.h3.events import DataReceived, HeadersReceived
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import ProtocolNegotiated, QuicEvent

# Certificate path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_CERT = os.path.join(BASE_DIR, "server.crt")
SERVER_KEY = os.path.join(BASE_DIR, "server.key")


# TRADITIONAL HTTPS SERVER (TCP : 4433)
class TCPHTTPHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/":
            self.send_response(200)
            self.send_header("Alt-Svc", 'h3=":4433"')
            self.end_headers()

        elif path == "/proto":
            # Respond indicating the request arrives via TCP (HTTP/1.1)
            body = b"HTTP/1.1"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Alt-Svc", 'h3=":4433"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/hash":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)

            # hash SHA-256 in hex
            sha256_hash = hashlib.sha256(body).hexdigest().encode("utf-8")

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Alt-Svc", 'h3=":4433"')
            self.send_header("Content-Length", str(len(sha256_hash)))
            self.end_headers()
            self.wfile.write(sha256_hash)
        else:
            self.send_response(404)
            self.end_headers()


def run_tcp_server():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=SERVER_CERT, keyfile=SERVER_KEY)

    server = HTTPServer(("0.0.0.0", 4433), TCPHTTPHandler)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print("Server HTTPS (TCP) listening on port 4433...")
    server.serve_forever()



# SERVER QUIC HTTP/3 (UDP : 4433)
class HTTP3ServerProtocol(QuicConnectionProtocol):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._http = None
        self.buffers = {}
        self.headers_map = {}

    def quic_event_received(self, event: QuicEvent):
        # When ALPN negotiates 'h3', start the HTTP/3 layer
        if isinstance(event, ProtocolNegotiated):
            if event.alpn_protocol in H3_ALPN:
                self._http = H3Connection(self._quic)

        # Pass the QUIC event at the HTTP/3 parser
        if self._http is not None:
            for h3_event in self._http.handle_event(event):
                self.h3_event_received(h3_event)

    def h3_event_received(self, event):
        if isinstance(event, HeadersReceived):
            stream_id = event.stream_id
            self.headers_map[stream_id] = dict(event.headers)
            self.buffers[stream_id] = b""
            # If the request hasn't body (e.g. GET), end_stream is already True on the headers
            if event.stream_ended:
                self.handle_h3_request(stream_id)

        elif isinstance(event, DataReceived):
            stream_id = event.stream_id
            if stream_id in self.buffers:
                self.buffers[stream_id] += event.data
            if event.stream_ended:
                self.handle_h3_request(stream_id)

    def handle_h3_request(self, stream_id):
        headers = self.headers_map.pop(stream_id, {})
        body = self.buffers.pop(stream_id, b"")

        path = headers.get(b":path", b"/").decode("utf-8")
        method = headers.get(b":method", b"GET").decode("utf-8")
        parsed_path = urlparse(path).path

        if method == "GET" and parsed_path == "/":
            response_headers = [(b":status", b"200")]
            response_body = b""

        elif method == "GET" and parsed_path == "/proto":
            response_body = b"HTTP/3"
            response_headers = [
                (b":status", b"200"),
                (b"content-type", b"text/plain"),
                (b"content-length", str(len(response_body)).encode("utf-8")),
            ]

        elif method == "POST" and parsed_path == "/hash":
            sha256_hash = hashlib.sha256(body).hexdigest().encode("utf-8")
            response_body = sha256_hash
            response_headers = [
                (b":status", b"200"),
                (b"content-type", b"text/plain"),
                (b"content-length", str(len(response_body)).encode("utf-8")),
            ]

        else:
            response_headers = [(b":status", b"404")]
            response_body = b""

        # Send header and data on the correct stream_id
        self._http.send_headers(
            stream_id=stream_id,
            headers=response_headers,
            end_stream=(len(response_body) == 0),
        )
        if response_body:
            self._http.send_data(
                stream_id=stream_id,
                data=response_body,
                end_stream=True,
            )
        self.transmit()

async def run_quic_server():
    configuration = QuicConfiguration(
        # activate ALPN for HTTP/3 (h3)
        is_client=False, alpn_protocols=H3_ALPN
    )
    configuration.load_cert_chain(SERVER_CERT, SERVER_KEY)

    print("Server HTTP/3 QUIC (UDP) listening on port 4433...")
    await serve(
        "0.0.0.0",
        4433,
        configuration=configuration,
        create_protocol=HTTP3ServerProtocol,
    )
    await asyncio.Event().wait()


if __name__ == "__main__":
    # Run the TCP server in a dedicated thread
    tcp_thread = threading.Thread(target=run_tcp_server, daemon=True)
    tcp_thread.start()

    # Runs the QUIC server in the asynchron event loop
    asyncio.run(run_quic_server())