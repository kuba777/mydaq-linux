"""Count command signatures in a filtered classic USBPcap file, offline."""
import argparse
from collections import Counter

from windows_trace import records


def signatures(stream):
    counts = Counter()
    address = None
    for device, _, endpoint, kind, done, status, data in records(stream):
        if address is not None and address != device:
            raise ValueError("Multiple devices. Filter the capture first.")
        address = device
        if endpoint != 3 or kind != 3 or done or status or not data:
            continue
        if (len(data) < 12 or int.from_bytes(data[2:4], "big") != len(data)
                or int.from_bytes(data[4:6], "big") != len(data) - 4):
            counts["unclassified"] += 1
            continue
        opcode = data[6:8].hex()
        target = data[8:12].hex()
        counts[f"{opcode} {target}"] += 1
    if not counts:
        raise ValueError("No bulk OUT submissions on endpoint 0x03")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=argparse.FileType("rb"))
    args = parser.parse_args()
    try:
        with args.capture as stream:
            counts = signatures(stream)
    except ValueError as exc:
        parser.error(str(exc))
    print("Count  Opcode / apparent target   (OUT submissions only)")
    for signature, count in counts.most_common():
        hint = "  also seen in Digital Writer" if signature in {
            "0108 05300001", "0109 05300001", "010a 05300001"
        } else ""
        print(f"{count:5}  {signature}{hint}")


if __name__ == "__main__":
    main()
