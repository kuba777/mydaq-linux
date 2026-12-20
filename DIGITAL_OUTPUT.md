# Linux digital output bench results

The operator verified all eight NI myDAQ digital outputs with a multimeter
referenced to DGND. Each test drove the whole port with one line selected.

| Test | Observation |
|---|---|
| DIO0 HIGH | 3.315 V |
| DIO1–DIO7 HIGH | Same voltage as DIO0, reported as a group |
| DIO0 with `--hold 10` | Observed intervals matched 10 seconds |
| DIO0 after USB reconnection | Worked without running the startup probe |
| Immediate readiness | Unknown because the delay before the first command was unmeasured |

The operator also confirmed manual and automated DIO0 output through the Qt panel in USB mode.
The voltage readings above came from the earlier command-line tests.

The first DIO0 run produced the following terminal output.

```text
Requested 0x00, preceding read byte 0x00
Requested 0x01, preceding read byte 0x00
Requested 0x00, preceding read byte 0x01
```

The preceding bytes tracked the previous output. Independent digital input,
isolated pin writes and exact LOW voltages remain unverified. The cold-start
test succeeded without replaying the Windows startup sequence.

See the [guided test](README.md#guided-digital-output-test) for reproduction
instructions. All eight lines can be driven and outputs may persist after
interruption.

## Python API

This example runs in simulation by default.

```python
from mydaq_linux import MyDAQ

with MyDAQ() as daq:
    daq.write_port(0x01)  # DIO0 HIGH
    daq.write_port(0x80)  # DIO7 HIGH
    daq.write_port(0xFF)  # All HIGH
    daq.write_port(0x00)  # All LOW
```

## Next steps

1. Extend Qt panel testing beyond DIO0 to combined outputs and record each pattern separately.
2. Follow the [digital input milestone](DIGITAL_INPUT.md) to verify external signals.
3. Capture and decode AI0 separately.
4. Investigate analog output and the multimeter.
