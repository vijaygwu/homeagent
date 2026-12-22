// The style sheet, read as text (docs/specs/d1-look-of-the-screens.md,
// D1-5 to D1-7): its first block names every colour, nothing after that
// block writes one, the pairs of text and ground can be read, and neither
// it nor index.html asks another origin for anything.
import { expect, test } from "vitest";
import indexHtml from "../index.html?raw";
import waitingSource from "./shell/waiting.ts?raw";
import { type Colour, RUN_STEP } from "./states";
import thingsSource from "./things.tsx?raw";

/**
 * The style sheet as the file holds it. It is read from the disk: a test
 * that imports a style sheet, with `?raw` as well, is given an empty text,
 * because Vitest leaves style sheets out. The tests run in Node, whose
 * types the screens do not have, so the two functions used are described
 * here. Vitest runs in `web/`, the folder that holds `src/`.
 */
function readStyleSheet(): string {
  type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
  const node = globalThis as unknown as {
    process: {
      cwd(): string;
      getBuiltinModule(name: "node:fs"): FileSystem;
    };
  };
  return node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8");
}

const styleSheet = readStyleSheet();

/** The style sheet without its comments. */
const SHEET = styleSheet.replace(/\/\*[\s\S]*?\*\//g, "");

/** The first block, `:root`, and everything after it. */
function parts(): { first: string; rest: string } {
  const found = /^\s*:root\s*\{([^{}]*)\}/.exec(SHEET);
  if (!found) {
    throw new Error("the style sheet does not begin with a :root block");
  }
  return { first: found[1] ?? "", rest: SHEET.slice(found[0].length) };
}

/** The values the first block names: `--page` is under `page`. */
function named(): Map<string, string> {
  const values = new Map<string, string>();
  for (const [, name, value] of parts().first.matchAll(
    /--([a-z0-9-]+)\s*:\s*([^;]+);/g,
  )) {
    values.set(name ?? "", (value ?? "").trim().replace(/\s+/g, " "));
  }
  return values;
}

/**
 * The declarations of every rule outside a media query whose list of
 * selectors holds `selector`, later ones over earlier ones.
 */
function ruleOf(selector: string, sheet = screenRules()): Map<string, string> {
  const declared = new Map<string, string>();
  for (const [, selectors, body] of sheet.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const list = (selectors ?? "").split(",").map((entry) => entry.trim());
    if (!list.includes(selector)) {
      continue;
    }
    for (const declaration of (body ?? "").split(";")) {
      const colon = declaration.indexOf(":");
      if (colon > 0) {
        declared.set(
          declaration.slice(0, colon).trim(),
          declaration
            .slice(colon + 1)
            .trim()
            .replace(/\s+/g, " "),
        );
      }
    }
  }
  return declared;
}

/** Each `@media` block of the style sheet: what it asks, and its rules. */
function mediaBlocks(): { query: string; rules: string }[] {
  const blocks: { query: string; rules: string }[] = [];
  let at = SHEET.indexOf("@media");
  while (at !== -1) {
    const open = SHEET.indexOf("{", at);
    let depth = 1;
    let end = open + 1;
    while (depth > 0 && end < SHEET.length) {
      const character = SHEET[end];
      depth += character === "{" ? 1 : character === "}" ? -1 : 0;
      end += 1;
    }
    blocks.push({
      query: SHEET.slice(at + "@media".length, open).trim(),
      rules: SHEET.slice(open + 1, end - 1),
    });
    at = SHEET.indexOf("@media", end);
  }
  return blocks;
}

/** The style sheet without its `@media` blocks: what holds on a screen. */
function screenRules(): string {
  let sheet = SHEET;
  for (const block of mediaBlocks()) {
    sheet = sheet.replace(block.rules, "");
  }
  return sheet;
}

/** The rules of the one block for paper. */
function printRules(): string {
  const blocks = mediaBlocks().filter((block) => block.query === "print");
  expect(blocks).toHaveLength(1);
  return blocks[0]?.rules ?? "";
}

// The values of the spec's table "The values", as the spec writes them.
// `--highlight` is the value `mark` had before the look, and `--shadow` the
// drawing's.
const VALUES: Record<string, string> = {
  page: "#f3f6fa",
  "wash-a": "#e8f4f1",
  "wash-b": "#e9effb",
  surface: "#ffffff",
  head: "#fafbfd",
  ink: "#13233f",
  text: "#2a3950",
  muted: "#5d6b80",
  faint: "#97a3b4",
  line: "#e3e8ef",
  "line-soft": "#eef1f6",
  primary: "#2f5fd0",
  "on-primary": "#ffffff",
  "primary-ink": "#234cae",
  "primary-tint": "#eaf0fd",
  "primary-glow": "rgba(47, 95, 208, 0.25)",
  green: "#2e8b57",
  "green-ink": "#1f6b41",
  "green-tint": "#e9f6ee",
  "amber-ink": "#8a5a0c",
  "amber-tint": "#fff4dc",
  red: "#bf3a33",
  "red-tint": "#fdecea",
  highlight: "#fff1b8",
  radius: "16px",
  shadow:
    "0 1px 2px rgba(19, 35, 63, 0.05), 0 10px 30px rgba(19, 35, 63, 0.05)",
};

// What the look needs and the table lacks, each recorded in
// docs/decision-logs/0039-d1-look-choices.md: the light in the mark's
// window, which the drawing has.
const ADDED: Record<string, string> = {
  "mark-light": "#7fb0ff",
};

// protects=every colour of the screens has one name and one place, so that a firm's own colours can be given there;
// fails_when=a value of the spec's table is missing from the first block or differs from it, a value is added there that the choices do not record, or a rule names a value the block does not hold;
// no_claim=whether a rule uses the right name for its purpose is judged by eye, from the photographs.
test("the first block names the values of the spec's table, and no other", () => {
  const values = named();
  expect(Object.fromEntries(values)).toEqual({ ...VALUES, ...ADDED });

  // The type, in the same block.
  const first = parts().first.replace(/\s+/g, " ");
  expect(first).toContain(
    'font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;',
  );
  expect(first).toContain("font-size: 15px;");

  // Every value a rule names is one of the block's, and every value of the
  // block is used by a rule.
  const used = new Set(
    [...parts().rest.matchAll(/var\(\s*--([a-z0-9-]+)\s*\)/g)].map(
      (match) => match[1],
    ),
  );
  for (const name of used) {
    expect(values.has(name ?? ""), `--${name} is named`).toBe(true);
  }
  for (const name of values.keys()) {
    expect(used.has(name), `--${name} is used`).toBe(true);
  }
});

// protects=no colour is written anywhere but in the first block;
// fails_when=a rule after the first block writes a `#` colour, a colour function or one of the words white, black, gray and grey;
// no_claim=`white-space` is a property and not a colour; `transparent`, `currentcolor` and `inherit` are not colours for this rule.
test("nothing after the first block writes a colour", () => {
  const { rest } = parts();
  // No `#` followed by a hexadecimal digit: a colour, or the start of one.
  expect(rest.match(/#[0-9a-f]/gi)).toBeNull();
  // No colour function.
  expect(
    rest.match(
      /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\s*\(/gi,
    ),
  ).toBeNull();
  // None of the four words, as a value or anywhere else: the property
  // `white-space` is the one place the letters stand.
  expect(
    rest.replace(/white-space/g, "").match(/\b(white|black|gray|grey)\b/gi),
  ).toBeNull();
  // And the comments write none either, so that a reader of the file
  // finds a colour in one place only.
  const comments = (styleSheet.match(/\/\*[\s\S]*?\*\//g) ?? []).join("\n");
  expect(comments.match(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/gi)).toBeNull();
  expect(
    comments.replace(/white-space/g, "").match(/\b(white|black|gray|grey)\b/gi),
  ).toBeNull();
});

/** The three channels of `#rrggbb`, each from 0 to 255. */
function channels(colour: string): [number, number, number] {
  const found = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(colour);
  if (!found) {
    throw new Error(`not a colour of six digits: ${colour}`);
  }
  return [
    Number.parseInt(found[1] ?? "", 16),
    Number.parseInt(found[2] ?? "", 16),
    Number.parseInt(found[3] ?? "", 16),
  ];
}

/** Relative luminance, as WCAG 2 defines it. */
function luminance(colour: string): number {
  const [red, green, blue] = channels(colour).map((channel) => {
    const share = channel / 255;
    return share <= 0.03928 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * (red ?? 0) + 0.7152 * (green ?? 0) + 0.0722 * (blue ?? 0);
}

/** The contrast of two colours, from 1 to 21. */
function contrast(text: string, ground: string): number {
  const [lighter, darker] = [luminance(text), luminance(ground)].sort(
    (left, right) => right - left,
  );
  return ((lighter ?? 0) + 0.05) / ((darker ?? 0) + 0.05);
}

// The pairs of text and ground of the spec, "The values".
const PAIRS: [string, string][] = [
  ["text", "surface"],
  ["text", "page"],
  ["ink", "surface"],
  ["ink", "page"],
  ["muted", "surface"],
  ["muted", "page"],
  ["primary", "surface"],
  ["primary", "page"],
  ["muted", "head"],
  ["muted", "line-soft"],
  ["on-primary", "primary"],
  ["primary-ink", "primary-tint"],
  ["green-ink", "green-tint"],
  ["amber-ink", "amber-tint"],
  ["red", "red-tint"],
  ["red", "surface"],
  // A link's words can stand over the shade at an edge of the row of links.
  ["text", "faint"],
  // A reason in the row of the open email of the inbox
  // (docs/specs/u5-rows-that-name-the-thing.md).
  ["muted", "primary-tint"],
  // The link in the line of a drafted report that waits.
  ["primary", "amber-tint"],
  // The link to a photograph in the box of what set its reading off
  // (docs/specs/m4-7-2-photograph-reading.md).
  ["primary", "primary-tint"],
];

// protects=every text of the screens can be read on its ground: a contrast of at least 4.5 to 1;
// fails_when=one of the pairs of the spec has a lower contrast, by the style sheet's own values;
// no_claim=the pairs are the spec's; text set on another ground than its pair's, and a sign that is not text, such as the tick, are not measured.
test.each(PAIRS)(
  "--%s on --%s has a contrast of at least 4.5 to 1",
  (text, ground) => {
    const values = named();
    const ratio = contrast(values.get(text) ?? "", values.get(ground) ?? "");
    expect(ratio).toBeGreaterThanOrEqual(4.5);
  },
);

// protects=the figure the twenty pairs are held to is the contrast WCAG 2 defines, so that 4.5 means what it says;
// fails_when=the sum of the three channels, the curve of a channel or the ratio itself is worked out otherwise;
// no_claim=three pairs whose contrast is known, none of them the style sheet's.
test("the contrast is worked out as WCAG does", () => {
  // Black on white is 21 to 1, and a colour on itself 1 to 1.
  expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
  expect(contrast("#2f5fd0", "#2f5fd0")).toBe(1);
  // A mid grey on white, a pair that is known to fall short: 4.48 to 1.
  expect(contrast("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
});

// protects=the screens ask no other origin for anything: no font, no style sheet, no script, no image;
// fails_when=the style sheet imports another, names an address that is not a `data:` one, or index.html links or loads from another host, or a font, image or icon file is put in web/;
// no_claim=what a script does when it runs is not read here; the built page is what `make check-prod` serves.
test("the style sheet and index.html name no other origin, and web/ holds no font or image", () => {
  expect(SHEET.match(/@import/gi)).toBeNull();
  expect(SHEET.match(/@font-face/gi)).toBeNull();
  for (const [address] of SHEET.matchAll(/url\(\s*["']?[^)]*\)/gi)) {
    expect(address).toMatch(/^url\(\s*["']?data:/i);
  }

  // Every address index.html names is one of this site's own.
  const addresses = [
    ...indexHtml.matchAll(
      /\b(?:src|href|action|srcset)\s*=\s*["']([^"']*)["']/gi,
    ),
  ].map((match) => match[1] ?? "");
  expect(addresses).toEqual(["/src/main.tsx"]);
  for (const address of addresses) {
    expect(address).not.toMatch(/^(?:[a-z][a-z0-9+.-]*:|\/\/)/i);
  }
  expect(indexHtml.match(/<link\b/gi)).toBeNull();
  expect(indexHtml.match(/<style\b/gi)).toBeNull();
  expect(indexHtml.match(/@import|url\(/gi)).toBeNull();
  expect(indexHtml.match(/<script\b/gi)).toHaveLength(1);

  // No font, image or icon file anywhere in web/, but for what the tools
  // write there and git ignores.
  const files = Object.keys(
    import.meta.glob([
      "/**/*.{woff,woff2,ttf,otf,eot,png,jpg,jpeg,gif,svg,ico,webp,avif,bmp}",
      "!/node_modules/**",
      "!/dist/**",
      "!/test-results/**",
      "!/playwright-report/**",
    ]),
  );
  expect(files).toEqual([]);
});

// protects=a state is drawn as the spec's table of pills says, and the parts the spec names have the look it gives them;
// fails_when=a pill's colour is not its pair of values, a heading of a column is not small and in upper case, an error is not red on its tint, the tick or the ground of the agent's coding is gone, or the keyboard's outline is not the primary colour;
// no_claim=the style sheet is read as text: that a browser draws it so is judged from the photographs.
test("the rules give the parts the look the spec names", () => {
  // The five pills. A pill with no colour named is the quiet one.
  expect(ruleOf(".pill").get("background")).toBe("var(--line-soft)");
  expect(ruleOf(".pill").get("color")).toBe("var(--muted)");
  expect(ruleOf(".pill").get("border-radius")).toBe("999px");
  expect(ruleOf(".pill.blue").get("background")).toBe("var(--primary-tint)");
  expect(ruleOf(".pill.blue").get("color")).toBe("var(--primary-ink)");
  expect(ruleOf(".pill.green").get("background")).toBe("var(--green-tint)");
  expect(ruleOf(".pill.green").get("color")).toBe("var(--green-ink)");
  expect(ruleOf(".pill.amber").get("background")).toBe("var(--amber-tint)");
  expect(ruleOf(".pill.amber").get("color")).toBe("var(--amber-ink)");
  // "In balance" and "Agrees with the books" are green by the style sheet.
  expect(ruleOf(".in-balance").get("background")).toBe("var(--green-tint)");
  expect(ruleOf(".in-balance").get("color")).toBe("var(--green-ink)");
  expect(ruleOf(".in-balance").get("border-radius")).toBe("999px");
  // The kind of an association is in upper case by the style sheet.
  expect(ruleOf(".pill.kind").get("text-transform")).toBe("uppercase");

  // A table: its headings, a row of totals, figures.
  expect(ruleOf("th").get("text-transform")).toBe("uppercase");
  expect(ruleOf("th").get("color")).toBe("var(--muted)");
  expect(ruleOf("th").get("background")).toBe("var(--head)");
  expect(ruleOf("td").get("border-bottom")).toBe("1px solid var(--line-soft)");
  expect(ruleOf("tfoot td").get("color")).toBe("var(--ink)");
  expect(ruleOf("tfoot td").get("background")).toBe("var(--head)");
  expect(ruleOf("tfoot td").get("border-top")).toBe("1px solid var(--line)");
  expect(ruleOf(".number").get("font-variant-numeric")).toBe("tabular-nums");
  // A card, and that a wide table scrolls inside it.
  expect(ruleOf(".table-card").get("border-radius")).toBe("var(--radius)");
  expect(ruleOf(".table-card").get("box-shadow")).toBe("var(--shadow)");
  expect(ruleOf(".table-card").get("background")).toBe("var(--surface)");
  expect(ruleOf(".table-card").get("overflow-x")).toBe("auto");
  expect(ruleOf(".packet-section").get("overflow-x")).toBe("auto");
  expect(ruleOf(".statement-fund").get("overflow-x")).toBe("auto");

  // Text that says what is going on, and an error.
  expect(ruleOf(".status").get("color")).toBe("var(--muted)");
  expect(ruleOf(".error").get("color")).toBe("var(--red)");
  expect(ruleOf(".error").get("background")).toBe("var(--red-tint)");

  // Buttons: on the surface with a border, and the one that acts filled.
  expect(ruleOf("button").get("background")).toBe("var(--surface)");
  expect(ruleOf("button").get("border")).toBe("1px solid var(--line)");
  expect(ruleOf("button.primary").get("background")).toBe("var(--primary)");
  expect(ruleOf("button.primary").get("color")).toBe("var(--on-primary)");
  expect(ruleOf('button[type="submit"]').get("background")).toBe(
    "var(--primary)",
  );
  // In a row of a table the button a row offers stands on the surface with
  // a border and words in the primary value, and casts no shadow: U2-21
  // holds the rest of its look below.
  expect(ruleOf("td button.primary").get("background")).toBe("var(--surface)");
  expect(ruleOf("td button.primary").get("color")).toBe("var(--primary)");
  expect(ruleOf("td button.primary").get("box-shadow")).toBe("none");

  // The agent's coding: a tick before each name, drawn and not text, and
  // what the agent read on the green tint. An email's head has no tick.
  const tick = ruleOf(".coding dt::before");
  expect(tick.get("content")).toBe('""');
  expect(tick.get("border")).toBe("solid var(--green)");
  expect(ruleOf(".coding dd").get("background")).toBe("var(--green-tint)");
  expect(ruleOf(".coding dd").get("color")).toBe("var(--green-ink)");
  expect(SHEET.match(/\.email-head[^{}]*::before/g)).toBeNull();
  // The chosen row of the inbox.
  expect(ruleOf(".emails tbody tr.chosen td").get("background")).toBe(
    "var(--primary-tint)",
  );

  // The place a person is in, in both navigations.
  expect(ruleOf('.places a[aria-current="page"]').get("background")).toBe(
    "var(--primary)",
  );
  expect(ruleOf('.tabs a[aria-current="page"]').get("color")).toBe(
    "var(--primary)",
  );

  // Where the keyboard is: every link, button, field and select.
  for (const element of ["a", "button", "input", "select", "textarea"]) {
    expect(ruleOf(`${element}:focus-visible`).get("outline")).toBe(
      "2px solid var(--primary)",
    );
  }

  // A word found by a search, and text shown as it was written.
  expect(ruleOf(".hit-snippet mark").get("background")).toBe(
    "var(--highlight)",
  );
  expect(ruleOf(".packet-note").get("white-space")).toBe("pre-wrap");
  expect(ruleOf(".document-body").get("white-space")).toBe("pre-wrap");
  expect(ruleOf(".email-body").get("white-space")).toBe("pre-wrap");
});

// protects=a drafted report is drawn as a card of the look: what a person must act on stands on the amber ground, a long text breaks and does not widen the page, the amounts a sentence rests on stand in line, and on paper the card is no card;
// fails_when=the card loses its ground, corners or shadow, the reason or the line that says why a packet cannot be made as drafted is not amber on its tint, a sentence or a name cannot break, or the card keeps its border on paper;
// no_claim=the style sheet is read as text: that a browser draws it so is judged from the photographs; the card does not scroll, so it is not in the list of what scrolls.
test("a drafted report is a card of the look, and no card on paper", () => {
  const card = ruleOf(".report-draft");
  expect(card.get("border-radius")).toBe("var(--radius)");
  expect(card.get("box-shadow")).toBe("var(--shadow)");
  expect(card.get("background")).toBe("var(--surface)");
  expect(card.get("border")).toBe("1px solid var(--line)");
  expect(card.has("overflow-x")).toBe(false);
  for (const selector of [".report-reason", ".report-since"]) {
    expect(ruleOf(selector).get("background"), selector).toBe(
      "var(--amber-tint)",
    );
    expect(ruleOf(selector).get("color"), selector).toBe("var(--amber-ink)");
  }
  for (const selector of [
    ".report-reason",
    ".statement-text",
    ".statement-rests dt",
  ]) {
    expect(ruleOf(selector).get("overflow-wrap"), selector).toBe("anywhere");
  }
  expect(ruleOf(".statement-rests dd").get("font-variant-numeric")).toBe(
    "tabular-nums",
  );
  // The buttons of a draft wrap, so that three of them fit a narrow window.
  expect(ruleOf(".report-buttons").get("flex-wrap")).toBe("wrap");

  const paper = ruleOf(".report-draft", printRules());
  expect(paper.get("box-shadow")).toBe("none");
  expect(paper.get("background")).toBe("none");
  expect(paper.get("border")).toBe("0");
  expect(paper.get("border-radius")).toBe("0");
});

// protects=the page is as wide as the window allows, on a screen and on paper, and sign-in is one card no wider than the window;
// fails_when=`main` is held to a width again, the card is wider than 380px or than the window, or the page on paper keeps a width or a padding;
// no_claim=the style sheet is read as text; the browser tests measure the page itself.
test("main is held to no width, and sign-in is a card of at most 380px", () => {
  const main = ruleOf("main");
  for (const property of [
    "width",
    "max-width",
    "inline-size",
    "max-inline-size",
  ]) {
    expect(main.has(property), `main has no ${property}`).toBe(false);
  }
  expect(ruleOf("main.signin").get("width")).toBe(
    "min(380px, calc(100% - 32px))",
  );

  const paper = printRules();
  const mainOnPaper = ruleOf("main", paper);
  expect(mainOnPaper.get("max-width")).toBe("none");
  expect(mainOnPaper.get("padding")).toBe("0");
  expect(mainOnPaper.has("width")).toBe(false);
});

// protects=on paper there is no navigation, a card is not a card, and nothing scrolls, so that a wide table is not cut off; a packet prints as it did;
// fails_when=the header or the tabs print, a card keeps its ground, border, corners or shadow, the page keeps its washes, something that scrolls on a screen still does, or one of the packet's own rules for paper is gone;
// no_claim=the style sheet is read as text; the browser test reads what a browser makes of it for a packet.
test("on paper nothing of the navigation shows, no card is a card and nothing scrolls", () => {
  const paper = printRules();
  expect(ruleOf("header.app-header", paper).get("display")).toBe("none");
  // The header is named with each class a rule lays it out by on a screen:
  // a rule that names fewer would be outranked, and the header would print.
  const laidOut = [...screenRules().matchAll(/([^{}]+)\{[^{}]*\}/g)]
    .flatMap(([, selectors]) => (selectors ?? "").split(","))
    .map((selector) => selector.trim())
    .filter((selector) => /^\.app-header(\.[a-z-]+)*$/.test(selector));
  expect([...new Set(laidOut)].sort()).toEqual([
    ".app-header",
    ".app-header.side",
    ".app-header.top",
  ]);
  for (const selector of laidOut) {
    expect(ruleOf(`header${selector}`, paper).get("display"), selector).toBe(
      "none",
    );
  }
  expect(ruleOf("nav.tabs", paper).get("display")).toBe("none");
  expect(ruleOf("body", paper).get("background")).toBe("none");

  // Every element that scrolls sideways on a screen, read from the rules
  // themselves, has `overflow: visible` on paper.
  const scrolling = new Set<string>();
  for (const [, selectors, body] of screenRules().matchAll(
    /([^{}]+)\{([^{}]*)\}/g,
  )) {
    if (/overflow(-x)?\s*:\s*(auto|scroll)/.test(body ?? "")) {
      for (const selector of (selectors ?? "").split(",")) {
        scrolling.add(selector.trim());
      }
    }
  }
  expect([...scrolling].sort()).toEqual([
    ".inbox-list",
    ".packet-section",
    ".statement-fund",
    ".table-card",
    ".tabs",
  ]);
  for (const selector of scrolling) {
    if (selector === ".tabs") {
      // The tabs are not shown at all.
      continue;
    }
    const card = ruleOf(selector, paper);
    expect(card.get("overflow"), selector).toBe("visible");
    expect(card.get("box-shadow"), selector).toBe("none");
    expect(card.get("background"), selector).toBe("none");
    expect(card.get("border"), selector).toBe("0");
    expect(card.get("border-radius"), selector).toBe("0");
  }

  // The packet's own rules for paper do what they did.
  expect(ruleOf(".board-packet p.page-links", paper).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".board-packet .print-button", paper).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".board-packet .newer-version", paper).get("display")).toBe(
    "none",
  );
  expect(
    ruleOf(
      ".board-packet .packet-section:not(.packet-note-section) > h2",
      paper,
    ).get("break-before"),
  ).toBe("page");
  expect(ruleOf(".board-packet tr", paper).get("break-inside")).toBe("avoid");
});

// protects=U2-21 and the look's rule for a button in a row: "Approve" and "Pay" look like buttons and not like the pill of the status beside them: on the surface, with a border and words in the primary value and corners of 10px, filled under the pointer, and never on a tint, which is the ground of a pill; and a pill has no border and is fully round;
// fails_when=a row's acting button stands on a tint again, loses its border or its corners, is not filled under the pointer, or any rule of a button in a row names a tint; a pill gains a border or loses its round ends;
// no_claim=the style sheet is read as text: that a browser draws it so is judged from the photographs of the bills and of the owners.
test("a row's acting button is a button on the surface, and a pill has no border", () => {
  const button = ruleOf("td button.primary");
  expect(button.get("background")).toBe("var(--surface)");
  expect(button.get("border-color")).toBe("var(--primary)");
  expect(button.get("color")).toBe("var(--primary)");
  expect(button.get("border-radius")).toBe("10px");
  expect(button.get("box-shadow")).toBe("none");
  // The border itself is every button's: one pixel, solid.
  expect(ruleOf("button").get("border")).toBe("1px solid var(--line)");
  // Under the pointer it is filled, unless it is disabled.
  const under = ruleOf("td button.primary:hover:enabled");
  expect(under.get("background")).toBe("var(--primary)");
  expect(under.get("color")).toBe("var(--on-primary)");
  // No rule of a button in a row of a table names a tint.
  const inARow = [...screenRules().matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter(
    ([, selectors]) =>
      (selectors ?? "")
        .split(",")
        .some((selector) => /^td button\b/.test(selector.trim())),
  );
  expect(inARow.length).toBeGreaterThanOrEqual(3);
  for (const [, selectors, body] of inARow) {
    expect(body, selectors).not.toMatch(/-tint\b/);
  }

  // A pill: a tint for its ground, fully round, and no border of any kind.
  for (const selector of [
    ".pill",
    ".pill.blue",
    ".pill.green",
    ".pill.amber",
    ".pill.red",
    ".pill.kind",
    ".in-balance",
  ]) {
    const pill = ruleOf(selector);
    for (const property of pill.keys()) {
      expect(
        property.startsWith("border") && property !== "border-radius",
        `${selector} declares ${property}`,
      ).toBe(false);
    }
  }
  expect(ruleOf(".pill").get("border-radius")).toBe("999px");
  expect(ruleOf(".pill.blue").get("background")).toBe("var(--primary-tint)");
});

// protects=U2-21 and packet rule 2: a trial balance stands in groups, each with a heading in the ink and a row of subtotals on the head's ground, by rules of its own that name the trial balance, and the rules a statement is drawn with, which a board packet of version 1 uses, are as they were;
// fails_when=the heading or the subtotal of a group has not the look of a balance sheet's section, a rule for a group does not name `.trial-balance`, or a rule that names `.statement` has changed;
// no_claim=the style sheet is read as text; statementTables.tsx is not read here: its own tests hold what it draws.
test("a trial balance's groups have rules of their own, and a statement's are as they were", () => {
  expect(ruleOf(".trial-balance .group-heading th").get("color")).toBe(
    "var(--ink)",
  );
  const subtotal = ruleOf(".trial-balance .group-total td");
  expect(subtotal.get("background")).toBe("var(--head)");
  expect(subtotal.get("color")).toBe("var(--ink)");
  expect(subtotal.get("font-weight")).toBe("600");
  // Every rule that names a group's row names the trial balance.
  const selectors = [...screenRules().matchAll(/([^{}]+)\{[^{}]*\}/g)]
    .flatMap(([, list]) => (list ?? "").split(","))
    .map((selector) => selector.trim());
  const ofGroups = selectors.filter((selector) =>
    /\.group-(heading|total)\b/.test(selector),
  );
  expect(ofGroups).toEqual([
    ".trial-balance .group-heading th",
    ".trial-balance .group-total td",
  ]);

  // The statement's rules, as they were before this piece: every rule
  // whose selectors name the class `statement` itself, with what it
  // declares.
  const ofStatements = [...screenRules().matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter(([, list]) =>
      (list ?? "")
        .split(",")
        .some((selector) => /\.statement(?![\w-])/.test(selector)),
    )
    .map(([, list, body]) => [
      (list ?? "").trim().replace(/\s+/g, " "),
      (body ?? "").trim().replace(/\s+/g, " "),
    ]);
  expect(ofStatements).toEqual([
    [".statement .column-group", "text-align: center;"],
    [".statement .section-heading th", "color: var(--ink);"],
    [
      ".statement .subtotal td",
      "background: var(--head); font-weight: 600; color: var(--ink);",
    ],
  ]);
});

// protects=U2-21 and look rule 7: the new cards of the two pages are no cards on paper, a printed trial balance holds no entries and no link to another month, its month is drawn as its words and an account's name as words;
// fails_when=a new card that does not scroll is missing from the block for paper, the row of entries or a link to another month is displayed on paper, the month's field keeps its border or its arrow, an account's name keeps a button's weight or colour, or a rule for paper names its element less closely than the rule that lays it out on a screen;
// no_claim=the style sheet is read as text; the browser test reads what a browser makes of it for a trial balance with an account open.
test("on paper the new cards are no cards, and a trial balance holds no entries and no link to a month", () => {
  const paper = printRules();
  // The cards this piece adds, none of which scrolls: the three figures
  // of the bills, a cash account's card, and the panel of an account's
  // entries.
  for (const selector of [".bill-figures", ".cash-card", ".entries-panel"]) {
    const onScreen = ruleOf(selector);
    expect(onScreen.get("border"), selector).toBe("1px solid var(--line)");
    expect(onScreen.get("background"), selector).toBe("var(--surface)");
    expect(/^(auto|scroll)$/.test(onScreen.get("overflow-x") ?? "")).toBe(
      false,
    );
    const card = ruleOf(selector, paper);
    expect(card.get("box-shadow"), selector).toBe("none");
    expect(card.get("background"), selector).toBe("none");
    expect(card.get("border"), selector).toBe("0");
    expect(card.get("border-radius"), selector).toBe("0");
  }

  // The row of entries and the two links are not displayed.
  expect(ruleOf(".trial-balance .entries-row", paper).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".filters .month-link", paper).get("display")).toBe("none");
  // The month's field is drawn as its words: no border, no arrow.
  const month = ruleOf(".filters .month-select", paper);
  expect(month.get("appearance")).toBe("none");
  expect(month.get("border")).toBe("0");
  expect(month.get("padding")).toBe("0");
  expect(month.get("background")).toBe("none");
  // An account's name is drawn as words.
  const name = ruleOf(".trial-balance .account-name", paper);
  expect(name.get("color")).toBe("inherit");
  expect(name.get("font-weight")).toBe("inherit");

  // Each of those rules names its element at least as closely as every
  // rule that lays the element out on a screen: as many classes, and it
  // stands later in the sheet.
  const classes = (selector: string) => (selector.match(/\./g) ?? []).length;
  const onScreen = [...screenRules().matchAll(/([^{}]+)\{[^{}]*\}/g)]
    .flatMap(([, list]) => (list ?? "").split(","))
    .map((selector) => selector.trim());
  for (const [tail, forPaper] of [
    [".entries-row", ".trial-balance .entries-row"],
    [".month-link", ".filters .month-link"],
    [".month-select", ".filters .month-select"],
    [".account-name", ".trial-balance .account-name"],
  ] as const) {
    for (const selector of onScreen.filter((entry) => entry.includes(tail))) {
      expect(
        classes(forPaper),
        `${forPaper} against ${selector}`,
      ).toBeGreaterThanOrEqual(classes(selector.replace(/\s*>\s*td$/, "")));
    }
  }
  // The block for paper stands after every rule for a screen.
  expect(styleSheet.indexOf("@media print")).toBeGreaterThan(
    styleSheet.lastIndexOf(".trial-balance .entries-row > td"),
  );
});

/** The layers of a `background`, in the order they are listed: the value
 * cut at each comma that stands outside a pair of brackets. */
function layersOf(background: string): string[] {
  const layers: string[] = [];
  let depth = 0;
  let layer = "";
  for (const character of background) {
    depth += character === "(" ? 1 : character === ")" ? -1 : 0;
    if (character === "," && depth === 0) {
      layers.push(layer.trim());
      layer = "";
    } else {
      layer += character;
    }
  }
  return [...layers, layer.trim()];
}

// protects=C1-16 and the look's rule for the row of links: below 900px the row shows that it goes on, by a shade at each edge that stays there and a cover over each that moves with the links, made of the faint value and the header's ground and of nothing else; in a wide window the row has no background at all;
// fails_when=the row's backgrounds are missing below 900px or stand outside that block, a cover is listed after its shade or does not move with the links, a shade does not stay at its edge, is wider or narrower than 12px, is as tall as its cover or taller, or repeats, a named value other than --surface and --faint is used, or the header's ground is no longer --surface;
// no_claim=the style sheet is read as text; the browser test reads what a browser makes of it, and how the shade looks is judged from two photographs.
test("the row of links has its shades and covers below 900px, and nowhere else", () => {
  const row = ".app-header.side nav";
  const small = mediaBlocks().filter(
    (block) => block.query === "(max-width: 900px)",
  );
  expect(small).toHaveLength(1);
  const background = ruleOf(row, small[0]?.rules ?? "").get("background") ?? "";

  // Four layers. The covers come first, so they are drawn on top: each a
  // gradient of the header's own ground, which moves with the links. Then
  // the shades: the faint value at the edge, fading to nothing, which stay.
  // Each is 12px wide and not repeated. A cover is as tall as the row, and
  // a shade a pixel short of the row's top and of its foot, so that a row
  // which is not a whole number of pixels tall leaves no hairline of a
  // shade under its cover.
  expect(layersOf(background)).toEqual([
    "linear-gradient(var(--surface), var(--surface)) left center / 12px 100% no-repeat local",
    "linear-gradient(var(--surface), var(--surface)) right center / 12px 100% no-repeat local",
    "linear-gradient(to right, var(--faint), transparent) left center / 12px calc(100% - 2px) no-repeat scroll",
    "linear-gradient(to left, var(--faint), transparent) right center / 12px calc(100% - 2px) no-repeat scroll",
  ]);
  // The two values it names, and no other.
  const namedValues = [...background.matchAll(/var\(\s*--([a-z0-9-]+)\s*\)/g)]
    .map((found) => found[1])
    .sort();
  expect([...new Set(namedValues)]).toEqual(["faint", "surface"]);
  // The cover is the ground the header stands on, so it hides the shade.
  expect(ruleOf(".app-header").get("background")).toBe("var(--surface)");

  // Only inside that block: on a wide screen, in every other block and on
  // paper the row has no background of its own.
  const elsewhere = [
    screenRules(),
    ...mediaBlocks()
      .filter((block) => block.query !== "(max-width: 900px)")
      .map((block) => block.rules),
  ];
  expect(elsewhere.length).toBeGreaterThanOrEqual(4);
  for (const sheet of elsewhere) {
    for (const selector of [row, ".places", "nav", "nav.places"]) {
      const properties = [...ruleOf(selector, sheet).keys()];
      expect(
        properties.filter((property) => property.startsWith("background")),
        selector,
      ).toEqual([]);
    }
  }
  // And it is written once.
  expect(SHEET.match(/background-attachment|\blocal\b/g)).toHaveLength(3);
  expect(SHEET.match(/var\(--faint\),\s*transparent/g)).toHaveLength(2);
});

/** Every rule of a sheet whose list of selectors matches `pattern`: its
 * selectors and its body. */
function rulesNaming(pattern: RegExp, sheet: string): [string, string][] {
  return [...sheet.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .map(([, selectors, body]): [string, string] => [
      (selectors ?? "").trim().replace(/\s+/g, " "),
      body ?? "",
    ])
    .filter(([selectors]) => pattern.test(selectors));
}

// The header of an association and what the list of the associations
// gained, as the style sheet names them.
const IN_VIEW =
  /\.association-header|\.header-fact|\.header-status|\.list-note|\.association-search|\.associations-page|button\.sort|\.sort-arrow/;

// protects=U1-15 and look rule 7: on paper the header of an association prints its name alone and, on a board packet's page, nothing; on a screen it wraps and does not scroll; it and the list write no colour and name no value the look did not have; and nothing of them stands in the block for windows under 900px;
// fails_when=a child of the header other than its heading is printed, the header is printed on a packet's page, the rule for paper names the header less closely than the rule for the screen, the header scrolls or does not wrap, one of its rules or of the list's names another value than the quiet ink or gives the header a ground, a rule for the header or the list's table stands in a block for small windows, or the packet's rules for its line of links changed;
// no_claim=the style sheet is read as text; the browser test reads what a browser makes of it on paper and at 390 by 844, and how the header looks is judged from the photographs.
test("the header of an association prints its name alone, wraps and does not scroll, and names no new value", () => {
  const paper = printRules();
  // On paper: every child of the header but its heading is not displayed,
  // and on a board packet's page the header itself is not.
  expect(ruleOf(".association-header > :not(h2)", paper).get("display")).toBe(
    "none",
  );
  expect(
    ruleOf(
      ".shell-content:has(.board-packet) > .association-header",
      paper,
    ).get("display"),
  ).toBe("none");
  // Those three, and no other rule for paper: the name is printed as it is.
  expect(rulesNaming(IN_VIEW, paper).map(([selectors]) => selectors)).toEqual([
    ".association-header > :not(h2)",
    ".shell-content:has(.board-packet) > .association-header",
    ".shell-content:has(.inspections-page.inspections-letter) > .association-header",
  ]);
  // Each names its element at least as closely as a rule that lays a part
  // of the header out on a screen: no such rule sets `display` on a child.
  for (const [selectors, body] of rulesNaming(
    /\.association-header\s*>|\.header-fact|\.header-status/,
    screenRules(),
  )) {
    expect(body, selectors).not.toMatch(/\bdisplay\s*:/);
  }

  // On a screen the header is one row that wraps, a long name breaks, and
  // nothing of it scrolls.
  const header = ruleOf(".association-header");
  expect(header.get("display")).toBe("flex");
  expect(header.get("flex-wrap")).toBe("wrap");
  expect(ruleOf(".association-header h2").get("overflow-wrap")).toBe(
    "anywhere",
  );
  const onScreen = rulesNaming(IN_VIEW, screenRules());
  expect(onScreen.length).toBeGreaterThanOrEqual(8);
  for (const [selectors, body] of onScreen) {
    expect(body, selectors).not.toMatch(/overflow(-[xy])?\s*:/);
    expect(body, selectors).not.toMatch(/white-space\s*:\s*nowrap/);
  }

  // The quiet ink is the one value they name, and the header has no ground:
  // no pair of text and ground is added to those the look holds.
  const values = new Set(
    onScreen.flatMap(([, body]) =>
      [...body.matchAll(/var\(\s*--([a-z0-9-]+)\s*\)/g)].map(
        (found) => found[1],
      ),
    ),
  );
  expect([...values]).toEqual(["muted"]);
  for (const [selectors, body] of onScreen) {
    if (!selectors.includes("button.sort")) {
      expect(body, selectors).not.toMatch(/background/);
    }
  }
  expect(ruleOf("th button.sort").get("background")).toBe("none");
  // The list's quiet lines: 13px, in the quiet ink.
  expect(ruleOf(".list-note").get("font-size")).toBe("13px");
  expect(ruleOf(".list-note").get("color")).toBe("var(--muted)");

  // Nothing of the header or of the list stands in a block for a small
  // window: the header wraps by itself, and the table scrolls in its card.
  const small = mediaBlocks().filter((block) => block.query !== "print");
  expect(small.length).toBeGreaterThanOrEqual(3);
  for (const block of small) {
    expect(rulesNaming(IN_VIEW, block.rules), block.query).toEqual([]);
    expect(rulesNaming(/\.associations\b/, block.rules), block.query).toEqual(
      [],
    );
  }

  // The packet's rules for its line of links are as they were.
  expect(ruleOf(".board-packet > .page-links").get("margin")).toBe("0 0 14px");
  expect(ruleOf(".board-packet > h1 + .page-links").get("margin-top")).toBe(
    "2px",
  );
  expect(ruleOf(".board-packet p.page-links", paper).get("display")).toBe(
    "none",
  );
});

// protects=a preparation of a close is drawn as a card of the look: what a person must act on stands on the amber ground, a problem of the books breaks and does not widen the page, the steps are a part of the card and still scroll inside it, and on paper the card is no card;
// fails_when=the card loses its ground, corners or shadow, the reason is not amber on its tint, the detail under "The books tie" cannot break, the steps inside the card are drawn as a card of their own, the buttons cannot wrap, or the card or the rule over its steps keeps a border on paper;
// no_claim=the style sheet is read as text: that a browser draws it so is judged from the photographs; the card does not scroll, so it is not in the list of what scrolls.
test("a preparation of a close is a card of the look, and no card on paper", () => {
  const card = ruleOf(".close-preparation");
  expect(card.get("border-radius")).toBe("var(--radius)");
  expect(card.get("box-shadow")).toBe("var(--shadow)");
  expect(card.get("background")).toBe("var(--surface)");
  expect(card.get("border")).toBe("1px solid var(--line)");
  // The card itself does not scroll sideways: the steps inside it do.
  expect(card.has("overflow-x")).toBe(false);
  expect(card.get("overflow")).toBe("hidden");
  const steps = ruleOf(".close-preparation .table-card");
  expect(steps.get("border")).toBe("0");
  expect(steps.get("border-radius")).toBe("0");
  expect(steps.get("box-shadow")).toBe("none");
  expect(steps.get("background")).toBe("none");
  expect(steps.has("overflow")).toBe(false);
  expect(steps.has("overflow-x")).toBe(false);

  expect(ruleOf(".close-reason").get("background")).toBe("var(--amber-tint)");
  expect(ruleOf(".close-reason").get("color")).toBe("var(--amber-ink)");
  for (const selector of [".close-reason", ".close-detail"]) {
    expect(ruleOf(selector).get("overflow-wrap"), selector).toBe("anywhere");
  }
  // The detail stands in a heading cell, which does not wrap by itself.
  expect(ruleOf(".close-detail").get("white-space")).toBe("normal");
  expect(ruleOf(".close-lines dd").get("font-variant-numeric")).toBe(
    "tabular-nums",
  );
  // The two buttons, and the numbers of the lines, wrap in a narrow window.
  expect(ruleOf(".close-buttons").get("flex-wrap")).toBe("wrap");
  expect(ruleOf(".close-lines").get("flex-wrap")).toBe("wrap");
  expect(ruleOf(".close-head").get("flex-wrap")).toBe("wrap");

  const paper = ruleOf(".close-preparation", printRules());
  expect(paper.get("overflow")).toBe("visible");
  expect(paper.get("box-shadow")).toBe("none");
  expect(paper.get("background")).toBe("none");
  expect(paper.get("border")).toBe("0");
  expect(paper.get("border-radius")).toBe("0");
  // Named as closely as the rule that draws the steps inside their card,
  // so that the rule over them is not printed.
  expect(
    ruleOf(".close-preparation .table-card", printRules()).get("border-top"),
  ).toBe("0");
});

// protects=U3-14: the fifth pill is red on the two values an error has, a step of a run stands on the pair of its state's colour as a pill does, by the one table of states, with a sign of that colour, and a command's name under its phrase is small, quiet and never broken over two lines;
// fails_when=`.pill.red` names another ground or other words or gains a border, a step that waits is left on the blue tint, a rejected step stands on amber or a flagged one on the quiet ground, a step's result names another pair than the pill of its state's colour, the sign of a step that waits or was rejected keeps another state's colour, or `.command-name` may wrap or is not muted;
// no_claim=the style sheet is read as text and the colours of a step's state are read from `states.ts`: that a browser draws them so is judged from the photographs. The contrast of the two pairs is held by the test of the pairs, as it was.
test("a red pill, a step's tint by its state's colour, and a command's name on one line", () => {
  // The pair of each colour is the pill's own: its ground and its words.
  const pairOf = (colour: Colour) => {
    // A pill with no colour named is the quiet one.
    const pill = ruleOf(colour === "grey" ? ".pill" : `.pill.${colour}`);
    return [pill.get("background"), pill.get("color")];
  };
  expect(pairOf("red")).toEqual(["var(--red-tint)", "var(--red)"]);
  for (const property of ruleOf(".pill.red").keys()) {
    expect(["background", "color"], property).toContain(property);
  }
  // The five pairs, each of two values of the first block and no other.
  expect(
    (["amber", "blue", "green", "grey", "red"] as const).map(pairOf),
  ).toEqual([
    ["var(--amber-tint)", "var(--amber-ink)"],
    ["var(--primary-tint)", "var(--primary-ink)"],
    ["var(--green-tint)", "var(--green-ink)"],
    ["var(--line-soft)", "var(--muted)"],
    ["var(--red-tint)", "var(--red)"],
  ]);

  // A step: the four states of the table, each on its colour's pair.
  expect(Object.keys(RUN_STEP).sort()).toEqual([
    "done",
    "flagged",
    "rejected",
    "waiting",
  ]);
  for (const [state, { colour }] of Object.entries(RUN_STEP)) {
    const result = ruleOf(`.step.${state} .step-result`);
    expect([result.get("background"), result.get("color")], state).toEqual(
      pairOf(colour),
    );
  }
  // Written out, so that a table that changed is seen here too.
  expect(ruleOf(".step.done .step-result").get("background")).toBe(
    "var(--green-tint)",
  );
  expect(ruleOf(".step.done .step-result").get("color")).toBe(
    "var(--green-ink)",
  );
  for (const state of ["waiting", "flagged"]) {
    const result = ruleOf(`.step.${state} .step-result`);
    expect(result.get("background"), state).toBe("var(--amber-tint)");
    expect(result.get("color"), state).toBe("var(--amber-ink)");
  }
  expect(ruleOf(".step.rejected .step-result").get("background")).toBe(
    "var(--line-soft)",
  );
  expect(ruleOf(".step.rejected .step-result").get("color")).toBe(
    "var(--muted)",
  );
  // No rule of a step's result names the blue pair any more, and the rule
  // every step has names no colour of its own.
  const ofAStep = [...screenRules().matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter(
    ([, selectors]) => /\.step-result\b/.test(selectors ?? ""),
  );
  expect(ofAStep).toHaveLength(4);
  for (const [, selectors, body] of ofAStep) {
    expect(body, selectors).not.toMatch(/--primary/);
  }
  expect(ruleOf(".step .step-result").has("background")).toBe(false);
  expect(ruleOf(".step .step-result").has("color")).toBe(false);

  // The signs: green unless the state says otherwise.
  expect(ruleOf(".step-sign").get("stroke")).toBe("var(--green)");
  expect(ruleOf(".step-sign.waiting").get("stroke")).toBe("var(--amber-ink)");
  expect(ruleOf(".step-sign.flagged").get("stroke")).toBe("var(--amber-ink)");
  expect(ruleOf(".step-sign.rejected").get("stroke")).toBe("var(--muted)");

  // A command's name as stored, under its phrase in the Audit log.
  const name = ruleOf(".command-name");
  expect(name.get("color")).toBe("var(--muted)");
  expect(name.get("white-space")).toBe("nowrap");
  expect(name.get("display")).toBe("block");
});

// --- The money pages (docs/specs/u6-money-pages.md, U6-17) -------------------

/**
 * The digest of a text, by Node's own hash, reached as this file reaches
 * the disk: the screens have no types of Node and take no dependency for
 * it.
 */
function digestOf(text: string): string {
  type Hash = { update(data: string): Hash; digest(encoding: "hex"): string };
  type Crypto = { createHash(name: "sha256"): Hash };
  const node = globalThis as unknown as {
    process: { getBuiltinModule(name: "node:crypto"): Crypto };
  };
  return node.process
    .getBuiltinModule("node:crypto")
    .createHash("sha256")
    .update(text)
    .digest("hex");
}

/**
 * The whole style sheet, block by block: the rules outside every `@media`
 * block, under no query, and then each `@media` block under its own: the
 * block for paper and the three blocks for a small window, which
 * `screenRules()` and `printRules()` leave out.
 */
function everyBlock(): { query: string; rules: string }[] {
  return [{ query: "", rules: screenRules() }, ...mediaBlocks()];
}

/**
 * Every rule of the whole style sheet a selector of which matches `names`,
 * each as one line: the query of the block it stands in, the selectors
 * that match, and what the rule declares, white space aside. A selector of
 * such a rule that does not match is left out, so that a class of another
 * page may join or leave a list without changing a line.
 */
function heldRules(names: RegExp): string[] {
  const held: string[] = [];
  for (const block of everyBlock()) {
    for (const [, selectors, body] of block.rules.matchAll(
      /([^{}]+)\{([^{}]*)\}/g,
    )) {
      const naming = (selectors ?? "")
        .split(",")
        .map((selector) => selector.trim().replace(/\s+/g, " "))
        .filter((selector) => names.test(selector));
      if (naming.length > 0) {
        held.push(
          `${block.query === "" ? "every window" : `@media ${block.query}`} | ${naming.join(", ")} | ${(body ?? "").trim().replace(/\s+/g, " ")}`,
        );
      }
    }
  }
  return held;
}

// The rules a board packet of content_version 1 and the close desk are
// drawn by that name a class of their own, in four groups. A class is
// named exactly: `.statement` is not `.statement-fund`, and
// `.statement-kind`, `.statement-text` and `.statement-rests` are the
// drafted reports' and are none of these. Each digest was taken from the
// style sheet of the commit the branch of u6 was cut from, ec01e7e, before
// that piece's first edit to it.
const HELD: [string, RegExp, number, string][] = [
  [
    "a statement",
    /\.(statement|statement-fund|statement-scope|statement-note)(?![\w-])/,
    17,
    "b7972f37fa65022fef408e7552e54111669ac6cce06c011fd178ac6dbbdd5733",
  ],
  [
    "a verdict",
    /\.in-balance(?![\w-])/,
    3,
    "2b3fff1b9a5c488d209879d36a725075772b9e82c12eb08bfab4c9bc5216f75b",
  ],
  [
    "a packet's own page",
    /\.(board-packet|packet-cover|packet-title|packet-section|packet-note-section|packet-note|packet-summary|newer-version)(?![\w-])|\[aria-label="Payments made"\]/,
    30,
    "300ebf4be5bcb96a84f57af79ee2611c8dece35a27d16875d4ce010525a144e6",
  ],
  [
    "what the close desk shares",
    /\.(bank-table|reconciliation-summary)(?![\w-])/,
    9,
    "12f68fa2feaca508238cf684dfa89b7bb6e63cb970dc555db28427d9857cf5ec",
  ],
];

// protects=U6-17 and packet rule 2: a board packet of content_version 1 and the close desk are drawn as they were: no rule that names a class of a statement, the verdict's class, a class of a packet's own page, a packet's table "Payments made" or one of the two classes the close desk shares with the Bank page has changed what it declares, in any window or on paper, and no rule that names one was added or taken out;
// fails_when=a declaration of such a rule is changed, added or taken out, a rule that names one of those classes is added anywhere in the style sheet, a small window's block among it, or taken out, or one of those selectors leaves its rule or is worded otherwise;
// no_claim=the style sheet is read as text; a class of another page may join or leave a list of such a rule without failing this; the rules every page shares, the ground, headings, links, buttons and the rules of every table, are not held here: packet rule 2, the read of the style sheet's diff at a merge and the packet's photographs hold them; a piece that changes what a card declares brings a digest to its change and says so.
test.each(HELD)(
  "the rules that name %s are as they were",
  (_group, names, count, digest) => {
    const held = heldRules(names);
    const read = `\n${held.join("\n")}\n`;
    // The text that was read is the message, rule by rule.
    expect(held.length, read).toBe(count);
    expect(digestOf(held.join("\n")), read).toBe(digest);
  },
);

// The classes the money pages add to the screens, each of which a rule of
// the style sheet names. `bank-page` and `statements-page` are the classes
// of the two pages' own sections, which every rule of the piece begins
// with.
const MONEY_PAGES = /^\.(bank-page|statements-page)(?![\w-])/;
const MONEY_CLASSES = [
  "sheet",
  "sheet-head",
  "sheet-line",
  "sheet-note",
  "sheet-section",
  "sheet-subtotal",
  "sheet-total",
  "sheet-text",
  "sheet-tabs",
  "hang",
  "sum-card",
  "sum-verdict",
  "list-count",
  "line-counts",
  "proof",
  "reconciled-by",
  "review",
  "review-line",
  "review-payments",
  "review-action",
  "review-confirm",
];
const NAMES_A_MONEY_CLASS = new RegExp(
  `\\.(${MONEY_CLASSES.join("|")})(?![\\w-])`,
);

/** Every selector of a sheet of rules, each with what its rule declares. */
function selectorsOf(sheet: string): [string, string][] {
  return [...sheet.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(
    ([, selectors, body]) =>
      (selectors ?? "")
        .split(",")
        .map((selector): [string, string] => [
          selector.trim().replace(/\s+/g, " "),
          (body ?? "").trim().replace(/\s+/g, " "),
        ]),
  );
}

// protects=U6-17 and packet rule 2: every rule the money pages add begins with the class of one of the two pages' own sections, so that none reaches a board packet or the close desk; none of them names a class a packet or the close desk is drawn by; none stands in a block for a small window; none writes a colour; and no rule of the style sheet names the owners' wrapper, which is no card any more;
// fails_when=a selector that names `.sheet` or another class of the piece does not begin with `.bank-page` or `.statements-page`, a selector that begins with one of the two names `.statement`, `.in-balance`, a class of a packet's own page or one of the close desk's two, a rule of the piece stands in a block for windows under 1100px, 900px or 480px, a class of the list has no rule, or a selector names `.statement-receivables`;
// no_claim=the style sheet is read as text; the list of the piece's classes is written out here, and a class a later piece adds to the two pages is added to it.
test("every rule of the money pages begins with its page's class, and names no class of a packet", () => {
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector]) => ({
      query: block.query,
      selector,
    })),
  );
  // Every selector that names a class of the piece begins with a page's
  // class, and every class of the list is named by a rule.
  const ofThePiece = everywhere.filter(
    ({ selector }) =>
      NAMES_A_MONEY_CLASS.test(selector) || MONEY_PAGES.test(selector),
  );
  expect(ofThePiece.length).toBeGreaterThanOrEqual(40);
  for (const { selector } of ofThePiece) {
    expect(MONEY_PAGES.test(selector), selector).toBe(true);
  }
  for (const name of MONEY_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  // None of them names a class of the four groups a packet and the close
  // desk are drawn by.
  for (const { selector } of ofThePiece) {
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${selector} names ${group}`).toBe(false);
    }
  }
  // They stand outside every `@media` block or in the block for paper,
  // and never in a block for a small window.
  expect(new Set(ofThePiece.map(({ query }) => query))).toEqual(
    new Set(["", "print"]),
  );
  const small = mediaBlocks().filter((block) => block.query !== "print");
  expect(small.map((block) => block.query)).toEqual([
    "(max-width: 1100px)",
    "(max-width: 900px)",
    "(max-width: 480px)",
  ]);
  for (const block of small) {
    expect(
      selectorsOf(block.rules).filter(
        ([selector]) =>
          NAMES_A_MONEY_CLASS.test(selector) ||
          /\.(bank-page|statements-page)(?![\w-])/.test(selector),
      ),
      block.query,
    ).toEqual([]);
  }
  // No rule names the owners' wrapper: the owners' table stands in a
  // `div.table-card`, which scrolls.
  expect(styleSheet).not.toContain("statement-receivables");
});

// protects=U6-17: a single rule stands above a subtotal and above a final total and a double rule under a final total, over the cells that hold a figure and not over the row's label, in the ink: the single rule 2px wide, wider than the border of the cell above it, and the double rule 3px, the least width that shows two lines; they are written once, for the class `sheet`, and no other rule of the style sheet draws a double border;
// fails_when=the single rule is 1px wide or not the cell's top border, the double rule is 2px wide, solid or not the cell's bottom border, either names another value than `--ink` or writes a colour, a rule of a total does not name `.sheet` or reaches a row's label or an empty cell, a subtotal is given a double rule, or any other rule of the style sheet, a rule that names `.statement` among them, draws a double border;
// no_claim=the style sheet is read as text: the browser test reads the borders a browser computes, and whether they show is seen in the photographs.
test("a sheet's totals have a single rule above and a double rule under, in the ink", () => {
  const figure = (page: string, row: string) =>
    `.${page} .sheet .${row} td.number:not(:empty)`;
  for (const page of ["bank-page", "statements-page"]) {
    // Above a subtotal and above a final total: the single rule.
    for (const row of ["sheet-subtotal", "sheet-total"]) {
      const above = ruleOf(figure(page, row));
      expect(above.get("border-top"), `${page} ${row}`).toBe(
        "2px solid var(--ink)",
      );
    }
    // Under a final total alone: the double rule.
    expect(ruleOf(figure(page, "sheet-total")).get("border-bottom"), page).toBe(
      "3px double var(--ink)",
    );
    expect(
      ruleOf(figure(page, "sheet-subtotal")).has("border-bottom"),
      page,
    ).toBe(false);
    // A row of totals in a table's body stands on the head's ground.
    const subtotal = ruleOf(`.${page} .sheet .sheet-subtotal td`);
    expect(subtotal.get("background"), page).toBe("var(--head)");
    expect(subtotal.get("color"), page).toBe("var(--ink)");
    expect(
      [...subtotal.keys()].filter((name) => name.startsWith("border")),
    ).toEqual([]);
  }
  // The closing parenthesis of a negative figure takes no room, on both
  // pages, so that the last digit of a figure stands where its cell's text
  // ends, whether or not the figure is in parentheses.
  for (const page of ["bank-page", "statements-page"]) {
    const hang = ruleOf(`.${page} .sheet .hang`);
    expect(hang.get("display"), page).toBe("inline-block");
    expect(hang.get("width"), page).toBe("0");
  }
  // The wider border wins where two meet: every cell's own is 1px.
  expect(ruleOf("td").get("border-bottom")).toBe("1px solid var(--line-soft)");
  expect(ruleOf("tfoot td").get("border-top")).toBe("1px solid var(--line)");

  // The rules of a total, in the whole style sheet: those two, each for
  // both pages, over a figure's cell that is not empty, and no other.
  const rules = everyBlock().flatMap((block) => selectorsOf(block.rules));
  const ofTotals = rules.filter(
    ([selector, body]) =>
      /\.sheet-(subtotal|total)(?![\w-])/.test(selector) && /border/.test(body),
  );
  expect(ofTotals.map(([selector]) => selector).sort()).toEqual(
    [
      figure("bank-page", "sheet-subtotal"),
      figure("bank-page", "sheet-total"),
      figure("bank-page", "sheet-total"),
      figure("statements-page", "sheet-subtotal"),
      figure("statements-page", "sheet-total"),
      figure("statements-page", "sheet-total"),
    ].sort(),
  );
  // No other rule draws a double border, and every rule of the piece
  // names a value of the first block for its colour.
  const double = rules.filter(([, body]) => /\bdouble\b/.test(body));
  expect(double.map(([selector]) => selector).sort()).toEqual([
    figure("bank-page", "sheet-total"),
    figure("statements-page", "sheet-total"),
  ]);
  for (const [selector, body] of rules.filter(([selector]) =>
    MONEY_PAGES.test(selector),
  )) {
    expect(body, selector).not.toMatch(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/i);
    for (const [, name] of body.matchAll(/var\(\s*--([a-z0-9-]+)\s*\)/g)) {
      expect(named().has(name ?? ""), `${selector} names --${name}`).toBe(true);
    }
  }
});

// protects=U6-17 and look rule 7: a printed statement is the association's name, the statement's heading with its lines and its tables: the page's title, the tabs of the statements and the row of the month are not displayed, each by a rule that names its element as closely as the rule that lays it out on a screen; a sheet's heading rows are a header group, which a browser prints on each page, its foot a group of rows, printed once at the table's end, and its rows are not cut; and on a screen the tabs wrap and nothing of the piece scrolls but a table's card;
// fails_when=on paper the title, the tabs or the row of the month of the Statements page is displayed, a rule that hides one names its element less closely than a rule that lays it out on a screen, a sheet's heading rows are not a header group, its foot is left a footer group, which a browser repeats, a row may be cut in two, the tabs of the statements scroll or do not wrap on a screen, or a rule of the piece makes an element scroll;
// no_claim=the style sheet is read as text; the browser test reads what a browser computes under print media, and what Chromium repeats on a printed page was looked at once, in a PDF, and is recorded in the progress file; the Bank page on paper is not designed here.
test("on paper a statement has no title, no tabs and no row of the month, and a sheet's foot is not repeated", () => {
  const paper = printRules();
  for (const selector of [
    ".statements-page > h1",
    ".statements-page .sheet-tabs",
    ".statements-page .filters",
  ]) {
    expect(ruleOf(selector, paper).get("display"), selector).toBe("none");
  }
  // Each names its element at least as closely as every rule that lays
  // the element out on a screen: as many classes, and it stands later.
  const classes = (selector: string) => (selector.match(/\./g) ?? []).length;
  const onScreen = selectorsOf(screenRules());
  for (const [tail, forPaper] of [
    [".sheet-tabs", ".statements-page .sheet-tabs"],
    [".filters", ".statements-page .filters"],
  ] as const) {
    const laidOut = onScreen.filter(
      ([selector, body]) =>
        new RegExp(`\\${tail}$`).test(selector) && /\bdisplay\s*:/.test(body),
    );
    expect(laidOut.length, tail).toBeGreaterThanOrEqual(1);
    for (const [selector] of laidOut) {
      expect(
        classes(forPaper),
        `${forPaper} against ${selector}`,
      ).toBeGreaterThanOrEqual(classes(selector));
    }
  }
  // No rule for a screen sets `display` on a title.
  expect(
    onScreen.filter(
      ([selector, body]) =>
        /\bh1$/.test(selector) && /\bdisplay\s*:/.test(body),
    ),
  ).toEqual([]);
  expect(styleSheet.indexOf("@media print")).toBeGreaterThan(
    styleSheet.lastIndexOf(".statements-page .sheet-tabs {"),
  );

  // A sheet on paper: its heading rows a header group, its foot a group
  // of rows, and no row cut in two, on both pages.
  for (const page of ["bank-page", "statements-page"]) {
    expect(ruleOf(`.${page} .sheet thead`, paper).get("display"), page).toBe(
      "table-header-group",
    );
    expect(ruleOf(`.${page} .sheet tfoot`, paper).get("display"), page).toBe(
      "table-row-group",
    );
    expect(ruleOf(`.${page} .sheet tr`, paper).get("break-inside"), page).toBe(
      "avoid",
    );
    // On a screen the foot is left as it is: a table's foot.
    expect(ruleOf(`.${page} .sheet tfoot`).has("display"), page).toBe(false);
  }

  // On a screen the tabs are a box of links that wraps and does not
  // scroll, drawn as Mine and All are: the one in use filled.
  const tabs = ruleOf(".statements-page .sheet-tabs");
  expect(tabs.get("display")).toBe("flex");
  expect(tabs.get("flex-wrap")).toBe("wrap");
  expect(tabs.get("background")).toBe("var(--surface)");
  expect(tabs.get("border")).toBe("1px solid var(--line)");
  const inUse = ruleOf('.statements-page .sheet-tabs a[aria-current="page"]');
  expect(inUse.get("background")).toBe("var(--primary)");
  expect(inUse.get("color")).toBe("var(--on-primary)");
  expect(ruleOf(".statements-page .sheet-tabs a").get("color")).toBe(
    "var(--muted)",
  );
  for (const selector of [
    ".scope-links",
    ".scope-links a",
    '.scope-links a[aria-current="page"]',
  ]) {
    const theirs = ruleOf(selector);
    const ours = ruleOf(
      selector.replace(".scope-links", ".statements-page .sheet-tabs"),
    );
    for (const property of ["background", "color", "border", "padding"]) {
      expect(ours.get(property), `${selector} ${property}`).toBe(
        theirs.get(property),
      );
    }
  }
  // No rule of the piece makes an element scroll: a table's card does,
  // by the rule every card has.
  for (const [selector, body] of onScreen.filter(([selector]) =>
    MONEY_PAGES.test(selector),
  )) {
    expect(body, selector).not.toMatch(/overflow(-[xy])?\s*:/);
  }
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-30) ----------

// The classes the vendors' records add to the screens, each of which a
// rule of the style sheet names. The line of a form's two buttons is not
// among them: `form-buttons` is the class what waits first gives every
// form, with its one rule, and the three forms of a vendor's page use it.
const RECORD_CLASSES = [
  "vendor-standing-day",
  "standing-good",
  "vendor-record",
  "record-actions",
  "record-form",
  "record-fields",
  "record-message",
  "vendor-years",
  "vendor-year",
  "year-threshold",
  "year-note",
  "year-tax-form",
  "year-total",
  "standing-note",
  "vendor-field",
];
const NAMES_A_RECORD_CLASS = new RegExp(
  `\\.(${RECORD_CLASSES.join("|")})(?![\\w-])`,
);

// protects=V2-30: on paper the buttons that open a form and a form that is open are not printed, and what a card says stands at the edge of the paper; and the rules the vendors' records add write no colour, add no value to the first block, make nothing scroll sideways, and name no class of the money pages, of a statement, of a packet's own page or of what the close desk shares, so that no other page is drawn otherwise;
// fails_when=the block for paper does not hide the button's line or the form, a rule of the piece writes a colour or a value of its own for one, declares `overflow`, begins with `.bank-page` or `.statements-page`, names a class the four digests hold or one of the money pages' fifteen, or a class of the list has no rule;
// no_claim=the style sheet is read as text; the list of the piece's classes is written out here. That the four digests and the list of the selectors that scroll sideways are as they were is held by their own tests above, which are unchanged; how the new parts look is judged from the photographs.
test("the rules of the vendors' records hide a form on paper, write no colour and reach no other page", () => {
  // On paper: the line of the button and the form are not displayed.
  const paper = printRules();
  for (const selector of [
    ".vendor-record .record-actions",
    ".vendor-record .record-form",
  ]) {
    expect(ruleOf(selector, paper).get("display"), selector).toBe("none");
    // On a screen each is laid out by a rule that names it no more
    // closely, so that the rule for paper is not outranked.
    expect(ruleOf(selector).size, selector).toBeGreaterThan(0);
  }
  for (const selector of [
    ".vendor-record > .status",
    ".vendor-record > .record-message",
    ".vendor-years > p",
  ]) {
    expect(ruleOf(selector, paper).get("padding-left"), selector).toBe("0");
    expect(ruleOf(selector, paper).get("padding-right"), selector).toBe("0");
  }
  // A bill's mark is a block of its own under the vendor's name, so that
  // the column is no wider for it, and the fields of a row have one
  // height, so that their labels stand in one line.
  expect(ruleOf(":where(.bills) .row-link + .pill").get("display")).toBe(
    "flex",
  );
  expect(ruleOf(".vendor-field").get("height")).toBe("38px");
  // The four new cards are cards that scroll, `div.table-card`, which the
  // block for paper names: no selector of this piece scrolls.
  expect(ruleOf(".table-card", paper).get("overflow")).toBe("visible");

  // Every rule of the piece, in every block.
  const rules = everyBlock().flatMap((block) =>
    rulesNaming(NAMES_A_RECORD_CLASS, block.rules).map(
      ([selectors, body]): [string, string, string] => [
        block.query,
        selectors,
        body,
      ],
    ),
  );
  expect(rules.length).toBeGreaterThan(15);
  // Each class of the list has a rule.
  for (const name of RECORD_CLASSES) {
    const naming = new RegExp(`\\.${name}(?![\\w-])`);
    expect(
      rules.some(([, selectors]) => naming.test(selectors)),
      name,
    ).toBe(true);
  }
  const held = HELD.map(([, names]) => names);
  for (const [query, selectors, body] of rules) {
    const where = `${query} ${selectors}`;
    // No colour of its own: a colour is a name of the first block.
    expect(body, where).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
    for (const [, value] of body.matchAll(
      /(?:^|;)\s*(?:color|background|border[a-z-]*|box-shadow|outline)\s*:\s*([^;]+)/g,
    )) {
      for (const word of (value ?? "").split(/\s+/)) {
        // What is no length, no keyword and no name of the first block
        // would be a colour's name.
        expect(word, `${where}: ${value}`).toMatch(
          /^(var\(--[a-z-]+\)|[0-9.]+(px|rem)?|0|none|solid|inherit)$/,
        );
      }
    }
    // Nothing of the piece scrolls sideways, and none defines a value.
    expect(body, where).not.toMatch(/overflow/);
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    // None begins with a money page's class, names one of its fifteen,
    // or names a class one of the four digests holds.
    for (const selector of selectors.split(",")) {
      const one = selector.trim();
      expect(one, where).not.toMatch(MONEY_PAGES);
      expect(one, where).not.toMatch(NAMES_A_MONEY_CLASS);
      for (const names of held) {
        expect(one, where).not.toMatch(names);
      }
    }
    // A rule of the piece stands on a screen of any width or on paper,
    // and in no block for a small window.
    expect(["", "print"], where).toContain(query);
  }
  // The first block holds the values it held: none was added for this
  // piece.
  expect([...named().keys()].sort()).toEqual(
    [...Object.keys(VALUES), ...Object.keys(ADDED)].sort(),
  );
  // The check sees a colour and a value written in a rule.
  expect("color: #8a5a0c").toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
  expect("--amber: 1px").toMatch(/--[a-z-]+\s*:/);
});

// --- A vendor's access to the portal
// (docs/specs/m3-5-a-vendors-own-view.md, criterion 12) -------------------

// protects=M3-5 criterion 12 and look rules 1, 6 and 7: the card "Portal access" of a vendor's page is a card of the look on a screen, by a rule of its own, and does not scroll; since it does not scroll it is named in the block for paper, where it is no card, its parts stand at the edge of the paper, and its buttons, a link that was made and what a press or a failed reading said are not displayed, each by a rule that names its element as closely as the rule that displays it on a screen; and the card's rules are the nine written out here, which write no colour, define no value and stand in no block for a small window;
// fails_when=`.vendor-access` loses its border, its corners, its ground or its shadow on a screen, is made to scroll, is taken out of the block for paper or keeps one of the four there, or is not displayed on paper; the block for paper no longer hides the card's `.row-actions`, its `.sign-up-link` or its `.error`, or hides the card's heading, a line or the state; a rule that hides one names it less closely than the rule that displays it on a screen; a rule that names the card is added or taken out, in any block; or a rule of the card writes a colour, defines a value or declares `overflow`;
// no_claim=the style sheet is read as text; what a browser computes for the card under print media and at 390 by 844 is the browser file's, and how the card looks is judged from its photograph. That the elements the card draws carry these classes is `pages/VendorPortalAccess.test.tsx`'s. The rules the card shares with the Owners page, of `.row-actions` and `.sign-up-link`, and the rule of `.vendor-heading`, are as they were and are not held here.
test("a vendor's portal access is a card on a screen and none on paper, where no button, no link and no message is printed", () => {
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofTheCard = everywhere.filter(({ selector }) =>
    /\.(vendor-access|access-line|access-state)(?![\w-])/.test(selector),
  );
  // Every rule of the card, in the style sheet's order: four selectors on
  // a screen of any width, five in the block for paper, and none in a
  // block for a small window.
  expect(ofTheCard.map(({ query, selector }) => [query, selector])).toEqual([
    ["", ".vendor-access"],
    ["", ".vendor-access > :not(.vendor-heading)"],
    ["", ".vendor-access > .access-line"],
    ["", ".vendor-access > .access-line span"],
    ["print", ".vendor-access"],
    ["print", ".vendor-access > :not(.vendor-heading)"],
    ["print", ".vendor-access > .row-actions"],
    ["print", ".vendor-access > .sign-up-link"],
    ["print", ".vendor-access > .error"],
  ]);

  // A card on a screen, by a rule of its own, with what every card has;
  // it does not scroll.
  const card = ruleOf(".vendor-access");
  for (const property of [
    "border",
    "border-radius",
    "background",
    "box-shadow",
  ]) {
    expect(card.get(property), property).toBe(
      ruleOf(".table-card").get(property),
    );
  }
  expect(card.get("border")).toBe("1px solid var(--line)");
  expect(
    [...card.keys()].filter((property) => property.startsWith("overflow")),
  ).toEqual([]);
  // What stands under the head stands in line with it, and a line is quiet.
  expect(ruleOf(".vendor-access > :not(.vendor-heading)").get("margin")).toBe(
    "12px 22px 0",
  );
  expect(ruleOf(".vendor-access > .access-line").get("color")).toBe(
    "var(--muted)",
  );
  expect(ruleOf(".vendor-access > .access-line span").get("color")).toBe(
    "var(--ink)",
  );
  expect(
    ruleOf(".vendor-access > .access-line span").get("overflow-wrap"),
  ).toBe("anywhere");

  // On paper it is no card, and it is still drawn, at the edge of the
  // paper. It is named there as on a screen, so that nothing outranks it.
  const paper = printRules();
  const paperCard = ruleOf(".vendor-access", paper);
  expect(paperCard.get("border")).toBe("0");
  expect(paperCard.get("border-radius")).toBe("0");
  expect(paperCard.get("background")).toBe("none");
  expect(paperCard.get("box-shadow")).toBe("none");
  expect(paperCard.has("display")).toBe(false);
  const parts = ruleOf(".vendor-access > :not(.vendor-heading)", paper);
  expect(parts.get("margin-right")).toBe("0");
  expect(parts.get("margin-left")).toBe("0");
  expect(parts.has("display")).toBe(false);

  // The buttons, a link that was made and a message are not displayed on
  // paper, and nothing else of the card is hidden there: its heading, its
  // lines and its state are printed.
  const hidden: [string, string][] = [
    ["row-actions", ".vendor-access > .row-actions"],
    ["sign-up-link", ".vendor-access > .sign-up-link"],
    ["error", ".vendor-access > .error"],
  ];
  expect(
    ofTheCard
      .filter(({ query, body }) => query === "print" && /display/.test(body))
      .map(({ selector }) => selector),
  ).toEqual(hidden.map(([, forPaper]) => forPaper));
  const classes = (selector: string) => (selector.match(/\./g) ?? []).length;
  const onScreen = selectorsOf(screenRules());
  for (const [name, forPaper] of hidden) {
    expect(ruleOf(forPaper, paper).get("display"), forPaper).toBe("none");
    // Each rule that gives the element a display on a screen names it no
    // more closely than the rule for paper, which stands later.
    const lastNames = new RegExp(`\\.${name}(?![\\w-])[^\\s>+~]*$`);
    const displayed = onScreen.filter(
      ([selector, body]) =>
        lastNames.test(selector) && /(^|;)\s*display\s*:/.test(body),
    );
    for (const [selector] of displayed) {
      expect(
        classes(forPaper),
        `${forPaper} against ${selector}`,
      ).toBeGreaterThanOrEqual(classes(selector));
    }
  }
  // The buttons' row and the link are laid out by a display on a screen,
  // so the check above has something to hold.
  expect(ruleOf(".row-actions").get("display")).toBe("flex");
  expect(ruleOf(".sign-up-link").get("display")).toBe("grid");
  // The block for paper stands after every rule of the card for a screen.
  expect(styleSheet.indexOf("@media print")).toBeGreaterThan(
    styleSheet.lastIndexOf(".vendor-access > .access-line span"),
  );

  // No rule of the card writes a colour, defines a value or makes
  // anything scroll.
  for (const { query, selector, body } of ofTheCard) {
    const where = `${query} ${selector}`;
    expect(body, where).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
    for (const [, value] of body.matchAll(
      /(?:^|;)\s*(?:color|background|border[a-z-]*|box-shadow|outline)\s*:\s*([^;]+)/g,
    )) {
      for (const word of (value ?? "").split(/\s+/)) {
        expect(word, `${where}: ${value}`).toMatch(
          /^(var\(--[a-z-]+\)|[0-9.]+(px|rem)?|0|none|solid|inherit)$/,
        );
      }
    }
    expect(body, where).not.toMatch(/overflow(-x|-y)?\s*:/);
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    expect(["", "print"], where).toContain(query);
  }
  // The first block holds the values it held: none was added for the card.
  expect([...named().keys()].sort()).toEqual(
    [...Object.keys(VALUES), ...Object.keys(ADDED)].sort(),
  );
});

// --- What waits first (docs/specs/u4-what-waits-first.md, U4-31) ----------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names.
const WAITS_FIRST_CLASSES = [
  "board-kinds",
  "board-group",
  "pane-close",
  "form-buttons",
  "packet-open",
  "packet-version",
];
const NAMES_A_WAITS_FIRST_CLASS = new RegExp(
  `\\.(${WAITS_FIRST_CLASSES.join("|")})(?![\\w-])`,
);

// protects=U4-31 and the look rules: the list of an inbox stands alone, at the full width, until a pane is open, and the pane then stands beside it, and before it where the two stand one under the other; on paper an answer sheet is printed without the link "Close", the row of the filter with its button and an open form; only a square that is a link answers the pointer; and the rules of the piece write no colour, add no value, make nothing scroll sideways and reach neither a board packet nor the money pages;
// fails_when=the inbox or the questionnaires have two columns with no pane or one with it, no rule puts the pane before its list below 1100px or the rule that gives two columns outranks the one for a narrow window, the pane is put before the list in a wide window, the link "Close" of a questionnaire's pane, the row of the filter or an open form is displayed on paper, the selector of the line of links that went is still there, the rule for the pointer over a square names a square that is no link, a count of a kind of work is drawn on a tint or fully round, as a pill is, a rule that names a class of the piece writes a colour, names a value the first block lacks, makes an element scroll, names a class a digest holds or begins with a money page's class, or a class of the piece has no rule;
// no_claim=the style sheet is read as text: that a browser lays the pane out before the list is held in a browser, at 390 by 844, and how it looks is judged from the photographs.
test("a list stands alone until its pane is open, and the pane stands before it in a narrow window", () => {
  // Without a pane one column, and with it the two columns of before.
  const two = "minmax(0, 1.35fr) minmax(0, 1fr)";
  const one = "minmax(0, 1fr)";
  const withPane = [
    ".inbox:has(> .inbox-detail)",
    ".questionnaire-columns:has(> .questionnaire-detail)",
  ];
  for (const selector of [".inbox", ".questionnaire-columns"]) {
    const alone = ruleOf(selector);
    expect(alone.get("display"), selector).toBe("grid");
    expect(alone.get("grid-template-columns"), selector).toBe(one);
  }
  for (const selector of withPane) {
    expect(ruleOf(selector).get("grid-template-columns"), selector).toBe(two);
  }
  // The form that takes a questionnaire in is no part of the columns any
  // more: nothing is laid out by named areas.
  expect(SHEET).not.toMatch(/grid-(template-areas|area)\s*:/);

  // Below 1100px: one column, also with the pane, named as closely as the
  // rule that gives two, so that it is not outranked; and the pane before
  // its list.
  const narrow =
    mediaBlocks().find((block) => block.query === "(max-width: 1100px)")
      ?.rules ?? "";
  for (const selector of [".inbox", ".questionnaire-columns", ...withPane]) {
    expect(
      ruleOf(selector, narrow).get("grid-template-columns"),
      selector,
    ).toBe(one);
  }
  for (const pane of [".inbox-detail", ".questionnaire-detail"]) {
    expect(ruleOf(pane, narrow).get("order"), pane).toBe("-1");
    // In a wide window the pane stands after the list, as the page writes
    // it.
    expect(ruleOf(pane).has("order"), pane).toBe(false);
  }
  // No other block moves a pane.
  for (const block of mediaBlocks()) {
    if (block.query !== "(max-width: 1100px)") {
      for (const pane of [".inbox-detail", ".questionnaire-detail"]) {
        expect(
          ruleOf(pane, block.rules).has("order"),
          `${block.query} ${pane}`,
        ).toBe(false);
      }
    }
  }

  // On paper, of the lender questionnaires: not the link "Close" of the
  // pane, the row of the filter with the button that opens the form, an
  // open form, the list or the Print button. The line of links that went
  // is named by no rule.
  const paper = printRules();
  for (const selector of [
    ".questionnaires .pane-close",
    ".questionnaires > .filters",
    ".questionnaires .questionnaire-form",
    ".questionnaires .questionnaire-list",
    ".questionnaires .print-button",
  ]) {
    expect(ruleOf(selector, paper).get("display"), selector).toBe("none");
  }
  expect(SHEET).not.toContain(".questionnaires > .page-links");

  // Only a square that is a link answers the pointer.
  expect(ruleOf("a.square:hover").get("box-shadow")).toBe("var(--shadow)");
  expect(ruleOf(".square:hover").size).toBe(0);
  expect(
    selectorsOf(SHEET)
      .map(([selector]) => selector)
      .filter((selector) => /\.square[^{}]*:hover/.test(selector)),
  ).toEqual(["a.square:hover"]);

  // A count of a kind of work is a link and no pill: on the surface with
  // a border and corners of 10px, on no tint, and not fully round.
  const kind = ruleOf(".board-kinds a");
  expect(kind.get("background")).toBe("var(--surface)");
  expect(kind.get("border")).toBe("1px solid var(--line)");
  expect(kind.get("border-radius")).toBe("10px");
  expect(ruleOf(".pill").get("border-radius")).toBe("999px");
  expect(ruleOf(".board-kinds").get("list-style")).toBe("none");

  // The rules that name a class of the piece.
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofThePiece = everywhere.filter(({ selector }) =>
    NAMES_A_WAITS_FIRST_CLASS.test(selector),
  );
  for (const name of WAITS_FIRST_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const values = named();
  for (const { selector, body } of [
    ...ofThePiece,
    ...everywhere.filter(({ selector }) =>
      [...withPane, "a.square:hover", "h1 + .filters"].includes(selector),
    ),
  ]) {
    // No colour is written, and every value named is one of the first
    // block's.
    expect(body, selector).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, selector).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, selector).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${selector} names --${name}`).toBe(true);
    }
    // None makes an element scroll.
    expect(body, selector).not.toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
    // None names a class a digest holds, and none begins with a money
    // page's class.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${selector} names ${group}`).toBe(false);
    }
    expect(MONEY_PAGES.test(selector), selector).toBe(false);
  }
  // The first block names the values it named before the piece, and no
  // other: those of the spec's table and the one the look's choices record.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md,
// U5-24) ---------------------------------------------------------------------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names.
const ROWS_CLASSES = [
  "place-label",
  "place-count",
  "waiting-note",
  "row-reason",
  "no-packet",
];
const NAMES_A_ROWS_CLASS = new RegExp(
  `\\.(${ROWS_CLASSES.join("|")})(?![\\w-])`,
);
// The rules of the piece that name no class of its own: the two columns
// the inbox gained for what the agent found, and the Audit log's column
// What, which is the fourth cell of a row that has cells after it: the
// trail of a run is a table of the same class with four cells.
const ROWS_COLUMNS = [
  ".emails td:nth-child(4)",
  ".emails td:nth-child(5)",
  ".audit td:nth-child(4):not(:last-child)",
];

// protects=U5-24 and look rules 1, 5, 6 and 7: a count beside a side link is a number on the tint of the primary value in its ink, inside its link, and no pill; the line of a drafted report that waits is a sentence on the amber pair whose link keeps a link's colour; a reason under a subject is quiet and has no ground of its own, so that in the row of the open email it stands on that row's tint; and the rules the piece adds write no colour, add no value to the first block, make nothing scroll sideways and reach neither a board packet nor the money pages; on paper the count is not displayed, since it stands in the navigation;
// fails_when=the rule of `.place-count` declares another ground than `var(--primary-tint)` or other words than `var(--primary-ink)`, is fully round as a pill is, or lets the count shrink; the label cannot take the room that is left; a rule names `.place-count` or `.place-label` outside `.places`, on paper or in a block for a small window; the navigation is displayed on paper; `.waiting-note` declares another pair than `var(--amber-tint)` and `var(--amber-ink)` or its link another colour than `var(--primary)`; `.row-reason` declares another colour than `var(--muted)` or a ground of its own, or the chosen row's ground is no longer `var(--primary-tint)`; a rule of the piece writes a colour, names a value the first block lacks, defines a value, declares `overflow` so that an element scrolls, names a class a digest holds or begins with a money page's class; a class of the piece has no rule; the two pairs are missing from the pairs of the test of contrast; or the first block holds another value than it held;
// no_claim=the style sheet is read as text: how the count, the line and the reason look is judged from the photographs; that the count stands inside the link is held by the shell's test; the list of the five selectors that scroll sideways is held by its own test above, which is unchanged.
test("a count, a line of a draft that waits and a reason are drawn on pairs the look holds, and the piece's rules write no colour", () => {
  // The count: a number on the primary value's tint, in its ink, which
  // does not shrink, and whose corners are not a pill's.
  const count = ruleOf(".places .place-count");
  expect(count.get("background")).toBe("var(--primary-tint)");
  expect(count.get("color")).toBe("var(--primary-ink)");
  expect(count.get("flex")).toBe("none");
  expect(count.get("border-radius")).not.toBe("999px");
  expect(ruleOf(".pill").get("border-radius")).toBe("999px");
  // The label takes the room that is left, and may take a second line:
  // nothing keeps it on one.
  const label = ruleOf(".places .place-label");
  expect(label.get("flex")).toBe("1");
  expect(label.get("min-width")).toBe("0");
  expect(label.has("white-space")).toBe(false);
  // Both are named inside the navigation, by these two rules and no
  // other, on a screen of any width: no block for a small window and no
  // rule for paper names either.
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  expect(
    everywhere
      .filter(({ selector }) => /\.place-(count|label)(?![\w-])/.test(selector))
      .map(({ query, selector }) => `${query}|${selector}`),
  ).toEqual(["|.places .place-label", "|.places .place-count"]);
  // On paper the navigation is not displayed, and so no count: the header
  // that holds it is hidden by a rule that names it as closely as the rule
  // that lays it out, and nothing for paper displays a part of it.
  const paper = printRules();
  expect(ruleOf("header.app-header.side", paper).get("display")).toBe("none");
  expect(rulesNaming(/\.places(?![\w-])/, paper)).toEqual([]);

  // The line of a draft that waits: a sentence on the amber pair, whose
  // link keeps a link's colour.
  const note = ruleOf(".waiting-note");
  expect(note.get("background")).toBe("var(--amber-tint)");
  expect(note.get("color")).toBe("var(--amber-ink)");
  expect(ruleOf(".waiting-note a").get("color")).toBe("var(--primary)");
  expect(ruleOf("a").get("color")).toBe("var(--primary)");
  // It is no pill: it may break over lines, and is not fully round.
  expect(note.has("white-space")).toBe(false);
  expect(note.get("border-radius")).toBe("10px");

  // A reason under a subject: quiet, with no ground of its own. In the
  // row of the open email it stands on that row's ground, the tint.
  const reason = ruleOf(".row-reason");
  expect(reason.get("color")).toBe("var(--muted)");
  expect(
    [...reason.keys()].filter((property) => property.startsWith("background")),
  ).toEqual([]);
  expect(ruleOf(".emails tbody tr.chosen td").get("background")).toBe(
    "var(--primary-tint)",
  );
  // The two pairs are held by the test of contrast.
  const pairs = PAIRS.map(([text, ground]) => `${text} on ${ground}`);
  expect(pairs).toContain("muted on primary-tint");
  expect(pairs).toContain("primary on amber-tint");
  // And the two the count and the line stand on were held already.
  expect(pairs).toContain("primary-ink on primary-tint");
  expect(pairs).toContain("amber-ink on amber-tint");

  // A month with no packet says so in the quiet ink, and the columns the
  // inbox and the Audit log gained keep a measure.
  expect(ruleOf(".packets td.no-packet").get("color")).toBe("var(--muted)");
  for (const selector of ROWS_COLUMNS) {
    expect(ruleOf(selector).get("min-width"), selector).toMatch(/^[0-9]+rem$/);
  }
  // No rule gives the fourth cell of a run's trail a width: the rule of
  // the log's column does not name a row's last cell.
  expect(ruleOf(".audit td:nth-child(4)").size).toBe(0);

  // The rules of the piece, in every block.
  const ofThePiece = everywhere.filter(
    ({ selector }) =>
      NAMES_A_ROWS_CLASS.test(selector) || ROWS_COLUMNS.includes(selector),
  );
  expect(ofThePiece.length).toBeGreaterThanOrEqual(9);
  for (const name of ROWS_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const values = named();
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    // No colour is written, and every value named is one of the first
    // block's.
    expect(body, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, where).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // None defines a value, and none makes an element scroll: the
    // elements that scroll sideways are the five they were.
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    expect(body, where).not.toMatch(/overflow(-[xy])?\s*:/);
    // None names a class a digest holds, and none begins with a money
    // page's class.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${where} names ${group}`).toBe(false);
    }
    expect(MONEY_PAGES.test(selector), where).toBe(false);
    // Each stands on a screen of any width: none in a block for a small
    // window, and none is written for paper.
    expect(query, where).toBe("");
  }
  // The first block names the values it named before the piece.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
  // The checks see a colour and a value written in a rule.
  expect("color: #8a5a0c").toMatch(/#[0-9a-f]{3,8}\b/i);
  expect("--amber: 1px").toMatch(/--[a-z-]+\s*:/);
});

// protects=U5-24 and look rules 1 and 3: the file that words a thing and the file of the shell's count write no colour and no style, name no other origin and set no HTML, as the pages that read them do;
// fails_when=either source holds an inline style, a colour, an address of another host, a way to set HTML, an image, a script or a style sheet of another origin; the file of the count names a class or draws anything; or the file of the words builds a calendar object;
// no_claim=the sources are read as text; that a stored name is shown as text is held by the test of the words themselves.
test.each([
  ["things.tsx", thingsSource],
  ["shell/waiting.ts", waitingSource],
])(
  "%s writes no colour, names no other origin and sets no HTML",
  (name, source) => {
    expect(source.length).toBeGreaterThan(1000);
    expect(source.match(/\bstyle\s*=/g)).toBeNull();
    expect(source.match(/#[0-9a-f]{3,8}\b/gi)).toBeNull();
    expect(source.match(/\b(rgba?|hsla?)\s*\(/gi)).toBeNull();
    expect(source.match(/\b(fill|stroke|color)\s*=/g)).toBeNull();
    expect(source.match(/https?:|\/\/[a-z0-9.-]+\.[a-z]{2,}/gi)).toBeNull();
    expect(
      source.match(/dangerouslySetInnerHTML|innerHTML|outerHTML/g),
    ).toBeNull();
    expect(
      source.match(/<img\b|<link\b|<script\b|<iframe\b|@import|url\(/g),
    ).toBeNull();
    // Neither holds a state: no class of a pill.
    expect(source.match(/\bpill\b/g)).toBeNull();
    if (name === "things.tsx") {
      expect(source).toContain("thingAddress");
      // The one class it writes keeps a number and an amount on one line.
      expect(source.match(/className="([^"]*)"/g)).toEqual([
        'className="nowrap"',
      ]);
      // A day and a month are worded by the one file for them.
      expect(source.match(/\bnew Date\b|\bDate\.|Intl\./g)).toBeNull();
    } else {
      expect(source).toContain("WAITING_KEY");
      // It asks and draws nothing.
      expect(source.match(/className|<[a-z]+[\s>]/g)).toBeNull();
    }
  },
);

// --- The board's monthly list (docs/specs/b1-the-boards-monthly-list.md) ---

// What the piece adds to the style sheet names one of these.
const NAMES_THE_MONTHLY_LIST =
  /\.(table-tools|board-list[\w-]*|statement-check-register|statement-general-ledger)(?![\w-])/;

// protects=B1-18, look rule 7 and money page rule 8: the row of the button "Download CSV" is a row of the staff pages and no page's own: one rule lays it out on a screen and one rule, which names it as closely, does not display it on paper, so that neither the Statements page nor the Trial balance prints it; every rule the piece adds for the two reports begins with the Statements page's class and names no class a packet or the close desk is drawn by; every rule for the list of what boards commonly review begins with its section's class; and nothing of the piece stands in a block for a small window, writes a colour or makes an element scroll;
// fails_when=the row of the button has no rule on paper, so that it prints, or its rule there or on a screen begins with a page's class, so that the Trial balance, whose section has no class, is not reached, or it has a second rule; the list of the money pages' classes gains a name; a rule for the check register's or the general ledger's table does not begin with `.statements-page` or names `.statement`, `.statement-fund`, `.statement-note`, `.in-balance`, a class of a packet's own page or one of the close desk's two; a rule that names a class of the list does not begin with `.board-list`; a rule of the piece stands in a block for windows under 1100px, 900px or 480px, writes a colour or declares an overflow;
// no_claim=the style sheet is read as text; the rules of the piece are found by the classes written out here, and a rule that named none of them would not be seen: the four digests above, the test of the money pages' rules and the test of the elements that scroll hold the rest. What a browser makes of the rules is held by the browser test.
test("the row of the button is no page's own and is not printed, and the list's rules begin with its class", () => {
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofThePiece = everywhere.filter(
    ({ selector }) =>
      NAMES_THE_MONTHLY_LIST.test(selector) ||
      selector === ".statements-page .sheet .sheet-text",
  );

  // The row of the button: one rule on a screen and one on paper, each of
  // which names the row and nothing before it.
  const tools = ofThePiece.filter(({ selector }) =>
    /\.table-tools(?![\w-])/.test(selector),
  );
  expect(tools.map(({ query, selector }) => [query, selector])).toEqual([
    ["", ".table-tools"],
    ["print", ".table-tools"],
  ]);
  expect(ruleOf(".table-tools").get("display")).toBe("flex");
  expect(ruleOf(".table-tools").get("flex-wrap")).toBe("wrap");
  expect([...ruleOf(".table-tools", printRules())]).toEqual([
    ["display", "none"],
  ]);
  // It is a class of the staff pages, as the row of the filters is, and
  // none of the money pages': their list is as it was.
  expect(ruleOf(".filters").get("display")).toBe("flex");
  expect(MONEY_CLASSES).toEqual([
    "sheet",
    "sheet-head",
    "sheet-line",
    "sheet-note",
    "sheet-section",
    "sheet-subtotal",
    "sheet-total",
    "sheet-text",
    "sheet-tabs",
    "hang",
    "sum-card",
    "sum-verdict",
    "list-count",
    "line-counts",
    "proof",
    "reconciled-by",
    "review",
    "review-line",
    "review-payments",
    "review-action",
    "review-confirm",
  ]);

  // The rules for the two reports: each begins with the Statements page's
  // class, and each report is named by the class its view has.
  const reports = ofThePiece.filter(({ selector }) =>
    selector.startsWith(".statements-page"),
  );
  expect(reports.map(({ query, selector }) => [query, selector])).toEqual([
    ["", ".statements-page .sheet .sheet-text"],
    ["", ".statements-page .statement-check-register .sheet td:first-child"],
    ["", ".statements-page .statement-check-register .sheet td:nth-child(5)"],
    ["", ".statements-page .statement-general-ledger .sheet td:first-child"],
  ]);
  expect(ruleOf(".statements-page .sheet .sheet-text").get("min-width")).toBe(
    "14rem",
  );
  for (const { selector } of reports.slice(1)) {
    expect([...ruleOf(selector)], selector).toEqual([
      ["white-space", "nowrap"],
    ]);
  }
  // No rule names a report's class without the page's before it.
  expect(
    ofThePiece.filter(
      ({ selector }) =>
        /statement-(check-register|general-ledger)/.test(selector) &&
        !selector.startsWith(".statements-page "),
    ),
  ).toEqual([]);

  // The rules for the list: each begins with the class of its section.
  const list = ofThePiece.filter(({ selector }) => /board-list/.test(selector));
  expect(list.map(({ query, selector }) => [query, selector])).toEqual([
    ["", ".board-list"],
    ["", ".board-list .board-list-note"],
    ["", ".board-list label"],
    ["", ".board-list .board-list-packet"],
    ["", ".board-list .board-list-where"],
    ["", ".board-list .board-list-held"],
    ["", ".board-list .board-list-more"],
  ]);
  for (const { selector } of list) {
    expect(/^\.board-list( |$)/.test(selector), selector).toBe(true);
  }
  // Its answers are words in a cell: no rule of it names a pill.
  for (const { selector } of list) {
    expect(selector).not.toMatch(/\.pill\b/);
  }

  // Nothing of the piece names a class of the four groups a packet and
  // the close desk are drawn by, stands in a block for a small window,
  // writes a colour or makes an element scroll.
  expect(ofThePiece).toHaveLength(2 + 4 + 7);
  for (const { query, selector, body } of ofThePiece) {
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${selector} names ${group}`).toBe(false);
    }
    expect(["", "print"], selector).toContain(query);
    // The property `white-space` is no colour.
    expect(body.replaceAll("white-space", ""), selector).not.toMatch(
      /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|\b(white|black|gr[ae]y)\b/i,
    );
    expect(body, selector).not.toMatch(/overflow/);
  }
  for (const block of mediaBlocks().filter(
    (block) => block.query !== "print",
  )) {
    expect(
      selectorsOf(block.rules).filter(([selector]) =>
        NAMES_THE_MONTHLY_LIST.test(selector),
      ),
      block.query,
    ).toEqual([]);
  }
  // The scan sees what it looks for.
  expect(NAMES_THE_MONTHLY_LIST.test(".statements-page .table-tools")).toBe(
    true,
  );
  expect(NAMES_THE_MONTHLY_LIST.test(".board-list .board-list-note")).toBe(
    true,
  );
  expect(NAMES_THE_MONTHLY_LIST.test(".statement-fund h3")).toBe(false);
});

// --- A next step in the inbox (docs/specs/i2-a-next-step-in-the-inbox.md,
// I2-32) ---------------------------------------------------------------------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names: the card of the form that records a bill by hand, the
// column of its fields, the mark beside the chosen vendor, the mark of a
// possible duplicate in a row and in an opened email with the block that
// holds it, the question before two emails are called different, the next
// step of an email that waits, the part of a finished email, and the list
// of a bill a person recorded.
const INBOX_STEP_CLASSES = [
  "inbox-record",
  "bill-fields",
  "vendor-mark",
  "row-duplicate",
  "duplicate-note",
  "possible-duplicates",
  "confirm-different",
  "next-step",
  "handled",
  "recorded-bill",
];
const NAMES_AN_INBOX_STEP_CLASS = new RegExp(
  `\\.(${INBOX_STEP_CLASSES.join("|")})(?![\\w-])`,
);

// protects=I2-32 and look rules 1, 2, 5, 6, 7 and 15: the form that records a bill by hand stands in a card of its own, which is no card on paper and does not scroll; the mark of a possible duplicate stands on the amber pair while its email is not finished, with its link in a link's colour, and is quiet once it is, with no ground, so that in the row of the open email it stands on that row's tint; a bill a person recorded is a list of names and values with no tick; the mark beside the vendor has no colour and no ground of its own; and the rules the piece adds write no colour, add no value, and reach no other piece's class;
// fails_when=`.inbox-record` loses its border, its corners, its ground or its shadow on a screen, keeps one of them on paper, or is made to scroll; `.row-duplicate` or `.duplicate-note` declares another pair than `var(--amber-tint)` and `var(--amber-ink)`, or its link another colour than `var(--primary)`; either with `.quiet` declares another colour than `var(--muted)` or a ground; a rule draws a tick before a name of `dl.recorded-bill` or gives a value of it a ground; `.vendor-mark` declares a colour or a ground; a rule of the piece writes a colour, names a value the first block lacks, defines a value, makes an element scroll, stands in a block for a small window, names a class a digest holds or one of the lists of the money pages, the vendors' records, what waits first or rows that name the thing, or begins with a money page's class; a class of the piece has no rule; one of the five pairs the piece stands on is missing from the pairs of the test of contrast; or the first block holds another value than it held;
// no_claim=the style sheet is read as text: how the form, the marks and a finished email look is judged from the photographs `68` to `71`; that no rule that existed was changed is held for the rules a board packet and the close desk are drawn by, by the four digests above, and for every other rule by the read of the style sheet's diff; the list of the five selectors that scroll sideways is held by its own test above, which is unchanged.
test("the form's card, the marks of a possible duplicate and a recorded bill are drawn on pairs the look holds", () => {
  // The form's card: a card on a screen, by a rule of its own, and no
  // card on paper. It does not scroll.
  const card = ruleOf(".inbox-record");
  expect(card.get("border")).toBe("1px solid var(--line)");
  expect(card.get("border-radius")).toBe("var(--radius)");
  expect(card.get("background")).toBe("var(--surface)");
  expect(card.get("box-shadow")).toBe("var(--shadow)");
  expect(
    [...card.keys()].filter((property) => property.startsWith("overflow")),
  ).toEqual([]);
  const paper = ruleOf(".inbox-record", printRules());
  expect(paper.get("overflow")).toBe("visible");
  expect(paper.get("box-shadow")).toBe("none");
  expect(paper.get("background")).toBe("none");
  expect(paper.get("border")).toBe("0");
  expect(paper.get("border-radius")).toBe("0");
  // The rule that makes the other cards cards does not name it: its own
  // rule does, so that no rule that existed was changed for it.
  expect(
    selectorsOf(screenRules()).filter(
      ([selector]) => selector === ".inbox-record",
    ),
  ).toHaveLength(1);
  expect(ruleOf(".inbox-detail").get("box-shadow")).toBe("var(--shadow)");

  // The mark of a possible duplicate, in a row and in an opened email:
  // on the amber pair, with its link in a link's colour.
  const groundsOf = (rule: Map<string, string>) =>
    [...rule.keys()].filter((property) => property.startsWith("background"));
  for (const mark of [".row-duplicate", ".duplicate-note"]) {
    const rule = ruleOf(mark);
    expect(rule.get("background"), mark).toBe("var(--amber-tint)");
    expect(rule.get("color"), mark).toBe("var(--amber-ink)");
    expect(ruleOf(`${mark} a`).get("color"), mark).toBe("var(--primary)");
    // It is no pill: it may break over lines, and is not fully round.
    expect(rule.has("white-space"), mark).toBe(false);
    expect(rule.get("border-radius"), mark).not.toBe("999px");
    expect(rule.get("overflow-wrap"), mark).toBe("anywhere");
    // On a finished email it is quiet: the muted value, and no ground.
    const quiet = ruleOf(`${mark}.quiet`);
    expect(quiet.get("color"), mark).toBe("var(--muted)");
    expect(groundsOf(quiet), mark).toEqual(["background"]);
    expect(quiet.get("background"), mark).toBe("none");
    // No rule gives the link of a quiet mark a colour of its own: it
    // keeps a link's.
    expect(ruleOf(`${mark}.quiet a`).size, mark).toBe(0);
  }
  expect(ruleOf("a").get("color")).toBe("var(--primary)");
  // In the row of the open email a quiet mark stands on that row's tint,
  // as a reason does.
  expect(ruleOf(".emails tbody tr.chosen td").get("background")).toBe(
    "var(--primary-tint)",
  );
  expect(ruleOf(".row-reason").get("color")).toBe("var(--muted)");

  // A bill a person recorded: names and values, drawn as an email's head
  // is. No rule draws a tick before a name, as the agent's coding has,
  // and no value stands on a ground.
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  expect(ruleOf(".coding dt::before").get("content")).toBe('""');
  expect(ruleOf(".coding dd").get("background")).toBe("var(--green-tint)");
  const bill = everywhere.filter(({ selector }) =>
    /\.recorded-bill(?![\w-])/.test(selector),
  );
  expect(bill.map(({ selector }) => selector).sort()).toEqual([
    ".recorded-bill",
    ".recorded-bill dd",
    ".recorded-bill dt",
  ]);
  for (const { selector, body } of bill) {
    expect(selector).not.toMatch(/::?(before|after)/);
    expect(body, selector).not.toMatch(/content\s*:|background/);
  }
  expect(ruleOf(".recorded-bill").get("grid-template-columns")).toBe(
    ruleOf(".email-head").get("grid-template-columns"),
  );
  expect(ruleOf(".recorded-bill dt").get("color")).toBe("var(--muted)");
  expect(ruleOf(".recorded-bill dd").get("overflow-wrap")).toBe("anywhere");

  // The mark beside the chosen vendor: a line of its own, with no colour
  // and no ground. The pill inside it has both.
  const beside = ruleOf(".vendor-mark");
  expect(beside.size).toBeGreaterThan(0);
  expect(
    [...beside.keys()].filter(
      (property) => property === "color" || property.startsWith("background"),
    ),
  ).toEqual([]);
  // It takes no room beside the field, and sets no width or height.
  expect(
    [...beside.keys()].filter((property) =>
      /^(width|height|min-|max-|float|position)/.test(property),
    ),
  ).toEqual([]);

  // The five pairs the piece stands on are held by the test of contrast.
  const pairs = PAIRS.map(([text, ground]) => `${text} on ${ground}`);
  for (const pair of [
    "amber-ink on amber-tint",
    "primary on amber-tint",
    "muted on surface",
    "muted on primary-tint",
    "primary on surface",
  ]) {
    expect(pairs, pair).toContain(pair);
  }

  // The rules of the piece, in every block.
  const ofThePiece = everywhere.filter(({ selector }) =>
    NAMES_AN_INBOX_STEP_CLASS.test(selector),
  );
  expect(ofThePiece.length).toBeGreaterThanOrEqual(20);
  for (const name of INBOX_STEP_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const values = named();
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    // No colour is written, and every value named is one of the first
    // block's. The property `white-space` is no colour.
    expect(body, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, where).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // None defines a value.
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    // None names a class a digest holds, none begins with a money page's
    // class, and none names a class of an earlier piece's list.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${where} names ${group}`).toBe(false);
    }
    expect(MONEY_PAGES.test(selector), where).toBe(false);
    for (const names of [
      NAMES_A_MONEY_CLASS,
      NAMES_A_RECORD_CLASS,
      NAMES_A_WAITS_FIRST_CLASS,
      NAMES_A_ROWS_CLASS,
    ]) {
      expect(names.test(selector), `${where} names ${names.source}`).toBe(
        false,
      );
    }
    // On a screen of any width none makes an element scroll, and none
    // stands in a block for a small window; the one rule for paper is the
    // card's.
    if (query === "") {
      expect(body, where).not.toMatch(/overflow(-[xy])?\s*:/);
    } else {
      expect(`${query} ${selector}`).toBe("print .inbox-record");
    }
  }
  // The first block names the values it named before the piece.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
  // The checks see what they look for.
  expect(NAMES_AN_INBOX_STEP_CLASS.test(".row-duplicate.quiet")).toBe(true);
  expect(NAMES_AN_INBOX_STEP_CLASS.test(".inbox-record h2")).toBe(true);
  expect(NAMES_AN_INBOX_STEP_CLASS.test(".inbox-detail h2")).toBe(false);
  expect(NAMES_A_WAITS_FIRST_CLASS.test(".next-step .form-buttons")).toBe(true);
  expect("color: #8a5a0c").toMatch(/#[0-9a-f]{3,8}\b/i);
});

// --- Names and records (docs/specs/n1-names-and-records.md, N1-38) ---------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names: the Staff page with its form; the cards of the Agents
// page with what stands around them; and what the Audit log gained, the
// one height of its five fields, its two lines, the address under an
// actor's label and the line beside the button of its file.
const NAMES_AND_RECORDS_CLASSES = [
  "staff-page",
  "staff-note",
  "staff-card",
  "staff",
  "staff-no-name",
  "staff-change",
  "staff-form",
  "staff-message",
  "records-heading",
  "records-error",
  "agent-cards",
  "agent-card",
  "agent-name",
  "agent-card-line",
  "agent-card-note",
  "agent-counts",
  "agent-count",
  "records-note",
  "runs-heading",
  "log-field",
  "log-note",
  "actor-email",
  "file-note",
];
const NAMES_A_NAMES_AND_RECORDS_CLASS = new RegExp(
  `\\.(${NAMES_AND_RECORDS_CLASSES.join("|")})(?![\\w-])`,
);

// protects=N1-38 and look rules 1, 5, 6, 7 and 15: an agent's card is a card of the look on a screen, with the ground, the border, the corners and the shadow every card has, and no card on paper, where it is named as closely as on a screen since it does not scroll; a count of a card is a label in the muted value and a number in the ink, with no ground, and no pill; the Staff page's buttons and its form are not displayed on paper; an actor's address under the label in the Audit log declares exactly what a command's name as stored declares; the Audit log's five fields have the one height the vendors' fields have; the row of the filters still stands off from the title; and the rules the piece adds write no colour, add no value, make nothing scroll, stand in no block for a small window and reach no other piece's class, the row of the button "Download CSV" and the row of the filters among them;
// fails_when=`.agent-card` loses its border, its corners, its ground or its shadow on a screen, keeps one of them on paper, is made to scroll, or is named on paper otherwise than on a screen; a rule of the piece gives a count a ground, a tint or the round ends of a pill, or names `.pill`; the block for paper no longer hides the staff's buttons or the form, or hides anything else of the piece; `.actor-email` declares a property `.command-name` does not, lacks one it does, or declares another value; `.log-field` is not as tall as `.vendor-field`; `h1 + .filters` loses its `margin-top`; a rule of the piece names `.table-tools` or `.filters`, so that the row of the button has a third rule or the filters are laid out otherwise; one of the four digests, the list of the five selectors that scroll sideways or one of the two rules of `.table-tools` is not what it was; a rule of the piece writes a colour, names a value the first block lacks, defines a value, declares `overflow`, stands in a block for windows under 1100px, 900px or 480px, names a class a digest holds or a class of an earlier piece's list, or begins with a money page's class; a rule is added that names a class of the piece, or one is taken out; a class of the piece has no rule; or the first block holds another value than it held;
// no_claim=the style sheet is read as text: that four cards stand side by side in a wide window and one under another at 390 wide, that five filters wrap there, that the fields are one height in a browser and how the address looks under a name are held by the browser file and judged from the photographs `80` to `85`; the rules every page shares are not held here; a rule that named no class of the piece would not be seen by the list, and the read of the style sheet's diff holds that.
test("an agent's card is a card on a screen and none on paper, the staff's form is not printed, and an actor's address stands as a command's name does", () => {
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofThePiece = everywhere.filter(({ selector }) =>
    NAMES_A_NAMES_AND_RECORDS_CLASS.test(selector),
  );

  // Every rule of the piece, in the style sheet's order: thirty
  // selectors on a screen of any width, three in the block for paper, and
  // none in a block for a small window.
  expect(ofThePiece.map(({ query, selector }) => [query, selector])).toEqual([
    // The Staff page.
    ["", ".staff-page .staff-note"],
    ["", ".staff .staff-no-name"],
    ["", ".staff .staff-change"],
    ["", ".staff th:last-child"],
    ["", ".staff-card .staff-form"],
    ["", ".staff-card .staff-form h2"],
    ["", ".staff-card .staff-form label"],
    ["", ".staff-card .staff-form input"],
    ["", ".staff-card > .staff-message:not(.error)"],
    ["", ".staff-card > .staff-message.error"],
    // Each agent's record.
    ["", ".records-heading"],
    ["", ".records-error"],
    ["", ".agent-cards"],
    ["", ".agent-card"],
    ["", ".agent-card .agent-name"],
    ["", ".agent-card .agent-card-line"],
    ["", ".agent-card .agent-card-note"],
    ["", ".agent-card .agent-card-note"],
    ["", ".agent-card .agent-counts"],
    ["", ".agent-card .agent-count"],
    ["", ".agent-card .agent-count dt"],
    ["", ".agent-card .agent-count dd"],
    ["", ".agent-card .agent-count.part"],
    ["", ".records-note"],
    ["", ".runs-heading + .runs-card"],
    // The Audit log.
    ["", ".log-field"],
    ["", ".log-note"],
    ["", ".log-note + .log-note"],
    ["", ".actor-email"],
    ["", ".file-note"],
    // On paper.
    ["print", ".staff .staff-change button"],
    ["print", ".staff-card .staff-form"],
    ["print", ".agent-card"],
  ]);
  for (const name of NAMES_AND_RECORDS_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }

  // An agent's card: a card on a screen, by a rule of its own, which does
  // not scroll.
  const card = ruleOf(".agent-card");
  expect(card.get("border")).toBe("1px solid var(--line)");
  expect(card.get("border-radius")).toBe("var(--radius)");
  expect(card.get("background")).toBe("var(--surface)");
  expect(card.get("box-shadow")).toBe("var(--shadow)");
  expect(
    [...card.keys()].filter((property) => property.startsWith("overflow")),
  ).toEqual([]);
  // The rule that makes the other cards cards has what this one has.
  for (const property of [
    "border",
    "border-radius",
    "background",
    "box-shadow",
  ]) {
    expect(ruleOf(".table-card").get(property), property).toBe(
      card.get(property),
    );
  }
  // On paper it is no card: none of the four is left, and it is still
  // drawn. It is named there as on a screen, so that nothing outranks it.
  const paperCard = ruleOf(".agent-card", printRules());
  expect(paperCard.get("border")).toBe("0");
  expect(paperCard.get("border-radius")).toBe("0");
  expect(paperCard.get("background")).toBe("none");
  expect(paperCard.get("box-shadow")).toBe("none");
  expect(paperCard.has("display")).toBe(false);
  // The cards stand side by side where there is room and one under another
  // where there is not, by the grid alone: a column is never wider than the
  // row, so that no block for a small window is needed.
  expect(ruleOf(".agent-cards").get("display")).toBe("grid");
  expect(ruleOf(".agent-cards").get("grid-template-columns")).toBe(
    "repeat(auto-fit, minmax(min(15rem, 100%), 1fr))",
  );
  expect(ruleOf(".agent-card").get("min-width")).toBe("0");

  // A count: a label in the muted value and a number in the ink, with no
  // ground. It is no pill: no rule of the piece names one, stands on a
  // tint or is fully round, and the only grounds the piece declares are
  // the card's own, on a screen and on paper.
  expect([...ruleOf(".agent-card .agent-count dt")]).toEqual([
    ["color", "var(--muted)"],
  ]);
  const number = ruleOf(".agent-card .agent-count dd");
  expect(number.get("color")).toBe("var(--ink)");
  expect(number.get("font-variant-numeric")).toBe("tabular-nums");
  expect(
    ofThePiece
      .filter(({ body }) => /background/.test(body))
      .map(({ query, selector }) => [query, selector]),
  ).toEqual([
    ["", ".agent-card"],
    ["print", ".agent-card"],
  ]);
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    expect(selector, where).not.toMatch(/\.pill\b/);
    expect(body, where).not.toMatch(/-tint\)/);
    expect(body, where).not.toMatch(/border-radius\s*:\s*999px/);
  }
  // The two rows that count a part of the row above them are set in.
  expect([...ruleOf(".agent-card .agent-count.part")]).toEqual([
    ["padding-left", "16px"],
  ]);

  // The Staff page on paper: the buttons that open the form and a form
  // that is open are not displayed, and nothing else of the piece is
  // hidden. The form is named there as the rule that lays it out on a
  // screen names it.
  const paper = printRules();
  expect([...ruleOf(".staff .staff-change button", paper)]).toEqual([
    ["display", "none"],
  ]);
  expect([...ruleOf(".staff-card .staff-form", paper)]).toEqual([
    ["display", "none"],
  ]);
  expect(ruleOf(".staff-card .staff-form").get("display")).toBe("grid");
  expect(
    ofThePiece
      .filter(({ body }) => /display\s*:\s*none/.test(body))
      .map(({ query, selector }) => [query, selector]),
  ).toEqual([
    ["print", ".staff .staff-change button"],
    ["print", ".staff-card .staff-form"],
  ]);
  // The table stands in the card every table stands in, which the block
  // for paper already makes no card: the piece gives that card no rule of
  // its own that could outrank it, and the row's button none either, so
  // that it is the button every row offers.
  expect(ofThePiece.map(({ selector }) => selector)).not.toContain(
    ".staff-card",
  );
  expect(
    ofThePiece
      .filter(({ query }) => query === "")
      .filter(({ selector }) => /button/.test(selector)),
  ).toEqual([]);
  expect(ruleOf("td button.primary").get("background")).toBe("var(--surface)");
  expect(ruleOf("td button.primary").get("color")).toBe("var(--primary)");
  // "No name set" is quiet words, and no more.
  expect([...ruleOf(".staff .staff-no-name")]).toEqual([
    ["color", "var(--muted)"],
  ]);
  // The heading that is hidden from sight is held by its own cell, so
  // that it moves with the table inside the card and the page does not go
  // sideways after it: a browser file holds that at 390 wide.
  expect([...ruleOf(".staff th:last-child")]).toEqual([
    ["position", "relative"],
  ]);

  // An actor's address under the label: what a command's name as stored
  // declares under its phrase, and no more.
  expect([...ruleOf(".command-name")]).toEqual([
    ["display", "block"],
    ["font-size", "12px"],
    ["color", "var(--muted)"],
    ["white-space", "nowrap"],
  ]);
  expect([...ruleOf(".actor-email")]).toEqual([...ruleOf(".command-name")]);
  // The five fields of the row of the filters have the one height the
  // fields of the vendors' pages have, and nothing else is said of them.
  expect([...ruleOf(".log-field")]).toEqual([["height", "38px"]]);
  expect(ruleOf(".vendor-field").get("height")).toBe("38px");
  // The two lines under the filters and the line beside the button are
  // quiet words; the second line stands off from what follows it.
  expect(ruleOf(".log-note").get("color")).toBe("var(--muted)");
  expect(ruleOf(".log-note").get("margin")).toBe("0 0 4px");
  expect([...ruleOf(".log-note + .log-note")]).toEqual([
    ["margin-bottom", "18px"],
  ]);
  expect(ruleOf(".file-note").get("color")).toBe("var(--muted)");
  expect(ruleOf(".file-note").get("margin")).toBe("0");

  // The row of the filters still stands off from the title, and wraps as
  // it did: no rule of the piece names it, nor the row of the button,
  // which has the two rules it had and no other.
  expect([...ruleOf("h1 + .filters")]).toEqual([["margin-top", "18px"]]);
  expect(ruleOf(".filters").get("display")).toBe("flex");
  expect(ruleOf(".filters").get("flex-wrap")).toBe("wrap");
  for (const { query, selector } of ofThePiece) {
    expect(selector, `${query} ${selector}`).not.toMatch(
      /\.(filters|table-tools)(?![\w-])/,
    );
  }
  expect(
    everywhere
      .filter(({ selector }) => /\.table-tools(?![\w-])/.test(selector))
      .map(({ query, selector, body }) => [query, selector, body]),
  ).toEqual([
    [
      "",
      ".table-tools",
      "display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-bottom: 18px;",
    ],
    ["print", ".table-tools", "display: none;"],
  ]);

  // The four digests are what they were, and so is the list of the
  // selectors that scroll sideways on a screen: the piece adds none.
  for (const [group, names, count, digest] of HELD) {
    const held = heldRules(names);
    expect(held.length, group).toBe(count);
    expect(digestOf(held.join("\n")), group).toBe(digest);
  }
  expect(
    [
      ...new Set(
        selectorsOf(screenRules())
          .filter(([, body]) => /overflow(-x)?\s*:\s*(auto|scroll)/.test(body))
          .map(([selector]) => selector),
      ),
    ].sort(),
  ).toEqual([
    ".inbox-list",
    ".packet-section",
    ".statement-fund",
    ".table-card",
    ".tabs",
  ]);

  // The pairs the piece stands on are held by the test of contrast.
  const pairs = PAIRS.map(([text, ground]) => `${text} on ${ground}`);
  for (const pair of ["muted on surface", "ink on surface", "muted on page"]) {
    expect(pairs, pair).toContain(pair);
  }

  // The rules of the piece, one by one.
  const values = named();
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    // No colour is written, and every value named is one of the first
    // block's. The property `white-space` is no colour.
    expect(body, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, where).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // None defines a value.
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    // None names a class a digest holds, none begins with a money page's
    // class, and none names a class of an earlier piece's list.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${where} names ${group}`).toBe(false);
    }
    expect(MONEY_PAGES.test(selector), where).toBe(false);
    for (const names of [
      NAMES_A_MONEY_CLASS,
      NAMES_A_RECORD_CLASS,
      NAMES_A_WAITS_FIRST_CLASS,
      NAMES_A_ROWS_CLASS,
      NAMES_THE_MONTHLY_LIST,
      NAMES_AN_INBOX_STEP_CLASS,
    ]) {
      expect(names.test(selector), `${where} names ${names.source}`).toBe(
        false,
      );
    }
    // None makes an element scroll, and none stands in a block for a
    // small window.
    expect(body, where).not.toMatch(/overflow(-[xy])?\s*:/);
    expect(["", "print"], where).toContain(query);
  }
  // The first block names the values it named before the piece.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
  // The checks see what they look for.
  expect(NAMES_A_NAMES_AND_RECORDS_CLASS.test(".staff td")).toBe(true);
  expect(NAMES_A_NAMES_AND_RECORDS_CLASS.test(".agent-card")).toBe(true);
  expect(NAMES_A_NAMES_AND_RECORDS_CLASS.test(".staff-only")).toBe(false);
  expect(NAMES_A_NAMES_AND_RECORDS_CLASS.test(".agent-cardboard")).toBe(false);
  expect(NAMES_A_NAMES_AND_RECORDS_CLASS.test(".table-tools .file-note")).toBe(
    true,
  );
  expect("background: var(--amber-tint)").toMatch(/-tint\)/);
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-33 and W1-37) ------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names: a day's own line in a cell, the second line of a
// column's heading, a bill's terms, the element of a questionnaire's
// return-by day and contact with a line of the contact, a form's quiet
// line, the line beside a field, and the due day's own line in the inbox.
const DUE_CLASSES = [
  "day-line",
  "heading-second",
  "terms",
  "questionnaire-return",
  "contact-line",
  "form-note",
  "field-note",
  "due-day-line",
];
const NAMES_A_DUE_CLASS = new RegExp(`\\.(${DUE_CLASSES.join("|")})(?![\\w-])`);

// protects=W1-33, W1-37 and look rules 1, 5, 7 and 15: on paper the element of a questionnaire's return-by day and of the lender's contact is not displayed, by a rule that names it more closely than any rule that displays it on a screen, so that an answer sheet prints as it did; a due day, a return-by day and their mark are blocks of their own under the day they follow, and a bill's terms alone may break between their words, so that no cell asks for more width than a day; and the rules the piece adds write no colour, add no value to the first block, make nothing scroll sideways, stand in no block for a small window, and name no class a digest holds or a money page's;
// fails_when=the block for paper holds no rule that hides `.questionnaire-return`, or a rule for a screen that displays it names it as closely; `.day-line`, `.heading-second` or `span.terms` is no block; `span.terms` is kept on one line or is not in the quiet ink; the mark that follows a day or the terms is set beside it and not under it; a rule of the piece writes a colour, names a value the first block lacks, defines a value, makes an element scroll or stands in a block for a small window; a rule of the piece names a class a digest holds, one of the money pages', of the vendors' records, of what waits first or of rows that name the thing; a class of the piece has no rule; the first block holds another value than it held; the selectors that scroll sideways are other than the five; a digest of the four differs; or the rules that count a bill's cells from the row's end are changed;
// no_claim=the style sheet is read as text: how the days, the terms, the mark and the contact look, and that the Bills table is no wider than its card at 1440px, are the browser file's and the photographs `72` to `79`; that the element is hidden under print media in a browser is `web/e2e/lender-questionnaire.spec.ts`'s. The four digests, the five selectors that scroll sideways, the values of the first block and the rule against a colour outside it are each held by their own tests above, which are unchanged: they are read here once more for this piece's rules alone.
test("the return-by day and the contact are on no paper, and the rules of the due days write no colour and widen nothing", () => {
  // On paper: the element is not displayed.
  const paper = printRules();
  const hidden = ".questionnaires .questionnaire-return";
  expect(ruleOf(hidden, paper).get("display")).toBe("none");
  // On a screen it is laid out by rules that name it less closely, so
  // that the rule for paper is not outranked: no selector of a screen
  // whose last part is the element holds as many classes.
  const classes = (selector: string) => (selector.match(/\./g) ?? []).length;
  const onScreen = selectorsOf(screenRules()).filter(([selector]) =>
    /\.questionnaire-return$/.test(selector),
  );
  expect(onScreen.map(([selector]) => selector).sort()).toEqual([
    ".questionnaire-head + .questionnaire-return",
    ".questionnaire-return",
  ]);
  for (const [selector, body] of onScreen) {
    if (/(^|;)\s*display\s*:/.test(body)) {
      expect(classes(selector), selector).toBeLessThan(classes(hidden));
    }
    // None of them is an id or carries `!important`.
    expect(selector).not.toContain("#");
    expect(body, selector).not.toContain("!important");
  }
  expect(ruleOf(".questionnaire-return").get("display")).toBe("grid");
  // The block for paper names it once, and no block for a small window
  // names it at all.
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  expect(
    everywhere
      .filter(
        ({ query, selector }) =>
          query !== "" && /\.questionnaire-return(?![\w-])/.test(selector),
      )
      .map(({ query, selector }) => `${query} ${selector}`),
  ).toEqual([`print ${hidden}`]);
  // It is drawn as the head is: two columns, names and values.
  expect(ruleOf(".questionnaire-return").get("grid-template-columns")).toBe(
    ruleOf(".questionnaire-head").get("grid-template-columns"),
  );
  expect(ruleOf(".questionnaire-return dt").get("color")).toBe("var(--muted)");
  expect(ruleOf(".questionnaire-return dd").get("overflow-wrap")).toBe(
    "anywhere",
  );
  // Each part of a contact stands on a line of its own.
  expect(ruleOf(".contact-line").get("display")).toBe("block");

  // A day, the second line of a heading and the terms are blocks of
  // their own, and the terms alone may break between their words, in the
  // quiet ink: the cell asks for no more width than its widest day.
  expect(ruleOf(".day-line").get("display")).toBe("block");
  expect(ruleOf(".heading-second").get("display")).toBe("block");
  const terms = ruleOf("span.terms");
  expect(terms.get("display")).toBe("block");
  expect(terms.get("white-space")).toBe("normal");
  expect(terms.get("color")).toBe("var(--muted)");
  expect(
    [...terms.keys()].filter((property) => property.startsWith("background")),
  ).toEqual([]);
  // The mark stands under the day it is about, in a line of its own, and
  // not beside it.
  for (const selector of [".day-line + .pill", ".terms + .pill"]) {
    expect(ruleOf(selector).get("display"), selector).toBe("flex");
  }
  // The rules that count a bill's cells from the row's end are as they
  // were: no cell was added to a bill's row.
  expect(ruleOf(".bills td:nth-last-child(9)").get("white-space")).toBe(
    "nowrap",
  );
  expect(ruleOf(".bills td:nth-last-child(5)").get("white-space")).toBe(
    "nowrap",
  );
  expect(ruleOf(".bills td:nth-last-child(6)").get("min-width")).toBe("9rem");
  // A form's quiet line, and the line beside a field: in the quiet ink,
  // with no ground.
  for (const selector of [".form-note", ".field-note"]) {
    const rule = ruleOf(selector);
    expect(rule.get("color"), selector).toBe("var(--muted)");
    expect(
      [...rule.keys()].filter((property) => property.startsWith("background")),
      selector,
    ).toEqual([]);
  }

  // The two pairs the piece stands on are held by the test of contrast:
  // the mark's, and the quiet ink of the terms and of the two lines.
  const pairs = PAIRS.map(([text, ground]) => `${text} on ${ground}`);
  for (const pair of ["amber-ink on amber-tint", "muted on surface"]) {
    expect(pairs, pair).toContain(pair);
  }

  // The rules of the piece, in every block.
  const ofThePiece = everywhere.filter(({ selector }) =>
    NAMES_A_DUE_CLASS.test(selector),
  );
  expect(ofThePiece.length).toBeGreaterThanOrEqual(14);
  for (const name of DUE_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const values = named();
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    // No colour is written, and every value named is one of the first
    // block's. The property `white-space` is no colour.
    expect(body, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, where).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // None defines a value.
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    // None names a class a digest holds, none begins with a money page's
    // class, and none names a class of the money pages, of the vendors'
    // records, of what waits first or of rows that name the thing.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${where} names ${group}`).toBe(false);
    }
    expect(MONEY_PAGES.test(selector), where).toBe(false);
    for (const names of [
      NAMES_A_MONEY_CLASS,
      NAMES_A_RECORD_CLASS,
      NAMES_A_WAITS_FIRST_CLASS,
      NAMES_A_ROWS_CLASS,
    ]) {
      expect(names.test(selector), `${where} names ${names.source}`).toBe(
        false,
      );
    }
    // On a screen of any width none makes an element scroll, and none
    // stands in a block for a small window; the one rule for paper is the
    // one that hides the element.
    if (query === "") {
      expect(body, where).not.toMatch(/overflow(-[xy])?\s*:/);
    } else {
      expect(where).toBe(`print ${hidden}`);
    }
  }

  // The first block names the values it named before the piece, and
  // nothing after it writes a colour.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
  expect(parts().rest.match(/#[0-9a-f]/gi)).toBeNull();
  // The selectors that scroll sideways on a screen are the five they
  // were: nothing of this piece scrolls.
  const scrolling = selectorsOf(screenRules())
    .filter(([, body]) => /overflow(-x)?\s*:\s*(auto|scroll)/.test(body))
    .map(([selector]) => selector);
  expect([...new Set(scrolling)].sort()).toEqual([
    ".inbox-list",
    ".packet-section",
    ".statement-fund",
    ".table-card",
    ".tabs",
  ]);
  // The four digests are as they were: no rule a board packet or the
  // close desk is drawn by was changed, added or taken out.
  for (const [group, names, count, digest] of HELD) {
    const held = heldRules(names);
    expect(held.length, group).toBe(count);
    expect(digestOf(held.join("\n")), group).toBe(digest);
  }

  // The checks see what they look for.
  expect(
    NAMES_A_DUE_CLASS.test(".questionnaire-head + .questionnaire-return"),
  ).toBe(true);
  expect(NAMES_A_DUE_CLASS.test("span.terms")).toBe(true);
  expect(NAMES_A_DUE_CLASS.test(".questionnaire-head dd.pill")).toBe(false);
  expect(NAMES_A_DUE_CLASS.test(".day-lines")).toBe(false);
  expect("color: #8a5a0c").toMatch(/#[0-9a-f]{3,8}\b/i);
  expect("overflow-x: auto").toMatch(/overflow(-[xy])?\s*:/);
  expect("overflow-wrap: anywhere").not.toMatch(/overflow(-[xy])?\s*:/);
});

// --- Who checked and what was sent
// (docs/specs/r1-who-checked-and-what-was-sent.md, R1-29, R1-30, R1-33) ------

// The classes that piece adds to the screens, each of which a rule of the
// style sheet names. The six of the Bank page, who reconciled and the
// review, are in the list of the money pages' classes above. The seven a
// record is drawn by on both of its pages; the six of the Board packets
// page alone; and the three of an answer sheet: the preparer's block, the
// record that the sheet was sent and the line that says a record was made.
// `signoff-day`, the day of a record, is drawn by both pages and has no
// rule: a day reads as the text of its place.
const REVIEW_CLASSES = [
  "reconciled-by",
  "review",
  "review-line",
  "review-payments",
  "review-action",
  "review-confirm",
];
const SIGNOFF_SHARED_CLASSES = [
  "signoff-record",
  "signoff-how",
  "signoff-by",
  "signoff-none",
  "signoff-earlier",
  "signoff-note",
  "signoff-form",
];
const SIGNOFF_PACKETS_CLASSES = [
  "signoff-cell",
  "signoff-form-heading",
  "signoff-form-of",
  "signoff-fields",
  "signoff-to",
  "signoff-message",
];
const SIGNOFF_SHEET_CLASSES = ["preparer", "sheet-sent", "signoff-done"];
const SIGNOFF_CLASSES = [
  ...REVIEW_CLASSES,
  ...SIGNOFF_SHARED_CLASSES,
  ...SIGNOFF_PACKETS_CLASSES,
  ...SIGNOFF_SHEET_CLASSES,
];
const NAMES_A_SIGNOFF_CLASS = new RegExp(
  `\\.(${SIGNOFF_CLASSES.join("|")})(?![\\w-])`,
);
// The two rules of the piece that name no class of its own: the cells of
// the table of the packets start at the row's top, and a month stays on
// one line.
const SIGNOFF_TABLE_RULES = [
  ".table-card .packets td",
  ".packets td:first-child",
];

/** How many classes a selector names: how closely it names its element. */
function classesOf(selector: string): number {
  return (selector.match(/\./g) ?? []).length;
}

/** Every rule of the whole style sheet, with the query of its block. */
function everyRule(): { query: string; selector: string; body: string }[] {
  return everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
}

// protects=R1-33, money page rule 8 and look rule 7: who reconciled and the review of a reconciliation are drawn by six classes of the Bank page's own, each with a rule that begins with the page's class and stands outside the blocks for a small window; the lines wrap, so that the sum's card does not scroll in a small window; nothing of the review is a pill or a card; and on paper what speaks to the person who is signed in, the sentence for the person who reconciled, the button "Record my review", the confirmation and the line that follows an answer, is not displayed, while who reconciled, the review and the reviewer's payments are;
// fails_when=one of the six classes is missing from the list of the money pages' classes or has no rule; a rule that names one of them does not begin with `.bank-page`, as when a rule is written for `.review-line` alone, or stands in a block for windows under 1100px, 900px or 480px; the block for paper holds no rule that hides `.bank-page .review-action`, that rule declares anything else, or names the element less closely than the rule that lays it out on a screen; the block for paper hides the sum's card, the verdict, the review, its line, the reviewer's payments or who reconciled; a rule of the six declares a ground, a border or round corners; or the line of the review, who reconciled or the confirmation is not let to wrap;
// no_claim=the style sheet is read as text: that a browser does not print the element, that the sum's card does not scroll at 390 by 844 with the confirmation open and how the review looks are the browser file's and the photographs `86`, `87` and `92`. That the list holds the six in its second place too is the test of the row of the button, above, whose list is written out.
test("the review's six classes are the Bank page's own, and what speaks to the person signed in is not printed", () => {
  // The six are in the list of the money pages' classes, after the
  // fifteen it held.
  expect(MONEY_CLASSES).toHaveLength(21);
  expect(MONEY_CLASSES.slice(15)).toEqual(REVIEW_CLASSES);

  // Each has a rule, every rule that names one begins with the Bank
  // page's class, and none stands in a block for a small window.
  const rules = everyRule();
  for (const name of REVIEW_CLASSES) {
    const naming = rules.filter(({ selector }) =>
      new RegExp(`\\.${name}(?![\\w-])`).test(selector),
    );
    expect(
      naming.some(({ query }) => query === ""),
      `.${name} has a rule on a screen`,
    ).toBe(true);
    for (const { query, selector } of naming) {
      expect(selector.startsWith(".bank-page "), selector).toBe(true);
      expect(["", "print"], `${query} ${selector}`).toContain(query);
    }
  }
  const ofTheReview = rules.filter(({ selector }) =>
    new RegExp(`\\.(${REVIEW_CLASSES.join("|")})(?![\\w-])`).test(selector),
  );
  expect(
    ofTheReview.map(({ query, selector }) => `${query} ${selector}`.trim()),
  ).toEqual([
    ".bank-page .reconciled-by",
    ".bank-page .review",
    ".bank-page .review-line",
    ".bank-page .review-payments",
    ".bank-page .review-action",
    ".bank-page .review-action p",
    ".bank-page .review-confirm",
    ".bank-page .review-confirm p",
    "print .bank-page .review-action",
  ]);

  // On paper: what speaks to the person who is signed in is not
  // displayed, by a rule that declares that and nothing else.
  const paper = printRules();
  const hidden = ".bank-page .review-action";
  expect([...ruleOf(hidden, paper)]).toEqual([["display", "none"]]);
  // On a screen the element is laid out by one rule, which names it no
  // more closely, and the block for paper stands after it: the rule for
  // paper is not outranked.
  const onScreen = selectorsOf(screenRules()).filter(([selector]) =>
    /\.review-action$/.test(selector),
  );
  expect(onScreen.map(([selector]) => selector)).toEqual([hidden]);
  expect(ruleOf(hidden).get("display")).toBe("grid");
  for (const [selector, body] of onScreen) {
    expect(classesOf(selector), selector).toBeLessThanOrEqual(
      classesOf(hidden),
    );
    expect(selector).not.toContain("#");
    expect(body, selector).not.toContain("!important");
  }
  const blocks = mediaBlocks();
  expect(blocks[blocks.length - 1]?.query).toBe("print");
  expect(SHEET.indexOf(`${hidden} {`)).toBeGreaterThan(0);
  expect(SHEET.indexOf(`${hidden} {`)).toBeLessThan(
    SHEET.indexOf("@media print"),
  );
  // Who reconciled, the review and the reviewer's payments are printed,
  // in the sum's card under the verdict: the block for paper hides none
  // of them.
  for (const selector of [
    ".bank-page .sum-card",
    ".bank-page .sum-verdict",
    ".bank-page .reconciliation-state",
    ".bank-page .reconciled-by",
    ".bank-page .review",
    ".bank-page .review-line",
    ".bank-page .review-payments",
  ]) {
    expect(ruleOf(selector, paper).has("display"), selector).toBe(false);
  }
  for (const [selector, body] of selectorsOf(paper)) {
    if (/display\s*:\s*none/.test(body)) {
      expect(
        /\.(sum-card|sum-verdict|reconciliation-state|reconciled-by|review|review-line|review-payments)(?![\w-])\s*$/.test(
          selector,
        ),
        selector,
      ).toBe(false);
    }
  }

  // Nothing of the review is a pill or a card: no rule of the six
  // declares a ground, a border or round corners, and none names a pill.
  for (const { selector, body } of ofTheReview) {
    expect(body, selector).not.toMatch(
      /(^|;)\s*(background|border|border-radius|box-shadow)\s*:/,
    );
    expect(selector).not.toMatch(/\.pill\b/);
  }
  // The lines wrap, so that the sum's card does not scroll in a small
  // window: a label that is a long address breaks where it must, and the
  // confirmation's two buttons wrap under its question.
  expect(ruleOf(".bank-page .reconciled-by").get("overflow-wrap")).toBe(
    "anywhere",
  );
  expect(ruleOf(".bank-page .review-line").get("overflow-wrap")).toBe(
    "anywhere",
  );
  expect(ruleOf(".bank-page .review-confirm").get("flex-wrap")).toBe("wrap");
  expect(ruleOf(".bank-page .review-confirm p").get("flex-basis")).toBe("100%");
  // Who reconciled and the reviewer's payments are quiet, as the day is.
  expect(ruleOf(".bank-page .reconciled-by").get("color")).toBe("var(--muted)");
  expect(ruleOf(".bank-page .review-payments").get("color")).toBe(
    "var(--muted)",
  );

  // The checks see what they look for.
  expect(/\.review-action$/.test(".bank-page .review-action")).toBe(true);
  expect(/\.review-action$/.test(".bank-page .review-action p")).toBe(false);
  expect("display: none").toMatch(/display\s*:\s*none/);
});

// protects=R1-29, R1-30 and look rule 7: an answer sheet ends in the preparer's block, which is laid out inside the sheet on a screen and is printed with the sheet, at the edge of the paper and kept whole where it fits; and the record that the sheet was sent, which stands outside the sheet, with its heading, its sentence, its button and its form, is on no paper, by a rule that names it as closely as the rule that lays it out on a screen and stands after it;
// fails_when=the block has no rule inside `.answer-sheet`, or a rule names it outside the sheet; on paper the block, the sheet, the pane or the page is not displayed, the block may be cut in two, or it keeps the padding of a screen; the block for paper holds no rule that hides `.questionnaire-detail .sheet-sent`, that rule declares anything else, or a rule for a screen that lays the element out names it more closely; a rule names the record inside the sheet; or a block for a small window names either;
// no_claim=the style sheet is read as text: that a browser prints the block inside the sheet and not the record is `web/e2e/who-checked.spec.ts`'s, and how both look is judged from the photographs `90` and `91`.
test("an answer sheet prints with its preparer's block kept whole, and without the record that it was sent", () => {
  const rules = everyRule();
  const paper = printRules();

  // The block, on a screen: inside the sheet, under the last answer, off
  // from it by the line every answer has above it.
  const block = ".answer-sheet .preparer";
  const laidOut = ruleOf(block);
  expect(laidOut.get("display")).toBe("grid");
  expect(laidOut.get("border-top")).toBe(ruleOf(".answer").get("border-top"));
  expect(ruleOf(`${block} p`).get("overflow-wrap")).toBe("anywhere");
  const namesTheBlock = rules.filter(({ selector }) =>
    /\.preparer(?![\w-])/.test(selector),
  );
  expect(
    namesTheBlock.map(({ query, selector }) => `${query} ${selector}`.trim()),
  ).toEqual([block, `${block} h3`, `${block} p`, `print ${block}`]);
  for (const { selector } of namesTheBlock) {
    expect(selector.startsWith(".answer-sheet "), selector).toBe(true);
  }

  // On paper it is printed with the sheet: at the edge of the paper, as
  // the sheet's other parts are, and kept whole where it fits.
  expect([...ruleOf(block, paper)]).toEqual([
    ["padding-right", "0"],
    ["padding-left", "0"],
    ["break-inside", "avoid"],
  ]);
  const sheetOnPaper = ruleOf(".answer-sheet .answer", paper);
  expect(sheetOnPaper.get("padding-left")).toBe("0");
  expect(sheetOnPaper.get("break-inside")).toBe("avoid");
  // Nothing on paper hides the block or what it stands in: the sheet, the
  // pane, the columns or the page.
  for (const [selector, body] of selectorsOf(paper)) {
    if (/display\s*:\s*none/.test(body)) {
      expect(/\.preparer(?![\w-])/.test(selector), selector).toBe(false);
      expect(
        /\.(answer-sheet|questionnaire-detail|questionnaire-columns|questionnaires)(?![\w-])\s*$/.test(
          selector,
        ),
        selector,
      ).toBe(false);
    }
  }

  // The record that the sheet was sent: on paper it is not displayed, by
  // a rule that declares that and nothing else.
  const hidden = ".questionnaire-detail .sheet-sent";
  expect([...ruleOf(hidden, paper)]).toEqual([["display", "none"]]);
  // On a screen the element itself is laid out by one rule, which names
  // it no more closely, and the block for paper stands after it: the rule
  // for paper is not outranked.
  const onScreen = selectorsOf(screenRules()).filter(([selector]) =>
    /\.sheet-sent$/.test(selector),
  );
  expect(onScreen.map(([selector]) => selector)).toEqual([hidden]);
  expect(ruleOf(hidden).get("display")).toBe("grid");
  for (const [selector, body] of onScreen) {
    expect(classesOf(selector), selector).toBeLessThanOrEqual(
      classesOf(hidden),
    );
    expect(selector).not.toContain("#");
    expect(body, selector).not.toContain("!important");
  }
  const blocks = mediaBlocks();
  expect(blocks[blocks.length - 1]?.query).toBe("print");
  expect(SHEET.indexOf(`${hidden} {`)).toBeGreaterThan(0);
  expect(SHEET.indexOf(`${hidden} {`)).toBeLessThan(
    SHEET.indexOf("@media print"),
  );
  // The block for paper names the record once, no block for a small
  // window names it or the block, and no rule puts the record inside the
  // sheet: it stands after the button "Print".
  expect(
    rules
      .filter(
        ({ query, selector }) =>
          query !== "" && /\.(sheet-sent|preparer)(?![\w-])/.test(selector),
      )
      .map(({ query, selector }) => `${query} ${selector}`),
  ).toEqual([`print ${hidden}`, `print ${block}`]);
  expect(
    rules.filter(({ selector }) =>
      /\.answer-sheet[^,]*\.sheet-sent/.test(selector),
    ),
  ).toEqual([]);
  // A text a person typed wraps anywhere in the record, and the form's
  // row of fields wraps, so that the document is no wider than a small
  // window with the form open.
  expect(ruleOf(`${hidden} p`).get("overflow-wrap")).toBe("anywhere");
  expect(ruleOf(`${hidden} .signoff-form`).get("flex-wrap")).toBe("wrap");

  // The checks see what they look for.
  expect(/\.sheet-sent$/.test(".questionnaire-detail .sheet-sent")).toBe(true);
  expect(/\.sheet-sent$/.test(".questionnaire-detail .sheet-sent p")).toBe(
    false,
  );
  expect(
    /\.(answer-sheet|questionnaire-detail)(?![\w-])\s*$/.test(
      ".questionnaires .questionnaire-detail",
    ),
  ).toBe(true);
});

// protects=R1-33 and look rules 1, 5, 6, 7 and 15: the rules who checked and what was sent adds to the style sheet are the ones written out here and no other; a record is drawn by one set of rules on both of its pages, which names no page; the two cells of a packet's row wrap their words and hold nothing on one line; a form's fields have one height; and the rules write no colour, add no value to the first block, make nothing scroll sideways, stand in no block for a small window, name no class that begins `packet-`, no pill, no class a digest holds and no class of an earlier piece's list, so that a board packet, the close desk and every other page are drawn as they were;
// fails_when=a rule that names a class of the piece is added, taken out or worded otherwise, or one of the two rules of the table of the packets is; a class of the piece has no rule, or the day of a record gains one; a rule of a class a record is drawn by on both pages begins with a page's class; a cell of what was recorded holds its words on one line or does not let a text with no space break; the fields of a form of a record are not as tall as the vendors'; a rule of the piece writes a colour, names a value the first block lacks, defines a value, declares `overflow`, stands in a block for windows under 1100px, 900px or 480px, names `.pill`, a class that begins `packet-`, a class a digest holds or a class of the vendors' records, of what waits first, of rows that name the thing, of the monthly list, of the inbox's next step, of names and records or of the due days; a rule of the piece that is not the Bank page's begins with a money page's class or names one of its classes; a class that begins `packet-` joins or leaves the style sheet; the first block holds another value than it held; a colour is written after it; the selectors that scroll sideways are other than the five; or one of the four digests differs;
// no_claim=the style sheet is read as text: that the table of the packets is no wider than its card at 1440 by 960 with a text of 200 characters in a cell, that a form's box stands inside a window of 390px and how a record looks are `web/e2e/who-checked.spec.ts`'s and the photographs `86` to `92`. The Board packets list on paper is not designed, and no rule of the piece is written for it. The four digests, the five selectors that scroll sideways, the values of the first block and the rule against a colour outside it are each held by their own tests above, which are unchanged: they are read here once more for this piece.
test("the rules of who checked and what was sent write no colour, widen nothing and leave a packet's rules as they were", () => {
  const rules = everyRule();
  const ofThePiece = rules.filter(
    ({ selector }) =>
      NAMES_A_SIGNOFF_CLASS.test(selector) ||
      SIGNOFF_TABLE_RULES.includes(selector),
  );

  // The rules of the piece, each with the block it stands in: these and
  // no other.
  expect(
    ofThePiece
      .map(({ query, selector }) => `${query} ${selector}`.trim())
      .sort(),
  ).toEqual(
    [
      // A record, on both of its pages.
      ".signoff-record > p",
      ".signoff-none",
      ".signoff-earlier",
      ".signoff-note",
      ".signoff-how",
      ".signoff-by",
      ".signoff-by",
      ".signoff-none",
      ".signoff-note",
      ".signoff-earlier",
      ".signoff-note",
      ".signoff-form",
      ".signoff-form input",
      ".signoff-form select",
      // The Board packets page.
      ".table-card .packets td",
      ".packets td:first-child",
      ".signoff-cell",
      ".signoff-cell button",
      ".table-card > .signoff-note",
      ".table-card > .signoff-form",
      ".signoff-form-heading",
      ".signoff-form-of",
      ".signoff-fields",
      ".signoff-to",
      ".signoff-to input",
      ".table-card > .signoff-message",
      // An answer sheet's record that it was sent, and its block.
      ".questionnaire-detail .sheet-sent",
      ".questionnaire-detail .sheet-sent h3",
      ".questionnaire-detail .sheet-sent p",
      ".questionnaire-detail .sheet-sent .signoff-done",
      ".questionnaire-detail .sheet-sent > button",
      ".questionnaire-detail .sheet-sent .signoff-form",
      ".questionnaire-detail .sheet-sent .signoff-form",
      ".questionnaire-detail .sheet-sent .signoff-form label",
      ".questionnaire-detail .sheet-sent .signoff-form label:last-of-type",
      ".questionnaire-detail .sheet-sent .signoff-form label:last-of-type input",
      ".questionnaire-detail .sheet-sent .signoff-form > :not(label)",
      ".answer-sheet .preparer",
      ".answer-sheet .preparer h3",
      ".answer-sheet .preparer p",
      // The Bank page.
      ".bank-page .reconciled-by",
      ".bank-page .review",
      ".bank-page .review-line",
      ".bank-page .review-payments",
      ".bank-page .review-action",
      ".bank-page .review-action p",
      ".bank-page .review-confirm",
      ".bank-page .review-confirm p",
      // On paper.
      "print .questionnaire-detail .sheet-sent",
      "print .answer-sheet .preparer",
      "print .bank-page .review-action",
    ].sort(),
  );
  // Each class of the piece has a rule, and the day of a record has none.
  for (const name of SIGNOFF_CLASSES) {
    expect(
      ofThePiece.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  expect(
    rules.filter(({ selector }) => /\.signoff-day/.test(selector)),
  ).toEqual([]);

  // A record is drawn by one set of rules on both pages: each of the
  // seven classes has a rule that begins with the class itself, with no
  // page's class in front.
  for (const name of SIGNOFF_SHARED_CLASSES) {
    expect(
      ofThePiece.some(
        ({ query, selector }) =>
          query === "" && new RegExp(`^\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule that names no page`,
    ).toBe(true);
  }
  // Plain words in the quiet ink, and no ground: "Not given" and its kin,
  // who recorded a thing, an earlier record and the line on what a record
  // is.
  for (const name of [
    "signoff-none",
    "signoff-by",
    "signoff-earlier",
    "signoff-note",
  ]) {
    const rule = ruleOf(`.${name}`);
    expect(rule.get("color"), name).toBe("var(--muted)");
    expect(
      [...rule.keys()].filter((property) => property.startsWith("background")),
      name,
    ).toEqual([]);
    expect(rule.has("border-radius"), name).toBe(false);
  }
  // The two pairs the piece stands on are held by the test of contrast.
  const pairs = PAIRS.map(([text, ground]) => `${text} on ${ground}`);
  for (const pair of ["muted on surface", "ink on surface"]) {
    expect(pairs, pair).toContain(pair);
  }

  // A column widens nothing (look rule 15): a cell of what was recorded
  // lets its words wrap, a text with no space among them, and holds
  // nothing on one line; the month and the day a packet was made are the
  // cells that stay on one line.
  const cell = ruleOf(".signoff-cell");
  expect(cell.get("overflow-wrap")).toBe("anywhere");
  expect(cell.has("white-space")).toBe(false);
  for (const { selector, body } of ofThePiece) {
    if (selector !== ".packets td:first-child") {
      expect(body, selector).not.toMatch(/white-space\s*:\s*nowrap/);
    }
  }
  expect(ruleOf(".table-card .packets td").get("vertical-align")).toBe("top");
  // The fields of a form of a record that stand in one row have one
  // height, the vendors' fields' own, and the row wraps.
  for (const selector of [".signoff-form input", ".signoff-form select"]) {
    expect(ruleOf(selector).get("height"), selector).toBe(
      ruleOf(".vendor-field").get("height"),
    );
  }
  expect(ruleOf(".signoff-fields").get("flex-wrap")).toBe("wrap");
  // The line on what a record is and the form of a record stand in the
  // table's card, under the table, each off from what is above it by a
  // line.
  for (const selector of [
    ".table-card > .signoff-note",
    ".table-card > .signoff-form",
  ]) {
    expect(ruleOf(selector).get("border-top"), selector).toBe(
      "1px solid var(--line-soft)",
    );
  }

  const values = named();
  for (const { query, selector, body } of ofThePiece) {
    const where = `${query} ${selector}`;
    // No colour is written, and every value named is one of the first
    // block's. The property `white-space` is no colour.
    expect(body, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, where).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // None defines a value, and none makes an element scroll or cuts it.
    expect(body, where).not.toMatch(/--[a-z-]+\s*:/);
    expect(body, where).not.toMatch(/overflow(-[xy])?\s*:/);
    // None stands in a block for a small window.
    expect(["", "print"], where).toContain(query);
    // None names a pill, a class that begins `packet-` or a class a
    // digest holds.
    expect(selector, where).not.toMatch(/\.pill\b/);
    expect(selector, where).not.toMatch(/\.packet-/);
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${where} names ${group}`).toBe(false);
    }
    // None names a class of an earlier piece's list.
    for (const names of [
      NAMES_A_RECORD_CLASS,
      NAMES_A_WAITS_FIRST_CLASS,
      NAMES_A_ROWS_CLASS,
      NAMES_THE_MONTHLY_LIST,
      NAMES_AN_INBOX_STEP_CLASS,
      NAMES_A_NAMES_AND_RECORDS_CLASS,
      NAMES_A_DUE_CLASS,
    ]) {
      expect(names.test(selector), `${where} names ${names.source}`).toBe(
        false,
      );
    }
    // The Bank page's rules begin with its class, and no other rule of
    // the piece begins with a money page's class or names one of its
    // classes.
    const ofTheBank = new RegExp(
      `\\.(${REVIEW_CLASSES.join("|")})(?![\\w-])`,
    ).test(selector);
    expect(selector.startsWith(".bank-page "), where).toBe(ofTheBank);
    if (!ofTheBank) {
      expect(MONEY_PAGES.test(selector), where).toBe(false);
      expect(NAMES_A_MONEY_CLASS.test(selector), where).toBe(false);
    }
  }
  // No block for a small window names a class of the piece.
  for (const block of mediaBlocks().filter(
    (block) => block.query !== "print",
  )) {
    expect(
      selectorsOf(block.rules).filter(([selector]) =>
        NAMES_A_SIGNOFF_CLASS.test(selector),
      ),
      block.query,
    ).toEqual([]);
  }

  // The classes that begin `packet-` are the ten they were: the piece
  // adds none, so that none meets the digest of a packet's own page.
  expect([...new Set(SHEET.match(/\.packet-[a-z-]+/g) ?? [])].sort()).toEqual([
    ".packet-cover",
    ".packet-form",
    ".packet-form-heading",
    ".packet-note",
    ".packet-note-section",
    ".packet-open",
    ".packet-section",
    ".packet-summary",
    ".packet-title",
    ".packet-version",
  ]);
  // The first block names the values it named before the piece, and
  // nothing after it writes a colour.
  expect([...values.keys()].sort()).toEqual(
    Object.keys({ ...VALUES, ...ADDED }).sort(),
  );
  expect(parts().rest.match(/#[0-9a-f]/gi)).toBeNull();
  // The selectors that scroll sideways on a screen are the five they
  // were: nothing of this piece scrolls.
  const scrolling = selectorsOf(screenRules())
    .filter(([, body]) => /overflow(-x)?\s*:\s*(auto|scroll)/.test(body))
    .map(([selector]) => selector);
  expect([...new Set(scrolling)].sort()).toEqual([
    ".inbox-list",
    ".packet-section",
    ".statement-fund",
    ".table-card",
    ".tabs",
  ]);
  // The four digests are as they were: no rule a board packet or the
  // close desk is drawn by was changed, added or taken out.
  for (const [group, names, count, digest] of HELD) {
    const held = heldRules(names);
    expect(held.length, group).toBe(count);
    expect(digestOf(held.join("\n")), group).toBe(digest);
  }

  // The checks see what they look for.
  expect(NAMES_A_SIGNOFF_CLASS.test(".table-card > .signoff-note")).toBe(true);
  expect(NAMES_A_SIGNOFF_CLASS.test(".bank-page .review-action p")).toBe(true);
  expect(NAMES_A_SIGNOFF_CLASS.test(".answer-sheet .preparer h3")).toBe(true);
  expect(NAMES_A_SIGNOFF_CLASS.test(".signoff-day")).toBe(false);
  expect(NAMES_A_SIGNOFF_CLASS.test(".reviewer")).toBe(false);
  expect(NAMES_A_SIGNOFF_CLASS.test(".packets td")).toBe(false);
  expect("color: #8a5a0c").toMatch(/#[0-9a-f]{3,8}\b/i);
  expect("overflow-x: auto").toMatch(/overflow(-[xy])?\s*:/);
  expect("overflow-wrap: anywhere").not.toMatch(/overflow(-[xy])?\s*:/);
  expect("white-space: nowrap").toMatch(/white-space\s*:\s*nowrap/);
});

// --- Inspections by hand (docs/specs/m4-7-1-inspections.md) ----------------

// A rule of the Inspections page begins with the class of its section.
const INSPECTIONS_PAGE = /^\.inspections-page(?![\w-])/;
// A class of the page's own: the classes of its views and of their parts.
const NAMES_AN_INSPECTION_CLASS = /\.inspections?-[\w-]+/;
// The classes the frame, the views of the rounds and of the rules and what
// the views share are drawn by, each of which a rule of the style sheet
// names. The views two later parts build add classes of their own, which
// are not listed here.
const INSPECTION_CLASSES = [
  "inspection-views",
  "inspection-tools",
  "inspection-form",
  "inspection-fields",
  "inspection-check",
  "inspection-columns",
  "inspection-list",
  "inspection-pane",
  "inspection-pane-close",
  "inspection-picture",
  "inspection-note",
  "inspection-rule",
  "inspection-rule-words",
  "inspection-rule-none",
  "inspection-rule-withdrawn",
  "inspection-rule-text",
  "inspection-rule-source",
  "inspection-rule-replaced",
  "inspection-rule-body",
  "inspection-rule-pickup",
  "inspection-rule-recorded",
];

// The two places of the style sheet the views of two later parts write
// their rules in, and the one inside the block for paper: each a pair of
// comment lines.
const MARKED_PLACES: [string, string][] = [
  ["/* inspections: a round (w1) */", "/* end of w1 */"],
  ["/* inspections: violations and a letter (w2) */", "/* end of w2 */"],
  ["/* inspections: a letter on paper (w2) */", "/* end of w2 on paper */"],
];

/** The rules that stand between a pair of comment lines of the style
 * sheet, without their comments; the place of each line in the file. */
function markedPlace([opening, closing]: [string, string]): {
  from: number;
  to: number;
  rules: string;
} {
  const from = styleSheet.indexOf(opening);
  const to = styleSheet.indexOf(closing);
  return {
    from,
    to,
    rules: styleSheet
      .slice(from + opening.length, to)
      .replace(/\/\*[\s\S]*?\*\//g, ""),
  };
}

// protects=M4-7-1, "The page", and look rules 1, 6, 7 and 13: every rule of the Inspections page begins with the class of its section, so that none reaches another page, and none writes a colour or makes an element scroll, since its tables stand in the card every table stands in; a list stands alone until a thing of it is open, the pane then stands beside it and, below 1100px, before it, as the lender questionnaires lay theirs out; a photograph is drawn no wider than what holds it and keeps its shape; on paper the links of the views, the row of a view's tools and an open form are not printed, and a pane and a kind's card, which do not scroll, are no cards; and the views two later parts build have their marked places, outside every block for a small window, with one inside the block for paper; and, by M4-7-2 criterion 15 as far as the style sheet's text reaches, the two pictures of a proposed closing stand one under the other below 480px, by the one rule of the page in that block;
// fails_when=a selector that names a class of the page does not begin with `.inspections-page`, a rule of the page writes a colour, names a value the first block lacks or declares an overflow that scrolls, a class of the list has no rule, the columns are not one alone and two with a pane, the rule for a narrow window is missing or is outranked by the one that gives two columns, the pane is moved in a wide window or in another block, the picture can be wider than its pane or is given a fixed height, the links of the views or an open form are displayed on paper, a pane or a kind's card keeps its border, its corners, its ground or its shadow on paper, a rule of the page stands in a block for windows under 900px, or another than that of a proposed closing's two pictures in the block under 480px, that rule is missing, gives two columns, stands before the rule it must outrank or sets columns in a wide window, a marked place is missing, written twice, out of order or in the wrong block, a rule between two marks does not name the page's class, or a rule of the page names a class a digest holds or of the money pages;
// no_claim=the style sheet is read as text: that a browser lays the pane out before the list and draws no page wider than a window of 390px is held in a browser, by a later step, and how the page looks is judged from the photographs. The rules the marked places come to hold are their own parts' to hold; this test holds only that each names the page's class.
test("the rules of the inspections begin with the page's class, write no colour, and leave marked places for the views to come", () => {
  const everywhere = everyBlock().flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofThePage = everywhere.filter(
    ({ selector }) =>
      NAMES_AN_INSPECTION_CLASS.test(selector) ||
      INSPECTIONS_PAGE.test(selector),
  );
  expect(ofThePage.length).toBeGreaterThanOrEqual(30);
  const values = named();
  for (const { query, selector, body } of ofThePage) {
    // On a screen every rule begins with the page's class. On paper a
    // rule may name it further on, as the rule that leaves the header of
    // an association out of a letter must.
    expect(
      query === "print"
        ? selector.includes(".inspections-page")
        : INSPECTIONS_PAGE.test(selector),
      selector,
    ).toBe(true);
    // No colour is written, and every value named is one of the first
    // block's.
    expect(body, selector).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, selector).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, selector).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(values.has(name ?? ""), `${selector} names --${name}`).toBe(true);
    }
    // None makes an element scroll: a table stands in `div.table-card`.
    expect(body, selector).not.toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
    // None names a class a digest holds, and none a class of the money
    // pages.
    for (const [group, names] of HELD) {
      expect(names.test(selector), `${selector} names ${group}`).toBe(false);
    }
    expect(NAMES_A_MONEY_CLASS.test(selector), selector).toBe(false);
  }
  for (const name of INSPECTION_CLASSES) {
    expect(
      ofThePage.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }

  // The links of the views: the one in use filled, on the pair the look
  // holds.
  const inUse = ruleOf(
    '.inspections-page .inspection-views a[aria-current="page"]',
  );
  expect(inUse.get("background")).toBe("var(--primary)");
  expect(inUse.get("color")).toBe("var(--on-primary)");
  expect(ruleOf(".inspections-page .inspection-views").get("flex-wrap")).toBe(
    "wrap",
  );

  // The three cards of the page that hold no table.
  for (const card of [
    ".inspections-page .inspection-form",
    ".inspections-page .inspection-pane",
    ".inspections-page .inspection-rule",
  ]) {
    const drawn = ruleOf(card);
    expect(drawn.get("border"), card).toBe("1px solid var(--line)");
    expect(drawn.get("border-radius"), card).toBe("var(--radius)");
    expect(drawn.get("background"), card).toBe("var(--surface)");
    expect(drawn.get("box-shadow"), card).toBe("var(--shadow)");
  }

  // A list and its pane: one column alone, two with a pane.
  const columns = ".inspections-page .inspection-columns";
  const withPane = `${columns}:has(> .inspection-pane)`;
  const pane = ".inspections-page .inspection-pane";
  const one = "minmax(0, 1fr)";
  expect(ruleOf(columns).get("display")).toBe("grid");
  expect(ruleOf(columns).get("grid-template-columns")).toBe(one);
  expect(ruleOf(withPane).get("grid-template-columns")).toBe(
    "minmax(0, 1.35fr) minmax(0, 1fr)",
  );
  // The violations' table has six columns: its list is given more of the
  // row, so that the table stays inside its card beside an open violation
  // at 1440px, which a browser file holds.
  const wideWithPane =
    ".inspections-page .inspection-columns-wide:has(> .inspection-pane)";
  expect(ruleOf(wideWithPane).get("grid-template-columns")).toBe(
    "minmax(0, 1.7fr) minmax(0, 1fr)",
  );
  // It stands after the rule of every list and before the small window's
  // block, and names the columns no more closely than either: so it
  // outranks the first and the one column of a small window outranks it.
  expect(SHEET.indexOf(`${withPane} {`)).toBeGreaterThan(0);
  expect(SHEET.indexOf(`${withPane} {`)).toBeLessThan(
    SHEET.indexOf(`${wideWithPane} {`),
  );
  expect(SHEET.indexOf(`${wideWithPane} {`)).toBeLessThan(
    SHEET.indexOf("@media (max-width: 1100px)"),
  );
  expect(ruleOf(".inspections-page .inspection-list").get("min-width")).toBe(
    "0",
  );
  expect(ruleOf(pane).has("order")).toBe(false);
  // Below 1100px: one column, named with the pane as well, and the pane
  // before its list. No other block holds a rule of the page.
  const blocks = mediaBlocks();
  const narrow =
    blocks.find((block) => block.query === "(max-width: 1100px)")?.rules ?? "";
  for (const selector of [columns, withPane]) {
    expect(
      ruleOf(selector, narrow).get("grid-template-columns"),
      selector,
    ).toBe(one);
  }
  expect(ruleOf(pane, narrow).get("order")).toBe("-1");
  // Below 480px the two pictures of a proposed closing stand one under
  // the other (docs/specs/m4-7-2-photograph-reading.md, criterion 15):
  // the one rule of the page in that block, which follows the rule that
  // sets them side by side and weighs as much, so that it wins.
  const proposed = ".inspections-page .inspection-compare-proposed";
  expect(
    ofThePage
      .filter(({ query }) => query !== "" && query !== "print")
      .map(({ query, selector }) => `${query} ${selector}`),
  ).toEqual([
    `(max-width: 1100px) ${columns}`,
    `(max-width: 1100px) ${withPane}`,
    `(max-width: 1100px) ${pane}`,
    `(max-width: 480px) ${proposed}`,
  ]);
  const small =
    blocks.find((block) => block.query === "(max-width: 480px)")?.rules ?? "";
  expect(ruleOf(proposed, small).get("grid-template-columns")).toBe(one);
  // In a wide window the same element keeps the two columns of every
  // comparison: its own rule there sets no columns.
  expect(ruleOf(proposed).has("grid-template-columns")).toBe(false);
  expect(styleSheet.indexOf("@media (max-width: 480px)")).toBeGreaterThan(
    styleSheet.indexOf("/* end of w2 */"),
  );

  // A photograph: no wider than what holds it, and its shape kept.
  const picture = ruleOf(".inspections-page .inspection-picture");
  expect(picture.get("max-width")).toBe("100%");
  expect(picture.get("height")).toBe("auto");
  expect(picture.has("width")).toBe(false);

  // On paper: no links of the views, no row of tools, no open form; and
  // a pane and a kind's card are no cards.
  const paper = printRules();
  for (const selector of [
    ".inspections-page .inspection-views",
    ".inspections-page .inspection-tools",
    ".inspections-page .inspection-form",
  ]) {
    expect(ruleOf(selector, paper).get("display"), selector).toBe("none");
  }
  for (const selector of [pane, ".inspections-page .inspection-rule"]) {
    const card = ruleOf(selector, paper);
    expect(card.get("border"), selector).toBe("0");
    expect(card.get("border-radius"), selector).toBe("0");
    expect(card.get("background"), selector).toBe("none");
    expect(card.get("box-shadow"), selector).toBe("none");
  }

  // The marked places: each pair of lines once, in the file's order, the
  // first two outside every `@media` block and the third inside the block
  // for paper; and what stands between two lines names the page's class.
  const places = MARKED_PLACES.map(markedPlace);
  for (const [index, [opening, closing]] of MARKED_PLACES.entries()) {
    expect(styleSheet.split(opening), opening).toHaveLength(2);
    expect(styleSheet.split(closing), closing).toHaveLength(2);
    const place = places[index];
    expect(place?.from, opening).toBeGreaterThan(-1);
    expect(place?.to ?? -1, closing).toBeGreaterThan(place?.from ?? 0);
  }
  const [round, violations, letterOnPaper] = places;
  expect(violations?.from ?? 0).toBeGreaterThan(round?.to ?? 0);
  // How many blocks are open where a line stands: none for the first two
  // places, at both of their lines, and one for the third, which is the
  // block for paper.
  const depthAt = (index: number) => {
    const before = styleSheet.slice(0, index).replace(/\/\*[\s\S]*?\*\//g, "");
    return (
      (before.match(/\{/g) ?? []).length - (before.match(/\}/g) ?? []).length
    );
  };
  for (const place of [round, violations]) {
    expect(depthAt(place?.from ?? 0)).toBe(0);
    expect(depthAt(place?.to ?? 0)).toBe(0);
  }
  expect(depthAt(letterOnPaper?.from ?? 0)).toBe(1);
  expect(depthAt(letterOnPaper?.to ?? 0)).toBe(1);
  expect(styleSheet.lastIndexOf("@media", letterOnPaper?.from ?? 0)).toBe(
    styleSheet.indexOf("@media print"),
  );
  for (const [index, place] of places.entries()) {
    for (const [selector] of selectorsOf(place?.rules ?? "")) {
      expect(
        index === 2
          ? selector.includes(".inspections-page")
          : INSPECTIONS_PAGE.test(selector),
        selector,
      ).toBe(true);
    }
  }

  // The checks see what they look for.
  expect(INSPECTIONS_PAGE.test(".inspections-page .inspection-pane")).toBe(
    true,
  );
  expect(INSPECTIONS_PAGE.test(".inspections-page.inspections-letter h1")).toBe(
    true,
  );
  expect(INSPECTIONS_PAGE.test(".inspections-pages .x")).toBe(false);
  expect(INSPECTIONS_PAGE.test(".table-card .inspection-pane")).toBe(false);
  expect(NAMES_AN_INSPECTION_CLASS.test(".table-card .inspection-pane")).toBe(
    true,
  );
  expect(NAMES_AN_INSPECTION_CLASS.test(".questionnaire-detail h2")).toBe(
    false,
  );
});

// --- The violations and a letter (docs/specs/m4-7-1-inspections.md) --------

// The classes the list of the violations, a violation's pane, its two
// forms and a letter are drawn by, each of which a rule between the marks
// of that part names, and no other class of the page's own.
const VIOLATION_CLASSES = [
  "inspection-violations",
  "inspection-violation-street",
  "inspection-violation-heading",
  "inspection-violation-state",
  "inspection-violation-part",
  "inspection-sightings",
  "inspection-notices",
  "inspection-sighting",
  "inspection-sighting-day",
  "inspection-sighting-observation",
  "inspection-sighting-by",
  "inspection-violation-picture",
  "inspection-notice",
  "inspection-closing-reason",
  "inspection-closing-note",
  "inspection-closing-by",
  "inspection-closing-photograph",
  "inspection-violation-acts",
  "inspection-letter-text",
  "inspection-letter-paragraph",
  "inspection-close-reason",
  "inspection-close-reason-name",
  "inspection-reason-choice",
  "inspection-close-why-field",
  "inspection-close-why",
  "inspection-compare",
  "inspection-compared",
  "inspection-compared-words",
  "inspection-letter-print",
  "inspection-letter",
  "inspection-letter-picture",
  // What the reading of the photographs gave a violation's pane
  // (docs/specs/m4-7-2-photograph-reading.md): the sentence that a
  // proposed finding waits on a later photograph, and a proposal to close
  // the violation with its two pictures.
  "inspection-violation-waits",
  "inspection-proposed-closing",
  "inspection-proposed-words",
  "inspection-compare-proposed",
  // What a violation followed gave the pane
  // (docs/specs/s3-a-violation-followed.md): a proposal of its next
  // notice, with the letter as it would be made.
  "inspection-proposed-notice",
];

// The page of one letter, as the frame names its section.
const LETTER_PAGE = ".inspections-page.inspections-letter";

/** What the rules of a sheet declare for one selector, however the
 * selector is broken over lines, later rules over earlier ones. */
function declaredFor(selector: string, sheet: string): Map<string, string> {
  const declared = new Map<string, string>();
  for (const [named, body] of selectorsOf(sheet)) {
    if (named !== selector) {
      continue;
    }
    for (const declaration of body.split(";")) {
      const colon = declaration.indexOf(":");
      if (colon > 0) {
        declared.set(
          declaration.slice(0, colon).trim(),
          declaration.slice(colon + 1).trim(),
        );
      }
    }
  }
  return declared;
}

// protects=M4-7-1 criterion 24 as far as the style sheet's text reaches, "A letter", and look rules 6, 7 and 15: on paper a letter and its photograph stand alone. The block for paper names the letter's page: of the header of an association nothing is printed there, nor the page's title nor the button Print, and the links of the views are printed on no view; the sheet of a letter, a card on a screen that does not scroll, is no card on paper; and each of those rules names the letter's page as closely as the rule that lays the same element out on a screen, so that none is outranked. On a screen a letter's paragraphs keep the line breaks inside them, in a draft as in a letter, the list's table scrolls inside its card and nothing else of the part scrolls, and the two pictures a person compares stand side by side;
// fails_when=the rule that leaves the header out of a letter's page is gone, names the page less closely or stands outside the block for paper, the title or the button Print is displayed on paper, the sheet keeps its border, its corners, its ground, its shadow or its width on paper, a rule that lays a part of the letter's page out on a screen has no rule for paper that names it as closely, a rule between the marks for paper does not name the letter's page, a rule on a screen gives the title or the button a `display` that would outrank the one for paper, a paragraph of a letter loses its line breaks or cannot wrap, a rule of the part declares an overflow that scrolls, a class of the part has no rule, or a rule between the part's marks names a class of the page that is not listed here;
// no_claim=the style sheet is read as text: a page test cannot see paper. That a browser prints the letter and its photograph and nothing else, and draws no page wider than a window of 390px with a violation and its form open, is held in a browser, by a later step, and how the views look is judged from the photographs.
test("a letter's page is named in the block for paper, where the letter and its photograph stand alone", () => {
  const paper = printRules();
  const [, onScreenPlace, onPaperPlace] = MARKED_PLACES.map(markedPlace);
  const between = selectorsOf(onScreenPlace?.rules ?? "");
  const betweenOnPaper = selectorsOf(onPaperPlace?.rules ?? "");
  expect(between.length).toBeGreaterThanOrEqual(30);

  // On paper, between the part's marks: these five rules and no other,
  // each of which names the letter's page.
  expect(betweenOnPaper.map(([selector]) => selector)).toEqual([
    ".shell-content:has(.inspections-page.inspections-letter) > .association-header",
    ".inspections-page.inspections-letter > h1",
    ".inspections-page.inspections-letter .inspection-letter-print",
    ".inspections-page.inspections-letter .inspection-letter",
    ".inspections-page.inspections-letter .inspection-letter-picture",
  ]);
  for (const [selector] of betweenOnPaper) {
    expect(selector.includes(LETTER_PAGE), selector).toBe(true);
    // Each stands in the block for paper itself.
    expect(declaredFor(selector, paper).size, selector).toBeGreaterThan(0);
  }

  // No header of the association, no title and no button; and no links
  // of the views, which the page's own rule hides on every view.
  for (const selector of [
    `.shell-content:has(${LETTER_PAGE}) > .association-header`,
    `${LETTER_PAGE} > h1`,
    `${LETTER_PAGE} .inspection-letter-print`,
    ".inspections-page .inspection-views",
  ]) {
    expect(declaredFor(selector, paper).get("display"), selector).toBe("none");
  }
  // The header is hidden as a board packet's page hides it: by the page
  // it stands above, and so more closely than the rule that lays it out.
  expect(
    declaredFor(
      ".shell-content:has(.board-packet) > .association-header",
      paper,
    ).get("display"),
  ).toBe("none");
  expect(ruleOf(".association-header").get("display")).toBe("flex");

  // The sheet of a letter: a card on a screen, which does not scroll, and
  // no card on paper, as wide as the paper is.
  const sheet = `${LETTER_PAGE} .inspection-letter`;
  const drawn = ruleOf(sheet);
  expect(drawn.get("border")).toBe("1px solid var(--line)");
  expect(drawn.get("border-radius")).toBe("var(--radius)");
  expect(drawn.get("background")).toBe("var(--surface)");
  expect(drawn.get("box-shadow")).toBe("var(--shadow)");
  expect(drawn.get("overflow-wrap")).toBe("anywhere");
  expect(drawn.has("overflow")).toBe(false);
  expect(drawn.has("overflow-x")).toBe(false);
  const printed = declaredFor(sheet, paper);
  expect(printed.get("border")).toBe("0");
  expect(printed.get("border-radius")).toBe("0");
  expect(printed.get("background")).toBe("none");
  expect(printed.get("box-shadow")).toBe("none");
  expect(printed.get("padding")).toBe("0");
  expect(printed.get("max-width")).toBe("none");
  // The photograph is not cut in two by the end of a page.
  expect(
    declaredFor(`${LETTER_PAGE} .inspection-letter-picture`, paper).get(
      "break-inside",
    ),
  ).toBe("avoid");

  // Every rule that lays a part of the letter's page out on a screen has
  // a rule for paper that names that part as closely: the same selector.
  const laidOut = [
    ...new Set(
      selectorsOf(screenRules())
        .map(([selector]) => selector)
        .filter((selector) => selector.startsWith(LETTER_PAGE)),
    ),
  ].sort();
  expect(laidOut).toEqual([
    ".inspections-page.inspections-letter .inspection-letter",
    ".inspections-page.inspections-letter .inspection-letter-picture",
    ".inspections-page.inspections-letter .inspection-letter-print",
  ]);
  for (const selector of laidOut) {
    expect(declaredFor(selector, paper).size, selector).toBeGreaterThan(0);
  }
  // And no rule on a screen gives the title of the page, the button or
  // the sheet a `display`, which a rule for paper would have to outrank.
  for (const [selector, body] of selectorsOf(screenRules())) {
    if (
      /\.inspection-letter(-print|-picture)?(?![\w-])/.test(selector) ||
      /^\.inspections-page(\.[\w-]+)?\s*>\s*h1$/.test(selector)
    ) {
      expect(body, selector).not.toMatch(/\bdisplay\s*:/);
    }
  }
  // Nothing of a letter stands in a block for a small window.
  for (const block of mediaBlocks()) {
    if (block.query !== "print") {
      expect(
        selectorsOf(block.rules).filter(([selector]) =>
          selector.includes("inspection-letter"),
        ),
        block.query,
      ).toEqual([]);
    }
  }

  // On a screen, between the part's marks: every rule begins with the
  // page's class, none makes an element scroll, and the classes named are
  // those of the list above and of what the page's views share.
  const shared = new Set([...INSPECTION_CLASSES, "inspections-letter"]);
  const mine = new Set<string>();
  for (const [selector, body] of between) {
    expect(INSPECTIONS_PAGE.test(selector), selector).toBe(true);
    expect(body, selector).not.toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
    for (const [, name] of selector.matchAll(/\.(inspections?-[\w-]+)/g)) {
      if (name !== "inspections-page" && !shared.has(name ?? "")) {
        mine.add(name ?? "");
      }
    }
  }
  expect([...mine].sort()).toEqual([...VIOLATION_CLASSES].sort());
  expect(VIOLATION_CLASSES).toHaveLength(36);

  // A letter as text, in a draft as in a letter: a paragraph keeps the
  // line breaks inside it, and a long word wraps. The rule names no view,
  // so that the form's draft reads as the letter then reads.
  const paragraph = ruleOf(".inspections-page .inspection-letter-paragraph");
  expect(paragraph.get("white-space")).toBe("pre-line");
  expect(paragraph.get("overflow-wrap")).toBe("anywhere");
  // A note a person typed keeps its line breaks too, and wraps.
  const note = ruleOf(".inspections-page .inspection-closing-note");
  expect(note.get("white-space")).toBe("pre-line");
  expect(note.get("overflow-wrap")).toBe("anywhere");
  expect(
    ruleOf(".inspections-page .inspection-sighting-observation").get(
      "overflow-wrap",
    ),
  ).toBe("anywhere");

  // The list: its table keeps a width and scrolls inside the card every
  // table stands in, and a home's street is a block under its label, so
  // that the cell is no wider than the longer of the two.
  expect(
    ruleOf(".inspections-page .inspection-violations").get("min-width"),
  ).toBe("38rem");
  expect(
    ruleOf(".inspections-page .inspection-violation-street").get("display"),
  ).toBe("block");

  // The two pictures a person compares: side by side, each no wider than
  // its half.
  const compare = ruleOf(".inspections-page .inspection-compare");
  expect(compare.get("display")).toBe("grid");
  expect(compare.get("grid-template-columns")).toBe(
    "repeat(2, minmax(0, 1fr))",
  );
  expect(
    ruleOf(".inspections-page .inspection-compared").get("min-width"),
  ).toBe("0");

  // The checks see what they look for.
  expect(
    declaredFor(".a > .b", ".a\n    > .b {\n  display: none;\n}").get(
      "display",
    ),
  ).toBe("none");
  expect(declaredFor(".a > .c", ".a > .b { display: none; }").size).toBe(0);
  expect(
    /\.inspection-letter(-print|-picture)?(?![\w-])/.test(
      ".inspections-page .inspection-letter-text",
    ),
  ).toBe(false);
  expect(
    /^\.inspections-page(\.[\w-]+)?\s*>\s*h1$/.test(
      ".inspections-page.inspections-letter > h1",
    ),
  ).toBe(true);
});

// --- Where the assessments go, for an owner ---------------------------------
// (docs/specs/m3-4-where-the-assessments-go.md)

// A rule of the page begins with the class of its `main`.
const DUES_PAGE = /^\.portal-dues(?![\w-])/;
// The classes the page's own parts are drawn by, written out: a rule of the
// style sheet names each, and a class the page gains is added here.
const DUES_CLASSES = [
  "dues-association",
  "dues-back",
  "dues-years",
  "dues-lines",
  "dues-fund",
  "dues-note",
];
// A selector that is the page's: it names the class of the page's `main`,
// or a class that begins as the page's own classes do.
const NAMES_THE_DUES_PAGE = /\.(portal-dues|dues-[\w-]+)(?![\w-])/;
// A colour by its word, where a value is written out.
const COLOUR_WORD =
  /\b(white|black|gr[ae]y|silver|red|maroon|orange|yellow|olive|lime|green|aqua|teal|blue|navy|fuchsia|purple)\b/i;

// protects=M3-4 criterion 12 and "The page": every rule of the style sheet for the page of where the assessments go begins with the class of the page's `main`, `.portal-dues`, so that none reaches the owner's home or a page of the staff; none writes a colour or names a value the first block lacks (look rule 1); none makes an element scroll, since the page's tables stand in the card every table stands in (look rule 6); none stands in a block for a small window or for paper, as the page's block says of itself; the link of the year in view is filled on the pair the look holds; and the owner's home has no rule for its link alone;
// fails_when=a selector that names `.portal-dues` or a class that begins `dues-` does not begin with `.portal-dues`, or begins with a class that only starts with those letters; a class of the list has no rule, or a rule names a class of the page that the list lacks; fewer than ten selectors are the page's; a rule of the page writes a `#` colour, a colour function or a colour's word, names a value the first block does not hold, declares an overflow that scrolls, or stands in a block for windows under 1100px, 900px or 480px or in the block for paper; the link of the year in view is not on `--primary` with `--on-primary`; or a rule for the home's link alone comes back;
// no_claim=the style sheet is read as text: that a browser draws no page wider than a window of 390px is held by a browser file, and how the page looks is judged from its photograph. Whether the page needs a rule for paper is not judged here: the test holds that it has none, as its block's comment says. The rules every page shares, a table's and a card's among them, are held by no test (packet rule 2).
test("every rule of the page of where the assessments go begins with the page's class, writes no colour and stands in no block for a small window or for paper", () => {
  // The whole style sheet is read: the rules of a screen, of the three
  // small windows and of paper.
  const blocks = everyBlock();
  expect(blocks.map((block) => block.query)).toEqual([
    "",
    "(max-width: 1100px)",
    "(max-width: 900px)",
    "(max-width: 480px)",
    "print",
  ]);
  const everywhere = blocks.flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofThePage = everywhere.filter(({ selector }) =>
    NAMES_THE_DUES_PAGE.test(selector),
  );
  expect(ofThePage.length).toBeGreaterThanOrEqual(10);
  const values = named();
  for (const { query, selector, body } of ofThePage) {
    // Every rule begins with the page's class, and with no class that only
    // begins with its letters.
    expect(DUES_PAGE.test(selector), selector).toBe(true);
    // It stands outside every `@media` block: in none for a small window,
    // and not in the block for paper.
    expect(query, selector).toBe("");
    // No colour is written: no `#` value, no colour function and no
    // colour's word, once the names of the first block's values are set
    // aside; and every value named is one of that block's.
    const written = body.replace(/var\(\s*--[a-z0-9-]+\s*\)/g, "");
    expect(written, selector).not.toMatch(/#[0-9a-f]/i);
    expect(written, selector).not.toMatch(
      /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\s*\(/i,
    );
    expect(written.replace(/white-space/g, ""), selector).not.toMatch(
      COLOUR_WORD,
    );
    for (const [, name] of body.matchAll(/var\(\s*--([a-z0-9-]+)/g)) {
      expect(values.has(name ?? ""), `${selector} names --${name}`).toBe(true);
    }
    // None makes an element scroll: a table stands in `div.table-card`.
    expect(body, selector).not.toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
  }

  // Every class of the list has a rule, and no rule of the style sheet
  // names a class of the page's that the list lacks.
  for (const name of DUES_CLASSES) {
    expect(
      ofThePage.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const classes = new Set(
    everywhere.flatMap(({ selector }) =>
      [...selector.matchAll(/\.(dues-[\w-]+)/g)].map(([, name]) => name ?? ""),
    ),
  );
  expect([...classes].sort()).toEqual([...DUES_CLASSES].sort());

  // The link of the year in view: filled, on the pair the look holds.
  const inView = ruleOf('.portal-dues .dues-years a[aria-current="page"]');
  expect(inView.get("background")).toBe("var(--primary)");
  expect(inView.get("color")).toBe("var(--on-primary)");

  // The home's link to the page is a row like the two above it: the rule
  // it once had alone is gone.
  expect(
    everywhere.filter(({ selector }) => selector.includes("portal-where")),
  ).toEqual([]);

  // The checks see what they look for.
  expect(DUES_PAGE.test(".portal-dues .dues-note")).toBe(true);
  expect(DUES_PAGE.test(".portal-dues-wide .dues-note")).toBe(false);
  expect(DUES_PAGE.test(".portal-duesx .dues-note")).toBe(false);
  expect(DUES_PAGE.test("main .portal-dues .dues-note")).toBe(false);
  expect(DUES_PAGE.test(".dues-note")).toBe(false);
  expect(NAMES_THE_DUES_PAGE.test(".dues-note")).toBe(true);
  expect(NAMES_THE_DUES_PAGE.test(".table-card .dues-fund h2")).toBe(true);
  expect(NAMES_THE_DUES_PAGE.test("main.portal-dues")).toBe(true);
  expect(NAMES_THE_DUES_PAGE.test(".portal-association")).toBe(false);
  expect("color: #5d6b80").toMatch(/#[0-9a-f]/i);
  expect("color: rgb(93, 107, 128)").toMatch(/\b(rgba?|hsla?)\s*\(/i);
  expect("color: grey").toMatch(COLOUR_WORD);
  expect("color: var(--muted); white-space: nowrap").not.toMatch(/#[0-9a-f]/i);
  expect(
    "border: 1px solid var(--green-ink)".replace(
      /var\(\s*--[a-z0-9-]+\s*\)/g,
      "",
    ),
  ).not.toMatch(COLOUR_WORD);
  expect("overflow-x: auto").toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
  expect("overflow-wrap: anywhere").not.toMatch(
    /overflow(-[xy])?\s*:\s*(auto|scroll)/,
  );
});

// --- A vendor's own view of its invoices ------------------------------------
// (docs/specs/m3-5-a-vendors-own-view.md)

// A rule of the vendor's screens begins with the class of the element the
// vendors' app is drawn in.
const VENDOR_SCREENS = /^\.vendor-portal(?![\w-])/;
// The classes the vendor's screens are drawn by that are their own, written
// out: a rule of the style sheet names each, and a class the screens gain
// is added here.
const VENDOR_SCREEN_CLASSES = [
  "invoice-company",
  "invoice-currency",
  "invoice-figures",
  "invoice-amount",
  "invoice-note",
  "invoice-days",
  "invoice-choice",
  "invoice-table",
  "invoice-number",
  "invoice-for",
  "invoice-day",
  "invoice-paid-day",
  "invoice-how",
  "invoice-record",
  // An invoice a vendor sends (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  "invoice-line",
  "invoice-form",
  "invoice-sent",
  "invoice-reason",
];
// The classes the vendor's screens are drawn by that every page shares:
// the header's, the sign-in card's, a wait's and a failure's, a table's
// card, a column of figures and the button that loads more.
const VENDOR_SHARED_CLASSES = [
  "app-header",
  "top",
  "brand",
  "who",
  "signin",
  "status",
  "error",
  "table-card",
  "number",
  "load-more",
];
// A selector that is the vendor's screens': it names the class of the
// element the app is drawn in, or a class that begins as the screens' own
// classes do.
const NAMES_THE_VENDOR_SCREENS = /\.(vendor-portal|invoice-[\w-]+)(?![\w-])/;

/**
 * What the files of the vendor's screens write as a class, tests aside:
 * every word between the quotation marks of a `className`, each once, A to
 * Z, and beside them every `className` that is worked out and not written.
 */
function classesOfTheVendorScreens(): { written: string[]; worked: string[] } {
  type FileSystem = {
    readFileSync(path: string, encoding: "utf8"): string;
    readdirSync(path: string): string[];
  };
  const node = globalThis as unknown as {
    process: {
      cwd(): string;
      getBuiltinModule(name: "node:fs"): FileSystem;
    };
  };
  const files = node.process.getBuiltinModule("node:fs");
  const folder = `${node.process.cwd()}/src/vendor-portal`;
  const written = new Set<string>();
  const worked = new Set<string>();
  for (const name of files.readdirSync(folder)) {
    if (!/\.tsx$/.test(name) || /\.test\./.test(name)) {
      continue;
    }
    const source = files.readFileSync(`${folder}/${name}`, "utf8");
    for (const [, classes] of source.matchAll(/className="([^"]*)"/g)) {
      for (const one of (classes ?? "").split(/\s+/)) {
        if (one !== "") {
          written.add(one);
        }
      }
    }
    for (const [, how] of source.matchAll(/className=\{([^}]*)\}/g)) {
      worked.add((how ?? "").trim());
    }
  }
  return { written: [...written].sort(), worked: [...worked].sort() };
}

// protects=M3-5 criterion 15, its first half, and "The vendor's screens": every rule of the style sheet for the vendor's screens begins with `.vendor-portal`, the class of the element the vendors' app is drawn in, on a screen, in a small window and on paper, so that none reaches the owner's portal or a page of the staff; the classes those screens are drawn by are that one, the eighteen written out here and ten every page shares, and no other; none of their rules writes a colour or names a value the first block lacks (look rule 1), names a font or an image, or makes an element scroll, since the table stands in the card every table stands in (look rule 6); the three figures stand in a row that wraps, in a card that is named in the block for paper, where it is no card (look rule 7); and on paper the choice, the form that sends an invoice and the button that loads more are not printed;
// fails_when=a selector that names `.vendor-portal` or a class that begins `invoice-` does not begin with `.vendor-portal`, or begins with a class that only starts with those letters, as `.vendor-portals` or `.vendor-portal-x`; a class of the list has no rule, or a rule names a class of the screens that the list lacks; a file of `web/src/vendor-portal/` writes a class that is none of the app's, the list's and the ten shared ones, or works a class out by anything but `pillClass`; a class called shared has no rule of its own outside the vendor's; fewer than twenty-five selectors are the screens'; a rule of the screens writes a `#` colour, a colour function or a colour's word, names a value the first block does not hold, names a font's family or an image, or declares an overflow that scrolls; the figures do not wrap, their card is not a card on a screen or is one on paper; or the choice, the form or the button is printed;
// no_claim=the style sheet and the screens' sources are read as text: a class put together from parts would not be seen, and that a browser draws no page wider than a window of 390px is a browser file's. How the page looks is judged from its photographs. The rules every page shares, the header's, the sign-in card's and a table's among them, are held by no test (packet rule 2).
test("every rule of the vendor's screens begins with .vendor-portal, writes no colour, and the figures' card is no card on paper", () => {
  // The whole style sheet is read: the rules of a screen, of the three
  // small windows and of paper.
  const blocks = everyBlock();
  expect(blocks.map((block) => block.query)).toEqual([
    "",
    "(max-width: 1100px)",
    "(max-width: 900px)",
    "(max-width: 480px)",
    "print",
  ]);
  const everywhere = blocks.flatMap((block) =>
    selectorsOf(block.rules).map(([selector, body]) => ({
      query: block.query,
      selector,
      body,
    })),
  );
  const ofTheScreens = everywhere.filter(({ selector }) =>
    NAMES_THE_VENDOR_SCREENS.test(selector),
  );
  expect(ofTheScreens.length).toBeGreaterThanOrEqual(25);
  const values = named();
  for (const { query, selector, body } of ofTheScreens) {
    const where = `${query} ${selector}`;
    // Every rule begins with the class of the app's element, and with no
    // class that only begins with its letters, in every block.
    expect(VENDOR_SCREENS.test(selector), where).toBe(true);
    // No colour is written: no `#` value, no colour function and no
    // colour's word, once the names of the first block's values are set
    // aside; and every value named is one of that block's.
    const written = body.replace(/var\(\s*--[a-z0-9-]+\s*\)/g, "");
    expect(written, where).not.toMatch(/#[0-9a-f]/i);
    expect(written, where).not.toMatch(
      /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\s*\(/i,
    );
    expect(written.replace(/white-space/g, ""), where).not.toMatch(COLOUR_WORD);
    for (const [, name] of body.matchAll(/var\(\s*--([a-z0-9-]+)/g)) {
      expect(values.has(name ?? ""), `${where} names --${name}`).toBe(true);
    }
    // Nothing for a font or an image: no family, no shorthand that could
    // hold one, and no address.
    expect(body, where).not.toMatch(
      /font-family|(^|;)\s*font\s*:|url\(|image|@font-face/i,
    );
    // None makes an element scroll: the table stands in `div.table-card`.
    expect(body, where).not.toMatch(/overflow(-[xy])?\s*:\s*(auto|scroll)/);
  }

  // Every class of the list has a rule, and no rule of the style sheet
  // names a class of the screens' own that the list lacks.
  for (const name of VENDOR_SCREEN_CLASSES) {
    expect(
      ofTheScreens.some(({ selector }) =>
        new RegExp(`\\.${name}(?![\\w-])`).test(selector),
      ),
      `.${name} has a rule`,
    ).toBe(true);
  }
  const classes = new Set(
    everywhere.flatMap(({ selector }) =>
      [...selector.matchAll(/\.(invoice-[\w-]+)/g)].map(
        ([, name]) => name ?? "",
      ),
    ),
  );
  expect([...classes].sort()).toEqual([...VENDOR_SCREEN_CLASSES].sort());

  // What the screens' own files write as a class: the app's element's,
  // the list's and the ten every page shares, and no other. So a class of
  // the vendor's own cannot stand in a rule that begins otherwise.
  const { written: drawnBy, worked } = classesOfTheVendorScreens();
  expect(drawnBy).toEqual(
    [
      "vendor-portal",
      ...VENDOR_SCREEN_CLASSES,
      ...VENDOR_SHARED_CLASSES,
    ].sort(),
  );
  // The one class that is worked out is a pill's, by the table of states.
  expect(worked).toEqual(["pillClass(state)"]);
  // A class called shared is one: a rule that does not begin with the
  // vendor's class names it.
  for (const name of VENDOR_SHARED_CLASSES) {
    expect(
      everywhere.some(
        ({ selector }) =>
          new RegExp(`\\.${name}(?![\\w-])`).test(selector) &&
          !VENDOR_SCREENS.test(selector),
      ),
      `.${name} is every page's`,
    ).toBe(true);
    expect(NAMES_THE_VENDOR_SCREENS.test(`.${name}`), name).toBe(false);
  }

  // The element the app is drawn in fills the root as a column, and lays
  // nothing out on paper.
  const app = ruleOf(".vendor-portal");
  expect(app.get("display")).toBe("flex");
  expect(app.get("flex-direction")).toBe("column");
  expect(app.get("flex")).toBe("1");
  const paper = printRules();
  expect(ruleOf(".vendor-portal", paper).get("display")).toBe("block");

  // The three figures stand in a row that wraps where the window is
  // small, with no rule of a small window's own.
  const row = ruleOf(".vendor-portal .invoice-figures dl");
  expect(row.get("display")).toBe("flex");
  expect(row.get("flex-wrap")).toBe("wrap");
  // Their card is a card on a screen, which does not scroll, and is named
  // in the block for paper, where it is none (look rule 7).
  const card = ruleOf(".vendor-portal .invoice-figures");
  expect(card.get("border")).toBe("1px solid var(--line)");
  expect(card.get("border-radius")).toBe("var(--radius)");
  expect(card.get("background")).toBe("var(--surface)");
  expect(card.get("box-shadow")).toBe("var(--shadow)");
  expect(
    [...card.keys()].filter((name) => name.startsWith("overflow")),
  ).toEqual([]);
  const cardOnPaper = ruleOf(".vendor-portal .invoice-figures", paper);
  expect(cardOnPaper.get("border")).toBe("0");
  expect(cardOnPaper.get("border-radius")).toBe("0");
  expect(cardOnPaper.get("background")).toBe("none");
  expect(cardOnPaper.get("box-shadow")).toBe("none");
  expect(cardOnPaper.get("padding")).toBe("0");

  // The choice in view: filled, on the pair the look holds. On paper
  // neither the choice nor the button that loads more is printed.
  const inView = ruleOf(
    '.vendor-portal .invoice-choice a[aria-current="page"]',
  );
  expect(inView.get("background")).toBe("var(--primary)");
  expect(inView.get("color")).toBe("var(--on-primary)");
  expect(ruleOf(".vendor-portal .invoice-choice", paper).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".vendor-portal .invoice-form", paper).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".vendor-portal .load-more", paper).get("display")).toBe(
    "none",
  );

  // The checks see what they look for.
  expect(VENDOR_SCREENS.test(".vendor-portal .invoice-how")).toBe(true);
  expect(VENDOR_SCREENS.test(".vendor-portal > p.status")).toBe(true);
  expect(VENDOR_SCREENS.test(".vendor-portal")).toBe(true);
  expect(VENDOR_SCREENS.test(".vendor-portals .invoice-how")).toBe(false);
  expect(VENDOR_SCREENS.test(".vendor-portal-x .invoice-how")).toBe(false);
  expect(VENDOR_SCREENS.test("main .vendor-portal .invoice-how")).toBe(false);
  expect(VENDOR_SCREENS.test(".table-card .invoice-table")).toBe(false);
  expect(VENDOR_SCREENS.test(".invoice-how")).toBe(false);
  expect(NAMES_THE_VENDOR_SCREENS.test(".invoice-how")).toBe(true);
  expect(NAMES_THE_VENDOR_SCREENS.test(".table-card .invoice-table td")).toBe(
    true,
  );
  expect(NAMES_THE_VENDOR_SCREENS.test("div.vendor-portal")).toBe(true);
  // The staff's classes for a vendor's page, and the owner's, are none.
  expect(NAMES_THE_VENDOR_SCREENS.test(".vendor-figures dt")).toBe(false);
  expect(NAMES_THE_VENDOR_SCREENS.test(".vendor-bills td")).toBe(false);
  expect(NAMES_THE_VENDOR_SCREENS.test(".vendor-access")).toBe(false);
  expect(NAMES_THE_VENDOR_SCREENS.test(".portal-unit > .portal-balance")).toBe(
    false,
  );
  expect("color: #5d6b80").toMatch(/#[0-9a-f]/i);
  expect("color: grey").toMatch(COLOUR_WORD);
  expect("font: 12px Inter").toMatch(/(^|;)\s*font\s*:/i);
  expect("margin: 0; font: inherit").toMatch(/(^|;)\s*font\s*:/i);
  expect("font-size: 12px; font-weight: 600").not.toMatch(
    /font-family|(^|;)\s*font\s*:|url\(|image|@font-face/i,
  );
  expect("background-image: none").toMatch(/image/i);
});

// protects=what insurance a vendor must carry (docs/specs/v3-insurance-required.md): on a telephone everything that is pressed or typed in, on the card above the list and in the form of a certificate, is 44 px high or more and a field takes the form's width; and on paper the card above the list is left out;
// fails_when=a button, a box with its words, a field of an amount or the names of others insured is lower than 44 px in the block for a small window, or the card of what is required is printed;
// no_claim=the style sheet is read as text: what a browser computes at 390 by 844 is the browser file's, and how the card looks is judged by eye.
test("the insurance's forms are pressed with a finger, and the card of what is required is not printed", () => {
  const small = mediaBlocks()
    .filter((block) => block.query === "(max-width: 900px)")
    .map((block) => block.rules)
    .join("\n");
  for (const pressed of [
    ".insurance-required button",
    ".insurance-card button",
    ".insurance-tick",
    '.insurance-form input[type="text"]',
    '.insurance-card input:not([type="checkbox"])',
    ".insurance-card textarea",
  ]) {
    expect(ruleOf(pressed, small).get("min-height"), pressed).toBe("44px");
  }
  expect(ruleOf('.insurance-form input[type="text"]', small).get("width")).toBe(
    "100%",
  );
  expect(ruleOf(".insurance-required", printRules()).get("display")).toBe(
    "none",
  );
  expect(ruleOf(".insurance-required").get("display")).not.toBe("none");
});
