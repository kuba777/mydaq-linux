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

For further analysis, upload only the filtered `mydaq-ai0.pcap` in the chat
along with the voltage range and acquisition mode.
