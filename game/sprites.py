"""World sprite submission. The renderer consumes the list one latch later."""
from dataclasses import dataclass
from struct import Struct

PART = Struct('<bbHH')     # signed dx, dy, tile, attributes
ENTRY = Struct('<4H')      # hardware order: Y, tile, attributes, X
LIMIT = 0x3C8              # reject an end offset at or beyond this value


@dataclass(slots=True)
class Submission:
    cursor: int             # published offset, unchanged on failure
    positions: list         # offsets of attempted parts, including a rejected part
    end: int                # proposed end of the last part
    complete: bool


def submit(write, cursor, records, x, y, palette, *, fixed=False):
    """Send one to three six-byte parts to write(offset, entry).

    The fixed entry ($1FE9) uses the caller's offset and bypasses allocation.
    A group publishes its cursor only after every part fits. Earlier writes
    survive a failed reservation, so never preflight the group as a whole.
    """
    if len(records) not in ((6,) if fixed else (6, 12, 18)):
        raise ValueError("Expected one fixed part or a group of one to three parts")
    positions = []
    offset = cursor
    for dx, dy, tile, attr in PART.iter_unpack(records):
        positions.append(offset)
        # This program tests just bit 14, unlike the full hardware decoder.
        end = offset + (16 if attr & 0x4000 else 8)
        if not fixed and end >= LIMIT:
            return Submission(cursor, positions, end, False)
        write(offset, ENTRY.pack((y + dy) & 0xFFFF, tile,
                                 (attr & 0xFF00) | palette, (x + dx) & 0xFFFF))
        offset = end
    return Submission(cursor if fixed else offset, positions, offset, True)
