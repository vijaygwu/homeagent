"""Made-up PDFs, written byte by byte with the standard library
(docs/specs/m5-2-a-pdf-that-holds-text.md, "Made-up PDFs"). No PDF is kept in
the repository, and all words are made up.

`Page` is what a page draws and holds, `pdf` writes a file of pages, and the
functions between them make the odd ones: a picture, text nobody can see, a
font with no table of its letters, a note, a stream that grows without end.
"""

import textwrap
import zlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from hashlib import md5

TOP, LEFT, SIZE, LEADING = 730, 72, 11, 13
WIDTH, LINES = 85, 48


@dataclass(frozen=True)
class Page:
    content: bytes = b""
    # More fonts, pictures and forms by their names, and notes: each the bytes
    # of one object.
    fonts: dict[str, bytes] = field(default_factory=dict)
    drawn: dict[str, bytes] = field(default_factory=dict)
    notes: tuple[bytes, ...] = ()
    # What the page's stream is packed with, where it is.
    packing: bytes = b""


def stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<<%s/Length %d>>stream\n%s\nendstream" % (entries, len(data), data)


def _shown(text: str) -> bytes:
    data = text.encode("cp1252")
    for sign in (b"\\", b"(", b")"):
        data = data.replace(sign, b"\\" + sign)
    return b"(" + data + b")"


def at(x: float, y: float, text: str, font: str = "F1", more: bytes = b"") -> bytes:
    """One run of text at a place."""
    return b"BT %s/%s %d Tf 1 0 0 1 %g %g Tm %s Tj ET\n" % (
        more,
        font.encode(),
        SIZE,
        x,
        y,
        _shown(text),
    )


def text(lines: Sequence[str], more: bytes = b"") -> Page:
    """A page of lines, one under the other. An empty line leaves room."""
    return Page(
        b"".join(
            at(LEFT, TOP - LEADING * place, line, more=more)
            for place, line in enumerate(lines)
            if line
        )
    )


PROSE = (
    "The owners of the made-up pond shall keep each boat in good order, and a",
    "boat that is not in use for a season is taken out of the water. The board",
    "of the pond is to be told of it, in writing, before the end of October.",
    "A duck that is found in a boat belongs to nobody, and is left where it is.",
)


def prose(lines: int = 8) -> list[str]:
    """Lines of prose, each with a word of its own, so that none repeats."""
    return [
        f"{PROSE[one % len(PROSE)]} {chr(97 + one % 26)}{chr(97 + one // 26)}x"
        for one in range(lines)
    ]


def white(line: str) -> bytes:
    return at(LEFT, 60, line, more=b"1 1 1 rg ") + b"0 g\n"


INVISIBLE = b"3 Tr "


def picture(width: int = 1200, height: int = 1000, page: Page | None = None) -> Page:
    """A page that is one grey picture, with another page's text over it."""
    data = zlib.compress(b"\x80" * (width * height))
    entries = (
        b"/Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceGray"
        b"/BitsPerComponent 8/Filter/FlateDecode" % (width, height)
    )
    under = b"q 612 0 0 792 0 0 cm /Im1 Do Q\n"
    return Page(
        under + (b"" if page is None else page.content),
        drawn={"Im1": stream(data, entries)},
    )


def no_table_of_letters(line: str) -> Page:
    """Text by the numbers of a font's own drawings, with nothing that says
    which letter each is."""
    codes = b"".join(b"%04x" % (ord(one) - 29) for one in line)
    return Page(
        b"BT /F2 11 Tf 72 700 Td <%s> Tj ET" % codes,
        fonts={
            "F2": b"<</Type/Font/Subtype/Type0/BaseFont/AAAAAA+Made/Encoding/Identity-H"
            b"/DescendantFonts[<</Type/Font/Subtype/CIDFontType2/BaseFont/AAAAAA+Made"
            b"/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>>>]>>"
        },
    )


