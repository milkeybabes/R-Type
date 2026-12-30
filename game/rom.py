"""Read the imported World data, or prepare it once from a local archive."""

from pathlib import Path
import os
import tempfile
from zipfile import ZipFile, BadZipFile
from zlib import crc32
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "assets" / "world.dat"
SOURCE = ROOT / "rtype.zip"
# Socket label, expected length and CRC of the World parent.
CHIPS = {
    "rt_b-a0.ic20": (32768, 0x4E212FB0),
    "rt_b-a1.ic22": (32768, 0x8A65BDFF),
    "rt_b-a2.ic20": (32768, 0x5A4AE5B9),
    "rt_b-a3.ic23": (32768, 0x73327606),
    "rt_b-b0.ic26": (32768, 0xA7B17491),
    "rt_b-b1.ic27": (32768, 0xB9709686),
    "rt_b-b2.ic25": (32768, 0x433B229A),
    "rt_b-b3.ic24": (32768, 0xAD89B072),
    "rt_r-00.1h": (65536, 0xDAD53BC0),
    "rt_r-01.1j": (32768, 0x5E441E7F),
    "rt_r-10.1k": (65536, 0xD6A66298),
    "rt_r-11.1l": (32768, 0x791DF4F8),
    "rt_r-20.3h": (65536, 0xFC247C8A),
    "rt_r-21.3j": (32768, 0xED793841),
    "rt_r-30.3k": (65536, 0xEB02A1CB),
    "rt_r-31.3l": (32768, 0x8558355D),
    "rt_r-h0-b.1b": (65536, 0x591C7754),
    "rt_r-h1-b.1c": (65536, 0xA9D71ECA),
    "rt_r-l0-b.3b": (65536, 0xA1928DF0),
    "rt_r-l1-b.3c": (65536, 0x0DF3573D),
}
# Each range retains its own identity, so a damaged local file is detectable
# even when the original archive is no longer present.
RANGES = (
    ("program", 0x40000, 0x89202CFB),
    ("foreground", 0x40000, 0x6AD9450E),
    ("background", 0x40000, 0xC8923154),
    ("sprites", 0x100000, 0xCD8162BE),
)
SIZE = sum(size for _, size, _ in RANGES)


def decode(planes, size):
    # One byte per scanline per plane. Sprite right halves follow left halves.
    pens = 0
    for bit, data in enumerate(planes):
        pixels = np.unpackbits(np.frombuffer(data, np.uint8))
        pens = pens + (pixels << bit)
    if size == 16:
        return pens.reshape(-1, 2, 16, 8).transpose(0, 2, 1, 3).reshape(-1, 16, 16)
    return pens.reshape(-1, 8, 8)


def extract(source):
    """Read only the twenty named parent chips. Never unpack arbitrary paths."""
    if not source.is_file():
        raise ValueError(
            f"World data missing. Put rtype.zip beside run.py or use --rom PATH. Looked for {source}"
        )
    chips = {}
    try:
        with ZipFile(source) as archive:
            for name, (size, crc) in CHIPS.items():
                try:
                    item = archive.getinfo(name)
                except KeyError:
                    raise ValueError(
                        f"Missing {name} in {source}. Use the World parent set."
                    ) from None
                if item.file_size != size or item.CRC != crc:
                    raise ValueError(
                        f"Incorrect World chip {name} in {source}. Check the parent set."
                    )
                chips[name] = archive.read(item)
    except (BadZipFile, RuntimeError, NotImplementedError) as err:
        raise ValueError(f"Cannot read {source}: {err}") from err
    program = bytearray(0x40000)
    for bank, suffix in enumerate("bc"):
        for lane, half in enumerate("lh"):
            name = f"rt_r-{half}{bank}-b.{3-2*lane}{suffix}"
            program[bank * 0x20000 + lane : (bank + 1) * 0x20000 : 2] = chips[name]
    parts = [program]
    for layer, sockets in [("a", [20, 22, 20, 23]), ("b", [26, 27, 25, 24])]:
        planes = [
            chips[f"rt_b-{layer}{i}.ic{socket}"] for i, socket in enumerate(sockets)
        ]
        parts.append(decode(planes, 8).tobytes())
    planes = []
    for i, sockets in enumerate(("1h1j", "1k1l", "3h3j", "3k3l")):
        low = chips[f"rt_r-{i}0.{sockets[:2]}"]
        high = chips[f"rt_r-{i}1.{sockets[2:]}"]
        planes.append(low + high + high)
    parts.append(decode(planes, 16).tobytes())
    return b"".join(parts)


def verify(data):
    if len(data) != SIZE:
        raise ValueError("Wrong data length")
    start = 0
    for label, length, expected in RANGES:
        if crc32(memoryview(data)[start : start + length]) != expected:
            raise ValueError(f"Damaged {label} data")
        start += length


def install(source, destination):
    data = extract(source)
    verify(data)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=destination.parent, prefix=".world-", delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            verify(temp.read_bytes())
            os.replace(temp, destination)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Imported World data into {destination}")


class Rom:
    def __init__(self, path=None, *, destination=LOCAL, rebuild=False):
        self.path = Path(destination)
        if rebuild or not self.path.exists():
            source = Path(path) if path else SOURCE
            if source.resolve() == self.path.resolve():
                raise ValueError("Choose the original World ZIP as the import source.")
            install(source, self.path)
        with self.path.open("rb") as stream:
            data = stream.read(SIZE + 1)
        try:
            verify(data)
        except ValueError as err:
            raise ValueError(
                f"{err} in {self.path}. Restore the World archive and run python run.py --reimport --import-only."
            ) from err
        self.program = data[:0x40000]
        self.sound = self.program[0x20000:0x30000:2]
        self.tiles = [
            np.frombuffer(data, np.uint8, 0x40000, offset).reshape(4096, 8, 8)
            for offset in (0x40000, 0x80000)
        ]
        self.sprites = np.frombuffer(data, np.uint8, 0x100000, 0xC0000).reshape(
            4096, 16, 16
        )
