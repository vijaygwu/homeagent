"""Draws a made-up home's front from a scene, as a PNG of 800 by 600 pixels
("The world's pictures" of docs/specs/m4-7-1-inspections.md).

A picture is a drawing made by this file and is no photograph. It gives the
product something to store, show and hold a finding against.

A picture's bytes are a function of its scene and of this file alone. So
this file keeps the rules of the world's code, and three of its own:

- Integer arithmetic only, no random call, no set and no clock. What looks
  uneven in a picture, the grass of a yard nobody has kept, comes from one
  fixed row of numbers, `_MARKS`.
- No compressor is called. The compressed stream is written here, with the
  fixed codes of the DEFLATE format, and `zlib` gives the two checksums a
  PNG holds and nothing else. Another version of a compressor would give
  other bytes for the same picture, and a picture's SHA-256 is pinned in
  the world's file.
- What a version of the drawing draws is never changed once it is on
  `main`: a copy that holds the old pictures could not be loaded again. A
  better drawing is a new version, drawn beside the ones before it.

There are two versions ("The second drawing" of
docs/specs/m4-7-3-three-more-kinds.md). `drawing` 1 is what it was, to the
byte: its scenes, its palette and its rows. `drawing` 2 draws for the ten
values of a scene what drawing 1 draws, by the same code, and three things
more: weeds in the paving, mildew on the walls and a mailbox at the
street's edge. Its colours stand after drawing 1's in its own palette, and
a picture of drawing 1 holds none of them. In one thing drawing 2 does not
draw what drawing 1 draws: the growth of an overgrown lawn stands on no
paved surface, where drawing 1's stands over the near edge of the strip
beside the garage (STRIP_GROWTH_2).

A picture is painted in rows of palette numbers, one byte for a pixel. A
row is filled by slices, never pixel by pixel, and the stream is found by
patterns: a row equal to an earlier one is copied whole, a stretch equal to
the row above is copied from it, and the rest is written as runs of one
colour.

A home is drawn with its garage on the right. The shapes 1 and 3 are drawn
so and then turned left to right, before any digit or letter is written.
The mailbox is drawn before the turn, so it turns with the home and keeps
its place between the walk and the driveway.
"""

import re
from dataclasses import dataclass
from math import isqrt
from zlib import adler32, crc32

WIDTH = 800
HEIGHT = 600

# The first version of the drawing. The world's first files are written
# with it, and what it draws never changes.
DRAWING = 1
# The second version, which draws three values more.
DRAWING_2 = 2
DRAWINGS = (DRAWING, DRAWING_2)

LIGHTS = ("day", "dusk", "dark")
LAWNS = ("kept", "overgrown")
CONTAINERS = ("none", "at_curb", "beside_garage", "bags")
# In the order a scene names them.
VEHICLES = ("car_on_driveway", "car_on_lawn", "car_across_walk", "trailer", "boat")
HOUSE_SHAPES = 4
WALL_COLOURS = 6
ROOF_COLOURS = 4
GARDENS = 4
# A plate beside the door has room for five digits, and no home of the
# world has more.
NUMBER_DIGITS = 5
SIGN_CHARACTERS = 40
SIGN_LINES = 3
# A sign's line is made longer than this only for a word that is.
SIGN_LINE = 20
# The three values drawing 2 adds. The first choice of each is what
# drawing 1 has, and all it has. Drawing 2 draws no home without a
# mailbox.
PAVINGS = ("clear", "weeds")
SIDINGS = ("clean", "mildew")
MAILBOXES = ("none", "upright", "leaning", "down")

Colour = tuple[int, int, int]


@dataclass(frozen=True)
class Scene:
    """What a picture shows. These values and no others."""

    # The version of the drawing: 1 or 2.
    drawing: int
    # The digits on the plate beside the door, as written, or "" for no
    # plate.
    number: str
    # The home's shape, its wall's colour and its roof's colour, each a
    # number from 0.
    house: tuple[int, int, int]
    # One of LIGHTS.
    light: str
    # One of LAWNS.
    lawn: str
    # One of CONTAINERS.
    containers: str
    # Names of VEHICLES, each once at most, in the order of VEHICLES.
    vehicles: tuple[str, ...]
    # Whether a dark blur hides the lower part of the picture.
    covered: bool
    # The words of a yard sign, capital letters and digits with one space
    # between two words, or "" for no sign.
    sign: str
    # One of four gardens, a number from 0.
    garden: int
    # The three values of drawing 2, each with what drawing 1 has.
    # One of PAVINGS: whether weeds grow through the walk and the driveway.
    paving: str = "clear"
    # One of SIDINGS: whether mildew runs down the walls.
    siding: str = "clean"
    # One of MAILBOXES: how the mailbox at the street's edge stands.
    mailbox: str = "none"


class SceneError(ValueError):
    """A scene holds a value this drawing does not draw."""


_NUMBER = re.compile(r"[0-9]*")
_SIGN = re.compile(r"[A-Z0-9]+( [A-Z0-9]+)*")


def _is_number(value: object, below: int) -> bool:
    return type(value) is int and 0 <= value < below


def check(scene: Scene) -> None:
    """Raise SceneError, naming the value, unless every value of the scene
    is one its drawing draws. For the ten values of drawing 1, drawing 2
    takes what drawing 1 takes."""
    if type(scene.drawing) is not int or scene.drawing not in DRAWINGS:
        raise SceneError(f"drawing: {scene.drawing!r} is not one of {DRAWINGS}")
    number = scene.number
    if not isinstance(number, str) or not _NUMBER.fullmatch(number):
        raise SceneError(f"number: {number!r} is not a text of digits")
    if len(number) > NUMBER_DIGITS:
        raise SceneError(f"number: {number!r} has more than {NUMBER_DIGITS} digits")
    house = scene.house
    if not (
        isinstance(house, tuple)
        and len(house) == 3
        and _is_number(house[0], HOUSE_SHAPES)
        and _is_number(house[1], WALL_COLOURS)
        and _is_number(house[2], ROOF_COLOURS)
    ):
        raise SceneError(
            f"house: {house!r} is not a shape below {HOUSE_SHAPES}, a wall "
            f"below {WALL_COLOURS} and a roof below {ROOF_COLOURS}"
        )
    if scene.light not in LIGHTS:
        raise SceneError(f"light: {scene.light!r} is not one of {LIGHTS}")
    if scene.lawn not in LAWNS:
        raise SceneError(f"lawn: {scene.lawn!r} is not one of {LAWNS}")
    if scene.containers not in CONTAINERS:
        raise SceneError(f"containers: {scene.containers!r} is not one of {CONTAINERS}")
    vehicles = scene.vehicles
    if not isinstance(vehicles, tuple) or vehicles != tuple(
        name for name in VEHICLES if name in vehicles
    ):
        raise SceneError(
            f"vehicles: {vehicles!r} is not a tuple of names of {VEHICLES}, "
            "each once at most and in that order"
        )
    if type(scene.covered) is not bool:
        raise SceneError(f"covered: {scene.covered!r} is not a yes or a no")
    sign = scene.sign
    if not isinstance(sign, str) or (sign != "" and not _SIGN.fullmatch(sign)):
        raise SceneError(
            f"sign: {sign!r} is not capital letters and digits with one space "
            "between two words"
        )
    if len(sign) > SIGN_CHARACTERS:
        raise SceneError(f"sign: {sign!r} has more than {SIGN_CHARACTERS} characters")
    if not _is_number(scene.garden, GARDENS):
        raise SceneError(f"garden: {scene.garden!r} is not a number below {GARDENS}")
    later = (
        ("paving", scene.paving, PAVINGS),
        ("siding", scene.siding, SIDINGS),
        ("mailbox", scene.mailbox, MAILBOXES),
    )
    for name, value, choices in later:
        if not isinstance(value, str) or value not in choices:
            raise SceneError(f"{name}: {value!r} is not one of {choices}")
        if scene.drawing == DRAWING and value != choices[0]:
            raise SceneError(
                f"{name}: {value!r} is not {choices[0]!r}, which is all that "
                f"drawing {DRAWING} draws"
            )
    if scene.drawing == DRAWING_2 and scene.mailbox == MAILBOXES[0]:
        raise SceneError(
            f"mailbox: {scene.mailbox!r} is not one of {MAILBOXES[1:]}: drawing "
            f"{DRAWING_2} draws no home without a mailbox"
        )


