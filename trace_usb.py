"""Filter Linux usbmon 1u text for one USB address and report endpoint activity."""
import argparse
from collections import Counter
import sys

UNKNOWN = frozenset(range(0x84, 0x8b))


def filter_trace(lines, bus, device, output, report):
    counts = Counter()
    try:
        for line in lines:
            fields = line.split()
            if len(fields) < 6:
                continue
            parts = fields[3].split(":")
            if len(parts) != 4 or not all(p.isdecimal() for p in parts[1:]):
                continue
            kind = parts[0]
            if kind not in ("Bi", "Bo", "Ii", "Io", "Ci", "Co"):
                continue
            b, d, ep = map(int, parts[1:])
            if (b, d) != (bus, device):
                continue
            print(line.rstrip(), file=output, flush=True)
            if fields[2] == "C" and fields[4].split(":")[0] == "0" and ep:
                address = ep | (128 if kind.endswith("i") else 0)
                counts[address] += 1
    finally:
        print("Successful non-control completions:", file=report)
        for address, count in sorted(counts.items()):
            note = " (GET_STATUS unknown in baseline)" if address in UNKNOWN else ""
            print(f"0x{address:02x} {count}{note}", file=report)
        if not counts:
            print("None observed", file=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bus", type=int)
    parser.add_argument("device", type=int)
    args = parser.parse_args()
    try:
        filter_trace(sys.stdin, args.bus, args.device, sys.stdout, sys.stderr)
    except KeyboardInterrupt:
        pass
