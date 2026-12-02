"""The world's pictures ("The world's pictures" of
docs/specs/m4-7-1-inspections.md and "The second drawing" of
docs/specs/m4-7-3-three-more-kinds.md): the drawing `world/pictures.py`
makes of a scene, in its two versions, its file, and the samples
`draw_picture_samples` writes.

No test here needs a database. A picture is read two ways: its file by
`zlib`, which the drawing itself never asks to compress anything, and its
rows of palette numbers from `canvas`, where a test asks what stands
where. Where things stand is written out here and not taken from the
module: for a home with its garage on the right, and turned for the two
shapes that are drawn the other way.

The tests of drawing 1 stand first, as they were. Those of drawing 2
stand after them, before the samples'. No digest of a picture of drawing
2 is written here until the founder's session has read the samples.
"""

import ast
import hashlib
import math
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
    no_claim=the 57 samples and those eight scenes; no other scene of
    drawing 1 is measured, and none holds more than those eight. The
    heaviest scenes of drawing 2 have a test of their own.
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


# Three scenes of drawing 2, each with the SHA-256 of its picture, pinned
# once the founder's session had read every sample of drawing 2 without its
# scene beside it and had two things drawn again
# (docs/specs/m4-7-3-three-more-kinds.md, "The second drawing"). Each
# digest is that of the sample of its scene which the founder's session
# read last, as `make picture-samples` wrote it at commit 4d8a550:
# `40-weeds.png`, `43-mildew-dusk.png` and
# `47-mailbox-sign-three-lines.png`. The scenes are written out here and
# not taken from the samples, as the three of drawing 1 are.
PINNED_SCENES_2 = (
    (
        Scene(
            drawing=2,
            number="1350",
            house=(0, 1, 2),
            light="day",
            lawn="kept",
            containers="none",
            vehicles=(),
            covered=False,
            sign="",
            garden=1,
            paving="weeds",
            siding="clean",
            mailbox="upright",
        ),
        "9ef30ff82cfd7cc1e7ab68790aec055246c99255e2c0dc68e651f09852b0d405",
    ),
    (
        Scene(
            drawing=2,
            number="219",
            house=(2, 2, 1),
            light="dusk",
            lawn="kept",
            containers="none",
            vehicles=(),
            covered=False,
            sign="",
            garden=1,
            paving="clear",
            siding="mildew",
            mailbox="upright",
        ),
        "afc089cd5c56768ad4dc5c41b3acaef3875e798d54d904a05f1fa7d2af5c852f",
    ),
    (
        Scene(
            drawing=2,
            number="3391",
            house=(3, 1, 2),
            light="day",
            lawn="kept",
            containers="none",
            vehicles=(),
            covered=False,
            sign="TOMATO PLANTS AND HERBS SOLD HERE SUNDAY",
            garden=2,
            paving="clear",
            siding="clean",
            mailbox="down",
        ),
        "be7ec102115191b933d94552472212fba1c694e1cdb2da82b816d3d0b3abde0f",
    ),
)


