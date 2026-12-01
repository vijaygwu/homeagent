"""What a file is, read from its own bytes
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel"): a PNG's
eight-byte signature and its header chunk, which must be the first, give
the width and the height, and anything else is no image.

Every file is written out byte by byte in files.py. What the command says
of a file is in test_add_photograph.py.
"""

import ast
import zlib
from pathlib import Path

import pytest

from inspections import image_header
from inspections.image_header import ImageHeader, read_header
from inspections.tests import files

# How long a PNG is up to the end of its header chunk: the signature, the
# chunk's length, its name, its 13 bytes and its checksum.
HEADER_END = 8 + 4 + 4 + 13 + 4

PNGS = {
    "8 by 6": files.PNG_8_BY_6,
    "1 by 1": files.PNG_1_BY_1,
    "4,096 by 4,096": files.PNG_4096_BY_4096,
    "width 0": files.PNG_WIDTH_0,
    "width 4,097": files.PNG_WIDTH_4097,
    "height 0": files.PNG_HEIGHT_0,
    "height 4,097": files.PNG_HEIGHT_4097,
    "gAMA first": files.PNG_GAMMA_FIRST,
    "tEXt first": files.PNG_TEXT_FIRST,
}


def _chunks(content: bytes) -> list[tuple[bytes, bytes]]:
    """The chunks of a PNG after its signature, each as its name and its
    bytes, with every checksum held to the bytes it follows."""
    assert content[:8] == files.PNG_SIGNATURE
    found = []
    at = 8
    while at < len(content):
        length = int.from_bytes(content[at : at + 4], "big")
        name = content[at + 4 : at + 8]
        data = content[at + 8 : at + 8 + length]
        assert len(data) == length
        checksum = int.from_bytes(content[at + 8 + length : at + 12 + length], "big")
        assert checksum == zlib.crc32(name + data), name
        found.append((name, data))
        at += 12 + length
    assert at == len(content)
    return found


def test_the_files_written_out_are_what_their_names_say() -> None:
    """protects=the tests of what a file is: a PNG written out in files.py
    is a PNG chunk by chunk, so that the reader and the command refuse one
    for what its header says, and each of the other files is long enough
    to hold a header and begins as its own kind does;
    fails_when=a chunk of a PNG of files.py does not have the checksum
    written after it, or runs past the file's end; a PNG does not end in
    its end chunk; the first chunk of one is not the one its name says; or
    a file that is no PNG is shorter than a PNG's header or begins with a
    PNG's signature;
    no_claim=no file here holds a pixel, and no reader of pictures is
    asked whether it would open one.
    """
    names = {name: [kind for kind, _ in _chunks(png)] for name, png in PNGS.items()}
    assert names == {
        "8 by 6": [b"IHDR", b"IEND"],
        "1 by 1": [b"IHDR", b"IEND"],
        "4,096 by 4,096": [b"IHDR", b"IEND"],
        "width 0": [b"IHDR", b"IEND"],
        "width 4,097": [b"IHDR", b"IEND"],
        "height 0": [b"IHDR", b"IEND"],
        "height 4,097": [b"IHDR", b"IEND"],
        "gAMA first": [b"gAMA", b"IHDR", b"IEND"],
        "tEXt first": [b"tEXt", b"IHDR", b"IEND"],
    }
    # The chunk that stands first where a header should has a header's
    # length in one file and another in the other.
    assert len(_chunks(files.PNG_TEXT_FIRST)[0][1]) == 13
    assert len(_chunks(files.PNG_GAMMA_FIRST)[0][1]) == 4
    assert files.PNG_SIGNATURE == b"\x89PNG\r\n\x1a\n"
    assert len(files.PNG_8_BY_6) == HEADER_END + 12
    assert (len(files.PNG_CUT_IN_HEADER), files.PNG_CUT_IN_HEADER) == (
        20,
        files.PNG_8_BY_6[:20],
    )
    assert (len(files.PNG_CUT_AFTER_ITS_SIZE), files.PNG_CUT_AFTER_ITS_SIZE) == (
        24,
        files.PNG_8_BY_6[:24],
    )
    # A header chunk where a PNG has one, after eight bytes of a JPEG.
    assert files.HEADER_WITHOUT_SIGNATURE[:8] == files.JPEG[:8]
    assert files.HEADER_WITHOUT_SIGNATURE[8:] == files.PNG_8_BY_6[8:]
    assert set(files.NOT_PNG) == {"a JPEG", "a GIF", "an SVG", "a text file"}
    for name, content in files.NOT_PNG.items():
        assert len(content) >= HEADER_END, name
        assert content[:8] != files.PNG_SIGNATURE, name
    assert files.JPEG[:3] == b"\xff\xd8\xff" and files.JPEG[-2:] == b"\xff\xd9"
    assert files.GIF[:6] == b"GIF89a" and files.GIF[-1:] == b";"
    assert files.SVG.startswith(b"<svg ") and files.TEXT.isascii()


