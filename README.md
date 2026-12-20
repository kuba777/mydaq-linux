# NI myDAQ for Linux

The experimental Python package and Qt panel support full-port digital
output. See [bench results](DIGITAL_OUTPUT.md) for what has been measured.
Digital input, analog I/O and multimeter functions remain unresolved.
See the [digital input milestone](DIGITAL_INPUT.md) for the next experiment and verification criteria.

## Desktop panel

From the repository root, create a project environment if needed and install
the optional desktop and USB dependencies.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[gui,usb]'
.venv/bin/mydaq-panel
```

The default is offline simulation. Click DIO buttons or edit a number and
press Enter. Pulse holds the selected line HIGH then restores the previous
byte. Counter cycles through 0–255. Running light cycles from DIO0 to DIO7.
Intervals are approximate and start after each successful write.

For USB, install libusb on the host and check permissions below. Disconnect
all loads and sources. Run `.venv/bin/mydaq-panel --hardware` and confirm
to request LOW on all lines. Indicators show requested values only.
STOP cancels timers and requests zero after any pending write. Closing
also attempts to clear the port. If communication fails, outputs may
persist. Unplug USB to remove power.

## Python API

```python
from mydaq_linux import MyDAQ

with MyDAQ() as device:  # Simulation. Use MyDAQ(hardware=True) for USB.
    device.write_port(0)
    device.set_line(0, True)
    device.toggle_line(3)
    device.pulse(7, 0.5)
    print(device.output_state)
    device.clear()
```

Use one owner per device. The initial software value is zero. Each line
operation writes the complete cached byte, including other lines. The API
does not measure pin voltage. Run `.venv/bin/python -m unittest -v` for
the offline suite including Qt tests.

## Read-only discovery

The standalone `mydaq.py` reads cached sysfs descriptors without claiming
interfaces or sending commands.

Run with Python 3.8+ on Linux. No packages or root access required on systems
with readable USB sysfs entries.

```sh
python3 -m unittest -v
python3 mydaq.py > mydaq-usb.json
```

The JSON array lists each matching USB port, device node, configuration,
interface, alternate setting and endpoint. Exit codes are 0 for a match,
1 for no match and 2 for a read or parsing error.

## Hardware validation

Connect a myDAQ and compare the report with
`lsusb -v -d 3923:755b`. If discovery returns an empty list, check
`lsusb` for another product ID and verify that Linux can see the USB device.
Tests use synthetic descriptors. Endpoint types alone do not identify
measurement commands. A Linux hardware test of the first proprietary startup
request returned 28 bytes with the expected header `0000001c0018010000000002`.
A multimeter measured 3.315 V HIGH on DIO0 during a Linux bench test.
The operator observed the expected 10-second intervals with `--hold 10`.
DIO1 through DIO7 showed the same HIGH voltage. DIO0 also worked after a
USB reconnect without running the startup probe. The delay before the first
command was unmeasured, so immediate readiness remains unverified.

The experimental writer drives all eight lines and can leave outputs active
if interrupted.

To repeat the optional startup query after the live USB check below, install
PyUSB in a virtual environment with libusb available on the host.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install pyusb
.venv/bin/python experiments/probe.py --hardware
```

[NI driver requirements](https://www.ni.com/en/support/documentation/supplemental/10/ni-mydaq-driver-and-software-download.html)
describe Windows support. The probe matches the
[listed myDAQ USB ID](https://manuals.plus/devices/usb/3923).

## Guided digital output test

Disconnect all loads and sources from DIO0 through DIO7. Use a meter in
DC voltage mode with black on DGND. The writer drives the entire port.
Move the red probe only at the prompt, then press Enter to request LOW,
HIGH and LOW for 10 seconds each. Record the voltages. Type q to stop.
If interrupted or on error, unplug USB because outputs may remain active.

```sh
.venv/bin/python experiments/mydaq8.py --lines 1 2 3 4 5 6 7 --hold 10 --hardware
```

For a separate cold-start check, unplug USB, put red on DIO0 and reconnect
directly to Linux. Without running probe.py or other DAQ software, run
`.venv/bin/python experiments/mydaq8.py --lines 0 --hold 10 --hardware`.
Record the voltage sequence and terminal output. Omit `--hardware` from
either command to preview the packets offline.

## Live USB check

Run `python3 check_usb.py` on the Linux host with /dev/bus/usb available.
It compares a standard GET_DESCRIPTOR response with sysfs. It uses Linux
usbfs directly, requires read/write node access and sends no vendor commands.
The ioctl encoding targets x86 Linux. Success verifies control transfers only.

For permission denied on a systemd desktop, grant the active local user
access to this model, then unplug and reconnect the device.

```sh
sudo install -m 0644 70-mydaq.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
```

The mydaq-0003.bin fixture comes from the connected NI myDAQ at 480 Mbps,
bcdDevice 0003. It includes descriptor indices only, without serial strings.
Interface 0 has eight bulk inputs, eight bulk outputs and interrupt input 0x82.

### Interface readiness

With other DAQ software closed, run `python3 check_usb.py --interface`.
This checks the active configuration, claims interface 0 temporarily,
reads the alternate setting and checks each endpoint's halt flag.
It does not clear stalls, reset the device or issue NI commands.
A clear endpoint can still require NI initialization before measurements.

### Protocol evidence needed for analog input

For a working NI driver in a Windows VM with USB passthrough, capture the
myDAQ bus on the Linux host using Wireshark usbmon. Start before attaching
the device to the VM. Record initialization, then one AI0 voltage read
and task shutdown. Note the channel, range, sample count and observed value.
Export only the myDAQ packets using the current bus and device address
(e.g. `usb.bus_id == 3 && usb.device_address == 12`). Recheck the address
after reconnecting. Keep unrelated USB traffic private.

If GET_CONFIGURATION or GET_INTERFACE stalls, the probe reports the
request and checks Linux's active setting in sysfs. A stalled endpoint
GET_STATUS leaves that endpoint unknown. The probe checks the remaining
endpoints and exits with code 2 for incomplete status.

### Compare endpoint activity with the first hardware test

The device on port 3-6 answered endpoint GET_STATUS with halt clear for
0x81, 0x82 and 0x03 through 0x0a. Requests for 0x84 through 0x8a stalled.
Their transfer capability remains unknown.

For a Windows VM with NI drivers and USB passthrough, Linux usbmon text
is a lightweight alternative for checking endpoint use. Confirm the current
bus and device numbers with `cat /sys/bus/usb/devices/3-6/{busnum,devnum}`.
For bus 3 and device 12, start this before handing the device to the VM.

```sh
sudo modprobe usbmon
sudo cat /sys/kernel/debug/usb/usbmon/3u | python3 trace_usb.py 3 12 > mydaq.mon
```

Perform one AI0 read in the guest and stop with Ctrl+C. The summary counts
successful completions including zero-length transfers. Only matching bus
and device lines go to the file. Stop if the device disconnects or changes
address because USB addresses can be reused. Text captures can truncate
payloads. Use Wireshark for complete command data.

### Separate Windows PC with NI-DAQmx

Follow the [Windows USB capture guide](WINDOWS_CAPTURE.md) to record AI0
acquisition in NI MAX and analyze the filtered capture on Linux.