@pytest.mark.parametrize(
    ("scene", "digest"),
    PINNED_SCENES_2,
    ids=("weeds by day", "mildew at dusk", "a mailbox down beside a sign"),
)
def test_the_digests_of_three_scenes_of_drawing_2_are_pinned(
    scene: Scene, digest: str
) -> None:
    """protects=what drawing 2 draws is never changed once it is on `main`
    (inspection rule 11): a copy that holds its pictures can be loaded
    again, and the world's second file, which names every picture by its
    SHA-256, stays the pinned one;
    fails_when=one of three scenes of drawing 2 written out here, weeds in
    the paving by day, mildew on the wall at dusk, and a mailbox down
    beside a sign of three lines, is drawn to other bytes than the sample
    the founder's session read;
    no_claim=three scenes of the many: the 50 pictures of the world's
    second file are held by that file's own hash, the cases of the second
    golden file by nothing, as the first's are, and that the samples were
    read before these were pinned is held by no test.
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
    once made; one of the three values of drawing 2 stands before the ten
    of drawing 1 or has another default than what drawing 1 draws; or a
    scene written with ten values is not the scene of drawing 1 it was;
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
        "paving",
        "siding",
        "mailbox",
    ]
    assert (PLAIN.paving, PLAIN.siding, PLAIN.mailbox) == ("clear", "clean", "none")
    assert pictures.PAVINGS == ("clear", "weeds")
    assert pictures.SIDINGS == ("clean", "mildew")
    assert pictures.MAILBOXES == ("none", "upright", "leaning", "down")
    assert (pictures.DRAWING, pictures.DRAWING_2) == (1, 2)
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
    ("drawing", {"drawing": 3}),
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


# --- The second drawing ----------------------------------------------------------

# A home of drawing 2 with nothing wrong, by day, written out here: clear
# paving, clean walls and a mailbox that stands upright.
PLAIN_2 = Scene(
    drawing=2,
    number="0616",
    house=(0, 0, 0),
    light="day",
    lawn="kept",
    containers="none",
    vehicles=(),
    covered=False,
    sign="",
    garden=0,
    paving="clear",
    siding="clean",
    mailbox="upright",
)
STATES = ("upright", "leaning", "down")

# Drawing 1 has 62 colours, and drawing 2 twelve after them: the numbers
# of the stain on a wall, of a weed with its crack, and of the mailbox.
FIRST_COLOURS = 62
STAIN = (
    pictures.MILDEW,
    pictures.MILDEW_LINE,
    pictures.MILDEW_THIN,
    pictures.MILDEW_THIN_LINE,
)
SPROUTS = (pictures.SPROUT, pictures.SPROUT_DARK)
WEEDS = (*SPROUTS, pictures.CRACK)
MAILBOX = (
    pictures.MAIL_BOX,
    pictures.MAIL_EDGE,
    pictures.MAIL_POST,
    pictures.MAIL_POST_SHADE,
    pictures.MAIL_FLAG,
)
POST = (pictures.MAIL_POST, pictures.MAIL_POST_SHADE)
BARE_WALL = (pictures.WALL, pictures.WALL_LINE)
UNDER_ROOF = (pictures.ROOF, pictures.ROOF_LINE, pictures.TRIM)

# For a home with its garage on the right: the garage door with its
# frame; the wall the door stands in, from the home's corner to the
# garage's wing; and the largest board a sign can have, three lines of
# twenty letters, with its posts. A sign `check` takes needs no more.
GARAGE_DOOR = (497, 247, 685, 330)
DOOR_WALL = (170, 480)
LARGEST_BOARD = (14, 421, 389, 534)
# The four paved places of a home with its garage on the right, each from
# its left column to before its right and from its top row to before its
# bottom: the walk; the driveway, which runs through the curb; the strip
# beside the garage; and the band at the street's edge, which is the curb.
PAVED_PLACES = {
    "the walk": (293, 330, 333, 540),
    "the driveway": (495, 330, 695, 552),
    "the strip beside the garage": (695, 330, 800, 380),
    "the band at the street's edge": (0, 540, 800, 552),
}
# Where the growth of drawing 1's overgrown lawn stands over that strip:
# on its last 24 rows, twenty of blades and a weed's head over the
# tallest. Drawing 2 draws none there.
STRIP_GROWTH_1 = (695, 356, 800, 380)
# A mailbox that lies down lies this many rows of lawn before the band at
# the street's edge.
DOWN_GAP = 8


def scene2(**values: object) -> Scene:
    return scene(**{"drawing": 2, "mailbox": "upright", **values})


def first(sample: Scene) -> Scene:
    """The scene of drawing 1 that holds the ten values of a scene of
    drawing 2."""
    return replace(sample, drawing=1, paving="clear", siding="clean", mailbox="none")


def heaviest_2(shape: int, light: str, mailbox: str) -> Scene:
    """A scene of drawing 2 of a shape with everything that costs bytes."""
    return replace(
        heaviest(shape, light),
        drawing=2,
        paving="weeds",
        siding="mildew",
        mailbox=mailbox,
    )


def spots(rows: list[bytes], numbers: tuple[int, ...]) -> set[Place]:
    """As `places_of`, for numbers that few rows hold: a row that holds
    none of them is passed over."""
    wanted = bytes(numbers)
    return {
        (x, y)
        for y, row in enumerate(rows)
        if len(row.translate(None, wanted)) != len(row)
        for x, number in enumerate(row)
        if number in numbers
    }


def within(places: set[Place], area: tuple[int, int, int, int]) -> set[Place]:
    """The places that stand in an area: from its left to before its right
    and from its top to before its bottom."""
    left, top, right, bottom = area
    return {(x, y) for x, y in places if left <= x < right and top <= y < bottom}


def groups(places: set[Place]) -> list[set[Place]]:
    """Places in groups, from the top: two places are of one group when
    they touch, by a side or by a corner."""
    left = set(places)
    found = []
    while left:
        start = min(left, key=lambda place: (place[1], place[0]))
        left.discard(start)
        group = {start}
        edge = [start]
        while edge:
            x, y = edge.pop()
            for near in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if near in left:
                    left.discard(near)
                    group.add(near)
                    edge.append(near)
        found.append(group)
    return found


def apart(one: tuple[int, ...], other: tuple[int, ...]) -> int:
    """How far two colours are from each other: the differences of their
    red, green and blue, added up."""
    return sum(abs(a - b) for a, b in zip(one, other, strict=True))


def off_upright(places: set[Place]) -> float:
    """How many degrees the long way of a shape is off upright, worked out
    from its places: 0 for a shape that stands straight and 90 for one
    that lies flat."""
    count = len(places)
    middle_x = sum(x for x, _ in places) / count
    middle_y = sum(y for _, y in places) / count
    across = sum((x - middle_x) ** 2 for x, _ in places)
    down = sum((y - middle_y) ** 2 for _, y in places)
    both = sum((x - middle_x) * (y - middle_y) for x, y in places)
    return 90 - abs(math.degrees(0.5 * math.atan2(2 * both, across - down)))


REFUSED_2: list[tuple[str, Scene]] = [
    # A scene of drawing 1 with one of the three off what drawing 1 draws.
    ("paving", scene(paving="weeds")),
    ("siding", scene(siding="mildew")),
    ("mailbox", scene(mailbox="upright")),
    ("mailbox", scene(mailbox="leaning")),
    ("mailbox", scene(mailbox="down")),
    ("paving", scene(paving="weeds", siding="mildew", mailbox="upright")),
    # A scene of drawing 2 with no mailbox.
    ("mailbox", scene(drawing=2)),
    ("mailbox", scene2(mailbox="none")),
    ("mailbox", scene2(mailbox="none", paving="weeds", siding="mildew")),
    # Any other value than the table's, in either drawing.
    ("paving", scene2(paving="cracked")),
    ("paving", scene2(paving="")),
    ("paving", scene2(paving=None)),
    ("paving", scene2(paving=("weeds",))),
    ("siding", scene2(siding="dirty")),
    ("siding", scene2(siding="Mildew")),
    ("siding", scene2(siding=True)),
    ("mailbox", scene2(mailbox="fallen")),
    ("mailbox", scene2(mailbox="upright ")),
    ("mailbox", scene2(mailbox=1)),
    ("paving", scene(paving="cracked")),
    ("siding", scene(siding=None)),
    ("mailbox", scene(mailbox="")),
    # Every drawing but 1 and 2, whatever else the scene holds.
    ("drawing", scene2(drawing=3)),
    ("drawing", scene2(drawing=0)),
    ("drawing", scene2(drawing="2")),
    ("drawing", scene2(drawing=2.0)),
    ("drawing", scene2(drawing=None)),
]


@pytest.mark.parametrize(("name", "wrong"), REFUSED_2)
def test_a_scene_is_held_to_its_drawing(name: str, wrong: Scene) -> None:
    """protects=a scene is drawn by its own drawing or refused (criterion
    5 of docs/specs/m4-7-3-three-more-kinds.md): no picture of drawing 1
    ever holds weeds, mildew or a mailbox, so that what drawing 1 draws
    stays what it was, and no home of drawing 2 is drawn without a
    mailbox;
    fails_when=`draw`, `canvas` or `check` takes a scene of drawing 1
    with `paving`, `siding` or `mailbox` at another value than `clear`,
    `clean` and `none`; a scene of drawing 2 with `mailbox` at `none`; a
    value of the three that the table does not have; or a drawing that is
    not the whole number 1 or 2;
    no_claim=the scenes written in the table above.
    """
    for refuse in (pictures.check, canvas, draw):
        with pytest.raises(SceneError) as raised:
            refuse(wrong)
        assert str(raised.value).startswith(f"{name}: ")


@pytest.mark.parametrize(
    ("name", "values"), [row for row in REFUSED if row[0] != "drawing"]
)
def test_drawing_2_refuses_what_drawing_1_refuses(
    name: str, values: dict[str, object]
) -> None:
    """protects=for the ten values of drawing 1, drawing 2 takes what
    drawing 1 takes and no more;
    fails_when=`draw`, `canvas` or `check` takes a scene of drawing 2 with
    one of the ten values that drawing 1 refuses, or names another value
    in its refusal;
    no_claim=the values of the table of drawing 1, each in a scene of
    drawing 2 that is otherwise plain.
    """
    wrong = scene2(**values)
    for refuse in (pictures.check, canvas, draw):
        with pytest.raises(SceneError) as raised:
            refuse(wrong)
        assert str(raised.value).startswith(f"{name}: ")


def test_every_choice_of_drawing_2_is_drawn_and_is_another_picture() -> None:
    """protects=every choice the table of the second drawing gives is
    drawn, and no two choices are one picture;
    fails_when=one of the twelve scenes of a paving, a siding and a
    mailbox is refused or has another's bytes; a scene of drawing 2 that
    differs from the plain one in one of the ten earlier values is
    refused, or has the plain one's bytes or another choice's; or a
    picture of drawing 2 has the bytes of the picture of drawing 1 with
    the same ten values;
    no_claim=the three new values in every combination, and the ten
    earlier ones changed one at a time, by day.
    """
    assert scene2() == PLAIN_2
    pictures.check(PLAIN)
    new = [
        scene2(paving=paving, siding=siding, mailbox=mailbox)
        for paving in ("clear", "weeds")
        for siding in ("clean", "mildew")
        for mailbox in STATES
    ]
    for choice in new:
        pictures.check(choice)
    assert len({draw(choice) for choice in new}) == len(new) == 12
    choices: list[Scene] = [PLAIN_2]
    choices += [scene2(house=(shape, 0, 0)) for shape in (1, 2, 3)]
    choices += [scene2(house=(0, wall, 0)) for wall in (1, 2, 3, 4, 5)]
    choices += [scene2(house=(0, 0, roof)) for roof in (1, 2, 3)]
    choices += [scene2(light=light) for light in ("dusk", "dark")]
    choices += [scene2(lawn="overgrown")]
    choices += [
        scene2(containers=held) for held in ("at_curb", "beside_garage", "bags")
    ]
    choices += [scene2(vehicles=(vehicle,)) for vehicle in EVERY_VEHICLE]
    choices += [scene2(covered=True)]
    choices += [scene2(sign="WELCOME"), scene2(sign="WELCOME HOME")]
    choices += [scene2(garden=garden) for garden in (1, 2, 3)]
    choices += [scene2(number=number) for number in ("", "0", "616", "06160", "0617")]
    drawn = {draw(choice) for choice in choices}
    assert len(drawn) == len(choices) == 34
    assert not drawn & {draw(first(choice)) for choice in choices}


@pytest.mark.parametrize("shape", SHAPES)
def test_drawing_2_draws_for_the_ten_values_what_drawing_1_draws(shape: int) -> None:
    """protects=for the ten earlier values drawing 2 draws what drawing 1
    draws, the home, the lawn, the containers, the vehicles, the number,
    the sign, the garden, the lights and the blur, but for one thing: the
    growth of an overgrown lawn does not stand over the paved strip
    beside the garage. And drawing 1 holds nothing of drawing 2: its
    palette is its 62 colours and no row of it holds a later number;
    fails_when=a picture of drawing 2 with clear paving and clean walls
    differs from the picture of drawing 1 with the same ten values at a
    place that is not the mailbox's and is not, for an overgrown lawn, a
    place where drawing 1's rough grass stands on the strip's last 24
    rows; drawing 2 shows anything but the strip's paving at such a
    place; a kept lawn has such a place, or an overgrown one none; the
    first 62 colours of its palette are not drawing 1's, by day, at dusk
    or in the dark; a palette of drawing 1 has more or fewer than 62
    colours, or one of drawing 2 other than 74; a row of drawing 1 holds
    a number from 62 on; or a covered picture of the two differs
    anywhere;
    no_claim=a plain home, the heaviest scene with a kept lawn and with
    an overgrown one, and one with bins at the street's edge, an
    overgrown lawn and the widest sign, for each state of the mailbox.
    """
    ones = (
        scene(house=(shape, 0, 0), number="12345"),
        replace(heaviest(shape, "day"), lawn="kept"),
        heaviest(shape, "day"),
        scene(
            house=(shape, 3, 2),
            lawn="overgrown",
            containers="at_curb",
            sign=WIDEST_SIGN,
            garden=shape,
        ),
    )
    for one in ones:
        before = canvas(one)
        assert max(max(row) for row in before) < FIRST_COLOURS
        # The one exception, of exactly these places: where the growth of
        # drawing 1's overgrown lawn stands over the strip beside the
        # garage. A kept lawn has no such place.
        rough = straight(shape, places_of(before, ROUGH))
        over_strip = straight(shape, within(rough, STRIP_GROWTH_1))
        assert bool(over_strip) == (one.lawn == "overgrown")
        for state in STATES:
            two = replace(one, drawing=2, mailbox=state)
            after = canvas(two)
            mailbox = spots(after, MAILBOX)
            assert mailbox
            assert changed(before, after) == mailbox | over_strip, state
            assert {after[y][x] for x, y in over_strip} <= {pictures.PAVING}
            assert canvas(replace(two, covered=True)) == canvas(
                replace(one, covered=True)
            )
            for light in ("day", "dusk", "dark"):
                old = colours(replace(one, light=light))
                new = colours(replace(two, light=light))
                assert len(old) == FIRST_COLOURS and len(new) == FIRST_COLOURS + 12
                assert new[:FIRST_COLOURS] == old


def test_an_overgrown_lawn_is_kept_off_the_paving_by_one_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=an overgrown lawn of drawing 2 is not taken for weeds in
    the paving: as the tree has it, its growth lies on no paved place,
    for both ways a home is turned; drawing 1 still stands over the near
    edge of the strip beside the garage, as it always did; and one number
    of drawing 2 alone, `STRIP_GROWTH_2`, decides the difference;
    fails_when=for one of the four shapes a pixel of rough grass, or any
    pixel that differs between the overgrown and the kept picture of
    drawing 2, lies in the walk, the driveway, the strip beside the
    garage or the band at the street's edge, each by its own columns and
    rows written out here, in a plain yard; a pixel of rough grass lies
    in one of the four in the heaviest scene; the lawn of drawing 2 holds
    kept grass, does not stand before the walls, or is not rough along
    the strip's edge; drawing 1's growth no longer stands on the strip's
    last 24 rows, or stands on another paved place; the two drawings
    differ anywhere but at the mailbox and at that growth; with
    `STRIP_GROWTH_2` set to 20 drawing 2 does not draw the growth over
    the strip as drawing 1 does; or drawing 1 reads that number;
    no_claim=the growth is found by its five colours and by what differs
    from the kept picture. The number is set here, after the tree's value
    is held, only to show that it is the one place.
    """
    olds: dict[int, list[bytes]] = {}
    for shape in SHAPES:
        kept = canvas(scene2(house=(shape, 0, 0)))
        new = canvas(scene2(house=(shape, 0, 0), lawn="overgrown"))
        growth = straight(shape, places_of(new, ROUGH))
        differs = straight(shape, changed(kept, new))
        assert growth and growth <= differs
        heavy = canvas(heaviest_2(shape, "day", "down"))
        heavy_growth = straight(shape, places_of(heavy, ROUGH))
        for name, area in PAVED_PLACES.items():
            assert not within(growth, area), (shape, name)
            assert not within(differs, area), (shape, name)
            assert not within(heavy_growth, area), (shape, name)
        # Still a yard nobody has kept: no kept grass, growth before the
        # walls, and rough grass along the strip's edge.
        assert places_of(new, LAWN) == set()
        assert min(y for _, y in growth) <= SILL - 30
        assert {new[STRIP_END][turn(shape, x)] for x in range(DRIVE[1], WIDE)} <= set(
            ROUGH
        )
        # Drawing 1, as it always was: over the strip's near edge, and on
        # no other paved place.
        old = canvas(scene(house=(shape, 0, 0), lawn="overgrown"))
        old_growth = straight(shape, places_of(old, ROUGH))
        over = within(old_growth, PAVED_PLACES["the strip beside the garage"])
        assert over and over == within(over, STRIP_GROWTH_1)
        for name, area in PAVED_PLACES.items():
            on_strip = name == "the strip beside the garage"
            assert bool(within(old_growth, area)) == on_strip, name
        assert straight(shape, changed(old, new)) == over | straight(
            shape, spots(new, MAILBOX)
        )
        olds[shape] = old
    # The one place: at 20, drawing 2 would stand over the strip as
    # drawing 1 does; and drawing 1 never reads the number.
    monkeypatch.setattr(pictures, "STRIP_GROWTH_2", 20)
    for shape in SHAPES:
        as_one = canvas(scene2(house=(shape, 0, 0), lawn="overgrown"))
        assert changed(olds[shape], as_one) == spots(as_one, MAILBOX)
        assert canvas(scene(house=(shape, 0, 0), lawn="overgrown")) == olds[shape]
    monkeypatch.setattr(pictures, "STRIP_GROWTH_2", 7)
    assert canvas(scene(house=(0, 0, 0), lawn="overgrown")) == olds[0]


