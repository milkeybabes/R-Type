"""Controlled grants for the native viewer and board comparison."""

from .force import word, put

LAST = 1610


def position(r, rear=False):
    put(r, 100, word(r, 36) + (-4 if rear else 4))
    put(r, 104, word(r, 40))


def prepare(r, f, rear=False, level=3, missiles=False):
    if 726 <= f < 726 + level:
        r[0x37] = 1
    if missiles and f == 731:
        r[0x35] = 1
    if f == 733:
        position(r, rear)
    if f in (735, 875, 1015, 1155):
        r[0x3C] = 2 * ((f - 735) // 140)
    if f == 1080:
        r[0x33] = 2
    fire = 128 if f % 20 < 3 else 0
    move = 0 if f < 743 else (1, 8, 2, 4)[(f // 24) % 4]
    return fire | move | (64 if f in (1311, 1364) else 0)


def step(game):
    if game.number >= LAST:
        game.reset()
    game.tick(prepare(game.r, game.number + 1))
