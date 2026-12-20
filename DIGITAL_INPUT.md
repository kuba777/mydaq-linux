# Next milestone — NI myDAQ digital input

**Status** — Awaiting a dedicated NI ELVISmx Digital Reader capture.

The goal is to read externally driven logic levels on DIO0–DIO7 from Linux
without driving the port. The first bench target is DIO0.

Digital Writer issues `0108` against apparent target `05300001`. Its reply
tracked the preceding output byte. We still need to determine whether that
byte represents pin levels, an output latch or another device state.
The Python API's `output_state` is a software cache.

## 1. Identify reader traffic on Windows

Follow the [digital input capture procedure](WINDOWS_CAPTURE.md#separate-digital-input-experiment)
with no external wiring and Digital Writer closed. Record the reader settings
and timings. Keep a separate view of the start and stop transitions so
one-time direction or configuration commands are visible alongside the
equal-duration idle and reading samples.

Compare the samples locally from the repository root.

```sh
.venv/bin/python digital_trace.py idle.pcap
.venv/bin/python digital_trace.py reading.pcap
```

Record which commands occur once, which repeat and which also occur in
Digital Writer. Inspect the corresponding IN replies locally for status,
length and changing bytes. The counter reports OUT submissions only.
Keep captures and startup.csv private. Commit only reviewed observations
and synthetic test data.

## 2. Establish what the reply measures

Before connecting a source, verify the input configuration and electrical
limits against the device documentation. Keep output software closed.
With the port confirmed as input, compare a controlled LOW → HIGH → LOW
sequence on DIO0 with both the Windows display and the captured replies.
Repeat for each line, keeping the other inputs at known levels. Record
bit position, polarity and any direction or mask fields. Leave ambiguous
fields marked unknown.

## 3. Verify on Linux

- Add offline tests for response decoding, unexpected headers, truncated
  replies and USB failures. Preserve the existing output tests.
- Implement an opt-in input probe using only understood transactions.
  Keep it independent of the output session, which requests LOW on close.
  Do not replay startup traffic or use the output cycle as an input probe.
- Repeat the controlled DIO0 test after a fresh USB connection. Record
  initialization steps and compare readings with the known external state.

## Completion criteria

Claim DIO0 support only after repeated external transitions are observed
without output writes. Claim full-port support only after verifying all eight
bit positions and at least one combined input pattern. Record the bench
results and limitations before exposing a public input API or Qt panel.
