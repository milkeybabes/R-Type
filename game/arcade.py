"""World cabinet from power-on. PCs here include the 0400 code segment base."""

from collections import Counter
from .cabinet import Cabinet
from .campaign import TwoStages
from .force import word, put
from . import object_pool, player
from .heavy import elapsed
from .scoring import decimal
from .records import Records


def check_ram(size, width, bits):
    """Exercise a logical RAM bank. Host hardware faults are outside this model."""
    bank = bytearray(size)
    for bit in range(bits):
        pattern = (1 << bit).to_bytes(width, "little")
        bank[:] = pattern * (size // width)
        if bank.count(pattern) != size // width:
            raise ValueError("RAM test failed")
    sequence = bytes(range(256)) * (size // 256)
    bank[:] = sequence
    if bank != sequence:
        raise ValueError("Address test failed")


from .service import Diagnostics
from .switches import configure, scan_coins

# New-game positions only. Like the comparison hook at 12CC, leave
# the restart and stage transition readers in control after purchase.
START_MARKERS = (0x0600, 0x1500, 0x1F80, 0x2A00, 0x3480, 0x3F00, 0x4980, 0x5400)


class Arcade(Diagnostics, Records, Cabinet):
    def __init__(self, rom, protected=False, *, dip=4, start_stage=1):
        self.start_marker = START_MARKERS[start_stage - 1]
        self.dip = dip
        self.service = bool(dip & 32768)
        super().__init__(rom, protected, second_loop=True)
        for routine, pcs in (
            (self.passing_ships, (0xFEE1,)),
            (self.score_line, (0x1C8E, 0x1CEB)),
            (self.logo, (0xDF9, 0xE63)),
            (self.caption, (0x1071, 0x1088, 0x1D51, 0x1D92, 0x1E51, 0x1DD3)),
            (self.ranking, (0x1EA1, 0x1F3E)),
            (self.cue, (0xE71, 0xE7C)),
        ):
            self.actors.routes.update(dict.fromkeys(pcs, routine))

    def reset(self):
        # Opening.__init__ calls reset. Cold boot needs neither gameplay snapshot.
        self.ports.clear()
        self.number = -1
        self.calls = Counter()
        self.last = float("inf")
        self.r[:] = bytes(len(self.r))
        self.video[:] = bytes(len(self.video))
        self.sprites = self.video[:1024]
        self.playfield = self.status = (0, 0, 0, 0)
        self.map_start = [0, 0]
        self.scroll = [0, 0]
        self.columns = [None, None]
        self.fill_tick = None
        self.actors.ending_complete = self.actors.ship_tally = False
        self.actors.score_wait = 0
        self.actors.collapse_started = None
        self.practice_dock = False
        self.waiting = True
        self.completed = self.game_over = False
        self.checksum = 0
        self.credit_screen_due = False
        self.credits = self.previous_panel = 0
        self.streaming = False

    def title_screen(self):
        if self.number >= 0:
            score = self.r[0x2F4D:0x2FBF]
            credits = self.credits
            self.reset()
            self.seed()
            self.number = 169
            self.r[0x2F4D:0x2FBF] = score
            self.credits = credits
            self.r[0x2F06] = int(str(credits), 16)

    def seed(self):
        r = self.r
        put(r, 0, 0x6A0)
        for i in range(94):
            put(r, 0x2054 + 2 * i, 0x5C0 + i * 64)
        put(r, 0x2EE2, 188)
        for i in range(16):
            r[0x2114 + 2 * i] = 255
        configure(r, self.rom.program, self.dip)
        r[0x2F28:0x2F2B] = bytes((5, 1, 3))
        r[0x2F51:0x2FBF] = self.rom.program[0x107AC:0x1081A]
        r[0x2F4D:0x2F51] = r[0x2F51:0x2F55]
        put(r, 0x3060, 0x55E8)

    def power(self):
        # V30 reference ticks pace the tests. Python executes each bank at once.
        t = self.number
        p = self.rom.program
        if t == 0:
            self.checksum = (sum(p[:-2]) + word(p, len(p) - 2)) & 65535
        if t == 45:
            for spec in [
                (16384, 1, 8),
                (16384, 2, 16),
                (16384, 2, 16),
                (16384, 2, 16),
                (32768, 1, 8),
                (32768, 1, 8),
                (1024, 2, 16),
                (3072, 2, 5),
                (3072, 2, 5),
            ]:
                check_ram(*spec)
        if t in (130, 131, 132):
            for ch in range(3):
                start = 0xC000 + 1024 * ch
                self.video[start : start + 512 : 2] = bytes([(1, 8, 0)[t - 130]]) * 256
        if t == (121 if self.service else 133):
            for src, base, count in ((0x1EE0C, 0xC000, 9), (0x1EEAE, 0x8000, 3)):
                for j in range(count):
                    dst = base + word(p, src)
                    self.video[dst : dst + 32 : 2] = p[src + 2 : src + 18]
                    src += 18
            for src in (0x1EB1E, 0x1EB34 if not self.checksum else 0x1EB29):
                # Each record ends with a dollar sign. Spaces leave the cell clear.
                for i, c in enumerate(p[src + 4 : p.index(b"$", src + 4)]):
                    if c != 32:
                        self.cell(word(p, src) + 4 * i, c, word(p, src + 2))
        if t == 169 and not self.checksum:
            self.seed()

    def tick(self, buttons=0, panel=0):
        if self.number < 1 and panel & 32:
            self.service = True
        if self.service:
            self.diagnostic_tick(buttons, panel)
            return
        if self.game_over or self.completed:
            self.title_screen()
        if self.number < 169 or self.checksum:
            self.sound_commands.clear()
            self.number += 1
            self.power()
            return
        r = self.r
        self.credits, awards = scan_coins(r, panel, self.credits)
        r[0x2F06] = int(str(self.credits), 16)
        put(r, 0x2042, panel)
        put(r, 0x2044, self.dip)
        for _ in range(awards):
            self.actors.sound(99)
        if self.dip & 0x2000:
            starts = panel & 3
            stop = bool(
                starts == 2
                or (starts == 0 and r[0x2F1C])
                or (starts == 3 and not r[0x2EB4] & 1)
            )
            r[0x2F1C] = int(stop)
            if stop:
                self.sound_commands.clear()
                put(r, 0x2EB4, word(r, 0x2EB4) + 1)
                return
        r[0x2F1A] = bool(self.dip & 256) ^ bool(self.side and not r[0x2F1B])
        # 0567 substitutes only the joystick byte, before the edge detector.
        if word(r, 0) == 0xA8B:
            cursor = word(r, 0x308A)
            buttons = self.rom.program[16 * word(r, 0x3088) + cursor]
            put(r, 0x308A, (cursor + 1) & 2047)
            put(r, 0x2044, word(r, 0x2044) & 0xB7FF)
        was_waiting = self.waiting
        TwoStages.tick(self, buttons, panel)
        if self.waiting and self.streaming and self.number == self.entered:
            self.video[0x10060:0x100A4] = b"\xa0\x0f\0\0" * 17
        if was_waiting:
            self.sound_commands[:] = [
                c
                for c in self.sound_commands
                if not c or c == 99 or (r[0x2F2B] & 4 and c >= 34)
            ]

    def tiles(self, x, y):
        if self.credit_screen_due:
            self.credit_screen_due = False
            r = self.r
            self.blank()
            for p in (0xA88, 0xAA6, 0xAD0):
                self.block(p)
            if word(r, 0x2F0C):
                self.block(0xAC4, word(r, 0x2F08))
                self.block(0xACA, word(r, 0x2F0A))
            return
        if self.streaming:
            super().tiles(x, y)
        if self.streaming and self.number == self.entered + 1:
            self.restore_hud()
        if not self.streaming or self.r[0x2FBF]:
            return
        # 1525 refreshes both legends every sixteen game updates. Shared
        # cabinets blink the active player's legend for half of each cycle.
        if self.waiting:
            if self.number != self.entered + 1:
                return
        elif word(self.r, 0) != 0x10FA or self.actors.tick & 15:
            return
        blink = self.dip & 512 and self.actors.tick & 16 and not self.waiting
        left = 0x18744 if blink and not self.side else 0x18734
        right = 0x18724 if self.r[0x2F1F] and not (blink and self.side) else 0x18744
        for offset, source in ((0x12C, left), (0x1A4, right)):
            self.mem_write(0xD0000 + offset, self.rom.program[source : source + 16])

    def cell(self, dst, c, attr):
        put(self.video, 65536 + dst, c)
        put(self.video, 65538 + dst, attr)

    def blank(self):
        self.streaming = False
        self.scroll = [0, 0]
        self.r[0x2EC0:0x2ED0] = bytes(16)
        self.video[65536:0x14000] = self.video[0x18000:0x1C000] = b"\xa0\x0f\0\0" * 4096

    def colour(self, bank, value):
        self.actors.fade(0x2DF4, bank, value, 0)
        put(self.r, 0x2DF8 + bank * 12, 0)

    def dark(self):
        for i in range(15):
            put(self.r, 0x2DF4 + 12 * i, 0x8000)
            put(self.r, 0x2DF8 + 12 * i, 0)

    def sparkle(self, cmd):
        ptr = self.actors.boss_part(0xFF00, 0xFBED)
        if ptr:
            p = 0x1989C + cmd * 16
            self.r[ptr + 32 : ptr + 44] = self.rom.program[p : p + 12]
            put(self.r, ptr + 44, self.actors.random_word() * 4)

    def letters(self):
        table = self.actors.table
        self.r[0x2F1D] = 0
        for i in range(7):
            p = 0x8C4 + 10 * i
            path = table(p)
            self.actors.boss_part(
                263 - i,
                0x9F9,
                (
                    (4, table(p + 2)),
                    (8, table(p + 4)),
                    (32, table(p + 6)),
                    (34, table(p + 8)),
                    (16, path + 6),
                    (18, table(path)),
                    (20, table(path + 2)),
                    (22, table(path + 4)),
                ),
                94,
            )

    def logo(self, slot, o):
        a = self.actors
        if word(o, 0) == 0x9F9:
            player.move(o, 3, a.signed(o, 18))
            player.move(o, 7, a.signed(o, 20))
            a.draw(o, word(o, 32), 2)
            if not self.r[0x2F1D] and not self.credits:
                if not elapsed(o, 22):
                    return
                p = word(o, 16)
                if a.table(p) != 0x8000:
                    for i in (0, 2, 4):
                        put(o, 18 + i, a.table(p + i))
                    put(o, 16, p + 6)
                    return
            end = word(o, 34)
            put(o, 4, a.table(end + 2))
            put(o, 8, a.table(end + 4))
            put(o, 0, 0xA63)
        if self.r[0x2F1D]:
            a.remove(slot)
        else:
            a.draw(o, word(o, 32), 2)

    def caption(self, slot, o):
        pc = word(o, 0) + 1024
        if pc in (0x1071, 0x1088):
            if self.r[0x2FC4]:
                object_pool.recycle(self.r, slot)
            elif elapsed(o, 2):
                put(o, 0, 0x1992 if pc == 0x1071 else 0x1951)
        elif pc in (0x1D51, 0x1D92, 0x1E51):
            p = word(o, 8)
            for i in (0, 2, 4):
                put(o, 16 + i, self.actors.table(p + i))
            src = 65536 + (word(o, 22) if pc == 0x1D92 else p + 6)
            n = word(o, 20)
            o[32 : 32 + n] = self.rom.program[src : src + n]
            if pc == 0x1E51:
                put(o, 46, self.actors.table(0xD1E + word(o, 10) * 2))
            put(o, 22, slot + 32)
            put(o, 0, 0x19D3)
        else:
            for _ in range(3):
                self.cell(word(o, 16), self.r[word(o, 22)], word(o, 18))
                put(o, 16, word(o, 16) + 4)
                put(o, 22, word(o, 22) + 1)
                if elapsed(o, 20):
                    break
            if not word(o, 20) or self.r[0x2FC4]:
                object_pool.recycle(self.r, slot)

    def ranking(self, slot, o):
        table = self.actors.table
        if word(o, 0) == 0x1AA1:
            i = word(o, 4) - 1
            p = 0x2F51 + 11 * i
            put(o, 16, table(0xBA2 + 2 * i))
            put(o, 18, 7 if word(o, 6) == i + 1 else 6)
            put(o, 20, 17)
            put(o, 14, table(0xBB6 + i * 2))
            o[38:48] = f"{decimal(self.r,p):7d}".replace(" ", "\x11").encode() + b"   "
            o[48:56] = self.r[p + 4 : p + 12]
            put(o, 22, slot + 38)
            put(o, 6, table(0xB8E + 2 * i))
            put(o, 0, 0x1B3E)
        elif self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
        elif elapsed(o, 6):
            for i in range(12):
                self.cell(
                    word(o, 16) - 0x120 + (i // 6) * 256 + i % 6 * 4,
                    table(word(o, 14) + i * 2),
                    8,
                )
            put(o, 0, 0x19D3)

    def cue(self, slot, o):
        if word(o, 0) == 0xA71:
            put(o, 16, 576)
            put(o, 0, 0xA7C)
        elif elapsed(o, 16):
            self.actors.sound(39)
            object_pool.recycle(self.r, slot)

    def state(self, pc, timer=None):
        put(self.r, 0, pc - 1024)
        if timer is not None:
            put(self.r, 30, timer)

    def enter(self, demo):
        r = self.r
        a = self.actors
        r[0x2FC0:0x2FC5] = bytes(5)
        r[0x2F2D] = 0
        hud = self.video[65536:66048]
        self.blank()
        if not demo:
            self.video[65536:66048] = hud
        self.streaming = True
        self.entered = self.number
        if demo:
            sel = word(r, 0x308C)
            put(r, 0x3088, a.table(0x86A + 2 * sel))
            put(r, 0x308A, 0)
            p = 0x87C2 + 14 * sel
            for k in (0x2F38, 0x2F4B):
                put(r, k, a.table(p))
            r[0x2F4A] = 0
            for i in range(2):
                self.map_start[i] = a.table(p + 2 + i * 2) // 10 * 8
                put(r, 0x2EEC + 8 * i, a.table(p + 6 + i * 2))
                put(r, 0x2EF0 + 8 * i, 0)
            self.columns = [None, None]
            self.fill_tick = self.number
            self.load_colours(a.table(0x8C20 + 2 * (a.table(p + 10) & 15)))
            r[0x2FCD] = a.table(p + 12) & 255
            a.boss_part(65534, 0xF44E, ((16, 128),))
        ptr = 0xB993
        while a.table(ptr) != word(r, self.lives_at + 6):
            ptr += 4
        put(r, 0x2EFE, ptr)
        if not demo:
            self.change_stage(a.table(ptr + 2) & 31)
        a.boss_part(256, 0xF44E, ((16, 128),))
        r[16] = 1 if demo else 2
        if demo:
            a.boss_part(768, 0xA71)
            self.state(0xE8B, 0)
            r[0x2F28:0x2F2B] = bytes((5, 1, 3))
        else:
            self.waiting = False
            self.state(0x14FA)

    def block(self, p, source=None):
        table = self.actors.table
        attr, size, dst = map(table, (p, p + 2, p + 4))
        src = 65536 + (source or p + 6)
        for row in range(size >> 8):
            for col in range(size & 255):
                self.cell(dst + row * 256 + col * 4, self.rom.program[src], attr)
                src += 1

    def next_turn(self):
        """1658 tests the other life word first, even on a paid continue."""
        if word(self.r, 0x2F32 + 8 * (1 - self.side)):
            self.r[0x2F20] ^= 1
        self.state(0x1303)

    def lifecycle(self):
        if not self.waiting:
            pc = word(self.r, 0) + 1024
            if 0x164F <= pc <= 0x1C78:
                return self.records_tick(pc)
            if pc == 0x1303 and not self.r[0x2F44 + self.side]:
                self.enter(False)
                return True
            if pc == 0x15E2:
                # Continue enters immediately after the 15CC delay. Reuse the
                # shared life decrement while preserving the caller's timer.
                self.state(0x15CC, 1)
            if pc == 0x13B0:
                self.fill_tick = self.number
                self.streaming = True
                self.entered = self.number
            if pc == 0x13A1 and word(self.r, 30) == 64:
                self.restore_hud()
            if pc == 0x13A1 and word(self.r, 30) == 1:
                # 59B5 clears the fifteen scenery palettes before the new fade.
                for base in range(0x2DF4, 0x2EA8, 12):
                    put(self.r, base, 0x8000)
                    put(self.r, base + 4, 0)
            active = super().lifecycle()
            if pc == 0x14FA and word(self.r, 0) == 0x11BB:
                if self.side:
                    self.mem_write(0xD01A4, self.rom.program[0x18724:0x18734])
                else:
                    self.mem_write(0xD012C, self.rom.program[0x18734:0x18744])
            if pc == 0x15E2:
                put(self.r, 30, 1)
            if pc == 0x1303:
                self.video[0x10200:0x14000] = b"\xa0\x0f\0\0" * 3968
                self.video[0x18000:0x1C000] = b"\xa0\x0f\0\0" * 4096
                self.r[0x2FC4] = 1
            if pc in (0x15CC, 0x15E2) and word(self.r, 0) == 0xF03:
                self.next_turn()
            if word(self.r, 0) == 0x124F:
                self.streaming = False
            return active
        r = self.r
        pc = word(r, 0) + 1024
        a = self.actors
        if pc == 0xAA0:
            for i in range(40):
                put(r, 32 + i * 32, a.table(0x81A + 2 * i))
            for k, v in (
                (0x540, 0x1BA6),
                (0x558, 1),
                (0x55C, 0x580),
                (0x580, 0x1BA7),
                (0x598, 65535),
                (0x59A, 0x540),
                (0x59C, 65535),
                (0x2EFE, 0xC5DF),
                (0x2EBC, 367),
                (0x2EBE, 144),
            ):
                put(r, k, v)
            a.sound(0)
            self.state(0xB06)
        elif pc in (0xB06, 0xB5F, 0xB6C):
            if pc == 0xB06:
                for i, v in ((0, 0), (6, 134), (7, 135)):
                    self.colour(i, v)
            else:
                self.load_colours(0x8C50)
            a.sound(0)
            r[0x2FC4] = 1
            r[6] = 255
            self.blank()
            if pc == 0xB06:
                self.state(0xB5F, 1)
            else:
                self.state(0xBDA, 31)
        elif pc == 0xBDA:
            if elapsed(r, 30):
                r[0x2FC4] = 0
                self.letters()
                self.state(0xC5A, 208)
        elif pc == 0xC5A:
            if elapsed(r, 30):
                if word(r, 0x308C) == 2:
                    a.sound(37)
                self.sparkle(27)
                self.colour(6, 6)
                self.state(0xC8A, 2)
        elif pc == 0xC8A:
            if elapsed(r, 30):
                for i, p in enumerate(
                    (0xA00, 0xA1E, 0xA3C, 0xA42, 0xA48, 0xA5A, 0xA6A)
                ):
                    extra = ((22, word(r, 0x2F04 + 2 * i)),) if i in (2, 3) else ()
                    a.boss_part(
                        256,
                        0xC71 if extra else 0xC88,
                        ((8, p), (2, 16 * i or 4)) + extra,
                    )
                self.state(0xD4A, 256)
        elif pc == 0xD4A:
            if elapsed(r, 30):
                self.state(0xD5A)
        elif pc == 0xD5A:
            r[0x2F1D] = r[0x2FC4] = 1
            self.dark()
            self.state(0xD73, 4)
        elif pc == 0xD73:
            if elapsed(r, 30):
                a.fade(0x2DF4, 15, 15, 0)
                r[0x2F34:0x2F38] = r[0x2F3C:0x2F40] = bytes(4)
                r[0x2F42:0x2F44] = bytes(2)
                self.enter(True)
        elif pc == 0xE8B:
            age = word(r, 30) + 1
            put(r, 30, age)
            if age in (64, 128):
                a.boss_part(0xFF50, 0x23C8, ((4, 512), (8, 280), (16, 36)), 97)
            if not r[16] or self.credits:
                r[0x2FC0] = r[0x3084] = 0
                r[0x2FC4] = 1
                self.state(0xEE7, 32)
        elif pc == 0xEE7:
            r[0x2FC0] = 0
            if elapsed(r, 30):
                put(r, 0x308C, (word(r, 0x308C) + 1) % 3)
                put(r, 8, 0)
                self.state(0xF0C)
        elif pc == 0xF0C:
            self.blank()
            self.state(0xF3D, 4)
        elif pc == 0xF3D:
            if elapsed(r, 30):
                self.show_ranking()
                self.state(0xF9E, 224)
        elif pc == 0xF9E:
            if elapsed(r, 30):
                self.state(0xB6C)
        elif pc == 0x109F:
            self.ports[2] = 24
            a.sound(38)
            self.state(0x10AF)
        elif pc == 0x10AF:
            # The queued map clear runs after the last projectile probes.
            r[0x2EEC:0x2EFC] = bytes(16)
            self.credit_screen_due = True
            self.letters()
            self.state(0x119F, 16)
        elif pc == 0x119F:
            if word(r, 30) == 14:
                self.ports[2] = 16
            r[0x2F1E] = 0
            if elapsed(r, 30):
                r[0x2FC4] = 0
                self.sparkle(27)
                self.colour(6, 6)
                self.state(0x11D2)
        elif pc in (0x11D2, 0x11E0, 0x122A):
            if pc == 0x11D2 or (pc == 0x11E0 and self.credits >= 2):
                self.block(0xAEE if self.credits < 2 else 0xB10)
                self.state(0x11E0 if self.credits < 2 else 0x122A)
            if not a.tick % 8:
                if word(r, 0x2F0C):
                    self.block(0x87A4)
                    self.text(0x1ECC, f"{self.credits:02d}".encode())
                else:
                    self.block(0x877C)
            two = bool(self.credits >= 2 and r[0x2042] & 2)
            if two or r[0x2042] & 1:
                r[0x2F1F] = int(two)
                put(r, 0x2F3A, word(r, 0x2F14) if two else 0)
                self.credits -= 1 + two
                r[0x2F06] = int(str(self.credits), 16)
                put(r, 0x2F32, word(r, 0x2F14))
                self.state(0x1265)
        elif pc == 0x1265:
            r[0x2F1D] = 1
            a.fade(0x2DF4, 15, 15, 0)
            self.dark()
            r[0x2F34:0x2F38] = bytes(4)
            r[0x2F3C:0x2F46] = bytes(10)
            for k in (0x2F46, 0x2F48):
                put(r, k, 0x86B7 if self.dip & 8 else 0x86CF)
            r[0x2FD8:0x3058] = bytes(128)
            for k in (0x2F38, 0x2F40):
                put(r, k, self.start_marker)
            r[0x2FCE] = r[0x2FCF] = 1
            self.state(0x1303)
        elif pc == 0x1303:
            self.enter(False)
        else:
            raise RuntimeError(hex(pc))
        if self.credits and pc < 0x109F and pc != 0xAA0:
            r[0x2F1E] = 255
            r[0x2FC4] = r[0x2FC3] = 1
            self.state(0x109F)
        return not r[0x2FC0]

    def dispatch(self, slot):
        if slot == 96 and word(self.r, 96) == 0x249A:
            for i in range(16):
                put(self.r, 0x1D40 + i * 2, 40)
                put(self.r, 0x1D60 + i * 2, 36)
            self.r[102] = 255
            put(self.r, 100, 128)
            put(self.r, 104, 32)
            put(self.r, 96, 0x24CE)
            return
        if slot == 128 and word(self.r, 128) == 0x3067:
            put(self.r, 128, 0x3070)
            return
        if slot == 32 and word(self.r, 32) == 0x2027 and self.r[0x2FC3]:
            self.r[0x2FC3] = self.r[16] = 0
            self.retire_after_credits(slot, memoryview(self.r)[32:160])
            return
        super().dispatch(slot)
