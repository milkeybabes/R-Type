"""Route and timing tables for the World Stage 5 actors."""

from struct import unpack_from
from .force import word, put


def snake_spec(program, command):
    lane = command & 15
    path = (command >> 4) & 15
    variant = (command >> 8) & 3
    x, y = unpack_from("<HH", program, 0x18DD0 + lane * 4)
    priority = word(program, 0x134AE + variant * 2)
    route = word(program, 0x19274 + path * 2)
    schedule = 0x34B6 if priority >= 0x4280 else 0x34E2
    return x, y, priority, route, schedule


def releases(program, schedule):
    elapsed = 0
    while True:
        pc, delay = unpack_from("<HH", program, 0x10000 + schedule)
        yield elapsed, pc + 0x400, delay
        if delay == 0:
            return
        elapsed += delay
        schedule += 4


def pace(obj):
    clock = (word(obj, 32) + 1) & 127
    put(obj, 32, clock)
    obj[23] = 1 if clock < 31 else 2


def follow_link(program, obj, previous, tail):
    """The link conveys damage, never coordinates. Return a PC or keep walking."""
    countdown = word(obj, 36)
    if countdown:
        put(obj, 36, countdown - 1)
        if countdown == 1:
            path = 0xA3E6 if obj[22] < 9 else 0xA380
            put(obj, 18, path)
            put(obj, 20, word(program, 0x10000 + path))
            put(obj, 0, 0x7BBB if tail else 0x7BFC)
            return 0x7FBA if tail else 0x7F9F
    elif previous[30] & 2:
        if not tail:
            obj[30] = 2
        put(obj, 36, word(previous, 36) + 4)
        obj[23] = 3
    elif previous[30] & 1:
        obj[30] = 1
        return 0x80A6 if tail else 0x809E
    else:
        pace(obj)
    return None


def seek(current, target):
    # Equal headings increment. At a half-turn the unsigned comparison breaks the tie.
    delta = target - current
    return (current + (1 if 0 <= delta < 8 or delta <= -8 else -1)) & 15


def approach(position, target):
    difference = ((target & 0xFFFE) - position) & 65535
    return position if not difference else position + (-2 if difference & 32768 else 2)
