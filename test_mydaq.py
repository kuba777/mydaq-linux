import tempfile
import unittest
from pathlib import Path

from mydaq import discover, interfaces


class ProbeTests(unittest.TestCase):
    def test_discovery(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "1-2"
            path.mkdir()
            for key, value in dict(idVendor="3923", idProduct="755B",
                                   busnum="1", devnum="10").items():
                (path / key).write_text(value + "\n")
            (path / "descriptors").write_bytes(bytes.fromhex(
                "09 02 29 00 01 01 00 80 32 "
                "09 04 00 00 01 ff 00 00 00 07 05 81 02 00 02 00 "
                "09 04 00 01 01 ff 00 00 00 07 05 02 03 40 00 01"))
            device, = discover(Path(root))
            self.assertEqual(device["node"], "/dev/bus/usb/001/010")
            first, second = device["interfaces"]
            self.assertEqual(first["endpoints"], [dict(address="0x81",
                direction="in", transfer="bulk", max_packet_bytes=512)])
            self.assertEqual(second["alternate"], 1)
            self.assertEqual(second["endpoints"][0]["direction"], "out")
            (path / "idProduct").write_text("ffff")
            self.assertEqual(list(discover(Path(root))), [])

    def test_bad_descriptors(self):
        for raw in ("00 00", "09 04", "02 05", "07 05 81 02 00 02 00"):
            with self.assertRaises(ValueError):
                interfaces(bytes.fromhex(raw))


class HardwareProfileTests(unittest.TestCase):
    raw = Path(__file__).with_name("mydaq-0003.bin").read_bytes()

    def test_connected_profile(self):
        interface, = interfaces(self.raw)
        endpoints = interface["endpoints"]
        self.assertEqual(len(endpoints), 17)
        self.assertEqual([e["address"] for e in endpoints if e["transfer"] == "interrupt"],
                         ["0x82"])
        self.assertEqual(sum(e["direction"] == "out" for e in endpoints), 8)

    def test_control(self):
        import ctypes
        from unittest.mock import patch
        from check_usb import check

        def respond(fd, code, request, mutate):
            self.assertEqual(bytes(request)[:8], bytes.fromhex("80 06 00 01 00 00 12 00"))
            ctypes.memmove(request.data, self.raw, 18)
            return 18

        with patch("check_usb.fcntl.ioctl", side_effect=respond):
            check(1, self.raw[:18])
            with self.assertRaises(ValueError):
                check(1, bytes(18))

    def test_interface(self):
        from unittest.mock import patch
        from check_usb import check_interface, CLAIM, CONTROL, RELEASE
        profile, = interfaces(self.raw)
        calls = []

        def respond(fd, code, arg, mutate):
            calls.append(code)
            if code == CONTROL:
                if arg.request == 8:
                    import ctypes
                    ctypes.memset(arg.data, 1, 1)
                return arg.length
            return 0

        with patch("check_usb.fcntl.ioctl", side_effect=respond):
            check_interface(1, profile)
        self.assertEqual(calls, [CONTROL, CLAIM] + [CONTROL] * 18 + [RELEASE])

    def test_release_on_failure(self):
        from unittest.mock import patch
        from check_usb import check_interface, RELEASE
        profile, = interfaces(self.raw)
        with patch("check_usb.fcntl.ioctl") as ioctl, patch(
                "check_usb.read_standard", side_effect=[b"\x01", OSError("timeout")]):
            with self.assertRaises(OSError):
                check_interface(1, profile)
            self.assertEqual(ioctl.call_args.args[1], RELEASE)

    def test_control_stalls(self):
        from unittest.mock import patch
        from check_usb import check_interface, RELEASE
        profile, = interfaces(self.raw)
        with tempfile.TemporaryDirectory() as root:
            usb = Path(root)
            (usb / "3-6").mkdir()
            (usb / "3-6:1.0").mkdir()
            (usb / "3-6/bConfigurationValue").write_text("1")
            (usb / "3-6:1.0/bAlternateSetting").write_text(" 0")
            replies = [BrokenPipeError(32, "stall")] * 3 + [bytes(2)] * 16
            with patch("check_usb.USB", usb), patch("check_usb.fcntl.ioctl") as ioctl, patch(
                    "check_usb.read_standard", side_effect=replies), patch("sys.stderr"):
                self.assertEqual(check_interface(1, profile, "3-6"), ["0x81"])
                self.assertEqual(ioctl.call_args.args[1], RELEASE)

    def test_reported_endpoint_stalls(self):
        import ctypes
        from unittest.mock import patch
        from check_usb import check_interface, CONTROL
        from trace_usb import UNKNOWN
        profile, = interfaces(self.raw)
        addresses = []

        def respond(fd, code, request, mutate):
            if code != CONTROL:
                return 0
            if request.request == 8:
                ctypes.memset(request.data, 1, 1)
            elif request.request == 0:
                self.assertEqual(request.request_type, 0x82)
                addresses.append(request.index)
                if request.index in UNKNOWN:
                    raise BrokenPipeError(32, "stall")
            return request.length

        with patch("check_usb.fcntl.ioctl", side_effect=respond), patch("sys.stderr"):
            result = check_interface(1, profile)
        self.assertEqual(result, ["0x84", "0x85", "0x86", "0x87", "0x88", "0x89", "0x8a"])
        self.assertEqual(len(set(addresses)), 17)

    def test_trace(self):
        from io import StringIO
        from trace_usb import filter_trace
        output, report = StringIO(), StringIO()
        filter_trace(["a 1 C Bi:3:012:4 0 1 = ff",
                      "b 2 C Bi:3:012:5 -32 0",
                      "c 3 C Bi:3:013:4 0 1 = aa",
                      "d 4 C Bo:3:012:4 0 1 >"], 3, 12, output, report)
        self.assertNotIn("013", output.getvalue())
        self.assertIn("0x84 1 (GET_STATUS unknown", report.getvalue())
        self.assertIn("0x04 1", report.getvalue())
        self.assertNotIn("0x85", report.getvalue())
