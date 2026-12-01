"""Files written out byte by byte, for the tests of what a file is
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel").

Not a test module. Each file is its own bytes, in hexadecimal or as text,
and none is made by the code under test or read from a disk. None is a
picture of anything: the PNGs hold a header and no pixel, and the others
hold the first bytes of their kind and a few more. test_image_header.py
holds every chunk written here to its checksum, so that a PNG of this
module is refused for what its header says and for nothing else.
"""

# The eight bytes every PNG begins with.
PNG_SIGNATURE = bytes.fromhex("89504e47 0d0a1a0a")
# The end chunk: no bytes, the name `IEND` and its checksum.
_IEND = "00000000 49454e44 ae426082"


def _png(*chunks: str) -> bytes:
    """A PNG of the signature, the chunks given and the end chunk."""
    return PNG_SIGNATURE + bytes.fromhex(" ".join((*chunks, _IEND)))


# A header chunk is its length, 13, the name `IHDR`, the width, the height,
# five more bytes (eight bits, a palette, and three zeros) and a checksum.

# 8 pixels wide and 6 tall.
_IHDR_8_BY_6 = "0000000d 49484452 00000008 00000006 0803000000 c9db2fc9"
PNG_8_BY_6 = _png(_IHDR_8_BY_6)
# 1 by 1, the smallest picture, and 4,096 by 4,096, the largest.
PNG_1_BY_1 = _png("0000000d 49484452 00000001 00000001 0803000000 28cb34bb")
PNG_4096_BY_4096 = _png("0000000d 49484452 00001000 00001000 0803000000 c57dd425")
# A width of nothing, and one pixel wider than the widest.
PNG_WIDTH_0 = _png("0000000d 49484452 00000000 00000006 0803000000 da0c6f3d")
PNG_WIDTH_4097 = _png("0000000d 49484452 00001001 00000006 0803000000 9b38c0c8")
# A height of nothing, and one pixel taller than the tallest.
PNG_HEIGHT_0 = _png("0000000d 49484452 00000008 00000000 0803000000 1f82ccd4")
PNG_HEIGHT_4097 = _png("0000000d 49484452 00000008 00001001 0803000000 b30083bf")

# A PNG cut off inside its header: the signature, the chunk's length and
# name, the width, and nothing after it. 20 bytes.
PNG_CUT_IN_HEADER = PNG_SIGNATURE + bytes.fromhex("0000000d 49484452 00000008")
# A PNG cut off after its height: the width and the height are there, and
# neither the header's last five bytes nor its checksum. 24 bytes.
PNG_CUT_AFTER_ITS_SIZE = PNG_SIGNATURE + bytes.fromhex(
    "0000000d 49484452 00000008 00000006"
)

# A PNG whose first chunk is not `IHDR`: a chunk `gAMA` of four bytes
# stands before the header.
PNG_GAMMA_FIRST = _png("00000004 67414d41 0000b18f 0bfc6105", _IHDR_8_BY_6)
# The same with a first chunk as long as a header is, 13 bytes: a chunk
# `tEXt` that holds "Comment", a zero byte and "hello". Only its name says
# that it is no header.
PNG_TEXT_FIRST = _png(
    "0000000d 74455874 436f6d6d656e740068656c6c6f e6ffae24", _IHDR_8_BY_6
)

# A JPEG: the start marker, a JFIF segment of 16 bytes, a comment of
# fifteen characters, "made-up picture", and the end marker. 41 bytes.
JPEG = bytes.fromhex(
    "ffd8 ffe0 0010 4a46494600 0101 00 0001 0001 0000 "
    "fffe 0011 6d6164652d75702070696374757265 ffd9"
)

# A GIF of 8 by 6 with two colours: the header, the screen, the colours,
# one image and the end. 35 bytes.
GIF = bytes.fromhex(
    "474946383961 0800 0600 80 00 00 000000 ffffff "
    "2c 00000000 0800 0600 00 02 024c01 00 3b"
)

# An SVG, which is text a browser would draw, and run.
SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="6">'
    b'<rect width="8" height="6" fill="#4a7"/></svg>\n'
)

# A text file.
TEXT = b"Trash and recycling are kept in covered bins.\n"

# The picture of 8 by 6 with the JPEG's first eight bytes in the place of
# its signature: a header chunk stands where a PNG has one, in a file that
# does not begin as a PNG does.
HEADER_WITHOUT_SIGNATURE = JPEG[:8] + PNG_8_BY_6[8:]

# The four files that are no PNG at all, by name.
NOT_PNG = {"a JPEG": JPEG, "a GIF": GIF, "an SVG": SVG, "a text file": TEXT}
