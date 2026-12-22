// The rules of the style sheet for the Architectural requests page, and its
// files, read as text (look rules 1, 6, 7 and 13).
import { expect, test } from "vitest";
import pageSource from "./ArchitecturalRequests.tsx?raw";
import confirmSource from "./Confirm.tsx?raw";
import dayPartSource from "./DecideBy.tsx?raw";
import formSource from "./DecisionForm.tsx?raw";
import documentsSource from "./DocumentsSay.tsx?raw";
import foundSource from "./FoundInDocuments.tsx?raw";
import recordsSource from "./Records.tsx?raw";
import paneSource from "./RequestPane.tsx?raw";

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
  pageSource,
  confirmSource,
  dayPartSource,
  formSource,
  documentsSource,
  foundSource,
  recordsSource,
  paneSource,
];

/** Each rule that names a class of the page: its selectors and its body. */
const RULES = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
  .map(([, selectors = "", body = ""]) => ({
    selectors: selectors.split(",").map((one) => one.trim()),
    body,
  }))
  .filter(({ selectors }) =>
    selectors.some((one) => one.includes(".architectural-")),
  );

/** The bodies of the rules of one selector, in the sheet's order. */
function bodies(selector: string): string[] {
  return RULES.filter(({ selectors }) => selectors.includes(selector)).map(
    ({ body }) => body,
  );
}

const OF = ".architectural-requests ";

// protects=look rules 1, 6, 7 and 13: every rule of the page begins with its class, names a class its files write, holds no colour of its own and scrolls nothing; a person's text keeps its line breaks and breaks anywhere; a found word is marked as on the documents page; a small window has one column with the pane first; and on paper the pane is no card and nothing that acts is printed; in a small window what can be pressed in an open request is at least 44px high;
// fails_when=a rule reaches another page or names a class no file writes, a colour is written out, a text collapses its lines, the small window keeps two columns, paper shows a card, the choices, a form or a button, or a button of a small window is lower;
// no_claim=the style sheet is read as text: a page's width is a browser file's.
test("the page's rules are its own, keep a text's lines and hold to a small window and to paper", () => {
  expect(RULES.length).toBeGreaterThan(40);
  for (const { selectors, body } of RULES) {
    for (const selector of selectors) {
      expect(selector).toMatch(/^\.architectural-requests(?![\w-])/);
      for (const [, name = ""] of selector
        .slice(OF.length)
        .matchAll(/\.(architectural-[\w-]+)/g)) {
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
  for (const text of ["text", "typed"]) {
    const [body] = bodies(`${OF}.architectural-${text}`);
    expect(body, text).toContain("white-space: pre-wrap");
    expect(body, text).toContain("overflow-wrap: anywhere");
  }
  expect(bodies(`${OF}.architectural-words`)[0]).toContain(
    "-webkit-line-clamp: 2",
  );
  const mark = (body = "") => body.replace(/\s+/g, " ").trim();
  const documents = /\.hit-snippet mark \{([^}]*)\}/.exec(SHEET)?.[1];
  expect(mark(bodies(`${OF}.architectural-mark`)[0])).toBe(mark(documents));
  const [screen, small, paper] = bodies(`${OF}.architectural-pane`);
  expect(screen).toContain("overflow-wrap: anywhere");
  expect(screen).toContain("min-width: 0");
  expect(small).toContain("order: -1");
  expect(bodies(`${OF}.architectural-pane button`)).toEqual([
    expect.stringContaining("min-height: 44px"),
  ]);
  expect(paper).toContain("box-shadow: none");
  expect(
    bodies(`${OF}.architectural-columns:has(> .architectural-pane)`)[1],
  ).toContain("grid-template-columns: minmax(0, 1fr)");
  for (const hidden of [
    ".architectural-requests > .filters",
    `${OF}.architectural-back`,
    `${OF}.architectural-documents`,
    `${OF}.architectural-day-form`,
    `${OF}.architectural-change`,
    `${OF}.architectural-found-buttons`,
    `${OF}.architectural-form`,
    `${OF}.architectural-confirm`,
    `${OF}.architectural-open`,
  ]) {
    expect(bodies(hidden).at(-1), hidden).toContain("display: none");
  }
});

// protects=M2-3 criterion 20: no file of the page sets HTML;
// fails_when=one of the eight files that draw writes a way to parse a text as markup;
// no_claim=the sources are read as text; the pane's test draws texts with tags.
test("no file of the page sets HTML", () => {
  for (const source of SOURCES) {
    expect(source).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
});
