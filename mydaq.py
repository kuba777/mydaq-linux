"""Read-only Linux USB discovery for NI myDAQ."""
import json
import sys
from pathlib import Path

USB = Path("/sys/bus/usb/devices")
MYDAQ = ("3923", "755b")
TRANSFER = ("control", "isochronous", "bulk", "interrupt")


def interfaces(data):
    """Decode interface alternate settings and their endpoint descriptors."""
    result = []
    config = current = None
    while data:
        if len(data) < 2 or not 2 <= data[0] <= len(data):
            raise ValueError("Invalid USB descriptor length")
        desc, data = data[:data[0]], data[data[0]:]
        kind = desc[1]
        if len(desc) < {2: 9, 4: 9, 5: 7}.get(kind, 2):
            raise ValueError("Truncated USB descriptor")
        if kind == 2:
            config, current = desc[5], None
        elif kind == 4:
            current = dict(configuration=config, interface=desc[2],
                           alternate=desc[3], endpoints=[])
            result.append(current)
        elif kind == 5:
            if current is None:
                raise ValueError("Endpoint without interface")
            current["endpoints"].append(dict(
                address=f"0x{desc[2]:02x}",
                direction="in" if desc[2] & 128 else "out",
                transfer=TRANSFER[desc[3] & 3],
                max_packet_bytes=int.from_bytes(desc[4:6], "little") & 2047))
    return result


def discover(root=USB):
    for path in sorted(root.iterdir()):
        try:
            ids = tuple((path / key).read_text().strip().lower()
                        for key in ("idVendor", "idProduct"))
            if ids != MYDAQ:
                continue
            bus, dev = (int((path / key).read_text()) for key in ("busnum", "devnum"))
            yield dict(port=path.name, usb_id=":".join(ids),
                       node=f"/dev/bus/usb/{bus:03}/{dev:03}",
                       interfaces=interfaces((path / "descriptors").read_bytes()))
        except FileNotFoundError:
            continue  # Interface directories and disconnected devices.


def main():
    try:
        devices = list(discover())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(devices, indent=2))
    if not devices:
        print("No NI myDAQ visible in Linux sysfs", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