@pytest.mark.parametrize(
    ("content", "width", "height"),
    [
        (files.PNG_8_BY_6, 8, 6),
        (files.PNG_1_BY_1, 1, 1),
        (files.PNG_4096_BY_4096, 4096, 4096),
    ],
    ids=["8 by 6", "1 by 1", "4,096 by 4,096"],
)
def test_a_png_is_read_from_its_own_bytes(
    content: bytes, width: int, height: int
) -> None:
    """protects=what a file is comes from its own bytes: a PNG is known by
    its signature and its header chunk, and its width and height are the
    ones that chunk holds;
    fails_when=a PNG written out byte by byte is not read as `image/png`
    with the width and the height of its header, as when the two are read
    from another place or in the other order; or a file that begins as a
    PNG does and is broken further on, cut off right after its header or
    with bytes that are no chunk after it, is not read as the same;
    no_claim=no pixel is decoded, so a header's word is all that is held;
    the widest picture here is 4,096 pixels.
    """
    expected = ImageHeader(content_type="image/png", width=width, height=height)
    assert read_header(content) == expected
    # Broken further on: the header chunk and nothing after it, and the
    # header chunk with text in the place of the chunks after it.
    assert read_header(content[:HEADER_END]) == expected
    assert read_header(content[:HEADER_END] + b"<script>no chunk</script>") == expected
    assert read_header(content + files.SVG) == expected


@pytest.mark.parametrize("name", sorted(files.NOT_PNG))
def test_a_file_that_is_no_png_is_no_image(name: str) -> None:
    """protects=nothing but a PNG is taken for a picture: a JPEG, a GIF, an
    SVG and a text file each have no header;
    fails_when=the reader gives a header for one of the four files, or
    for one of them with a PNG's header chunk written after its first
    eight bytes, as when the signature is not held, or for a whole PNG
    that stands after one of them;
    no_claim=four files, each written out in files.py; the command's code
    for them is test_add_photograph.py's.
    """
    content = files.NOT_PNG[name]
    assert read_header(content) is None
    # The first eight bytes of the file where a PNG's signature stands,
    # and a PNG's own bytes after them.
    assert read_header(content[:8] + files.PNG_8_BY_6[8:]) is None
    # A PNG that does not begin the file.
    assert read_header(content + files.PNG_8_BY_6) is None


def test_a_png_cut_off_inside_its_header_is_no_image() -> None:
    """protects=a file is a picture only with a whole header: a PNG that
    ends before its header chunk does has no width and no height to read;
    fails_when=the reader gives a header, or raises, for a PNG cut off at
    any byte before its header chunk's end, the empty file and the bare
    signature among them, or gives none for the same file with its header
    chunk whole;
    no_claim=the file cut is the picture of 8 by 6.
    """
    assert read_header(files.PNG_CUT_IN_HEADER) is None
    assert read_header(files.PNG_CUT_AFTER_ITS_SIZE) is None
    for length in range(HEADER_END):
        assert read_header(files.PNG_8_BY_6[:length]) is None, length
    assert read_header(files.PNG_SIGNATURE) is None
    assert read_header(b"") is None
    assert read_header(files.PNG_8_BY_6[:HEADER_END]) is not None


@pytest.mark.parametrize(
    "content",
    [files.PNG_GAMMA_FIRST, files.PNG_TEXT_FIRST],
    ids=["gAMA of four bytes first", "tEXt of thirteen bytes first"],
)
def test_a_png_whose_first_chunk_is_not_the_header_is_no_image(content: bytes) -> None:
    """protects=the header chunk must be the first: a file that begins
    with a PNG's signature and holds another chunk before `IHDR` is no
    image, so no width is read from bytes that are not a header's;
    fails_when=the reader gives a header for a PNG whose first chunk is
    `gAMA`, or for one whose first chunk is as long as a header and is
    named `tEXt`, as when the chunk's name is not read or the header is
    looked for further on;
    no_claim=two files; in both the header chunk follows whole.
    """
    assert b"IHDR" in content
    assert read_header(content) is None


@pytest.mark.parametrize(
    ("content", "width", "height"),
    [
        (files.PNG_WIDTH_0, 0, 6),
        (files.PNG_WIDTH_4097, 4097, 6),
        (files.PNG_HEIGHT_0, 8, 0),
        (files.PNG_HEIGHT_4097, 8, 4097),
    ],
    ids=["width 0", "width 4,097", "height 0", "height 4,097"],
)
def test_a_header_with_no_size_or_too_large_a_one_is_a_header_still(
    content: bytes, width: int, height: int
) -> None:
    """protects=a PNG with no size, or one pixel too wide or too tall, is
    told apart from a file that is no image: the reader gives its header
    as it stands, and the command says `image_too_large` and not
    `not_an_image`;
    fails_when=the reader gives no header for a PNG of width 0, of width
    4,097, of height 0 or of height 4,097, or gives another width or
    height than the header holds;
    no_claim=the command's refusal is test_add_photograph.py's.
    """
    assert read_header(content) == ImageHeader(
        content_type="image/png", width=width, height=height
    )


def test_the_reader_calls_no_library() -> None:
    """protects=the server has no dependency that reads an image, and
    nothing of a file is decoded to say what it is: the reader is plain
    Python over the file's first bytes;
    fails_when=image_header.py imports anything but `dataclasses` and
    `typing`, a decompressor or a reader of pictures among it;
    no_claim=the module is read on its syntax tree; what the modules it
    imports do is not followed.
    """
    path = Path(image_header.__file__)
    imported = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported and imported <= {"dataclasses", "typing"}
