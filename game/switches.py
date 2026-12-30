"""Active-high representation after the V30 inverts input port 4."""

from .force import word, put


def configure(r, p, dip):
    put(r, 0x2F2B, dip)
    raw = dip ^ 65535
    r[0x2F1B] = (dip >> 9) & 1
    put(r, 0x2F14, p[0x10400 + (raw & 3)])
    put(r, 0x2F16, p[0x10404 + ((raw >> 2) & 3)])
    if dip & 1024:
        offsets = (0x10408 + 4 * ((raw >> 4) & 3), 0x10418 + 4 * ((raw >> 6) & 3))
    else:
        offsets = (0x10428 + 4 * ((raw >> 4) & 15),) * 2
    for i, src in enumerate(offsets):
        put(r, 0x2F0C + 2 * i, word(p, src))
        put(r, 0x2F08 + 2 * i, word(p, src + 2) + (22 * i if not dip & 1024 else 0))


def scan_coins(r, panel, credits):
    """095E interleaves the two coin inputs in a single shift register."""
    if not word(r, 0x2F0C):
        return 2, 0
    awards = 0
    for chute in range(2):
        r[0x2F04] = ((r[0x2F04] << 1) | ((panel >> (2 + chute)) & 1)) & 255
        if r[0x2F04] & 0x55 != 5:
            continue
        r[0x2F00 + chute] = (r[0x2F00 + chute] + 1) & 255
        bank = chute if r[0x2F2C] & 4 else 0
        r[0x2F02 + bank] += 1
        price = 0x2F0C + 2 * bank
        if r[0x2F02 + bank] == r[price + 1]:
            r[0x2F02 + bank] = 0
            credits += r[price]
            awards += 1
    if panel & 16:
        r[0x2F05] += 1
        if r[0x2F05] >= 31:
            r[0x2F05] = 0
            credits += 1
            awards += 1
    else:
        r[0x2F05] = 28
    return min(99, credits), awards
