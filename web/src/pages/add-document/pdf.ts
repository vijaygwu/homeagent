// What was read of a PDF, and the text that a person makes of it
// (docs/specs/m5-2-a-pdf-that-holds-text.md, "Making the text"). The server
// marks what repeats and what is broken, and stores nothing; from there on the
// page holds the reading, and every function here is plain and sends nothing.
//
// Nothing is left out or put together but what a person sees and can undo.
import type { Pdf, PdfDoubt, PdfHyphen, PdfPage } from "../../api/onboarding";

/** The server's limit for a file. It is looked at before a file is sent. */
export const MOST_FILE_BYTES = 20_000_000;

/** How a broken word is written: put together, with its hyphen, or left as it
 * is, on two lines. */
export type Written = "joined" | "kept" | null;

/** A reading, and what a person said of it since. */
export type PdfReading = {
  pdf: Pdf;
  /** The repeated lines that stay in the text, by their name. */
  staying: readonly string[];
  /** One for each word of `pdf.hyphens`. */
  words: readonly Written[];
  /** Whether the person said that they looked at the pages. */
  looked: boolean;
};

export function begunWith(pdf: Pdf): PdfReading {
  return {
    pdf,
    staying: [],
    words: pdf.hyphens.map((one) => one.suggested),
    looked: false,
  };
}

/** How many letters a page gave: its signs that are no white space, without
 * the lines that repeat. */
export function lettersOf(page: PdfPage): number {
  return page.lines
    .filter((line) => !line.repeated)
    .reduce((sum, { text }) => sum + (text.match(/\S/gu)?.length ?? 0), 0);
}

export function needsALook(page: PdfPage): boolean {
  return page.state !== "read" || page.doubts.length > 0;
}

// --- Lines that repeat -----------------------------------------------------------

/** A line that stands on many pages: the same on each, or the same but for one
 * number that goes up with the pages. */
export type Repeated = {
  /** Names it among the others. A person is never shown it: each line is shown
   * as it stands. */
  name: string;
  lines: { page: number; text: string }[];
  /** The pages it stands on, each once: a title can be in a header and in a
   * footer. */
  pages: number[];
  /** Whether every one of its lines is the same. If not, their number goes up
   * with the pages. */
  isSame: boolean;
};

/** The server looks at no more numbers of a line. */
const MOST_NUMBERS = 10;

/** What a line can be on other pages, as the server has it (`_same_as` in
 * `server/pdfreading/report.py`): the same but for one number that is as far
 * ahead of the page there, for each of its numbers, or the same. */
function kindsOf(text: string, page: number): { key: string; name: string }[] {
  const words = folded(text);
  const numbers = [...words.matchAll(/[0-9]+/g)];
  const counting = numbers.length > MOST_NUMBERS ? [] : numbers;
  return [
    ...counting.map((found) => {
      const after = found.index + found[0].length;
      const name = `${words.slice(0, found.index)}#${words.slice(after)}`;
      return { key: `${Number(found[0]) - page} ${name}`, name };
    }),
    { key: `= ${words}`, name: words },
  ];
}

/** Whether two lines are one but for the white space in them. */
function sameWords(one: string, other: string): boolean {
  return folded(one) === folded(other);
}
function folded(text: string): string {
  return text.trim().split(/\s+/).join(" ");
}

type Grouped = {
  groups: Repeated[];
  /** The group of each line that repeats, by its page and its place there. */
  nameAt: ReadonlyMap<string, string>;
};
const grouped = new WeakMap<Pdf, Grouped>();

/** Each line that repeats is of the kind that stands on the most pages. */
function groupsOf(pdf: Pdf): Grouped {
  const known = grouped.get(pdf);
  if (known !== undefined) {
    return known;
  }
  const lines = pdf.pages.flatMap(({ page, lines: all }) =>
    all.flatMap(({ text, repeated }, at) =>
      repeated ? [{ page, at, text, kinds: kindsOf(text, page) }] : [],
    ),
  );
  const pagesOf = new Map<string, Set<number>>();
  for (const { page, kinds } of lines) {
    for (const { key } of kinds) {
      const on = pagesOf.get(key) ?? new Set();
      pagesOf.set(key, on.add(page));
    }
  }
  const on = (key: string) => pagesOf.get(key)?.size ?? 0;
  const byKey = new Map<string, Repeated>();
  const names = new Set<string>();
  const nameAt = new Map<string, string>();
  for (const { page, at, text, kinds } of lines) {
    const kind = kinds.reduce((most, one) =>
      on(one.key) > on(most.key) ? one : most,
    );
    let group = byKey.get(kind.key);
    if (group === undefined) {
      let { name } = kind;
      while (names.has(name)) {
        name += "'";
      }
      names.add(name);
      group = { name, lines: [], pages: [], isSame: true };
      byKey.set(kind.key, group);
    }
    group.isSame &&= sameWords(group.lines[0]?.text ?? text, text);
    group.lines.push({ page, text });
    if (group.pages.at(-1) !== page) {
      group.pages.push(page);
    }
    nameAt.set(`${page} ${at + 1}`, group.name);
  }
  const made = { groups: [...byKey.values()], nameAt };
  grouped.set(pdf, made);
  return made;
}

