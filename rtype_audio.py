#!/usr/bin/env python3
"""
R-Type (Irem, 1987) audio player - no CPU emulation, no game data inside.

It opens your imported world.dat or rtype.zip, reads the music and sound effects out of the one chip
that holds them (rt_r-l1-b.3c), and plays them through a model of the arcade board's
Yamaha YM2151 FM synthesiser. Needs Python 3.8+ and numpy (pip install numpy).

  python rtype_audio.py                    interactive menu
  python rtype_audio.py list               every tune and sound effect
  python rtype_audio.py play 2             one tune (or several: play 2 3 5)
  python rtype_audio.py play s80 s86       sound effects
  python rtype_audio.py play all           all the music (or: play sounds)
  python rtype_audio.py notes 2            what each voice plays
  python rtype_audio.py wav 2              save as WAV (or: wav all, wav sounds)
Options:  --rom PATH     zip or folder (default: imported data, then rtype.zip)
          --loop N       times through the repeating part (default 2, then the game's own fade)
          --voices 1,3   play only these voices (1-8)
          --out DIR      where WAVs go
"""
import argparse, io, math, os, re, shutil, subprocess, sys, tempfile, time, wave, zipfile, zlib
try: import numpy as np
except ImportError: sys.exit('This player needs numpy:  pip install numpy')

CHIP = 'rt_r-l1-b.3c'; CRC = 0x0DF3573D
RATE = 3579545 / 64                             # samples a second made by the YM2151
OUT = 48000                                     # sample rate of what you hear
TICK = 224                                      # the music driver runs once every 224 samples (250 times a second)

MUSIC = [(37, 'Title'), (31, 'Start ~ Battle Theme (Stage 1)'), (1, 'Battle Theme (Stage 1, after losing a ship)'),
         (4, 'Monster Beat (Stage 2)'), (7, 'Battle Pressure (Stage 3)'), (10, 'Granulationes (Stage 4)'),
         (16, 'Monster Lurking in the Cave (Stage 5)'), (13, 'Scramble Crossroad (Stage 6)'), (19, 'Dream Island (Stage 7)'),
         (22, 'Uterus (Stage 8)'), (25, 'Boss Theme'), (28, 'Return in Triumph (Stage Clear)'), (43, 'Like a Hero (All Stages Clear)'),
         (40, 'Name Entry'), (34, 'The End of the War (Game Over)')]          # (command the game sends, title)
SOUNDS = {48: 'Shot', 50: 'Beam charging', 53: 'Your ship is destroyed', 54: 'Force launched', 55: 'Force docks', 56: 'Extra ship',
          64: 'Name entry: move', 65: 'Name entry: choose', 99: 'Coin'}
SOUNDS.update({121 - i: 'Continue countdown %d' % (9 - i) for i in range(10)})
HIDDEN = {51, 76, 77, 78, 79, 91}               # stop commands, and single voices of a tune
SFX = 1000                                      # sound effect n is item SFX + n; tunes are items 1, 2, 3 ...


# ---- ROM --------------------------------------------------------------------------------
def find_rom(path):
    if path: return path
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'world.dat')
    if os.path.isfile(local): return local
    for d in (os.getcwd(), os.path.dirname(os.path.abspath(__file__))):
        for n in ('rtype.zip', 'rtype', CHIP):
            if os.path.exists(os.path.join(d, n)): return os.path.join(d, n)
    sys.exit('Cannot find rtype.zip. Put it next to this script, or use --rom PATH.')

def load_rom(path):
    """The sound program and its music are the first half of a single chip."""
    if os.path.basename(path) == 'world.dat':
        from game.rom import Rom
        return Rom(destination=path).sound
    try:
        if os.path.isdir(path): path = os.path.join(path, CHIP)
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z: data = z.read(CHIP)
        else:
            with open(path, 'rb') as f: data = f.read()
    except (OSError, KeyError, zipfile.BadZipFile) as e: sys.exit('Could not read %s from %s: %s' % (CHIP, path, e))
    if zlib.crc32(data) != CRC: sys.exit('%s is not the chip from the original "rtype" set.' % path)
    return data[:0x8000]


# ---- the music driver ----------------------------------------------------------------------
def divide(n, d):
    """The driver's own 16-bit division, including what it does when d is larger than n."""
    a = 0; q = d
    while n >= q and q < 0x10000: a += 1; q <<= 1
    if a: return n // d & 0xFFFF
    q >>= 1; r = n; b = 0
    for _ in range(256):
        c = r >= q
        if c: r -= q
        b = (b << 1 | c) & 0xFFFF; r = r << 1 & 0xFFFF
    return b

