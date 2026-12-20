from io import BytesIO, StringIO
import struct
import unittest

from windows_trace import summarize


GLOBAL = struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 249)


def packet(device=12):
    payload = struct.pack("<HQIHBHHBBI", 27, 1, 0, 9, 1, 3, device, 0x84, 3, 2) + b"ab"
    return struct.pack("<IIII", 1, 0, len(payload), len(payload)) + payload


class TraceTests(unittest.TestCase):
    def test_bulk(self):
        out = StringIO()
        summarize(BytesIO(GLOBAL + packet()), out)
        self.assertIn("bulk 0x84: 1 successful", out.getvalue())
        self.assertIn("2B 6162", out.getvalue())

    def test_reject(self):
        for raw in (GLOBAL, GLOBAL + packet()[:-1], GLOBAL + packet() + packet(13),
                    bytes.fromhex("0a0d0d0a")):
            out = StringIO()
            with self.assertRaises(ValueError):
                summarize(BytesIO(raw), out)
            self.assertEqual(out.getvalue(), "")


class DigitalTraceTests(unittest.TestCase):
    def test_out_signatures(self):
        from digital_trace import signatures
        command = bytes.fromhex("0001000c0008010805300001")
        payload = struct.pack("<HQIHBHHBBI", 27, 1, 0, 9, 0, 3, 12, 3, 3, 12) + command
        out = struct.pack("<IIII", 1, 0, len(payload), len(payload)) + payload
        self.assertEqual(signatures(BytesIO(GLOBAL + packet() + out * 2)),
                         {"0108 05300001": 2})
        for raw in (GLOBAL + packet(), GLOBAL + out + packet(13)):
            with self.assertRaises(ValueError):
                signatures(BytesIO(raw))
