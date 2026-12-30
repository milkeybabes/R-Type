"""Force position history, free flight, docking and launch."""

from struct import pack_into, unpack_from
from .player import move


def word(data, offset):
    return unpack_from("<H", data, offset)[0]


def put(data, offset, value):
    pack_into("<H", data, offset, value & 65535)


def remember(force, history, x, y):
    # $3470, two 16-word rings. Read the sample following the newest one.
    for index, base, value in [(0x22, 0, y), (0x26, 32, x)]:
        cursor = (word(force, index) + 2) & 31
        put(force, index, cursor)
        put(history, base + cursor, value)
        put(force, index + 2, (cursor + 2) & 31)


def target(force, ship_x, history, recall):
    force[10] = 0
    if not force[0x12]:
        return False
    put(force, 0x2A, word(force, 4))
    force[0x34] = force[3]
    if word(force, 12):
        put(force, 0x3A, word(force, 12))
    if recall:
        force[11] = 1
    goal = 0x1A0 if ship_x >= 0x1F8 else 0x238
    if force[11]:
        goal = word(history, 32 + word(force, 0x24))
    put(force, 0x32, goal)
    if word(force, 4) < 0x120:
        put(force, 4, 0x128)
        put(force, 8, 0x100)
    return True


def drift(force, blocked, scroll):
    # $30B2. Different acceleration-free speeds in the two directions.
    x = word(force, 4)
    if blocked:
        put(force, 4, x + scroll)
    else:
        delta = word(force, 0x32) - x
        if delta < -2:
            move(force, 3, -0x140)
        elif delta >= 2:
            move(force, 3, 0x180)


def dock(force, ship_x):
    rear = int(word(force, 4) < ship_x)
    force[10] = force[0x14] = rear


def attached(force, x, y):
    put(force, 4, x + (-24 if force[10] & 1 else 24))
    put(force, 8, y)


def launch(force):
    put(force, 0x30, -0x900 if force[10] & 1 else 0x900)
    force[11] = 0


def projectile(force, recall):
    if recall:
        force[11] = 1
    force[10] = 0
    if force[0x12]:
        move(force, 3, unpack_from("<h", force, 0x30)[0])
        return True
    return False


def opening(force, terrain, layer, offset):
    # $2F01/$2FEF. Count rows to the first clear tile above and below.
    counts = []
    for step in (-256, 256):
        p = offset
        for distance in range(1, 65):
            p += step
            if layer == 0 and not 0x1000 <= p < 0x2E00:
                counts.append(None)
                break
            if not terrain.solid(layer, p):
                counts.append(distance)
                break
        else:
            counts.append(None)
        force[0x10 + len(counts) - 1] = (
            distance if counts[-1] is not None else distance - 1
        )
    above, below = counts
    if above is None and below is None:
        return 0
    if below is None or (above is not None and above < below):
        return 512
    return -512


def vertical(force, history, terrain):
    # $2EB4. Probe nine columns, starting eight pixels behind the Force.
    x, y = word(force, 4), word(force, 8)
    speed = 0
    for dx in range(-8, 57, 8):
        fg, bg = terrain.offsets(x + dx, y)
        if terrain.solid(0, fg):
            speed = opening(force, terrain, 0, fg)
            break
        if terrain.solid(1, bg):
            speed = opening(force, terrain, 1, bg)
            break
        if terrain.solid(0, fg + 256) or terrain.solid(0, fg - 256):
            speed = opening(force, terrain, 0, fg)
            break

    if speed:
        put(force, 12, speed)
        move(force, 7, speed)
    elif word(force, 12):
        # Clear the last avoidance direction only when the trailing edge is free.
        edge = 8 if force[13] & 128 else -8
        if not terrain.blocked(x, y + edge):
            put(force, 12, 0)
    elif force[11] or -4 <= x - word(force, 0x32) < 4:
        delta = word(history, word(force, 0x24)) - y
        if delta < -3 or delta >= 3:
            speed = -512 if delta < 0 else 512
            put(force, 12, speed)
            move(force, 7, speed)
    put(force, 8, min(376, max(152, word(force, 8))))
