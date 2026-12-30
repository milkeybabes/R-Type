"""World frame controller. All RAM offsets are relative to $40000.

Yield a physical routine address when an existing service must run.
The driver resumes this iterator after that service returns. Read live
state at each decision, especially after a callback recycles an object.
"""
from struct import pack, unpack_from


def input_edges(ram):
    """$05B9. Update held, pressed, released, direction and panel edges."""
    high = not ram[0x2F1B] and ram[0x2F20] != 0
    current = ram[0x2040 + high]
    previous = ram[0x2F22]
    direction = current & 15
    changed = direction != ram[0x2F25]
    ram[0x2F21:0x2F27] = bytes((current, current, current & ~previous,
                                 previous & ~current, direction,
                                 direction if changed else 0))
    panel, = unpack_from('<H', ram, 0x2042)
    old, = unpack_from('<H', ram, 0x2050)
    ram[0x2050:0x2054] = pack('<HH', panel, panel & ~old)


def clear_tail(buffer, cursor):
    """$0A53. Keep the unused sprites' Y and tile words."""
    for offset in range(cursor, 0x3C0, 8):
        buffer[offset + 4:offset + 8] = bytes(4)


def objects(bus):
    """$063B. Build the next list after the previous list has latched."""
    bus.put(0x2EFC, 0xC0)
    yield bus.handler(0)
    if bus.byte(0x2FC0):
        return
    yield 0x867  # scroll
    for i in range(40):
        bus.count(40 - i)
        yield bus.handler(0x20 * (i + 1))
    bus.count(0)
    slot = 0x540
    while slot != 0xFFFF:
        yield bus.handler(slot)
        slot = bus.word(slot + 0x1C)
    bus.finish_sprites()
    if bus.byte(0x2F30):
        bus.sound(0x5E)
        yield 0x703


def service_panel(bus):
    """$091F. Decide whether to skip this logic tick in service mode."""
    paused = False
    if bus.word(0x2044) & 0x2000:
        starts = bus.byte(0x2042) & 3
        if starts == 3:
            paused = bool(bus.byte(0x2EB4) & 1)
        elif starts == 2:
            paused = True
        elif starts == 0:
            paused = bool(bus.byte(0x2F1C))
    bus.store(0x2F1C, int(paused))
    return paused


def vertical_blank(bus):
    """$051F. Return the appropriate interrupt epilogue address."""
    busy = bus.byte(0x2F18) & 1
    bus.store(0x2F18, 1)
    bus.increment(0x2EB4)
    if busy:
        yield from (0x843, 0x81B, 0x95E, 0x9F5)
        return 0x6A9  # original caller owns the flag

    bus.latch_inputs_and_sprites()
    yield from (0x843, 0x81B, 0x565A, 0x9F5, 0xA1E, 0x95E, 0x720)
    if not service_panel(bus):
        bus.sample_edges()
        if bus.increment(0x2EB6) & 0x1FF == 0:
            yield 0xF1D9
        bus.prepare_player()
        yield from objects(bus)
    yield 0x6AE  # schedule new A and B columns
    yield 0x6CE
    yield 0x5701  # palette
    bus.store(0x2F18, 0)
    return 0x694


def dequeue(bus):
    """$04D6. Publish the new head before running the job."""
    head = bus.word(0x2ED8)
    if head == bus.word(0x2EDA):
        return None
    job = unpack_from('<HHH', bus.read(0x1E20 + head, 6))
    bus.put(0x2ED8, (head + 8) & 0x1FF)
    return job
