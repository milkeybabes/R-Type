"""Shared World object geometry. Coordinates increase to the right and up."""
from .force import word
from .player import move

PARKED = (0x80, 0x82, 0x80, 0x82)


def advance_axis(position, velocity):
    """Three little-endian position bytes and a signed 8.8 velocity word."""
    signed = (velocity & 0x7FFF) - (velocity & 0x8000)
    move(position, 0, signed)


def bounds(x, y):
    """$216B. Return outside and the two operands of the last subtraction."""
    for value, near, span in ((x, 300, 424), (y, 124, 280)):
        if value < near:
            return True, value, near
        distance = value - near
        if distance >= span:
            return True, distance, span
    return False, distance, span


def rectangle(x, y, extents):
    """$3CF4. Distances on each side can differ. Each result is a word."""
    left, right, down, up = extents
    return ((x-left) & 65535, (x+right) & 65535,
            (y-down) & 65535, (y+up) & 65535)


def contact(x, y, edges, ram, base):
    """Return carry and the last tested coordinate, including unsigned wrap."""
    for pos, low, high, i in (
        (x, edges[0], edges[1], base + 2),
        (y, edges[2], edges[3], base + 6),
    ):
        if pos < word(ram, i):
            pos = (pos + high) & 65535
            if pos < word(ram, i):
                return False, pos
        elif pos >= word(ram, i + 2):
            pos = (pos + low) & 65535
            if pos >= word(ram, i + 2):
                return False, pos
    return True, pos