# --- The colours --------------------------------------------------------------

# A colour's number in the palette. A row of a picture holds these.
(
    SKY,
    HEDGE,
    WALL,
    WALL_LINE,
    ROOF,
    ROOF_LINE,
    TRIM,
    GLASS,
    DOOR,
    KNOB,
    GARAGE,
    GARAGE_LINE,
    CHIMNEY,
    FOOTING,
    PAVING,
    PAVING_LINE,
    WALK,
    WALK_LINE,
    CURB,
    STREET,
    STREET_LINE,
    GRASS,
    GRASS_STRIPE,
    ROUGH,
    ROUGH_DARK,
    ROUGH_LIGHT,
    ROUGH_DRY,
    WEED,
    TRUNK,
    LEAF,
    LEAF_LIGHT,
    SHRUB,
    BIN_A,
    BIN_A_LID,
    BIN_B,
    BIN_B_LID,
    TYRE,
    HUB,
    BAG,
    BAG_SHINE,
    BAG_LIGHT,
    CAR_A,
    CAR_B,
    CAR_C,
    CAR_GLASS,
    LAMP,
    TAIL,
    BUMPER,
    METAL,
    METAL_DARK,
    HULL,
    HULL_STRIPE,
    MOTOR,
    PLATE,
    INK,
    BOARD,
    POST,
    BLUR_RIM,
    BLUR_EDGE,
    BLUR_MID,
    BLUR_DEEP,
    BLUR,
) = range(62)
# The colours drawing 2 adds, after the last of drawing 1's. No row and no
# palette of a picture of drawing 1 holds one of these numbers.
(
    MILDEW,
    MILDEW_LINE,
    MILDEW_THIN,
    MILDEW_THIN_LINE,
    CRACK,
    SPROUT,
    SPROUT_DARK,
    MAIL_BOX,
    MAIL_EDGE,
    MAIL_POST,
    MAIL_POST_SHADE,
    MAIL_FLAG,
) = range(62, 74)

# Each colour by day. The four of a home's wall and roof are set for the
# scene, from WALLS and ROOFS.
_DAY: dict[int, Colour] = {
    SKY: (150, 200, 238),
    HEDGE: (96, 132, 96),
    WALL: (0, 0, 0),
    WALL_LINE: (0, 0, 0),
    ROOF: (0, 0, 0),
    ROOF_LINE: (0, 0, 0),
    TRIM: (246, 246, 240),
    GLASS: (126, 160, 190),
    DOOR: (124, 52, 44),
    KNOB: (224, 190, 90),
    GARAGE: (228, 228, 222),
    GARAGE_LINE: (176, 176, 172),
    CHIMNEY: (150, 92, 76),
    FOOTING: (150, 148, 142),
    PAVING: (198, 196, 188),
    PAVING_LINE: (160, 158, 150),
    WALK: (214, 200, 172),
    WALK_LINE: (170, 156, 130),
    CURB: (176, 176, 172),
    STREET: (84, 86, 92),
    STREET_LINE: (226, 218, 150),
    GRASS: (112, 176, 72),
    GRASS_STRIPE: (102, 166, 66),
    ROUGH: (104, 134, 50),
    ROUGH_DARK: (58, 96, 34),
    ROUGH_LIGHT: (150, 172, 70),
    ROUGH_DRY: (176, 160, 84),
    WEED: (244, 214, 40),
    TRUNK: (110, 80, 54),
    LEAF: (52, 116, 60),
    LEAF_LIGHT: (88, 150, 78),
    SHRUB: (44, 100, 56),
    BIN_A: (36, 92, 60),
    BIN_A_LID: (24, 64, 42),
    BIN_B: (40, 86, 160),
    BIN_B_LID: (26, 58, 116),
    TYRE: (28, 28, 30),
    HUB: (168, 170, 174),
    BAG: (34, 34, 38),
    BAG_SHINE: (96, 96, 104),
    BAG_LIGHT: (230, 230, 224),
    CAR_A: (48, 92, 168),
    CAR_B: (176, 44, 40),
    CAR_C: (234, 234, 230),
    CAR_GLASS: (150, 186, 208),
    LAMP: (250, 236, 150),
    TAIL: (200, 30, 30),
    BUMPER: (70, 72, 78),
    METAL: (150, 154, 160),
    METAL_DARK: (80, 84, 92),
    HULL: (240, 240, 236),
    HULL_STRIPE: (30, 80, 150),
    MOTOR: (40, 42, 48),
    PLATE: (246, 242, 226),
    INK: (22, 22, 28),
    BOARD: (250, 250, 244),
    POST: (64, 56, 50),
    BLUR_RIM: (150, 112, 100),
    BLUR_EDGE: (120, 86, 76),
    BLUR_MID: (92, 64, 58),
    BLUR_DEEP: (64, 44, 40),
    BLUR: (40, 27, 26),
}
# The colours of drawing 2 by day. Where mildew is thin the wall shows
# through it: those two are set for the scene, from the wall's colour.
_DAY_2: dict[int, Colour] = {
    MILDEW: (58, 74, 60),
    MILDEW_LINE: (51, 65, 52),
    MILDEW_THIN: (0, 0, 0),
    MILDEW_THIN_LINE: (0, 0, 0),
    CRACK: (92, 90, 84),
    SPROUT: (64, 150, 44),
    SPROUT_DARK: (30, 96, 34),
    MAIL_BOX: (196, 202, 212),
    MAIL_EDGE: (52, 56, 68),
    MAIL_POST: (238, 232, 214),
    MAIL_POST_SHADE: (168, 158, 138),
    MAIL_FLAG: (214, 44, 40),
}

WALLS: tuple[Colour, ...] = (
    (236, 224, 192),
    (216, 216, 210),
    (188, 206, 222),
    (238, 224, 158),
    (206, 182, 142),
    (214, 172, 160),
)
ROOFS: tuple[Colour, ...] = (
    (72, 72, 80),
    (112, 74, 52),
    (150, 72, 52),
    (70, 96, 102),
)

# At dusk the sky is its own colour and a window is lit; everything else
# is dimmed toward blue. In the dark every colour is this one.
_DUSK_SKY: Colour = (70, 62, 112)
_LIT: Colour = (240, 204, 120)
_NIGHT: Colour = (6, 7, 10)


