// The element of a draft of the Owner reply agent
// (docs/specs/m4-2-2-owner-reply-agent.md, "What `make check` and the demo
// run": "the element of a draft, whose class is `owner-reply-draft` and
// which no other page's element has"), and its rules in the style sheet,
// read as text: one file of the screens writes the class, every rule that
// names it begins with the class of the page's section and writes no
// colour, and what a person is to look at before finalizing stands on the
// pair of what waits for a person.
//
// The classes of what stands inside the element are the page's own,
// `owner-email-draft-…`, and are held with the page's other rules by this
// folder's `styles.test.ts`.
import { expect, test } from "vitest";
import draftSource from "./Draft.tsx?raw";

type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { recursive: true }): string[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
// Vitest runs in `web/`, the folder that holds `src/`.
const SRC = `${node.process.cwd()}/src`;

/** The style sheet without its comments. */
const SHEET = files
  .readFileSync(`${SRC}/styles.css`, "utf8")
  .replace(/\/\*[\s\S]*?\*\//g, "");

const CLASS = "owner-reply-draft";
const NAMES_IT = /\.owner-reply-draft(?![\w-])/;

/** Every rule of the style sheet whose selector names the class, in every
 * window and on paper: each selector, with what its rule declares. */
function rulesOfTheElement(): { selector: string; body: string }[] {
  return [...SHEET.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(
    ([, selectors = "", body = ""]) =>
      selectors
        .split(",")
        .map((selector) => selector.trim().replace(/\s+/g, " "))
        .filter((selector) => NAMES_IT.test(selector))
        .map((selector) => ({ selector, body })),
  );
}

// protects=M4-2-2, "What `make check` and the demo run": the element of a draft has the class `owner-reply-draft`, which one file of the screens writes, `web/src/pages/owner-emails/Draft.tsx`, so that no other page's element has it and a browser file finds a draft by it; the file writes it as a plain text of `className`, for both of the element's forms, and no file of the screens puts the name together another way;
// fails_when=another file of the screens that is no test and no test's support writes the class, as a second page that drew a draft would, `Draft.tsx` no longer writes it, or writes it for one of the two forms alone, or a file builds the name from parts so that a search for it finds nothing;
// no_claim=the files under `web/src` are read as text; the browser files, which stand outside it, are held by `web/src/ownerReplyFiles.test.ts`. That the element is drawn once for an open email is `EmailPaneDraft.test.tsx`'s.
test("one file of the screens writes the class of a draft's element", () => {
  const writers = files
    .readdirSync(SRC, { recursive: true })
    .filter((path) => /\.(ts|tsx)$/.test(path))
    // A test, and what the tests of a page share, name the class to find
    // the element.
    .filter(
      (path) => !/\.test\.tsx?$/.test(path) && !/[sS]upport\.tsx?$/.test(path),
    )
    .filter((path) =>
      files.readFileSync(`${SRC}/${path}`, "utf8").includes(CLASS),
    )
    .sort();
  expect(writers).toEqual(["pages/owner-emails/Draft.tsx"]);
  // Written as a plain text of `className`, once for each of the
  // element's two forms: a drafted email's, and one that needs a person.
  expect(
    draftSource.match(/<div className="owner-reply-draft">/g),
  ).toHaveLength(2);
  // And in no other way: every other place the file names it is a comment.
  expect(
    draftSource
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/^\s*\/\/.*$/gm, "")
      .match(/owner-reply-draft/g),
  ).toHaveLength(2);
  // The check sees what it looks for.
  expect(NAMES_IT.test(".owner-emails-page .owner-reply-draft h3")).toBe(true);
  expect(NAMES_IT.test(".owner-emails-page .owner-reply-drafts")).toBe(false);
  expect(NAMES_IT.test(".owner-emails-page .owner-reply-draft-by")).toBe(false);
});

// protects=M4-2-2, "The page", and look rules 1 and 5: every rule of the style sheet that names the draft's element begins with the class of the page's section, so that none reaches another page, writes no colour and names only values of the first block; the element is a column under the email's text; and what a person is to look at before finalizing, that a document was recorded since and that the home or the letter's day is another, stands on the pair of what waits for a person, amber's ink on amber's tint, which the look holds;
// fails_when=a rule that names the element begins with another class or with none, writes a colour or names a value the first block lacks, the element is no column or loses its place under the text, the two notes stand on another ground or in another ink, or a rule for the element stands in a block for a small window;
// no_claim=the style sheet is read as text: how the draft looks is judged from the photographs, and that nothing of it is wider than a small window is the browser file's.
test("the rules of a draft's element begin with the page's class and write no colour", () => {
  const rules = rulesOfTheElement();
  expect(rules.map(({ selector }) => selector)).toEqual([
    ".owner-emails-page .owner-reply-draft",
    ".owner-emails-page .owner-reply-draft h3",
  ]);
  const first = /^\s*:root\s*\{([^{}]*)\}/.exec(SHEET)?.[1] ?? "";
  const named = new Set(
    [...first.matchAll(/--([a-z0-9-]+)\s*:/g)].map((found) => found[1] ?? ""),
  );
  expect(named.size).toBeGreaterThan(20);
  for (const { selector, body } of rules) {
    expect(selector, selector).toMatch(/^\.owner-emails-page(?![\w-])/);
    expect(body, selector).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(body, selector).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
    expect(body, selector).not.toMatch(/:\s*(white|black|gr[ae]y)\b/i);
    for (const [, name] of body.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
      expect(named.has(name ?? ""), `${selector} --${name}`).toBe(true);
    }
  }
  // A column under the email's text.
  const [element] = rules;
  expect(element?.body).toMatch(/display:\s*grid/);
  expect(element?.body).toMatch(/margin-top:\s*16px/);
  // No rule of it stands in a block for a small window or for paper.
  for (const block of SHEET.matchAll(
    /@media[^{]*\{((?:[^{}]|\{[^{}]*\})*)\}/g,
  )) {
    expect(block[1] ?? "").not.toMatch(NAMES_IT);
  }
  // The two notes a person looks at before finalizing: the pair of what
  // waits for a person.
  const notes =
    /\.owner-emails-page \.owner-email-draft-recorded,\s*\.owner-emails-page \.owner-email-draft-note\s*\{([^{}]*)\}/.exec(
      SHEET,
    )?.[1] ?? "";
  expect(notes).toMatch(/background:\s*var\(--amber-tint\)/);
  expect(notes).toMatch(/color:\s*var\(--amber-ink\)/);
});