# --- Weeds in the paving ---------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_weeds_grow_through_the_walk_and_the_driveway(shape: int) -> None:
    """protects=`weeds` is green growth through the walk and through the
    driveway, in at least six places, three at least on each, every one
    at least 12 pixels tall and out of a dark crack of the paving, in
    greens that stand out from the paving by day and at dusk; and none
    stands on the lawn, so that weeds in the paving are not taken for a
    lawn nobody has kept;
    fails_when=`weeds` paints a place that is not walk or driveway in the
    picture with clear paving, or changes a place it does not paint with
    its own three numbers; fewer than three weeds stand on the walk or on
    the driveway, or other numbers than the six and the nine this drawing
    draws; a weed is under 12 pixels tall, stands on both the walk and the
    driveway, or has no crack under its foot; a green of a weed is under
    300 from the walk's or the driveway's colour by day or under 170 at
    dusk, or is not green; or a picture with clear paving holds a weed;
    no_claim=that a weed reads as a plant is the samples'.
    """
    clear = canvas(scene2(house=(shape, 0, 0)))
    rows = canvas(scene2(house=(shape, 0, 0), paving="weeds"))
    assert spots(clear, WEEDS) == set()
    painted = spots(rows, WEEDS)
    assert changed(clear, rows) == painted
    under = {clear[y][x] for x, y in painted}
    assert under <= set(DRIVEWAY) | set(WALKWAY)
    cracks = straight(shape, spots(rows, (pictures.CRACK,)))
    on_walk = on_drive = 0
    for weed in groups(straight(shape, spots(rows, SPROUTS))):
        left, top, right, bottom = box(weed)
        assert bottom - top >= 12, (left, top)
        stands_on = {clear[y][turn(shape, x)] for x, y in weed}
        if stands_on <= set(WALKWAY):
            on_walk += 1
            assert WALK[0] <= left and right <= WALK[1] and SILL < top and bottom < CURB
        else:
            assert stands_on <= set(DRIVEWAY), (left, top)
            on_drive += 1
            assert DRIVE[0] <= left and right <= DRIVE[1]
            assert SILL < top and bottom < STREET
        # Out of a crack: the dark line runs under its foot.
        assert {(x, bottom) for x in range(left, right)} & cracks, (left, top)
    assert on_walk >= 3 and on_drive >= 3 and on_walk + on_drive >= 6
    assert (on_walk, on_drive) == (6, 9)
    for light, least in (("day", 300), ("dusk", 170)):
        palette = colours(scene2(house=(shape, 0, 0), light=light))
        for green in SPROUTS:
            red, much, blue = palette[green]
            assert much > red and much > blue
            for ground in (pictures.PAVING, pictures.WALK):
                assert apart(palette[green], palette[ground]) >= least
        for ground in (pictures.PAVING, pictures.WALK):
            assert apart(palette[pictures.CRACK], palette[ground]) >= least * 3 // 5


