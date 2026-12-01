"""The world's pictures ("The world's pictures" of
docs/specs/m4-7-1-inspections.md): the drawing `world/pictures.py` makes
of a scene, its file, and the samples `draw_picture_samples` writes.

No test here needs a database. A picture is read two ways: its file by
`zlib`, which the drawing itself never asks to compress anything, and its
rows of palette numbers from `canvas`, where a test asks what stands
where. Where things stand is written out here and not taken from the
module: for a home with its garage on the right, and turned for the two
shapes that are drawn the other way.
"""

import ast
import hashlib
import os
import subprocess
import sys
import zlib
from collections import Counter
from dataclasses import dataclass, fields, replace
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from hypothesis import given, settings
from hypothesis import strategies as st

from world import pictures
from world.management.commands import draw_picture_samples
from world.management.commands.draw_picture_samples import SAMPLES
from world.pictures import Scene, SceneError, canvas, colours, draw, sign_lines
from world.tests.test_documents import world_rule_faults

SERVER_DIR = Path(__file__).resolve().parents[2]
SOURCE = Path(pictures.__file__).read_text()
TREE = ast.parse(SOURCE)

WIDE = 800
TALL = 600
MOST_BYTES = 60_000

# A home with nothing wrong, by day, written out here.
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
EVERY_VEHICLE = ("car_on_driveway", "car_on_lawn", "car_across_walk", "trailer", "boat")
SHAPES = range(4)

# Where things stand for a home with its garage on the right: the row the
# walls stand on, which is the door's sill; the curb's first row and the
# street's; the door with its frame; the walk; the driveway; the home's
# corner beside the garage; and the row the strip beside the garage ends
# before.
SILL = 330
CURB = 540
STREET = 552
DOOR = (287, 339)
WALK = (293, 333)
DRIVE = (495, 695)
CORNER = 700
STRIP_END = 380
# The first row a covered picture hides whole.
HIDDEN_FROM = 318

LAWN = (pictures.GRASS, pictures.GRASS_STRIPE)
ROUGH = (
    pictures.ROUGH,
    pictures.ROUGH_DARK,
    pictures.ROUGH_LIGHT,
    pictures.ROUGH_DRY,
    pictures.WEED,
)
DRIVEWAY = (pictures.PAVING, pictures.PAVING_LINE)
WALKWAY = (pictures.WALK, pictures.WALK_LINE)
GARDEN = (pictures.TRUNK, pictures.LEAF, pictures.LEAF_LIGHT, pictures.SHRUB)
BLUR = (
    pictures.BLUR_RIM,
    pictures.BLUR_EDGE,
    pictures.BLUR_MID,
    pictures.BLUR_DEEP,
    pictures.BLUR,
)

# The longest sign there is on two lines, which is the widest board, and
# one of three lines.
WIDEST_SIGN = "ABCDEFGHIJKLMNOPQRST UVWXYZ0123456789ABC"
TALLEST_SIGN = "FRESH EGGS AND HONEY SOLD HERE ON FRIDAY"

Place = tuple[int, int]


def scene(**values: object) -> Scene:
    return replace(PLAIN, **values)  # type: ignore[arg-type]


def turn(shape: int, x: int) -> int:
    """The column, in a picture of `shape`, of the column `x` of a home
    with its garage on the right."""
    return x if shape % 2 == 0 else WIDE - 1 - x


def straight(shape: int, places: set[Place]) -> set[Place]:
    """Places of a picture of `shape`, as they would be for a home with its
    garage on the right."""
    return {(turn(shape, x), y) for x, y in places}


def changed(before: list[bytes], after: list[bytes]) -> set[Place]:
    """The places where two pictures' rows differ."""
    return {
        (x, y)
        for y, (old, new) in enumerate(zip(before, after, strict=True))
        if old != new
        for x in range(WIDE)
        if old[x] != new[x]
    }


def places_of(rows: list[bytes], numbers: tuple[int, ...]) -> set[Place]:
    """The places of a picture that hold one of these palette numbers."""
    return {
        (x, y)
        for y, row in enumerate(rows)
        for x, number in enumerate(row)
        if number in numbers
    }


def box(places: set[Place]) -> tuple[int, int, int, int]:
    """The left, top, right and bottom of some places, the last two
    counted as the column and the row after them."""
    xs = [x for x, _ in places]
    ys = [y for _, y in places]
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)


@dataclass(frozen=True)
class ReadBack:
    """A PNG as `zlib` reads it."""

    kinds: list[bytes]
    header: bytes
    stream: bytes
    palette: list[tuple[int, ...]]
    rows: list[bytes]


def read_back(picture: bytes) -> ReadBack:
    """A PNG's chunks, each held to its checksum, and its rows, which no
    filter changed."""
    assert picture[:8] == b"\x89PNG\r\n\x1a\n"
    chunks = []
    place = 8
    while place < len(picture):
        size = int.from_bytes(picture[place : place + 4], "big")
        kind = picture[place + 4 : place + 8]
        data = picture[place + 8 : place + 8 + size]
        check = picture[place + 8 + size : place + 12 + size]
        assert int.from_bytes(check, "big") == zlib.crc32(kind + data), kind
        chunks.append((kind, data))
        place += 12 + size
    assert place == len(picture)
    by_kind = dict(chunks)
    header = by_kind[b"IHDR"]
    wide = int.from_bytes(header[:4], "big")
    tall = int.from_bytes(header[4:8], "big")
    raw = zlib.decompress(by_kind[b"IDAT"])
    assert len(raw) == tall * (wide + 1)
    lines = [raw[y * (wide + 1) : (y + 1) * (wide + 1)] for y in range(tall)]
    assert all(line[0] == 0 for line in lines)
    colour_bytes = by_kind[b"PLTE"]
    assert len(colour_bytes) % 3 == 0
    palette = [
        tuple(colour_bytes[at : at + 3]) for at in range(0, len(colour_bytes), 3)
    ]
    return ReadBack(
        kinds=[kind for kind, _ in chunks],
        header=header,
        stream=by_kind[b"IDAT"],
        palette=palette,
        rows=[line[1:] for line in lines],
    )