export function repeatedLines(pdf: Pdf): Repeated[] {
  return groupsOf(pdf).groups;
}

/** Whether a line, by its place on its page from 1, is not in the text as the
 * person has it now. */
export function isLeftOut(
  { pdf, staying }: Pick<PdfReading, "pdf" | "staying">,
  page: number,
  place: number,
): boolean {
  const name = groupsOf(pdf).nameAt.get(`${page} ${place}`);
  return name !== undefined && !staying.includes(name);
}

// --- The text --------------------------------------------------------------------

/** A text and the page that each of its lines came from. */
export type Made = { text: string; pages: number[] };

type Row = { page: number; place: number; text: string; repeated: boolean };

/** The text as the person has it now. */
export function textOfReading(reading: PdfReading): Made {
  const { pdf, words } = reading;
  const rows: Row[] = pdf.pages.flatMap(({ page, lines }) =>
    lines
      .map(({ text, repeated }, at) => ({
        page,
        place: at + 1,
        text,
        repeated,
      }))
      .filter((row) => !isLeftOut(reading, row.page, row.place)),
  );
  const at = new Map(
    rows.map((row, place) => [`${row.page} ${row.place}`, place]),
  );
  // From the last to the first: a word that is broken twice is put together
  // from its end.
  const gone = new Set<Row>();
  for (const [index, hyphen] of [...pdf.hyphens.entries()].reverse()) {
    const place = at.get(`${hyphen.page} ${hyphen.line}`);
    const written = words[index] ?? null;
    if (place === undefined || written === null) {
      continue;
    }
    const upper = rows[place];
    const lower = rows
      .slice(place + 1)
      .find((row) => !row.repeated && !gone.has(row) && row.text.trim() !== "");
    if (upper !== undefined && lower !== undefined) {
      putTogether(upper, lower, hyphen, written);
      if (lower.text === "") {
        gone.add(lower);
      }
    }
  }
  const left = rows.filter((row) => !gone.has(row));
  return {
    text: left.map(({ text }) => text).join("\n"),
    pages: left.map(({ page }) => page),
  };
}

/** Writes a broken word whole at the end of the upper line, and takes its
 * second half, with the sign that may follow it, out of the lower one. */
function putTogether(
  upper: Row,
  lower: Row,
  { joined, kept }: PdfHyphen,
  written: "joined" | "kept",
) {
  const above = upper.text.slice(0, -1);
  const below = lower.text.trimStart();
  // The word can have hyphens of its own: the right one is the last at which
  // both lines hold their half.
  for (let end = kept.length - 2; end > 0; end -= 1) {
    const [first, second] = [kept.slice(0, end), kept.slice(end + 1)];
    if (
      kept[end] === "-" &&
      above.endsWith(first) &&
      below.startsWith(second)
    ) {
      const [rest = ""] = /^\S*/.exec(below.slice(second.length)) ?? [];
      const word = written === "joined" ? joined : kept;
      upper.text = `${above.slice(0, above.length - first.length)}${word}${rest}`;
      lower.text = below.slice(second.length + rest.length).trimStart();
      return;
    }
  }
}

/** The pages of a text's lines once the text is sent without the white space
 * around it: the empty lines above it are gone. */
export function pagesOfSent(made: Made | null, text: string): number[] {
  if (made === null || made.text !== text) {
    return [];
  }
  const above = text.slice(0, text.length - text.trimStart().length);
  return made.pages.slice(above.split("\n").length - 1);
}

// --- What is said of the pages ------------------------------------------------------

/** "Page 1", "Pages 4 and 40 to 52". */
export function pagesWords(pages: readonly number[]): string {
  const runs: [number, number][] = [];
  for (const page of [...pages].sort((one, other) => one - other)) {
    const last = runs.at(-1);
    if (last !== undefined && page === last[1] + 1) {
      last[1] = page;
    } else {
      runs.push([page, page]);
    }
  }
  const parts = runs.flatMap(([from, to]) =>
    from === to
      ? [`${from}`]
      : to === from + 1
        ? [`${from}`, `${to}`]
        : [`${from} to ${to}`],
  );
  return `${pages.length === 1 ? "Page" : "Pages"} ${listed(parts)}`;
}

