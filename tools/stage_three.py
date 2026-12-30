"""Export the two battleship tables from the World program, in file order."""

from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.fleet_tables import course, fittings


def category(pc):
    if 0xCA56 <= pc <= 0xCB8E:
        return "Armour panel"
    if 0xD996 <= pc <= 0xD9D7:
        return "Heavy gun"
    if 0xDCB7 <= pc <= 0xDCDE:
        return "Hatch"
    if 0xDF63 <= pc <= 0xDF8A:
        return "Fan battery"
    return {
        0xE66A: "Two-hit gun A",
        0xE677: "Two-hit gun B",
        0xE529: "Four-hit gun",
        0xE0C0: "Core",
        0xD3E9: "Twin mount",
        0xD495: "Single mount",
        0xD79E: "Beam",
        0xCFEF: "Bow",
    }[pc]


def export(program, folder):
    with (folder / "ship_motion.csv").open("w", newline="") as fp:
        out = csv.writer(fp)
        out.writerow(["offset_hex", "start_update", "dy_16ths", "dx_16ths", "duration"])
        age = 0
        for cursor, dy, dx, duration in course(program):
            out.writerow([f"{cursor:05X}", age, dy, dx, duration])
            age += duration
    with (folder / "ship_parts.csv").open("w", newline="") as fp:
        out = csv.writer(fp)
        out.writerow(
            [
                "offset_hex",
                "distance",
                "initial_x",
                "relative_y",
                "entry_hex",
                "priority_hex",
                "description",
            ]
        )
        for cursor, distance, x, y, entry, priority in fittings(program):
            out.writerow(
                [
                    f"{cursor:05X}",
                    distance,
                    x,
                    y,
                    f"{entry:04X}",
                    f"{priority:04X}",
                    category(entry),
                ]
            )


if __name__ == "__main__":
    export(
        Rom(sys.argv[1] if len(sys.argv) > 1 else None).program,
        Path.cwd(),
    )
