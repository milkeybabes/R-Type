"""Ship motion, panel transfer and firing rules shared by both launchers."""

from struct import unpack_from
from .force import word, put


def fittings(program):
    cursor = 0x16CE0
    while word(program, cursor) != 0xFFFF:
        distance, x, y, entry, priority = unpack_from("<HHhHH", program, cursor)
        yield cursor, distance, x, y, entry + 1024, priority
        cursor += 10


def course(program):
    cursor = 0x16F8A
    while True:
        dy, dx, duration = unpack_from("<bbB", program, cursor)
        if duration == 128:
            return
        yield cursor, dy, dx, duration
        cursor += 3


def scroll_axis(position, rate):
    """17-bit ring, eight fractional bits. Use the signed low byte across a seam."""
    new = (position + rate) & 0x1FFFF
    diff = (((new >> 8) - (position >> 8) + 128) & 255) - 128
    return new, diff


def gun_ready(obj, sector, upper):
    """Fire opportunities are spent even if the ship obstructs that sector."""
    t = (word(obj, 38) + 1) & 65535
    first = t == word(obj, 42)
    reset = not first and t >= word(obj, 44)
    put(obj, 38, 0 if reset else t)
    allowed = (sector <= 16 or sector >= 48) if upper else (16 <= sector < 48)
    return (first or reset) and allowed


def replace_panel(write, program, pointer, offset):
    """Column-major tile codes. Increment column and row bytes separately."""
    rows, cols = program[pointer : pointer + 2]
    cursor = pointer + 2
    for x in range(cols):
        for y in range(rows):
            target = ((offset + 256 * y) & 0xFF00) | ((offset + 4 * x) & 255)
            write(0xD8000 + target, bytes(program[cursor : cursor + 2]))
            cursor += 2
    return cursor