def _shade(colour: Colour) -> Colour:
    """The colour of a line on a wall or a roof of this colour."""
    red, green, blue = colour
    return (red * 22 // 25, green * 22 // 25, blue * 22 // 25)


def _dim(colour: Colour) -> Colour:
    red, green, blue = colour
    return (red * 11 // 20 + 10, green * 11 // 20 + 12, blue * 3 // 5 + 30)


def _between(first: Colour, second: Colour) -> Colour:
    """The colour half way from one colour to another."""
    return (
        (first[0] + second[0]) // 2,
        (first[1] + second[1]) // 2,
        (first[2] + second[2]) // 2,
    )


def colours(scene: Scene) -> list[Colour]:
    """The palette of a scene's picture: a colour for each number a row of
    it can hold. A picture of drawing 1 has the 62 colours it always had,
    and one of drawing 2 those and its own after them."""
    _, wall, roof = scene.house
    day = dict(_DAY)
    day[WALL] = WALLS[wall]
    day[WALL_LINE] = _shade(WALLS[wall])
    day[ROOF] = ROOFS[roof]
    day[ROOF_LINE] = _shade(ROOFS[roof])
    if scene.drawing != DRAWING:
        day.update(_DAY_2)
        day[MILDEW_THIN] = _between(WALLS[wall], _DAY_2[MILDEW])
        day[MILDEW_THIN_LINE] = _shade(day[MILDEW_THIN])
    palette = [day[number] for number in range(len(day))]
    if scene.light == "dark":
        return [_NIGHT for _ in palette]
    if scene.light == "dusk":
        palette = [_dim(colour) for colour in palette]
        palette[SKY] = _DUSK_SKY
        palette[GLASS] = _LIT
    return palette


# --- Where things stand, for a home with its garage on the right --------------

# The row the walls stand on and the yard begins at: the door's sill.
SILL = 330
# The top of a one-storey wall.
EAVE = 200
# The top of the hedge behind the home.
HEDGE_TOP = 304
# The curb's first row and the street's.
CURB_TOP = 540
STREET_TOP = 552
# The home's left corner, where the garage's wing begins, and its right
# corner.
HOUSE_LEFT = 170
WING_LEFT = 480
HOUSE_RIGHT = 700
# The window of the ground floor, between the home's left corner and its
# door.
WINDOW_LEFT = 186
WINDOW_RIGHT = 276
# The door, and the walk from it to the street.
DOOR_LEFT = 290
DOOR_RIGHT = 336
DOOR_TOP = 240
WALK_LEFT = 293
WALK_RIGHT = 333
# The garage door, the driveway before it, and the paved strip beside the
# garage, which the driveway widens into.
GARAGE_LEFT = 500
GARAGE_RIGHT = 682
GARAGE_TOP = 250
DRIVE_LEFT = 495
DRIVE_RIGHT = 695
PAD_BOTTOM = 380
# The plate beside the door begins here, and grows away from the door
# with its digits. Nothing else is ever drawn over it.
PLATE_LEFT = 348
PLATE_TOP = 244
PLATE_BOTTOM = 284
# A digit of the plate is 28 pixels tall and a letter of a sign 21.
DIGIT_SIZE = 4
LETTER_SIZE = 3
# A sign stands in the yard's near corner, on the side away from the
# garage.
SIGN_LEFT = 14
SIGN_BOTTOM = 512
# The blur's highest row, under the plate.
BLUR_TOP = 292
# How tall the growth of an overgrown lawn stands before the paved strip
# beside the garage, over the strip's near edge. Drawing 1 draws it 20
# tall, and that never changes. Drawing 2 draws none: read without its
# scene, that growth could be taken for growth on the driveway, which is
# weeds in the paving and another condition. At 0 the growth of drawing 2
# stands clear of every paved surface: nothing else of an overgrown lawn
# stands on paving or before it. This is the one thing of the ten earlier
# values that drawing 2 does not draw as drawing 1 does.
STRIP_GROWTH = 20
STRIP_GROWTH_2 = 0
# No streak of mildew reaches this row: twelve rows of clean wall stand
# between the lowest of them and the plate.
MILDEW_BOTTOM = PLATE_TOP - 12
# The mailbox stands on the yard's last row before the curb, between the
# walk and the driveway: the middle of its post, and the row after its
# foot. A mailbox that leans or lies down does so toward the walk. It
# holds the columns 453 to 492 upright, 422 to 476 leaning and 405 to 477
# lying down, and no row above 461. There it is clear of the driveway,
# which begins at 495 and holds every vehicle that stands near the
# street, of the bins and the bags, which stand past the driveway, of the
# car across the walk, which ends at row 400, and of the largest board a
# sign can have, three lines of twenty letters, which ends before column
# 389.
MAILBOX_X = 473
MAILBOX_FOOT = CURB_TOP
# How far a leaning mailbox is off upright, as a sine and a cosine over
# one whole: a little under 32 degrees.
MAILBOX_LEAN = (28, 45, 53)
# A mailbox that lies down lies this many rows up the yard from the row
# it stood on, so that lawn shows between its post and the band at the
# street's edge: at dusk the flat post is nearly that band's colour, and
# against it the post would be taken for a part of the band.
MAILBOX_DOWN_GAP = 8

_INKS = tuple(bytes([colour]) * WIDTH for colour in range(len(_DAY) + len(_DAY_2)))

Rows = list[bytearray]


def _fill(
    rows: Rows, left: int, top: int, right: int, bottom: int, colour: int
) -> None:
    """A rectangle, from `left` to before `right` and from `top` to before
    `bottom`, cut to the picture."""
    left = max(left, 0)
    right = min(right, WIDTH)
    if left >= right:
        return
    ink = _INKS[colour][: right - left]
    for y in range(max(top, 0), min(bottom, HEIGHT)):
        rows[y][left:right] = ink


def _slope(
    rows: Rows,
    top: int,
    bottom: int,
    left: int,
    right: int,
    last_left: int,
    last_right: int,
    colour: int,
) -> None:
    """A shape with a flat top and a flat bottom whose sides are straight:
    from `left` to `right` on its first row, toward `last_left` and
    `last_right` on the row after its last."""
    rise = bottom - top
    for y in range(top, bottom):
        step = y - top
        _fill(
            rows,
            left + (last_left - left) * step // rise,
            y,
            right + (last_right - right) * step // rise,
            y + 1,
            colour,
        )


def _round(
    rows: Rows,
    middle: int,
    centre: int,
    wide: int,
    tall: int,
    colour: int,
    *,
    upper: bool = False,
) -> None:
    """A round shape about the column `middle` and the row `centre`, `wide`
    to each side and `tall` up and down; for `upper` its upper half alone,
    which ends on the row before `centre`."""
    for step in range(-tall, 0 if upper else tall + 1):
        half = wide * isqrt(tall * tall - step * step) // tall
        _fill(
            rows,
            middle - half,
            centre + step,
            middle + half + 1,
            centre + step + 1,
            colour,
        )


def _shape(
    rows: Rows, corners: tuple[tuple[int, int], ...], colour: int, below: int
) -> None:
    """A shape with straight sides and no hollow, by its corners in their
    order around it, each a column and a row of its own. No row from
    `below` on is painted."""
    heights = [y for _, y in corners]
    for y in range(min(heights), min(max(heights) + 1, below)):
        left = WIDTH
        right = -1
        for place, (x0, y0) in enumerate(corners):
            x1, y1 = corners[place - 1]
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            if not y0 <= y <= y1:
                continue
            if y0 == y1:
                left = min(left, x0, x1)
                right = max(right, x0, x1)
                continue
            rise = y1 - y0
            # The side's column on this row, to the nearest.
            x = x0 + ((x1 - x0) * (y - y0) * 2 + rise) // (2 * rise)
            left = min(left, x)
            right = max(right, x)
        _fill(rows, left, y, right + 1, y + 1, colour)


# --- The letters ---------------------------------------------------------------

# Each capital letter and digit on five columns and seven rows. A zero has
# a stroke through it, so that it is not read as the letter O.
_FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": (".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": ("..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}
# A letter's rows, each as the stretches of columns that are inked.
_GLYPHS = {
    letter: tuple(
        tuple(found.span() for found in re.finditer("#+", row)) for row in shape
    )
    for letter, shape in _FONT.items()
}
# A letter and the gap after it, in columns.
_PITCH = 6


def glyph(letter: str) -> tuple[tuple[tuple[int, int], ...], ...]:
    """A letter's seven rows, each as the stretches of columns that are
    inked."""
    return _GLYPHS[letter]


def write(rows: Rows, left: int, top: int, text: str, size: int, colour: int) -> None:
    """Capital letters, digits and spaces from `left` and `top`, each
    column and each row of a letter `size` pixels."""
    for place, letter in enumerate(text):
        origin = left + place * _PITCH * size
        for line, strokes in enumerate(_GLYPHS[letter]):
            for first, last in strokes:
                _fill(
                    rows,
                    origin + first * size,
                    top + line * size,
                    origin + last * size,
                    top + (line + 1) * size,
                    colour,
                )


def sign_lines(sign: str) -> tuple[str, ...]:
    """A sign's words on its lines, three at most. The lines are as short
    as they can be: no longer than the longest word, or than 20 letters
    for a longer word, which is cut, unless three lines then do not hold
    the words."""
    words = sign.split(" ")
    longest = max(len(word) for word in words)
    for width in range(min(longest, SIGN_LINE), SIGN_CHARACTERS + 1):
        lines = _wrapped(words, width)
        if len(lines) <= SIGN_LINES:
            return lines
    raise AssertionError("a sign fits on one line of its own length")


def _wrapped(words: list[str], width: int) -> tuple[str, ...]:
    lines: list[str] = []
    line = ""
    for word in words:
        while len(word) > width:
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:width])
            word = word[width:]
        if not line:
            line = word
        elif len(line) + 1 + len(word) <= width:
            line = f"{line} {word}"
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return tuple(lines)


