// The rules of the style sheet for the Reserve plan page, and its files,
// read as text (look rules 1, 3, 6, 7 and 13;
// docs/specs/f1-reserve-fund-planner.md, criteria 27 and 34).
import { expect, test } from "vitest";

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

const FILES = import.meta.glob<string>("./*.{ts,tsx}", {
  query: "?raw",
  import: "default",
  eager: true,
});
/** The page's own files: no test and nothing the tests share. */
const PAGE = Object.entries(FILES).filter(
  ([name]) => !/\.test\.tsx?$|\/support\.tsx$/.test(name),
);

type Rule = { media: string; selectors: string[]; body: string };

/** Every rule of the sheet, each with the `@media` block it stands in. */
function rulesOf(sheet: string): Rule[] {
  const rules: Rule[] = [];
  let media = "";
  for (const [, head = "", body] of sheet.matchAll(
    /([^{}]*)(?:\{([^{}]*)\}|\{|\})/g,
  )) {
    if (body !== undefined) {
      rules.push({
        media,
        selectors: head
          .split(",")
          .map((one) => one.trim().replace(/\s+/g, " ")),
        body,
      });
    } else {
      media = /@media\s+(.+?)\s*$/.exec(head)?.[1] ?? "";
    }
  }
  return rules;
}

const RULES = rulesOf(SHEET).filter(({ selectors }) =>
  selectors.some((one) => /\.(reserve-plan|plan-)/.test(one)),
);

function body(selector: string, media = ""): string {
  return RULES.filter(
    (rule) => rule.media === media && rule.selectors.includes(selector),
  )
    .map((rule) => rule.body)
    .join("\n");
}

const OF = ".reserve-plan ";

