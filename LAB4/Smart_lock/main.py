import socket, struct, zlib

counter_hex = "4e03"                    # Read Response (handle 0x0032)
chal_hex    = "32551b06"                # Notify (handle 0x002a)
status_hex  = "995ce5b5756b9f12b643ba"  # Notify status (handle 0x002f)

cnt = struct.unpack("<H", bytes.fromhex(counter_hex))[0] + 1
plain = b"\x00" + struct.pack("<H", cnt) + bytes.fromhex(chal_hex)
plain += struct.pack("<I", zlib.crc32(plain))

key = bytes(a ^ b for a, b in zip(bytes.fromhex(status_hex), plain))
print("KEY:", key.hex())

counter = 2000
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("0.0.0.0", 9101))
s.listen(5)
print("Ascolto...")

while True:
    c, _ = s.accept()
    line = c.recv(1024).decode().strip()
    if line:
        chal = bytes.fromhex(line.split()[2])
        msg = b"\x01" + struct.pack("<H", counter) + chal
        msg += struct.pack("<I", zlib.crc32(msg))
        enc = bytes(a ^ b for a, b in zip(msg, key))
        counter += 10
        c.sendall(f"WRITE 0x002d {enc.hex()}\n".encode())
        print("STATUS:", c.recv(1024).decode().strip())
    c.close()