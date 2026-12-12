import struct
from scapy.all import rdpcap, BTLE, ATT_Handle_Value_Notification

ACCESS_ADDR = 0xda0e3cb8    # dal CONNECT_IND di ENV-MeetingRoom
HANDLE = 0x0027     # value handle

chunks = {}

for pkt in rdpcap("capture-1.pcap"):
    if not pkt.haslayer(BTLE) or pkt[BTLE].access_addr != ACCESS_ADDR:
        continue
    if not pkt.haslayer(ATT_Handle_Value_Notification):
        continue
    n = pkt[ATT_Handle_Value_Notification]
    if n.gatt_handle != HANDLE:
        continue
    data = bytes(n.value)
    seq = struct.unpack("<H", data[:2])[0]
    chunks[seq] = data[2:]

full_log = b"".join(chunks[k] for k in sorted(chunks))
print(full_log.decode())