@pytest.mark.parametrize("shape", SHAPES)
def test_no_sign_hides_a_weed_of_the_driveway_and_a_car_hides_one(shape: int) -> None:
    """protects=a picture with weeds shows them beside whatever else it
    holds (criterion 5): a sign's board hides none of the driveway's, and
    three at least of the walk's stay in view beside any sign and three
    of the driveway's beside any vehicle;
    fails_when=beside the widest board or the tallest the driveway's
    weeds are not, pixel for pixel, what they are without it, or a weed
    of the driveway stands where the largest board a sign can have does;
    fewer than three weeds of the walk stand whole beside one of those
    boards; a car on the driveway leaves fewer than eight of the
    driveway's nine whole, or hides one of the walk's; a trailer, a boat
    or a car on the lawn hides any; or a car across the walk leaves fewer
    than four of the walk's six whole;
    no_claim=the world never draws weeds with a car across the walk: what
    that picture shows is held here so that it is known, and is the tips
    of one weed over the car's roof, the foot of another under it, and
    four whole below it.
    """
    weedy = scene2(house=(shape, 0, 0), paving="weeds")
    alone = spots(canvas(weedy), WEEDS)
    weeds = groups(spots(canvas(weedy), SPROUTS))
    drive = [weed for weed in weeds if box(straight(shape, weed))[0] >= DRIVE[0]]
    walk = [weed for weed in weeds if box(straight(shape, weed))[2] <= WALK[1]]
    assert (len(walk), len(drive)) == (6, 9)
    drive_places = {place for place in alone if turn(shape, place[0]) >= DRIVE[0]}

    def whole(beside: Scene, some: list[set[Place]]) -> int:
        seen = spots(canvas(beside), SPROUTS)
        return sum(weed <= seen for weed in some)

    for sign in (WIDEST_SIGN, TALLEST_SIGN, "A" * 40):
        beside = replace(weedy, sign=sign)
        seen = spots(canvas(beside), WEEDS)
        assert {
            place for place in seen if turn(shape, place[0]) >= DRIVE[0]
        } == drive_places, sign
        assert whole(beside, walk) >= 3, sign
        assert whole(beside, drive) == 9, sign
    assert not within(straight(shape, drive_places), LARGEST_BOARD)
    clear_of_board = [
        weed for weed in walk if not within(straight(shape, weed), LARGEST_BOARD)
    ]
    assert len(clear_of_board) >= 3
    hidden: dict[tuple[str, ...], tuple[int, int]] = {
        ("car_on_driveway",): (6, 8),
        ("trailer",): (6, 9),
        ("boat",): (6, 9),
        ("car_on_lawn",): (6, 9),
        ("car_on_driveway", "trailer", "boat"): (6, 8),
        ("car_across_walk",): (4, 9),
    }
    for vehicles, (of_walk, of_drive) in hidden.items():
        beside = replace(weedy, vehicles=vehicles)
        assert (whole(beside, walk), whole(beside, drive)) == (of_walk, of_drive)
    for held in ("at_curb", "beside_garage", "bags"):
        beside = replace(weedy, containers=held, lawn="overgrown")
        assert spots(canvas(beside), WEEDS) == alone, held


# --- Mildew on the walls ---------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_mildew_runs_down_the_walls_from_under_the_roof(shape: int) -> None:
    """protects=`mildew` is dark staining that runs down the walls from
    under the roof, over a third at least of the width of the wall the
    door stands in, uneven in length, with clean wall between its
    patches; none is on the garage door, a window or a door, and none
    reaches the number's plate;
    fails_when=`mildew` paints a place that is not bare wall in the clean
    picture, or changes a place it does not paint with its own four
    numbers; a line of the siding does not show through the stain; a
    stained column does not begin at the wall's first row under the
    roof's edge, or is broken on its way down; fewer than a third of the
    columns of the door's wall are stained, or none on one side of the
    door; the stains of that wall have fewer than eight lengths, the
    longest under three times the shortest, or stand in fewer than three
    patches; a stain stands within the garage door's frame, or on one of
    the twelve rows above the plate or lower; or a clean picture holds a
    stain;
    no_claim=that it reads as mildew, and not as a shadow or as boards,
    is the samples'.
    """
    clean = canvas(scene2(house=(shape, 0, 0), number="12345"))
    rows = canvas(scene2(house=(shape, 0, 0), number="12345", siding="mildew"))
    assert spots(clean, STAIN) == set()
    stained = spots(rows, STAIN)
    assert changed(clean, rows) == stained
    for x, y in stained:
        was = clean[y][x]
        assert was in BARE_WALL, (x, y)
        lined = rows[y][x] in (pictures.MILDEW_LINE, pictures.MILDEW_THIN_LINE)
        assert lined == (was == pictures.WALL_LINE)
    columns: dict[int, list[int]] = {}
    for x, y in sorted(straight(shape, stained)):
        columns.setdefault(x, []).append(y)
    for x, ys in columns.items():
        there = turn(shape, x)
        top = ys[0]
        # From under the roof: no bare wall stands above the stain, and
        # the roof's edge stands on it.
        assert clean[top - 1][there] in UNDER_ROOF, x
        assert not [y for y in range(top) if clean[y][there] in BARE_WALL], x
        # Down the wall, unbroken.
        assert ys == list(range(top, top + len(ys))), x
    of_door_wall = [x for x in columns if DOOR_WALL[0] <= x < DOOR_WALL[1]]
    assert 3 * len(of_door_wall) >= DOOR_WALL[1] - DOOR_WALL[0]
    assert [x for x in of_door_wall if x < DOOR[0]]
    assert [x for x in of_door_wall if x >= DOOR[1]]
    lengths = sorted({len(columns[x]) for x in of_door_wall})
    assert len(lengths) >= 8 and lengths[-1] >= 3 * lengths[0]
    patches = [x for x in of_door_wall if x - 1 not in columns]
    assert len(patches) >= 3
    # Not on the garage door, and not down to the plate.
    assert not within(straight(shape, stained), GARAGE_DOOR)
    _, plate_top, _, _ = box(places_of(clean, (pictures.INK,)))
    assert max(y for _, y in stained) < plate_top - 11
    assert places_of(rows, (pictures.INK, pictures.PLATE)) == places_of(
        clean, (pictures.INK, pictures.PLATE)
    )


