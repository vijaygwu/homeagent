// The files of the screens that may write a picture's element
// (docs/specs/m4-7-1-inspections.md, criterion 28, and the rule proposed
// as inspection rule 13): the list is written out here, and it is
// `Picture.tsx` and no other.
//
// Every file under `web/src/` is read from the disk, as text, whatever its
// kind: a page, the style sheet, the generated types. How a test is told
// apart from what a browser is given: by its name alone. A file whose name
// ends `.test.ts` or `.test.tsx`, and a file under `src/test/`, is a test
// or what the tests share; none of them is part of the built screens, and
// several hold the element's opening as a text they look for. This file is
// one of them by its name, and its own text does not hold that opening
// either: the text it looks for is put together below from two parts.
import { expect, test } from "vitest";

type Stats = { isFile(): boolean };
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { recursive: true }): string[];
  statSync(path: string): Stats;
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
// Vitest runs in `web/`, the folder that holds `src/`.
const WEB = node.process.cwd();

// The opening of the element that shows a picture, in two parts.
const OPENING = ["<", "img"].join("");

/** Every file under `web/src/`, by its path from `web/`, with its text. */
function everyFile(): Map<string, string> {
  const found = new Map<string, string>();
  for (const name of files.readdirSync(`${WEB}/src`, { recursive: true })) {
    const path = `src/${name}`;
    if (files.statSync(`${WEB}/${path}`).isFile()) {
      found.set(path, files.readFileSync(`${WEB}/${path}`, "utf8"));
    }
  }
  return found;
}

/** Whether a file is a test or what the tests share, by its name. */
function isTest(path: string): boolean {
  return /\.test\.(ts|tsx)$/.test(path) || path.startsWith("src/test/");
}

// The files of the screens that write the element, written out.
const WRITERS = ["src/pages/inspections/Picture.tsx"];

// protects=M4-7-1 criterion 28 and look rule 3 as amended: a picture is shown by one file of the screens, whose element has a photograph's own address on this server as its source, its stored size and an alternative text; no other page, and nothing of the shell, can come to show an image from a file of the screens or from another origin unseen;
// fails_when=a file under `web/src/` that is no test holds the opening of the element, in code or in a comment, and is not `Picture.tsx`; `Picture.tsx` no longer holds it, or holds it twice; a source builds the element another way, by `createElement` or as a new `Image`; or the scan reads too few files to have read the screens;
// no_claim=the sources are read as text: an element built from a name put together at run time would not be seen. That the one element has the right source, size and alternative text is `Picture.test.tsx`'s, and that the server answers that address with a picture and its headers is the server's tests'.
test("the element that shows a picture is written in Picture.tsx and in no other file of the screens", () => {
  const every = everyFile();
  // The screens were read: their sources, the style sheet and the
  // generated types among them.
  expect(every.size).toBeGreaterThan(100);
  for (const path of [
    "src/App.tsx",
    "src/styles.css",
    "src/api/schema.d.ts",
    "src/shell/Shell.tsx",
    "src/pages/Inspections.tsx",
    "src/pages/inspections/Picture.tsx",
    "src/pages/inspections/Round.tsx",
    "src/pages/inspections/Violations.tsx",
    "src/pages/inspections/Letter.tsx",
  ]) {
    expect(every.has(path), path).toBe(true);
  }

  const sources = [...every].filter(([path]) => !isTest(path));
  const writers = sources
    .filter(([, text]) => text.includes(OPENING))
    .map(([path]) => path)
    .sort();
  expect(writers).toEqual(WRITERS);
  // The one file writes the one element, once.
  const picture = every.get("src/pages/inspections/Picture.tsx") ?? "";
  expect(picture.split(OPENING)).toHaveLength(2);

  // And no source builds one another way.
  const another = /createElement\(\s*["'`]img["'`]|new Image\(/;
  expect(
    sources.filter(([, text]) => another.test(text)).map(([path]) => path),
  ).toEqual([]);

  // The scan sees what it looks for, and a test is told by its name.
  expect(`${OPENING} src="/x" />`.includes(OPENING)).toBe(true);
  expect(another.test('document.createElement("img")')).toBe(true);
  expect(another.test("const picture = new Image();")).toBe(true);
  expect(isTest("src/pages/inspections/images.test.ts")).toBe(true);
  expect(isTest("src/pages/inspections/Picture.test.tsx")).toBe(true);
  expect(isTest("src/test/inspections.ts")).toBe(true);
  expect(isTest("src/pages/inspections/Picture.tsx")).toBe(false);
  expect(isTest("src/pages/inspections/testing.tsx")).toBe(false);
  // This file's own text does not hold the opening it looks for.
  expect(
    (every.get("src/pages/inspections/images.test.ts") ?? OPENING).includes(
      OPENING,
    ),
  ).toBe(false);
});
