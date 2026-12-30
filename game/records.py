"""World cabinet after the final life, 164F through 1D1A."""

from .force import word, put
from .heavy import elapsed
from . import object_pool

TABLE = 0x2F51
STRIDE = 11


def insert_score(r):
    """1846 compares most significant BCD bytes first. Old ties stay ahead."""
    source = 0x2F34 + 8 * bool(r[0x2F20])
    r[source + 3] &= 15
    score = r[source : source + 4]
    for index in range(10):
        p = TABLE + STRIDE * index
        if score[::-1] > r[p : p + 4][::-1]:
            end = TABLE + 10 * STRIDE
            r[p + STRIDE : end] = r[p : end - STRIDE]
            r[p : p + STRIDE] = score + b" " * 7
            return index + 1
    return 0


class Records:
    def show_ranking(self):
        r = self.r
        r[0x2FC4] = 0
        self.sparkle(23)
        self.sparkle(26)
        self.colour(8, 70)
        self.actors.boss_part(100, 0x1951, ((8, 0xCBA),))
        for rank in range(1, 11):
            self.actors.boss_part(4096, 0x1AA1, ((4, rank), (6, word(r, 8))))
        put(r, 20, 11)

    def score_page(self):
        """191B queues the subtotals earned on the current credit, then TOTAL SC."""
        r = self.r
        a = self.actors
        a.sound(40)
        r[0x2FC4] = 0
        a.boss_part(512, 0xFAE1)
        self.colour(5, 16)
        self.sparkle(23)
        for bank in (12, 13):
            self.colour(bank, bank)
        a.boss_part(100, 0x1951, ((8, 0xCCE),))
        first, last = r[0x2FCE + self.side], r[0x2FCD]
        put(r, 24, 0x2FDB + 64 * self.side + 4 * (first - 1))
        for row, stage in enumerate(range(first, last + 2)):
            total = stage > last
            put(r, 16, 0xDBC + 2 * row)
            put(r, 18, 0xD34 + 8 * (stage - 1))
            put(r, 20, 0x2FDB + 64 * self.side + 4 * (stage - 1))
            put(r, 22, 32 + 8 * row)
            put(r, 26, min(stage, last))
            a.boss_part(
                4096,
                0x188E,
                (
                    (32, word(r, 22)),
                    (34, a.table(word(r, 16))),
                    (36, 0xDB4 if total else word(r, 18)),
                    (38, self.lives_at + 5 if total else word(r, 20)),
                ),
            )
        self.state(0x1A0F, word(r, 22) + 32)

    def score_line(self, slot, o):
        """1C8E waits for its row, then 1CEB writes one tile per update."""
        if word(o, 0) == 0x188E:
            if not elapsed(o, 32):
                return
            src = 65536 + word(o, 36)
            last = word(o, 38)
            digits = self.r[last - 3 : last + 1][::-1].hex()[1:].encode()
            # 1D1B blanks up to six leading zeroes. 1CCD also clears a
            # leading ASCII zero, but stops on the first 11 tile.
            digits = digits[:-1].lstrip(b"0").rjust(6, b"\x11") + digits[-1:]
            o[48:64] = self.rom.program[src : src + 8] + b" " + digits
            put(o, 40, slot + 48)
            put(o, 36, 16)
            put(o, 0, 0x18EB)
            return
        self.cell(word(o, 34), self.r[word(o, 40)], 6)
        put(o, 34, word(o, 34) + 4)
        put(o, 40, word(o, 40) + 1)
        if elapsed(o, 36):
            object_pool.recycle(self.r, slot)

    def passing_ships(self, slot, o):
        """FEE1 may call the ordinary flyer allocator every eighth update."""
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
        elif not self.actors.tick & 7:
            draw = self.actors.random_word() >> 1
            if draw & 32:
                self.actors.spawn_opening_enemy(o, 0x5D6D, 0x6C00 | (draw & 15))

    def name_prompt(self):
        a = self.actors
        a.boss_part(256, 0x1951, ((8, 0xCE0),))
        a.boss_part(256, 0x1A51, ((8, 0xCFA), (10, word(self.r, 8))))
        put(self.r, 10, 2048)
        put(self.r, 12, 0)
        put(self.r, 14, 0)
        self.state(0x1A55, 36)

    def finish_name(self):
        self.actors.sound(42)
        self.state(0x1BD7, 64)

    def edit_name(self):
        """1A60. Position, alphabet index and direction repeat are separate words."""
        r = self.r
        a = self.actors
        pos, index = word(r, 12), word(r, 14)
        if pos == 7:
            self.finish_name()
            return
        dst = a.table(0xB7E + 2 * pos)
        if elapsed(r, 10):
            self.cell(dst, 45, 8)
            self.finish_name()
            return
        tile = self.rom.program[0x10B5C + index]
        self.cell(dst, tile, 13 if a.tick & 8 else 12)
        pressed = r[0x2F23]
        if pressed & 0xC0:
            a.sound(65)
            base = TABLE + STRIDE * (word(r, 8) - 1) + 4
            if index == 33:  # colon tile ends the name on the next tick
                put(r, 10, 1)
                return
            if index == 32:
                self.cell(dst, 45, 5)
                pos = max(0, pos - 1)
                r[base + pos] = 32
            else:
                self.cell(dst, tile, 5)
                r[base + pos] = 32 if tile == 45 else tile
                pos += 1
            put(r, 12, pos)
            put(r, 14, 0)
            return
        direction = pressed & 3
        if not direction and r[0x2F21] & 3:
            put(r, 16, word(r, 16) + 1)
            if word(r, 16) >= 12:
                direction = r[0x2F21] & 3
        if direction:
            put(r, 16, 0)
            a.sound(64)
            put(r, 14, (index + (1 if direction & 1 else -1)) % 34)
        elif r[0x2052] & 3:
            self.cell(dst, 45, 8)
            self.finish_name()

    def return_to_title(self):
        if word(self.r, self.lives_at) or word(self.r, 0x2F32 + 8 * (1 - self.side)):
            self.next_turn()
            return
        self.r[0x2F1F:0x2F21] = bytes(2)
        self.waiting = True
        self.state(0xB6C)

    def offer_continue(self):
        r = self.r
        r[0x2FC4] = 255
        if word(r, 0x2F2B) & 0x1000 or r[0x2F42 + self.side] >= 2:
            self.state(0x1658)
            return
        self.colour(5, 0)
        self.colour(6, 0)
        self.state(0x16E2)

    def continue_screen(self):
        self.video[0x10000:0x14000] = b"\xa0\x0f\0\0" * 4096
        self.block(0xE06)
        self.block(0xE1C)
        self.r[0x2FC4] = 0
        self.sparkle(17)
        self.actors.fade(0x2DF4, 5, 16, 1)
        self.block(0x1086)
        put(self.r, 18, 48)
        put(self.r, 20, 18)
        self.state(0x172A)

    def continue_tick(self, pc):
        r = self.r
        if pc == 0x172A and self.credits:
            self.block(0xE38)
            self.state(0x176E)
            return
        digit = word(r, 20)
        if digit != 18:
            if pc == 0x172A and r[0x2052] & 3:
                self.return_to_title()
                return
            if pc == 0x176E and r[0x2042] & 3:
                self.credits -= 1
                r[0x2F06] = int(str(self.credits), 16)
                # 15E2 subtracts one life on the following update.
                put(r, self.lives_at, word(r, 0x2F14) + 1)
                r[0x2FCE + self.side] = r[0x2FCD]
                r[self.lives_at + 2 : self.lives_at + 6] = bytes(4)
                base = 0x2FD8 + 64 * self.side
                r[base : base + 64] = bytes(64)
                put(r, 0x2F46 + 2 * self.side, 0x86B7 if r[0x2F2B] & 8 else 0x86CF)
                self.state(0x15E2, 1)
                return
        if elapsed(r, 18):
            if digit == 65534:
                self.return_to_title()
                return
            p = 0xDDE + 2 * digit
            self.actors.sound(self.actors.table(p + 2) & 255)
            self.block(self.actors.table(p))
            put(r, 18, 62)
            put(r, 20, digit - 2)
        if not word(r, 22) & 7:
            if not word(r, 0x2F0C):
                self.block(0x878C)
                return
            self.block(0x87B0)
            for i, c in enumerate(f"{self.credits:02d}"):
                self.cell(0x2B98 + 4 * i, ord(c), 5)

    def records_tick(self, pc):
        r = self.r
        if pc == 0x164F:
            if elapsed(r, 30):
                r[0x2FC4] = 1
                rank = insert_score(r)
                put(r, 8, rank)
                if rank:
                    self.state(0x18F9)
                else:
                    self.offer_continue()
        elif pc == 0x18F9:
            self.blank()
            self.state(0x1915, 8)
        elif pc == 0x1915:
            if elapsed(r, 30):
                self.score_page()
        elif pc == 0x1A0F:
            if elapsed(r, 30):
                self.name_prompt()
        elif pc == 0x1A55:
            if elapsed(r, 30):
                self.state(0x1A60)
        elif pc == 0x1A60:
            self.edit_name()
        elif pc == 0x1BD7:
            if (word(r, 30) < 56 and r[0x2042] & 3) or elapsed(r, 30):
                r[0x2FC4] = 1
                self.actors.sound(41)
                self.state(0x1BFB)
        elif pc == 0x1BFB:
            r[0x2FC4] = 0
            self.blank()
            self.state(0x1C17, 16)
        elif pc == 0x1C17:
            if elapsed(r, 30):
                self.show_ranking()
                self.state(0x1C78, 256)
        elif pc == 0x1C78:
            if r[0x2052] & 3 or elapsed(r, 30):
                self.offer_continue()
        elif pc == 0x1658:
            self.return_to_title()
        elif pc == 0x16E2:
            self.continue_screen()
        elif pc in (0x172A, 0x176E):
            self.continue_tick(pc)
        else:
            raise RuntimeError(f"Unknown ranking callback {pc:04X}")
        return True

    @property
    def panel_hint(self):
        pc = word(self.r, 0) + 1024
        if 0x18F9 <= pc <= 0x1BD7:
            return "Initials | Left / Right select   Ctrl enter   1 finish"
        if 0x1BFB <= pc <= 0x1C78:
            return "Ranking | 1 skip"
        if 0x16E2 <= pc <= 0x176E:
            return "Continue | 5 credit   1 start"
        return ""

    def score_demo(self):
        """Opt-in test fixture. Use the real first death and the live table."""
        for tick in range(801):
            self.tick(panel=4 if 501 <= tick < 505 else int(540 <= tick < 545))
        self.r[0x2F32] = 1
        self.r[0x2F34:0x2F38] = self.r[0x2FD8:0x2FDC] = bytes.fromhex("50 34 12 00")
        for _ in range(2000):
            self.tick()
            if word(self.r, 0) + 1024 == 0x1915:
                return
        raise RuntimeError("The test credit did not reach the score table")
