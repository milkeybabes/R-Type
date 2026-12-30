"""Wave cannon. Gauge units, fire requests and release strength are separate."""

from bisect import bisect_right
from struct import pack, unpack_from


def strength(charge):
    # $27EA. Full damage tier is reached before the last gauge segment fills.
    return bisect_right((24, 48, 72, 80, 104), charge)


def gauge(program, charge):
    # $53D2. Two shaped ends and fifteen interior cells in foreground RAM.
    def tile(table, index):
        return unpack_from("<H", program, 0x10000 + table + 2 * index)[0]

    cells = [0x6B2] + [0x6AE] * 15 + [0x6BF]
    if charge <= 4:
        cells[0] = tile(0x2740, charge)
    elif charge >= 124:
        cells[1:16] = [0x6BA] * 15
        cells[-1] = tile(0x274A, charge - 124)
    else:
        full, fraction = divmod(charge - 4, 8)
        cells[1 : 1 + full] = [0x6BA] * full
        cells[1 + full] = tile(0x272E, fraction)
    return b"".join(pack("<HH", code, 0x8F) for code in cells)


def trigger(ship, held, pressed, released):
    if pressed:
        ship[0x18] = ship[0x78] = 1
    if released:
        ship[0x19] = strength(ship[0x1D])
        ship[0x1D] = 0
        return 0
    if held and ship[0x1D] < 128:
        ship[0x1D] += 2
        return ship[0x1D]
    return None


def request_shot(pressed, held, timer):
    # Downstream weapon handlers consume the request and manage the timer.
    if pressed:
        return timer, 1
    if held:
        timer = (timer + 1) & 255
        return timer, int(timer >= 63)
    return timer, 0
