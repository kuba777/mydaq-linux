"""Inspect a filtered Windows USBPcap classic pcap file offline."""
import argparse
from collections import Counter
import struct
import sys

HEADER = struct.Struct("<HQIHBHHBBI")
KINDS = {0: "iso", 1: "interrupt", 2: "control", 3: "bulk"}


def records(stream):
    magic = stream.read(4)
    if magic == bytes.fromhex("0a0d0d0a"):
        raise ValueError("Export as classic pcap in Wireshark, not pcapng")
    clocks = {bytes.fromhex("d4c3b2a1"): 1_000_000,
              bytes.fromhex("4d3cb2a1"): 1_000_000_000}
    if magic not in clocks:
        raise ValueError("Expected little-endian classic pcap")
    header = stream.read(20)
    if len(header) != 20 or struct.unpack_from("<I", header, 16)[0] != 249:
        raise ValueError("Expected USBPcap link type 249")
    while head := stream.read(16):
        if len(head) != 16:
            raise ValueError("Incomplete pcap record header")
        sec, frac, size, original = struct.unpack("<IIII", head)
        if not HEADER.size <= size <= 16777216 or size != original:
            raise ValueError("Invalid or truncated USB packet")
        packet = stream.read(size)
        if len(packet) != size:
            raise ValueError("Incomplete pcap record")
        offset, _, status, _, info, bus, dev, ep, kind, length = HEADER.unpack_from(packet)
        if offset < HEADER.size or offset + length != size:
            raise ValueError("Invalid USBPcap payload length")
        yield (bus, dev), (sec + frac / clocks[magic]), ep, kind, info & 1, status, packet[offset:]


def summarize(stream, output):
    counts = Counter()
    devices = set()
    for device, _, ep, kind, done, status, data in records(stream):
        devices.add(device)
        if len(devices) > 1:
            raise ValueError("Multiple USB addresses. Export only the myDAQ packets.")
        if done and status == 0:
            counts[kind, ep] += 1
    if not devices:
        raise ValueError("Empty capture")
    print("Bus %d device %d" % devices.pop(), file=output)
    for (kind, ep), count in sorted(counts.items()):
        print(f"{KINDS.get(kind, kind)} 0x{ep:02x}: {count} successful completions", file=output)
    stream.seek(0)
    start = None
    for frame, (_, time, ep, kind, done, status, data) in enumerate(records(stream), 1):
        if start is None:
            start = time
        if data or (done and status):
            phase = f"return {status:#x}" if done else "submit"
            print(f"{frame} {time-start:.6f}s {KINDS.get(kind, kind)} 0x{ep:02x} "
                  f"{phase} {len(data)}B {data[:32].hex()}", file=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    args = parser.parse_args()
    try:
        with open(args.capture, "rb") as stream:
            summarize(stream, sys.stdout)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
