// The rules of the style sheet for the owner's page "Changes to your home"
// and for what it shares with the staff's form, read as text
// (docs/specs/m2-3-architectural-requests.md, look rules 1, 6 and 7).
import { expect, test } from "vitest";
import decisionSource from "../changeDecision.tsx?raw";
import pageSource from "./PortalChanges.tsx?raw";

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
const PRINT = SHEET.indexOf("@media print");

/** Every rule whose selector names a class of the pattern, one selector at
 * a time, and whether it stands in the block for paper. */
function rulesOf(named: RegExp) {
  return [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap((found) =>
    (found[1] ?? "")
      .split(",")
      .map((one) => ({
        selector: one.trim(),
        body: found[2] ?? "",
        paper: found.index > PRINT,
      }))
      .filter(({ selector }) => named.test(selector)),
  );
}

// protects=look rules 1, 6 and 7 and the page's own block: every rule for the page begins with the class of its `main`, and every rule for a decision with `.change-decision`; each names a class its file writes, writes no colour and makes nothing scroll; what a person wrote keeps its line breaks and can break anywhere; what can be pressed is at least 44px high; and on paper the form, the link and the buttons are not printed and a request, which is a `home-card`, is no card;
// fails_when=a rule reaches past its page, names a class nothing writes, writes a colour or declares an overflow that scrolls; the words lose their line breaks or their places to break; a least height goes; or the form, the link or a button is printed;
// no_claim=the style sheet is read as text: that the page is no wider than a window of 390, and that a link is 44px high there, is the browser file's.
test("every rule of the page of changes is the page's own", () => {
  const page = rulesOf(/\.(portal-changes|changes-[\w-]+)(?![\w-])/);
  const decision = rulesOf(/\.change-decision(?![a-z])/);
  expect(page.length).toBeGreaterThanOrEqual(10);
  expect(decision.length).toBeGreaterThanOrEqual(4);
  for (const [rules, first, source] of [
    [page, /^\.portal-changes(?![\w-])/, pageSource],
    [decision, /^\.change-decision(?![\w-])/, decisionSource],
  ] as const) {
    for (const { selector, body } of rules) {
      expect(selector).toMatch(first);
      for (const [, name = ""] of selector.matchAll(/\.([\w-]+)/g)) {
        expect(source, selector).toContain(name);
      }
      expect(body, selector).not.toMatch(/#[0-9a-f]{3}|\b(rgb|hsl)a?\(/i);
      expect(body, selector).not.toMatch(/overflow(-[xy])?:\s*(auto|scroll)/);
    }
  }
  const bodyOf = (wanted: string, paper = false) =>
    [...page, ...decision].find(
      (rule) => rule.selector === wanted && rule.paper === paper,
    )?.body ?? "";
  for (const words of [
    ".portal-changes .changes-request .changes-words",
    ".change-decision .change-decision-words",
  ]) {
    expect(bodyOf(words), words).toContain("white-space: pre-wrap");
  }
  for (const breaks of [
    ".portal-changes .changes-request",
    ".change-decision",
  ]) {
    expect(bodyOf(breaks), breaks).toContain("overflow-wrap: anywhere");
  }
  for (const pressed of [
    ".portal-changes .changes-button",
    ".portal-changes .changes-back a",
    ".portal-changes .changes-form select",
  ]) {
    expect(bodyOf(pressed), pressed).toContain("min-height: 44px");
  }
  expect(pageSource).toContain('className="home-card changes-request"');
  for (const hidden of [
    ".portal-changes .changes-form",
    ".portal-changes .changes-back",
    ".portal-changes .changes-button",
  ]) {
    expect(bodyOf(hidden, true), hidden).toContain("display: none");
  }
});
