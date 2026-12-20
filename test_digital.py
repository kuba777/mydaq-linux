import unittest
from unittest.mock import MagicMock, patch

from experiments import mydaq8 as dio


class DigitalTests(unittest.TestCase):
    def test_guided_confirmation(self):
        with patch("builtins.input", side_effect=["", "q"]), patch("builtins.print"), \
                patch.object(dio, "test") as pulse:
            dio.guided(True, [1, 2, 3], 10)
            pulse.assert_called_once_with(True, 1, 10)

    def test_preview(self):
        with patch("builtins.print"), patch.object(dio.time, "sleep") as sleep, \
                patch.object(dio, "cycle", wraps=dio.cycle) as cycle:
            dio.guided(False, range(8), 10)
            sleep.assert_not_called()
            self.assertEqual([c.args[1] for c in cycle.call_args_list],
                             [v for i in range(8) for v in (0, 1 << i, 0)])

    def test_previous_byte(self):
        commands = []
        def exchange(command):
            commands.append(command)
            return dio.READ_PREFIX + b'\x42' if len(commands) == 2 else dio.ACK
        self.assertEqual(dio.cycle(exchange, 128), 66)
        self.assertEqual([c[7] for c in commands], [10, 8, 9, 10, 9])
        self.assertEqual([commands[i][-1] for i in (2, 4)], [66, 128])

    def test_interrupted_high(self):
        usb = MagicMock()
        dev = MagicMock()
        usb.core.find.return_value = [dev]
        dev.get_active_configuration.return_value.bConfigurationValue = 1
        modules = {"usb": usb, "usb.core": usb.core, "usb.util": usb.util}
        with patch.dict("sys.modules", modules), patch("builtins.print"), \
                patch.object(dio.time, "sleep", side_effect=[None, KeyboardInterrupt]), \
                patch.object(dio, "cycle", return_value=0) as cycle:
            with self.assertRaises(KeyboardInterrupt):
                dio.test(True, 7, 10)
            self.assertEqual([c.args[1] for c in cycle.call_args_list], [0, 128, 0])
            usb.util.dispose_resources.assert_called_once_with(dev)
