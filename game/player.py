"""R-9 active flight, $246C–25DF. Y increases upwards. Positions have 8 fraction bits."""

from struct import unpack_from, pack_into


def velocities(program):
    offsets = unpack_from("<5H", program, 0x111B0)
    return [
        [unpack_from("<hh", program, 0x10000 + offset + 4 * d) for d in range(16)]
        for offset in offsets
    ]


def move(slot, offset, velocity):
    fixed = int.from_bytes(slot[offset : offset + 3], "little")
    fixed = (fixed + velocity) & 0xFFFFFF
    slot[offset : offset + 3] = fixed.to_bytes(3, "little")
    return fixed >> 8


def steer(ship, buttons, speeds, scripted=False):
    speed = min(ship[0x16], 4)
    ship[0x16] = speed
    dx, dy = speeds[0 if scripted else speed][buttons & 15]
    x = move(ship, 3, dx)
    y = move(ship, 7, dy)
    # Clamps overwrite only the integer part. Keep the fractional phase.
    if x < 0x15C:
        x = 0x15C
        buttons &= ~2
    if x >= 0x2A0:
        x = 0x2A0
        buttons &= ~1
    if y < 0x9A:
        y = 0x9A
        buttons &= ~4
    if y >= 0x174:
        y = 0x174
        buttons &= ~8
    pack_into("<H", ship, 4, x)
    pack_into("<H", ship, 8, y)
    pack_into("<4H", ship, 0x38, x - 7, x + 8, y - 1, y + 6)
    return buttons


def bank(angle, buttons):
    if buttons & 8 and angle:
        angle -= 1
    if buttons & 4 and angle != 39:
        angle += 1
    if not buttons & 12:
        angle += (angle < 20) - (angle > 20)
    return angle


def autopilot(x, y, mode):
    tx, ty = (0x200, 0xE0) if mode == 255 else (0x190, 0x100)
    horizontal = (1 if x < tx else 2) if abs(x - tx) >= 4 else 0
    vertical = (8 if y < ty else 4) if abs(y - ty) >= 4 else 0
    return horizontal | vertical
