"""Print the World stage-one event stream as CSV, ending at the scroll stop."""

import csv
from pathlib import Path
import sys
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom


def events(program):
    for address in range(0x1B993, 0x1FFFD, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        handler = 0x400 + unpack_from("<H", program, 0x1B92D + 2 * family)[0]
        yield address, distance, command, family, handler
        if handler == 0xF829:
            break


if __name__ == "__main__":
    program = Rom(sys.argv[1] if len(sys.argv) > 1 else None).program
    output = csv.writer(sys.stdout)
    output.writerow(
        ["offset_hex", "distance_hex", "command_hex", "family_hex", "handler_hex"]
    )
    for row in events(program):
        output.writerow([f"{x:04X}" for x in row])
