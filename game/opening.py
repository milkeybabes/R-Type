"""A bounded, interactive Stage 1 run. Independent of CPU emulation."""

from collections import Counter
from pathlib import Path
from zlib import decompress
import numpy as np
from . import palette, maps, beam, player, frame
from .actors import Actors
from .force import word, put
from .scoring import award, decimal

REGIONS = [
    (0x40000, 0x3100),
    (0xC0000, 1024),
    (0xC8000, 3072),
    (0xCC000, 3072),
    (0xD0000, 4096),
]


def force_demo_input(f):
    """Steer into the first drop and demonstrate recall, front launch and redocking."""
    if f <= 1690:
        return (128 if f % 122 < 85 else 0) | (1, 8, 2, 4)[(f // 32) % 4]
    horizontal = 1 if f <= 1750 else 2 if f <= 1850 else 0
    return (
        horizontal
        | (8 if f < 1697 else 0)
        | (128 if f % 10 < 5 else 0)
        | (64 if f in (1960, 1980, 2200, 2230) else 0)
    )


class Opening:
    score_at = 0x14FE
    finish_at = 0x14FF
    first = 724
    last = 13000
    native = None
    split = 240

    def __init__(self, rom):
        self.rom = rom
        self.cpu = self  # read-only interface used by the existing renderer
        self.ports = {}
        self.sound_commands = []
        # On the slow escape route, the back ring streams past the stage list.
        self.layers = [
            maps.expand(rom.program, 1, (offsets[0], offsets[8]))
            for offsets in (maps.FOREGROUND, maps.BACKGROUND)
        ]
        self.video = bytearray(0x1C000)
        self.r = bytearray(0x3100)
        self.actors = Actors(
            rom.program,
            self.r,
            self.mem_read,
            self.mem_write,
            Counter(),
            player.velocities(rom.program),
            [beam.gauge(rom.program, n) for n in range(129)],
        )
        self.actors.independent = True
        self.actors.routes.update(
            {pc: self.actors.score_screen for pc in (0xF5BF, 0xF660, 0xF74D)}
        )
        self.reset()

    def mem_read(self, addr, n):
        if addr < 0xC0000:
            return self.r[addr - 0x40000 : addr - 0x40000 + n]
        return self.video[addr - 0xC0000 : addr - 0xC0000 + n]

    def mem_write(self, addr, data):
        if addr < 0xC0000:
            self.r[addr - 0x40000 : addr - 0x40000 + len(data)] = data
        else:
            self.video[addr - 0xC0000 : addr - 0xC0000 + len(data)] = data

    def reset(self):
        data = decompress(
            (
                Path(__file__).resolve().parents[1] / "assets" / "opening.dat"
            ).read_bytes()
        )
        self.video[:] = bytes(len(self.video))
        for addr, n in REGIONS:
            self.mem_write(addr, data[:n])
            data = data[n:]
        self.actors.calls.clear()
        self.sprites = self.video[:1024]
        self.number = self.first
        self.completed = False
        self.fill_tick = None
        self.last = type(self).last
        self.actors.ending_complete = False
        self.actors.score_wait = 0
        self.actors.ship_tally = False
        self.actors.collapse_started = None
        self.practice_dock = False
        self.playfield = (239, 0, 478, 0)
        self.status = (0, 144, 478, 0)
        self.scroll = [239, 478]
        self.map_start = [0, 0]
        self.columns = [None, None]
        self.tiles(239, 478)
        self.calls = Counter()
        self.sound_commands.clear()

    def tiles(self, x1, x2):
        loading = self.fill_tick
        for i, x in enumerate((x1, x2)):
            if i == 0 and self.r[0x2FCD] in (8, 16) and self.r[0x2FBF]:
                continue
            left = (x // 64) * 8
            if loading is None and self.columns[i] == left:
                continue
            start = left - 8 if self.columns[i] is None else self.columns[i] + 56
            self.columns[i] = left
            base = 0x10000 + i * 0x8000
            cells = np.frombuffer(self.video, "<u2", 8192, offset=base).reshape(
                64, 64, 2
            )
            # The original publishes eight columns per 64-pixel strip.
            # A chaser can probe the previous strip beyond the right edge.
            if loading is None:
                cols = np.arange(start, left + 56)
            else:
                age = self.number - loading
                # No strip on the boundary tick. The first blank supplies two,
                # then one per blank. Leave the far right wrap column empty.
                if not age:
                    continue
                cols = np.arange(0 if age == 1 else age * 8, (age + 1) * 8)
            for field, layer in enumerate(self.layers[i]):
                cells[16:46, (cols + 8) % 64, field] = layer[
                    :, cols + self.map_start[i]
                ]

        if loading is not None and self.number - loading == 1 and self.r[0x2FCD] == 9:
            self.restore_hud()
        if loading is not None and self.number - loading == 4 and self.r[0x2FCD] == 9:
            self.mem_write(0xD012C, self.rom.program[0x18734:0x18744])
            right = 0x18724 if self.r[0x2F1F] else 0x18744
            self.mem_write(0xD01A4, self.rom.program[right : right + 16])
        if loading is not None and self.number - loading >= 6:
            self.fill_tick = None

    def cycle_weapon(self):
        from .weapons import cycle

        self.r[60] = cycle(self.r[60], self.r[62])
        self.r[62] = 3
        self.practice_dock = not self.r[63]

    def dispatch(self, slot):
        if (
            slot == 96
            and self.practice_dock
            and self.r[0x72] == 3
            and word(self.r, 96) == 0x24CE
        ):
            from .weapon_demo import position

            position(self.r)
            self.practice_dock = False
        target = word(self.r, slot) + 1024
        if not self.actors.dispatch(slot, target):
            raise RuntimeError(
                f"Unexpected callback ${target:04X} in slot ${slot:04X} on tick {self.number}"
            )
        self.calls[target] += 1

    @property
    def side(self):
        return int(bool(self.r[0x2F20]))

    @property
    def lives_at(self):
        return 0x2F32 + 8 * self.side

    @property
    def score(self):
        return decimal(self.r, self.lives_at + 2)

    def ground_step(self):
        """Batch the approach while keeping input and window events responsive."""
        if self.number >= self.last:
            self.reset()
        count = min(64, 6060 - self.number) if self.number < 6060 else 1
        for _ in range(count):
            self.tick()

    def demo_step(self):
        if self.number >= self.last:
            self.reset()
        # Reach the first carrier with regular input processing, no extra save state.
        while self.number < 1640:
            self.tick(force_demo_input(self.number + 1))
        self.tick(force_demo_input(self.number + 1))

    @property
    def force_status(self):
        if not self.r[0x72]:
            return "No Force"
        if self.r[0x3F]:
            return "Rear" if self.r[0x6A] else "Front"
        if word(self.r, 0x60) == 0x2614:
            return "Launched"
        return "Returning" if self.r[0x6B] else "Free"

    def tick(self, buttons=0, panel=0):
        if self.number >= self.last:
            self.reset()
        self.number += 1
        r = self.r
        self.sprites = self.video[:1024]
        palette.publish(r, self.video)
        self.sound_commands.clear()
        head = word(r, 0x2EDC)
        if head != word(r, 0x2EDE):
            self.sound_commands.append(r[0x2020 + head])
            put(r, 0x2EDC, (head + 1) & 31)
        r[0x2F30] = 0
        put(r, 0x2040, buttons)
        frame.input_edges(r)
        for p in (0x2EB4, 0x2EB6):
            put(r, p, word(r, p) + 1)
        self.actors.tick = word(r, 0x2EB6)
        if not self.actors.tick & 511:
            r[0x2F28:0x2F2B] = bytes([5, 1, 3])
        put(r, 0x2EFC, 192)
        if not self.lifecycle():
            palette.prepare(r, self.rom.program, self.actors.tick)
            return
        # Latch previous scroll for display, then advance the two map readers.
        a, b = self.scroll
        self.playfield = (a % 512, word(r, 0x2EC5), b % 512, word(r, 0x2ECD))
        self.status = (0, word(r, 0x2EBE), b % 512, word(r, 0x2ECD))
        player.move(r, 0x2F4A, word(r, 0x2EEC))
        for plane in range(2):
            base = 0x2EC0 + 8 * plane
            delta, r[base] = divmod(
                r[base] + self.actors.signed(r, 0x2EEC + 8 * plane), 256
            )
            self.scroll[plane] += delta
            put(r, base + 1, self.scroll[plane] % 512)
            put(r, 0x2ED0 + 4 * plane, -delta)
            dy, r[base + 4] = divmod(
                r[base + 4] + self.actors.signed(r, 0x2EF0 + 8 * plane), 256
            )
            put(r, base + 5, (word(r, base + 5) + dy) % 512)
            put(r, 0x2ED2 + 4 * plane, dy)
        put(r, 0x2EFC, 192)
        for slot in range(32, 0x520, 32):
            self.dispatch(slot)
        slot = 0x540
        while slot != 65535:
            self.dispatch(slot)
            slot = word(r, slot + 28)
        # Publish the incoming strip after every actor has probed the old ring.
        if r[0x2FCD] in (8, 16) and r[0x2FBF]:
            self.scroll[0] = word(r, 0x2EC1)
            if word(r, 0x2EF4):
                self.tiles(*self.scroll)
            else:
                self.scroll[1] = word(r, 0x2EC9)
        elif self.actors.score_wait or (r[0x2FC4] and word(r, 0x2F4B) >= self.score_at):
            self.scroll = [word(r, 0x2EC1), word(r, 0x2EC9)]
            if self.actors.score_wait:
                self.actors.score_jobs()
        else:
            self.tiles(*self.scroll)
        palette.prepare(r, self.rom.program, self.actors.tick)
        frame.clear_tail(self.video, word(r, 0x2EFC))
        if r[0x2F30]:
            self.actors.sound(0x5E)
        # Destruction can enqueue an entire deck of awards. The reference
        # trace processed thirteen before the next blank. Defer the tail.
        jobs = 0
        while word(r, 0x2ED8) != word(r, 0x2EDA):
            if jobs >= 13 and self.actors.collapse_started == self.actors.tick:
                break
            jobs += 1
            p = word(r, 0x2ED8)
            if word(r, 0x1E20 + p) == 0xE8BD:
                if award(memoryview(r)[0x2F00:], self.rom.program, word(r, 0x1E22 + p)):
                    self.actors.sound(0x38)
                    self.life_icons()
                if self.score > decimal(r, 0x2F4D):
                    r[0x2F4D:0x2F51] = r[self.lives_at + 2 : self.lives_at + 6]
                    for column, digit in enumerate(f"{self.score:7d}"):
                        self.video[0x10178 + 4 * column] = (
                            0x11 if digit == " " else ord(digit)
                        )
                # A scoring job refreshes both score fields and the current stock.
                self.life_icons()
                for side in range(1 + bool(r[0x2F1F])):
                    score = decimal(r, 0x2F34 + 8 * side)
                    for column, digit in enumerate(f"{score:7d}"):
                        self.video[0x1013C + 120 * side + 4 * column] = (
                            0x11 if digit == " " else ord(digit)
                        )
            put(r, 0x2ED8, (p + 8) & 511)

        if (
            self.actors.ending_complete
            or self.actors.ship_tally == 2
            or word(r, 0x2F4B) == self.finish_at
            and r[0x2F4A] >= 128
            and r[0x2FC4]
        ):
            self.completed = True
            self.last = self.number

    def lifecycle(self):
        return True

    def boss_step(self):
        if self.completed:
            self.reset()
        for _ in range(min(64, max(1, 7180 - self.number))):
            self.tick(128 if (self.number + 1) % 10 < 5 else 0)

    def restore_hud(self):
        """$F07B repopulates both rows after the credit roll erased plane A."""
        for offset, count in ((32, 48), (288, 3), (316, 26), (436, 11)):
            self.mem_write(0xD0000 + offset, b"\x19\0\x8f\0" * count)
        self.life_icons()
        self.mem_write(0xD0060, self.actors.gauges[self.r[61]])
        for offset, source, n in ((0x168, 0x18754, 16), (0x48, 0x18764, 24)):
            self.mem_write(0xD0000 + offset, self.rom.program[source : source + n])
        fields = [(0x13C, 0x2F34), (0x178, 0x2F4D)]
        if self.r[0x2F1F]:
            fields.append((0x1B4, 0x2F3C))
        for dest, source in fields:
            for i, c in enumerate(f"{decimal(self.r,source):7d}"):
                self.video[65536 + dest + 4 * i] = 17 if c == " " else ord(c)

    def life_icons(self):
        remaining = max(0, word(self.r, self.lives_at) - 1)
        for n in range(9):
            put(self.video, 0x10024 + 4 * n, 0x6A if n < remaining else 0x19)