function listed(parts: readonly string[]): string {
  return parts.length < 2
    ? parts.join("")
    : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
}

/** The most pages whose counts of letters are named in one sentence. The list
 * of the pages has each. */
const MOST_COUNTED = 5;

function littleWords(found: readonly PdfPage[], picture: boolean): string {
  const pages = pagesWords(found.map(({ page }) => page));
  const counts = found.map((page) => `${lettersOf(page)}`);
  const [count] = counts;
  const holds = picture
    ? found.length === 1
      ? " It holds a picture."
      : " They hold a picture each."
    : "";
  if (found.length === 1) {
    return `${pages} gave little: ${count} ${count === "1" ? "letter" : "letters"}.${holds}`;
  }
  return found.length <= MOST_COUNTED
    ? `${pages} gave little: ${listed(counts)} letters.${holds}`
    : `${pages} gave little: under 200 letters each.${holds}`;
}

const DOUBTS: Record<PdfDoubt, (pages: string, one: boolean) => string> = {
  picture_text: (pages, one) =>
    `${pages} ${one ? "is a picture" : "are pictures"} with text added by a scanner's software. Letters and numbers can be wrong. Compare every amount and number of days.`,
  columns_or_table: (pages, one) =>
    `${pages} ${one ? "seems" : "seem"} to hold columns or a table. ${one ? "Its" : "Their"} words may be in the wrong order.`,
  drawn_later: (pages, one) =>
    `${pages} ${one ? "has" : "have"} words that were drawn after the rest of their line. They can stand below it, or at the end of the page. Look where they belong.`,
  not_read_parts: (pages, one) =>
    `${pages} ${one ? "has" : "have"} notes or filled-in fields that are not in this text.`,
  signs_not_read: (pages, one) =>
    `${pages} ${one ? "holds" : "hold"} signs that could not be read. Each is shown as \uFFFD. One can stand for a number.`,
  raised_number: (pages, one) =>
    `${pages} ${one ? "has" : "have"} a small raised number, as of a note, right behind another number. A space was put between the two.`,
  may_be_missing: (pages, one) =>
    `${pages} ${one ? "is" : "are"} drawn in a way that code reads only in part. Something may be missing or wrong. Compare every line.`,
};

/** Each thing that a person should look at in the PDF, with its pages. No page
 * is called empty: letters that are drawn look the same to code. */
export function doubtsOf(pdf: Pdf): string[] {
  const { pages } = pdf;
  const of = (state: PdfPage["state"], picture?: boolean) =>
    pages.filter(
      (page) =>
        page.state === state &&
        (picture === undefined || page.has_picture === picture),
    );
  const numbers = (found: readonly PdfPage[]) =>
    pagesWords(found.map(({ page }) => page));
  const said: string[] = [];
  if (pdf.repaired) {
    said.push(
      `This file is damaged. ${pages.length === 1 ? "1 page was" : `${pages.length} pages were`} found. Check that the PDF has as many.`,
    );
  }
  const say = (
    found: readonly PdfPage[],
    words: (found: readonly PdfPage[]) => string,
  ) => {
    if (found.length > 0) {
      said.push(words(found));
    }
  };
  say(of("failed"), (found) => `${numbers(found)} could not be read.`);
  say(of("none", false), (found) => `${numbers(found)} gave no text.`);
  say(
    of("none", true),
    (found) =>
      `${numbers(found)} gave no text and ${found.length === 1 ? "holds a picture" : "hold a picture each"}.`,
  );
  say(of("little", false), (found) => littleWords(found, false));
  say(of("little", true), (found) => littleWords(found, true));
  say(
    of("unreadable"),
    (found) => `${numbers(found)} gave letters that make no words.`,
  );
  for (const [doubt, words] of Object.entries(DOUBTS)) {
    say(
      pages.filter((page) => page.doubts.includes(doubt as PdfDoubt)),
      (found) => words(numbers(found), found.length === 1),
    );
  }
  for (const { page, lines, raised } of pages) {
    for (const at of raised) {
      said.push(`Page ${page}, line ${at}: "${lines[at - 1]?.text.trim()}"`);
    }
  }
  if (pdf.attachments) {
    said.push("Other files are attached to this PDF. They were not read.");
  }
  return said;
}