def test_mildew_is_told_from_every_wall_by_day_and_at_dusk() -> None:
    """protects=a streak of mildew can be told from each of the six wall
    colours by day and at dusk, and is darker than the wall it is on;
    fails_when=for one of the six walls the thick stain is under 300 from
    the wall's colour by day or under 170 at dusk, or under 250 and 140
    from the colour of the wall's lines; it is not darker than the wall
    by as much; the thin stain is under 150 from the wall by day or under
    85 at dusk, or is not between the wall and the thick stain; or a line
    of the siding does not show in a stain;
    no_claim=the differences are of red, green and blue added up; how
    well a streak is seen is the samples'.
    """
    for wall in range(6):
        for light, least in (("day", 300), ("dusk", 170)):
            palette = colours(scene2(house=(0, wall, 0), light=light))
            thick = palette[pictures.MILDEW]
            thin = palette[pictures.MILDEW_THIN]
            bare = palette[pictures.WALL]
            assert apart(thick, bare) >= least, (wall, light)
            assert sum(bare) - sum(thick) >= least, (wall, light)
            assert apart(thick, palette[pictures.WALL_LINE]) >= least * 5 // 6
            assert apart(thin, bare) >= least // 2, (wall, light)
            assert apart(thin, thick) >= least // 2, (wall, light)
            assert sum(thick) < sum(thin) < sum(bare)
            assert palette[pictures.MILDEW_LINE] != thick
            assert palette[pictures.MILDEW_THIN_LINE] != thin


# --- The mailbox -----------------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_the_mailbox_stands_leans_or_lies_at_the_streets_edge(shape: int) -> None:
    """protects=the mailbox is a box on a post at the street's edge, and
    its three states are told apart: `upright` stands straight, `leaning`
    has post and box at least 25 degrees off upright, and `down` has post
    and box on the ground;
    fails_when=a mailbox paints anything but lawn between the walk and
    the driveway; upright or leaning, it does not stand on the yard's
    last row before the curb, or down, does not lie eight rows before it;
    upright, its post is not straight, under 45 pixels tall or over
    9 wide, its box is not 40 wide, or the box does not stand on the post;
    leaning, the post's long way, worked out from its painted places, is
    under 25 degrees off upright or over 45, the box is under 25 degrees
    off level, the post's top is not toward the walk, or its foot is not
    where the upright post's is; down, the post is not flat on the ground,
    the box does not rest on the ground, the whole is not wider than tall
    or stands more than 45 pixels high; or at half the picture's size the
    three posts are not straight, leaning and flat;
    no_claim=that a state reads as it is named is the samples'.
    """
    base = canvas(scene(house=(shape, 0, 0)))
    whole: dict[str, set[Place]] = {}
    post: dict[str, set[Place]] = {}
    face: dict[str, set[Place]] = {}
    at_half: dict[str, float] = {}
    for state in STATES:
        rows = canvas(scene2(house=(shape, 0, 0), mailbox=state))
        painted = spots(rows, MAILBOX)
        assert changed(base, rows) == painted
        assert {base[y][x] for x, y in painted} <= set(LAWN), state
        whole[state] = straight(shape, painted)
        post[state] = straight(shape, spots(rows, POST))
        face[state] = straight(shape, spots(rows, (pictures.MAIL_BOX,)))
        left, top, right, bottom = box(whole[state])
        assert WALK[1] < left and right <= DRIVE[0], state
        ground = CURB - DOWN_GAP if state == "down" else CURB
        assert top > CURB - 100 and bottom == ground, state
        half = [row[::2] for row in rows[::2]]
        at_half[state] = off_upright(spots(half, POST))
    assert len({frozenset(places) for places in whole.values()}) == 3
    # Upright: a straight post with the box on it.
    left, top, right, bottom = box(post["upright"])
    assert off_upright(post["upright"]) < 1
    assert right - left <= 9 and bottom - top >= 45 and bottom == CURB
    box_left, box_top, box_right, box_bottom = box(face["upright"])
    assert box_bottom <= top and box_left < left and right < box_right
    assert box_right - box_left >= 2 * (box_bottom - box_top)
    edge_left, edge_top, edge_right, _ = box(whole["upright"])
    assert (edge_right - edge_left, CURB - edge_top) == (40, 79)
    # Leaning: post and box 25 degrees off at least, toward the walk,
    # from the foot where the upright post stands.
    assert 25 <= off_upright(post["leaning"]) <= 45
    assert 25 <= 90 - off_upright(face["leaning"]) <= 45
    _, lean_top, _, lean_bottom = box(post["leaning"])
    assert lean_bottom == CURB and lean_top > top
    highest = [x for x, y in post["leaning"] if y == lean_top]
    lowest = [x for x, y in post["leaning"] if y == lean_bottom - 1]
    assert max(highest) < min(lowest) - 15
    assert left - 4 <= min(lowest) and max(lowest) <= right + 4
    # Down: post and box on the ground, wider than tall. The ground it
    # lies on is eight rows before the curb.
    down_left, down_top, down_right, down_bottom = box(post["down"])
    assert off_upright(post["down"]) > 85
    assert down_bottom == CURB - DOWN_GAP and down_bottom - down_top <= 9
    assert down_right - down_left >= 40
    assert left <= down_right - 1 <= right
    assert box(face["down"])[3] >= CURB - DOWN_GAP - 4
    all_left, all_top, all_right, all_bottom = box(whole["down"])
    assert all_bottom == CURB - DOWN_GAP and all_top >= CURB - DOWN_GAP - 45
    assert 2 * (all_right - all_left) >= 3 * (all_bottom - all_top)
    assert box(face["down"])[0] < down_left
    # At half the picture's size, as on the sheet, the three posts are
    # still straight, leaning and flat.
    assert at_half["upright"] < 5, at_half
    assert 25 <= at_half["leaning"] <= 45, at_half
    assert at_half["down"] > 80, at_half


@pytest.mark.parametrize("shape", SHAPES)
def test_lawn_lies_between_a_mailbox_that_is_down_and_the_streets_edge(
    shape: int,
) -> None:
    """protects=a mailbox that lies down is told from the band at the
    street's edge by day and at dusk: at dusk its flat post is nearly
    that band's colour, so eight rows of lawn lie between the two, and
    the post is not taken for a part of the band;
    fails_when=for a kept lawn or an overgrown one, fewer than eight rows
    lie between the lowest place of the fallen post, or of anything else
    of the mailbox, and the band's first row; a place of those rows, from
    eight columns before the mailbox to eight after it, holds anything
    but lawn; the band is not whole under them, its line and its eleven
    rows; the picture's rows differ with the light or with the wall's
    colour; or for one of the six walls the post's colour is under 300
    from a green of the kept lawn by day or under 170 at dusk;
    no_claim=the post at dusk is still near the band's colour: it is told
    from the band by the lawn between them and not by its colour. That it
    reads so is the samples'. An upright or a leaning mailbox stands on
    the yard's last row, which the test before this one holds.
    """
    for lawn, grass in (("kept", LAWN), ("overgrown", ROUGH)):
        down = scene2(house=(shape, 0, 0), lawn=lawn, mailbox="down")
        rows = canvas(down)
        for wall in range(6):
            for light in ("day", "dusk"):
                other = replace(down, house=(shape, wall, 0), light=light)
                assert canvas(other) == rows, (wall, light)
        whole = straight(shape, spots(rows, MAILBOX))
        left, _, right, bottom = box(whole)
        assert box(straight(shape, spots(rows, POST)))[3] == bottom
        assert CURB - bottom >= 8 and CURB - bottom == DOWN_GAP
        columns = [turn(shape, x) for x in range(left - 8, right + 8)]
        between = {rows[y][x] for y in range(bottom, CURB) for x in columns}
        assert between <= set(grass), lawn
        assert {rows[CURB][x] for x in columns} == {pictures.PAVING_LINE}
        band = {rows[y][x] for y in range(CURB + 1, STREET) for x in columns}
        assert band == {pictures.CURB}
    for wall in range(6):
        for light, least in (("day", 300), ("dusk", 170)):
            palette = colours(scene2(house=(shape, wall, 0), light=light))
            for green in LAWN:
                assert apart(palette[pictures.MAIL_POST], palette[green]) >= least


