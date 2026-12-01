// The bytes of a chosen file, and bytes as standard base64
// (docs/specs/m4-7-1-inspections.md, "Where the bytes travel"): what the
// form that adds a photograph sends as `image_base64`, which the server
// decodes strictly, as standard base64 with no character outside its
// alphabet.
import { expect, test } from "vitest";
import { base64Of, bytesOf } from "./fileBytes";

// A PNG's eight-byte signature and three more bytes, written out: the
// bytes a test file of this page is made of. No picture of a real place.
const BYTES = [137, 80, 78, 71, 13, 10, 26, 10, 0, 251, 255];

// Every value a byte can have, from 0 to 255, as standard base64, written
// out.
const EVERY_BYTE =
  "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8gISIjJCUmJygpKissLS4vMDEyMzQ1Njc4OTo7PD0+P0BBQkNERUZHSElKS0xNTk9QUVJTVFVWV1hZWltcXV5fYGFiY2RlZmdoaWprbG1ub3BxcnN0dXZ3eHl6e3x9fn+AgYKDhIWGh4iJiouMjY6PkJGSk5SVlpeYmZqbnJ2en6ChoqOkpaanqKmqq6ytrq+wsbKztLW2t7i5uru8vb6/wMHCw8TFxsfIycrLzM3Oz9DR0tPU1dbX2Nna29zd3t/g4eLj5OXm5+jp6uvs7e7v8PHy8/T19vf4+fr7/P3+/w==";

// protects=the server takes the file a person chose: it decodes `image_base64` strictly, as standard base64, and holds the bytes to the size and the type their own bytes give, so a text in another alphabet, with a line break or with its filling left off is refused as not valid and the person's photograph is not added;
// fails_when=a byte is written as another, the alphabet is the one for addresses (`-` and `_` in the place of `+` and `/`), the filling `=` is left off or one too many, a long file is cut or broken where it is written in parts, a line break stands in the text, or no bytes are anything but an empty text;
// no_claim=the expected texts are written out here; that the server decodes them to the same bytes is the server's tests'. The largest file the page sends, 1,500,000 bytes, is not written here: `AddPhotograph.test.tsx` sends one.
test("bytes are written as standard base64, with its filling and no line break", () => {
  const of = (bytes: number[]) => base64Of(new Uint8Array(bytes));
  expect(of([])).toBe("");
  // One, two and three bytes: two signs of filling, one and none.
  expect(of([0])).toBe("AA==");
  expect(of([0, 0])).toBe("AAA=");
  expect(of([0, 0, 0])).toBe("AAAA");
  expect(of([255, 255, 255])).toBe("////");
  // The last two signs of the alphabet are `+` and `/`.
  expect(of([251, 255])).toBe("+/8=");
  expect(of([77, 97, 110])).toBe("TWFu");
  // The bytes a test file is made of, at three lengths.
  expect(of(BYTES)).toBe("iVBORw0KGgoA+/8=");
  expect(of([...BYTES, 7])).toBe("iVBORw0KGgoA+/8H");
  expect(of([...BYTES, 7, 9])).toBe("iVBORw0KGgoA+/8HCQ==");
  // Every value of a byte.
  expect(of(Array.from({ length: 256 }, (_, value) => value))).toBe(EVERY_BYTE);

  // A file longer than what is written at a time: 98,304 bytes of 255 are
  // 131,072 strokes, and one byte more ends in `/w==`.
  const long = base64Of(new Uint8Array(98_304).fill(255));
  expect(long).toHaveLength(131_072);
  expect(/^\/+$/.test(long)).toBe(true);
  const longer = base64Of(new Uint8Array(98_305).fill(255));
  expect(longer).toHaveLength(131_076);
  expect(longer.endsWith("///w==")).toBe(true);
  expect(longer.slice(0, 131_072)).toBe(long);
  // No character outside the alphabet and its filling, and no line break.
  for (const text of [long, longer, EVERY_BYTE]) {
    expect(/^[A-Za-z0-9+/]*={0,2}$/.test(text)).toBe(true);
  }
});

// protects=what is sent is the file the person chose, whole and unchanged: the server works out the SHA-256 of what arrives and takes only a picture the made-up company already holds, so one byte lost or changed in the reading is another file;
// fails_when=the file is read as text, a byte is lost, changed or added, the bytes arrive in another order, an empty file is not read as no bytes, or a file that cannot be read is given as bytes;
// no_claim=the file is a `File` of jsdom, read by jsdom's `FileReader`; that a browser reads a file from a disk the same way is the browser file's.
test("a chosen file is read whole, byte for byte", async () => {
  const file = new File([new Uint8Array(BYTES)], "home.png", {
    type: "image/png",
  });
  const read = await bytesOf(file);
  expect(Array.from(read)).toEqual(BYTES);
  expect(base64Of(read)).toBe("iVBORw0KGgoA+/8=");

  // Every value of a byte comes through, in order.
  const every = Array.from({ length: 256 }, (_, value) => value);
  expect(
    Array.from(await bytesOf(new File([new Uint8Array(every)], "every.png"))),
  ).toEqual(every);

  // A file of no bytes is no bytes, and a file of two parts is both.
  expect(Array.from(await bytesOf(new File([], "empty.png")))).toEqual([]);
  expect(
    Array.from(
      await bytesOf(
        new File([new Uint8Array([1, 2]), new Uint8Array([3])], "parts.png"),
      ),
    ),
  ).toEqual([1, 2, 3]);
});