class Driver:
    """Does what the game's sound program does, tick by tick, and lists its writes to the
    synthesiser as (time in samples, register, value). F holds 16 slots of 16 bytes (voices
    and running effects), G says which command owns which voices: same layout as the original."""
    def __init__(self, rom):
        self.m = rom; self.F = bytearray(256); self.G = bytearray([255] * 256)
        self.tl = [0] * 32; self.kc = [0] * 16; self.mask = [0] * 8; self.busy = [0] * 9
        self.stack = {}; self.free = 8; self.sync = 0; self.iy = None
        self.t = 0; self.at = 0.0; self.out = []; self.notes = []; self.jumps = {}
        for r in range(0xE0, 0x100): self.w(r, 15)
        for c in range(8): self.w(8, c)
    def w(self, r, v): self.out.append((int(self.at), r & 255, v & 255)); self.at += 3.4
    def word(self, a): return self.m[a] | self.m[a + 1] << 8
    def slot(self):
        for b in range(0, 256, 16):
            if not self.F[b]: return b
        return None

    # --- commands from the game
    def command(self, n):
        F, G, m = self.F, self.G, self.m; p = self.word(0x1000 + 2 * n); c = m[p]; p += 1
        if c >= 0x30: return
        voices = (c & 7) + 1; kind = c & 0xF0; target = n
        if kind == 0x20: return self.fade(p)
        if kind == 0x10:
            target = m[p]; p += 1
            if G[target] == 255: return
        for i in range(voices):
            d = self.word(p); p += 2; pri = m[d]; d += 1
            g = G[target]
            if g != 255:
                G[g] = 0; b = G[(g + 2 + i) & 255]
                if b != 255: self.replace(b, d, kind); continue
            if kind == 0x10: continue
            if not self.free and not self.steal(pri): continue
            b = self.slot()
            if b is None: return
            F[b] = pri; F[b + 1] = target; F[b + 4] = 0; F[b + 6] = 0x11
            F[b + 9], F[b + 10], F[b + 11] = d & 255, d >> 8, 255; F[b + 12:b + 16] = bytes(4)
            g = next((x for x in range(0x80, 256, 16) if G[x] == 0), None)
            if g is None:
                g = next((x for x in range(0x80, 256, 16) if G[x] == 255), None)
                if g is None: return
                G[g] = 0; G[target] = g
            G[g + 1] = G[g + 1] + 1 & 255; F[b + 3] = i; G[g + 2 + i] = b; self.free -= 1
            c = self.busy.index(0); self.busy[c] = 1; F[b + 2] = c
        if G[target] != 255: G[G[target]] = target

    def replace(self, b, d, kind):
        F = self.F; F[b + 9], F[b + 10] = d & 255, d >> 8; F[b + 4] = 0; F[b + 12:b + 16] = bytes(4)
        if kind == 0x10: return
        a = F[b + 11]; F[b + 11] = 255
        while a != 255: F[a] = 0; a = F[a + 11 & 255]

    def steal(self, pri):
        """No voice free: take the least important one, if it is less important than this."""
        F, G = self.F, self.G; worst = 0; b = None
        for x in range(0, 256, 16):
            if F[x] < 128 and F[x] >= worst: worst = F[x]; b = x
        if pri >= worst: return False
        self.leave(b); self.w(8, F[b + 2]); self.busy[F[b + 2]] = 0; a = b
        while a != 255: F[a] = 0; a = F[a + 11 & 255]
        self.free += 1; return True

    def leave(self, b):
        """Take voice b out of its command's list."""
        F, G = self.F, self.G; cmd = F[b + 1]; g = G[cmd]
        G[g + 2 + (F[b + 3] & 7)] = 255; G[g + 1] = G[g + 1] - 1 & 255
        if G[g + 1] == 255:
            G[g] = 255
            if G[g + 10] != 255: F[G[g + 10]] = 0; G[g + 10] = 255
            G[cmd] = 255

    def fade(self, p):
        F, G, m = self.F, self.G, self.m; g = G[m[p]]
        if g == 255 or G[g + 10] != 255: return
        b = self.slot()
        if b is None: return
        G[g + 10] = b; G[g + 11] = 0; x, steps = m[p + 1], m[p + 2]
        q = divide((0x7F - x & 255) << 8 | steps * 4 >> 8, steps * 4)
        F[b], F[b + 1], F[b + 2], F[b + 3] = 0x82, g, q & 255, q >> 8; F[b + 4:b + 7] = bytes(3); F[b + 7] = steps

    # --- one tick
    def tick(self):
        self.t += TICK; self.at = max(self.at, self.t); F = self.F
        for b in range(0, 256, 16):
            s = F[b]
            if not s: continue
            self.at += .7
            if s >= 128: (self.wobble, self.glide, self.fading)[s & 127](b); continue
            n = F[b + 12] | F[b + 13] << 8
            if n: n -= 1; F[b + 12], F[b + 13] = n & 255, n >> 8; continue
            if F[b + 3] & 128: F[b + 3] &= 127; self.w(8, F[b + 2])
            n = F[b + 14] | F[b + 15] << 8
            if n: n -= 1; F[b + 14], F[b + 15] = n & 255, n >> 8; continue
            self.events(b)

    def length(self, b, c):
        """Ticks for a note length: bits are quarters, eighths ... of the tempo; bit 7 = triplet."""
        d = self.F[b + 5] * 4; n = 0
        for i in range(6):
            if c >> i & 1: n += d
            d >>= 1
        return divide(n, 3) if c & 128 else n

    def hold(self, b, on, off): F = self.F; F[b + 12], F[b + 13], F[b + 14], F[b + 15] = on & 255, on >> 8 & 255, off & 255, off >> 8 & 255
    def timing(self, b, c):
        F = self.F; n = self.length(b, c); g = F[b + 6]
        if not g & 15: F[b + 3] &= 127; self.hold(b, 0, n - 1); return
        F[b + 3] |= 128; q = divide(n, g & 15); on = q * (g >> 4) & 0xFFFF; self.hold(b, on - 1, n - on)

    def events(self, b):
        F, m = self.F, self.m; p = F[b + 9] | F[b + 10] << 8; ch = F[b + 2]
        while True:
            at = p; c = m[p]; p += 1; op = c >> 3; self.at += 1
            if op < 2:                                              # note / rest-or-tie
                if op == 0:
                    if self.sync: self.w(1, 2); self.w(1, 0)
                    k = (F[b + 7] & 0xF0 | m[p]) - 2 & 255; p += 1; e = F[b + 11]
                    q = p & 0xFF00                                  # bug in the original: it looks in the music data, not in its slots
                    if e != 255 and (m[q | e] == 0x81 or m[q | e + 3 & 255] & 128): self.kc[2 * ch] = 0; self.kc[2 * ch + 1] = k
                    else: self.w(0x28 + ch, k)
                    self.w(8, self.mask[ch] << 3 | ch); self.notes.append((self.t, ch, k, F[b + 1]))
                if c & 7 == 1: n = m[p]; p += 1
                else: n = F[b + 8]
                self.timing(b, n); break
            elif op == 2:                                           # loudness of the four operators
                fade = self.G[self.G[F[b + 1]] + 11 & 255]; q = 0x1678 + 4 * m[p]; p += 1
                for i in range(4):
                    v = self.tl[4 * ch + i] = m[q + i]
                    if F[b + 7] >> i & 1 and F[b + 3] & 64: v += fade; v = 0x7F if v > 255 else v
                    self.w(0x60 + ch + 8 * i, v)
            elif op == 3: F[b + 8] = m[p] & 127; p += 1             # default note length
            elif op == 4: F[b + 7] = m[p] << 4 & 0xF0 | F[b + 7] & 15; p += 1          # octave
            elif op == 5: F[b + 6] = m[p] << 4 & 0xF0 | m[p + 1] & 15; p += 2          # how much of a note sounds
            elif op == 6:                                           # instrument
                q = 0x134C + 29 * m[p]; p += 1; self.mask[ch] = m[q]; alg = m[q + 1]; self.w(0x20 + ch, alg); alg &= 7
                F[b + 7] = F[b + 7] & 0xF0 | (8 if alg < 4 else 15 if alg == 7 else 14)
                self.w(0x30 + ch, m[q + 2]); self.w(0x38 + ch, (m[q + 4] << 4 | m[q + 3]) & 0x73)
                for i in range(4): self.w(0x40 + ch + 8 * i, m[q + 5 + i])
                for i in range(16): self.w(0x80 + ch + 8 * i, m[q + 13 + i])
            elif op == 7: self.w(m[p] + ch, m[p + 1]); p += 2       # any register
            elif op == 8:                                           # vibrato generator
                self.w(0x18, m[p]); self.w(0x1B, m[p + 1]); self.w(0x19, m[p + 2] & 127); self.w(0x19, m[p + 3] | 128)
                self.sync = m[p + 4]; p += 5
            elif op == 9: self.start_wobble(b, ch, 0x19A4 + (m[p] * 4 & 255)); p += 1
            elif op == 10: self.stop_effects(b)
            elif op == 11:
                self.stack[ch, F[b + 4]] = p + 2; F[b + 4] += 1; p = at + self.word(p) & 0xFFFF
            elif op == 12: F[b + 4] = F[b + 4] - 1 & 255; p = self.stack.get((ch, F[b + 4]), at)
            elif op == 13: F[b + 5] = m[p]; p += 1                  # tempo
            elif op == 14:
                p = at + self.word(p) & 0xFFFF
                if p <= at: self.jumps.setdefault((ch, at), []).append(self.t)
            elif op == 15: F[b + 7] = F[b + 7] + 16 & 255
            elif op == 16: F[b + 7] = F[b + 7] - 16 & 255
            elif op == 17:
                p = self.start_glide(b, ch, p)
                if self.glided: break
            else: return self.finish(b, ch)
        F[b + 9], F[b + 10] = p & 255, p >> 8

    def finish(self, b, ch):
        F = self.F; a = F[b + 11]
        while a != 255: F[a] = 0; a = F[a + 11 & 255]
        self.leave(b); self.free += 1; self.busy[ch] = 0
        for r in range(0xE0 + ch, 0x100, 8): self.w(r, 255)
        self.w(8, ch); F[b] = 0

    # --- effects that run beside a voice
    def start_wobble(self, b, ch, d):
        F, m = self.F, self.m; n = self.slot()
        if n is None: return
        F[b + 11] = n; F[n] = 0x80; F[n + 1] = ch
        if not m[d]: return
        F[n + 2] = m[d]; F[n + 3] = m[d + 1] & 0x83
        if not m[d + 2]: return
        F[n + 4] = m[d + 2]
        if not m[d + 3]: return
        F[n + 5] = m[d + 3]; q = divide(m[d + 2] << 8, m[d]); F[n + 6], F[n + 7] = q & 255, q >> 8
        F[n + 8:n + 11] = bytes(3); F[n + 11] = 255; F[n + 12:n + 16] = bytes(4)

    def stop_effects(self, b):
        F = self.F; a = F[b + 11]
        while a != 255:
            if F[a] == 0x80:
                F[a] = 0; ch = F[a + 1]
                if F[a + 3] & 128: self.w(0x30 + ch, self.kc[2 * ch]); self.w(0x28 + ch, self.kc[2 * ch + 1])
                else:
                    k = F[a + 5]
                    for i in range(4):
                        k >>= 1
                        if k: self.w(0x60 + ch + 8 * i, self.tl[4 * ch + i])
            e, d = F[a + 11 & 255], F[a + 12 & 255]; F[d + 11 & 255] = e
            if e == 255: return
            a = e

    def start_glide(self, b, ch, p):
        """Slide from one note to another over a note length."""
        F, m = self.F, self.m; self.glided = False; c = b
        while F[c + 11 & 255] != 255: c = F[c + 11 & 255]
        n = self.slot()
        if n is None: return p
        self.iy = n; self.glided = True
        lo, hi, size = m[p] - 2 & 255, m[p + 1] - 2 & 255, m[p + 2]; F[c + 11 & 255] = n
        F[n], F[n + 1], F[n + 2], F[n + 3], F[n + 4] = 0x81, ch, lo, hi, size; F[n + 13] = 0 if hi >= lo else 255; F[n + 12] = c
        s = F[n + 13]; f = lambda x: x + 1 + s >> 2 & 63
        x = abs(hi - lo) - abs((f(hi & 255) & 63) - f(lo & 255)); F[n + 5] = x & 255
        self.kc[2 * ch] = 0; self.kc[2 * ch + 1] = lo; F[n + 15] = (-s & 255) + lo >> 2 & 63
        self.w(0x30 + ch, 0); self.w(0x28 + ch, lo); self.w(8, ch); self.w(8, self.mask[ch] << 3 | ch)
        self.notes.append((self.t, ch, lo, F[b + 1]))
        t = self.length(b, size); q = divide(F[n + 5] << 8, t) * 2 & 0xFFFF; F[n + 6], F[n + 7] = q & 255, q >> 8
        F[n + 11] = 255; F[n + 14] = 1
        if F[b + 6] & 15: F[b + 3] |= 128; self.hold(b, t - 1, 0)
        else: F[b + 3] &= 127; self.hold(b, 0, t - 1)
        return p + 3

    def glide(self, b):
        F = self.F; F[b + 14] = F[b + 14] - 1 & 255
        if F[b + 14]: return
        F[b + 14] = 2; ch = F[b + 1]; cur = self.kc[2 * ch] | self.kc[2 * ch + 1] << 8; d = F[b + 6] | F[b + 7] << 8; down = F[b + 13] & 1
        cur = cur + (-d if down else d) & 0xFFFF; h = cur >> 8
        a = (h + 1 + F[b + 13] & 255); a = (a >> 2 | a << 6) & 63; x = a - F[b + 15]                    # skip the gaps in the key codes
        if x: h = h + x & 255; F[b + 15] = a
        self.kc[2 * ch], self.kc[2 * ch + 1] = cur & 255, h; self.w(0x28 + ch, h); self.w(0x30 + ch, cur)
        if (F[b + 3] >= h) if down else (h >= F[b + 3]):
            F[b] = 0; c = F[b + 12]; e = F[b + 11]; F[c + 11 & 255] = e
            if e != 255: F[e + 12 & 255] = c

    def add(self, b, sign):
        F = self.F; d = F[b + 6] | F[b + 7] << 8; v = (F[b + 8] | F[b + 9] << 8) + sign * d
        F[b + 8], F[b + 9] = v & 255, v >> 8 & 255; return v < 0 or v > 0xFFFF

    def wobble(self, b):
        """Repeating change of loudness, or of pitch."""
        F = self.F; ch = F[b + 1]; kind = F[b + 3]; mask = F[b + 5]
        if not kind & 128:
            if kind == 0:                                          # ramp
                if F[b + 9] >= F[b + 4]:
                    for i in range(4):
                        if mask >> i & 1: self.w(0x60 + ch + 8 * i, self.tl[4 * ch + i] - F[b + 9])
                    F[b + 8] = F[b + 9] = F[b + 13] = 0; return
                self.add(b, 1)
            else: self.triangle(b, F[b + 9] >= F[b + 4])
            for i in range(4):
                if mask >> i & 1: F[b + 15] = self.tl[4 * ch + i] + F[b + 9] & 127; self.w(0x60 + ch + 8 * i, F[b + 15])
            return
        n = F[b + 14]; F[b + 14] = n - 1 & 255
        if n: return
        F[b + 14] = 8; kf, kc = self.kc[2 * ch], self.kc[2 * ch + 1]
        if kind != 0x81:
            if (F[b + 10] << 2 | F[b + 9] >> 6) & 255 >= mask:
                F[b + 8] = F[b + 9] = F[b + 10] = 0; v = kf | kc << 8
            else:
                if self.add(b, 1): F[b + 10] = F[b + 10] + 1 & 255
                v = (F[b + 9] | F[b + 10] << 8) + ((kf | kf << 8) >> 2) << 2 & 0xFFFF
                if v >> 8 & 3 == 3: v = v + 256 & 0xFFFF; self.gap(b, 1)
            self.w(0x30 + ch, v); self.w(0x28 + ch, v >> 8); return
        if self.triangle(b, (F[b + 9] | F[b + 10] << 8) >= mask * 4): F[b + 10] = F[b + 10] + (-1 if F[b + 13] & 1 else 1) & 255
        base = self.m[0] | self.m[1] << 8 if self.iy is None else F[self.iy] | F[self.iy + 1] << 8
        v = (F[b + 9] | F[b + 10] << 8) + (base >> 2) << 2 & 0xFFFF
        if v >> 8 & 3 == 3: s = -1 if F[b + 13] & 1 else 1; v = v + 256 * s & 0xFFFF; self.gap(b, s)
        self.w(0x30 + ch, v); self.w(0x28 + ch, v >> 8); F[b + 14], F[b + 15] = v & 255, v >> 8

    def gap(self, b, s):
        F = self.F; v = F[b + 9] + 64 * s; F[b + 9] = v & 255
        if not 0 <= v < 256: F[b + 10] = F[b + 10] + s & 255

    def triangle(self, b, top):
        F = self.F
        if F[b + 13] & 1:
            if F[b + 8] | F[b + 9] | F[b + 10]: return self.add(b, -1)
            F[b + 13] = 0; return self.add(b, 1)
        if top: F[b + 13] = 255; return self.add(b, -1)
        return self.add(b, 1)

    def fading(self, b):
        F, G = self.F, self.G; n = F[b + 6]; F[b + 6] = n - 1 & 255
        if n: return
        F[b + 6] = 16; v = (F[b + 4] | F[b + 5] << 8) + (F[b + 2] | F[b + 3] << 8)
        if v > 0x7FFF: v = 0x7F00
        F[b + 4], F[b + 5] = v & 255, v >> 8; g = F[b + 1]; G[g + 11] = v >> 8; F[b + 7] = F[b + 7] - 1 & 255
        users = [G[g + 2 + i] for i in range(8)]; users = [x for x in users if x != 255]
        if F[b + 7]:
            for x in users:
                F[x + 3] |= 64; ch = F[x + 2]
                for i in range(4):
                    if F[x + 7] >> i & 1: self.w(0x60 + ch + 8 * i, min(127, self.tl[4 * ch + i] + F[b + 5]))
            return
        F[b] = 0; G[G[g]] = 255
        for x in users:
            self.free += 1; F[x] = 0; ch = F[x + 2]; self.busy[ch] = 0
            for r in range(0xE0 + ch, 0x100, 8): self.w(r, 255)
            self.w(8, ch); a = F[x + 11]
            while a != 255: F[a] = 0; a = F[a + 11 & 255]
        G[g:g + 11] = bytes([255] * 11)

    def state(self):
        """Everything that decides what happens next, for spotting when the music repeats."""
        return bytes(self.F), tuple(sorted(self.stack.items())), tuple(self.tl), tuple(self.mask)
    def playing(self): return any(x and x < 128 for x in self.F[::16])

