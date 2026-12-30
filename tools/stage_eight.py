"""Export the World Stage 8 commands, boss script and ending formation."""

from pathlib import Path
import sys
import csv
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.bydo_tables import schedule


def events(program):
    for address in range(0x1C517, 0x1C5DF, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        pc = 0x400 + unpack_from("<H", program, 0x1B92D + family * 2)[0]
        yield address, distance, command, family, pc


def export(program, directory):
    with (directory / "stage8_events.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "threshold_hex", "command_hex", "family_hex", "entry_hex"])
        for row in events(program):
            writer.writerow([f"{v:04X}" for v in row])
    with (directory / "stage8_boss.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "due_hex", "age_decimal", "callback_hex"])
        age = 0
        for address, due, callback in schedule(program):
            age = max(due, age + 1)
            writer.writerow([f"{address:05X}", f"{due:04X}", age, f"{callback:04X}"])
    with (directory / "stage8_formation.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "motion_rom_hex", "initial_y", "palette_hex"])
        address = 0x1945C
        while True:
            path, y, palette = unpack_from("<HHH", program, address)
            if not path:
                break
            writer.writerow([f"{address:05X}", f"{0x10000+path:05X}", y, f"{palette:02X}"])
            address += 6


if __name__ == "__main__":
    export(Rom(sys.argv[1] if len(sys.argv) > 1 else None).program, Path.cwd())