# --- What is uneven ------------------------------------------------------------


def _marks(count: int) -> tuple[int, ...]:
    """A fixed row of numbers that look uneven, the same in every process."""
    marks = []
    state = 20261130
    for _ in range(count):
        state = (state * 1103515245 + 12345) % 2147483648
        marks.append(state >> 8)
    return tuple(marks)


_MARKS = _marks(2048)
_ROUGH = (ROUGH_DARK, ROUGH_LIGHT, ROUGH_DARK, ROUGH_DRY, ROUGH_LIGHT)


# --- The ground ----------------------------------------------------------------


def _ground(scene: Scene) -> Rows:
    """The sky, the hedge behind the home, the yard, the curb and the
    street, with the driveway, the strip beside the garage and the walk."""
    rows = [bytearray(_INKS[SKY]) for _ in range(HEDGE_TOP)]
    rows += [bytearray(_INKS[HEDGE]) for _ in range(HEDGE_TOP, SILL)]
    if scene.lawn == "kept":
        # Short even grass, in the bands a mower leaves.
        for y in range(SILL, CURB_TOP):
            band = GRASS if (y - SILL) // 15 % 2 == 0 else GRASS_STRIPE
            rows.append(bytearray(_INKS[band]))
    else:
        rows += [bytearray(_INKS[ROUGH]) for _ in range(SILL, CURB_TOP)]
        _tufts(rows)
    rows += [bytearray(_INKS[CURB]) for _ in range(CURB_TOP, STREET_TOP)]
    rows += [bytearray(_INKS[STREET]) for _ in range(STREET_TOP, HEIGHT)]
    _fill(rows, 0, CURB_TOP, WIDTH, CURB_TOP + 1, PAVING_LINE)
    for left in range(40, WIDTH, 160):
        _fill(rows, left, 582, left + 70, 586, STREET_LINE)
    # The driveway runs through the curb to the street.
    _fill(rows, DRIVE_LEFT, SILL, DRIVE_RIGHT, STREET_TOP, PAVING)
    _fill(rows, DRIVE_RIGHT, SILL, WIDTH, PAD_BOTTOM, PAVING)
    for y in (400, 470):
        _fill(rows, DRIVE_LEFT, y, DRIVE_RIGHT, y + 1, PAVING_LINE)
    _fill(rows, WALK_LEFT, SILL, WALK_RIGHT, CURB_TOP, WALK)
    for y in range(SILL + 29, CURB_TOP, 30):
        _fill(rows, WALK_LEFT, y, WALK_RIGHT, y + 1, WALK_LINE)
    return rows


def _tufts(rows: Rows) -> None:
    """Strokes of grass and weeds over the whole yard, uneven in their
    place, their height and their colour."""
    count = 0
    for top in range(SILL + 4, CURB_TOP - 8, 14):
        for left in range(2, WIDTH - 6, 11):
            mark = _MARKS[count % len(_MARKS)]
            count += 1
            x = left + mark % 6
            y = top + (mark >> 3) % 9
            height = 7 + (mark >> 7) % 13
            width = 2 + (mark >> 14) % 2
            colour = _ROUGH[(mark >> 11) % len(_ROUGH)]
            _fill(rows, x, y, x + width, min(y + height, CURB_TOP), colour)
            if (mark >> 16) % 9 == 0:
                # A weed's head.
                _fill(rows, x - 1, y - 3, x + width + 1, y + 1, WEED)


def _blades(
    rows: Rows, left: int, right: int, foot: int, tallest: int, first: int
) -> None:
    """Grass and weeds that stand up from the yard's far edge, side by
    side from `left` to `right`, the tallest `tallest` above `foot`."""
    x = left
    count = first
    while x < right:
        mark = _MARKS[count % len(_MARKS)]
        count += 1
        width = min(2 + mark % 3, right - x)
        height = tallest * (4 + (mark >> 4) % 13) // 16
        colour = _ROUGH[(mark >> 9) % len(_ROUGH)]
        _fill(rows, x, foot - height, x + width, foot, colour)
        if (mark >> 13) % 7 == 0:
            # A weed's head, a little wider than its stalk, and no wider
            # than the stretch the blades stand on.
            _fill(
                rows,
                max(x - 1, left),
                foot - height - 3,
                min(x + width + 1, right),
                foot - height + 1,
                WEED,
            )
        x += width


def _overgrowth(rows: Rows, before_strip: int) -> None:
    """The grass and weeds of a yard nobody has kept, taller than the
    door's sill across the whole yard: before the walls on both sides of
    the door, and before the strip beside the garage, where they are
    shorter, `before_strip` at their tallest, so that what stands on the
    strip is seen whole; at 0 none stands before the strip. None stands
    before the door or the garage door, and none reaches the plate."""
    _blades(rows, 0, DOOR_LEFT - 3, SILL, 40, 0)
    _blades(rows, DOOR_RIGHT + 3, DRIVE_LEFT, SILL, 40, 700)
    if before_strip:
        _blades(rows, DRIVE_RIGHT, WIDTH, PAD_BOTTOM, before_strip, 900)


# --- Weeds in the paving (drawing 2) -------------------------------------------

# Where a weed grows through the paving, for a home with its garage on the
# right: the column of its middle, the row of the crack it grows out of,
# how tall it stands, and how far the crack runs to each side of it. Six
# stand in the joints of the walk, the first three above the tallest board
# a sign can have. Nine stand on the driveway. The first stands where a
# car is parked, and the car hides it whole. The next two stand before the
# garage door, over the back and the front of such a car, and the two
# after them in the driveway's first joint, beside its back wheel and
# between its wheels, under its body's edge. Two stand in the second
# joint, between the places of the trailer and the boat, and two in a
# crack before the street, past the boat. So a car hides one of the nine,
# no other vehicle hides any, and no sign reaches the driveway.
WALK_WEEDS = (
    (308, 359, 22, 12),
    (317, 389, 24, 13),
    (310, 419, 20, 12),
    (306, 449, 23, 11),
    (318, 479, 19, 12),
    (309, 509, 22, 12),
)
DRIVE_WEEDS = (
    (592, 366, 22, 24),
    (520, 358, 20, 16),
    (668, 357, 18, 15),
    (517, 400, 16, 14),
    (596, 400, 17, 20),
    (548, 470, 21, 22),
    (655, 470, 18, 16),
    (532, 548, 17, 20),
    (630, 548, 16, 24),
)