def in_an_encoding(line: str, name: str, codec: str) -> Page:
    """Text in an old encoding of its own, which Python reads by a module it
    opens when it is first asked for it."""
    return Page(
        b"BT /F2 11 Tf 72 700 Td <%s> Tj ET" % line.encode(codec).hex().encode(),
        fonts={
            "F2": b"<</Type/Font/Subtype/Type0/BaseFont/Made/Encoding/%s"
            b"/DescendantFonts[<</Type/Font/Subtype/CIDFontType0/BaseFont/Made"
            b"/CIDSystemInfo<</Registry(Adobe)/Ordering(Japan1)/Supplement 2>>>>]>>"
            % name.encode()
        },
    )


def beside(*runs: tuple[str, float, float], moved: bool = False) -> Page:
    """A line of several runs, each right behind the one before it: its words,
    its size and how far it is raised. Raised by the text's own rise, or, where
    the pen is `moved`, by its place."""
    out = [b"BT 1 0 0 1 72 60 Tm\n"]
    x = 72.0
    for words, size, rise in runs:
        out.append(b"/F1 %g Tf " % size)
        out.append(b"1 0 0 1 %g %g Tm " % (x, 60 + rise) if moved else b"%g Ts " % rise)
        out.append(_shown(words) + b" Tj\n")
        # Helvetica's own widths of the few signs that are used.
        x += size * sum(
            0.278 if one in " .,/" else 0.556 if one.isdigit() else 0.5 for one in words
        )
    return Page(text(prose()).content + b"".join(out) + b"ET\n")


FORM = b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]"
WITH_FONT = b"/Resources<</Font<</F1 3 0 R>>>>"


def in_a_font(
    entries: bytes, table: bytes = b"", codes: bytes = b"A fine is 250 dollars."
) -> tuple[Page, list[bytes]]:
    """Prose, then a line in a font of its own, with its table of letters, and
    the object of that table, which is the file's fourth."""
    cmap = b"begincmap 1 begincodespacerange <00> <ff> endcodespacerange\n%s\nendcmap"
    return (
        Page(
            text(prose()).content + b"BT /F2 11 Tf 72 60 Td (%s) Tj ET\n" % codes,
            fonts={"F2": b"<</Type/Font/BaseFont/AAAAAA+Made%s>>" % entries},
        ),
        [stream(cmap % table)],
    )


def two_columns(lines: int = 12) -> Page:
    return Page(
        b"".join(
            at(x, TOP - LEADING * place, f"{word} {place} is of the pond")
            for x, word in ((LEFT, "Left"), (330, "Right"))
            for place in range(lines)
        )
    )


NOTE = (
    b"<</Type/Annot/Subtype/FreeText/Rect[100 100 200 120]/Contents(A made-up note)>>"
)
FIELD = b"<</Type/Annot/Subtype/Widget/FT/Tx/T(name)/V(Marigold)/Rect[100 60 200 80]>>"
EMPTY_FIELD = b"<</Type/Annot/Subtype/Widget/FT/Tx/T(name)/Rect[100 60 200 80]>>"


def pdf(
    pages: Sequence[Page],
    *,
    catalog: bytes = b"",
    trailer: bytes = b"",
    kids: bytes | None = None,
    more: Sequence[bytes] = (),
    resources: bytes = b"",
    count: int | None = None,
) -> bytes:
    """A whole file. The first objects are the catalog, the pages' own list and
    the plain font; those of `more` come next, from 4. `count` is how many pages
    the file says it has, where that is another number than it holds."""
    objects = [b"<</Type/Catalog/Pages 2 0 R%s>>" % catalog, b""]
    objects.append(
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
    )
    objects += more

    def add(one: bytes) -> bytes:
        objects.append(one)
        return b"%d 0 R" % len(objects)

    def named(given: dict[str, bytes]) -> bytes:
        return b"".join(
            b"/%s %s" % (name.encode(), add(one)) for name, one in given.items()
        )

    places = []
    for page in pages:
        content = add(stream(page.content, page.packing))
        fonts = named(page.fonts)
        drawn = named(page.drawn)
        notes = b" ".join(add(one) for one in page.notes)
        places.append(
            add(
                b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %s"
                b"/Resources<</Font<</F1 3 0 R%s>>/XObject<<%s>>%s>>/Annots[%s]>>"
                % (content, fonts, drawn, resources, notes)
            )
        )
    objects[1] = b"<</Type/Pages/Count %d/Kids[%s]>>" % (
        len(places) if count is None else count,
        b" ".join(places) if kids is None else kids,
    )
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, one in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, one)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<</Size %d/Root 1 0 R%s>>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        trailer,
        start,
    )
    return bytes(out)


