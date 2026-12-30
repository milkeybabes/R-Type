"""Shared plane-A addresses, path lists and rendezvous logic."""

from struct import unpack_from, pack
from .force import word, put

PLANE = 0xD0000
BLOCK = 0x9F6
EMPTY = 0xFA0


def foreground(x, y, scroll):
    """$226C. The carry from adding the column is masked after addition."""
    col = 0x1020 + ((scroll >> 1) & 0xFC)
    col += (((x + (scroll & 7) - 0x140) & 65535) >> 1) & 0xFFFC
    row = max(0, 383 - y) & ~7
    return ((col & 0x10FF) + (row << 5)) & 0x3FFF


def square(offset):
    """$2B36 / $94E0. Right uses BL alone, down wraps at 16 KiB."""
    right = (offset & 0x3F00) | ((offset + 4) & 255)
    return offset, right, (right + 256) & 0x3FFF, (offset + 256) & 0x3FFF


def nozzle(program, direction):
    return unpack_from("<hh", program, 0x12D90 + direction * 4)


def change_cell(cpu, offset, build=False):
    return edit_cell(cpu.mem_read, cpu.mem_write, offset, build)


def edit_cell(read, write, offset, build=False):
    address = PLANE + offset
    code = word(read(address, 2), 0) & 0xFFF
    if code != (EMPTY if build else BLOCK):
        return False
    write(address, pack("<HH", BLOCK, 0x82) if build else pack("<HH", EMPTY, 0))
    return True


def count_breaks(cpu, count):
    if count:
        old = cpu.mem_read(0x42F30, 1)[0]
        cpu.mem_write(0x42F30, bytes([(old + count) & 255]))


def turn_toward(x, y, px, py, direction):
    """$93DA. Horizontal travel has a wider alignment window."""
    if direction & 2:
        if ((y + 4 - py) & 65535) < 8:
            return int(x >= px)
    elif ((x + 16 - px) & 65535) < 32:
        return 2 + int(y >= py)
    return None


def rendezvous(obj):
    """$AD82. Finished members count as ready at every later barrier."""
    finished = word(obj, 48)
    ready = (finished | word(obj, 50)) == 7
    put(obj, 52, int(ready))
    if ready:
        put(obj, 50, 0)
    if finished & 7 != 7:
        return False
    put(obj, 54, 256)
    put(obj, 0, 0xA9C1)
    return True


def load_leg(program, obj):
    """$B40C. Switch lists at $8000. Zero in the pointer list means done."""
    cursor = (word(obj, 18) + 6) & 65535
    put(obj, 18, cursor)
    if word(program, 0x10000 + cursor) == 0x8000:
        index = word(obj, 16)
        cursor = word(program, 0x10000 + index + 2)
        if not cursor:
            put(obj, 56, 0x200)
            put(obj, 58, 0)
            put(obj, 40, word(obj, 40) + 1)
            return False
        put(obj, 16, index + 2)
        put(obj, 18, cursor)
    vx, vy, duration = unpack_from("<hhH", program, 0x10000 + cursor)
    put(obj, 56, 2 * vx)
    put(obj, 58, 2 * vy)
    put(obj, 60, duration >> 1)
    return True
