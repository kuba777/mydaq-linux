"""One experimental NI myDAQ startup query. No digital output commands."""
import sys

QUERY = bytes.fromhex("0000000c0008010000000000")
PREFIX = bytes.fromhex("0000001c0018010000000002")

def probe(dev):
    if dev.write(0x03, QUERY, timeout=2000) != len(QUERY):
        raise IOError("Incomplete request")
    data = bytes(dev.read(0x81, 512, timeout=2000))
    print("Reply length", len(data), "header", data[:12].hex())
    if len(data) != 28 or not data.startswith(PREFIX):
        raise RuntimeError("Unexpected response format")
    print("First startup reply matches the captured format")

if __name__ == "__main__":
    if sys.argv[1:] != ["--hardware"]:
        sys.exit("Offline. Use --hardware to send the first startup request only.")
    import usb.core
    import usb.util
    devices = list(usb.core.find(find_all=True, idVendor=0x3923, idProduct=0x755b))
    if len(devices) != 1:
        sys.exit("Expected exactly one NI myDAQ")
    dev = devices[0]
    try:
        if dev.get_active_configuration().bConfigurationValue != 1:
            sys.exit("Expected configuration 1")
        usb.util.claim_interface(dev, 0)
        probe(dev)
    finally:
        usb.util.dispose_resources(dev)