def _weed(rows: Rows, middle: int, foot: int, tall: int, crack: int) -> None:
    """A weed in the paving: a dark crack that steps once on its way, and
    seven blades that fan out of one place of it, light and dark by
    turns, the middle one `tall` above the row `foot`."""
    step = middle + 3
    _fill(rows, middle - crack, foot - 1, step, foot + 1, CRACK)
    _fill(rows, step - 2, foot, middle + crack, foot + 2, CRACK)
    reach = tall // 2
    blades = (
        (-reach, tall * 9 // 20, -4, SPROUT_DARK),
        (reach, tall // 2, 4, SPROUT_DARK),
        (-reach * 2 // 3, tall * 7 // 10, -3, SPROUT),
        (reach * 3 // 4, tall * 3 // 5, 3, SPROUT),
        (-reach // 4, tall * 9 // 10, -1, SPROUT_DARK),
        (reach * 2 // 5, tall * 4 // 5, 1, SPROUT_DARK),
        (0, tall, 0, SPROUT),
    )
    for lean, height, root, colour in blades:
        _slope(
            rows,
            foot - height,
            foot,
            middle + lean,
            middle + lean + 2,
            middle + root - 2,
            middle + root + 2,
            colour,
        )


def _weeds(rows: Rows) -> None:
    """Green growth through the walk and through the driveway, each weed
    out of a joint or a crack of the paving. None stands on the lawn."""
    for middle, foot, tall, crack in WALK_WEEDS + DRIVE_WEEDS:
        _weed(rows, middle, foot, tall, crack)


# --- The home ------------------------------------------------------------------


def _wall(rows: Rows, left: int, top: int, right: int) -> None:
    for y in range(top, SILL):
        _fill(rows, left, y, right, y + 1, WALL_LINE if y % 10 == 0 else WALL)


def _roof(
    rows: Rows,
    top: int,
    bottom: int,
    left: int,
    right: int,
    last_left: int,
    last_right: int,
) -> None:
    """A roof's face, with a line for every course of its covering and a
    white board along its lower edge."""
    rise = bottom - top
    for y in range(top, bottom):
        step = y - top
        colour = ROOF_LINE if step % 9 == 8 else ROOF
        if y >= bottom - 3:
            colour = TRIM
        _fill(
            rows,
            left + (last_left - left) * step // rise,
            y,
            right + (last_right - right) * step // rise,
            y + 1,
            colour,
        )


def _gable(rows: Rows, apex: int, base: int) -> None:
    """A roof whose end faces the street, over the home's main part: the
    roof's edge, and the wall under it up to the ridge."""
    middle = (HOUSE_LEFT + WING_LEFT) // 2
    _roof(rows, apex, base, middle, middle, HOUSE_LEFT - 16, WING_LEFT + 16)
    rise = base - apex - 22
    for y in range(apex + 22, base):
        step = y - apex - 22
        _fill(
            rows,
            middle + (HOUSE_LEFT - middle) * step // rise,
            y,
            middle + (WING_LEFT - middle) * step // rise,
            y + 1,
            WALL_LINE if y % 10 == 0 else WALL,
        )
    _fill(rows, middle - 10, apex + 52, middle + 10, apex + 68, ROOF_LINE)


def _window(rows: Rows, left: int, top: int, right: int, bottom: int) -> None:
    _fill(rows, left - 3, top - 3, right + 3, bottom + 3, TRIM)
    _fill(rows, left, top, right, bottom, GLASS)
    middle = (left + right) // 2
    _fill(rows, middle - 1, top, middle + 2, bottom, TRIM)
    centre = (top + bottom) // 2
    _fill(rows, left, centre - 1, right, centre + 1, TRIM)


def _house(rows: Rows, shape: int) -> None:
    """The home's front: its walls, its roof, its windows, its door and
    its garage door. The shapes 0 and 1 have one storey and the shapes 2
    and 3 two; 0 and 2 have a roof whose long side faces the street, 1 and
    3 a gable."""
    top = (EAVE, EAVE, 84, 104)[shape]
    middle = (HOUSE_LEFT + WING_LEFT) // 2
    if shape == 0:
        _fill(rows, HOUSE_LEFT + 82, 98, HOUSE_LEFT + 106, 150, CHIMNEY)
    _wall(rows, HOUSE_LEFT, top, WING_LEFT)
    _wall(rows, WING_LEFT, EAVE, HOUSE_RIGHT)
    _fill(rows, HOUSE_LEFT, SILL - 5, HOUSE_RIGHT, SILL, FOOTING)
    if shape == 0:
        _roof(
            rows,
            128,
            EAVE,
            HOUSE_LEFT + 26,
            HOUSE_RIGHT - 26,
            HOUSE_LEFT - 14,
            HOUSE_RIGHT + 14,
        )
    else:
        _roof(rows, 152, EAVE, WING_LEFT, HOUSE_RIGHT - 16, WING_LEFT, HOUSE_RIGHT + 14)
        if shape == 1:
            _gable(rows, 88, top)
        elif shape == 2:
            _roof(
                rows,
                36,
                top,
                HOUSE_LEFT + 36,
                WING_LEFT - 36,
                HOUSE_LEFT - 14,
                WING_LEFT + 14,
            )
        else:
            _gable(rows, 26, top)
    _window(rows, WINDOW_LEFT, 235, WINDOW_RIGHT, 295)
    if shape == 2:
        _window(rows, HOUSE_LEFT + 20, 112, HOUSE_LEFT + 90, 166)
        _window(rows, WING_LEFT - 90, 112, WING_LEFT - 20, 166)
    elif shape == 3:
        _window(rows, middle - 40, 128, middle + 40, 182)
    # The door, with a pane and a knob.
    _fill(rows, DOOR_LEFT - 3, DOOR_TOP - 3, DOOR_RIGHT + 3, SILL, TRIM)
    _fill(rows, DOOR_LEFT, DOOR_TOP, DOOR_RIGHT, SILL, DOOR)
    _fill(rows, DOOR_LEFT + 11, 250, DOOR_RIGHT - 11, 268, GLASS)
    _fill(rows, DOOR_RIGHT - 10, 286, DOOR_RIGHT - 5, 291, KNOB)
    # The garage door, in four courses and three panels.
    _fill(rows, GARAGE_LEFT - 3, GARAGE_TOP - 3, GARAGE_RIGHT + 3, SILL, TRIM)
    _fill(rows, GARAGE_LEFT, GARAGE_TOP, GARAGE_RIGHT, SILL, GARAGE)
    for y in (270, 290, 310):
        _fill(rows, GARAGE_LEFT, y, GARAGE_RIGHT, y + 2, GARAGE_LINE)
    for panel in (1, 2):
        x = GARAGE_LEFT + (GARAGE_RIGHT - GARAGE_LEFT) * panel // 3
        _fill(rows, x, GARAGE_TOP, x + 1, SILL, GARAGE_LINE)


# --- Mildew on the walls (drawing 2) -------------------------------------------

# The wall's two numbers, and the stain's over them: where mildew is thick
# and where it is thin. A stretch of a row is stained by these alone, so
# that nothing but bare wall ever takes the stain.
_BARE = bytes([WALL, WALL_LINE])
_THICK = bytes.maketrans(_BARE, bytes([MILDEW, MILDEW_LINE]))
_THIN = bytes.maketrans(_BARE, bytes([MILDEW_THIN, MILDEW_THIN_LINE]))


def _streak(
    rows: Rows, left: int, wide: int, thick: int, thin: int, first: int
) -> None:
    """One streak of mildew down the wall: from the first row at or after
    `first` where the wall stands under the roof in one of its columns,
    `thick` rows of thick stain, and under them `thin` rows of thin stain,
    where it fades. The thin stain is narrower under a thick one. The
    streak ends before anything that is not bare wall, a window or a door,
    and before MILDEW_BOTTOM."""
    right = left + wide
    top = first
    while top < MILDEW_BOTTOM:
        stretch = rows[top][left:right]
        if WALL in stretch or WALL_LINE in stretch:
            break
        top += 1
    inset = 1 if thick and wide > 4 else 0
    on_wall = False
    for y in range(top, min(top + thick + thin, MILDEW_BOTTOM)):
        fades = y >= top + thick
        start = left + inset if fades else left
        end = right - inset if fades else right
        stretch = rows[y][start:end]
        if stretch.strip(_BARE):
            # Not bare wall alone: the roof's edge above a gable's wall,
            # which the streak comes out from under, or what ends it.
            if on_wall:
                break
        else:
            on_wall = True
        rows[y][start:end] = stretch.translate(_THIN if fades else _THICK)


def _mildew(rows: Rows, shape: int) -> None:
    """Mildew on the walls, across the whole front: stains that run down
    from under the roof, under the eave and under a gable's edge. They
    stand side by side in patches, with clean wall between two patches. A
    stain is thin and short, or a dark streak with a thin end under it;
    the streaks are uneven in their width and their length, and longer on
    the tall wall of a home of two storeys. None is on a window, a door
    or the garage door, and none reaches the plate."""
    main_top = (EAVE, 110, 84, 48)[shape]
    x = HOUSE_LEFT + 2
    count = 1200
    side_by_side = 6
    while x < HOUSE_RIGHT - 2:
        mark = _MARKS[count % len(_MARKS)]
        count += 1
        if side_by_side == 0:
            # A stretch of clean wall, and how many stains stand side by
            # side after it.
            x += 8 + (mark >> 3) % 28
            side_by_side = 4 + (mark >> 9) % 7
            continue
        side_by_side -= 1
        wide = min(3 + mark % 7, HOUSE_RIGHT - 2 - x)
        tall_wall = shape >= 2 and x < WING_LEFT
        thick = 0
        if (mark >> 8) % 8 < 4:
            thick = 6 + (mark >> 11) % (45 if tall_wall else 26)
        thin = 4 + (mark >> 4) % 9
        _streak(rows, x, wide, thick, thin, main_top if x < WING_LEFT else EAVE)
        x += wide


def _garden(rows: Rows, garden: int) -> None:
    """A tree at the side away from the garage and shrubs under the
    window. They stand clear of the plate, the door, the driveway and
    every place a container, a vehicle or a sign is drawn."""
    if garden == 0:
        _fill(rows, 62, 236, 76, SILL, TRUNK)
        _round(rows, 69, 205, 52, 52, LEAF)
        _round(rows, 56, 190, 22, 22, LEAF_LIGHT)
        _round(rows, WINDOW_LEFT + 26, SILL, 22, 22, SHRUB, upper=True)
        _round(rows, WINDOW_LEFT + 66, SILL, 18, 18, SHRUB, upper=True)
    elif garden == 1:
        _fill(rows, 64, 296, 74, SILL, TRUNK)
        _slope(rows, 128, 212, 69, 70, 35, 104, LEAF)
        _slope(rows, 172, 258, 69, 70, 25, 114, LEAF)
        _slope(rows, 218, 304, 69, 70, 15, 124, LEAF)
        _fill(rows, WINDOW_LEFT - 4, 310, WINDOW_RIGHT + 4, SILL, SHRUB)
        _fill(rows, WINDOW_LEFT - 4, 308, WINDOW_RIGHT + 4, 311, LEAF_LIGHT)
    elif garden == 2:
        _fill(rows, 107, 268, 117, SILL, TRUNK)
        _round(rows, 112, 250, 30, 30, LEAF_LIGHT)
        _round(rows, 119, 257, 15, 15, LEAF)
        for middle in (WINDOW_LEFT + 18, WINDOW_LEFT + 46, WINDOW_LEFT + 74):
            _round(rows, middle, SILL, 15, 15, SHRUB, upper=True)
    else:
        _fill(rows, 30, 240, 42, SILL, TRUNK)
        _round(rows, 36, 212, 34, 46, LEAF)
        _fill(rows, 104, 262, 114, SILL, TRUNK)
        _round(rows, 109, 244, 28, 28, LEAF)
        _round(rows, 100, 236, 11, 11, LEAF_LIGHT)
        _round(rows, WINDOW_LEFT + 44, SILL, 42, 20, SHRUB, upper=True)


# --- What a finding can rest on ------------------------------------------------


def _bin(rows: Rows, left: int, foot: int, body: int, lid: int) -> None:
    """A wheeled bin, 42 wide and 66 tall, standing on the row `foot`:
    its lid with a handle, its body, narrower at its foot, and a wheel."""
    top = foot - 66
    _fill(rows, left + 35, top - 3, left + 47, top + 1, lid)
    _fill(rows, left, top, left + 42, top + 8, lid)
    _slope(rows, top + 8, foot - 4, left + 2, left + 40, left + 6, left + 36, body)
    _fill(rows, left + 15, top + 18, left + 27, top + 22, lid)
    _round(rows, left + 11, foot - 7, 7, 7, TYRE)
    _round(rows, left + 11, foot - 7, 2, 2, HUB)


def _bag(rows: Rows, middle: int, centre: int, colour: int, shine: int) -> None:
    """A full bag, tied at its top."""
    _round(rows, middle, centre, 20, 15, colour)
    _fill(rows, middle - 2, centre - 19, middle + 2, centre - 13, colour)
    _fill(rows, middle - 5, centre - 23, middle + 5, centre - 19, colour)
    _round(rows, middle - 7, centre - 6, 6, 3, shine)


def _containers(rows: Rows, containers: str) -> None:
    """Two wheeled bins at the street's edge, or beside the garage; or
    bags heaped beside the garage. All of them stand on the garage's
    side of the driveway."""
    if containers == "at_curb":
        _bin(rows, HOUSE_RIGHT + 4, STREET_TOP + 2, BIN_A, BIN_A_LID)
        _bin(rows, HOUSE_RIGHT + 52, STREET_TOP + 2, BIN_B, BIN_B_LID)
    elif containers == "beside_garage":
        _bin(rows, HOUSE_RIGHT + 2, 356, BIN_A, BIN_A_LID)
        _bin(rows, HOUSE_RIGHT + 50, 356, BIN_B, BIN_B_LID)
    elif containers == "bags":
        _bag(rows, HOUSE_RIGHT + 31, 322, BAG, BAG_SHINE)
        _bag(rows, HOUSE_RIGHT + 68, 323, BAG, BAG_SHINE)
        _bag(rows, HOUSE_RIGHT + 21, 341, BAG, BAG_SHINE)
        _bag(rows, HOUSE_RIGHT + 51, 343, BAG_LIGHT, HUB)
        _bag(rows, HOUSE_RIGHT + 79, 341, BAG, BAG_SHINE)


def _wheel(rows: Rows, middle: int, centre: int, size: int) -> None:
    _round(rows, middle, centre, size, size, TYRE)
    _round(rows, middle, centre, size * 2 // 5, size * 2 // 5, HUB)


def _car(rows: Rows, left: int, top: int, body: int) -> None:
    """A car from its side, 170 long and 56 tall, its front to the right."""
    _slope(rows, top, top + 22, left + 52, left + 114, left + 34, left + 134, body)
    _slope(
        rows, top + 4, top + 20, left + 54, left + 112, left + 41, left + 127, CAR_GLASS
    )
    _fill(rows, left + 82, top + 4, left + 86, top + 22, body)
    _fill(rows, left, top + 22, left + 170, top + 44, body)
    _fill(rows, left + 84, top + 24, left + 85, top + 42, BUMPER)
    _fill(rows, left + 163, top + 25, left + 170, top + 32, LAMP)
    _fill(rows, left, top + 25, left + 5, top + 32, TAIL)
    _fill(rows, left - 2, top + 35, left + 8, top + 42, BUMPER)
    _fill(rows, left + 162, top + 35, left + 172, top + 42, BUMPER)
    _wheel(rows, left + 36, top + 44, 12)
    _wheel(rows, left + 134, top + 44, 12)


def _trailer(rows: Rows, left: int, top: int) -> None:
    """An empty trailer from its side, 166 long and 50 tall: an open box
    of rails on one axle, its tongue to the left on a stand, and its gate
    standing up at the back."""
    _fill(rows, left, top + 26, left + 40, top + 30, METAL_DARK)
    _fill(rows, left, top + 22, left + 7, top + 34, METAL_DARK)
    _fill(rows, left + 16, top + 30, left + 19, top + 46, METAL_DARK)
    _fill(rows, left + 12, top + 46, left + 23, top + 49, METAL_DARK)
    _fill(rows, left + 36, top + 8, left + 158, top + 32, METAL_DARK)
    _fill(rows, left + 39, top + 11, left + 155, top + 29, METAL)
    for post in range(left + 62, left + 150, 24):
        _fill(rows, post, top + 11, post + 2, top + 29, METAL_DARK)
    _fill(rows, left + 39, top + 19, left + 155, top + 21, METAL_DARK)
    _fill(rows, left + 158, top, left + 166, top + 32, METAL_DARK)
    _fill(rows, left + 160, top + 3, left + 164, top + 29, METAL)
    _fill(rows, left + 151, top + 12, left + 155, top + 18, TAIL)
    _fill(rows, left + 88, top + 23, left + 120, top + 27, METAL_DARK)
    _wheel(rows, left + 104, top + 38, 11)


def _boat(rows: Rows, left: int, top: int) -> None:
    """A boat on its trailer from its side, 182 long: the bow to the
    right, over the trailer's tongue, and the motor at the stern."""
    _fill(rows, left + 14, top + 50, left + 182, top + 54, METAL_DARK)
    _fill(rows, left + 175, top + 46, left + 182, top + 58, METAL_DARK)
    _fill(rows, left + 160, top + 54, left + 163, top + 67, METAL_DARK)
    _fill(rows, left + 156, top + 67, left + 167, top + 70, METAL_DARK)
    _wheel(rows, left + 62, top + 58, 11)
    for y in range(top + 22, top + 50):
        bow = left + 176 - 44 * (y - top - 22) // 28
        stripe = top + 28 <= y < top + 33
        _fill(rows, left + 12, y, bow, y + 1, HULL_STRIPE if stripe else HULL)
    _slope(
        rows, top + 8, top + 22, left + 98, left + 106, left + 84, left + 116, CAR_GLASS
    )
    _fill(rows, left + 84, top + 20, left + 120, top + 22, METAL_DARK)
    _fill(rows, left, top + 10, left + 12, top + 34, MOTOR)
    _fill(rows, left + 4, top + 34, left + 8, top + 50, MOTOR)
    _fill(rows, left + 1, top + 47, left + 11, top + 51, MOTOR)


def _vehicles(rows: Rows, vehicles: tuple[str, ...]) -> None:
    """Each vehicle where its name says. The three of the driveway stand
    one before the other: the car by the garage, then the trailer, then
    the boat by the street. Of the two cars of the yard one stands on the
    grass between the home's corner and the walk, and the other across
    the walk, before the door. None hides another."""
    if "car_on_driveway" in vehicles:
        _car(rows, DRIVE_LEFT + 15, 338, CAR_A)
    if "trailer" in vehicles:
        _trailer(rows, DRIVE_LEFT + 17, 398)
    if "boat" in vehicles:
        _boat(rows, DRIVE_LEFT + 9, 460)
    if "car_on_lawn" in vehicles:
        _car(rows, 24, 360, CAR_B)
    if "car_across_walk" in vehicles:
        _car(rows, (WALK_LEFT + WALK_RIGHT) // 2 - 85, 344, CAR_C)


# --- The mailbox (drawing 2) ---------------------------------------------------

# A mailbox as it stands upright, in parts: a colour, and the part's
# corners, each a column from the middle of the post and a row above the
# ground. First the post, 50 tall and 9 wide with an edge on each side,
# and the arm the box rests on.
_Parts = tuple[tuple[int, tuple[tuple[int, int], ...]], ...]
_MAILBOX_POST: _Parts = (
    (MAIL_POST_SHADE, ((-4, 0), (4, 0), (4, 49), (-4, 49))),
    (MAIL_POST, ((-3, 0), (3, 0), (3, 49), (-3, 49))),
    (MAIL_EDGE, ((-9, 46), (9, 46), (9, 49), (-9, 49))),
)
# Then the box, 40 by 22 with a rounded top, its edge and its face; the
# line of its door; and the flag on its staff, raised over the box.
_MAILBOX_BOX: _Parts = (
    (
        MAIL_EDGE,
        (
            (-20, 50),
            (19, 50),
            (19, 64),
            (17, 68),
            (13, 71),
            (-14, 71),
            (-18, 68),
            (-20, 64),
        ),
    ),
    (
        MAIL_BOX,
        (
            (-18, 52),
            (17, 52),
            (17, 63),
            (15, 67),
            (12, 69),
            (-13, 69),
            (-16, 67),
            (-18, 63),
        ),
    ),
    (MAIL_EDGE, ((12, 52), (13, 52), (13, 68), (12, 68))),
    (MAIL_FLAG, ((2, 58), (4, 58), (4, 78), (2, 78))),
    (MAIL_FLAG, ((5, 70), (13, 70), (13, 78), (5, 78))),
)
# How far the post reaches to each side of its middle, how far the box
# does, and the first row of the box above the ground.
_POST_HALF = 4
_BOX_HALF = 20
_BOX_FOOT = 50
# How far the box of a mailbox that lies down is tipped, as a sine and a
# cosine over one whole: a little under 23 degrees.
_BOX_TIP = (5, 12, 13)


def _turned(across: int, up: int, by: tuple[int, int, int]) -> tuple[int, int]:
    """A place turned about the place it is measured from, toward the
    walk, by a sine and a cosine over one whole, to the nearest pixel."""
    sine, cosine, whole = by
    return (
        (2 * (across * cosine - up * sine) + whole) // (2 * whole),
        (2 * (across * sine + up * cosine) + whole) // (2 * whole),
    )


def _mailbox(rows: Rows, mailbox: str) -> None:
    """A box on a post at the street's edge. `upright`: the post stands
    straight. `leaning`: post and box are turned about the post's foot,
    toward the walk, by MAILBOX_LEAN. `down`: the post lies flat on the
    ground, its top toward the walk, and the box lies at its top, tipped:
    its far end on the ground and its middle on the post's end. What lies
    down lies MAILBOX_DOWN_GAP rows up the yard from the row the post
    stood on. Nothing is painted under the row it stands or lies on."""
    ground = MAILBOX_FOOT - (MAILBOX_DOWN_GAP if mailbox == "down" else 0)
    for colour, corners in _MAILBOX_POST + _MAILBOX_BOX:
        placed = []
        for across, up in corners:
            if mailbox == "leaning":
                across, up = _turned(across, up, MAILBOX_LEAN)
            elif mailbox == "down" and up < _BOX_FOOT:
                across, up = _POST_HALF - up, across + _POST_HALF
            elif mailbox == "down":
                # From the box's own corner, which rests on the ground
                # this far before the post's top.
                across, up = _turned(across + _BOX_HALF, up - _BOX_FOOT, _BOX_TIP)
                across -= _BOX_FOOT + _BOX_HALF - _POST_HALF - 3
            placed.append((MAILBOX_X + across, ground - 1 - up))
        _shape(rows, tuple(placed), colour, ground)


def _blur(rows: Rows) -> None:
    """A dark blur over the lower part of the picture, as a finger over
    the lens leaves. It hides the yard, the driveway and the street's edge,
    and ends under the plate."""
    bands = (BLUR_RIM, BLUR_EDGE, BLUR_MID, BLUR_DEEP, BLUR)
    for band, colour in enumerate(bands):
        depth = band * 8
        for y in range(BLUR_TOP + depth, HEIGHT):
            half = isqrt(6400 * (y - BLUR_TOP - depth + 1) - 1)
            _fill(rows, WIDTH // 2 - half, y, WIDTH // 2 + half + 1, y + 1, colour)


# --- A picture's rows ----------------------------------------------------------


def canvas(scene: Scene) -> list[bytes]:
    """The rows of a scene's picture, from the top: 600 rows of 800
    palette numbers."""
    check(scene)
    shape = scene.house[0]
    rows = _ground(scene)
    if scene.paving == "weeds":
        _weeds(rows)
    _house(rows, shape)
    if scene.siding == "mildew":
        _mildew(rows, shape)
    _garden(rows, scene.garden)
    if scene.lawn == "overgrown":
        _overgrowth(rows, STRIP_GROWTH if scene.drawing == DRAWING else STRIP_GROWTH_2)
    _containers(rows, scene.containers)
    _vehicles(rows, scene.vehicles)
    if scene.mailbox != "none":
        _mailbox(rows, scene.mailbox)
    # The plate and the sign's board are drawn empty, and written on once
    # the picture is turned.
    digits = len(scene.number)
    plate_left = PLATE_LEFT
    plate_wide = digits * _PITCH * DIGIT_SIZE + 8
    if digits:
        _fill(rows, plate_left, PLATE_TOP, plate_left + plate_wide, PLATE_BOTTOM, INK)
        _fill(
            rows,
            plate_left + 2,
            PLATE_TOP + 2,
            plate_left + plate_wide - 2,
            PLATE_BOTTOM - 2,
            PLATE,
        )
    lines = sign_lines(scene.sign) if scene.sign else ()
    pitch = _PITCH * LETTER_SIZE
    board_wide = max((len(line) for line in lines), default=0) * pitch + 15
    board_tall = len(lines) * 27 + 10
    board_left = SIGN_LEFT
    board_top = SIGN_BOTTOM - board_tall
    if lines:
        _fill(
            rows, board_left + 10, SIGN_BOTTOM, board_left + 14, SIGN_BOTTOM + 22, POST
        )
        _fill(
            rows,
            board_left + board_wide - 14,
            SIGN_BOTTOM,
            board_left + board_wide - 10,
            SIGN_BOTTOM + 22,
            POST,
        )
        _fill(rows, board_left, board_top, board_left + board_wide, SIGN_BOTTOM, POST)
        _fill(
            rows,
            board_left + 2,
            board_top + 2,
            board_left + board_wide - 2,
            SIGN_BOTTOM - 2,
            BOARD,
        )
    if shape % 2 == 1:
        rows = [row[::-1] for row in rows]
        plate_left = WIDTH - plate_left - plate_wide
        board_left = WIDTH - board_left - board_wide
    if digits:
        write(rows, plate_left + 6, PLATE_TOP + 6, scene.number, DIGIT_SIZE, INK)
    for place, line in enumerate(lines):
        indent = (board_wide - (len(line) * pitch - LETTER_SIZE)) // 2
        write(
            rows,
            board_left + indent,
            board_top + 8 + place * 27,
            line,
            LETTER_SIZE,
            INK,
        )
    if scene.covered:
        _blur(rows)
    return [bytes(row) for row in rows]


# --- The file ------------------------------------------------------------------

_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# The lengths and the distances of the DEFLATE format: where each code's
# values begin, and how many more bits say which of them is meant.
_LENGTH_STARTS = (
    3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
    35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258,
)  # fmt: skip
_LENGTH_MORE = (
    0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
    3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0,
)  # fmt: skip
_DISTANCE_STARTS = (
    1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385,
    513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577,
)  # fmt: skip
_DISTANCE_MORE = (
    0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7,
    8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13,
)  # fmt: skip
# The longest copy one code holds, the shortest, and how far back a copy
# can reach.
_LONGEST = 258
_SHORTEST = 3
_WINDOW = 32768


def _symbol(symbol: int) -> str:
    """The fixed code of a byte, of the end of the stream (256) or of a
    length's code (257 on), as the bits of the stream in their order."""
    if symbol < 144:
        return format(0b00110000 + symbol, "08b")
    if symbol < 256:
        return format(0b110010000 + symbol - 144, "09b")
    if symbol < 280:
        return format(symbol - 256, "07b")
    return format(0b11000000 + symbol - 280, "08b")


def _more(value: int, count: int) -> str:
    """The `count` bits after a code that say which of its values is
    meant, the lowest first."""
    return format(value, f"0{count}b")[::-1] if count else ""


def _code(value: int, starts: tuple[int, ...]) -> int:
    """The last code whose values begin at or before `value`."""
    return max(code for code, start in enumerate(starts) if start <= value)


def _length_bits(length: int) -> str:
    code = _code(length, _LENGTH_STARTS)
    return _symbol(257 + code) + _more(
        length - _LENGTH_STARTS[code], _LENGTH_MORE[code]
    )


def _distance_bits(distance: int) -> str:
    code = _code(distance, _DISTANCE_STARTS)
    return format(code, "05b") + _more(
        distance - _DISTANCE_STARTS[code], _DISTANCE_MORE[code]
    )


_BYTES = tuple(_symbol(byte) for byte in range(256))
_LENGTHS = {length: _length_bits(length) for length in range(_SHORTEST, _LONGEST + 1)}
# The bits of every copy asked for so far, by its length and its distance.
_COPIES: dict[tuple[int, int], str] = {}


def _copy(length: int, distance: int) -> str:
    """The bits that say: the next `length` bytes, three at least, are
    each the byte `distance` before it."""
    bits = _COPIES.get((length, distance))
    if bits is None:
        back = _distance_bits(distance)
        parts = []
        left = length
        while left:
            if left <= _LONGEST:
                take = left
            elif left - _LONGEST >= _SHORTEST:
                take = _LONGEST
            else:
                take = left - _SHORTEST
            parts.append(_LENGTHS[take] + back)
            left -= take
        bits = _COPIES[(length, distance)] = "".join(parts)
    return bits


_RUN = re.compile(rb"(.)\1*", re.DOTALL)
# A stretch equal to the row above is copied from it when it is this long
# and holds more than one colour.
_SAME = re.compile(rb"\x00{12,}")


def _runs(parts: list[str], line: bytes, first: int, last: int) -> None:
    """The bytes of `line` from `first` to before `last`, as runs: a byte,
    and a copy of it for as long as it repeats."""
    for found in _RUN.finditer(line, first, last):
        start, end = found.span()
        byte = _BYTES[line[start]]
        if end - start <= _SHORTEST:
            parts.append(byte * (end - start))
        else:
            parts.append(byte)
            parts.append(_copy(end - start - 1, 1))


def _line(line: bytes, above: bytes | None) -> str:
    """The bits of one line of a picture, with the line above it to copy
    from."""
    parts: list[str] = []
    first = 0
    if above is not None:
        stride = len(line)
        changed = (int.from_bytes(line, "big") ^ int.from_bytes(above, "big")).to_bytes(
            stride, "big"
        )
        for found in _SAME.finditer(changed):
            start, end = found.span()
            if line.count(line[start : start + 1], start, end) == end - start:
                continue
            _runs(parts, line, first, start)
            parts.append(_copy(end - start, stride))
            first = end
    _runs(parts, line, first, len(line))
    return "".join(parts)


def _deflate(lines: list[bytes]) -> bytes:
    """The lines of a picture as one DEFLATE block of the fixed codes."""
    stride = len(lines[0])
    reach = _WINDOW // stride
    # The last block of the stream, and of the fixed codes.
    parts = ["110"]
    seen: dict[bytes, int] = {}
    above: bytes | None = None
    for place, line in enumerate(lines):
        earlier = seen.get(line)
        if earlier is not None and place - earlier <= reach and stride >= _SHORTEST:
            parts.append(_copy(stride, (place - earlier) * stride))
        else:
            parts.append(_line(line, above if reach else None))
        seen[line] = place
        above = line
    parts.append(_symbol(256))
    bits = "".join(parts)
    bits += "0" * (-len(bits) % 8)
    # The first bit of the stream is the lowest bit of its first byte.
    return int(bits[::-1], 2).to_bytes(len(bits) // 8, "little")


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (
        len(data).to_bytes(4, "big")
        + kind
        + data
        + crc32(kind + data).to_bytes(4, "big")
    )


def encode(rows: list[bytes], palette: list[Colour]) -> bytes:
    """A PNG of rows of palette numbers, all of one length, with no
    transparency and no text."""
    lines = [b"\x00" + row for row in rows]
    stream = b"\x78\x01" + _deflate(lines) + adler32(b"".join(lines)).to_bytes(4, "big")
    header = (
        len(rows[0]).to_bytes(4, "big")
        + len(rows).to_bytes(4, "big")
        + bytes([8, 3, 0, 0, 0])
    )
    colours_of = bytes(part for colour in palette for part in colour)
    return (
        _SIGNATURE
        + _chunk(b"IHDR", header)
        + _chunk(b"PLTE", colours_of)
        + _chunk(b"IDAT", stream)
        + _chunk(b"IEND", b"")
    )


# The pictures drawn so far in this process, by scene.
_DRAWN: dict[Scene, bytes] = {}


def draw(scene: Scene) -> bytes:
    """The picture of a scene: a PNG of 800 by 600 pixels with a palette.
    The same scene gives the same bytes, in every process."""
    check(scene)
    picture = _DRAWN.get(scene)
    if picture is None:
        picture = _DRAWN[scene] = encode(canvas(scene), colours(scene))
    return picture
