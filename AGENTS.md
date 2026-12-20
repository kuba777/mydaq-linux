# NI myDAQ Linux project handoff

Continue the experimental Linux userspace driver in https://github.com/kuba777/mydaq-linux. Baseline commit 9f9ea05 has discovery, usbfs diagnostics and trace tools. Preserve the root mydaq.py read-only sysfs behavior. The earlier chat script also named mydaq.py was a separate four-line prototype and is superseded by experiments/mydaq8.py.

Run python3 -m unittest -v from the root (11 baseline tests). Keep hardware access opt-in. The capture comparisons below were performed separately in the original workspace. They are outside the unit suite. Keep raw USB captures and startup.csv private because they can contain identifiers and unrelated traffic.

## Linux hardware result

Linux detected 3923:755b and check_usb.py verified the live descriptor on 3-6. With PyUSB and libusb, `.venv/bin/python experiments/probe.py --hardware` sent 0000000c0008010000000000 and received 28 bytes beginning 0000001c0018010000000002. Length and header matched the Windows capture. Power-on state for that probe run was not confirmed.

The Linux DIO0 bench test requested 00, 01, 00 and returned preceding bytes 00, 00, 01. On the --hold 10 repeat, the operator measured 3.315 V HIGH on DIO0 and reported that the 10-second intervals matched expectations. No numeric LOW reading or precision timing measurement was reported.

The operator reported the same HIGH voltage on DIO1 through DIO7 as on DIO0. After USB reconnection, DIO0 worked without running probe.py. Time from reconnection to first command was unmeasured. This does not establish immediate readiness or isolated pin writes.

The operator confirmed manual and automated DIO0 output through the Qt panel in USB mode. GUI checks on DIO1–DIO7, and combined outputs remain unconfirmed. The operator did not specify which automated modes were tested.

## Next hardware check

1. If startup latency matters, measure time from Linux USB enumeration to the first successful digital output exchange across fresh connections without probe.py.
2. Avoid blind replay of startup writes. For a deliberate bench test disconnect external loads and sources on all eight lines. python3 experiments/mydaq8.py --line 0 previews commands offline. Adding --hardware requests 00, 01, 00 with two-second waits by default. Use --hold 10 for slower meter readings. It controls the whole port and can leave outputs active after interruption. Verify DIO0 against DGND with a meter. A USB reply alone cannot verify voltage.
3. Keep AI0 as a separate milestone. Follow WINDOWS_CAPTURE.md for a dedicated analog trace. Digital input, analog acquisition, analog output and DMM protocols remain unresolved.

## Windows evidence

USB 3923:755b, configuration 1, interface 0. Captured command traffic uses bulk OUT 0x03 and IN 0x81, 512-byte maximum packets. Device addresses changed across connections.

- mydaq_init.pcapng frames 18–184 contain 38 startup bulk exchanges, 700 OUT bytes. No obvious large firmware transfer. Five reads of 05070000 span 2048 requested bytes of unknown purpose. Frame 158 targets 0c900000 and takes about 1.625 seconds. Six subsequent writes target 05010001. Their necessity and meaning remain unknown. Digital Writer begins at frame 186, 23.091 seconds. The shortened wait before Run did not obscure the boundary.
- NI ELVISmx Digital Writer repeats five operations on 05300001. See cycle() for exact bytes. Observed order is 010a, 0108, 0109 with previous value, 010a, 0109 with requested value. The read response tracked the prior output. Independent digital input remains unverified.
- DIO n maps to 1 << n for n from 0 through 7. Both new captures use apparent mask ff, including the upper-line experiment. Mask f0 and isolated pin writes remain unverified. Original mydaq_dio0.pcapng toggled four lines together with mask 0f, 2977 cycles.
- Offline full-port comparisons matched 3945 complete cycles in mydaq_bits_new.pcapng, 1690 in mydaq_bits_new_upper.pcapng and 893 in mydaq_init.pcapng. Total 6528. The probe matched the first captured response offline.

Update this handoff when hardware results change the conclusions.
