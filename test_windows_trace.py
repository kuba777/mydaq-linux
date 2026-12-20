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
