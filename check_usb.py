"""Verify live USB communication with a standard GET_DESCRIPTOR request."""
import argparse
import ctypes as c
import errno
import fcntl
import sys
from pathlib import Path

from mydaq import discover, USB


class Control(c.Structure):
    _fields_ = [("request_type", c.c_uint8), ("request", c.c_uint8),
                ("value", c.c_uint16), ("index", c.c_uint16),
                ("length", c.c_uint16), ("timeout", c.c_uint32),
                ("data", c.c_void_p)]


# USBDEVFS_CONTROL from linux/usbdevice_fs.h (generic Linux ioctl layout).
CONTROL = 0xc0005500 | (c.sizeof(Control) << 16)


CLAIM = 0x8004550f
RELEASE = 0x80045510


def read_standard(fd, recipient, code, size, value=0, index=0):
    buf = c.create_string_buffer(size)
    request = Control(0x80 | recipient, code, value, index, size, 1000, c.addressof(buf))
    count = fcntl.ioctl(fd, CONTROL, request, True)
    if count != size:
        raise ValueError(f"USB request {code} returned {count} of {size} bytes")
    return buf.raw


def check(fd, expected):
    if read_standard(fd, 0, 6, 18, 0x0100) != expected:
        raise ValueError("Live device descriptor differs from sysfs")


def setting(fd, recipient, code, index, name, path):
    try:
        return read_standard(fd, recipient, code, 1, index=index)[0]
    except OSError as error:
        if error.errno != errno.EPIPE or path is None:
            raise OSError(error.errno, f"{name}: {error}") from error
        print(f"{name} stalled, reading {path} from Linux", file=sys.stderr)
        return int(path.read_text().strip())


def claim_ioctl(fd, code, interface):
    try:
        fcntl.ioctl(fd, code, interface, True)
    except OSError as error:
        action = "claim" if code == CLAIM else "release"
        raise OSError(error.errno, f"{action} interface {interface.value}: {error}") from error


def check_interface(fd, profile, port=None):
    config_path = USB / port / "bConfigurationValue" if port else None
    config = setting(fd, 0, 8, 0, "GET_CONFIGURATION", config_path)
    if config != profile["configuration"]:
        raise ValueError(f"Unexpected active USB configuration {config}")
    interface = c.c_uint(profile["interface"])
    alt_path = (USB / f"{port}:{config}.{interface.value}" / "bAlternateSetting"
                if port else None)
    claim_ioctl(fd, CLAIM, interface)
    unknown, halted = [], []
    try:
        alternate = setting(fd, 1, 10, interface.value, "GET_INTERFACE", alt_path)
        if alternate != profile["alternate"]:
            raise ValueError(f"Unexpected interface alternate setting {alternate}")
        for endpoint in profile["endpoints"]:
            address = endpoint["address"]
            try:
                status = read_standard(fd, 2, 0, 2, index=int(address, 16))
            except OSError as error:
                if error.errno != errno.EPIPE:
                    raise OSError(error.errno, f"GET_STATUS {address}: {error}") from error
                unknown.append(address)
                continue
            if status[0] & 1:
                halted.append(address)
    finally:
        claim_ioctl(fd, RELEASE, interface)
    if unknown:
        print("GET_STATUS stalled, status unknown for " + ", ".join(unknown),
              file=sys.stderr)
    if halted:
        raise ValueError("Halted endpoints: " + ", ".join(halted))
    return unknown


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", action="store_true",
                        help="temporarily claim interface 0 and check endpoint status")
    args = parser.parse_args()
    devices = list(discover())
    if not devices:
        raise SystemExit("No myDAQ detected")
    incomplete = False
    for device in devices:
        port = device["port"]
        expected = (USB / port / "descriptors").read_bytes()[:18]
        if not Path("/dev/bus/usb").is_dir():
            raise SystemExit("Detected myDAQ but /dev/bus/usb is missing. Run on the Linux host.")
        with open(device["node"], "r+b", buffering=0) as node:
            check(node.fileno(), expected)
            print(f"{port}: live USB descriptor verified")
            if args.interface:
                profile, = device["interfaces"]
                unknown = check_interface(node.fileno(), profile, port)
                incomplete |= bool(unknown)
                clear = len(profile["endpoints"]) - len(unknown)
                print(f"{port}: interface released, {clear} endpoints clear, {len(unknown)} unknown")
    return 2 if incomplete else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
