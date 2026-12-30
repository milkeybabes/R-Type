"""Packed decimal points, stage subtotal and extra lives."""

from .force import word, put


def decimal(data, index):
    return int(data[index : index + 4][::-1].hex())


def award(ram, program, pointer):
    """ram begins at $2F00. Return True when an extra life sound is due."""
    player = int(bool(ram[0x20]))
    score = 0x34 + 8 * player
    subtotal = 0xD8 + 64 * player + 4 * (ram[0xCD] - 1)
    points = decimal(program, 0x10000 + pointer)
    for index in (score, subtotal):
        total = min(9999999, decimal(ram, index) + points)
        ram[index : index + 4] = bytes.fromhex(f"{total:08d}")[::-1]
    cursor = 0x46 + 2 * player
    high = 0x10000 + word(ram, cursor)
    if bytes(ram[score : score + 4])[::-1] > program[high - 3 : high + 1][::-1]:
        put(ram, cursor, word(ram, cursor) + 4)
        lives = word(ram, score - 2)
        if lives != 65535:
            put(ram, score - 2, lives + 1)
            return True
    return False
