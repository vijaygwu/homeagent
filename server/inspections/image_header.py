"""What a file is, read from its own bytes
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel").

A photograph is a PNG. Whether a file is one, and how wide and how tall it
is, is read here from its first 33 bytes and from nothing a request says:
the eight bytes every PNG begins with, and the header chunk, `IHDR`, which
must be the first.

No pixel is decoded and no library is called. So a file that begins as a
PNG does and is broken further on is taken, and is shown as a picture that
does not load.
"""

from dataclasses import dataclass

SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG = "image/png"
# The header chunk holds 13 bytes: the width, the height and five more.
_HEADER_LENGTH = 13
# The signature, then the chunk's length, its name, its 13 bytes and its
# checksum.
_HEADER_END = len(SIGNATURE) + 4 + 4 + _HEADER_LENGTH + 4


@dataclass(frozen=True)
class ImageHeader:
    """What a file's own bytes say it is."""

    content_type: str
    width: int
    height: int


def read_header(content: bytes) -> ImageHeader | None:
    """The header of a PNG, or None for anything else: a JPEG, a GIF, an
    SVG, a text, a PNG cut off inside its header, and a PNG whose first
    chunk is not `IHDR`. A width or a height of nothing is still a
    header: the caller says whether the picture has a size it takes."""
    if len(content) < _HEADER_END or content[: len(SIGNATURE)] != SIGNATURE:
        return None
    length = int.from_bytes(content[8:12], "big")
    if length != _HEADER_LENGTH or content[12:16] != b"IHDR":
        return None
    return ImageHeader(
        content_type=PNG,
        width=int.from_bytes(content[16:20], "big"),
        height=int.from_bytes(content[20:24], "big"),
    )