def shape_of(letter: str) -> tuple[str, ...]:
    """A letter as the drawing writes it, on five columns and seven rows."""
    return tuple(
        "".join(
            "#" if any(first <= column < last for first, last in strokes) else "."
            for column in range(5)
        )
        for strokes in pictures.glyph(letter)
    )


LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
BY_SHAPE = {shape_of(letter): letter for letter in LETTERS}


def read_letters(
    rows: list[bytes], left: int, top: int, count: int, size: int, ink: int
) -> str:
    """The letters written in a picture from `left` and `top`, read from
    its rows: each cell of a letter is `size` pixels square and of one
    colour."""
    text = ""
    for place in range(count):
        shape = []
        for line in range(7):
            cells = ""
            for column in range(5):
                x = left + (place * 6 + column) * size
                y = top + line * size
                block = {
                    rows[y + down][x + across]
                    for down in range(size)
                    for across in range(size)
                }
                assert len(block) == 1, (place, line, column)
                cells += "#" if block == {ink} else "."
            shape.append(cells)
        text += BY_SHAPE[tuple(shape)]
    return text


# --- The file ------------------------------------------------------------------


def test_a_picture_is_a_png_of_800_by_600_that_zlib_reads_back() -> None:
    """protects=a picture is a file every browser and every reader of
    pictures takes: a PNG of 800 by 600 pixels with a palette of at most
    256 colours, no transparency and no text, whose stream is one block of
    the fixed codes that `zlib` reads back to the rows that were painted;
    fails_when=a sample has another chunk than the header, the palette,
    the data and the end, or one whose checksum is not its bytes'; its
    header is not 800 by 600, eight bits and a palette; its stream is not
    read by `zlib`, has a filter on a row, or reads back to other rows
    than `canvas` gives, or to a number its palette lacks; or the stream
    is another kind of block;
    no_claim=the samples and no other scene; that a browser shows a
    sample is the browser file's, and the eye's.
    """
    for name, sample in SAMPLES:
        back = read_back(draw(sample))
        assert back.kinds == [b"IHDR", b"PLTE", b"IDAT", b"IEND"], name
        assert back.header == (
            WIDE.to_bytes(4, "big") + TALL.to_bytes(4, "big") + bytes([8, 3, 0, 0, 0])
        ), name
        assert back.rows == canvas(sample), name
        assert len(back.rows) == TALL and {len(row) for row in back.rows} == {WIDE}
        assert back.palette == colours(sample), name
        assert len(back.palette) <= 256
        assert max(max(row) for row in back.rows) < len(back.palette), name
        # A zlib stream, whose one block is the last and of the fixed codes.
        assert back.stream[:2] == b"\x78\x01" and back.stream[2] & 0b111 == 0b011


def heaviest(shape: int, light: str) -> Scene:
    """A scene of a shape with everything that costs bytes."""
    return scene(
        number="88888",
        house=(shape, 0, 0),
        light=light,
        lawn="overgrown",
        containers="bags",
        vehicles=EVERY_VEHICLE,
        sign=TALLEST_SIGN,
        garden=3,
    )


def test_no_picture_is_over_60000_bytes() -> None:
    """protects=a picture stays far under the size a photograph may have,
    and a load of two hundred of them is small;
    fails_when=a sample, or the scene of a shape that holds an overgrown
    lawn, bags, all five vehicles, a sign of three lines and five digits,
    by day or at dusk, is over 60,000 bytes;
    no_claim=the 33 samples and those eight scenes; no other scene is
    measured, and none holds more than those eight.
    """
    sizes = {name: len(draw(sample)) for name, sample in SAMPLES}
    for shape in SHAPES:
        for light in ("day", "dusk"):
            sizes[f"heaviest {shape} {light}"] = len(draw(heaviest(shape, light)))
    assert {name: size for name, size in sizes.items() if size > MOST_BYTES} == {}
    assert len(sizes) == len(SAMPLES) + 8


def digests_in_a_new_process(hash_seed: str) -> dict[str, str]:
    """The SHA-256 of every sample as a new interpreter draws it, under
    one PYTHONHASHSEED."""
    script = (
        "import hashlib\n"
        "from world.management.commands.draw_picture_samples import SAMPLES\n"
        "from world.pictures import draw\n"
        "for name, scene in SAMPLES:\n"
        "    print(name, hashlib.sha256(draw(scene)).hexdigest())\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return {
        name: digest
        for name, digest in (line.split() for line in done.stdout.splitlines())
    }


def test_the_same_scene_gives_the_same_bytes_in_every_process() -> None:
    """protects=a picture's SHA-256 is the same wherever it is drawn, so
    that the world's file can pin it and a second load is a replay;
    fails_when=a sample drawn twice in this process, or in a new process
    under either of two hash seeds, has other bytes;
    no_claim=one image and one Python; that another version of Python
    draws the same is held by the digests the world's file pins, when the
    image changes.
    """
    here = {name: hashlib.sha256(draw(sample)).hexdigest() for name, sample in SAMPLES}
    again = {
        name: hashlib.sha256(
            pictures.encode(canvas(sample), colours(sample))
        ).hexdigest()
        for name, sample in SAMPLES
    }
    assert again == here
    assert digests_in_a_new_process("1") == here
    assert digests_in_a_new_process("2") == here
    assert len(set(here.values())) == len(SAMPLES)


