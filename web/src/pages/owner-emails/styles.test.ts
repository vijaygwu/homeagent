// The rules of the style sheet for the Owner emails page
// (docs/specs/m4-2-1-owner-emails.md, "The page", and look rules 1, 6, 7,
// 13 and 15), read as text: every one begins with the page's class,
// writes no colour and makes nothing scroll; the list stands alone until
// an email is open, and the pane before it in a small window; an email's
// text and a letter keep their line breaks; and on paper the pane is no
// card and no form is printed.
import { expect, test } from "vitest";
import addEmailSource from "./AddEmail.tsx?raw";
import addFigureSource from "./AddFigure.tsx?raw";
import addSectionSource from "./AddSection.tsx?raw";
import draftSource from "./Draft.tsx?raw";
import emailPaneSource from "./EmailPane.tsx?raw";
import noticeSource from "./notice.tsx?raw";
import ownerEmailsSource from "./OwnerEmails.tsx?raw";
import replyFormSource from "./ReplyForm.tsx?raw";
import setAsideSource from "./SetAside.tsx?raw";
import senderSource from "./sender.tsx?raw";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
// Vitest runs in `web/`, the folder that holds `src/`. The style sheet is
// read from the disk: a test that imports one is given an empty text.
const styleSheet = node.process
  .getBuiltinModule("node:fs")
  .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8");

