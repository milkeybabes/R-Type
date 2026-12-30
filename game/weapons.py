"""World M72 weapon motion. One shot is a 32-byte slot, with X at 4 and Y at 8."""

from struct import unpack_from
from .force import word, put

BLUE, YELLOW, RED = 0, 2, 6
NAMES = {BLUE: "Blue", YELLOW: "Yellow", 4: "Yellow", RED: "Red"}


def cycle(current, power):
    if power < 2:
        return RED
    return {RED: BLUE, BLUE: YELLOW, YELLOW: RED, 4: RED}[current]


def selector(program, table, power, colour):
    # Each slot has separate tables for attached and detached fire.
    if not power:
        return 0x3D59
    return 0x400 + word(program, 0x10000 + table + 8 * (power - 1) + colour)


def place(slot, x, y):
    put(slot, 4, x)
    put(slot, 8, y)


def span(terrain, x, y, steps):
    # The V30 adjusts BL alone. Keep the same row across column 63.
    for layer, base in enumerate(terrain.offsets(x, y)):
        for column in steps:
            offset = (base & 0xFF00) | ((base + 4 * column) & 255)
            if terrain.solid(layer, offset):
                return True
    return False


def normal(slot, terrain):
    # $5340. The first half-step can stop a fast pellet before it tunnels.
    for _ in range(2):
        put(slot, 4, word(slot, 4) + 8)
        x, y = word(slot, 4), word(slot, 8)
        fg, bg = terrain.offsets(x, y)
        if terrain.solid(0, fg) or terrain.solid(1, bg):
            return fg
    return None


def wave_frame(program, slot, tick):
    put(slot, 4, word(slot, 4) + 8)
    if not slot[22]:
        return None
    shape = (slot[22] - 1) & 28
    return word(program, 0x11898 + shape + (tick & 2))


def wave_hitbox(slot):
    warmup = word(slot, 18)
    if warmup:
        put(slot, 18, warmup - 1)
        return 0x1856
    return 0x1856 + 2 * ((slot[22] - 1) & 28)


def wave_end(slot, terrain):
    x, y = word(slot, 4), word(slot, 8)
    if not span(terrain, x + 16, y, (0, 2)):
        damage = slot[23]
        slot[23] = 0
        if damage <= slot[22]:
            slot[22] -= damage
            return "retire" if x >= 0x2D0 else "fly"
    place(slot, x + 32, y)
    put(slot, 22, 0)
    put(slot, 16, 0x1960)
    put(slot, 18, 1)
    put(slot, 0, 0x32C3)
    return "impact"


def blue(program, slot, terrain, scroll, straight):
    # $4711 and $48EE. The middle ray reverses on contact. Diagonals
    # try each of two adjacent cells before reversing both axes.
    direction = slot[12]
    x, y = word(slot, 4) + scroll, word(slot, 8)
    if straight:
        x = (x + word(program, 0x12096 + direction)) & 65535
        put(slot, 4, x)
        bounce = x < 0x2C0 and terrain.blocked(x, y)
        if bounce:
            slot[12] ^= 2
        return word(program, 0x120A2 + slot[12]), bounce
    dx, dy = unpack_from("<hh", program, 0x12086 + 2 * direction)
    x, y = (x + dx) & 65535, (y + dy) & 65535
    place(slot, x, y)
    bounce = x < 0x2C0 and terrain.blocked(x, y)
    if bounce:
        back_x, back_y = 0, 0
        for i, turn in enumerate((2, 6)):
            dx, dy, frame = unpack_from(
                "<hhH", program, 0x12056 + 6 * direction + i * 6
            )
            if not terrain.blocked((x + dx) & 65535, (y + dy) & 65535):
                place(slot, x + dx, y + dy)
                slot[12] = (direction + turn) & 7
                return frame, True
            back_x += dx
            back_y += dy
        place(slot, x + back_x, y + back_y)
        slot[12] = (direction + 4) & 7
    return word(program, 0x1209A + slot[12]), bounce


def yellow(program, slot, previous, terrain, sx, sy, tick):
    # $4BC9. Each follower keeps a two-sample delay from its predecessor.
    if slot[3]:
        place(slot, word(slot, 16), word(slot, 18))
        put(slot, 16, word(slot, 20))
        put(slot, 18, word(slot, 14))
        put(slot, 20, word(previous, 4))
        put(slot, 14, word(previous, 8))
        frame = 0x21A4
    else:
        direction, side = slot[12], slot[13]
        x, y = (word(slot, 4) + sx) & 65535, (word(slot, 8) + sy) & 65535
        dx, dy = unpack_from("<hh", program, 0x12114 + 2 * direction)
        if terrain.blocked((x + dx) & 65535, (y + dy) & 65535):
            direction = (direction + program[0x12124 + side]) & 6
        else:
            x, y = (x + dx) & 65535, (y + dy) & 65535
        place(slot, x, y)
        dx, dy, turn = unpack_from("<hhH", program, 0x1212C + side * 12 + direction * 3)
        slot[12] = (
            direction
            if terrain.blocked((x + dx) & 65535, (y + dy) & 65535)
            else turn & 255
        )
        frame = 0x218C
    reverse = (slot[29] & 7).bit_count() % 2
    tick &= 6
    return frame + 3 * ((-tick if reverse else tick) & 6)


def red_frame(slot, orb):
    # The double helix is anchored for sixteen updates, then travels freely.
    if orb is not None:
        rear = word(slot, 20) & 0x8000
        place(slot, word(orb, 4) + (-80 if rear else 80), word(orb, 8))
        mask = 15
    else:
        put(slot, 4, word(slot, 4) + word(slot, 20))
        mask = 7
    return word(slot, 18) + 24 * (word(slot, 16) & mask)


def red_release(slot, terrain):
    rear = bool(word(slot, 20) & 0x8000)
    sign = -1 if rear else 1
    x, y = word(slot, 4), word(slot, 8)
    if span(terrain, x - sign * 72, y, range(0, 11 * sign, sign)):
        slot[22] = 255
    if slot[16] >= 7 and slot[22]:
        return False
    slot[16] += 1
    if slot[16] == 16:
        put(slot, 18, 0x259C if rear else 0x235C)
        put(slot, 12, 0x2674 if rear else 0x266C)
        put(slot, 4, x + sign * 16)
        put(slot, 16, 0)
        put(slot, 0, 0x4C6A)
    return True


def start_blue(slot, orb, straight):
    # Align to the centre of the tile before applying the scrolling delta.
    rear = bool(orb[10])
    if straight:
        slot[12] = 2 if rear else 0
    elif rear:
        slot[12] = (slot[12] + 4) & 7
    place(slot, (word(orb, 4) & ~7) + 4, (word(orb, 8) & ~7) + 4)
    put(slot, 0, 0x44BA if straight else 0x42DD)


def start_yellow(slot, orb):
    if orb[10]:
        slot[13] += 4
    x = (word(orb, 4) & ~7) + 2
    y = (word(orb, 8) & ~7) + 2
    place(slot, x, y)
    for offset in (16, 20):
        put(slot, offset, x)
    for offset in (14, 18):
        put(slot, offset, y)
    put(slot, 0, 0x479B)


def start_red(slot, rear, second):
    put(slot, 20, -8 if rear else 8)
    put(slot, 18, 0x241C if rear else 0x21DC)
    put(slot, 12, 0x2664 if rear else 0x265C)
    put(slot, 16, 0)
    put(slot, 10, 0x3A96 if second else 0x395A)
    put(slot, 0, 0x49CF)
