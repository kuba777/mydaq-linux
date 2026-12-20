"""Desktop digital writer. Start in simulation unless explicitly armed."""
import argparse
from queue import Queue

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from . import MyDAQ


class Writer(QThread):
    applied = Signal(int)
    failed = Signal(str)

    def __init__(self, hardware):
        super().__init__()
        self.hardware = hardware
        self.commands = Queue()

    def run(self):
        try:
            with MyDAQ(hardware=self.hardware) as device:
                while (value := self.commands.get()) is not None:
                    device.write_port(value)
                    self.applied.emit(value)
        except Exception as error:
            self.failed.emit(str(error))


class Panel(QWidget):
    def __init__(self, hardware=False):
        super().__init__()
        self.setWindowTitle("myDAQ Linux • Digital output")
        self.setMinimumWidth(840)
        self.setStyleSheet("""
            QWidget { background: #141d29; color: #e0ebf4; font-size: 15px; }
            QLabel#title { font-size: 26px; font-weight: bold; }
            QPushButton, QLineEdit, QSpinBox { background: #243445; padding: 11px;
                border-radius: 6px; border: 1px solid #405367; }
            QPushButton:hover { border-color: #75daed; }
            QPushButton[high="true"] { background: #60e3ac; color: #112d2b; }
            QLineEdit { color: #89e8ff; font: bold 20px monospace; }
            QPushButton#stop { background: #b33244; font-weight: bold; }
            QPushButton:disabled { color: #8695a3; }
        """)
        self.value = 0
        self.busy = False
        self.stopping = False
        self.closing = False
        self.writer = Writer(hardware)
        self.writer.applied.connect(self.applied)
        self.writer.failed.connect(self.failure)
        self.writer.finished.connect(self.finished)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)
        header = QHBoxLayout()
        title = QLabel("Digital output")
        title.setObjectName("title")
        header.addWidget(title, 1)
        header.addWidget(QLabel("USB  •  FULL PORT" if hardware else "SIMULATION  •  OFFLINE"))
        layout.addLayout(header)
        layout.addWidget(QLabel("Requested outputs   /   All eight lines change as one port"))
        self.controls = QWidget()
        body = QVBoxLayout(self.controls)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(16)
        layout.addWidget(self.controls)
        bits = QHBoxLayout()
        body.addLayout(bits)
        self.bits = {}
        for n in reversed(range(8)):
            button = QPushButton(f"DIO{n}")
            button.setMinimumWidth(88)
            button.clicked.connect(lambda _, i=n: self.send(self.value ^ (1 << i)))
            bits.addWidget(button)
            self.bits[n] = button
        fields = QHBoxLayout()
        body.addLayout(fields)
        self.fields = {}
        for base, label in [(2, "Binary"), (16, "Hex"), (10, "Decimal")]:
            column = QVBoxLayout()
            fields.addLayout(column)
            column.addWidget(QLabel(label))
            field = QLineEdit()
            field.setAccessibleName(label)
            field.returnPressed.connect(lambda b=base: self.enter(b))
            column.addWidget(field)
            self.fields[base] = field
        actions = QHBoxLayout()
        body.addLayout(actions)
        for label, fn in [("All HIGH", lambda: self.send(255)),
                          ("All LOW", lambda: self.send(0)),
                          ("Invert", lambda: self.send(self.value ^ 255))]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            actions.addWidget(button)
        self.mode = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        timing = QHBoxLayout()
        body.addLayout(timing)
        self.interval = QSpinBox()
        self.interval.setRange(100, 60000)
        self.interval.setValue(1000)
        self.interval.setSuffix(" ms")
        self.interval.setSingleStep(100)
        timing.addWidget(self.interval)
        self.line = QSpinBox()
        self.line.setRange(0, 7)
        self.line.setPrefix("DIO")
        timing.addWidget(self.line)
        for name in ("Pulse", "Counter", "Running light"):
            button = QPushButton(name)
            button.clicked.connect(lambda _, mode=name: self.start_pattern(mode))
            timing.addWidget(button)
        self.status = QLabel("Opening…")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.stop = QPushButton("STOP   /   Request all LOW")
        self.stop.setObjectName("stop")
        self.stop.clicked.connect(self.clear)
        layout.addWidget(self.stop)
        self.writer.start()
        self.send(0)

    def start_pattern(self, mode):
        self.mode = mode
        self.before = self.value
        if mode == "Pulse":
            self.send(self.value | (1 << self.line.value()))
        else:
            self.send(1 if mode == "Running light" else 0)

    def advance(self):
        if self.mode == "Pulse":
            self.mode = None
            self.send(self.before)
        elif self.mode == "Counter":
            self.send((self.value + 1) & 255)
        elif self.mode == "Running light":
            self.send(1 if self.value == 128 else self.value << 1)

    def cancel_pattern(self):
        self.timer.stop()
        self.mode = None

    def enter(self, base):
        try:
            value = int(self.fields[base].text(), base)
            if not 0 <= value <= 255:
                raise ValueError
        except ValueError:
            self.status.setText("Invalid byte. Enter a value from 0 to 255 in the selected base.")
            return
        self.send(value)

    def send(self, value):
        if self.busy or self.closing:
            return
        self.busy = True
        self.controls.setEnabled(False)
        self.status.setText(f"Requesting 0x{value:02X}…")
        self.writer.commands.put(value)

    def applied(self, value):
        if self.closing:
            return
        self.busy = False
        self.value = value
        if self.stopping:
            self.stopping = False
            if value:
                self.send(0)
                return
        for n, button in self.bits.items():
            high = bool(value & (1 << n))
            button.setText(f"DIO{n}\n\n{'HIGH' if high else 'LOW'}")
            button.setProperty("high", high)
            button.style().unpolish(button)
            button.style().polish(button)
        for base, fmt in [(2, "08b"), (16, "#04x"), (10, "d")]:
            self.fields[base].setText(format(value, fmt))
        if self.mode:
            self.status.setText(f"{self.mode}   •   {self.interval.value()} ms   •   STOP clears all outputs")
            self.timer.start(self.interval.value())
            return
        self.controls.setEnabled(True)
        self.status.setText("Ready   •   Press Enter to apply an edited value")

    def clear(self):
        self.cancel_pattern()
        if self.busy:
            self.stopping = True
        else:
            self.send(0)

    def failure(self, message):
        self.cancel_pattern()
        self.controls.setEnabled(False)
        self.stop.setEnabled(False)
        self.closing = False
        self.status.setText(f"Output unknown. Unplug USB to remove power. {message}")

    def finished(self):
        if self.closing:
            self.close()

    def closeEvent(self, event):
        self.cancel_pattern()
        if self.writer.isRunning():
            event.ignore()
            self.closing = True
            self.controls.setEnabled(False)
            self.stop.setEnabled(False)
            self.writer.commands.put(None)
        else:
            event.accept()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware", action="store_true")
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    if args.hardware and QMessageBox.question(
        None, "Enable USB output?",
        "Disconnect all loads and sources. Opening requests LOW on all eight lines. "
        "Outputs may persist after failure. Continue?",
        QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
    ) != QMessageBox.Yes:
        return 0
    panel = Panel(args.hardware)
    panel.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
