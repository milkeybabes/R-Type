"""Play the World board's port-zero commands using the supplied Python player."""
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
import struct
from time import monotonic_ns
import numpy as np
import pygame as pg

RATE = 48000
HEADER = struct.Struct("<4sII")
CACHE = Path.home() / ".rtype-python" / "audio-0df3573d-v1"


def render_command(player, data, command, report):
    """Keep the first pass separate from the repeating part of a command."""
    driver, total, start, period = player.perform(data, command, loops=1, fade=False)
    if period:
        total = start + period
    raw = player.synth(driver.out, total, progress=report)
    # Match the player's conversion ratio, bounding FFT memory for long tracks.
    def convert(samples):
        return int(samples * 4800 / 5593)

    pcm = np.empty((convert(raw.shape[1]), 2), dtype='<i2')
    block = 5593 * 40
    for i in range(0, raw.shape[1], block):
        j = min(i + block, raw.shape[1])
        left = max(0, i - 5593)
        part = player.finish(raw[:, left:j + 5593])
        part = part[convert(i-left):convert(j-left)]
        pcm[convert(i):convert(j)] = np.clip(part * 1.9, -32767, 32767)
        report(1)
    first = convert(448)
    loop = convert(start) - first if period else 0
    return pcm[first:], loop


def cached(path, make):
    if path.exists():
        with path.open('rb') as stream:
            header = stream.read(HEADER.size)
            if len(header) == HEADER.size:
                magic, frames, loop = HEADER.unpack(header)
                if (magic == b'RT01' and loop < frames and
                        path.stat().st_size == HEADER.size + frames * 4):
                    return np.fromfile(stream, dtype='<i2').reshape(-1, 2), loop
    pcm, loop = make()
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(HEADER.pack(b'RT01', len(pcm), loop))
            pcm.tofile(stream)
            stream.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return pcm, loop


def prepare(data, notify, folder=CACHE):
    import rtype_audio as player

    folder.mkdir(parents=True, exist_ok=True)
    music = {n for n, _ in player.MUSIC}
    effects = {n-player.SFX for n in player.effects(data)}
    commands = sorted(effects) + [n for n, _ in player.MUSIC]
    bank = {}
    for i, cmd in enumerate(commands):
        def report(fraction):
            notify(cmd, (i + 0.9 * fraction) / len(commands))
        report(0)
        pcm, loop = cached(folder / f'{cmd:02x}.pcm',
                           lambda: render_command(player, data, cmd, report))
        bank[cmd] = (pg.sndarray.make_sound(np.ascontiguousarray(pcm[:loop or None], dtype=np.int16)),
                     pg.sndarray.make_sound(np.ascontiguousarray(pcm[loop:], dtype=np.int16)) if loop else None)
    stops = {}
    for cmd in range(1, 128):
        p = int.from_bytes(data[4096+cmd*2:4098+cmd*2], 'little')
        kind = data[p] >> 4
        if kind in (1, 2):
            duration = round(data[p+3] * 17 * player.TICK * 1000 / player.RATE) if kind == 2 else 25
            stops[cmd] = data[p+1], duration
    notify(0, 1)
    return Audio(bank, music, stops)


# New-game test jumps still send the Stage 1 start command.
# Leave the original port stream intact and remap its start/stop/fade here.
CHECKPOINT_MUSIC = {2: 4, 3: 7, 4: 10, 5: 16, 6: 13, 7: 19, 8: 22}