def perform(rom, n, loops=2, limit=400, fade=True, least=0):
    """Play command n. Returns (driver, length in samples, start of loop or None, loop length)."""
    d = Driver(rom); d.at = d.t = 400.0; d.t = 448; d.command(n); seen = {}; start = length = None
    while d.t < limit * RATE:
        d.tick()
        if not d.playing(): return d, d.t + RATE, None, 0
        if start is None:
            k = d.state()
            if k in seen: start = seen[k]; length = d.t - start
            else: seen[k] = d.t
        elif d.t >= start + max(loops * length, least): break
    if start is None: start, length = 0, d.t
    if fade:
        ends = [(rom[d.word(0x1000 + 2 * i)] & 0xF0, i) for i in range(1, 128) if rom[d.word(0x1000 + 2 * i)] < 0x30
                and rom[d.word(0x1000 + 2 * i)] >= 0x10 and rom[d.word(0x1000 + 2 * i) + 1] == n]
        if ends: d.command(max(ends)[1])                            # the game's own fade-out, or its stop command
        end = d.t + 10 * RATE
        while d.playing() and d.t < end: d.tick()
    return d, d.t + RATE / 2, start, length


# ---- the synthesiser (YM2151) ---------------------------------------------------------------
def _tables():
    """The chip's sine and volume curves are logarithms, so they can be calculated."""
    q = [round(-math.log2(math.sin((i + .5) * math.pi / 512)) * 256) for i in range(256)]
    ph = np.arange(1024); half = np.where(ph & 256, ~ph, ph) & 255
    att = np.array(q)[half][None, :] + (np.arange(1024)[:, None] << 2)
    pw = np.array([round((2 ** (1 - (i + 1) / 256) - 1) * 1024) + 1024 << 2 for i in range(256)])
    v = pw[att & 255] >> (att >> 8); v[:, 512:] *= -1
    return v.astype(np.int16).ravel()
