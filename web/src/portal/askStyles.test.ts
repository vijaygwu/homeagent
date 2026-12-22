// The rules of the style sheet for the owner's page "Ask a question", read
// as text (docs/specs/m4-3-homeowner-assistant.md, look rule 1).
import { expect, test } from "vitest";
import pageSource from "./PortalAsk.tsx?raw";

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

const OF_THE_PAGE = /\.(portal-ask|ask-[\w-]+)(?![\w-])/;

// protects=look rule 1 and the page's own block: every rule for the owner's page of questions begins with the class of its `main`, names a class the page writes, writes no colour and makes nothing scroll; and what a person wrote keeps its line breaks and can break anywhere;
// fails_when=a rule that names a class of the page reaches past it, names a class the page does not write, writes a colour, declares an overflow that scrolls, or the words lose their line breaks or their places to break;
// no_claim=the style sheet is read as text: that the page is no wider than a window of 390 is the browser file's.
test("every rule of the page of questions is the page's own", () => {
  const rules = [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(
    ([, selectors = "", body = ""]) =>
      selectors
        .split(",")
        .map((one) => ({ selector: one.trim(), body }))
        .filter(({ selector }) => OF_THE_PAGE.test(selector)),
  );
  expect(rules.length).toBeGreaterThanOrEqual(10);
  for (const { selector, body } of rules) {
    expect(selector).toMatch(/^\.portal-ask(?![\w-])/);
    for (const [, name = ""] of selector.matchAll(/\.([\w-]+)/g)) {
      expect(pageSource, selector).toContain(name);
    }
    expect(body, selector).not.toMatch(/#[0-9a-f]{3}|\b(rgb|hsl)a?\(/i);
    expect(body, selector).not.toMatch(/overflow(-[xy])?:\s*(auto|scroll)/);
  }
  const bodyOf = (wanted: string) =>
    rules.find(({ selector }) => selector === wanted)?.body ?? "";
  expect(bodyOf(".portal-ask .ask-list .ask-words")).toContain(
    "white-space: pre-wrap",
  );
  expect(bodyOf(".portal-ask .ask-list p")).toContain(
    "overflow-wrap: anywhere",
  );
});