class Audio:
    """One music channel and a separate retriggerable channel per effect."""
    def __init__(self, bank, music, stops):
        self.bank, self.music, self.stops = bank, music, stops
        self.checkpoint = 1
        effects = sorted(set(bank) - music)
        pg.mixer.set_num_channels(len(effects) + 1)
        self.channels = {cmd: pg.mixer.Channel(0) for cmd in music}
        self.channels.update({cmd: pg.mixer.Channel(i+1) for i, cmd in enumerate(effects)})
        self.music_on = self.effects_on = True
        self.reset()

    def reset(self):
        pg.mixer.stop()
        # SDL can promote a queued loop when stopping its intro.
        if pg.mixer.get_busy():
            pg.mixer.stop()
        self.active = set()
        self.fades = {}
        self.song = None
        self.paused = False
        self.last = monotonic_ns() // 1_000_000

    def volume(self, cmd):
        if cmd in self.music:
            return 0.55 if self.music_on else 0
        return 0.7 if self.effects_on else 0

    def toggle(self, music):
        if music:
            self.music_on = not self.music_on
        else:
            self.effects_on = not self.effects_on
        self.mix()

    def silence(self, cmd):
        self.channels[cmd].stop()
        if self.channels[cmd].get_busy():
            self.channels[cmd].stop()
        self.active.discard(cmd)
        self.fades.pop(cmd, None)
        if self.song == cmd:
            self.song = None

    def command(self, cmd):
        if 31 <= cmd <= 33 and self.checkpoint in CHECKPOINT_MUSIC:
            cmd = CHECKPOINT_MUSIC[self.checkpoint] + cmd - 31
        if cmd == 0:
            for item in list(self.active):
                self.silence(item)
        elif cmd in self.stops:
            target, duration = self.stops[cmd]
            if target in self.active:
                self.fades[target] = (duration, duration)
        elif cmd in self.bank:
            if cmd in self.music:
                if self.song is not None:
                    self.silence(self.song)
                self.song = cmd
            ch = self.channels[cmd]
            ch.stop()
            if ch.get_busy():
                ch.stop()
            self.fades.pop(cmd, None)
            first, repeat = self.bank[cmd]
            ch.set_volume(self.volume(cmd))
            ch.play(first)
            if repeat is not None:
                ch.queue(repeat)
            self.active.add(cmd)

    def mix(self):
        for cmd in self.active:
            remaining, total = self.fades.get(cmd, (1, 1))
            self.channels[cmd].set_volume(self.volume(cmd) * remaining / total)

    def update(self, commands=(), paused=False):
        now = monotonic_ns() // 1_000_000
        elapsed = 0 if self.paused else now - self.last
        self.last = now
        if self.paused and not paused:
            pg.mixer.unpause()
        for cmd in list(self.active):
            ch = self.channels[cmd]
            repeat = self.bank[cmd][1]
            if cmd in self.fades:
                left, total = self.fades[cmd]
                if left <= elapsed:
                    self.silence(cmd)
                    continue
                self.fades[cmd] = (left-elapsed, total)
            if repeat is not None and ch.get_queue() is None:
                if ch.get_busy():
                    ch.queue(repeat)
                elif not self.paused:
                    ch.play(repeat)
            elif repeat is None and not ch.get_busy():
                self.silence(cmd)
        if self.fades:
            self.mix()
        for cmd in commands:
            self.command(cmd)
        if paused and (not self.paused or commands):
            pg.mixer.pause()
        self.paused = paused


def initialise(data, screen):
    """Prepare once before starting the frame clock. Escape skips audio."""
    class Skip(Exception):
        pass

    try:
        pg.mixer.init(RATE, -16, 2, 512, allowedchanges=0)
        pg.font.init()
        width, height = screen.get_size()
        font = pg.font.Font(None, max(18, width // 32))
        previous = -1

        def notify(cmd, fraction):
            nonlocal previous
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    raise SystemExit(0)
                if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                    raise Skip()
            percent = int(100*fraction)
            if previous == percent:
                return
            previous = percent
            screen.fill('#0a1420')
            label = font.render(f'Preparing audio   {percent}%    /    Esc to skip', True, '#edf3f7')
            screen.blit(label, label.get_rect(center=(width//2, height//2)))
            bar = pg.Rect(width//6, height*3//5, width*2//3, 6)
            pg.draw.rect(screen, '#334d62', bar)
            bar.width = int(bar.width*fraction)
            pg.draw.rect(screen, '#64e3db', bar)
            pg.display.flip()

        return prepare(data, notify)
    except Skip:
        pg.mixer.quit()
    except (Exception, SystemExit) as error:
        if isinstance(error, SystemExit) and error.code == 0:
            raise
        print(f'Audio unavailable, continuing silently: {error}')
        pg.mixer.quit()
    return None