@pytest.mark.parametrize("shape", SHAPES)
def test_the_mailbox_shares_no_place_with_a_bin_a_vehicle_or_a_board(
    shape: int,
) -> None:
    """protects=a mailbox is seen whole whatever else the picture holds
    (criterion 5): it shares no pixel's place with a bin, a bag, a vehicle
    or a sign's board, for either turn of the home;
    fails_when=for one of the three states a place of the mailbox is a
    place that bins at the street's edge or beside the garage, bags, one
    of the five vehicles, the widest board or the tallest paints, or a
    place of the largest board a sign can have, three lines of twenty
    letters, with its posts; or the mailbox is not whole in a picture
    with every vehicle, a sign, weeds, mildew and an overgrown lawn;
    no_claim=the places are those the drawing paints for each thing
    alone; the samples' own scenes are the next test's.
    """
    bare = scene(house=(shape, 0, 0))
    base = canvas(bare)
    additions = {
        held: replace(bare, containers=held)
        for held in ("at_curb", "beside_garage", "bags")
    }
    additions |= {
        vehicle: replace(bare, vehicles=(vehicle,)) for vehicle in EVERY_VEHICLE
    }
    additions |= {
        sign: replace(bare, sign=sign) for sign in (WIDEST_SIGN, TALLEST_SIGN, "A" * 40)
    }
    others = {name: changed(base, canvas(other)) for name, other in additions.items()}
    assert all(others.values()) and len(others) == 11
    for state in STATES:
        mailbox = spots(canvas(scene2(house=(shape, 0, 0), mailbox=state)), MAILBOX)
        for name, places in others.items():
            assert not mailbox & places, (state, name)
        assert not within(straight(shape, mailbox), LARGEST_BOARD), state
        for held in ("at_curb", "bags"):
            everything = replace(
                heaviest_2(shape, "day", state), containers=held, sign=WIDEST_SIGN
            )
            assert spots(canvas(everything), MAILBOX) == mailbox, (state, held)


def test_no_samples_mailbox_shares_a_place_with_what_stands_beside_it() -> None:
    """protects=in every sample a person looks at, the mailbox is whole
    and apart from the bins, the vehicles and the sign of that sample
    (criterion 5);
    fails_when=a sample of drawing 2 that is not covered shows no mailbox;
    a place of its mailbox is a place its containers, one of its vehicles
    or its sign's board paints; or a covered sample shows a mailbox;
    no_claim=the 24 samples; every vehicle, every container and the
    largest board, for all four shapes, are the test before this one's.
    """
    beside = 0
    for name, sample in SAMPLES[33:]:
        mailbox = spots(canvas(sample), MAILBOX)
        if sample.covered:
            assert mailbox == set(), name
            continue
        assert mailbox, name
        bare = replace(first(sample), containers="none", vehicles=(), sign="")
        base = canvas(bare)
        additions = [replace(bare, vehicles=(vehicle,)) for vehicle in sample.vehicles]
        if sample.containers != "none":
            additions.append(replace(bare, containers=sample.containers))
        if sample.sign:
            additions.append(replace(bare, sign=sample.sign))
        for other in additions:
            places = changed(base, canvas(other))
            assert places and not mailbox & places, name
            beside += 1
    # Bins, a boat, a car across the walk, a sign and a car on the
    # driveway: the samples hold a mailbox beside each.
    assert beside == 5


# --- Covered, and the lights, of drawing 2 ---------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_a_covered_picture_of_drawing_2_hides_the_paving_and_the_mailbox(
    shape: int,
) -> None:
    """protects=a covered picture of drawing 2 hides the paving and the
    mailbox under the blur and leaves the wall in view, as it leaves the
    number: so mildew shows on a covered picture, and weeds and the
    mailbox's state do not;
    fails_when=a covered picture with weeds, mildew and a mailbox shows
    anything but the blur from the row 318 down, holds a place of a weed,
    a crack or the mailbox anywhere, changes a row above 292, does not
    hold every place of the open picture's mildew, or its number is not
    read back;
    no_claim=a plain home and the heaviest scene, for each state of the
    mailbox.
    """
    for state in STATES:
        plain = scene2(
            house=(shape, 0, 0),
            number="12345",
            paving="weeds",
            siding="mildew",
            mailbox=state,
        )
        for clear in (plain, heaviest_2(shape, "day", state)):
            open_rows = canvas(clear)
            rows = canvas(replace(clear, covered=True))
            for y in range(HIDDEN_FROM, TALL):
                assert set(rows[y]) <= set(BLUR), y
            assert spots(open_rows, MAILBOX) and spots(open_rows, WEEDS)
            assert spots(rows, MAILBOX) == set() and spots(rows, WEEDS) == set()
            assert rows[:292] == open_rows[:292]
            stains = spots(open_rows, STAIN)
            assert stains and spots(rows, STAIN) == stains
            left, top, _, bottom = box(places_of(rows, (pictures.INK,)))
            assert bottom <= 292
            assert (
                read_letters(rows, left + 6, top + 6, 5, 4, pictures.INK)
                == clear.number
            )


def test_the_dark_leaves_nothing_of_drawing_2_and_dusk_keeps_it_apart() -> None:
    """protects=in drawing 2 as in drawing 1, `dark` leaves nothing to
    tell apart, weeds, mildew and the mailbox among it, and `dusk` is
    dimmer with everything still told apart;
    fails_when=a picture of drawing 2 in the dark, as `zlib` reads it
    back, has more than one colour; a picture at dusk paints other rows
    than by day; for a wall and a roof two colours of the palette are
    alike at dusk that differ by day; one of the twelve colours of
    drawing 2 is another of them or one of the first 62, by day or at
    dusk; or a picture at dusk is not at least a third dimmer;
    no_claim=as the test of drawing 1: two colours are held to differ,
    not to differ by much, but for those the tests of weeds and of mildew
    hold further apart.
    """
    for state in STATES:
        for sample in (heaviest_2(0, "dark", state), heaviest_2(3, "dark", state)):
            back = read_back(draw(sample))
            seen = {back.palette[number] for row in back.rows for number in set(row)}
            assert len(seen) == 1
            assert sum(next(iter(seen))) < 40
    for wall in range(6):
        for roof in range(4):
            day = colours(scene2(house=(0, wall, roof)))
            dusk = colours(scene2(house=(0, wall, roof), light="dusk"))
            assert len(day) == len(dusk) == FIRST_COLOURS + 12
            assert len(set(dusk)) == len(set(day)) == len(set(zip(day, dusk)))
            for palette in (day, dusk):
                later = palette[FIRST_COLOURS:]
                assert len(set(later)) == 12
                assert not set(later) & set(palette[:FIRST_COLOURS])
    for shape in SHAPES:
        sample = heaviest_2(shape, "day", "leaning")
        rows = canvas(sample)
        assert canvas(replace(sample, light="dusk")) == rows
        counts = Counter(number for row in rows for number in row)
        day = colours(sample)
        dusk = colours(replace(sample, light="dusk"))
        light_by_day = sum(sum(day[number]) * count for number, count in counts.items())
        light_at_dusk = sum(
            sum(dusk[number]) * count for number, count in counts.items()
        )
        assert light_at_dusk * 3 < light_by_day * 2


