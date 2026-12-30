"""Shared stage eight data readers for the native and comparison paths."""

from struct import unpack_from
from .force import word, put
from .geometry import contact
from .player import move


def schedule(program):
    address = 0x16416
    while word(program, address) != 0x8000:
        age, callback = unpack_from("<HH", program, address)
        yield address, age, callback + 0x400
        address += 4


def gun_spec(program, command):
    return (
        704,
        156 if command & 16 else 372,
        word(program, 0x1943C + 2 * (command & 15)),
    )


def core_contact(program, obj, bounds):
    """$C4EC. Compare the Force rectangle before moving the drawing origin."""
    put(obj, 4, 652)
    put(obj, 8, 256)
    edges = unpack_from("<hhhh", program, 0x164B4)
    if not contact(652, 256, edges, bounds, 0)[0]:
        return False
    put(obj, 56, word(obj, 56) + 1)
    put(obj, 4, 620)
    put(obj, 8, 284)
    return True


def patch_cells(program, source, dest, mouth):
    """$C744 and $C839. Both use a byte-wide horizontal address."""
    width, height = (8, 8) if mouth else (7, 6)
    for row in range(height):
        for col in range(width):
            offset = (dest & 0xFF00) + 256 * row + ((dest + col * 4) & 255)
            tile = word(program, 0x10000 + source)
            attr = word(program, 0x10002 + source) if mouth else 0x81
            yield offset, tile, attr
            source += 4 if mouth else 2


def formation_step(program, obj):
    """$FF53. Change the cursor now, but finish this step on the old record."""
    cursor = word(obj, 16)
    age = word(obj, 18) + 1
    put(obj, 18, age)
    vx, vy, sprite, until = unpack_from("<hhHH", program, 0x10002 + cursor)
    if age >= until:
        put(obj, 16, cursor + 8)
    move(obj, 3, vx)
    move(obj, 7, vy)
    return sprite


def countdown(obj, offset):
    put(obj, offset, word(obj, offset) - 1)
    return word(obj, offset)


def demo_input(tick):
    """Protected direct start. Only panel and joystick inputs are scripted."""
    panel = 4 if 210 <= tick < 215 else 1 if 245 <= tick < 250 else 0
    if tick <= 4000:
        buttons = 128 if tick % 12 < 6 else 0
    elif tick <= 4005:
        buttons = 4
    else:
        buttons = 64 if tick in (4020, 5324) else 0
    return buttons, panel