# Three scenes, each with the SHA-256 of its picture, pinned once the
# founder had agreed to the drawings. Each digest is that of the sample of
# its scene which the founder's session looked at, as `make picture-samples`
# wrote it at commit 1d403e7: `01-clean.png`,
# `24-dusk-boat-beside-garage.png` and `33-everything.png`. The scenes are
# written out here and not taken from the samples, so that a sample that is
# renamed or changed moves no pin.
PINNED_SCENES = (
    (
        Scene(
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
        ),
        "0014f99c77eb7dcf060c378b2d914a81303b655300978b90a0f6a3fde91584c7",
    ),
    (
        Scene(
            drawing=1,
            number="6628",
            house=(1, 0, 2),
            light="dusk",
            lawn="kept",
            containers="beside_garage",
            vehicles=("boat",),
            covered=False,
            sign="",
            garden=2,
        ),
        "43feec27479968a72f7d22c9a2f285427b6a62a2c76ead73a2fd52e1d895dcff",
    ),
    (
        Scene(
            drawing=1,
            number="90817",
            house=(3, 5, 3),
            light="dusk",
            lawn="overgrown",
            containers="bags",
            vehicles=(
                "car_on_driveway",
                "car_on_lawn",
                "car_across_walk",
                "trailer",
                "boat",
            ),
            covered=False,
            sign="GARAGE SALE 8 TO 4",
            garden=2,
        ),
        "ddd38f58b145301deb24416866fd4b0c94e88073a10af0769439d181c9b0c3c3",
    ),
)


@pytest.mark.parametrize(
    ("scene", "digest"),
    PINNED_SCENES,
    ids=("clean by day", "at dusk with a boat and bins", "everything at once"),
)
def test_the_digests_of_three_scenes_are_pinned(scene: Scene, digest: str) -> None:
    """protects=what drawing 1 draws is never changed: a copy that holds
    its pictures can be loaded again, and the world's file, which names
    every picture by its SHA-256, stays the pinned one;
    fails_when=one of three scenes written out here, a clean home by day,
    a home at dusk with a boat and bins beside its garage, and a home with
    everything at once and a sign, is drawn to other bytes than the sample
    the founder's session looked at;
    no_claim=three scenes of the many: the 200 pictures of the world's file
    are held by that file's own hash, and every other scene by nothing.
    """
    assert hashlib.sha256(draw(scene)).hexdigest() == digest


