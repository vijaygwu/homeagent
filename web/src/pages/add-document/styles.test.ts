// The rules of the style sheet for the two forms that add an association
// and a document, and their files, read as text (look rules 1, 6, 7 and 13).
import { expect, test } from "vitest";
import associationSource from "../AddAssociation.tsx?raw";
import listSource from "../Associations.tsx?raw";
import pageSource from "../Documents.tsx?raw";
import formSource from "./AddDocument.tsx?raw";
import beginSource from "./BeginSection.tsx?raw";
import readSource from "./ReadPdf.tsx?raw";
import cardSource from "./SectionCard.tsx?raw";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: { cwd(): string; getBuiltinModule(name: "node:fs"): FileSystem };
};
// Vitest leaves style sheets out of what it imports, so it is read from the
// disk. Vitest runs in `web/`.
const SHEET = node.process
  .getBuiltinModule("node:fs")
  .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8")
  .replace(/\/\*[\s\S]*?\*\//g, "");

const SOURCES = [
  associationSource,
  listSource,
  pageSource,
  formSource,
  beginSource,
  readSource,
  cardSource,
];

/** Each rule that names a class of the forms: its selectors and its body. */
const RULES = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
  .map(([, selectors = "", body = ""]) => ({
    selectors: selectors.split(",").map((one) => one.trim()),
    body,
  }))
  .filter(({ selectors }) =>
    selectors.some((one) => /\.add-(document|association)/.test(one)),
  );

function bodies(selector: string): string[] {
  return RULES.filter(({ selectors }) => selectors.includes(selector)).map(
    ({ body }) => body,
  );
}

// protects=look rules 1, 6, 7 and 13: every rule of the forms begins with a class of theirs that a file writes, holds no colour and scrolls nothing; a pasted text keeps its lines and breaks anywhere; what can be pressed or filled in is 44px high in a small window; nothing of the forms is printed;
// fails_when=a rule reaches another page or names a class no file writes, a text collapses its lines or widens the page, a button of a small window is lower, or a form is printed;
// no_claim=the style sheet is read as text: a page's width is the browser file's.
test("the forms' rules are their own, keep a text's lines and hold to a small window and to paper", () => {
  expect(RULES.length).toBeGreaterThan(20);
  for (const { selectors, body } of RULES) {
    for (const selector of selectors) {
      expect(selector).toMatch(/^\.add-(document|association)(?![\w]|-\w+-)/);
      for (const [, name = ""] of selector.matchAll(/\.(add-[\w-]+)/g)) {
        const written = new RegExp(`["\\s]${name}["\\s]`);
        expect(
          SOURCES.some((source) => written.test(source)),
          name,
        ).toBe(true);
      }
    }
    expect(body).not.toMatch(/overflow(-x|-y)?: (auto|scroll)/);
    expect(body).not.toMatch(/#[0-9a-f]{3,8}\b|rgb|hsl/i);
  }
  const [text] = bodies(".add-document .add-document-text");
  expect(text).toContain("white-space: pre-wrap");
  expect(text).toContain("overflow-wrap: anywhere");
  for (const box of ["section", "loose"]) {
    expect(bodies(`.add-document .add-document-${box}`)[0]).toContain(
      "min-width: 0",
    );
  }
  for (const pressed of [
    ".add-association button",
    ".add-association .add-association-field",
    ".add-association-open button",
    ".add-document-open button",
    ".add-document button",
    ".add-document .add-document-field",
    ".add-document .add-document-tick",
  ]) {
    expect(bodies(pressed).at(-1), pressed).toContain("min-height: 44px");
  }
  for (const hidden of [
    ".add-association",
    ".add-association-open",
    ".add-document",
    ".add-document-open",
  ]) {
    expect(bodies(hidden).at(-1), hidden).toContain("display: none");
  }
});

// protects=criterion 21: a pasted text is shown as text;
// fails_when=a file of the forms writes a way to parse a text as markup;
// no_claim=the sources are read as text; AddDocument.test.tsx draws one with tags.
test("no file of the forms sets HTML", () => {
  for (const source of SOURCES) {
    expect(source).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
});
