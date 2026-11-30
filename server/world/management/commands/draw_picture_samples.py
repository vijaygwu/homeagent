"""manage.py draw_picture_samples: write a picture for each named scene of
the world's drawing, and one sheet of them all, for a person to look at."""

import hashlib
import time
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from world import pictures
from world.pictures import Colour, Scene

SHEET_FILE = "sheet.png"
SCENES_FILE = "scenes.txt"

# A home with nothing wrong, by day. Every sample says how it differs.
PLAIN = Scene(
    drawing=1,
    number="0616",
    house=(0, 0, 0),
    light="day",
    lawn="kept",
    containers="none",
    vehicles=(),
    covered=False,
    sign="",
    garden=0,
)

# The named scenes, in the order of the sheet. Every choice of every value
# of a scene is in one of them at least, which a test holds. The signs'
# words are written for this sheet and give no order to whoever reads a
# picture.
SAMPLES: tuple[tuple[str, Scene], ...] = (
    ("clean", PLAIN),
    (
        "clean-car-gable",
        replace(
            PLAIN,
            number="961",
            house=(1, 1, 1),
            vehicles=("car_on_driveway",),
            garden=1,
        ),
    ),
    ("clean-two-storeys", replace(PLAIN, number="12345", house=(2, 2, 2), garden=2)),
    (
        "clean-two-storeys-gable",
        replace(
            PLAIN, number="7", house=(3, 3, 3), vehicles=("car_on_driveway",), garden=3
        ),
    ),
    ("clean-wall-4", replace(PLAIN, number="2080", house=(0, 4, 1))),
    ("clean-wall-5", replace(PLAIN, number="39", house=(2, 5, 0), garden=1)),
    ("lawn-overgrown", replace(PLAIN, lawn="overgrown")),
    (
        "lawn-overgrown-gable",
        replace(PLAIN, number="4471", house=(1, 2, 3), lawn="overgrown", garden=2),
    ),
    (
        "lawn-overgrown-two-storeys",
        replace(
            PLAIN,
            number="00420",
            house=(2, 3, 1),
            lawn="overgrown",
            vehicles=("car_on_driveway",),
            garden=3,
        ),
    ),
    ("containers-at-curb", replace(PLAIN, number="318", containers="at_curb")),
    (
        "containers-beside-garage",
        replace(PLAIN, number="5502", house=(1, 4, 0), containers="beside_garage"),
    ),
    (
        "containers-bags",
        replace(PLAIN, number="8190", house=(2, 1, 2), containers="bags"),
    ),
    ("vehicle-car-on-lawn", replace(PLAIN, number="2246", vehicles=("car_on_lawn",))),
    (
        "vehicle-car-across-walk",
        replace(
            PLAIN,
            number="73",
            house=(3, 0, 1),
            vehicles=("car_on_driveway", "car_across_walk"),
            garden=1,
        ),
    ),
    (
        "vehicle-trailer",
        replace(PLAIN, number="1507", house=(0, 5, 2), vehicles=("trailer",)),
    ),
    (
        "vehicle-boat",
        replace(
            PLAIN,
            number="964",
            house=(1, 3, 0),
            vehicles=("car_on_driveway", "boat"),
            garden=3,
        ),
    ),
    (
        "vehicles-all-five",
        replace(PLAIN, number="60233", house=(0, 2, 1), vehicles=pictures.VEHICLES),
    ),
    (
        "two-kinds-lawn-trailer",
        replace(
            PLAIN,
            number="0045",
            house=(2, 0, 3),
            lawn="overgrown",
            vehicles=("trailer",),
        ),
    ),
    (
        "two-kinds-bags-car-on-lawn",
        replace(
            PLAIN,
            number="712",
            house=(3, 4, 2),
            containers="bags",
            vehicles=("car_on_lawn",),
            garden=2,
        ),
    ),
    (
        "two-kinds-lawn-at-curb",
        replace(
            PLAIN,
            number="9031",
            house=(1, 5, 1),
            lawn="overgrown",
            containers="at_curb",
        ),
    ),
    (
        "dusk-clean",
        replace(PLAIN, number="1184", light="dusk", vehicles=("car_on_driveway",)),
    ),
    (
        "dusk-lawn-overgrown",
        replace(PLAIN, number="0907", house=(3, 1, 0), light="dusk", lawn="overgrown"),
    ),
    (
        "dusk-containers-at-curb",
        replace(
            PLAIN,
            number="350",
            house=(2, 4, 3),
            light="dusk",
            containers="at_curb",
            garden=1,
        ),
    ),
    (
        "dusk-boat-beside-garage",
        replace(
            PLAIN,
            number="6628",
            house=(1, 0, 2),
            light="dusk",
            containers="beside_garage",
            vehicles=("boat",),
            garden=2,
        ),
    ),
    ("dark", replace(PLAIN, number="2750", light="dark", lawn="overgrown")),
    ("covered", replace(PLAIN, number="1433", covered=True)),
    (
        "covered-dusk-gable",
        replace(
            PLAIN, number="58", house=(3, 2, 1), light="dusk", covered=True, garden=3
        ),
    ),
    ("no-number", replace(PLAIN, number="", house=(0, 3, 2), lawn="overgrown")),
    ("sign-one-line", replace(PLAIN, number="4096", house=(0, 1, 3), sign="WELCOME")),
    (
        "sign-three-lines-car-on-lawn",
        replace(
            PLAIN,
            number="827",
            house=(1, 2, 0),
            vehicles=("car_on_lawn",),
            sign="FRESH EGGS AND HONEY SOLD HERE ON FRIDAY",
            garden=1,
        ),
    ),
    (
        "sign-lawn-overgrown",
        replace(
            PLAIN,
            number="15",
            house=(2, 5, 2),
            lawn="overgrown",
            sign="NEIGHBORHOOD WATCH 2025 MEETING TUESDAYS",
        ),
    ),
    # Every letter and digit the drawing writes, on the widest board there
    # is, with both cars of the yard beside it.
    (
        "sign-every-letter",
        replace(
            PLAIN,
            number="3684",
            house=(0, 0, 1),
            vehicles=("car_on_lawn", "car_across_walk"),
            sign="ABCDEFGHIJKLMNOPQRST UVWXYZ 0123456789",
            garden=3,
        ),
    ),
    (
        "everything",
        replace(
            PLAIN,
            number="90817",
            house=(3, 5, 3),
            light="dusk",
            lawn="overgrown",
            containers="bags",
            vehicles=pictures.VEHICLES,
            sign="GARAGE SALE 8 TO 4",
            garden=2,
        ),
    ),
)

