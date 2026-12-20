import os
import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("PySide6"), "optional desktop dependencies")
class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from mydaq_linux.gui import Panel
        self.panel = Panel()
        self.panel.show()
        self.addCleanup(self.shutdown)
        self.ready()

    def shutdown(self):
        self.panel.close()
        self.assertTrue(self.panel.writer.wait(2000))
        self.app.processEvents()

    def ready(self):
        from PySide6.QtTest import QTest
        for _ in range(100):
            QTest.qWait(5)
            if not self.panel.busy:
                return
        self.fail(self.panel.status.text())

    def test_controls(self):
        p = self.panel
        p.bits[7].click()
        self.ready()
        self.assertEqual(p.fields[2].text(), "10000000")
        p.fields[16].setText("A5")
        p.fields[16].returnPressed.emit()
        self.ready()
        self.assertEqual(p.value, 165)
        p.fields[10].setText("256")
        p.enter(10)
        self.assertEqual(p.value, 165)
        p.bits[2].click()
        p.stop.click()
        self.ready()
        self.assertEqual(p.value, 0)

    def test_patterns(self):
        p = self.panel
        p.line.setValue(3)
        for mode, first, second in [("Pulse", 8, 0), ("Counter", 0, 1),
                                    ("Running light", 1, 2)]:
            p.start_pattern(mode)
            self.ready()
            self.assertEqual(p.value, first)
            self.assertTrue(p.timer.isActive())
            p.timer.stop()
            p.advance()
            self.ready()
            self.assertEqual(p.value, second)
            p.stop.click()
            self.ready()
            self.assertFalse(p.timer.isActive())
            self.assertEqual(p.value, 0)

    def test_theme_and_step_controls(self):
        from PySide6.QtWidgets import QPushButton
        p = self.panel
        p.theme_button.click()
        self.assertEqual(p.theme_button.text(), "Dark theme")
        buttons = {b.accessibleName(): b for b in p.findChildren(QPushButton)}
        buttons["Increase Interval"].click()
        buttons["Increase Pulse channel"].click()
        self.assertEqual((p.interval.value(), p.line.value()), (1100, 1))
        self.assertEqual(p.value, 0)
