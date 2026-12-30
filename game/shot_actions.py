"""Fixed player shot slots, flash objects and the charged wave."""

from . import weapons, object_pool, player
from .force import word, put
from .geometry import bounds


class ShotActions:
    def standby(self, slot, obj):
        handler = word(obj, 0) + 1024
        if handler == 0x34FF and self.r[0x39]:
            return self.release_wave(slot, obj)
        put(obj, 4, 64)
        self.box(obj)

    def arm(self, slot, obj):
        put(obj, 4, 64)
        obj[23] = 0
        if not self.r[0x38]:
            return
        self.calls["fire"] += 1
        self.box(obj)
        obj[6] = self.palette(2)
        flash = object_pool.allocate(self.r, 0xFF00, 0x4EAF)
        if flash:
            self.r[flash[0] + 6] = self.palette(2)
        self.r[0x38] = 0
        obj[23] = 1
        if not self.r[0x3F] or self.r[0x3E] < 2:
            self.sound(0x30)
        weapons.place(obj, word(self.r, 0x24) + 8, word(self.r, 0x28))
        put(obj, 10, 0x4ED8)
        put(obj, 0, 0x4F40)

    def flash(self, slot, obj):
        weapons.place(obj, word(self.r, 0x24) + 8, word(self.r, 0x28))
        self.draw(obj, 0x26F2 + 6 * (self.tick & 1))
        self.remove(slot)

    def pellet(self, slot, obj):
        self.calls["pellet"] += 1
        for step in range(2):
            player.move(obj, 3, 0x800)
            if step:
                self.box(obj, 0x26E4)
            x, y = word(obj, 4), word(obj, 8)
            if self.blocked(x, y):
                self.erase(self.offsets(x, y)[0])
                self.impact(obj, True)
                return
        self.draw(obj, 0x26EC)
        if not obj[23]:
            self.impact(obj, False)
        elif x >= 0x2B8:
            self.release(obj[6])
            put(obj, 0, word(obj, 10))

    def forward(self, slot, obj):
        if word(obj, 0) == 0x3EA7:
            obj[6] = self.palette(2)
            weapons.place(obj, word(self.r, 0x64), word(self.r, 0x68))
            obj[23] = 1
            put(obj, 0, 0x3EC4)
        player.move(obj, 3, self.signed(obj, 16))
        player.move(obj, 7, self.signed(obj, 18))
        self.draw(obj, word(obj, 20))
        self.box(obj, 0x204E)
        x, y = word(obj, 4), word(obj, 8)
        if self.blocked(x, y):
            self.erase(self.offsets(x, y)[0])
            self.impact(obj, True)
        elif not obj[23]:
            self.impact(obj, False)
        elif bounds(x, y)[0]:
            self.release(obj[6])
            put(obj, 0, word(obj, 10))

    def impact(self, obj, wall):
        self.release(obj[6])
        put(obj, 4, word(obj, 4) - 8)
        obj[23] = 0
        put(obj, 18, 0x2018 if wall else 0x2000)
        put(obj, 20, 3)
        obj[6] = self.palette(1)
        put(obj, 0, 0x3D57)

    def spark(self, slot, obj):
        age = word(obj, 20)
        self.draw(obj, word(obj, 18) + 6 * age)
        put(obj, 20, age - 1)
        if age == 1:
            self.release(obj[6])
            put(obj, 0, word(obj, 10))

    def wave_flash(self, slot, obj):
        obj[16] = (obj[16] - 1) & 255
        if not obj[16]:
            self.remove(slot)
            return
        front = self.r[0x3F] and not self.r[0x6A]
        weapons.place(
            obj, word(self.r, 0x64 if front else 0x24), word(self.r, 0x28) - 4
        )
        self.draw(obj, 0x17F6 + 3 * (obj[16] & 6))

    def release_wave(self, slot, obj):
        self.box(obj)
        front = self.r[0x3F] and not self.r[0x6A]
        x, y = word(self.r, 0x64 if front else 0x24), word(self.r, 0x28)
        weapons.place(obj, x, y)
        tier = self.r[0x39]
        obj[22] = self.table(0x188C + 2 * tier) & 255
        obj[6] = self.palette(9)
        self.sound(0x31)
        obj[23] = 0
        put(obj, 0, 0x31D9)
        put(obj, 18, 7)
        if not obj[22]:
            self.stop_wave(obj)
            return
        for dx in (0, 14, 28, 42):
            self.square(x + dx, y)
        self.r[0x39] = 0
        if weapons.span(self, x, y, range(self.table(0x187E + 2 * tier))):
            self.burst(obj)
        else:
            self.wave(slot, obj)

    def stop_wave(self, obj):
        put(obj, 0, 0x30FF)
        self.release(obj[6])

    def burst(self, obj):
        put(obj, 4, word(obj, 4) + 32)
        put(obj, 22, 0)
        put(obj, 16, 0x1960)
        put(obj, 18, 1)
        put(obj, 0, 0x32C3)

    def wave(self, slot, obj):
        self.calls["wave"] += 1
        frame = weapons.wave_frame(self.program, obj, self.tick)
        if frame is None:
            self.burst(obj)
            return
        self.draw(obj, frame, 3)
        self.box(obj, weapons.wave_hitbox(obj))
        length = self.table(0x183E + (((obj[22] - 1) & 28) >> 1))
        for dx in range(0, 8 * length, 8):
            self.square(word(obj, 4) + dx, word(obj, 8))
        if weapons.wave_end(obj, self) == "retire":
            self.stop_wave(obj)

    def wave_impact(self, slot, obj):
        cursor = word(obj, 16)
        sprite = self.table(cursor)
        self.draw(obj, sprite, 2)
        self.draw(obj, sprite + 12, 2)
        put(obj, 18, word(obj, 18) - 1)
        if not word(obj, 18):
            duration = self.table(cursor + 2)
            if duration:
                put(obj, 18, duration)
                put(obj, 16, cursor + 4)
            else:
                self.stop_wave(obj)
