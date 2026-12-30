"""World machine entrance, wall feelers and two contact rectangles."""

from struct import unpack_from
from .force import word
from .damage import resolve


def machine_spec(program, command, room=False):
    """$62FA and $B53E. The room overrides only the entrance triple."""
    lane = 0x19324 + 6 * (command & 15)
    x, y, heading = (512, 400, 1) if room else unpack_from("<HHB", program, lane)
    speed = word(program, 0x1931C + 2 * ((command >> 4) & 3))
    return x, y, heading, speed, (command >> 8) & 1, (command >> 6) & 1


def room_events(program):
    for address in range(0x1C5E3, 0x1C623, 4):
        yield address, *unpack_from("<HH", program, address)


def feelers(program, x, y, heading, mirrored):
    row = 0x12A40 + 32 * mirrored + 8 * heading
    dx, dy, sx, sy = unpack_from("<hhhh", program, row)
    for i in range(3):
        yield (x + dx + sx * i) & 65535, (y + dy + sy * i) & 65535


def turn_at_wall(program, obj, solid):
    for x, y in feelers(program, word(obj, 4), word(obj, 8), obj[32], obj[46]):
        if x < 704 and solid(x, y):
            obj[32] = (obj[32] + (1 if obj[30] else -1)) & 3
            return True
    return False


def boxes(program, mirrored):
    for a in (0x12B20, 0x12B30):
        yield unpack_from("<hhhh", program, a + 8 * mirrored)


def machine_contact(program, obj, slot, ram, tick):
    """$6481. Only the second test can leave damage in the machine."""
    if word(obj, 4) >= 688:
        return False
    shell, engine = boxes(program, obj[46])
    saved = bytes(obj[30:32])
    resolve(obj, slot, ram, shell, tick)
    obj[30:32] = saved  # keep effects on the ship, projectiles and target locks
    resolve(obj, slot, ram, engine, tick)
    return obj[31] != saved[1]


def in_bounds(x, y):
    return 300 <= x < 724 and 124 <= y < 404