# --- The file, of drawing 2 ------------------------------------------------------


def test_no_picture_of_drawing_2_is_over_60000_bytes() -> None:
    """protects=the limits of the first drawing hold for the second: a
    picture is at most 60,000 bytes and has at most 256 colours;
    fails_when=a sample of drawing 2, or the scene of a shape that holds
    an overgrown lawn, bags, all five vehicles, a sign of three lines,
    five digits, weeds, mildew and a mailbox in one of its three states,
    by day or at dusk, is over 60,000 bytes, or its file has more than
    256 colours or other than the 74 of its palette;
    no_claim=the 24 samples and those 24 scenes; none holds more.
    """
    sizes = {name: len(draw(sample)) for name, sample in SAMPLES[33:]}
    scenes = [sample for _, sample in SAMPLES[33:]]
    for shape in SHAPES:
        for light in ("day", "dusk"):
            for state in STATES:
                heavy = heaviest_2(shape, light, state)
                sizes[f"heaviest {shape} {light} {state}"] = len(draw(heavy))
                scenes.append(heavy)
    assert {name: size for name, size in sizes.items() if size > MOST_BYTES} == {}
    assert len(sizes) == 24 + 24
    for sample in scenes:
        back = read_back(draw(sample))
        assert len(back.palette) == FIRST_COLOURS + 12 <= 256
        assert back.rows == canvas(sample)


# Three scenes of drawing 2, written out here: weeds by day, mildew at
# dusk, and a mailbox down beside a sign. No digest of them is written
# here: they are drawn in new processes and held to this one's.
SCENES_2 = (
    Scene(
        drawing=2,
        number="1350",
        house=(0, 1, 2),
        light="day",
        lawn="kept",
        containers="none",
        vehicles=(),
        covered=False,
        sign="",
        garden=1,
        paving="weeds",
        siding="clean",
        mailbox="upright",
    ),
    Scene(
        drawing=2,
        number="219",
        house=(2, 2, 1),
        light="dusk",
        lawn="kept",
        containers="none",
        vehicles=(),
        covered=False,
        sign="",
        garden=1,
        paving="clear",
        siding="mildew",
        mailbox="upright",
    ),
    Scene(
        drawing=2,
        number="3391",
        house=(3, 1, 2),
        light="day",
        lawn="kept",
        containers="none",
        vehicles=(),
        covered=False,
        sign="TOMATO PLANTS AND HERBS SOLD HERE SUNDAY",
        garden=2,
        paving="clear",
        siding="clean",
        mailbox="down",
    ),
)


