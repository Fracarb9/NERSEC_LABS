# GATT log

### Tools
The tools used for this challenge are Wireshark, where I put the capture file, and Python.

### Analysis
The flag is in the log of the sensor named ENV-MeetingRoom, then I applied this filter:

    btcommon.eir_ad.entry.device_name == "ENV-MeetingRoom"

The advertising address found is Advertising Address: QingpingElec_08:42:b9 (58:2d:34:08:42:b9)

We have this address '0x8E89BED6'. First I applied the filter:

    btle.access_address == 0x8E89BED6 

We obtain a list of packets, but we need only the CONNECT_IND packet.
![Schermata_20261204_105419.png](Schermata_20261204_105419.png)

I filter with its initiator address

    btle.initiator_address == f3:11:77:53:92:fc

and I found from these packets the Access Address: 0x67f08e80 for the packet 10 and the Access Address: 0xda0e3cb8 for the packet 184
The advertising address of the packet 184 is the same of the sensor ENV-MeetingRoom founded previously. Then, the access address that I needed is 0xda0e3cb8

    btle.access_address == 0xda0e3cb8 && btatt.opcode == 0x09

Packet 210 contains the UUID 6e400001-b5a3-f393-e0a9-e50e24dc4179, which is the searched.
![Schermata_20261204_160713.png](Schermata_20261204_160713.png)
The value handle is 0x0027

Finally, I put the access address 0xda0e3cb8 and the value handle 0x0027 in the Python script. The solution for the challenge is in the output.