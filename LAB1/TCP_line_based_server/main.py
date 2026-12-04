import socket
import threading

# Key-Value store shared between all connections
kv_store = {}
store_lock = threading.Lock()


def process_line(line):
    line = line.rstrip("\r\n")
    if not line:
        return None

    parts = line.split(" ", 1)
    cmd = parts[0]
    args = parts[1] if len(parts) > 1 else ""

    # PING
    if cmd == "PING":
        if args:
            return "ERR"
        return "PONG"

    # ECHO
    elif cmd == "ECHO":
        return args

    # SET
    elif cmd == "SET":
        if not args:
            return "ERR"

        kv_parts = args.split(" ", 1)
        if len(kv_parts) < 2:  # SET without a value -> ERR
            return "ERR"
        key, value = kv_parts[0], kv_parts[1]

        with store_lock:
            kv_store[key] = value
        return "OK"

    # GET
    elif cmd == "GET":
        if not args or " " in args:
            return "ERR"
        key = args

        with store_lock:
            if key in kv_store:
                return kv_store[key]
            else:
                return "NOT_FOUND"

    # Unknown command
    else:
        return "ERR"


def handle_client(client_socket):
    buffer = ""
    try:
        while True:
            data = client_socket.recv(1024)
            if not data:
                break

            buffer += data.decode("ascii", errors="replace")
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                response = process_line(line)
                if response is not None:
                    client_socket.sendall((response + "\n").encode("ascii"))

    except Exception:
        pass
    finally:
        client_socket.close()


def start_server(host="0.0.0.0", port=9001):
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allow immediate reuse of the port
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((host, port))
    server_socket.listen()
    print(f"Server TCP listening on port {port}...")

    while True:
        client_socket, _ = server_socket.accept()
        # Handle each client in a separate thread for concurrency
        client_thread = threading.Thread(
            target=handle_client, args=(client_socket,)
        )
        client_thread.daemon = True
        client_thread.start()


if __name__ == "__main__":
    start_server()