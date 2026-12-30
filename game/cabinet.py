"""Single-player credit screen. Use the settled logo positions from $0E4D."""

from struct import pack
from .campaign import StageOne, TwoStages
from .force import put
from . import palette


class Cabinet(TwoStages):
    def __init__(
        self,
        rom,
        protected=False,
        *,
        through_two=False,
        through_three=False,
        through_four=False,
        through_five=False,
        through_six=False,
        through_seven=False,
        through_eight=False,
        second_loop=False,
    ):
        through_eight = through_eight or second_loop
        through_seven = through_seven or through_eight
        through_six = through_six or through_seven
        through_five = through_five or through_six
        through_four = through_four or through_five
        if through_eight:
            self.finish_at = 0x5CD5
        elif through_seven:
            self.finish_at = 0x53FF
        elif through_six:
            self.finish_at = 0x497F
        elif through_five:
            self.finish_at = 0x3EFF
        elif through_four:
            self.finish_at = 0x347F
        elif through_three:
            self.finish_at = 65535
        elif not through_two:
            self.finish_at = StageOne.finish_at
        super().__init__(rom, protected)
        self.actors.through_four = through_four
        self.actors.second_loop = second_loop
        self.credits = 0
        self.previous_panel = 0
        self.title_screen()

    def title_screen(self):
        self.waiting = True
        self.game_over = False
        self.completed = False
        self.video[:1024] = bytes(1024)
        self.video[0x10000:0x14000] = self.video[0x18000:0x1C000] = (
            b"\xa0\x0f\0\0" * 4096
        )
        self.playfield = (0, 0, 0, 0)
        self.status = (0, 144, 0, 0)
        put(self.r, 0x2EFC, 192)
        for i in range(6, -1, -1):
            p = 0x8C4 + 10 * i
            end = self.actors.table(p + 8)
            obj = bytearray(64)
            put(obj, 4, self.actors.table(end + 2))
            put(obj, 8, self.actors.table(end + 4))
            self.actors.draw(obj, self.actors.table(p + 6), 2)
        self.sprites = self.video[:1024]
        for request, colour in ((0x2D34, 94), (0x2DF4 + 72, 6), (0x2DF4 + 168, 9)):
            put(self.r, request, 0x8000 + colour)
            put(self.r, request + 4, 0)
        palette.prepare(self.r, self.rom.program, 0)
        palette.publish(self.r, self.video)
        for p in (0xA88, 0xAA6, 0xAD0):
            n = self.rom.program[65536 + p + 2]
            self.text(
                self.actors.table(p + 4),
                self.rom.program[65536 + p + 6 : 65536 + p + 6 + n],
            )
        self.prompt()

    def text(self, offset, data):
        for i, c in enumerate(data):
            self.mem_write(0xD0000 + offset + i * 4, pack("<HH", c, 6))

    def prompt(self):
        self.text(
            0x1B5C, b"  PUSH 1P BUTTON  " if self.credits else b"   INSERT COIN    "
        )
        self.text(0x1D6C, f"CREDIT {self.credits:02d}".encode())

    def tick(self, buttons=0, panel=0):
        edges = panel & ~self.previous_panel
        self.previous_panel = panel
        self.sound_commands.clear()
        if self.game_over or self.completed:
            self.title_screen()
            self.sound_commands.append(0)
        if edges & 4:
            self.credits = min(99, self.credits + 1)
            if self.waiting:
                self.prompt()
        if self.waiting:
            if edges & 4:
                self.sound_commands.extend((99, 38))
            if self.credits and edges & 1:
                self.credits -= 1
                self.waiting = False
                self.reset()
            return
        super().tick(buttons, panel)
        if edges & 4:
            self.sound_commands.append(99)

    def cavern_step(self, target=8820):
        """Play the route into the cavern with normal ticks and no extra snapshot."""
        if self.waiting:
            self.tick(0, 4)
            self.tick(0, 1)
        for _ in range(min(96, target - self.number)):
            f = self.number + 1
            self.tick(128 if f < 8200 and f % 10 < 5 else 0)

    def works_step(self, target=48650):
        """Continue the protected firing replay through the machine room."""
        self.snake_step(target)

    def bonus_step(self, target=66581):
        """Play the complete first loop, preserving the loadout at the handover."""
        if self.number < 58188 or self.waiting:
            self.works_step(58188)
            return
        for _ in range(min(96, target - self.number)):
            if self.number < 66581:
                self.bydo_step()
            else:
                self.tick(bonus_input(self.number + 1))

    def bydo_step(self):
        self.tick(bydo_input(self.number + 1))

    def press_step(self):
        """The 21-tick ascent lines the ship up with the vulnerable part."""
        f = self.number + 1
        self.tick((8 if 54250 < f <= 54271 else 0) | (128 if f % 12 < 6 else 0))

    def maze_step(self, target=40824):
        """Replay the same firing pattern through the cloud or into the timed room."""
        self.snake_step(target)

    def snake_step(self, target=32433):
        """Replay the core attack and keep firing through Stage 4."""
        if self.number < 21000:
            self.cavern_step(21000)
            return
        for _ in range(min(96, target - self.number)):
            f = self.number + 1
            self.tick(attack_input(f) if f < 22752 else 128 if f % 12 < 6 else 0)

    def garden_step(self):
        """Reach the handover by playing the core attack, preserving the live loadout."""
        if self.number < 21000:
            self.cavern_step(21000)
            return
        for _ in range(min(96, 22752 - self.number)):
            f = self.number + 1
            self.tick(attack_input(f) if f < 22752 else 0)

    def battleship_step(self):
        """Play through the cavern and approach the core using ordinary controls."""
        if self.number < 21000:
            self.cavern_step(21000)
        elif not self.completed:
            self.tick(attack_input(self.number + 1))


def attack_input(tick):
    """From the protected cavern route, line up with three openings."""
    left = 21000 < tick <= 21040
    up = 21000 < tick <= 21028
    down = 21450 < tick <= 21465
    charge = 21000 < tick <= 21220
    tap = tick > 21221 and tick % 6 < 3
    return 2 * left + 8 * up + 4 * down + 128 * (charge or tap)


def bydo_input(tick, launch=4120):
    """Approach from Stage 7, dock on the front and fire through the first opening."""
    age = tick - 58188
    if age < 3700:
        return 128 if tick % 12 < 6 else 0
    if age < 3726:
        return 2 | (8 if age < 3706 else 0)
    return 64 if age in (3760, launch) else 0


def bonus_input(tick):
    """Six ticks held, six released, relative to the second loop's first tick."""
    return 128 if (tick - 66581) % 12 < 6 else 0