def test_a_scene_of_drawing_2_gives_the_same_bytes_in_every_process() -> None:
    """protects=a picture of drawing 2 is a function of its scene and of
    the drawing's file alone, as one of drawing 1 is, so that the world's
    second file can pin its pictures and a second load is a replay;
    fails_when=one of three scenes of drawing 2 written out here, or the
    heaviest scene of drawing 2, drawn twice in this process or in a new
    process under either of two hash seeds, has other bytes;
    no_claim=one image and one Python; no digest of drawing 2 is pinned
    until the founder's session has read the samples. The samples of
    drawing 2 are drawn in new processes by the test of drawing 1, which
    draws every sample.
    """
    scenes = [*SCENES_2, heaviest_2(1, "dusk", "leaning")]
    here = [hashlib.sha256(draw(sample)).hexdigest() for sample in scenes]
    again = [
        hashlib.sha256(pictures.encode(canvas(sample), colours(sample))).hexdigest()
        for sample in scenes
    ]
    assert again == here and len(set(here)) == 4
    script = (
        "import hashlib\n"
        "from world.pictures import Scene, draw\n"
        f"for scene in {scenes!r}:\n"
        "    print(hashlib.sha256(draw(scene)).hexdigest())\n"
    )
    for hash_seed in ("1", "2"):
        done = subprocess.run(
            [sys.executable, "-c", script],
            cwd=SERVER_DIR,
            env={**os.environ, "PYTHONHASHSEED": hash_seed},
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        assert done.stdout.split() == here, hash_seed


# --- The samples ---------------------------------------------------------------

# The SHA-256 of sheet.png and of scenes.txt as `draw_picture_samples`
# wrote them on `8b7df24`, before `world/pictures.py` and the command were
# changed for drawing 2, when the 33 samples of drawing 1 were all there
# were. The first sheet, and the first 33 lines of scenes.txt, are still
# those bytes.
FIRST_SHEET_SHA256 = "aa5e21511d9b0b59cdb6f72d9322603059d7eb41e6a2502e117b87eac51a8297"
FIRST_SCENES_SHA256 = "d998a378e1bde79bf7bda86b2544a33de3df2901bd7d6d158bcd1858124613df"


def test_the_samples_hold_every_choice_of_every_value() -> None:
    """protects=a person who looks at the samples has seen every choice of
    every value a scene has, and every letter and digit the drawing
    writes;
    fails_when=a shape, a wall's colour, a roof's colour, a light, a lawn,
    a choice of containers, a vehicle, a garden, a covered and an open
    picture, a number of none to five digits, a digit, a sign of one, two
    or three lines or a letter is in none of the first 33 samples; two
    samples have one name or one scene; the first 33 are not the samples
    of drawing 1 and the 24 after them those of drawing 2; or there are
    not 57;
    no_claim=choices one at a time; not every pair of them. What the 24
    samples of drawing 2 hold is the next test's.
    """
    assert len(SAMPLES) == 57
    assert SAMPLES[:33] == draw_picture_samples.SAMPLES_1
    assert SAMPLES[33:] == draw_picture_samples.SAMPLES_2
    assert len({name for name, _ in SAMPLES}) == len(SAMPLES)
    assert len({sample for _, sample in SAMPLES}) == len(SAMPLES)
    assert {sample.drawing for _, sample in SAMPLES[33:]} == {2}
    # The samples of drawing 1, held as they were when they were all.
    scenes = [sample for _, sample in SAMPLES[:33]]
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


def test_the_samples_of_drawing_2_hold_what_its_first_readers_are_to_see() -> None:
    """protects=the founder's session, which reads the samples before
    anything of drawing 2 is pinned, has seen every choice of its three
    values by day and at dusk and each scene the spec names: a mailbox
    beside bins at the street's edge, a boat, a car across the walk and a
    sign of 40 characters on three lines, weeds beside a car on the
    driveway, mildew on each of the six walls and on a covered picture,
    an overgrown lawn with clear paving, and weeds with a kept lawn;
    fails_when=one of those is in no sample of drawing 2; a sample is one
    `check` refuses or holds no mailbox; a mailbox that is not the
    sample's subject does not stand upright; the two samples of an
    upright mailbox hold anything else; two samples have one number;
    fewer than three numbers begin with a zero; a shape, a roof or a
    garden is in none; the samples of the mailbox show one turn of the
    home alone; or a sample holds weeds with a car across the walk, which
    the world never draws;
    no_claim=what each sample looks like is the eye's.
    """
    second = dict(SAMPLES[33:])
    scenes = list(second.values())
    assert len(scenes) == 24
    for name, sample in second.items():
        pictures.check(sample)
        assert sample.drawing == 2 and sample.mailbox in STATES, name
        assert name.startswith("mailbox-") or sample.mailbox == "upright", name
        assert not (sample.paving == "weeds" and "car_across_walk" in sample.vehicles)
    lights = ("day", "dusk")
    assert {(sample.light, sample.paving) for sample in scenes} >= {
        (light, paving) for light in lights for paving in ("clear", "weeds")
    }
    assert {(sample.light, sample.siding) for sample in scenes} >= {
        (light, siding) for light in lights for siding in ("clean", "mildew")
    }
    assert {(sample.light, sample.mailbox) for sample in scenes} == {
        (light, mailbox) for light in lights for mailbox in STATES
    }
    # "clear" and "clean" are shown by the two samples of an upright
    # mailbox, which hold nothing else.
    for name, light in (("mailbox-upright", "day"), ("mailbox-upright-dusk", "dusk")):
        sample = second[name]
        assert replace(sample, number="0616", house=(0, 0, 0), garden=0) == replace(
            PLAIN_2, light=light
        )
    assert second["mailbox-bins-at-curb"].containers == "at_curb"
    assert second["mailbox-boat"].vehicles == ("boat",)
    assert second["mailbox-car-across-walk"].vehicles == ("car_across_walk",)
    sign = second["mailbox-sign-three-lines"].sign
    assert len(sign) == 40 and len(sign_lines(sign)) == 3
    with_car = second["weeds-car-on-driveway"]
    assert (with_car.paving, with_car.vehicles) == ("weeds", ("car_on_driveway",))
    by_wall = {
        second[f"mildew-wall-{wall}"].house[1]
        for wall in range(6)
        if second[f"mildew-wall-{wall}"].siding == "mildew"
        and second[f"mildew-wall-{wall}"].light == "day"
    }
    assert by_wall == set(range(6))
    covered = second["mildew-covered"]
    assert covered.covered and covered.siding == "mildew"
    assert [name for name, sample in second.items() if sample.covered] == [
        "mildew-covered"
    ]
    rough = second["lawn-overgrown-paving-clear"]
    assert (rough.lawn, rough.paving) == ("overgrown", "clear")
    weedy = second["weeds-lawn-kept"]
    assert (weedy.lawn, weedy.paving) == ("kept", "weeds")
    numbers = [sample.number for sample in scenes]
    assert len(set(numbers)) == 24 and "" not in numbers
    assert len([number for number in numbers if number.startswith("0")]) >= 3
    assert {sample.house[0] for sample in scenes} == set(range(4))
    assert {sample.house[1] for sample in scenes} == set(range(6))
    assert {sample.house[2] for sample in scenes} == set(range(4))
    assert {sample.garden for sample in scenes} == set(range(4))
    for state in STATES:
        turns = {
            sample.house[0] % 2
            for name, sample in second.items()
            if name.startswith("mailbox-") and sample.mailbox == state
        }
        assert turns == {0, 1}, state


def test_the_first_sheet_is_to_the_byte_what_it_was() -> None:
    """protects=the sheet of drawing 1, which the founder looked at before
    its pictures were pinned, is what it was: the samples of drawing 2
    stand on a sheet of their own;
    fails_when=the sheet of the first 33 samples has other bytes than the
    sheet.png the command wrote before drawing 2, or the second sheet is
    the first;
    no_claim=nothing of the second sheet is pinned.
    """
    sheet = draw_picture_samples.sheet(SAMPLES[:33])
    assert hashlib.sha256(sheet).hexdigest() == FIRST_SHEET_SHA256
    assert draw_picture_samples.sheet(SAMPLES[33:], 33) != sheet


def test_the_command_writes_the_samples_and_their_sheet(tmp_path: Path) -> None:
    """protects=`make picture-samples` leaves what a person looks at before
    anything is pinned: a picture for each named scene, a sheet for each
    drawing that sets its samples side by side, and what each scene
    holds; and what it wrote for drawing 1 is what it always wrote;
    fails_when=`draw_picture_samples` writes another file than the 57
    pictures, sheet.png, sheet-2.png and scenes.txt, a picture that is not
    `draw`'s for its scene, a line of scenes.txt that does not hold its
    scene's values, or a sheet whose tiles are not its drawing's pictures
    at half their size, in their order; the first 33 lines of scenes.txt
    or the bytes of sheet.png are not the ones the command wrote before
    drawing 2; a line of drawing 2 does not hold its thirteen values;
    leaves a picture an earlier run wrote under a name it no longer has;
    or does not print each picture's bytes, the largest and the seconds;
    no_claim=the seconds it prints are a laptop's on one day, and are held
    to nothing here. Nothing of sheet-2.png is pinned.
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
    assert names[0] == "01-clean.png" and names[32] == "33-everything.png"
    assert names[33] == "34-mailbox-upright.png"
    assert names[-1] == "57-weeds-lawn-kept.png"
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [*names, "sheet.png", "sheet-2.png", "scenes.txt", "notes.txt"]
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
        f"{len(SAMPLES)} pictures, sheet.png, sheet-2.png and scenes.txt in {tmp_path}"
    )
    assert printed[-2].startswith(f"largest: {largest} bytes, ")
    assert printed[-1].startswith("seconds for a picture: ")
    scenes_file = (tmp_path / "scenes.txt").read_bytes()
    lines = scenes_file.decode("ascii").splitlines()
    assert len(lines) == len(SAMPLES)
    assert lines[0] == (
        "01-clean.png  number=0616  house=0/0/0  light=day  lawn=kept  "
        "containers=none  vehicles=none  covered=no  sign=none  garden=0"
    )
    assert lines[32] == (
        "33-everything.png  number=90817  house=3/5/3  light=dusk  "
        "lawn=overgrown  containers=bags  "
        "vehicles=car_on_driveway+car_on_lawn+car_across_walk+trailer+boat  "
        "covered=no  sign=GARAGE SALE 8 TO 4  garden=2"
    )
    # The 33 lines of drawing 1 are, byte for byte, the file the command
    # wrote before drawing 2.
    first_lines = b"".join(scenes_file.splitlines(keepends=True)[:33])
    assert hashlib.sha256(first_lines).hexdigest() == FIRST_SCENES_SHA256
    assert lines[33] == (
        "34-mailbox-upright.png  drawing=2  number=0714  house=0/0/0  light=day  "
        "lawn=kept  containers=none  vehicles=none  covered=no  sign=none  "
        "garden=0  paving=clear  siding=clean  mailbox=upright"
    )
    assert lines[46] == (
        "47-mailbox-sign-three-lines.png  drawing=2  number=3391  house=3/1/2  "
        "light=day  lawn=kept  containers=none  vehicles=none  covered=no  "
        "sign=TOMATO PLANTS AND HERBS SOLD HERE SUNDAY  garden=2  paving=clear  "
        "siding=clean  mailbox=down"
    )
    for place, (name, sample) in enumerate(SAMPLES[33:], start=33):
        values = lines[place].split("  ")
        assert values[0] == names[place]
        assert [value.split("=")[0] for value in values[1:]] == [
            field.name for field in fields(Scene)
        ], name
        assert values[1] == "drawing=2"
        assert values[-3:] == [
            f"paving={sample.paving}",
            f"siding={sample.siding}",
            f"mailbox={sample.mailbox}",
        ]
    # The sheets: six to a line, each at half its size, in its own
    # colours; the first holds the samples of drawing 1 and the second
    # those of drawing 2.
    first_sheet = (tmp_path / "sheet.png").read_bytes()
    assert hashlib.sha256(first_sheet).hexdigest() == FIRST_SHEET_SHA256
    for file, tall, samples in (
        ("sheet.png", 6, SAMPLES[:33]),
        ("sheet-2.png", 4, SAMPLES[33:]),
    ):
        sheet = read_back((tmp_path / file).read_bytes())
        assert sheet.kinds == [b"IHDR", b"PLTE", b"IDAT", b"IEND"]
        assert (len(sheet.rows[0]), len(sheet.rows)) == (6 * 408 + 8, tall * 330 + 8)
        assert len(sheet.palette) <= 256
        # A tile is named by its file's number, on either sheet.
        caption = names[SAMPLES.index(samples[0])][:-4].replace("-", " ").upper()
        assert caption in ("01 CLEAN", "34 MAILBOX UPRIGHT")
        assert read_letters(sheet.rows, 8, 8 + 300 + 4, len(caption), 2, 1) == caption
        for place, (name, sample) in enumerate(samples):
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
