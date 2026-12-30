"""Stage 1 Force projectiles. The 24 fixed records double as fire selectors."""

from . import weapons
from .force import word, put
from .geometry import bounds

# First member of each detached four-slot group raises the request at $0099.
# The remaining members compete for it. Signed 8.8 velocities, then sprite.
SPREAD = (
    (0xD00, 0, 0x203C),
    (0xC00, 0x240, 0x2036),
    (0xC00, -0x240, 0x2042),
    (0, 0xA00, 0x2030),
    (0, -0xA00, 0x2048),
)


class ForceWeapons:
    def selector(self, slot, obj):
        put(obj, 4, 64)
        obj[7] = obj[23] = 0
        if not self.r[0x98] or not self.r[0x3E]:
            return
        index = (slot - 0x160) // 32
        attached = bool(self.r[0x3F])
        table = 0x1B80 + 48 * index + 24 * attached
        action = weapons.selector(self.program, table, self.r[0x3E], self.r[0x3C])
        if action == 0x3D59:
            return
        self.calls["select"] += 1
        if not attached:
            group, part = divmod(index, 4)
            if not part:
                self.r[0x99] = 1
                return
            put(obj, 10, word(obj, 0))
            if self.r[0x99]:
                self.r[0x99] = 0
                for offset, value in zip((16, 18, 20), SPREAD[group]):
                    put(obj, offset, value)
                put(obj, 0, 0x3EA7)
        elif action < 0x4991:
            self.arm_blue(slot, obj, index)
        elif action < 0x4D27:
            self.arm_yellow(obj, index)
        elif action in (0x4D27, 0x4D77):
            second = action == 0x4D77
            if second and word(self.r, slot - 256) == 0x49CF:
                return
            obj[22], obj[23] = 0, 5
            self.box(obj)
            obj[6] = self.palette(0x3D)
            self.sound(0x3D)
            weapons.start_red(obj, self.r[0x6A], second)
        else:
            self.arm_side(slot, obj, index)

    def arm_blue(self, slot, obj, index):
        ray, part = divmod(index, 8)
        if not part:
            self.r[0x99] = int(not any(self.r[slot + 32 * n + 7] for n in range(1, 8)))
        if not self.r[0x99]:
            return
        if not part & 1:
            self.box(obj)
        put(obj, 10, word(obj, 0))
        if ray < 2:
            obj[12] = 2 * ray
        obj[2] = 1 + 2 * part
        obj[23] = ((2, 0, 0, 1, 0, 0, 1, 0) if ray < 2 else (2, 0, 0, 0, 1, 0, 0, 0))[
            part
        ]
        obj[3] = int(not obj[23])
        put(obj, 0, 0x42B1 if ray < 2 else 0x448E)
        if part == 1:
            self.sound(0x3B)

    def arm_yellow(self, obj, index):
        ray, part = divmod(index, 8)
        put(obj, 10, word(obj, 0))
        obj[12], obj[13] = 4 * ray, 2 * ray
        obj[2], obj[3] = max(1, 2 * part), int(bool(part))
        if not part:
            obj[23] = 4 if self.r[0x3E] == 3 else 2
            self.box(obj)
            self.sound(0x3C)
        put(obj, 0, 0x4763)

    def retire_ray(self, obj):
        self.release(obj[6])
        put(obj, 0, word(obj, 10))

    def delay_ray(self, slot, obj):
        state = word(obj, 0) + 1024
        yellow = state in (0x4B63, 0x4B9B)
        straight = state in (0x488E, 0x48BA)
        orb = memoryview(self.r)[0x60:0xA0]
        if state == 0x4B63:
            weapons.start_yellow(obj, orb)
        elif state in (0x46B1, 0x488E):
            weapons.start_blue(obj, orb, straight)
        if not yellow:
            self.scroll_object(obj)
        self.box(obj)
        obj[2] = (obj[2] - 1) & 255
        if obj[2]:
            return
        obj[6] = self.palette(0x3D)
        obj[7] = 112
        put(obj, 0, 0x47C9 if yellow else 0x44EE if straight else 0x4311)
        if self.blocked(word(obj, 4), word(obj, 8)):
            self.retire_ray(obj)

    def ray(self, slot, obj):
        mode = word(obj, 0)
        yellow = mode == 0x47C9
        straight = mode == 0x44EE
        self.calls["yellow" if yellow else "straight" if straight else "diagonal"] += 1
        if yellow:
            previous = memoryview(self.r)[slot - 32 : slot]
            art = weapons.yellow(
                self.program,
                obj,
                previous,
                self,
                word(self.r, 0x2ED0),
                word(self.r, 0x2ED6),
                self.tick,
            )
        else:
            art, bounced = weapons.blue(
                self.program, obj, self, word(self.r, 0x2ED0), straight
            )
            if bounced and word(obj, 10) in (0x3980, 0x3ABE, 0x3BFE):
                self.sound(0x3B)
        self.draw(obj, art)
        if bounds(word(obj, 4), word(obj, 8))[0]:
            self.retire_ray(obj)
            return
        obj[7] = (obj[7] - 1) & 255
        if not obj[7]:
            self.retire_ray(obj)
            return
        if obj[3]:
            previous_state = word(self.r, slot - 32)
            if yellow and previous_state == 0x4900:
                put(obj, 0, 0x4900)
                put(obj, 16, 24)
            elif previous_state != mode:
                self.retire_ray(obj)
            return
        if yellow:
            self.box(obj, 0x21D4)
        if not obj[23]:
            put(obj, 0, 0x4900 if yellow else 0x456A if straight else 0x4467)
            put(obj, 16, 24)
        elif not yellow:
            self.box(obj, 0x210C)

    def ray_impact(self, slot, obj):
        base = {0x4900: 0x21BC, 0x4E88: 0x26AC}.get(word(obj, 0), 0x20F4)
        obj[23] = 0
        offset = word(obj, 16) - 6
        put(obj, 16, offset)
        self.draw(obj, base + offset)
        if not offset:
            self.retire_ray(obj)

    def arm_side(self, slot, obj, index):
        part = index % 8
        if index >= 8 and word(self.r, slot - 256) == 0x4E0F:
            return
        if part <= 2:
            source = 0x120 if part == 1 else 0x140
            if word(self.r, source) != (0x2D50 if part == 1 else 0x2F11):
                return
            weapons.place(obj, word(self.r, source + 4), word(self.r, source + 8))
        else:
            weapons.place(
                obj,
                word(self.r, 0x64) - 16,
                word(self.r, 0x68) + (8 if part == 3 else -8),
            )
        put(obj, 10, word(obj, 0))
        put(obj, 12, 0x267C if part & 1 else 0x2694)
        put(obj, 0, 0x4E0F)

    def side_ray(self, slot, obj):
        if word(obj, 0) == 0x4E0F:
            rear = self.r[0x6A]
            put(obj, 20, -8 if rear else 8)
            if rear:
                put(obj, 12, word(obj, 12) + 12)
            obj[23] = 2
            self.box(obj)
            obj[6] = self.palette(0x3D)
            if self.r[62] < 3:
                self.sound(0x3F)
            put(obj, 0, 0x4E42)
        self.calls["side_shot"] += 1
        put(obj, 4, word(obj, 4) + word(obj, 20))
        self.draw(obj, word(obj, 12) + (6 if self.tick & 4 else 0))
        self.box(obj, 0x26DC)
        x, y = word(obj, 4), word(obj, 8)
        if bounds(x, y)[0]:
            self.retire_ray(obj)
            return
        if obj[23]:
            self.square(x, y)
            if not self.blocked(x, y):
                return
        put(obj, 0, 0x4E88)
        put(obj, 16, 48)

    def helix(self, slot, obj):
        anchored = word(obj, 0) == 0x49CF
        self.calls["helix" if anchored else "red"] += 1
        orb = memoryview(self.r)[0x60:0xA0] if anchored else None
        art = weapons.red_frame(obj, orb)
        for offset in (0, 6, 12, 18):
            self.draw(obj, art + offset)
        self.box(obj, word(obj, 12))
        x, y = word(obj, 4), word(obj, 8)
        if anchored:
            if not obj[16]:
                sign = -1 if obj[21] & 128 else 1
                # First frame clears the wide muzzle, then five points along the axis.
                for dx in (-72, -60):
                    for dy in (-12, 0, 12):
                        self.clear_force_area(x + sign * dx, y + dy)
                for dx in (-48, -34, -20, -6, 8):
                    self.clear_force_area(x + sign * dx, y)
            if not weapons.red_release(obj, self):
                self.retire_ray(obj)
        else:
            put(obj, 16, word(obj, 16) + 1)
            if obj[23] and not bounds(x, y)[0]:
                self.clear_orb(obj)
                if not self.blocked(x, y):
                    return
            self.retire_ray(obj)