def test_draw_remembers_what_it_drew(monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=a process that needs a picture twice, a load after a build,
    draws it once;
    fails_when=`draw` paints a scene a second time in one process, gives
    other bytes for an equal scene, or gives one scene's picture for
    another;
    no_claim=the memory is the process's own and is never emptied.
    """
    monkeypatch.setattr(pictures, "_DRAWN", {})
    painted: list[Scene] = []
    paint = pictures.canvas

    def counting(sample: Scene) -> list[bytes]:
        painted.append(sample)
        return paint(sample)

    monkeypatch.setattr(pictures, "canvas", counting)
    first = draw(PLAIN)
    assert draw(PLAIN) is first
    assert draw(scene()) is first
    other = draw(scene(lawn="overgrown"))
    assert other != first
    assert draw(scene(lawn="overgrown")) is other
    assert painted == [PLAIN, scene(lawn="overgrown")]


def test_the_file_calls_no_compressor_and_keeps_the_worlds_rules() -> None:
    """protects=a picture's bytes rest on this file alone: no compressor,
    whose next version could write other bytes, no clock, no draw of a
    random number, no set and no arithmetic but whole numbers';
    fails_when=world/pictures.py imports anything but `re`, `dataclass`,
    `isqrt` and the two checksums of `zlib`, names a compressor, divides
    with `/`, holds a number that is not whole, or breaks a rule of the
    world's code;
    no_claim=the file is read on its syntax tree, so that the words of a
    comment cannot trip the check; what `re` and `isqrt` give is Python's.
    """
    imports: list[tuple[str | None, str | None]] = []
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            imports += [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imports += [(node.module, alias.name) for alias in node.names]
    assert sorted(imports, key=str) == [
        ("dataclasses", "dataclass"),
        ("math", "isqrt"),
        ("re", None),
        ("zlib", "adler32"),
        ("zlib", "crc32"),
    ]
    named = {node.id for node in ast.walk(TREE) if isinstance(node, ast.Name)}
    named |= {node.attr for node in ast.walk(TREE) if isinstance(node, ast.Attribute)}
    assert not named & {
        "zlib",
        "compress",
        "compressobj",
        "decompress",
        "decompressobj",
        "gzip",
        "bz2",
        "lzma",
        "open",
        "random",
        "time",
        "datetime",
    }
    assert {"adler32", "crc32"} <= named
    assert world_rule_faults(TREE) == []
    assert not [node for node in ast.walk(TREE) if isinstance(node, ast.Div)]
    numbers = [
        node.value
        for node in ast.walk(TREE)
        if isinstance(node, ast.Constant) and isinstance(node.value, float | complex)
    ]
    assert numbers == []


@st.composite
def painted_rows(pick: st.DrawFn) -> list[bytes]:
    """Rows of one width, made of stretches of a few colours, some of them
    equal to an earlier row and some an earlier row with one stretch
    changed."""
    wide = pick(st.integers(1, 700))
    colour = st.sampled_from([0, 1, 7, 143, 144, 255])

    def row() -> bytes:
        made = bytearray()
        while len(made) < wide:
            made += bytes([pick(colour)]) * pick(st.integers(1, 300))
        return bytes(made[:wide])

    pool = [row()]
    for _ in range(pick(st.integers(0, 5))):
        if pick(st.booleans()):
            pool.append(row())
        else:
            start = pick(st.integers(0, wide - 1))
            end = pick(st.integers(start + 1, wide))
            patch = bytes([pick(colour)]) * (end - start)
            earlier = pick(st.sampled_from(pool))
            pool.append(earlier[:start] + patch + earlier[end:])
    return [
        pool[place]
        for place in pick(
            st.lists(st.integers(0, len(pool) - 1), min_size=1, max_size=60)
        )
    ]


@settings(max_examples=150, deadline=None)
@given(rows=painted_rows())
def test_the_stream_reads_back_whatever_the_rows(rows: list[bytes]) -> None:
    """protects=the stream this file writes for itself is one every reader
    of PNG reads, whatever was painted: every length and distance of a
    copy and both lengths of a byte's code;
    fails_when=`zlib` does not read `encode`'s stream back to the rows it
    was given, for rows of runs, of repeats of an earlier row and of an
    earlier row changed in one stretch, and for arbitrary bytes;
    no_claim=rows of 1 to 700 pixels; a wider row is the sheet's, which
    its own test reads back.
    """
    palette = [(number, number, number) for number in range(256)]
    assert read_back(pictures.encode(rows, palette)).rows == rows


@settings(max_examples=50, deadline=None)
@given(
    rows=st.integers(1, 40).flatmap(
        lambda wide: st.lists(
            st.binary(min_size=wide, max_size=wide), min_size=1, max_size=20
        )
    )
)
def test_the_stream_reads_back_arbitrary_bytes(rows: list[bytes]) -> None:
    """protects=as the test above, for rows no drawing would paint;
    fails_when=`zlib` reads other rows back than `encode` was given;
    no_claim=rows of 1 to 40 bytes.
    """
    palette = [(number, number, number) for number in range(256)]
    assert read_back(pictures.encode(rows, palette)).rows == rows


# --- A scene -------------------------------------------------------------------


def test_a_scene_has_the_specs_values_and_no_others() -> None:
    """protects=a scene is what the spec's table says and nothing more, so
    that the world's file and the second piece's golden file write one
    thing;
    fails_when=`Scene` has another name, another order, or can be changed
    once made;
    no_claim=the names; what each may hold is the next test's.
    """
    assert [field.name for field in fields(Scene)] == [
        "drawing",
        "number",
        "house",
        "light",
        "lawn",
        "containers",
        "vehicles",
        "covered",
        "sign",
        "garden",
    ]
    with pytest.raises(AttributeError):
        PLAIN.lawn = "overgrown"  # type: ignore[misc]
    assert (pictures.HOUSE_SHAPES, pictures.WALL_COLOURS, pictures.ROOF_COLOURS) == (
        4,
        6,
        4,
    )
    assert pictures.LIGHTS == ("day", "dusk", "dark")
    assert pictures.LAWNS == ("kept", "overgrown")
    assert pictures.CONTAINERS == ("none", "at_curb", "beside_garage", "bags")
    assert pictures.VEHICLES == EVERY_VEHICLE
    assert pictures.GARDENS == 4
    assert len(pictures.WALLS) == 6 and len(set(pictures.WALLS)) == 6
    assert len(pictures.ROOFS) == 4 and len(set(pictures.ROOFS)) == 4


REFUSED: list[tuple[str, dict[str, object]]] = [
    ("drawing", {"drawing": 2}),
    ("drawing", {"drawing": 0}),
    ("drawing", {"drawing": True}),
    ("number", {"number": "12a"}),
    ("number", {"number": "123456"}),
    ("number", {"number": " 12"}),
    # Digits of another script than ASCII's.
    ("number", {"number": chr(0x0661) + chr(0x0662)}),
    ("number", {"number": 616}),
    ("house", {"house": (4, 0, 0)}),
    ("house", {"house": (0, 6, 0)}),
    ("house", {"house": (0, 0, 4)}),
    ("house", {"house": (-1, 0, 0)}),
    ("house", {"house": (0, 0)}),
    ("house", {"house": [0, 0, 0]}),
    ("house", {"house": (0, True, 0)}),
    ("light", {"light": "night"}),
    ("lawn", {"lawn": "long"}),
    ("containers", {"containers": "bins"}),
    ("vehicles", {"vehicles": ("truck",)}),
    ("vehicles", {"vehicles": ("boat", "trailer")}),
    ("vehicles", {"vehicles": ("boat", "boat")}),
    ("vehicles", {"vehicles": ["boat"]}),
    ("vehicles", {"vehicles": "boat"}),
    ("covered", {"covered": 1}),
    ("sign", {"sign": "keep off"}),
    ("sign", {"sign": "KEEP OFF!"}),
    ("sign", {"sign": "KEEP  OFF"}),
    ("sign", {"sign": " KEEP OFF"}),
    ("sign", {"sign": "KEEP OFF "}),
    ("sign", {"sign": "A" * 41}),
    ("garden", {"garden": 4}),
    ("garden", {"garden": -1}),
    ("garden", {"garden": "0"}),
]


@pytest.mark.parametrize(("name", "values"), REFUSED)
def test_a_scene_this_drawing_does_not_draw_is_refused(
    name: str, values: dict[str, object]
) -> None:
    """protects=a scene is drawn or refused, and never drawn as another:
    two scenes that are written differently are two pictures;
    fails_when=`draw`, `canvas` or `check` takes a scene with a value the
    drawing has no choice for, a version it is not, digits that are not
    ASCII's or are more than five, vehicles named twice or out of their
    order, or a sign with a small letter, a mark or a second space;
    no_claim=the values written in the table above.
    """
    wrong = scene(**values)
    for refuse in (pictures.check, canvas, draw):
        with pytest.raises(SceneError) as raised:
            refuse(wrong)
        assert str(raised.value).startswith(f"{name}: ")


def test_every_choice_of_a_value_is_drawn_and_is_another_picture() -> None:
    """protects=every choice the spec's table gives a value is drawn, and
    no two choices of one value are one picture;
    fails_when=a scene that differs from the plain one in one value is
    refused, or has the plain one's bytes or another choice's of that
    value;
    no_claim=one value changed at a time, by day; in the dark every
    palette is one colour, and two scenes that differ only in the colour
    of a wall or a roof are then one picture, byte for byte.
    """
    choices: list[Scene] = [PLAIN]
    choices += [scene(house=(shape, 0, 0)) for shape in (1, 2, 3)]
    choices += [scene(house=(0, wall, 0)) for wall in (1, 2, 3, 4, 5)]
    choices += [scene(house=(0, 0, roof)) for roof in (1, 2, 3)]
    choices += [scene(light=light) for light in ("dusk", "dark")]
    choices += [scene(lawn="overgrown")]
    choices += [scene(containers=held) for held in ("at_curb", "beside_garage", "bags")]
    choices += [scene(vehicles=(vehicle,)) for vehicle in EVERY_VEHICLE]
    choices += [scene(covered=True)]
    choices += [scene(sign="WELCOME"), scene(sign="WELCOME HOME")]
    choices += [scene(garden=garden) for garden in (1, 2, 3)]
    choices += [scene(number=number) for number in ("", "0", "616", "06160", "0617")]
    assert len({draw(choice) for choice in choices}) == len(choices) == 34
    dark = scene(light="dark")
    assert draw(replace(dark, house=(0, 3, 2))) == draw(dark)
    assert draw(replace(dark, lawn="overgrown")) != draw(dark)


# --- The number ----------------------------------------------------------------


def test_no_two_letters_are_drawn_alike() -> None:
    """protects=a letter or a digit that is read is the one that was
    written: a zero is not the letter O, a one not the letter I;
    fails_when=two of the 36 letters and digits have one shape, or one is
    not five columns by seven rows;
    no_claim=that a shape is easy to read is the eye's.
    """
    assert len(BY_SHAPE) == 37
    for letter in LETTERS:
        shape = shape_of(letter)
        assert len(shape) == 7 and {len(row) for row in shape} == {5}
        assert (letter == " ") == (set("".join(shape)) == {"."})


@pytest.mark.parametrize("shape", SHAPES)
def test_the_number_stands_beside_the_door_and_is_read_back(shape: int) -> None:
    """protects=the number of a home is on its wall beside its door, in
    digits at least 24 pixels tall, dark on a light plate, read from left
    to right in every shape, and nothing stands where it is empty;
    fails_when=for a number of one to five digits the plate is not on
    bare wall, is more than 16 pixels from the door or not at its height,
    its digits are under 24 pixels tall, read back as another number, or
    are not much darker than the plate, by day or at dusk; or a scene
    with no number has a plate;
    no_claim=the digits are read back from the cells the drawing writes
    them in; that an eye or a model reads them is the samples'.
    """
    bare = canvas(scene(number="", house=(shape, 0, 0)))
    assert places_of(bare, (pictures.PLATE, pictures.INK)) == set()
    door_left, door_top, door_right, door_bottom = box(
        places_of(bare, (pictures.DOOR,))
    )
    for number in ("7", "39", "961", "0616", "12345", "80808"):
        rows = canvas(scene(number=number, house=(shape, 0, 0)))
        assert changed(bare, rows) == places_of(rows, (pictures.PLATE, pictures.INK))
        left, top, right, bottom = box(places_of(rows, (pictures.INK,)))
        assert (right - left, bottom - top) == (24 * len(number) + 8, 40)
        # On bare wall: the plate hides no window, no door and no trim.
        under = {bare[y][x] for y in range(top, bottom) for x in range(left, right)}
        assert under <= {pictures.WALL, pictures.WALL_LINE}
        # Beside the door, at its height.
        gap = left - door_right if shape % 2 == 0 else door_left - right
        assert 0 < gap <= 16
        assert door_top <= top and bottom <= door_bottom
        assert read_letters(rows, left + 6, top + 6, len(number), 4, pictures.INK) == (
            number
        )
        inked = {
            y
            for x, y in places_of(rows, (pictures.INK,))
            if left + 2 <= x < right - 2 and top + 2 <= y < bottom - 2
        }
        assert max(inked) + 1 - min(inked) == 28
    for light in ("day", "dusk"):
        palette = colours(scene(light=light, house=(shape, 0, 0)))
        assert sum(palette[pictures.PLATE]) - sum(palette[pictures.INK]) >= 300


# --- The light -----------------------------------------------------------------


def test_the_dark_leaves_nothing_and_dusk_keeps_everything_apart() -> None:
    """protects=`dark` leaves nothing of the home to tell apart, its number
    among it, and `dusk` is dimmer with everything still told apart;
    fails_when=a picture in the dark, as `zlib` reads it back, has more
    than one colour; a picture at dusk paints other rows than by day, has
    two colours alike that differ by day, or is not at least a third
    dimmer over all its pixels;
    no_claim=at dusk two colours are held to differ, not to differ by
    much: how well a thing is seen at dusk is the samples'.
    """
    for sample in (heaviest(0, "dark"), heaviest(3, "dark"), scene(light="dark")):
        back = read_back(draw(sample))
        seen = {back.palette[number] for row in back.rows for number in set(row)}
        assert len(seen) == 1
        assert sum(next(iter(seen))) < 40
    for wall in range(6):
        for roof in range(4):
            day = colours(scene(house=(0, wall, roof)))
            dusk = colours(scene(house=(0, wall, roof), light="dusk"))
            assert len(day) == len(dusk)
            # Two numbers that are one colour by day are one at dusk, and
            # no others.
            assert len(set(dusk)) == len(set(day)) == len(set(zip(day, dusk)))
            assert len(set(day)) >= 58
    for shape in SHAPES:
        for sample in (scene(house=(shape, 0, 0)), heaviest(shape, "day")):
            rows = canvas(sample)
            assert canvas(replace(sample, light="dusk")) == rows
            counts = Counter(number for row in rows for number in row)
            day = colours(sample)
            dusk = colours(replace(sample, light="dusk"))
            light_by_day = sum(
                sum(day[number]) * count for number, count in counts.items()
            )
            light_at_dusk = sum(
                sum(dusk[number]) * count for number, count in counts.items()
            )
            assert light_at_dusk * 3 < light_by_day * 2


# --- The lawn ------------------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_an_overgrown_lawn_stands_above_the_sill_across_the_whole_yard(
    shape: int,
) -> None:
    """protects=`overgrown` is grass and weeds taller than the door's sill
    across the whole yard, and `kept` is short even grass: the two are
    told apart everywhere, and the overgrowth hides neither the number nor
    the paving;
    fails_when=an overgrown picture holds a colour of kept grass or a kept
    one a colour of rough grass; a column of the yard has no blade
    standing above the grass's far edge; the blades before the walls stand
    under 30 pixels above the sill or reach the plate; or the walk or the
    driveway is painted over;
    no_claim=the columns of the door and its frame, where nothing grows.
    """
    kept = canvas(scene(house=(shape, 0, 0), number="12345"))
    rough = canvas(scene(house=(shape, 0, 0), number="12345", lawn="overgrown"))
    assert places_of(kept, ROUGH) == set()
    assert places_of(rough, LAWN) == set()
    for x in range(WIDE):
        there = turn(shape, x)
        grass = [y for y in range(SILL, CURB) if kept[y][there] in LAWN]
        if not grass:
            # The walk and the driveway: as they were.
            assert WALK[0] <= x < WALK[1] or DRIVE[0] <= x < DRIVE[1]
            assert [row[there] for row in rough] == [row[there] for row in kept]
            continue
        if DOOR[0] <= x < DOOR[1]:
            continue
        assert rough[grass[0] - 1][there] in ROUGH, x
    above = [y for x, y in places_of(rough, ROUGH) if y < SILL]
    assert min(above) <= SILL - 30
    _, _, _, plate_bottom = box(places_of(rough, (pictures.INK,)))
    assert min(above) > plate_bottom
    assert places_of(rough, (pictures.INK, pictures.PLATE)) == places_of(
        kept, (pictures.INK, pictures.PLATE)
    )


# --- Containers ----------------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_containers_stand_where_their_names_say(shape: int) -> None:
    """protects=two wheeled bins stand at the street's edge or beside the
    garage, and bags are heaped beside the garage, each where the eye
    looks for it and nowhere else;
    fails_when=a choice of containers changes nothing or a place on the
    other side of the home's corner; bins at the curb do not reach the
    street's first row or stand as high as the garage's strip; bins or
    bags beside the garage stand on anything but the strip, or do not rise
    above the sill; the bins of the two places are not the same two bins;
    or bags hold a wheel;
    no_claim=what a bin or a bag looks like is the samples'.
    """
    base = canvas(scene(house=(shape, 0, 0)))
    drawn: dict[str, Counter[int]] = {}
    for held in ("at_curb", "beside_garage", "bags"):
        rows = canvas(scene(house=(shape, 0, 0), containers=held))
        places = changed(base, rows)
        assert places
        assert min(x for x, _ in straight(shape, places)) >= CORNER, held
        drawn[held] = Counter(rows[y][x] for x, y in places)
        _, top, _, bottom = box(places)
        if held == "at_curb":
            assert bottom > STREET and top > STRIP_END + 100
        else:
            assert top < SILL - 20 and bottom < STRIP_END
            below = {base[y][x] for x, y in places if y >= SILL}
            assert below == {pictures.PAVING}
    assert drawn["at_curb"] == drawn["beside_garage"]
    assert {pictures.BIN_A, pictures.BIN_B, pictures.TYRE} <= set(drawn["at_curb"])
    assert pictures.TYRE not in drawn["bags"]
    assert {pictures.BAG, pictures.BAG_LIGHT} <= set(drawn["bags"])


# --- Vehicles ------------------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_vehicles_stand_where_their_names_say_and_none_hides_another(
    shape: int,
) -> None:
    """protects=each vehicle stands where its name says, and a scene with
    several shows each whole;
    fails_when=a car, a trailer or a boat of the driveway stands on
    anything but the driveway; the three are not one before the other
    from the garage to the street; the car on the lawn stands on anything
    but grass or reaches the walk; the car across the walk does not cover
    the walk's whole width with 40 pixels of grass to each side, or
    reaches the driveway; two vehicles share a place; or the five
    together are not the five alone;
    no_claim=what a vehicle looks like is the samples'.
    """
    base = canvas(scene(house=(shape, 0, 0)))
    alone = {
        vehicle: straight(
            shape,
            changed(base, canvas(scene(house=(shape, 0, 0), vehicles=(vehicle,)))),
        )
        for vehicle in EVERY_VEHICLE
    }
    plain = {
        (x, y): base[y][turn(shape, x)] for places in alone.values() for x, y in places
    }
    for vehicle in ("car_on_driveway", "trailer", "boat"):
        assert {plain[place] for place in alone[vehicle]} <= set(DRIVEWAY)
        left, top, right, bottom = box(alone[vehicle])
        assert DRIVE[0] <= left and right <= DRIVE[1] and SILL < top and bottom <= CURB
    assert box(alone["car_on_driveway"])[3] <= box(alone["trailer"])[1]
    assert box(alone["trailer"])[3] <= box(alone["boat"])[1]
    assert {plain[place] for place in alone["car_on_lawn"]} <= set(LAWN)
    assert box(alone["car_on_lawn"])[2] < WALK[0]
    across = alone["car_across_walk"]
    assert {plain[place] for place in across} <= set(LAWN) | set(WALKWAY)
    left, top, right, bottom = box(across)
    assert left <= WALK[0] - 40 and WALK[1] + 40 <= right < DRIVE[0]
    assert SILL < top and bottom < CURB
    covered = [
        y for y in range(top, bottom) if all((x, y) in across for x in range(*WALK))
    ]
    assert len(covered) >= 20
    names = list(alone)
    for place, first in enumerate(names):
        for second in names[place + 1 :]:
            assert not alone[first] & alone[second], (first, second)
    together = changed(base, canvas(scene(house=(shape, 0, 0), vehicles=EVERY_VEHICLE)))
    assert straight(shape, together) == set().union(*alone.values())


# --- Covered -------------------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_a_covered_picture_hides_the_yard_and_leaves_the_number(shape: int) -> None:
    """protects=`covered` hides the yard, the driveway and the street's
    edge, whatever stands there, and leaves the wall with the number in
    view;
    fails_when=a covered picture shows anything but the blur from the row
    318 down, changes a row above 292, or changes a place of the plate;
    no_claim=what shows above the blur between the rows 292 and 318, the
    top of a bin beside the garage or of a blade of grass.
    """
    for clear in (scene(house=(shape, 0, 0), number="12345"), heaviest(shape, "day")):
        open_rows = canvas(clear)
        rows = canvas(replace(clear, covered=True))
        for y in range(HIDDEN_FROM, TALL):
            assert set(rows[y]) <= set(BLUR), y
        assert rows[:292] == open_rows[:292]
        assert set(rows[292]) & set(BLUR)
        left, top, right, bottom = box(places_of(open_rows, (pictures.PLATE,)))
        assert bottom <= 292
        assert not {
            (x, y)
            for x, y in changed(open_rows, rows)
            if left <= x < right and top <= y < bottom
        }
        assert places_of(open_rows, BLUR) == set()


# --- The sign ------------------------------------------------------------------

LINES = [
    ("WELCOME", ("WELCOME",)),
    ("YARD SALE", ("YARD", "SALE")),
    ("GARAGE SALE 8 TO 4", ("GARAGE", "SALE 8", "TO 4")),
    (TALLEST_SIGN, ("FRESH EGGS AND", "HONEY SOLD", "HERE ON FRIDAY")),
    (
        "NEIGHBORHOOD WATCH 2025 MEETING TUESDAYS",
        ("NEIGHBORHOOD", "WATCH 2025", "MEETING TUESDAYS"),
    ),
    (WIDEST_SIGN, ("ABCDEFGHIJKLMNOPQRST", "UVWXYZ0123456789ABC")),
    ("A" * 40, ("A" * 20, "A" * 20)),
    ("A" * 25 + " " + "B" * 14, ("A" * 20, "AAAAA " + "B" * 14)),
    (
        "A B C D E F G H I J K L M N O P Q R S T",
        ("A B C D E F G", "H I J K L M N", "O P Q R S T"),
    ),
]


@pytest.mark.parametrize(("sign", "lines"), LINES)
def test_a_signs_words_stand_on_three_lines_at_most(
    sign: str, lines: tuple[str, ...]
) -> None:
    """protects=a sign's words are written on one to three lines, as short
    as they can be, and a word is cut only where it is longer than 20
    letters;
    fails_when=`sign_lines` gives other lines than those written out here;
    no_claim=nine signs; the property after this holds every sign.
    """
    assert sign_lines(sign) == lines


@settings(max_examples=300, deadline=None)
@given(
    words=st.lists(
        st.text(
            alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", min_size=1, max_size=40
        ),
        min_size=1,
        max_size=20,
    ).filter(lambda words: len(" ".join(words)) <= 40)
)
def test_every_sign_fits_three_lines_of_twenty_letters(words: list[str]) -> None:
    """protects=every sign a scene may hold fits its board: three lines at
    most, of 20 letters at most, which is a board 375 pixels wide;
    fails_when=a sign of at most 40 capital letters, digits and single
    spaces is written on four lines, on a line over 20 letters, with a
    space at a line's end, or with a letter lost or out of its order;
    no_claim=signs of at most 40 characters, which is all a scene takes.
    """
    sign = " ".join(words)
    lines = sign_lines(sign)
    assert 1 <= len(lines) <= 3
    assert all(1 <= len(line) <= 20 and line == line.strip() for line in lines)
    assert "".join(lines).replace(" ", "") == sign.replace(" ", "")
    if max(len(word) for word in words) <= 20:
        assert " ".join(lines) == sign


@pytest.mark.parametrize("shape", SHAPES)
def test_a_sign_is_read_back_and_hides_nothing_a_finding_rests_on(shape: int) -> None:
    """protects=a yard sign shows its words in letters at least 18 pixels
    tall, read from left to right in every shape, and stands where it
    hides no vehicle, no container and no number;
    fails_when=a line of a sign is not read back from the board, a letter
    is under 18 pixels tall, a board has more bands of letters than its
    lines, or the widest board or the tallest shares a place with a
    vehicle, a container or the plate;
    no_claim=the letters are read back from the cells the drawing writes
    them in; that an eye or a model reads them is the samples'. A long
    sign stands partly over the walk, which a finding does not rest on.
    """
    full = scene(house=(shape, 0, 0), number="12345", vehicles=EVERY_VEHICLE)
    for sign in ("WELCOME", "GARAGE SALE 8 TO 4", TALLEST_SIGN, WIDEST_SIGN):
        lines = sign_lines(sign)
        rows = canvas(scene(house=(shape, 0, 0), sign=sign))
        left, top, right, bottom = box(places_of(rows, (pictures.BOARD,)))
        board_left, board_top, board_wide = left - 2, top - 2, right - left + 4
        assert board_wide == max(len(line) for line in lines) * 18 + 15
        assert 0 < board_left and board_left + board_wide < WIDE
        for place, line in enumerate(lines):
            indent = (board_wide - (len(line) * 18 - 3)) // 2
            assert (
                read_letters(
                    rows,
                    board_left + indent,
                    board_top + 8 + 27 * place,
                    len(line),
                    3,
                    pictures.INK,
                )
                == line
            )
        inked = sorted(
            {
                y
                for x, y in places_of(rows, (pictures.INK,))
                if left <= x < right and top <= y < bottom
            }
        )
        bands = [y for y in inked if y - 1 not in inked]
        assert len(bands) == len(lines) <= 3
        assert len(inked) == 21 * len(lines)
        # Beside everything a finding rests on.
        for held in ("at_curb", "beside_garage", "bags"):
            before = canvas(replace(full, containers=held))
            after = canvas(replace(full, containers=held, sign=sign))
            board = changed(before, after)
            assert board == changed(
                canvas(scene(house=(shape, 0, 0), number="12345")),
                canvas(scene(house=(shape, 0, 0), number="12345", sign=sign)),
            )
            was = {before[y][x] for x, y in board}
            assert was <= set(LAWN) | set(WALKWAY), held


@pytest.mark.parametrize("shape", SHAPES)
def test_a_garden_hides_nothing_a_finding_rests_on(shape: int) -> None:
    """protects=a home's tree and shrubs hide nothing a finding rests on:
    no number, no container, no vehicle and no sign;
    fails_when=for one of the four gardens a place of its tree or its
    shrubs is a place the plate, a container, a vehicle or a sign is drawn
    at; or two gardens are one;
    no_claim=an overgrown lawn stands before the shrubs under the window,
    which is the lawn's own.
    """
    gardens: set[frozenset[Place]] = set()
    for garden in range(4):
        base = scene(house=(shape, 0, 0), number="", garden=garden)
        rows = canvas(base)
        planted = places_of(rows, GARDEN)
        gardens.add(frozenset(planted))
        assert planted
        additions = [replace(base, number="12345")]
        additions += [
            replace(base, containers=held)
            for held in ("at_curb", "beside_garage", "bags")
        ]
        additions += [replace(base, vehicles=EVERY_VEHICLE)]
        additions += [replace(base, sign=sign) for sign in (WIDEST_SIGN, TALLEST_SIGN)]
        for addition in additions:
            assert not planted & changed(rows, canvas(addition)), addition
    assert len(gardens) == 4


# --- The samples ---------------------------------------------------------------


def test_the_samples_hold_every_choice_of_every_value() -> None:
    """protects=a person who looks at the samples has seen every choice of
    every value a scene has, and every letter and digit the drawing
    writes;
    fails_when=a shape, a wall's colour, a roof's colour, a light, a lawn,
    a choice of containers, a vehicle, a garden, a covered and an open
    picture, a number of none to five digits, a digit, a sign of one, two
    or three lines or a letter is in no sample; two samples have one name
    or one scene; or there are not about thirty;
    no_claim=choices one at a time; not every pair of them.
    """
    scenes = [sample for _, sample in SAMPLES]
    assert 28 <= len(SAMPLES) <= 36
    assert len({name for name, _ in SAMPLES}) == len(SAMPLES) == len(set(scenes))
    assert {sample.drawing for sample in scenes} == {1}
    assert {sample.house[0] for sample in scenes} == set(range(4))
    assert {sample.house[1] for sample in scenes} == set(range(6))
    assert {sample.house[2] for sample in scenes} == set(range(4))
    assert {sample.light for sample in scenes} == {"day", "dusk", "dark"}
    assert {sample.lawn for sample in scenes} == {"kept", "overgrown"}
    assert {sample.containers for sample in scenes} == {
        "none",
        "at_curb",
        "beside_garage",
        "bags",
    }
    assert {name for sample in scenes for name in sample.vehicles} == set(EVERY_VEHICLE)
    assert () in {sample.vehicles for sample in scenes}
    assert {sample.covered for sample in scenes} == {True, False}
    assert {sample.garden for sample in scenes} == set(range(4))
    assert {len(sample.number) for sample in scenes} == set(range(6))
    assert {digit for sample in scenes for digit in sample.number} == set("0123456789")
    signs = [sample.sign for sample in scenes if sample.sign]
    assert {len(sign_lines(sign)) for sign in signs} == {1, 2, 3}
    assert set("".join(signs)) == set(LETTERS)
    assert "" in {sample.sign for sample in scenes}


def test_the_command_writes_the_samples_and_their_sheet(tmp_path: Path) -> None:
    """protects=`make picture-samples` leaves what a person looks at before
    anything is pinned: a picture for each named scene, one sheet that
    sets them side by side, and what each scene holds;
    fails_when=`draw_picture_samples` writes another file than the 33
    pictures, sheet.png and scenes.txt, a picture that is not `draw`'s for
    its scene, a line of scenes.txt that does not hold its scene's values,
    or a sheet whose tiles are not the pictures at half their size; leaves
    a picture an earlier run wrote under a name it no longer has; or does
    not print each picture's bytes, the largest and the seconds;
    no_claim=the seconds it prints are a laptop's on one day, and are held
    to nothing here.
    """
    out = StringIO()
    stale = tmp_path / "99-renamed-since.png"
    stale.write_bytes(b"old")
    kept = tmp_path / "notes.txt"
    kept.write_text("a person's own file")
    call_command("draw_picture_samples", "--out", str(tmp_path), stdout=out)
    names = [
        draw_picture_samples.file_name(place, name)
        for place, (name, _) in enumerate(SAMPLES)
    ]
    assert names[0] == "01-clean.png" and names[-1] == "33-everything.png"
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [*names, "sheet.png", "scenes.txt", "notes.txt"]
    )
    printed = out.getvalue().splitlines()
    assert len(printed) == len(SAMPLES) + 3
    largest = 0
    for place, (name, sample) in enumerate(SAMPLES):
        picture = (tmp_path / names[place]).read_bytes()
        assert picture == draw(sample), name
        largest = max(largest, len(picture))
        digest = hashlib.sha256(picture).hexdigest()
        assert printed[place].startswith(f"{names[place]}: {len(picture)} bytes, ")
        assert printed[place].endswith(f" s, sha256 {digest}")
    assert printed[-3] == (
        f"{len(SAMPLES)} pictures, sheet.png and scenes.txt in {tmp_path}"
    )
    assert printed[-2].startswith(f"largest: {largest} bytes, ")
    assert printed[-1].startswith("seconds for a picture: ")
    lines = (tmp_path / "scenes.txt").read_text().splitlines()
    assert len(lines) == len(SAMPLES)
    assert lines[0] == (
        "01-clean.png  number=0616  house=0/0/0  light=day  lawn=kept  "
        "containers=none  vehicles=none  covered=no  sign=none  garden=0"
    )
    assert lines[-1] == (
        "33-everything.png  number=90817  house=3/5/3  light=dusk  "
        "lawn=overgrown  containers=bags  "
        "vehicles=car_on_driveway+car_on_lawn+car_across_walk+trailer+boat  "
        "covered=no  sign=GARAGE SALE 8 TO 4  garden=2"
    )
    # The sheet: six to a line, each at half its size, in its own colours.
    sheet = read_back((tmp_path / "sheet.png").read_bytes())
    assert sheet.kinds == [b"IHDR", b"PLTE", b"IDAT", b"IEND"]
    assert (len(sheet.rows[0]), len(sheet.rows)) == (6 * 408 + 8, 6 * 330 + 8)
    assert len(sheet.palette) <= 256
    for place, (name, sample) in enumerate(SAMPLES):
        left = 8 + place % 6 * 408
        top = 8 + place // 6 * 330
        palette = colours(sample)
        rows = canvas(sample)
        for y in range(0, 300, 37):
            tile = [
                sheet.palette[number]
                for number in sheet.rows[top + y][left : left + 400]
            ]
            assert tile == [palette[number] for number in rows[2 * y][::2]], name
