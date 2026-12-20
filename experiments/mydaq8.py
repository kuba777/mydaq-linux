"""Experimental NI myDAQ full-port output test. Offline unless --hardware is set."""
import argparse
import time
import sys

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

def test(hardware, line, hold=2):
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
        state = 0
        def exchange(command):
            nonlocal state
            print("OUT", command.hex(" "))
            if command[7] == 8:
                return READ_PREFIX + bytes([state])
            if command[7] == 9:
                state = command[-1]
            return ACK
    try:
        start = time.monotonic()
        for value in (0, 1 << line, 0):
            previous = cycle(exchange, value)
            if hardware:
                print(f"{time.monotonic() - start:.3f}s Requested {value:#04x}, preceding read byte {previous:#04x}", flush=True)
                try:
                    time.sleep(hold)
                except KeyboardInterrupt:
                    if value:
                        print("Interrupted during HIGH. Requesting LOW.", flush=True)
                        cycle(exchange, 0)
                    raise
    finally:
        if hardware:
            usb.util.dispose_resources(dev)


def guided(hardware, lines, hold):
    for line in lines:
        print(f"DIO{line}: LOW -> HIGH -> LOW ({hold}s each)")
        if hardware:
            answer = input(f"Black on DGND, red on DIO{line}. Enter to start, q to stop: ")
            if answer.strip():
                return
        test(hardware, line, hold)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware", action="store_true",
                        help="May drive all eight lines. Disconnect all loads first. Outputs may persist.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--lines", type=int, nargs="+", choices=range(8),
                           help="Test each listed line with a prompt before each hardware pulse.")
    selection.add_argument("--line", type=int, choices=range(8), default=0,
                        help="Pulse this line. All other lines driven LOW.")
    parser.add_argument("--hold", type=int, default=2, metavar="SECONDS",
                        help="Seconds to wait after each request (1-60, default 2).")
    args = parser.parse_args()
    if not 1 <= args.hold <= 60:
        parser.error("--hold must be between 1 and 60 seconds")
    if args.hardware:
        print("Full-port test. Disconnect all loads and sources. Outputs may persist.")
    try:
        if args.lines:
            guided(args.hardware, args.lines, args.hold)
        else:
            test(args.hardware, args.line, args.hold)
    except (KeyboardInterrupt, EOFError):
        sys.exit("Stopped. Unplug USB to remove power.")
    except Exception:
        if args.hardware:
            print("Test failed. Unplug USB to remove power.", file=sys.stderr)
        raise