WAVE = _tables()                                            # index = loudness * 1024 + phase

def _steps():
    """How far a wave moves each sample, for every 1/64 of a semitone over the chip's range."""
    t = np.cumsum([1299] + [int(c) for c in (
        '11111112111211121111111211121112111111121112111211121112111211121112111211121112111211121112111211121112121112'
        '12111211121112111311121112121112121112111212111213111212121112121211121212111212121112121211121212111212121112'
        '12131112121212121113111212121212111411121212121211131212121212121213121212121212121212121212121212131212121221'
        '21212212121212212121231212212212122122121221221212212212122122121221231212212221221213121221222122121312221222'
        '12221222122212221222122312221222122212221222122222122213122222131222221312222213122222131222221312222213122222'
        '13221312231222221322131224122222132213122322213132222131332221313222213132222131322221313422213132222131332221'
        '31322221313422213132222331332221313222233133222131322223313422213132222331342221313222233135222131322223313')]) * 32                      # the real chip's table, kept as differences
    i = np.arange(-1024, 8 * 768 + 4096); o = np.clip(i, 0, 8 * 768 - 1)
    return (t[o % 768] >> (7 - o // 768)).astype(np.int64)
STEP = _steps()

DETUNE = [(0, 0, 1, 2)] * 4 + [(0, 1, 2, 2)] + [(0, 1, 2, 3)] * 3 + [(0, 1, 2, 4), (0, 1, 3, 4), (0, 1, 3, 4), (0, 1, 3, 5), (0, 2, 4, 5),
    (0, 2, 4, 6), (0, 2, 4, 6), (0, 2, 5, 7), (0, 2, 5, 8), (0, 3, 6, 8), (0, 3, 6, 9), (0, 3, 7, 10), (0, 4, 8, 11), (0, 4, 8, 12),
    (0, 4, 9, 13), (0, 5, 10, 14), (0, 5, 11, 16), (0, 6, 12, 17), (0, 6, 13, 19), (0, 7, 14, 20)] + [(0, 8, 16, 22)] * 4
DT2 = (0, 384, 500, 608)
def _increments():
    """Envelope increments for each of the 64 rates, over a cycle of 8."""
    slow = [(0, 1) * 4, (0, 1, 0, 1, 1, 1, 0, 1), (0, 1, 1, 1) * 2, (0, 1, 1, 1, 1, 1, 1, 1)]
    fast = [(0,) * 8, (0, 0, 0, 1) * 2, (0, 1) * 4, (0, 1, 1, 1) * 2]
    r = [(0,) * 8] * 2 + [(0, 1) * 4] * 4 + [(0, 1, 1, 1) * 2] * 2 + slow * 10
    for g in (1, 2, 4): r += [tuple(g << u for u in f) for f in fast]
    return [np.array(x) for x in r + [(8,) * 8] * 4]
RISE = _increments()

class Changes:
    """A value that changes at certain samples."""
    def __init__(self, v=0): self.t, self.x = [-1 << 40], [v]
    def set(self, t, v):
        if self.x[-1] == v: return
        if t == self.t[-1]: self.x[-1] = v
        else: self.t.append(t); self.x.append(v)
    def done(self): self.t, self.x = np.array(self.t), np.array(self.x, np.int64); return self
    def span(self, a, b):
        """Values for samples a..b-1: one number if it stays the same, else an array."""
        i = np.searchsorted(self.t, a, 'right') - 1; j = np.searchsorted(self.t, b, 'left')
        if j - i == 1: return self.x[i]
        e = np.append(self.t[i:j], b); e[0] = a
        return np.repeat(self.x[i:j], np.diff(e))

def envelope(events, total):
    """Loudness of one operator over the whole song, as (times, values). The chip updates it every 3rd
    sample; events are (sample, key or None, (attack, decay, sustain, release rates, sustain level))."""
    T, V = [np.array([-1 << 40])], [np.array([0x3FF])]
    env, mode, key, rates = 0x3FF, 3, 0, (0, 0, 0, 0, 0)       # modes: 0 attack, 1 decay, 2 sustain, 3 release
    for i, (t, k, r) in enumerate(events):
        if t >= total: break
        end = min(events[i + 1][0], total) if i + 1 < len(events) else total
        rates = r
        if k is not None and k != key:
            key = k
            if k and mode != 0:
                mode = 0
                if rates[0] >= 62: env = 0; T.append(np.array([t])); V.append(np.array([0]))
            elif not k: mode = 3
        c, last = -(-(t + 1) // 3), end // 3                   # envelope clocks with t <= 3c-1 < end
        while c <= last:
            if mode == 0 and env == 0: mode = 1
            if mode == 1 and env >= rates[4]: mode = 2
            rate = rates[mode]; sh = rate >> 2; inc = RISE[rate]
            if rate < 2 or (mode != 0 and env == 0x3FF) or (mode == 0 and rate >= 62): break
            step = 1 << max(0, 11 - sh); c = -(-c // step) * step
            if c > last: break
            if mode == 0:                                      # attack: a curve, one step at a time
                ts, vs = [], []
                while c <= last and env:
                    env += (~env * int(inc[(c // step) & 7])) >> 4; ts.append(3 * c - 1); vs.append(env); c += step
                T.append(np.array(ts)); V.append(np.array(vs))
                if env: break
                c += 1 - step
            else:                                              # everything else: a straight line down
                n = min((last - c) // step + 1, 2 * (0x400 - env) + 8)
                k3 = np.arange(n) + c // step; v = env + np.cumsum(inc[k3 & 7])
                stop = rates[4] if mode == 1 else 0x3FF
                j = int(np.searchsorted(v, stop)); j = min(j + 1, n); v = np.minimum(v[:j], 0x3FF)
                T.append(3 * step * k3[:j] - 1); V.append(v); env = int(v[-1]); c = (int(k3[j - 1]) * step) + 1
    return np.concatenate(T), np.concatenate(V)

BLOCK, WARM, CHUNK = 1 << 18, 160, 4096

def synth(writes, total, voices=range(8), progress=None):
    """Turn register writes into sound. Returns stereo samples at the chip's own rate."""
    total = int(total); reg = [0] * 256; reg[0x20:0x28] = [0xC0] * 8
    C = lambda v=0: Changes(v)
    alg = [C(0xC0) for _ in range(8)]; note = [C() for _ in range(8)]; sens = [C() for _ in range(8)]
    tl = [C() for _ in range(32)]; mul = [C(1) for _ in range(32)]; det = [C() for _ in range(32)]; dt2 = [C() for _ in range(32)]; ams = [C() for _ in range(32)]
    lfo, wavef, amd, pmd, hold, nz = C(16), C(), C(), C(), C(), C(); ev = [[] for _ in range(32)]; ons = [[] for _ in range(32)]; keys = [0] * 32
    def rates(o):
        c = o & 7; kc = reg[0x28 + c] >> 2 & 31; ks = kc >> (reg[0x80 + o] >> 6 ^ 3); f = lambda r: min(63, r + ks) if r else 0
        sl = reg[0xE0 + o] >> 4; sl |= sl + 1 & 16
        return (f((reg[0x80 + o] & 31) * 2), f((reg[0xA0 + o] & 31) * 2), f((reg[0xC0 + o] & 31) * 2), f((reg[0xE0 + o] & 15) * 4 + 2), sl << 5)
    for t, r, x in writes:
        if t >= total: break
        if r != 0x19: reg[r] = x
        o = r & 31; c = r & 7
        if r == 8:
            c = x & 7
            for bit, o in ((3, c), (4, c + 16), (5, c + 8), (6, c + 24)):
                k = x >> bit & 1
                if k != keys[o]:
                    keys[o] = k; ev[o].append((t, k, rates(o)))
                    if k: ons[o].append(t)
        elif r == 1: hold.set(t, x >> 1 & 1)
        elif r == 0x0F: nz.set(t, x)
        elif r == 0x18: lfo.set(t, (16 | x & 15) << (x >> 4))
        elif r == 0x19: (pmd if x & 128 else amd).set(t, x & 127)
        elif r == 0x1B: wavef.set(t, x & 3)
        elif 0x20 <= r < 0x28: alg[c].set(t, x)
        elif 0x28 <= r < 0x38:
            k = (reg[0x28 + c] & 127) << 6 | reg[0x30 + c] >> 2; note[c].set(t, k)
            if r < 0x30:
                for o in (c, c + 8, c + 16, c + 24):
                    ev[o].append((t, None, rates(o))); setdet(det[o], reg, o, t)
        elif 0x38 <= r < 0x40: sens[c].set(t, x)
        elif 0x40 <= r < 0x60: mul[o].set(t, (x & 15) * 2 or 1); setdet(det[o], reg, o, t)
        elif 0x60 <= r < 0x80: tl[o].set(t, (x & 127) << 3)
        elif r >= 0x80:
            ev[o].append((t, None, rates(o)))
            if 0xA0 <= r < 0xC0: ams[o].set(t, x >> 7)
            if 0xC0 <= r < 0xE0: dt2[o].set(t, DT2[x >> 6])
    for q in (*alg, *note, *sens, *tl, *mul, *det, *dt2, *ams, lfo, wavef, amd, pmd, hold, nz): q.done()
    E = []
    for o in range(32):
        t, v = envelope(ev[o], total) if o & 7 in voices else (np.array([-1 << 40]), np.array([0x3FF]))
        e = Changes(); e.t, e.x = t, v.astype(np.int64); E.append(e)
    phase = [0] * 32; count = 0; out = np.zeros((2, total), np.int32); s0 = -WARM
    while s0 + WARM < total:                                    # blocks overlap a little so feedback can settle
        a = max(0, s0); b = min(total, s0 + WARM + BLOCK); n = b - a; keep = b - 2 * WARM - a; stop = b if b == total else b - WARM
        inc = np.where(np.broadcast_to(hold.span(a, b), n), 0, lfo.span(a, b)); s = np.cumsum(inc)
        z = np.nonzero(np.broadcast_to(hold.span(a, b), n))[0]; s += count
        if len(z): last = np.zeros(n, np.int64); last[z] = s[z]; s -= np.maximum.accumulate(last)
        if b < total: count = int(s[keep - 1])
        turn = s >> 22 & 255; shape = wavef.span(a, b); hiss = 0
        if np.any(shape == 3):                                  # random shape: a new value each time the oscillator moves on
            w = np.zeros(n, np.int64); w[1:][turn[1:] != turn[:-1]] = 1; w = np.maximum.accumulate(w * np.arange(n)); q = random_bits()
            k = 2 * (a + w) - 1 - 17; hiss = sum(q[(k - j) % 131071].astype(np.int64) << j for j in range(8))
            if a: hiss = np.where(w, hiss, random_value)
            hiss = np.where((turn == 0) & (turn[np.maximum(w - 1, 0)] != 255) & (w > 0), 0, hiss)      # after a reset the first value is empty
            if b < total: random_value = int(hiss[keep - 1])
        am, pm = vibrato(turn, shape, hiss); am = am * amd.span(a, b) >> 7; pm = pm * pmd.span(a, b) >> 7
        jobs = []
        for c in voices:
            ops = (c, c + 16, c + 8, c + 24); P, L = [], []
            env = [E[o].span(a, b) for o in ops]
            silent = all(np.min(e) >= 0x380 for e in env)
            se = sens[c].span(a, b); ps = se >> 4 & 7; asn = se & 3
            sway = 0
            if np.any(ps) and pmd.x.any():
                ps = np.broadcast_to(ps, n); sway = np.where(ps == 0, 0, np.where(ps < 6, pm >> np.maximum(6 - ps, 0), pm << np.maximum(ps - 5, 0)))
            k = note[c].span(a, b); base = (k >> 10) * 768 + ((k >> 6 & 15) - (k >> 8 & 3)) * 64 + (k & 63) + 1024 + sway
            for o, e in zip(ops, env):
                f = np.broadcast_to((STEP[base + dt2[o].span(a, b)] + det[o].span(a, b)) * mul[o].span(a, b) >> 1, n)
                p = np.cumsum(f) + phase[o]
                on = np.array(ons[o]); on = on[(on >= a) & (on < b)] - a if len(on) else on
                if len(on):                                     # a new note starts its waves from zero
                    base0 = p[on] - f[on]; w = np.zeros(n, np.int64); w[on] = np.diff(np.concatenate(([0], base0))); p -= np.cumsum(w)
                if b < total: phase[o] = int(p[keep - 1])
                if silent: continue
                x = e + tl[o].span(a, b)
                if np.any(asn) and ams[o].x.any(): x = x + np.where(np.broadcast_to((asn > 0) & (ams[o].span(a, b) > 0), n), am << np.maximum(asn - 1, 0), 0)
                P.append((p >> 10 & 1023).astype(np.int32)); L.append(np.broadcast_to(np.minimum(x, 1023) << 10, n).astype(np.int32))
            if not silent: jobs.append((c, P, L, np.broadcast_to(alg[c].span(a, b), n)))
        if jobs:
            first = feedback([(P[0], L[0], g) for _, P, L, g in jobs], n)
            for (c, P, L, g), o1 in zip(jobs, first):
                y = voice(P, L, g, o1, noise(nz, a, b) if c == 7 else None); w = slice(a if a == 0 else a + WARM, stop)
                for ch in (0, 1): out[ch, w] += np.where(g >> (6 + ch) & 1, y, 0)[w.start - a:stop - a]
        s0 = b - 2 * WARM if b < total else total
        if progress: progress(b / total)
    return out

def setdet(q, reg, o, t):
    d = reg[0x40 + o] >> 4 & 7; v = DETUNE[reg[0x28 + (o & 7)] >> 2 & 31][d & 3]; q.set(t, -v if d & 4 else v)

def vibrato(i, w, hiss):
    """The chip's slow oscillator: (loudness, pitch) for each of its wave shapes."""
    tri = np.where(i & 128, i << 1, ~i << 1) & 255
    am = np.choose(w, [i ^ 255, np.where(i & 128, 0, 255), tri, hiss + 0 * i])
    pm = np.choose(w, [i, np.where(i & 128, 128, 127), np.where(i & 64, tri, ~tri & 255), hiss + 0 * i])
    return am, np.where(pm > 127, pm - 256, pm)

def feedback(jobs, n):
    """Operator 1 feeds back into itself, so each sample needs the two before it. The song is cut into
    slices that all run side by side, each starting a little early to pick up the right sound."""
    cols = -(-n // CHUNK); size = CHUNK + WARM; W = cols * len(jobs)
    pad = lambda x: np.concatenate((np.zeros(WARM, x.dtype), x, np.zeros(cols * CHUNK - n, x.dtype)))
    cut = lambda x: np.lib.stride_tricks.sliding_window_view(pad(x), size)[::CHUNK][:cols]
    P = np.concatenate([cut(p) for p, _, _ in jobs]).T.copy(); L = np.concatenate([cut(l) for _, l, _ in jobs]).T.copy()
    fb = np.concatenate([cut((g >> 3 & 7).astype(np.int32)) for _, _, g in jobs]).T.copy()
    y = np.empty((size, W), np.int16); y1 = np.zeros(W, np.int32); y2 = np.zeros(W, np.int32); on = -(fb > 0).astype(np.int32); sh = 10 - fb
    same = (fb == fb[0]).all(); s, k = sh[0], on[0]; tmp = np.empty(W, np.int32)
    for i in range(size):
        if not same: s, k = sh[i], on[i]
        np.add(y1, y2, tmp); np.right_shift(tmp, s, tmp); np.bitwise_and(tmp, k, tmp); np.add(tmp, P[i], tmp); np.bitwise_and(tmp, 1023, tmp)
        np.bitwise_or(tmp, L[i], tmp); WAVE.take(tmp, out=y[i], mode='wrap'); y2, y1 = y1, y2; y1[:] = y[i]
    y = y[WARM:].T.reshape(len(jobs), -1)[:, :n]
    return y.astype(np.int32)

def voice(P, L, g, o1, hiss):
    """Wire the four operators together in one of eight ways."""
    f = lambda i, mod: WAVE[(P[i] + (mod >> 1) & 1023) | L[i]].astype(np.int32)
    g = g & 7; kinds = np.unique(g); r = np.zeros(len(g), np.int32)
    for k in kinds:
        w = slice(None) if len(kinds) == 1 else np.nonzero(g == k)[0]
        a = o1[w]; f = lambda i, mod: WAVE[(P[i][w] + (mod >> 1) & 1023) | L[i][w]].astype(np.int32)
        s16 = lambda v: (v + 32768 & 65535) - 32768
        b = f(1, a if k in (0, 3, 4, 5, 6) else 0 * a)
        c = f(2, {0: b, 1: s16(a + b), 2: b, 5: a}.get(k, 0 * a))
        if hiss is not None and hiss[1]: m = (L[3][w] >> 10 ^ 1023) << 1; d = np.where(hiss[0][w], -m, m)
        else: d = f(3, {0: c, 1: c, 2: s16(a + c), 3: s16(b + c), 4: c, 5: a}.get(k, 0 * a))
        r[w] = d + (b if k >= 4 else 0) + (c if k >= 5 else 0) + (a if k == 7 else 0)
    return r

def random_bits():
    """The chip's 17-bit random generator, one full cycle."""
    global BITS
    if BITS is None:
        r = 1; q = []
        for _ in range(131071): r = (r << 1 | (r >> 16 ^ r >> 13 ^ 1) & 1) & 0x1FFFF; q.append(r & 1)
        BITS = np.array(q, np.int8)
    return BITS
BITS = None

def noise(nz, a, b):
    """Noise for voice 8, or None when it is switched off."""
    x = nz.span(a, b)
    if not np.any(x & 128): return None
    p = int(np.max(x) & 31 ^ 31) + 1
    return random_bits()[((2 * np.arange(a, b) + 2) // p * p - 18) % 131071], True

def finish(x):
    """The board's converter keeps 10 significant bits; then change to an ordinary sample rate."""
    x = np.clip(x, -32768, 32767); m = np.abs(x ^ (x >> 31)); e = np.maximum(np.frexp(m.astype(np.float64))[1] - 9, 0); x = x & ~((1 << e) - 1)
    n = x.shape[1]; k = -(-n // 5593); y = np.zeros((2, k * 5593)); y[:, :n] = x                # 55,930 -> 48,000 samples a second
    f = np.fft.rfft(y); keep = k * 2400 + 1; f = f[:, :keep]; f[:, -1] = 0
    y = np.fft.irfft(f, k * 4800) * (4800 / 5593)
    return y[:, :int(n * 4800 / 5593)].T

# ---- output ----------------------------------------------------------------------------------
def command_for(n): return n - SFX if n >= SFX else MUSIC[n - 1][0]
def title(n): return SOUNDS.get(n - SFX, 'Unnamed %d' % (n - SFX)) if n >= SFX else MUSIC[n - 1][1]
def label(n): return 's%d' % (n - SFX) if n >= SFX else '%2d' % n
def effects(rom):
    """Commands above the music that start something."""
    r = []
    for i in range(48, 128):
        p = rom[0x1000 + 2 * i] | rom[0x1001 + 2 * i] << 8
        if rom[p] < 0x10 and i not in HIDDEN: r.append(SFX + i)
    return r

def produce(rom, n, loops=2, voices=range(8), progress=None):
    d, length, start, period = perform(rom, command_for(n), loops, least=2.5 * RATE if n >= SFX else 0)
    x = synth(d.out, length, voices if n < SFX else range(8), progress)
    y = np.clip(finish(x) * 1.9, -32767, 32767).astype(np.int16)
    y = y[int(OUT * 448 / RATE):]; loud = np.nonzero(np.abs(y).max(1) > 12)[0]
    return y[:int(loud[-1]) + OUT // 4] if len(loud) else y

def wav_bytes(pcm):
    f = io.BytesIO()
    with wave.open(f, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(OUT); w.writeframes(pcm.astype('<i2').tobytes())
    return f.getvalue()

class Player:
    """Uses whatever the system already has; plays in the background so it can be stopped."""
    def __init__(self):
        self.proc = self.cmd = None; self.path = os.path.join(tempfile.mkdtemp(prefix='rtype_audio_'), 'track.wav')
        if os.name != 'nt':
            for c in (['afplay'], ['pw-play'], ['paplay'], ['aplay', '-q'], ['ffplay', '-nodisp', '-autoexit', '-loglevel', 'quiet']):
                if shutil.which(c[0]): self.cmd = c; break
            else: sys.exit('No audio program found (afplay, pw-play, paplay, aplay, ffplay). Use the "wav" command.')
    def play(self, pcm, wait):
        self.stop()
        with open(self.path, 'wb') as f: f.write(wav_bytes(pcm))
        if self.cmd:
            self.proc = subprocess.Popen(self.cmd + [self.path], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if wait and self.proc.wait(): print('  (%s could not play it; try the "wav" command)' % self.cmd[0])
        else:
            import winsound
            winsound.PlaySound(self.path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            if wait: time.sleep(len(pcm) / OUT)                     # sleeping keeps Ctrl+C working
    def stop(self):
        if self.cmd:
            if self.proc and self.proc.poll() is None: self.proc.terminate(); self.proc.wait()
        else:
            import winsound
            winsound.PlaySound(None, 0)
    def close(self): self.stop(); shutil.rmtree(os.path.dirname(self.path), ignore_errors=True)

clock = lambda sec: '%d:%02d' % divmod(int(sec + .5), 60)

def show_list(rom):
    print('\n  R-TYPE\n')
    for n in range(1, len(MUSIC) + 1):
        d, length, start, period = perform(rom, command_for(n), 1, fade=False)
        print('  %2d  %-46s %5s%s' % (n, title(n), clock((d.t - 448) / RATE), '  then repeats' if start is not None else ''))
    items = ['%4s  %s' % (label(n), title(n)) for n in effects(rom)]; rows = -(-len(items) // 3)
    print('\n  Sound effects\n')
    for i in range(rows): print('  ' + ''.join('%-32s' % x for x in items[i::rows]).rstrip())
    print()

def note_name(k):
    """Name of a YM2151 key code at this board's clock."""
    n = (k >> 4) * 12 + (k & 15) - (k >> 2 & 3); return '%s%d' % ('C# D D# E F F# G G# A A# B C'.split()[n % 12], n // 12 + (n % 12 == 11))

def show_notes(rom, n):
    d, length, start, period = perform(rom, command_for(n), 1, fade=False, least=RATE if n >= SFX else 0)
    print('\n  %s  %s\n' % (label(n).strip(), title(n)))
    for v in range(8):
        q = [x for x in d.notes if x[1] == v]
        if not q: continue
        print('  voice %d  %4d notes, first at %s' % (v + 1, len(q), clock((q[0][0] - 448) / RATE)))
        print('           ' + ' '.join(note_name(x[2] & 127) for x in q[:28]) + (' ...' if len(q) > 28 else ''))
    print()

def parse(rom, items):
    r = []; fx = effects(rom)
    for x in map(str.lower, items):
        if x == 'all': r += range(1, len(MUSIC) + 1)
        elif x == 'sounds': r += fx
        elif x.isdigit() and 1 <= int(x) <= len(MUSIC): r.append(int(x))
        elif x[:1] == 's' and x[1:].isdigit() and SFX + int(x[1:]) in fx: r.append(SFX + int(x[1:]))
        else: r = []; break
    if not r: raise ValueError('Tunes are 1 to %d, or "all". Sound effects are the s numbers in the list, or "sounds".' % len(MUSIC))
    return r

def make(rom, n, a):
    head = '  > %s  %s' % (label(n), title(n)); live = sys.stdout.isatty()
    show = (lambda f: print('\r%s ... %3d%%' % (head, f * 100), end='', flush=True)) if live else None
    pcm = produce(rom, n, a.loop, a.voices, show); sec = len(pcm) / OUT
    print('%s%s ... %s   ' % ('\r' if live else '', head, clock(sec) if n < SFX else '%.1f s' % sec)); return pcm

def save(rom, nums, a):
    os.makedirs(a.out, exist_ok=True)
    for n in nums:
        slug = re.sub('[^a-z0-9]+', '_', title(n).lower()).strip('_')
        f = os.path.join(a.out, 'rtype_%s_%s.wav' % ('%02d' % n if n < SFX else 's%03d' % (n - SFX), slug)); pcm = make(rom, n, a)
        with open(f, 'wb') as h: h.write(wav_bytes(pcm))
        print('       saved', f)

def play(rom, nums, a, player, wait=True):
    for n in nums: player.play(make(rom, n, a), wait)

def pick(text):
    if not text: return list(range(8))
    try: r = sorted({int(x) - 1 for x in text.split(',') if x})
    except ValueError: r = []
    if not r or r[0] < 0 or r[-1] > 7: raise ValueError('Voices are 1 to 8, for example 1,3,5')
    return r

def menu(rom, a):
    show_list(rom); player = Player()
    print('  number = play    s80 = sound effect    n 2 = notes    w 2 = save WAV    v 1,3 = only these voices (v = all)\n'
          '  all = play all   sounds = all effects   s = stop       l = list          q = quit\n')
    try:
        while True:
            w = input('r-type> ').split()
            if not w: continue
            c = w[0].lower()
            try:
                if c in ('q', 'quit', 'exit'): break
                elif c == 's': player.stop()
                elif c == 'l': show_list(rom)
                elif c == 'n':
                    for n in parse(rom, w[1:]): show_notes(rom, n)
                elif c == 'w': save(rom, parse(rom, w[1:]), a)
                elif c == 'v': a.voices = pick(''.join(w[1:])); print('  voices', ' '.join(str(v + 1) for v in a.voices))
                else: play(rom, parse(rom, w), a, player, wait=len(w) > 1 or c in ('all', 'sounds'))
            except ValueError as e: print(' ', e)
            except KeyboardInterrupt: player.stop(); print()
    except (EOFError, KeyboardInterrupt): print()
    finally: player.close()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', nargs='?', choices=['list', 'play', 'notes', 'wav']); ap.add_argument('tunes', nargs='*')
    ap.add_argument('--rom'); ap.add_argument('--out', default='.'); ap.add_argument('--loop', type=int, default=2)
    ap.add_argument('--voices', default='')
    a = ap.parse_args(); a.loop = max(1, a.loop); rom = load_rom(find_rom(a.rom))
    try:
        a.voices = pick(a.voices)
        nums = parse(rom, a.tunes) if a.command in ('play', 'notes', 'wav') else []
    except ValueError as e: ap.error(str(e))
    if not a.command: return menu(rom, a)
    if a.command == 'list': show_list(rom)
    elif a.command == 'notes':
        for n in nums: show_notes(rom, n)
    elif a.command == 'wav': save(rom, nums, a)
    else:
        player = Player()
        try: play(rom, nums, a, player)
        except KeyboardInterrupt: print()
        finally: player.close()

if __name__ == '__main__':
    try: main()
    except BrokenPipeError: os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
