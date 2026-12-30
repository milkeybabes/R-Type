"""$565A publishes last tick's dirty rows. $5701 builds the next rows."""

from .force import word, put

BANKS = ((0x2D34, 0x2134, 0x8000, 0x3B000), (0x2DF4, 0x2734, 0xC000, 0x3D400))


def publish(r, video):
    for requests, buffer, out, _ in BANKS:
        for bank in range(16):
            dirty = requests + bank * 12 + 6
            if word(r, dirty):
                put(r, dirty, 0)
                for channel in range(3):
                    src = buffer + bank * 32 + channel * 512
                    dst = out + bank * 32 + channel * 1024
                    video[dst : dst + 32] = r[src : src + 32]


def prepare(r, program, tick):
    for requests, buffer, _, source in BANKS:
        for bank in range(16):
            p = requests + 12 * bank
            if not r[p + 1] & 128:
                continue
            fade = word(r, p + 4)
            if fade and tick & word(r, p + 8):
                continue
            src = source + r[p] * 48
            dst = buffer + bank * 32
            changed = 0
            threshold = word(r, p + 10)
            for channel in range(3):
                pos = dst + channel * 512
                row = program[src + channel : src + 48 : 3]
                if not fade:
                    r[pos : pos + 32 : 2] = row
                    r[pos + 1 : pos + 32 : 2] = bytes(16)
                    continue
                for n, target in enumerate(row):
                    index = pos + n * 2
                    current = word(r, index)
                    if target < current:
                        put(r, index, current - 1)
                    elif target > current and target - current >= threshold:
                        put(r, index, current + 1)
                    else:
                        continue
                    changed += 1
            put(r, p + 6, 1)
            if fade:
                put(r, p + 2, changed)
                put(r, p + 10, (threshold - 1) & 65535 or 1)
                if threshold != 1 or changed:
                    continue
            r[p + 1] = 0
