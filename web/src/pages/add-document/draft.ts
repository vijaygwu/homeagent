// The sections of a document that is not saved yet, and what a person can do
// to them before it is (docs/specs/m5-1-association-onboarding.md, "The two
// forms"). The server splits the pasted text; from there on the page holds
// the pieces, and every function here gives new pieces and sends nothing.
//
// A piece is a section, or text that stands in no section, which is shown
// and not saved. No function drops a word of what was pasted: what leaves
// one piece stands in another.
import type { Amends, Split } from "../../api/onboarding";

/** What a person said of an amendment's section: that it replaces the
 * section of its number, or that it is an addition. */
export type Tick = "replaces" | "addition";

/** What the page knows of one line of a piece's text. */
export type Mark = {
  /** The page of the PDF it came from, or null where that is not known. */
  page: number | null;
  /** Whether it looks like a title: "asked" until a person says what it is,
   * and "part" once they said that it is part of the text. Null for every
   * other line. */
  title: "asked" | "part" | null;
};
const NO_MARK: Mark = { page: null, title: null };

export type DraftSection = {
  is: "section";
  /** The piece's own name in the page, which no other piece shares. */
  id: number;
  number: string;
  heading: string;
  body: string;
  /** The line the section began with, as it was pasted, without what of it
   * stands in its text. */
  line: string;
  /** The numbers that are missing before this one. */
  missing: string[];
  /** The numbers its text has at the start of a line. */
  inText: string[];
  /** The article and the number it had there, where numbering begins again
   * under each article. */
  article: { name: string; number: string } | null;
  tick: Tick | null;
  /** Whether a person wrote its number or its heading, so that the line it
   * was pasted with no longer has them. */
  written: boolean;
  /** The page of the PDF it begins on, where that is known. */
  page?: number | null;
  /** One for each line of its text. */
  marks?: readonly Mark[];
};

export type LooseText = {
  is: "loose";
  id: number;
  text: string;
  marks?: readonly Mark[];
};
export type Piece = DraftSection | LooseText;

/** The server's limits (server/documents/). */
export const MOST_SECTIONS = 200;
export const MOST_CHARACTERS = 20_000;
export const MOST_BYTES = 500_000;
export const MOST_NUMBER = 20;
export const MOST_HEADING = 200;
export const MOST_TITLE = 200;

/** What a section is saved with where a person said that it has no heading:
 * the server takes none that is empty. It is no word of the text. */
export const NO_HEADING = "No heading";

/** The longest rest of a line that is a heading. */
const HEADING_LINE = 120;

const NUMBER = /^[A-Za-z0-9.]+$/;

/** How many characters a text has as the server counts them: a sign of two
 * halves is one. */
export function lengthOf(text: string): number {
  return Array.from(text).length;
}

function bytesOf(text: string): number {
  return new TextEncoder().encode(text).length;
}

export function isSection(piece: Piece): piece is DraftSection {
  return piece.is === "section";
}

export function sectionsOf(pieces: readonly Piece[]): DraftSection[] {
  return pieces.filter(isSection);
}

/** A text without the empty lines at its ends. */
function trimmed(text: string): string {
  return text.replace(/^(?:[^\S\n]*\n)+/, "").trimEnd();
}

// --- The lines of a piece ------------------------------------------------------
//
// What is known of a line goes where the line goes. A person's answer to what
// looks like a title is of the line where it stands: a line that comes to
// another section is asked about again.

type Row = Mark & { text: string };

function rowsOf(piece: Piece): Row[] {
  const text = textOf(piece);
  return text === ""
    ? []
    : text
        .split("\n")
        .map((line, at) => ({ ...NO_MARK, ...piece.marks?.[at], text: line }));
}

/** The rows without the empty lines at their ends, as a text and its marks. */
function whole(rows: readonly Row[]): { text: string; marks: Mark[] } {
  const full = rows.map(({ text }) => text.trim() !== "");
  const kept = rows.slice(full.indexOf(true), full.lastIndexOf(true) + 1);
  return {
    text: trimmed(kept.map(({ text }) => text).join("\n")),
    marks: kept.map(({ page, title }) => ({ page, title })),
  };
}

/** Whether a line that comes into a section from outside it could be a title.
 * The server looks at the lines of its own sections alone, and more closely;
 * this errs towards asking. */
