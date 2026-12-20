# Capture NI myDAQ analog input on Windows with NI-DAQmx

1. Install [Wireshark](https://www.wireshark.org/download.html) with USBPcap and restart if requested. Confirm that
   NI MAX recognizes the myDAQ before recording. Leave external wiring off.
2. Identify the USBPcap root hub containing the myDAQ in capture options.
   Disconnect the myDAQ, start capturing that hub, then reconnect it.
3. In NI MAX open the myDAQ Test Panels, Analog Input, ai0, voltage.
   Record the range and mode. Wait 3 seconds, start acquisition for about
   2 seconds, stop, wait 3 seconds and repeat. Close the panel and stop
   capture. Floating input values are irrelevant to this test.
4. Locate the descriptor using the Wireshark display filter
   `usb.idVendor == 0x3923 && usb.idProduct == 0x755b`. Read the bus and
   device address from the packet. Replace the filter with
   `usb.bus_id == B && usb.device_address == D` using those decimal numbers. For example, bus 1 and device 5 use
   `usb.bus_id == 1 && usb.device_address == 5`.
   Verify the displayed traffic belongs only to the myDAQ and includes
   the acquisition periods. Do not share the full hub capture.
5. File > Export Specified Packets > Displayed. Select classic pcap
   (Wireshark/tcpdump), not pcapng. Save as mydaq-ai0.pcap. USB descriptors
   can contain a serial number. Transfer the filtered file to this directory.

## Analyze on Linux

Run `python3 windows_trace.py mydaq-ai0.pcap`. The offline report includes
successful completion counts and up to 32 bytes per payload. It checks for
a single address but cannot verify device identity or address reuse.
It never replays requests. See https://desowin.org/usbpcap/captureformat.html
for the Windows capture format.

For further analysis, keep captures private and share reviewed counts
along with the voltage range and acquisition mode.

## Separate digital input experiment

Keep raw and filtered captures private. The earlier Writer read tracked
the preceding output. That observation alone cannot establish input support.

1. With no external wiring and the digital writer closed, use the same
   USBPcap hub and device filtering procedure above. Open the Windows
   digital reader only. Record the selected lines and sample settings.
2. Capture two equal windows of about five seconds each, one idle and
   one reading. Record start and stop times. Export each time range for
   just the myDAQ as classic pcap, excluding enumeration and startup.
3. Compare the command counts locally from the project root.

   ```sh
   .venv/bin/python digital_trace.py idle.pcap
   .venv/bin/python digital_trace.py reading.pcap
   ```

An idle window may have no OUT submissions. Look for signatures that repeat
during reading. The report assumes one framed request per submission on
endpoint 0x03. It counts requests, not successful replies. Unknown framing
is grouped as unclassified. Review the counts before sharing. Do not replay
new commands. A later controlled input change is needed to verify bit mapping.
