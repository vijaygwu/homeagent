// The rules of the style sheet for a round and its open photograph
// (docs/specs/m4-7-1-inspections.md, "A round" and "A photograph"): what
// stands between the two comment lines marked for this view. The test at
// the end of `web/src/styles.test.ts` holds that each of these rules
// names the page's class, writes no colour and makes nothing scroll; this
// file holds what the rules are for.
import { expect, test } from "vitest";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
// Vitest runs in `web/`, the folder that holds `src/`.
const WEB = node.process.cwd();
const styleSheet = files.readFileSync(`${WEB}/src/styles.css`, "utf8");

const OPENING = "/* inspections: a round (w1) */";
const CLOSING = "/* end of w1 */";

/** A sheet of rules without its comments. */
function withoutComments(sheet: string): string {
  return sheet.replace(/\/\*[\s\S]*?\*\//g, "");
}

/** Every selector of a sheet of rules, each with what its rule declares:
 * a property to its value. */
function rulesOf(sheet: string): [string, Map<string, string>][] {
  return [...withoutComments(sheet).matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(
    ([, selectors = "", body = ""]) => {
      const declared = new Map<string, string>();
      for (const line of body.split(";")) {
        const colon = line.indexOf(":");
        if (colon > -1) {
          declared.set(
            line.slice(0, colon).trim(),
            line
              .slice(colon + 1)
              .trim()
              .replace(/\s+/g, " "),
          );
        }
      }
      return selectors
        .split(",")
        .map((selector): [string, Map<string, string>] => [
          selector.trim().replace(/\s+/g, " "),
          declared,
        ]);
    },
  );
}

/** The rules between the two comment lines of this view. */
function ownRules(): [string, Map<string, string>][] {
  const from = styleSheet.indexOf(OPENING);
  const to = styleSheet.indexOf(CLOSING);
  expect(from).toBeGreaterThan(-1);
  expect(to).toBeGreaterThan(from);
  return rulesOf(styleSheet.slice(from + OPENING.length, to));
}

/** What one selector of this view declares. */
function ruleOf(selector: string): Map<string, string> {
  const found = ownRules().filter(([one]) => one === selector);
  expect(found, selector).toHaveLength(1);
  return found[0]?.[1] ?? new Map();
}

// The files this view is drawn by: the five of the first piece, and the
// three the reading of the photographs gave it
// (docs/specs/m4-7-2-photograph-reading.md).
const SOURCES = [
  "Round.tsx",
  "PhotographPane.tsx",
  "AddPhotograph.tsx",
  "RecordFinding.tsx",
  "WithdrawPhotograph.tsx",
  "AgentReading.tsx",
  "Decide.tsx",
  "MarkLookedAt.tsx",
];

// The one class of this view that no rule names: the table of a round's
// photographs, which is drawn as every table in a card is, and is named
// so that it can be found.
const NO_RULE = ["inspection-photographs"];

// protects=every class a round and its photograph are drawn by is one the style sheet has a rule for, so that a class written with a slip of a letter, or one whose rule was taken out, does not leave a street beside its label, a list with its marks or a field of a sentence at a quarter of its form's width without a test saying so;
// fails_when=a file of this view writes a class that begins `inspection-` and that no rule of the style sheet names, but for the table's own, or a file of the eight is gone, or the scan finds no class at all;
// no_claim=the sources are read as text: a class put together at run time would not be seen. That a rule does what it should is the next test's for the rules that matter and the photographs' for the look.
test("every class a round is drawn by has a rule in the style sheet", () => {
  const written = new Set<string>();
  for (const name of SOURCES) {
    const source = files.readFileSync(
      `${WEB}/src/pages/inspections/${name}`,
      "utf8",
    );
    for (const [, classes = ""] of source.matchAll(/className="([^"]+)"/g)) {
      for (const one of classes.split(/\s+/)) {
        if (one.startsWith("inspection-")) {
          written.add(one);
        }
      }
    }
  }
  expect(written.size).toBeGreaterThanOrEqual(20);
  const everySelector = rulesOf(styleSheet).map(([selector]) => selector);
  const unruled = [...written]
    .filter(
      (name) =>
        !everySelector.some((selector) =>
          new RegExp(`\\.${name}(?![\\w-])`).test(selector),
        ),
    )
    .sort();
  expect(unruled).toEqual(NO_RULE);
  // The scan sees what it looks for.
  const sample = '<p className="inspection-note quiet">';
  expect(
    [...sample.matchAll(/className="([^"]+)"/g)].map(([, classes]) => classes),
  ).toEqual(["inspection-note quiet"]);
  const whole = /\.inspection-finding(?![\w-])/;
  expect(whole.test(".x .inspection-finding + .inspection-finding")).toBe(true);
  expect(whole.test(".x .inspection-finding-kind")).toBe(false);
});

// protects=what the rules of this view are for: a street stands under its label and widens nothing (look rule 15); what a person typed as a finding wraps anywhere, in a row of the list too, so that a long text with no space widens neither the table nor the pane; the sentence under the table stands in the table's card, off from the table by a line; the findings of a photograph are a list with no marks; a field of a sentence takes its form's width; no rule of this view ends as a rule Biome warns of ends; and a rule that names a class the views of the page share reaches no other view than the round's;
// fails_when=the street is not a block of its own, what was seen can no longer break inside a word, the sentence in the card loses its line or its padding or keeps a margin, the findings keep the marks or the indent of a list, a field of a sentence is narrower than its form, the cells of a row no longer begin at its top, a selector of this view ends in a bare cell, a bare label or the class of a quiet line, or a rule of this view names the quiet sentence, the row of the tools, an open form or a table's card without naming the round's view or the photograph's own element, so that it would restyle the violations' forms or the rule lines' sentence;
// no_claim=the style sheet is read as text: that a browser lays a round out so, at 1440px and at 390px, is the browser file's and the photographs'. The other declarations of these rules, sizes and margins, are judged by eye. That the frame gives its section the class `inspections-round` on a round's address is `Round.test.tsx`'s.
test("the rules of a round keep a street under its label, let a finding's text wrap, and put the sentence in the card", () => {
  const page = ".inspections-page";
  // The page's section on a round's address.
  const round = `${page}.inspections-round`;
  expect(ruleOf(`${page} .inspection-street`).get("display")).toBe("block");
  expect(ruleOf(`${page} .inspection-top`).get("vertical-align")).toBe("top");
  expect(ruleOf(`${page} .inspection-finding-seen`).get("overflow-wrap")).toBe(
    "anywhere",
  );

  const inCard = ruleOf(`${round} .table-card > .inspection-note`);
  expect(inCard.get("margin")).toBe("0");
  expect(inCard.get("padding")).toBe("12px 22px");
  expect(inCard.get("border-top")).toBe("1px solid var(--line-soft)");

  const findings = ruleOf(`${page} .inspection-findings`);
  expect(findings.get("list-style")).toBe("none");
  expect(findings.get("padding")).toBe("0");
  expect(findings.get("margin")).toBe("0");

  expect(ruleOf(`${page} .inspection-sentence`).get("justify-self")).toBe(
    "stretch",
  );
  expect(ruleOf(`${page} .inspection-sentence textarea`).get("width")).toBe(
    "100%",
  );

  // In a form the quiet sentence has the form's own gap around it, and
  // in the row of the tools it stands in line with the filter.
  expect(
    ruleOf(`${round} .inspection-form .inspection-note`).get("margin"),
  ).toBe("0");
  expect(
    ruleOf(`${round} .inspection-tools .inspection-note`).has("margin"),
  ).toBe(true);

  // Every rule of this view names the page first, or the page's section
  // on a round's address, and a class of the page's own; none ends as a
  // rule Biome warns of ends; and one that names a class the views share
  // names the round's view, or stands inside the photograph's own
  // element, so that it reaches no other view.
  const own = ownRules().map(([selector]) => selector);
  expect(own.length).toBeGreaterThanOrEqual(15);
  const bare = /(^|[\s>+~])(td|th|label)(:[\w-]+)?$/;
  const shared =
    /\.(inspection-note|inspection-tools|inspection-form|inspection-fields|inspection-pane|inspection-list|inspection-columns|table-card)(?![\w-])/;
  for (const selector of own) {
    expect(
      selector.startsWith(`${page} `) || selector.startsWith(`${round} `),
      selector,
    ).toBe(true);
    expect(/\.inspection-[\w-]+/.test(selector), selector).toBe(true);
    expect(bare.test(selector), selector).toBe(false);
    expect(/\.status$/.test(selector), selector).toBe(false);
    if (shared.test(selector)) {
      expect(
        selector.startsWith(`${round} `) ||
          selector.startsWith(`${page} .inspection-photograph `),
        selector,
      ).toBe(true);
    }
  }
  // Three rules name a shared class under the round's view, and two
  // under the photograph's element.
  expect(own.filter((selector) => shared.test(selector)).sort()).toEqual([
    `${page} .inspection-photograph .inspection-note`,
    `${page} .inspection-photograph .inspection-tools`,
    `${round} .inspection-form .inspection-note`,
    `${round} .inspection-tools .inspection-note`,
    `${round} .table-card > .inspection-note`,
  ]);
  // The checks see what they look for.
  expect(bare.test(".x td:first-child")).toBe(true);
  expect(bare.test(".x > label")).toBe(true);
  expect(bare.test(".x .inspection-top")).toBe(false);
  expect(shared.test(".x .inspection-form .y")).toBe(true);
  expect(shared.test(".x .inspection-note-of-mine")).toBe(false);
});
