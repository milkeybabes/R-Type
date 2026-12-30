"""Shared native collision and damage rules."""

from .force import word, put
from .geometry import contact


def resolve(
    obj,
    slot,
    ram,
    edges,
    tick,
    simple=False,
    lock=True,
    scratch=None,
    ship=True,
    panel=False,
    force_contact=True,
):
    """One pass in hardware order. Simple objects short circuit on a kill."""
    x, y = word(obj, 4), word(obj, 8)
    if x >= (0x2B0 if panel else 0x2B4):
        return False

    def hit(i):
        return contact(x, y, edges, ram, i)[0]

    def active(group):
        return next((i for i in group if ram[i + 1] and hit(i)), None)

    def damage(amount=1):
        obj[31] = (obj[31] + amount) & 255

    if ship and not ram[0x57] and hit(0x56):
        ram[0x57] = 1
    if panel != "armour" and any(
        map(hit, (0x76, 0x136, 0x156) if force_contact else (0x136, 0x156))
    ):
        if simple:
            return True
        if not tick & 15:
            damage()
    for i in (0xF6, 0x116):
        if hit(i):
            cost = 1 if simple else obj[47] - obj[31]
            if cost < 0:
                if scratch is not None:
                    scratch[0] = obj[31]
                return False
            ram[i + 1] = (ram[i + 1] + cost) & 255
            if simple:
                return True
            damage(ram[i])
            break
    missile = active((0xB6, 0xD6))
    if missile:
        ram[missile + 1] = 0
        if simple:
            return True
        damage()
    elif lock:
        # $F907 records a target and explicitly CLEARS carry.
        for i, other in ((0xA8, 0xD4), (0xC8, 0xB4)):
            if not word(ram, i + 12):
                if word(ram, other) == slot:
                    break
                if hit(i):
                    put(ram, i + 12, slot)
                    break
    pellet = active((0x4D6, 0x4F6, 0x516))
    if pellet:
        if not simple:
            damage()
            if obj[47] < ram[pellet + 1]:
                return False
        ram[pellet + 1] = 0
        if simple:
            return True
    shot = active(range(0x176, 0x476, 32))
    if shot:
        if simple:
            return True
        if scratch is not None:
            scratch[0] = obj[31]
        remaining = obj[47] - obj[31]
        if remaining >= 0:
            damage(ram[shot + 1])
            if remaining >= ram[shot + 1]:
                ram[shot + 1] = 0
    return False
