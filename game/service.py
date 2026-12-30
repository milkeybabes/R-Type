"""World diagnostic ROM, segment 3900. All text and test graphics come from the board."""

from .force import word, put


class Diagnostics:
    def clear_test(self, sprites=False):
        self.video[65536:0x14000] = self.video[0x18000:0x1C000] = bytes(16384)
        if sprites:
            self.video[:1024] = bytes(1024)

    def test_string(self, src, dst, attr):
        data = self.rom.program
        while data[src] != 36:
            if data[src] != 32:
                self.cell(dst, data[src], attr)
            dst += 4
            src += 1
        return src + 1

    def diagnostic_tick(self, buttons, panel):
        self.number += 1
        self.sound_commands.clear()
        self.sprites = self.video[:1024]
        r = self.r
        p = self.rom.program
        if self.number <= 121:
            self.power()
            if self.number == 121:
                # The walking address test leaves a word index in each pair.
                # The first input samples straddle word boundaries.
                for pos in range(0x30C8, 0x30D6, 2):
                    put(r, pos, pos // 2)
                put(r, 0x30D5, 0)
                put(r, 0x308E, 1)
                put(r, 0x3090, 0x53C)
            return
        if self.checksum:
            if panel & 3 == 3:
                self.reset()
            return
        for k, v in ((0x30C9, buttons), (0x30CD, panel), (0x30D1, self.dip)):
            old = word(r, k)
            put(r, k + 2, v & ~old if k == 0x30C9 else old & ~v)
            put(r, k, v)
        edge = r[0x30CB]
        delay = word(r, 0x30D9)
        if delay:
            delay -= 1
            put(r, 0x30D9, delay)
        pc = word(r, 0x3090)

        def state(value):
            put(r, 0x3090, value)

        if pc == 0x323:
            choice = word(r, 0x3092)
            src = 0x1ED16
            for i in range(0, 10, 2):
                src = self.test_string(src + 4, word(p, src), 2 if choice == i else 1)
            if edge & 128:
                state(word(p, 0x1EB07 + choice))
                self.clear_test()
            elif edge & 12:
                put(r, 0x3092, (choice + (2 if edge & 4 else -2)) % 10)
            return
        if pc == 0x38D:
            src = 0x1ED6E
            for _ in range(4):
                src = self.test_string(src + 4, word(p, src), word(p, src + 2))
            state(0x39F)
            return
        if pc == 0x39F:
            for i, k in enumerate((0x30C9, 0x30CD, 0x30D1)):
                bits = f"{word(r,k):016b}".encode()
                src = 0x3094 + i * 17
                r[src : src + 17] = bits + b"$"
                for j, c in enumerate(bits):
                    self.cell(0x1880 + i * 1024 + j * 4, c, 1)
        elif pc == 0x3DD:
            self.test_string(0x1EB43, word(p, 0x1EB3F), 1)
            put(r, 0x30C7, 0)
            put(r, 0x30D9, 32)
            self.sound_commands.append(0)
            state(0x3FA)
            return
        elif pc == 0x3FA:
            if panel & 3 != 3:
                if delay == 8:
                    self.sound_commands.append(0)
                if not delay:
                    cursor = word(r, 0x30C7)
                    src = 0x1EB4D + cursor
                    put(r, 0x30C7, cursor + 7)
                    cmd = word(p, src)
                    if cmd == 255:
                        state(0x3DD)
                    else:
                        self.sound_commands.append(cmd)
                        put(r, 0x30D9, word(p, src + 2))
                        self.test_string(src + 4, 0x1E9C, 1)
                return
        elif pc == 0x445:
            self.video[8:72] = p[0x1EF15:0x1EF55]
            state(0x53C)
            return
        elif pc in (0x465, 0x49B):
            if pc == 0x465:
                state(0x49B)
                put(r, 0x30D7, 17)
            if pc == 0x465 or edge & 4:
                colour = word(r, 0x30D7)
                if colour == 24:
                    self.clear_test()
                    for row in range(22):
                        self.test_string(0x1EEE4, 0x1020 + row * 256, 0)
                    put(r, 0x30D7, 17)
                else:
                    for row in range(32):
                        for col in range(48):
                            self.cell(0x1020 + row * 256 + 4 * col, colour, 0)
                    put(r, 0x30D7, colour + 1)
        elif pc == 0x500:
            for row in range(32):
                self.test_string(0x1EDAA if row % 2 else 0x1EDDB, 0x1020 + row * 256, 1)
            state(0x53C)
            return
        if panel & 3 == 3:
            self.sound_commands.append(0)
            state(0x323)
            self.clear_test(True)