/** The style sheet without its comments. */
const SHEET = styleSheet.replace(/\/\*[\s\S]*?\*\//g, "");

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

type Rule = { query: string; selector: string; declared: Map<string, string> };

/** Every selector of a sheet of rules, with what its rule declares. */
function rulesOf(query: string, sheet: string): Rule[] {
  return [...sheet.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(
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
      return selectors.split(",").map((selector) => ({
        query,
        selector: selector.trim().replace(/\s+/g, " "),
        declared,
      }));
    },
  );
}

/** Every rule of the style sheet, in every window and on paper. */
function everyRule(): Rule[] {
  return [
    ...rulesOf("", screenRules()),
    ...mediaBlocks().flatMap((block) => rulesOf(block.query, block.rules)),
  ];
}

// A selector that names a class of the page, and one that begins with the
// page's own class.
const NAMES_THE_PAGE = /\.owner-emails?-/;
const PAGE = /^\.owner-emails-page(?![\w-])/;

/** The rules that name a class of the page. */
function ownRules(): Rule[] {
  return everyRule().filter(({ selector }) => NAMES_THE_PAGE.test(selector));
}

/** What one selector declares, in the block `query` names: the rules of
 * every window for an empty one. */
function ruleOf(selector: string, query = ""): Map<string, string> {
  const declared = new Map<string, string>();
  for (const rule of ownRules()) {
    if (rule.selector === selector && rule.query === query) {
      for (const [property, value] of rule.declared) {
        declared.set(property, value);
      }
    }
  }
  return declared;
}

/** The values the first block names: `--page` is under `page`. */
function named(): Set<string> {
  const first = /^\s*:root\s*\{([^{}]*)\}/.exec(SHEET)?.[1] ?? "";
  return new Set(
    [...first.matchAll(/--([a-z0-9-]+)\s*:/g)].map((found) => found[1] ?? ""),
  );
}

// The files the page is drawn by.
const SOURCES: Record<string, string> = {
  "OwnerEmails.tsx": ownerEmailsSource,
  "EmailPane.tsx": emailPaneSource,
  "Draft.tsx": draftSource,
  "AddEmail.tsx": addEmailSource,
  "ReplyForm.tsx": replyFormSource,
  "AddSection.tsx": addSectionSource,
  "AddFigure.tsx": addFigureSource,
  "SetAside.tsx": setAsideSource,
  "notice.tsx": noticeSource,
  "sender.tsx": senderSource,
};

// The classes of the page that no rule names: each stands in an element a
// rule of its parent reaches, and is the name a test finds it by.
const UNDER_A_PARENTS_RULE = [
  "owner-email-aside-note",
  "owner-email-cited",
  "owner-email-figure",
  "owner-email-hit-section",
  "owner-email-reason",
  "owner-email-source",
];

// protects=M4-2-1, "The page", and look rules 1, 6 and 13: every rule of the Owner emails page begins with the class of its section, so that none reaches another page; none writes a colour, names a value the first block lacks or makes an element scroll, since its table stands in the card every table stands in; the list stands alone until an email is open, the pane then stands beside it, in the two columns the lender questionnaires have, and below 1100px before it, by a rule that is not outranked; no other block for a small window holds a rule of the page; and every class the page's files write is named by a rule, but for the six written out here;
// fails_when=a selector that names a class of the page does not begin with `.owner-emails-page`, a rule of the page writes a colour, names a value the first block lacks or declares an overflow that scrolls, the columns are not one alone and two with a pane, the rule for a small window is missing, names the columns less closely than the rule that gives two or stands before it, the pane is moved in a wide window or in another block, a rule of the page stands in the block under 900px or under 480px, a class a file writes has no rule and is not among the six, or one of the six gains a rule or is written by no file;
// no_claim=the style sheet is read as text: that a browser lays the pane out beside the list, and before it at 390 by 844 with no page wider than its window, is held in a browser, by another part's file, and how the page looks is judged from the photographs.
test("the rules of the page begin with its class, write no colour, and lay the list and its pane out as the questionnaires are", () => {
  const own = ownRules();
  expect(own.length).toBeGreaterThanOrEqual(50);
  const values = named();
  expect(values.size).toBeGreaterThan(20);
  for (const { query, selector, declared } of own) {
    // Every rule begins with the page's class, on a screen and on paper.
    expect(PAGE.test(selector), `${query} ${selector}`).toBe(true);
    for (const [property, value] of declared) {
      const where = `${selector} { ${property}: ${value} }`;
      // No colour is written, and every value named is the first block's.
      expect(value, where).not.toMatch(/#[0-9a-f]{3,8}\b/i);
      expect(value, where).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
      expect(value, where).not.toMatch(/^(white|black|gr[ae]y)\b/i);
      for (const [, name] of value.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
        expect(values.has(name ?? ""), where).toBe(true);
      }
      // None makes an element scroll: the table stands in `div.table-card`.
      if (/^overflow(-[xy])?$/.test(property)) {
        expect(value, where).not.toMatch(/auto|scroll/);
      }
    }
  }
  // The checks see what they look for.
  expect(PAGE.test(".owner-emails-page .owner-email-pane")).toBe(true);
  expect(PAGE.test(".owner-emails-pages .owner-email-pane")).toBe(false);
  expect(PAGE.test(".table-card .owner-email-pane")).toBe(false);
  expect(NAMES_THE_PAGE.test(".table-card .owner-email-pane")).toBe(true);
  expect(NAMES_THE_PAGE.test(".questionnaire-detail h2")).toBe(false);

  // A list and its pane: one column alone, two with a pane.
  const columns = ".owner-emails-page .owner-email-columns";
  const withPane = `${columns}:has(> .owner-email-pane)`;
  const pane = ".owner-emails-page .owner-email-pane";
  const one = "minmax(0, 1fr)";
  expect(ruleOf(columns).get("display")).toBe("grid");
  expect(ruleOf(columns).get("grid-template-columns")).toBe(one);
  expect(ruleOf(withPane).get("grid-template-columns")).toBe(
    "minmax(0, 1.35fr) minmax(0, 1fr)",
  );
  expect(ruleOf(".owner-emails-page .owner-email-list").get("min-width")).toBe(
    "0",
  );
  expect(ruleOf(pane).has("order")).toBe(false);
  // Below 1100px: one column, named with the pane as well, after the rule
  // that gives two, so that it is not outranked; and the pane before its
  // list.
  const narrow = "(max-width: 1100px)";
  for (const selector of [columns, withPane]) {
    expect(
      ruleOf(selector, narrow).get("grid-template-columns"),
      selector,
    ).toBe(one);
  }
  expect(ruleOf(pane, narrow).get("order")).toBe("-1");
  expect(SHEET.indexOf(`${withPane} {`)).toBeGreaterThan(0);
  expect(SHEET.indexOf(`${withPane} {`)).toBeLessThan(
    SHEET.indexOf(`@media ${narrow}`),
  );
  // No other block for a small window holds a rule of the page.
  expect(
    own
      .filter(({ query }) => query !== "" && query !== "print")
      .map(({ query, selector }) => `${query} ${selector}`),
  ).toEqual([
    `${narrow} ${columns}`,
    `${narrow} ${withPane}`,
    `${narrow} ${pane}`,
  ]);

  // Every class the page's files write is named by a rule, but for six.
  // A class of the page is written as a plain text of `className`.
  const written = new Set(
    Object.values(SOURCES).flatMap((source) =>
      [...source.matchAll(/className="([^"]*)"/g)]
        .flatMap(([, classes = ""]) => classes.split(/\s+/))
        .filter((name) => /^owner-emails?-/.test(name)),
    ),
  );
  // No file puts a class of the page together another way.
  for (const [name, source] of Object.entries(SOURCES)) {
    expect(source, name).not.toMatch(/className=\{[^}]*owner-email/);
  }
  expect(written.size).toBeGreaterThan(30);
  const ruled = (name: string) =>
    own.some(({ selector }) =>
      new RegExp(`\\.${name}(?![\\w-])`).test(selector),
    );
  const unruled = [...written].filter((name) => !ruled(name)).sort();
  expect(unruled).toEqual(UNDER_A_PARENTS_RULE);
  // And every class a rule names is one a file writes.
  const inRules = new Set(
    own.flatMap(({ selector }) =>
      [...selector.matchAll(/\.(owner-emails?-[a-z-]*[a-z])/g)].map(
        (found) => found[1] ?? "",
      ),
    ),
  );
  for (const name of inRules) {
    expect(written.has(name), `${name} is written by a file`).toBe(true);
  }
});

// protects=M4-2-1, "The page", and look rules 6, 7 and 15: the two cards of the page that hold no table are cards of the look; an email's text and a letter keep their line breaks and wrap anywhere, so that a long word widens nothing; the day a row was received stays on one line, and whose record an address is on is a block of its own under the sender's line, so that the list gains no column; and on paper the pane, which does not scroll, is no card, and the row of the choice with its button, a form that is open, the two buttons of an email that waits and the link "Close" are not printed, each named as closely as the rule that lays it out on a screen;
// fails_when=the form's card or the pane loses its border, its corners, its ground or its shadow on a screen, an email's text or a letter collapses its line breaks or cannot wrap, a day can break, the record's line stands beside the sender's, the pane keeps its border, corners, ground or shadow on paper, or a form, the buttons, the link "Close" or the row of the choice is displayed on paper or is named there less closely than on a screen;
// no_claim=the style sheet is read as text: a page test cannot see paper, and what a browser prints was not looked at. Printing a reply is not designed: a person copies the letter.
test("an email's text and a letter keep their line breaks, and on paper the pane is no card and no form is printed", () => {
  for (const card of [
    ".owner-emails-page .owner-email-form",
    ".owner-emails-page .owner-email-pane",
  ]) {
    const drawn = ruleOf(card);
    expect(drawn.get("border"), card).toBe("1px solid var(--line)");
    expect(drawn.get("border-radius"), card).toBe("var(--radius)");
    expect(drawn.get("background"), card).toBe("var(--surface)");
    expect(drawn.get("box-shadow"), card).toBe("var(--shadow)");
  }
  // A text a person typed wraps anywhere in the pane.
  expect(
    ruleOf(".owner-emails-page .owner-email-pane").get("overflow-wrap"),
  ).toBe("anywhere");

  // The email's text and a letter: line breaks kept, by the style sheet.
  for (const text of [
    ".owner-emails-page .owner-email-text",
    ".owner-emails-page .owner-email-letter",
  ]) {
    expect(ruleOf(text).get("white-space"), text).toBe("pre-wrap");
    expect(ruleOf(text).get("overflow-wrap"), text).toBe("anywhere");
  }
  // And the files draw each in an element of that class, as text.
  expect(emailPaneSource).toContain(
    '<div className="owner-email-text">{shown.body}</div>',
  );
  expect(emailPaneSource).toContain(
    '<div className="owner-email-letter">{reply.letter}</div>',
  );
  expect(replyFormSource).toMatch(
    /<div className="owner-email-letter" ref=\{letter\} tabIndex=\{-1\}>\s*\{reviewed\.letter\.letter\}\s*<\/div>/,
  );

  // A row: the day on one line, and the record's line a block of its own.
  expect(ruleOf(".owner-emails-page .owner-email-day").get("white-space")).toBe(
    "nowrap",
  );
  for (const line of [
    ".owner-emails-page .owner-email-from",
    ".owner-emails-page .owner-email-table .owner-email-record",
  ]) {
    expect(ruleOf(line).get("display"), line).toBe("block");
    expect(ruleOf(line).get("overflow-wrap"), line).toBe("anywhere");
  }
  expect(
    ruleOf(".owner-emails-page .owner-email-table .owner-email-record").get(
      "color",
    ),
  ).toBe("var(--muted)");
  // The open email's row, on the pair the look holds.
  expect(
    ruleOf(".owner-emails-page .owner-email-table tbody tr.chosen td").get(
      "background",
    ),
  ).toBe("var(--primary-tint)");

  // On paper: the pane is no card.
  const paper = ruleOf(".owner-emails-page .owner-email-pane", "print");
  expect(paper.get("border")).toBe("0");
  expect(paper.get("border-radius")).toBe("0");
  expect(paper.get("background")).toBe("none");
  expect(paper.get("box-shadow")).toBe("none");
  // And these are not printed, each named with the page's class and its
  // own, as the rule that lays it out on a screen names it.
  const notPrinted = [
    ".owner-emails-page > .filters",
    ".owner-emails-page .owner-email-form",
    ".owner-emails-page .owner-email-reply-form",
    ".owner-emails-page .owner-email-review",
    ".owner-emails-page .owner-email-aside-form",
    ".owner-emails-page .owner-email-next",
    ".owner-emails-page .owner-email-close",
    ".owner-emails-page .owner-email-draft-waits",
  ];
  expect(
    everyRule()
      .filter(
        ({ query, selector, declared }) =>
          query === "print" &&
          PAGE.test(selector) &&
          declared.get("display") === "none",
      )
      .map(({ selector }) => selector),
  ).toEqual(notPrinted);
  for (const selector of notPrinted.slice(1)) {
    // Laid out on a screen by a rule of the same selector, which the one
    // for paper follows in the file and so outranks.
    expect(ruleOf(selector).size, selector).toBeGreaterThan(0);
  }
});

// protects=M4-2-1 criterion 18, owner email rule 7 and document rule 4: no file of the page sets HTML: every text the server sends and a person types is given to the page as text, which the page's own files hold to, read as text;
// fails_when=a file of the page's folder that is no test writes `dangerouslySetInnerHTML`, `innerHTML` or `outerHTML`, or another way to parse a text as markup;
// no_claim=the sources are read as text: the ten files that draw, written out here. That a text which holds a tag is drawn as those characters is held by the page tests, with an email, a reply, a letter and a draft that hold one.
test("no file of the page sets HTML", () => {
  expect(Object.keys(SOURCES)).toHaveLength(10);
  for (const [name, source] of Object.entries(SOURCES)) {
    expect(source.length, name).toBeGreaterThan(500);
    expect(
      source.match(
        /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser|createContextualFragment/g,
      ),
      name,
    ).toBeNull();
  }
});

// protects=C2-7: in the list a sender's line has a least width, so that the other columns cannot press its cell down to a letter's width on a telephone, by a rule of its own that declares that width and nothing else; and the rule the line had keeps it a block that may break anywhere, so that an address of any length still breaks inside its cell;
// fails_when=the rule `.owner-emails-page .owner-email-table .owner-email-from` is missing, declares another least width than 11em or anything beside it, stands in a block for one size of window, or the line's own rule loses `display: block` or `overflow-wrap: anywhere` or comes to declare a width;
// no_claim=the style sheet is read as text: that the cell is then as wide as that in a browser, that a line stands in no more than six lines at 390 by 844 and that the table is no wider than its card at 1440 by 960 are the browser file's.
test("a sender's line of the list has a least width of its own, and still breaks anywhere", () => {
  const inTheList = ".owner-emails-page .owner-email-table .owner-email-from";
  expect([...ruleOf(inTheList)]).toEqual([["min-width", "11em"]]);
  // In every window: no block for one size, and none for paper, names it.
  expect(
    ownRules()
      .filter(({ selector }) => selector === inTheList)
      .map(({ query }) => query),
  ).toEqual([""]);
  // The line's own rule is as it was, and declares no width.
  const line = ruleOf(".owner-emails-page .owner-email-from");
  expect([...line]).toEqual([
    ["display", "block"],
    ["overflow-wrap", "anywhere"],
  ]);
});
