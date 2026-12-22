// The rules of the style sheet for the invoice inbox's tabs and for the tab
// From vendors, and its files, read as text (look rules 1, 6, 7 and 13).
import { expect, test } from "vitest";
import tabsSource from "./InboxTabs.tsx?raw";
import billSource from "./RecordBill.tsx?raw";
import returnSource from "./ReturnForm.tsx?raw";
import viewSource from "./SubmissionView.tsx?raw";
import pageSource from "./VendorSubmissions.tsx?raw";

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

const SOURCES = [billSource, returnSource, viewSource, tabsSource, pageSource];
const NAMES_IT =
  /\.(inbox-tabs|tab-count|vendor-submissions|submission-[a-z]+)(?![\w-])/;

const RULES = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
  .map(([, selectors = "", body = ""]) => ({
    selectors: selectors.split(",").map((one) => one.trim()),
    body,
  }))
  .filter(({ selectors }) => selectors.some((one) => NAMES_IT.test(one)));

/** The bodies of the rules of one selector, in the sheet's order. */
function bodies(selector: string): string[] {
  return RULES.filter(({ selectors }) => selectors.includes(selector)).map(
    ({ body }) => body,
  );
}

// protects=look rules 1, 6, 7 and 13: every rule of the tabs and of the tab's page begins with its own class, names a class its files write, writes no colour and scrolls nothing; what a vendor typed can break anywhere and a reason keeps its lines; a tab's count is what its hidden words are placed in; and neither the tabs, the choice, a button nor a form is printed;
// fails_when=a rule reaches another page or names a class no file writes, a colour is written, a long word widens the page, the hidden words of a count are placed against the page, or paper shows a control;
// no_claim=the style sheet is read as text: a page's width is a browser file's.
test("the page's rules are its own, write no colour and hold to paper", () => {
  expect(RULES.length).toBeGreaterThan(20);
  for (const { selectors, body } of RULES) {
    for (const selector of selectors) {
      expect(selector).toMatch(/^\.(inbox-tabs|vendor-submissions)(?![\w-])/);
      for (const [, name = ""] of selector.matchAll(
        /\.((?:submission|tab)-[a-z]+)/g,
      )) {
        expect(
          SOURCES.some((source) =>
            new RegExp(`className="[^"]*\\b${name}(?![\\w-])[^"]*"`).test(
              source,
            ),
          ),
          name,
        ).toBe(true);
      }
    }
    expect(body).not.toMatch(/#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\s*\(/i);
    expect(body).not.toMatch(/overflow(-x|-y)?: (auto|scroll)/);
  }
  for (const breaks of [
    ".vendor-submissions .submission-table .submission-name",
    ".vendor-submissions .submission-reason",
    ".vendor-submissions .submission-differs",
    ".vendor-submissions .submission-vendor dd",
  ]) {
    expect(bodies(breaks)[0], breaks).toContain("overflow-wrap: anywhere");
  }
  expect(bodies(".vendor-submissions .submission-reason")[0]).toContain(
    "white-space: pre-wrap",
  );
  expect(bodies(".inbox-tabs .tab-count")[0]).toContain("position: relative");
  for (const hidden of [
    ".inbox-tabs",
    ".vendor-submissions > .filters",
    ".vendor-submissions .submission-next .form-buttons",
    ".vendor-submissions .submission-next .row-form",
  ]) {
    expect(bodies(hidden).at(-1), hidden).toContain("display: none");
  }
});

// protects=criterion 13: no file of the page sets HTML;
// fails_when=one of the five files that draw writes a way to parse a text as markup;
// no_claim=the sources are read as text; the page's tests draw texts with a tag.
test("no file of the page sets HTML", () => {
  for (const source of SOURCES) {
    expect(source).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
});
