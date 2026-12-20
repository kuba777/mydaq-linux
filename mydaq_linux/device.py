"""Full-port digital output. Use one owner per device."""
import math
import time

from .protocol import cycle


class USBPort:
    def __init__(self):
        import usb.core
        import usb.util

        devices = list(usb.core.find(find_all=True, idVendor=0x3923, idProduct=0x755b))
        if len(devices) != 1:
            raise RuntimeError("Connect exactly one NI myDAQ")
        self.dev = devices[0]
        self.dispose = usb.util.dispose_resources
        try:
            if self.dev.get_active_configuration().bConfigurationValue != 1:
                raise RuntimeError("Expected configuration 1")
            usb.util.claim_interface(self.dev, 0)
        except BaseException:
            self.close()
            raise

    def exchange(self, command):
        if self.dev.write(0x03, command, timeout=1000) != len(command):
            raise IOError("Short USB write")
        return bytes(self.dev.read(0x81, 512, timeout=1000))

    def close(self):
        self.dispose(self.dev)


def mask(line):
    if type(line) is not int or not 0 <= line <= 7:
        raise ValueError("Expected a line from 0 to 7")
    return 1 << line


class MyDAQ:
    """Start with an all-LOW software shadow. USB requires hardware=True."""

    def __init__(self, *, hardware=False):
        self._port = USBPort() if hardware else None
        self._state = 0
        self._closed = False

    @property
    def output_state(self):
        return self._state

    def write_port(self, value):
        if self._closed:
            raise RuntimeError("Device closed")
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("Expected an integer from 0 to 255")
        if self._port:
            cycle(self._port.exchange, value)
        self._state = value

    def set_line(self, line, high):
        bit = mask(line)
        self.write_port(self._state | bit if high else self._state & ~bit)

    def toggle_line(self, line):
        self.write_port(self._state ^ mask(line))

    def pulse(self, line, duration):
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Expected a positive duration in seconds")
        previous = self._state
        try:
            self.set_line(line, True)
            time.sleep(duration)
        finally:
            if self._state != previous:
                self.write_port(previous)

    def clear(self):
        self.write_port(0)

    def close(self):
        if self._closed:
            return
        try:
            self.clear()
        finally:
            self._closed = True
            if self._port:
                self._port.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
