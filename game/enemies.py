"""World M72 stage events, formation controllers and compact flight paths.

Offsets here are relative to work RAM ($40000) or the ES data bank ($10000).
"""

from struct import unpack_from
from .force import word, put


def event(program, cursor, distance):
    threshold, command = unpack_from("<HH", program, 0x10000 + cursor)
    if distance < threshold:
        return None
    return command, (command >> 10) * 2


def path_step(program, obj):
    """$F9C1. True means the caller should retire this object."""
    remaining = obj[0x17] or 65536
    cursor = word(obj, 0x14)
    while remaining:
        op = program[0x10000 + cursor]
        if op & 128:
            obj[0x16] = op & 31
        else:
            if op & 32:
                put(obj, 4, word(obj, 4) + (-1 if op & 64 else 1))
            if op & 8:
                put(obj, 8, word(obj, 8) + (-1 if op & 16 else 1))
            remaining -= 1
            if op & 4:
                # A segment change ends this update even with moves left.
                index = word(obj, 0x12)
                while True:
                    index = (index + 2) & 65535
                    entry = word(program, 0x10000 + index)
                    if entry >> 8 != 0xF0:
                        break
                    obj[0x17] = entry & 255
                if entry == 0:
                    index = word(program, 0x10000 + index + 2)
                put(obj, 0x12, index)
                put(obj, 0x14, word(program, 0x10000 + index))
                return entry == 0
        cursor = (cursor + 1) & 65535
    put(obj, 0x14, cursor)
    return False


def begin_formation(program, obj, command):
    position = command & 15
    x, y = unpack_from("<HH", program, 0x18DD0 + position * 4)
    put(obj, 4, x + (64 if 3 <= position < 9 else 0))
    put(obj, 8, y)
    pattern, count = unpack_from("<HH", program, 0x19250 + 4 * ((command >> 8) & 3))
    path = word(program, 0x192EC + 2 * ((command >> 4) & 15))
    put(obj, 0x30, pattern)
    put(obj, 0x34, count)
    put(obj, 0x12, path)
    put(obj, 0x14, word(program, 0x10000 + path))
    put(obj, 0x36, 2)
    put(obj, 0x32, 0)
    obj[0x17] = 2


def formation_update(obj, scroll):
    put(obj, 4, word(obj, 4) + scroll)
    if word(obj, 4) < 0x150:
        return "retire"
    put(obj, 0x36, word(obj, 0x36) - 1)
    if word(obj, 0x36):
        return "wait"
    put(obj, 0x36, 16)
    return "spawn" if word(obj, 0x34) else "wait"


def fire_due(obj):
    """$FA3A. First compare and reset are two separate firing opportunities."""
    timer = (word(obj, 0x26) + 1) & 65535
    first = timer == word(obj, 0x2A)
    reset = not first and timer >= word(obj, 0x2C)
    if reset:
        timer = 0
    put(obj, 0x26, timer)
    return (first or reset) and word(obj, 0x28) != 0


def aim(x, y, tx, ty):
    """$2189. Byte offset into a 16-direction table of signed X/Y pairs."""
    # The V30 uses unsigned comparisons even when a retiring gun has
    # crossed zero. The final diagonal test uses a wrapped sign bit.
    above = ((y + 8) & 65535) < ty
    if not above and ((y - 8) & 65535) < ty:
        return 16 if x < tx else 48
    right = ((x + 8) & 65535) < tx
    if not right and ((x - 8) & 65535) < tx:
        return 0 if above else 32
    diagonal = (8 if right else 56) if above else (24 if right else 40)
    horizontal = tx - x if right else x - tx
    vertical = ty - y if above else y - ty
    biased = (horizontal - vertical + 32) & 65535
    turn = 0 if biased < 64 else -4 if biased & 32768 else 4
    return diagonal + (turn if right == above else -turn)


def segment_clock(o, program):
    put(o, 20, word(o, 20) - 1)
    if not word(o, 20):
        p = word(o, 34)
        x, y, flags = unpack_from("<HHH", program, 0x10000 + p)
        put(o, 16, x)
        put(o, 18, -y)
        put(o, 20, flags & 4095)
        put(o, 34, word(o, 36) if flags & 0x8000 else p + 6)