function couldBeTitle(text: string): boolean {
  const line = text.trim();
  return (
    CAPITAL.test(line) &&
    lengthOf(line) <= HEADING_LINE &&
    !/[.;:,!?]["'\u201d\u2019)\]]*$/.test(line)
  );
}

/** Rows as they come into another section. */
function movedRows(rows: readonly Row[], fromOutside: boolean): Row[] {
  return rows.map((row) => ({
    ...row,
    title:
      row.title !== null || (fromOutside && couldBeTitle(row.text))
        ? "asked"
        : null,
  }));
}

/** The places, from 0, of a section's lines that wait for a person to say
 * what they are. */
export function titlesAsked(section: DraftSection): number[] {
  return (section.marks ?? []).flatMap(({ title }, at) =>
    title === "asked" ? [at] : [],
  );
}

/** Whether a line is the last of its text, so that it can stand above the
 * section that comes next. */
export function endsTheText(section: DraftSection, at: number): boolean {
  return section.body
    .split("\n")
    .slice(at + 1)
    .every((line) => line.trim() === "");
}

/** Says that a line is part of its section's text. */
export function sayPart(
  pieces: readonly Piece[],
  id: number,
  at: number,
): Piece[] {
  return pieces.map((piece) =>
    piece.id === id && isSection(piece)
      ? {
          ...piece,
          marks: (piece.marks ?? []).map((mark, place) =>
            place === at ? { ...mark, title: "part" as const } : mark,
          ),
        }
      : piece,
  );
}

/** Says it of every line that is left. */
export function sayAllParts(pieces: readonly Piece[]): Piece[] {
  return pieces.map((piece) =>
    isSection(piece) && titlesAsked(piece).length > 0
      ? {
          ...piece,
          marks: (piece.marks ?? []).map((mark) =>
            mark.title === "asked" ? { ...mark, title: "part" as const } : mark,
          ),
        }
      : piece,
  );
}

/** Takes the last line of a section's text out of it: it is a title above the
 * next section, and stands in no section, where it is shown and not saved. The
 * section's text is another now, so a tick it had is taken back. */
export function takeOutTitle(
  pieces: readonly Piece[],
  id: number,
  at: number,
): Piece[] {
  return pieces.flatMap((piece): Piece[] => {
    if (piece.id !== id || !isSection(piece) || !endsTheText(piece, at)) {
      return [piece];
    }
    const rows = rowsOf(piece);
    const left = whole(rows.slice(0, at));
    const title = whole(rows.slice(at).map((row) => ({ ...row, title: null })));
    return [
      {
        ...piece,
        body: left.text,
        marks: left.marks,
        tick: null,
        inText: piece.inText.filter((one) => hasLineOf(left.text, one)),
      },
      { is: "loose", id: nextId(pieces), ...title },
    ];
  });
}

/** A name for a new piece. */
function nextId(pieces: readonly Piece[]): number {
  return pieces.reduce((most, piece) => Math.max(most, piece.id), 0) + 1;
}

/**
 * The pieces of a text as the server split it, in the text's order, each
 * with the line it began with as it was pasted. `pages` has the page of each
 * line, where the text came from a PDF.
 */
export function piecesOf(
  split: Split,
  text: string,
  pages: readonly number[] = [],
): Piece[] {
  const lines = text.split("\n");
  return [
    ...split.sections.map((one) => ({
      at: one.line,
      one,
      is: "section" as const,
    })),
    ...split.outside.map((one) => ({
      at: one.line,
      one,
      is: "loose" as const,
    })),
  ]
    .sort((left, right) => left.at - right.at)
    .map((piece, index, all): Piece => {
      const id = index + 1;
      // The last line of a piece's text is its last that is not empty, so the
      // others are counted back from there.
      let last = (all[index + 1]?.at ?? lines.length + 1) - 1;
      while (last > piece.at && (lines[last - 1] ?? "").trim() === "") {
        last -= 1;
      }
      const marksOf = (text: string, titles: readonly number[]): Mark[] => {
        const count = text === "" ? 0 : text.split("\n").length;
        return Array.from({ length: count }, (_, at) => {
          const line = last - count + 1 + at;
          return {
            page: pages[line - 1] ?? null,
            title: titles.includes(line) ? "asked" : null,
          };
        });
      };
      if (piece.is === "loose") {
        const { text } = piece.one;
        return { is: "loose", id, text, marks: marksOf(text, []) };
      }
      const { number, heading, body, line, missing, article } = piece.one;
      return {
        is: "section",
        id,
        number,
        heading,
        body,
        line: beganWith(lines[line - 1] ?? "", heading, body),
        missing,
        inText: piece.one.numbers_in_text.map((one) => one.number),
        article,
        tick: null,
        written: false,
        page: pages[line - 1] ?? null,
        marks: marksOf(body, piece.one.titles_in_text),
      };
    });
}

/** The first line of a section as it was pasted, without what of it is the
 * section's text already. */
function beganWith(line: string, heading: string, body: string): string {
  const whole = line.trim();
  if (heading === "") {
    // A line with no heading: all but its number is the text's first line.
    const [first = ""] = body.split("\n");
    return first !== "" && whole.endsWith(first)
      ? whole.slice(0, whole.length - first.length).trimEnd()
      : whole;
  }
  const at = whole.indexOf(heading);
  if (at === -1) {
    return whole;
  }
  const after = whole.slice(at + heading.length);
  const rest = after.replace(/^[.!?\s]+/, "");
  return rest !== "" && body.startsWith(rest)
    ? whole.slice(0, whole.length - rest.length).trimEnd()
    : whole;
}

// --- A section that a person begins at a line ----------------------------------

/** What a line says of the section it begins: its number and its heading,
 * where it has a number, and what of it is text already. */
export type Beginning = { number: string; heading: string; rest: string };

const BEGINS =
  /^\s*(?:Section\s+)?([0-9]{1,2}(?:\.[0-9]{1,2})*)\.?(?:\s+(.*)|$)/i;
/** What follows a number of a section begins with a capital letter. */
const CAPITAL = /^\p{Lu}/u;

/** Words that end with a full stop and no sentence: "U.S.", "No." */
const INITIALS =
  /(?:^|\s)(?:[A-Za-z]\.)+[A-Za-z]$|(?:^|\s)(?:No|Mr|Mrs|Ms|Dr|St)$/;

/** A line as the beginning of a section, by the server's own rule for a
 * heading: the words up to the first full stop, or the whole of a short line
 * that has none. Where those are too many there is no heading, and all but
 * the number is text. A line with no number begins with nothing, and is text
 * whole. */
export function beginningOf(line: string): Beginning {
  const found = BEGINS.exec(line);
  const [, number = "", rest = ""] = found ?? [];
  const words = rest.trim();
  if (number === "" || !CAPITAL.test(words)) {
    return { number: "", heading: "", rest: line };
  }
  for (const stop of words.matchAll(/\.(?=\s|$)/g)) {
    const heading = words.slice(0, stop.index).trim();
    if (lengthOf(heading) > HEADING_LINE) {
      break;
    }
    if (!INITIALS.test(heading)) {
      return { number, heading, rest: words.slice(stop.index + 1).trim() };
    }
  }
  return lengthOf(words) <= HEADING_LINE
    ? { number, heading: words, rest: "" }
    : { number, heading: "", rest: words };
}

function begun(
  id: number,
  rows: readonly Row[],
  at: number,
  given: { number: string; heading: string },
): DraftSection {
  const row = rows[at] ?? { ...NO_MARK, text: "" };
  const line = row.text;
  const first = beginningOf(line);
  // A title with no number is a heading whole, where the person says so.
  const isTitle =
    first.number === "" &&
    line.trim() !== "" &&
    line.trim() === given.heading.trim();
  const { number, heading, rest } = isTitle
    ? { number: "", heading: line.trim(), rest: "" }
    : first;
  // A line that gave the heading gives its rest to the text. Where the person
  // wrote another heading the whole line stays in the text: nothing is lost.
  // A line with a number and no heading keeps all but that number.
  const taken =
    heading !== ""
      ? heading === given.heading.trim()
      : number !== "" && number === given.number.trim();
  const { text: body, marks } = whole([
    { ...row, text: taken ? rest : line, title: taken ? null : row.title },
    ...rows.slice(at + 1),
  ]);
  return {
    is: "section",
    id,
    number: given.number.trim(),
    heading: given.heading.trim(),
    body,
    line: taken ? beganWith(line, heading, body) : "",
    missing: [],
    inText: [],
    article: null,
    tick: null,
    written:
      !taken ||
      number !== given.number.trim() ||
      heading !== given.heading.trim(),
    page: row.page,
    marks,
  };
}

/** Whether a line of a text begins with this number. */
function hasLineOf(text: string, number: string): boolean {
  return text.split("\n").some((line) => BEGINS.exec(line)?.[1] === number);
}

/** The text of a piece that a person can begin a section in. */
export function textOf(piece: Piece): string {
  return isSection(piece) ? piece.body : piece.text;
}

/**
 * Begins a section at a line of a piece, with the number and the heading the
 * person gives. What stands above the line stays where it was: in its
 * section, or in no section. A section with nothing above the line keeps its
 * number and has no text, which the page then says. Its text is another
 * now, so a tick it had is taken back.
 */
export function beginSection(
  pieces: readonly Piece[],
  id: number,
  at: number,
  given: { number: string; heading: string },
): Piece[] {
  return pieces.flatMap((piece): Piece[] => {
    if (piece.id !== id) {
      return [piece];
    }
    const rows = rowsOf(piece);
    const below = movedRows(rows.slice(at), !isSection(piece));
    const made = begun(nextId(pieces), below, 0, given);
    const { text: above, marks } = whole(rows.slice(0, at));
    if (!isSection(piece)) {
      return above === "" ? [made] : [{ ...piece, text: above, marks }, made];
    }
    return [
      {
        ...piece,
        body: above,
        marks,
        tick: null,
        inText: piece.inText.filter((one) => hasLineOf(above, one)),
      },
      {
        ...made,
        inText: piece.inText.filter((one) => hasLineOf(made.body, one)),
      },
    ];
  });
}

/** Whether there is a section above this one to join it with. */
export function canJoin(pieces: readonly Piece[], id: number): boolean {
  const at = pieces.findIndex((piece) => piece.id === id);
  return pieces.slice(0, at).some(isSection);
}

/**
 * Joins a section with the one above it: its first line and its text become
 * text there. What stood between the two in no section goes with them, in
 * its place, so that the joined text is what was pasted. A number and a
 * heading that a person wrote go into the text as they wrote them. The
 * section's text is another now, so a tick it had is taken back.
 */
export function joinWithAbove(pieces: readonly Piece[], id: number): Piece[] {
  const at = pieces.findIndex((piece) => piece.id === id);
  const joined = pieces[at];
  const above = pieces.slice(0, at).map(isSection).lastIndexOf(true);
  const target = pieces[above];
  if (
    joined === undefined ||
    target === undefined ||
    !isSection(joined) ||
    !isSection(target)
  ) {
    return [...pieces];
  }
  const between = pieces.slice(above + 1, at).flatMap(rowsOf);
  // What says that there is no heading is no word of the document.
  const words =
    joined.heading.trim() === NO_HEADING ? "" : joined.heading.trim();
  const line = joined.written
    ? `${joined.number.trim()} ${words}`.trim()
    : joined.line;
  // A heading with no number is a title inside a text again.
  const first =
    line === "" ? [] : [{ ...NO_MARK, page: joined.page ?? null, text: line }];
  const { text: body, marks } = whole([
    ...rowsOf(target),
    ...movedRows([...between, ...first], true),
    ...movedRows(rowsOf(joined), false),
  ]);
  // The line it began with is a line of the text now, with its number.
  const own = [BEGINS.exec(line)?.[1]].filter((number) => number !== undefined);
  return [
    ...pieces.slice(0, above),
    {
      ...target,
      body,
      marks,
      tick: null,
      inText: [...target.inText, ...own, ...joined.inText],
    },
    ...pieces.slice(at + 1),
  ];
}

/** The places at which a heading can end sooner: before each of its words
 * but the first. */
export function headingEnds(heading: string): { at: number; text: string }[] {
  if (heading.trim() === NO_HEADING) {
    return [];
  }
  return [...heading.matchAll(/\s+/g)]
    .map((space) => space.index)
    .filter((at) => at > 0 && heading.slice(at).trim() !== "")
    .map((at) => ({ at, text: heading.slice(0, at) }));
}

/** Ends a heading at a place, and puts what stood after it before the
 * section's text. Its text is another now, so a tick it had is taken back. */
export function endHeadingAt(
  pieces: readonly Piece[],
  id: number,
  at: number,
): Piece[] {
  return pieces.map((piece) => {
    if (piece.id !== id || !isSection(piece)) {
      return piece;
    }
    const rest = piece.heading.slice(at).trim();
    if (rest === "") {
      return piece;
    }
    return {
      ...piece,
      heading: piece.heading.slice(0, at).trim(),
      line: piece.line.endsWith(rest)
        ? piece.line.slice(0, -rest.length).trimEnd()
        : piece.line,
      body: [rest, piece.body].filter((text) => text !== "").join("\n"),
      // The person put it into the text, so it is not asked about.
      marks: [
        { page: piece.page ?? null, title: null },
        ...(piece.marks ?? []),
      ],
      tick: null,
    };
  });
}

/** Changes a section's number. What was said of the old number, that it
 * replaces a section or is an addition, is taken back. */
export function changeNumber(
  pieces: readonly Piece[],
  id: number,
  number: string,
): Piece[] {
  return pieces.map((piece) =>
    piece.id === id && isSection(piece) && piece.number !== number
      ? {
          ...piece,
          number,
          missing: [],
          article: null,
          tick: null,
          written: true,
        }
      : piece,
  );
}

export function changeHeading(
  pieces: readonly Piece[],
  id: number,
  heading: string,
): Piece[] {
  return pieces.map((piece) =>
    piece.id === id && isSection(piece) && piece.heading !== heading
      ? { ...piece, heading, written: true }
      : piece,
  );
}

/** Says that a section has no heading. The line it was pasted with stays as
 * it is, unless a person wrote over it before. */
export function sayNoHeading(pieces: readonly Piece[], id: number): Piece[] {
  return pieces.map((piece) =>
    piece.id === id && isSection(piece)
      ? { ...piece, heading: NO_HEADING }
      : piece,
  );
}

export function hasNoHeading(section: DraftSection): boolean {
  return section.heading.trim() === "";
}

/** Says it of every section that has none. */
export function sayNoHeadings(pieces: readonly Piece[]): Piece[] {
  return pieces.map((piece) =>
    isSection(piece) && hasNoHeading(piece)
      ? { ...piece, heading: NO_HEADING }
      : piece,
  );
}

export function setTick(
  pieces: readonly Piece[],
  id: number,
  tick: Tick | null,
): Piece[] {
  return pieces.map((piece) =>
    piece.id === id && isSection(piece) ? { ...piece, tick } : piece,
  );
}

// --- What keeps a document from being saved ------------------------------------

export type Problem =
  | { kind: "no_text" | "no_heading" | "twice" | "sign" }
  | {
      kind: "over";
      what: "text" | "number" | "heading";
      length: number;
      most: number;
    };

/** What is wrong with a section by itself or beside the others. */
export function problemsOf(
  section: DraftSection,
  all: readonly DraftSection[],
): Problem[] {
  const problems: Problem[] = [];
  const number = section.number.trim();
  if (!NUMBER.test(number)) {
    problems.push({ kind: "sign" });
  } else if (all.filter((one) => one.number.trim() === number).length > 1) {
    problems.push({ kind: "twice" });
  }
  if (hasNoHeading(section)) {
    problems.push({ kind: "no_heading" });
  }
  if (section.body.trim() === "") {
    problems.push({ kind: "no_text" });
  }
  for (const [what, text, most] of [
    ["number", number, MOST_NUMBER],
    ["heading", section.heading.trim(), MOST_HEADING],
    ["text", section.body.trim(), MOST_CHARACTERS],
  ] as const) {
    const length = lengthOf(text);
    if (length > most) {
      problems.push({ kind: "over", what, length, most });
    }
  }
  return problems;
}

export type DocumentProblem =
  | { kind: "no_sections" }
  | { kind: "over"; what: "sections" | "bytes"; length: number; most: number };

/** What is wrong with the document as a whole. */
export function documentProblems(
  sections: readonly DraftSection[],
): DocumentProblem[] {
  if (sections.length === 0) {
    return [{ kind: "no_sections" }];
  }
  const problems: DocumentProblem[] = [];
  if (sections.length > MOST_SECTIONS) {
    problems.push({
      kind: "over",
      what: "sections",
      length: sections.length,
      most: MOST_SECTIONS,
    });
  }
  const bytes = sections.reduce(
    (sum, { body }) => sum + bytesOf(body.trim()),
    0,
  );
  if (bytes > MOST_BYTES) {
    problems.push({
      kind: "over",
      what: "bytes",
      length: bytes,
      most: MOST_BYTES,
    });
  }
  return problems;
}

/** The numbers that are missing before a section and that no section has
 * been given since. */
export function stillMissing(
  section: DraftSection,
  all: readonly DraftSection[],
): string[] {
  return section.missing.filter(
    (number) => !all.some((one) => one.number.trim() === number),
  );
}

// --- An amendment ---------------------------------------------------------------
//
// An amendment's section replaces the section of the same number and nothing
// else (document rule 3), for good, and a number can be an accident. So no
// section is saved until a person ticked what it does. What a text names is
// the server's to read and only suggests a number; the guard is the page's.

/** The name under which what the server read of a section is kept: what it
 * reads depends on the number and the text alone. */
export function lookKey(section: { number: string; body: string }): string {
  return `${section.number.trim()}\n${section.body}`;
}

/** Whether a number can be looked up: one with another sign has a problem of
 * its own. */
export function isNumber(number: string): boolean {
  return NUMBER.test(number.trim());
}

/** The one tick a section of an amendment is offered: only a number that
 * stands in the document can replace, and only one that stands nowhere there
 * can be an addition. */
export function tickFor(amends: Amends): Tick {
  return amends.replaces === null ? "addition" : "replaces";
}

/** Whether a person ticked what the section does. Nothing else settles it,
 * whatever its text says. */
export function isTicked(section: DraftSection, amends: Amends): boolean {
  return section.tick === tickFor(amends);
}
