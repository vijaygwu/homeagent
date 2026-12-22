// The rules of the style sheet for the rule sheet's page, and the page's
// files, read as text (look rules 1, 6, 7 and 13).
import { expect, test } from "vitest";
import rowSource from "./RuleRow.tsx?raw";
import pageSource from "./RuleSheet.tsx?raw";
import formSource from "./ValueForm.tsx?raw";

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

const SOURCES = [rowSource, pageSource, formSource];

const RULES = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
  .map(([, selectors = "", body = ""]) => ({
    selectors: selectors.split(",").map((one) => one.trim()),
    body,
  }))
  .filter(({ selectors }) =>
    selectors.some((one) => one.includes(".rule-sheet")),
  );

function bodies(selector: string): string[] {
  return RULES.filter(({ selectors }) => selectors.includes(selector)).map(
    ({ body }) => body,
  );
}

// protects=look rules 1, 6, 7 and 13: every rule of the rule sheet begins with the page's class and names a class a file writes, holds no colour and scrolls nothing; a sentence keeps its lines and breaks anywhere; what can be pressed or filled in, a link and a summary among it, is 44px high in a small window; no button and no form is printed;
// fails_when=a rule reaches another page or names a class no file writes, a sentence widens the page, a button or a link of a small window is lower, or a button is printed;
// no_claim=the style sheet is read as text: a page's width is the browser file's.
test("the page's rules are its own, keep a sentence's lines and hold to a small window and to paper", () => {
  expect(RULES.length).toBeGreaterThan(15);
  for (const { selectors, body } of RULES) {
    for (const selector of selectors) {
      expect(selector).toMatch(/^\.rule-sheet (button|\.rule-sheet-)/);
      for (const [, name = ""] of selector.matchAll(/\.(rule-sheet-[\w-]+)/g)) {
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
  const [quotation] = bodies(".rule-sheet .rule-sheet-quotation");
  expect(quotation).toContain("white-space: pre-wrap");
  expect(quotation).toContain("overflow-wrap: anywhere");
  for (const pressed of [
    "button",
    ".rule-sheet-field",
    ".rule-sheet-link",
    ".rule-sheet-summary",
  ]) {
    expect(
      bodies(`.rule-sheet ${pressed}`).some((body) =>
        body.includes("min-height: 44px"),
      ),
      pressed,
    ).toBe(true);
  }
  for (const hidden of ["button", ".rule-sheet-form"]) {
    expect(
      bodies(`.rule-sheet ${hidden}`).some((body) =>
        body.includes("display: none"),
      ),
      hidden,
    ).toBe(true);
  }
});

// protects=criterion 21: a sentence, a title and a person's own value are shown as text;
// fails_when=a file of the page writes a way to parse a text as markup;
// no_claim=the sources are read as text; RuleSheet.test.tsx draws one with tags.
test("no file of the page sets HTML", () => {
  for (const source of SOURCES) {
    expect(source).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
});
