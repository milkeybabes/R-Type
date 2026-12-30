"""Cavern records for Stage 2."""

from struct import unpack_from
from .force import word, put


def cave_profile(program, command):
    """Two independent two-bit selectors share the low nibble."""
    lane = 0x19384 + 14 * (command & 3)
    delay = word(program, 0x193BC + 2 * ((command >> 2) & 3))
    return (*unpack_from("<hhhhhHH", program, lane), delay)


def swarm_clock(program, o, difficulty):
    put(o, 0x22, word(o, 0x22) + 1)
    p = 0x13B12 + 4 * difficulty
    o[0x24:0x28] = program[p : p + 4]
    cursor = word(o, 0x20)
    due, action = unpack_from("<HH", program, 0x10000 + cursor)
    if word(o, 0x22) < due:
        return
    value = action & 4095
    if action & 0x8000:
        put(o, 0x24, value)
        put(o, 0x2E, value)
    elif action & 0x4000:
        put(o, 0x26, value)
        put(o, 0x2C, value)
    else:
        put(o, 0x2A, value)
    put(o, 0x20, cursor + 4)


def tile_rows(memory, offset, data, rows, width):
    """The M72 row increments BH. Horizontal wrapping affects only BL."""
    for row in range(rows):
        start = 0xD0000 + ((offset + 256 * row) & 0xFF00)
        col = offset & 255
        line = data[row * width : (row + 1) * width]
        split = min(width, 256 - col)
        memory(start + col, bytes(line[:split]))
        if split < width:
            memory(start, bytes(line[split:]))
