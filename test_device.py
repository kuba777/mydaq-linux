import unittest
from unittest.mock import patch

from mydaq_linux import MyDAQ
from mydaq_linux.protocol import ACK, READ_PREFIX


class DeviceTests(unittest.TestCase):
    def test_shadow(self):
        with patch("mydaq_linux.device.USBPort") as usb, MyDAQ() as d:
            d.set_line(7, True)
            d.toggle_line(0)
            self.assertEqual(d.output_state, 129)
            d.set_line(7, False)
            self.assertEqual(d.output_state, 1)
            usb.assert_not_called()
        self.assertEqual(d.output_state, 0)
        with self.assertRaises(RuntimeError):
            d.write_port(1)

    def test_limits(self):
        with MyDAQ() as d:
            for bad in (-1, 256, True, 2.5):
                self.assertRaises(ValueError, d.write_port, bad)
            self.assertRaises(ValueError, d.toggle_line, 8)
            self.assertRaises(ValueError, d.pulse, 0, float("nan"))

    def test_interrupt(self):
        with MyDAQ() as d, patch("time.sleep", side_effect=KeyboardInterrupt):
            d.write_port(32)
            self.assertRaises(KeyboardInterrupt, d.pulse, 0, 1)
            self.assertEqual(d.output_state, 32)

    @patch("mydaq_linux.device.USBPort")
    def test_failed_write_and_cleanup(self, port):
        usb = port.return_value
        usb.exchange.side_effect = [ACK, READ_PREFIX + b'\0', ACK, ACK, ACK, b'', b'']
        d = MyDAQ(hardware=True)
        d.write_port(42)
        self.assertRaises(RuntimeError, d.clear)
        self.assertEqual(d.output_state, 42)
        self.assertRaises(RuntimeError, d.close)
        usb.close.assert_called_once()
