"""Observed NI digital writer transactions."""

ACK = bytes.fromhex("0001000c0008010000000002")
READ_PREFIX = bytes.fromhex("00010010000c0100000000020000ff")

def cycle(exchange, value):
    """Repeat one observed Digital Writer cycle. Field meanings remain tentative."""
    if not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError("Expected a byte")
    write = bytes.fromhex("000100140010010905300001000000ff000000") + bytes([value])
    commands = [
        bytes.fromhex("000100140010010a053000010000000000000000"),
        bytes.fromhex("0001000c0008010805300001"),
        write,
        bytes.fromhex("000100140010010a05300001000000ff01000000"),
        write,
    ]
    for index, command in enumerate(commands):
        if index == 2:
            command = write[:-1] + bytes([previous])
        reply = exchange(command)
        if index == 1:
            if len(reply) != 16 or not reply.startswith(READ_PREFIX):
                raise RuntimeError(f"Unexpected read response {reply.hex()}")
            previous = reply[-1]
        elif reply != ACK:
            raise RuntimeError(f"Unexpected reply at step {index+1}: {reply.hex()}")
    return previous
