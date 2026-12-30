"""The rotating formation at distance $0D2C and its two moving tile cursors."""

from . import enemies, object_pool, player
from .force import word, put
from .damage import resolve
from .geometry import bounds, contact


class Rotor:
    def rotor_event(self):
        result = object_pool.allocate(self.r, 0x8010, 0x6ACB)
        if not result:
            return
        p = result[0]
        for offset in (34, 56, 58, 16):
            put(self.r, p + offset, 0)
        for offset, value in ((4, 728), (8, 340), (18, 0x2E46), (32, 16)):
            put(self.r, p + offset, value)

    def rotor_setup(self, slot, obj):
        while word(obj, 32):
            new = object_pool.allocate(self.r, 0x8021, 0x6C37)
            if not new:
                break
            p = new[0]
            link = memoryview(self.r)[p : p + 64]
            record = word(obj, 18)
            index = 17 - word(obj, 32)
            put(link, 22, 256)
            put(link, 48, slot)
            put(link, 4, self.table(record))
            put(link, 8, self.table(record + 2))
            put(link, 18, 0xA0BC)
            put(link, 20, self.table(record + 6))
            put(link, 32, index)
            put(link, 56, index * 4)
            link[31], link[47] = 0, 1
            gun_record = record
            if index == 4:
                # $6F19 repurposes BX for rank. $6F29 still reads [BX+4].
                gun_record = 2 * self.r[0x2F2E]
                link[47] = self.table(0x2E3E + gun_record) & 255
            self.gun(link, self.table(gun_record + 4))
            link[6] = self.palette(19)
            put(obj, 18, record + 8)
            put(obj, 34, word(obj, 34) + 1)
            put(obj, 32, word(obj, 32) - 1)
        put(obj, 52, 64)
        put(obj, 0, 0x6B4F)

    def trace_cell(self, cell, cursor, solid):
        self.write(
            0xD0000 + cell, b"\xe8\x03\x81\x00" if solid else b"\xa0\x0f\x81\x00"
        )
        delta = self.table(cursor)
        if not delta:
            return cell, 0
        # BL and BH are added separately, so a column wrap never advances the row.
        cell = ((cell + delta) & 255) | ((cell + (delta & 0xFF00)) & 0xFF00)
        return cell, cursor + 2

    def rotor_control(self, slot, obj):
        put(obj, 52, word(obj, 52) - 1)
        if not word(obj, 52):
            cell = self.offsets(word(obj, 4), word(obj, 8))[0]
            put(obj, 38, cell)
            cursor = 0x2EC6
            while cursor:
                cell, cursor = self.trace_cell(cell, cursor, True)
        self.scroll_object(obj)
        if not self.tick & 7:
            for ptr, position in ((56, 40), (58, 42)):
                cursor = word(obj, ptr)
                if not cursor:
                    continue
                cell = word(obj, position)
                if cursor == 1:
                    cell, cursor = word(obj, 38), 0x2EC6
                cell, cursor = self.trace_cell(cell, cursor, ptr == 56)
                put(obj, ptr, cursor)
                if cursor:
                    put(obj, position, cell)
        if not word(obj, 34) or self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def rotor_fire(self, obj):
        if not enemies.fire_due(obj):
            return
        result = object_pool.allocate(self.r, 0xA000, 0x6E27)
        if result:
            p = result[0]
            put(self.r, p + 4, word(obj, 4))
            put(self.r, p + 8, word(obj, 8) + 12)
            angle = word(obj, 40) + obj[22] * 4
            put(self.r, p + 48, self.table(angle))
            put(self.r, p + 50, self.table(angle + 2))
            put(self.r, p + 54, word(obj, 48))
            self.r[p + 6] = self.palette(0x56)

    def rotor_bullet(self, slot, obj):
        x = player.move(obj, 3, self.signed(obj, 48))
        y = player.move(obj, 7, self.signed(obj, 50))
        self.draw(obj, 0x2EEE + 6 * (((slot >> 3) + self.tick) & 24) // 8)
        edges = self.edges(0x2F06)

        def touch(i):
            return contact(x, y, edges, self.r, i)[0]

        if not self.r[0x57] and touch(0x56):
            self.r[0x57] = 1
        parent_x = word(self.r, word(obj, 54) + 4)
        if any(touch(i) for i in (0x76, 0x136, 0x156)) or self.solid(
            0, self.offsets(x, y)[0]
        ):
            self.stop_bullet(obj)
        elif self.r[0x2FC4] or bounds(x, y)[0] or x > parent_x + 192:
            self.remove(slot)
        elif x <= parent_x:
            self.stop_bullet(obj)

    def rotor_link(self, slot, obj):
        enemies.path_step(self.program, obj)
        parent = word(obj, 48)
        index = word(obj, 32)
        live = word(obj, 0) == 0x6C37
        vulnerable = word(self.r, parent + 4) < word(self.r, 36)
        if live and vulnerable:
            self.rotor_fire(obj)
        self.scroll_object(obj)
        art = (0x2F6E if index == 4 else 0x2F0E) + 6 * obj[22] if live else 0x2FCE
        self.draw(obj, art)
        old, limit = obj[31], obj[47]
        if not live:
            obj[31], obj[47] = 0, 127
        elif not vulnerable:
            obj[47] = 128
        scratch = bytearray(b"\xd4\x2f")
        resolve(obj, slot, self.r, self.edges(0x2FD4), self.tick, scratch=scratch)
        if live and not vulnerable:
            obj[31], obj[47] = old, limit
        if live and index == 4 and obj[31] != old:
            self.sound(0x56)
        if live and vulnerable and obj[31] >= obj[47]:
            self.break_link(slot, obj, word(scratch, 0))
            return
        x, y = word(obj, 4), word(obj, 8)
        if (
            index in (1, 16)
            and x >= 320
            and 256 <= y < 324
            and x <= word(self.r, parent + 4) + 48
        ):
            latch = parent + (56 if index == 16 else 58)
            if not word(self.r, latch):
                put(self.r, latch, 1)
        if live and self.r[parent + 16] & 1:
            put(obj, 56, word(obj, 56) - 1)
            if not word(obj, 56):
                self.break_link(slot, obj, parent)
                return
        if x < 224 or self.r[0x2FC4]:
            put(self.r, parent + 34, word(self.r, parent + 34) - 1)
            self.remove(slot)

    def break_link(self, slot, obj, scratch):
        self.points(0x86EC, scratch)
        self.sound(0x52)
        if word(obj, 32) == 4:
            put(self.r, word(obj, 48) + 16, 1)
        self.unlink(slot)
        self.release(obj[6])
        obj[6] = self.palette(20)
        put(obj, 0, 0x6D15)
        new = object_pool.allocate(self.r, 0xE000, 0xE7BE)
        if new:
            for field in (4, 8):
                put(self.r, new[0] + field, word(obj, field))