def of_texts(*pages: Sequence[str]) -> bytes:
    return pdf([text(lines) for lines in pages])


ATTACHMENT = b"/Names<</EmbeddedFiles<</Names[(a.txt)<</Type/Filespec/F(a.txt)>>]>>>>"
PROTECTION = (
    b"/ID[<00112233445566778899aabbccddeeff><00112233445566778899aabbccddeeff>]"
    b"/Encrypt<</Filter/Standard/V 2/R 3/Length 128/P -3904/O<%s>/U<%s>>>"
    % (b"ab" * 32, b"cd" * 32)
)


def _rc4(key: bytes, data: bytes) -> bytes:
    box = list(range(256))
    j = 0
    for i in range(256):
        j = (j + box[i] + key[i % len(key)]) % 256
        box[i], box[j] = box[j], box[i]
    out = bytearray()
    i = j = 0
    for one in data:
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out.append(one ^ box[(box[i] + box[j]) % 256])
    return bytes(out)


def opens_with_no_password() -> bytes:
    """A trailer's part for a file that every reader opens without asking for a
    password, and that forbids changes: the oldest kind there is."""
    padding = bytes.fromhex(
        "28bf4e5e4e758a4164004e56fffa01082e2e00b6d0683e802f0ca9fe6453697a"
    )
    of_owner, name = b"\xab" * 32, bytes(range(16))
    key = md5(
        padding + of_owner + (-64).to_bytes(4, "little", signed=True) + name,
        usedforsecurity=False,
    ).digest()[:5]
    return (
        b"/ID[<%s><%s>]/Encrypt<</Filter/Standard/V 1/R 2/P -64/O<%s>/U<%s>>>"
        % tuple(
            one.hex().encode() for one in (name, name, of_owner, _rc4(key, padding))
        )
    )


# --- Files that are meant to do harm -------------------------------------------------


def packed(data: bytes, times: int = 1) -> Page:
    """A page whose stream is packed over and over: a few bytes in the file, and
    all of `data` once it is read."""
    for _ in range(times):
        data = zlib.compress(data, 9)
    return Page(data, packing=b"/Filter[%s]" % (b"/FlateDecode" * times))


# --- A document as somebody would print it -------------------------------------------


def lines_of_document(title: str, sections: Sequence[dict[str, str]]) -> list[str]:
    """A document's lines, wrapped as a page wraps them."""
    lines = [title, ""]
    for section in sections:
        lines += [f"{section['number']} {section['heading']}"]
        for paragraph in section["body"].split("\n"):
            lines += textwrap.wrap(
                paragraph, WIDTH, break_long_words=False, break_on_hyphens=False
            ) or [""]
        lines.append("")
    return lines


def printed(title: str, sections: Sequence[dict[str, str]]) -> bytes:
    """A document over as many pages as it needs, each with a header and the
    page's number where there are three or more. On fewer the page proposes
    nothing to leave out, and a person takes such lines out by hand."""
    lines = lines_of_document(title, sections)
    parts = [lines[one : one + LINES] for one in range(0, len(lines), LINES)]
    if len(parts) < 3:
        return of_texts(*parts)
    return of_texts(
        *(
            [f"{title}, page {number}", "", *part, "", str(number)]
            for number, part in enumerate(parts, 1)
        )
    )
