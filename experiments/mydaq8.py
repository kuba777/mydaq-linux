"""Experimental NI myDAQ full-port output test. Offline unless --hardware is set."""
import argparse
import time

ACK = bytes.fromhex("0001000c0008010000000002")
READ_PREFIX = bytes.fromhex("00010010000c0100000000020000ff")

def cycle(exchange, value):
    """Repeat one observed Digital Writer cycle. Field meanings remain tentative."""
    if not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError("Expected a byte")
    write = bytes.fromhex("000100140010010905300001000000ff000000") + bytes([value])
    commands = [
        bytes.fromhex("000100140010010a053000010000000000000000"),
        bytes.fromhex("0001000c0008010805300001"),
        write,
        bytes.fromhex("000100140010010a05300001000000ff01000000"),
        write,
    ]
    for index, command in enumerate(commands):
        if index == 2:
            command = write[:-1] + bytes([previous])
        reply = exchange(command)
        if index == 1:
            if len(reply) != 16 or not reply.startswith(READ_PREFIX):
                raise RuntimeError(f"Unexpected read response {reply.hex()}")
            previous = reply[-1]
        elif reply != ACK:
            raise RuntimeError(f"Unexpected reply at step {index+1}: {reply.hex()}")
    return previous

def test(hardware, line):
    if hardware:
        import usb.core
        import usb.util
        devices = list(usb.core.find(find_all=True, idVendor=0x3923, idProduct=0x755b))
        if len(devices) != 1:
            raise RuntimeError("Connect exactly one NI myDAQ")
        dev = devices[0]
        if dev.get_active_configuration().bConfigurationValue != 1:
            raise RuntimeError("Expected configuration 1")
        usb.util.claim_interface(dev, 0)
        def exchange(command):
            if dev.write(0x03, command, timeout=1000) != len(command):
                raise IOError("Short USB write")
            return bytes(dev.read(0x81, 512, timeout=1000))
    else:
        def exchange(command):
            print("OUT", command.hex(" "))
            return READ_PREFIX + b'\x00' if command[7] == 8 else ACK
    try:
        for value in (0, 1 << line, 0):
            previous = cycle(exchange, value)
            if hardware:
                print(f"Requested {value:#04x}, preceding read byte {previous:#04x}")
                time.sleep(2)
    finally:
        if hardware:
            usb.util.dispose_resources(dev)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware", action="store_true",
                        help="May drive all eight lines. Disconnect all loads first. Outputs may persist.")
    parser.add_argument("--line", type=int, choices=range(8), default=0,
                        help="Pulse this line for two seconds. All other lines driven LOW.")
    args = parser.parse_args()
    test(args.hardware, args.line)
