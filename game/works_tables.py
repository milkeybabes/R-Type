"""World Stage 7 panel edits, gate poses and disposal timing."""

from struct import unpack_from
from .force import word, put


def panel_spec(program, command):
    return unpack_from("<HH", program, 0x193C4 + 4 * (command & 7))


def panel_tiles(program, pointer, address):
    """$9160 adds the column to BL only. A carry must never reach BH."""
    while True:
        delta, tile = unpack_from("<HH", program, 0x10000 + pointer)
        if delta == 0:
            break
        address = ((address + delta) & 255) | ((address + (delta & 0xFF00)) & 0xFF00)
        yield address, tile
        pointer += 4


def gate_frame(age, delay, closing=False):
    if closing:
        phase = 3 - min(3, age // 16)
    else:
        phase = max(0, min(3, 1 + (age - delay) // 16))
    return 0x60E6 + 12 * phase


def drop_due(obj):
    """The cadence and speed share the same interval. Return true on an attempt."""
    put(obj, 48, word(obj, 48) + 1)
    if word(obj, 48) < 0x360:
        return False
    put(obj, 54, word(obj, 54) - 1)
    if not word(obj, 54):
        put(obj, 54, 64)
        put(obj, 50, max(8, word(obj, 50) - 1))
    put(obj, 52, word(obj, 52) - 1)
    if word(obj, 52):
        return False
    put(obj, 52, word(obj, 50))
    return True


def install_drop(program, parent, child):
    cursor = word(parent, 32)
    put(child, 4, word(program, 0x10000 + cursor))
    put(child, 8, 360)
    put(child, 32, 16 * word(parent, 50) - 1024)
    put(child, 16, word(parent, 16))
    child[31] = 0
    cursor += 2
    put(parent, 32, 0x611E if word(program, 0x10000 + cursor) == 0x8000 else cursor)


def increment(obj, i):
    put(obj, i, word(obj, i) + 1)
    return word(obj, i)