// protects=look rules 1, 6 and 7: every rule of the page begins with its class, names a class its files write, holds no colour of its own and scrolls nothing;
// fails_when=a rule reaches another page or names a class no file writes, a colour is written out, or a part of the page scrolls by itself;
// no_claim=the sheet is read as text.
test("the page's rules are its own", () => {
  expect(RULES.length).toBeGreaterThan(50);
  const written = PAGE.map(([, source]) => source).join("\n");
  // One rule is shared, the shade that says that a row or a table goes on:
  // the look's own test holds that it is written once.
  expect(
    RULES.flatMap(({ selectors }) => selectors).filter(
      (selector) => !/^\.reserve-plan(?![\w-])/.test(selector),
    ),
  ).toEqual([".app-header.side nav"]);
  for (const { selectors, body: rule } of RULES) {
    for (const selector of selectors) {
      for (const [, name = ""] of selector.matchAll(/\.(plan-[\w-]+)/g)) {
        // The four lines and the two levels are named by their place.
        const [, kind, line] =
          /^(plan-(?:line|point|level))-(as_it_is|raise_dues|special|wait|zero|floor)$/.exec(
            name,
          ) ?? [];
        const [, size] = /^plan-lines-(large|small)$/.exec(name) ?? [];
        const found =
          size !== undefined
            ? written.includes(`name: "${size}"`) &&
              written.includes(`plan-lines-\${size.name}`)
            : kind === undefined
              ? new RegExp(`["\\s\`]${name}["\\s\`]`).test(written)
              : written.includes(`"${line}"`) &&
                (written.includes(`${kind}-\${name}`) ||
                  written.includes(name));
        expect(found, name).toBe(true);
      }
    }
    expect(rule).not.toMatch(/overflow(-x|-y)?: (auto|scroll)/);
    expect(rule).not.toMatch(/#[0-9a-f]{3,8}\b|rgb|hsl/i);
  }
});

// protects=the drawing reads without colour, and no line has the colour of a state, which would set one option above another;
// fails_when=two lines share a dash or a colour, or a line, a point or a level is green, amber or red;
// no_claim=how it looks is judged by eye.
test("each line of the drawing has its own dash and no state's colour", () => {
  const lines = ["as_it_is", "raise_dues", "special", "wait"].map((name) =>
    body(`${OF}.plan-line-${name}`),
  );
  const dashes = lines.map(
    (line) => /stroke-dasharray: ([^;]+)/.exec(line)?.[1] ?? "none",
  );
  const colours = lines.map((line) => /stroke: ([^;]+)/.exec(line)?.[1]);
  expect(new Set(dashes).size).toBe(4);
  expect(new Set(colours).size).toBe(4);
  for (const { selectors, body: rule } of RULES) {
    if (selectors.some((one) => /plan-(line|point|level)/.test(one))) {
      expect(rule).not.toMatch(/--(green|amber|red)/);
    }
  }
});

/** The contrast of two named colours, by WCAG 2: each part of a colour made
 * linear, weighed and set against the other. */
function contrast(one: string, other: string): number {
  const light = (name: string) => {
    const hex = new RegExp(`--${name}: #([0-9a-f]{6});`).exec(SHEET)?.[1] ?? "";
    expect(hex, name).not.toBe("");
    const [red = 0, green = 0, blue = 0] = [0, 2, 4].map((at) => {
      const part = Number.parseInt(hex.slice(at, at + 2), 16) / 255;
      return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  };
  const [low = 0, high = 0] = [light(one), light(other)].sort((a, b) => a - b);
  return (high + 0.05) / (low + 0.05);
}

// protects=each line of the drawing and the years under it can be seen on the page's ground and on both its washes, and the two blues are not both lines;
// fails_when=a line's colour is under 3 to 1 on a ground, or the years' is under 4.5 to 1, or a line takes the deeper blue again;
// no_claim=how far two lines are apart from one another is judged by eye.
test("the lines of the drawing stand out from the page", () => {
  const colourOf = (selector: string, property: string) =>
    new RegExp(`(?:^|[\\s;])${property}: var\\(--([a-z-]+)\\)`).exec(
      body(`${OF}${selector}`),
    )?.[1] ?? "";
  const lines = ["as_it_is", "raise_dues", "special", "wait"].map((name) =>
    colourOf(`.plan-line-${name}`, "stroke"),
  );
  expect(lines).not.toContain("primary-ink");
  for (const ground of ["page", "wash-a", "wash-b", "surface"]) {
    for (const line of lines) {
      expect(contrast(line, ground), `${line} on ${ground}`).toBeGreaterThan(3);
    }
    expect(
      contrast(colourOf(".plan-year-mark", "fill"), ground),
      `the years on ${ground}`,
    ).toBeGreaterThan(4.5);
  }
});

// protects=a small window shows the drawing made for it and paper the large one, one of the two at a time;
// fails_when=both are drawn, neither is, or paper gets the small one;
// no_claim=how large a point looks is judged by eye.
test("one of the drawing's two sizes is shown", () => {
  const shown = (name: string, media = "") =>
    /display: (\w+)/.exec(body(`${OF}.plan-lines-${name}`, media))?.[1];
  expect([shown("large"), shown("small")]).toEqual([undefined, "none"]);
  const small = "(max-width: 900px)";
  expect([shown("large", small), shown("small", small)]).toEqual([
    "none",
    "block",
  ]);
  expect([shown("large", "print"), shown("small", "print")]).toEqual([
    "block",
    "none",
  ]);
});

// protects=a small window: every field and button of the form is at least 44px high, the form is one column, and a document's words keep their lines and break anywhere;
// fails_when=one is lower, two columns are left, or a long word widens the page;
// no_claim=the widths are the browser file's.
test("a field is high enough to press, and a small window has one column", () => {
  for (const selector of [
    ".plan-box",
    "form.plan-form button",
    "form.plan-save button",
    "p.plan-open button",
    "p.plan-actions button",
    ".plan-pick",
  ]) {
    expect(body(`${OF}${selector}`), selector).toContain("min-height: 44px");
  }
  const one = "grid-template-columns: minmax(0, 1fr)";
  expect(body(`${OF}.plan-beside`, "(max-width: 1100px)")).toContain(one);
  expect(body(`${OF}.plan-pair`, "(max-width: 900px)")).toContain(one);
  for (const link of [
    ".plan-list .row-link",
    ".plan-form p > a",
    ".plan-section p > a",
    ".plan-source",
  ]) {
    expect(body(`${OF}${link}`, "(max-width: 900px)"), link).toContain(
      "min-height: 44px",
    );
  }
  const quoted = body(`${OF}.plan-section-words`);
  expect(quoted).toContain("white-space: pre-wrap");
  expect(quoted).toContain("overflow-wrap: anywhere");
});

// protects=criterion 34: on paper the plan stands without the list, the form, a button or a link that leads away, and is no card;
// fails_when=one of them is printed, the answer keeps its card, or a row is cut in two;
// no_claim=the sheet is read as text: the browser file prints a plan.
test("on paper the form, the list and the buttons are left out", () => {
  for (const hidden of [
    ".plan-page-title",
    ".plan-screen",
    ".plan-list",
    ".plan-make",
  ]) {
    expect(body(`${OF}${hidden}`, "print"), hidden).toContain("display: none");
  }
  expect(body(`${OF}.plan-answer`, "print")).toContain("box-shadow: none");
  expect(body(`${OF}.plan-sheet tr`, "print")).toContain("break-inside: avoid");
  // Every button outside the form stands in a line that is left out.
  const page = FILES["./ReservePlan.tsx"] ?? "";
  expect(page.match(/plan-screen/g)?.length).toBeGreaterThan(5);
});

// protects=criterion 27: no word of the page sets an option above another or speaks for a law, and the one that says so denies it;
// fails_when=a file of the page holds one of the words, in a sentence or in a comment, or the denying sentence is written twice;
// no_claim=the words are the spec's list: another way to say the same is for a reader to find.
test("no file of the page advises", () => {
  expect(PAGE.length).toBeGreaterThan(7);
  const denied =
    "None of these is recommended. The product does not weigh them.";
  let times = 0;
  for (const [name, source] of PAGE) {
    times += source.split(denied).length - 1;
    expect(source.replaceAll(denied, ""), name).not.toMatch(
      /recommend|\bshould\b|\bbest\b|\bbetter\b|adequate|comply|guarantee|can afford/i,
    );
    expect(source, name).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser/,
    );
  }
  expect(times).toBe(1);
});

// protects=the page does no sum of money: no amount is added, taken away, multiplied, divided, compared for the lowest or rounded in a file that draws one;
// fails_when=a `_cents` value stands beside an arithmetic sign, or a file but the drawing asks for the least or the most of anything;
// no_claim=the files are read as text: an amount under another name would not be seen. A sign turned over for "below zero" is no sum.
test("no file of the page works out an amount", () => {
  for (const [name, source] of PAGE) {
    const code = source.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
    expect(code, name).not.toMatch(
      /_?cents\)?\s*[+*/]\s|\s[+*/]\s*[\w.]*_cents/,
    );
    expect(code, name).not.toMatch(/_cents\s-\s|\s-\s[\w.]*_cents/);
    expect(code, name).not.toMatch(
      /reduce\(|toFixed\(2\)|parseFloat|Math\.round/,
    );
    if (name !== "./FundLines.tsx" && name !== "./typed.ts") {
      expect(code, name).not.toMatch(/Math\.(min|max)/);
    }
  }
});