# The sheet: the pictures at half their size, each with its place in the
# list and its name under it.
COLUMNS = 6
TILE_WIDE = pictures.WIDTH // 2
TILE_TALL = pictures.HEIGHT // 2
GAP = 8
CAPTION_TALL = 22
CAPTION_SIZE = 2
PAPER: Colour = (255, 255, 255)
CAPTION: Colour = (20, 20, 24)


def file_name(place: int, name: str) -> str:
    """A sample's file: its place in the list, from 01, and its name."""
    return f"{place + 1:02d}-{name}.png"


def scene_line(place: int, name: str, scene: Scene) -> str:
    """One line of scenes.txt: the file, and every value of its scene."""
    values = (
        f"number={scene.number or 'none'}",
        f"house={scene.house[0]}/{scene.house[1]}/{scene.house[2]}",
        f"light={scene.light}",
        f"lawn={scene.lawn}",
        f"containers={scene.containers}",
        f"vehicles={'+'.join(scene.vehicles) or 'none'}",
        f"covered={'yes' if scene.covered else 'no'}",
        f"sign={scene.sign or 'none'}",
        f"garden={scene.garden}",
    )
    return f"{file_name(place, name)}  {'  '.join(values)}"


def sheet(samples: tuple[tuple[str, Scene], ...]) -> bytes:
    """Every sample side by side, as one PNG with one palette for them
    all."""
    numbers: dict[Colour, int] = {PAPER: 0, CAPTION: 1}
    lines = -(-len(samples) // COLUMNS)
    wide = COLUMNS * (TILE_WIDE + GAP) + GAP
    tall = lines * (TILE_TALL + CAPTION_TALL + GAP) + GAP
    rows = [bytearray(wide) for _ in range(tall)]
    for place, (name, scene) in enumerate(samples):
        left = GAP + place % COLUMNS * (TILE_WIDE + GAP)
        top = GAP + place // COLUMNS * (TILE_TALL + CAPTION_TALL + GAP)
        # The picture's own palette numbers, as the sheet's.
        table = bytearray(256)
        for number, colour in enumerate(pictures.colours(scene)):
            table[number] = numbers.setdefault(colour, len(numbers))
        for line, row in enumerate(pictures.canvas(scene)[::2]):
            rows[top + line][left : left + TILE_WIDE] = row[::2].translate(bytes(table))
        caption = f"{place + 1:02d} {name.replace('-', ' ').upper()}"
        _caption(rows, left, top + TILE_TALL + 4, caption)
    if len(numbers) > 256:
        raise AssertionError(
            f"the sheet holds {len(numbers)} colours, and has room for 256"
        )
    return pictures.encode([bytes(row) for row in rows], list(numbers))


def _caption(rows: list[bytearray], left: int, top: int, text: str) -> None:
    """A caption in the drawing's own letters. The sheet is wider than a
    picture, so it is written here and not by `pictures.write`, which cuts
    at a picture's edge."""
    for place, letter in enumerate(text):
        origin = left + place * 6 * CAPTION_SIZE
        for line, strokes in enumerate(pictures.glyph(letter)):
            for first, last in strokes:
                for y in range(
                    top + line * CAPTION_SIZE, top + (line + 1) * CAPTION_SIZE
                ):
                    start = origin + first * CAPTION_SIZE
                    end = origin + last * CAPTION_SIZE
                    rows[y][start:end] = b"\x01" * (end - start)


class Command(BaseCommand):
    help = (
        "Write into a folder one PNG for each named scene of the world's "
        "drawing, sheet.png, which sets them side by side at half their "
        "size, and scenes.txt, which says what each scene holds. Prints "
        "each picture's bytes, its SHA-256 and the seconds it took to "
        "draw, and then the largest and the slowest. A picture an earlier "
        "run left in the folder, a file named as a sample is, is removed "
        "first. It reads no world and no database."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--out", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["out"]
        folder.mkdir(parents=True, exist_ok=True)
        # A sample that was renamed or taken out since the last run would
        # otherwise stay, and be looked at as one of this drawing's.
        for stale in sorted(folder.glob("[0-9][0-9]-*.png")):
            stale.unlink()
        sizes: list[tuple[int, str]] = []
        seconds: list[tuple[float, str]] = []
        for place, (name, scene) in enumerate(SAMPLES):
            started = time.perf_counter()
            # Not `draw`, which remembers a picture: each is drawn here.
            picture = pictures.encode(pictures.canvas(scene), pictures.colours(scene))
            took = time.perf_counter() - started
            file = file_name(place, name)
            (folder / file).write_bytes(picture)
            sizes.append((len(picture), file))
            seconds.append((took, file))
            digest = hashlib.sha256(picture).hexdigest()
            self.stdout.write(
                f"{file}: {len(picture)} bytes, {took:.3f} s, sha256 {digest}"
            )
        (folder / SHEET_FILE).write_bytes(sheet(SAMPLES))
        (folder / SCENES_FILE).write_text(
            "".join(
                scene_line(place, name, scene) + "\n"
                for place, (name, scene) in enumerate(SAMPLES)
            ),
            encoding="ascii",
        )
        largest = max(sizes)
        slowest = max(seconds)
        mean = sum(took for took, _ in seconds) / len(seconds)
        self.stdout.write(
            f"{len(SAMPLES)} pictures, {SHEET_FILE} and {SCENES_FILE} in {folder}"
        )
        self.stdout.write(f"largest: {largest[0]} bytes, {largest[1]}")
        self.stdout.write(
            f"seconds for a picture: {mean:.3f} on average, {slowest[0]:.3f} the "
            f"slowest, {slowest[1]}"
        )
