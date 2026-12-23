// The words of the form that adds a document
// (docs/specs/m5-1-association-onboarding.md, "The two forms"), and nowhere
// else.
import type { SplitQuestion } from "../../api/onboarding";
import { type DocumentKind, oneOfKind } from "../documentKinds";
import { NOT_ALLOWED, NOT_SAVED, type Refused } from "../owner-emails/words";
import {
  type DocumentProblem,
  type DraftSection,
  NO_HEADING,
  type Problem,
} from "./draft";

export const ADD_A_DOCUMENT = "Add a document";
/** What stands where the form is off: a hosted copy holds made-up data
 * alone, and takes no document from a person. */
export const ENTRY_OFF = "Documents cannot be added on this copy.";
export const ENTRY_NOT_KNOWN = "Could not see whether documents can be added.";

export const LEAVE_OUT_CONTENTS = "Leave out the table of contents.";
export const NOTHING_TO_AMEND =
  "No document is recorded that an amendment could amend.";
export const SHOW_SECTIONS = "Show the sections";
export const SAVE = "Save the document";
/** Always beside the button that saves. */
export const FOR_GOOD =
  "A document cannot be changed or deleted once it is saved.";

// --- The two questions ---------------------------------------------------------

export const CONTENTS_QUESTION =
  "The numbers and headings begin again. Is what stands above a table of contents?";

/** Asked where a line that a number begins stands under one that ended no
 * sentence. */
export function wrappedQuestion(
  question: Extract<SplitQuestion, { kind: "wrapped" }>,
): string {
  return `Line ${question.line} begins with ${question.number}: "${question.heading}". The line above it ends no sentence: "${question.above}". Does section ${question.number} begin here?`;
}
/** The later lines that wait for the same answer, above the one press for them
 * all. */
export const THE_REST = "The same is asked of each of these lines:";
export function restWords(
  line: Extract<SplitQuestion, { kind: "wrapped" }>["rest"][number],
): string {
  return `Line ${line.line} begins with ${line.number}: "${line.heading}". Above it: "${line.above}"`;
}
/** Where the server gives a part of them. Nothing is said of all at once then. */
export function moreWait(lines: number): string {
  return `${lines} more ${lines === 1 ? "line waits" : "lines wait"} and ${lines === 1 ? "is" : "are"} not listed.`;
}
/** In the place of the press, where it would answer for more than can be. */
export const TOO_MANY_WAIT =
  "Too many lines are waiting to be answered here. Go back and add the document in parts.";
export const EACH_BEGINS = "Each of the rest begins a section, this one too";
export const IT_BEGINS_HERE = "Yes, the section begins here";
export const IT_GOES_ON = "No, it goes on from the line above";

export function twiceQuestion(
  question: Extract<SplitQuestion, { kind: "twice" }>,
): string {
  return `Section ${question.number} stands twice: ${question.first_heading}, and ${question.later_heading}. Which is the section?`;
}

// --- What a section says before it is saved --------------------------------------

export function looseWords(characters: number): string {
  return characters === 1
    ? "1 character is in no section and will not be saved"
    : `${characters} characters are in no section and will not be saved`;
}

export function missingWords(number: string): string {
  return `Section ${number} is missing before this one.`;
}

export function numbersInText(numbers: readonly string[]): string {
  return `Lines in this section begin with a number: ${numbers.join(", ")}. Split it there if one is a section.`;
}

/** Said once, above the sections. */
export const AGAIN_UNDER_EACH =
  "This document numbers its sections again under each article.";

export function savedAs(section: DraftSection): string | null {
  return section.article === null
    ? null
    : `Section ${section.article.number} of Article ${section.article.name} is saved as ${section.number}.`;
}

function overWords(what: string, length: number, most: number, unit: string) {
  return `${what} has ${length} ${unit}. At most ${most} can be saved: ${length - most} too many.`;
}

const OF_WHAT = {
  text: "",
  number: "The number of ",
  heading: "The heading of ",
};

/** A problem of a section. Each keeps the document from being saved. */
export function problemWords(section: DraftSection, problem: Problem): string {
  const named = `ection ${section.number.trim()}`;
  switch (problem.kind) {
    case "no_text":
      return `S${named} has no text.`;
    case "no_heading":
      return `S${named} has no heading. Write one above, or say that it has none.`;
    case "twice":
      return `S${named} stands twice.`;
    case "sign":
      return "Use letters, digits and dots.";
    case "over": {
      const what = OF_WHAT[problem.what];
      return overWords(
        what === "" ? `S${named}` : `${what}s${named}`,
        problem.length,
        problem.most,
        "characters",
      );
    }
  }
}

/** The button of a section with no heading, which says what is saved. */
export const IT_HAS_NONE = `It has none: save it as "${NO_HEADING}"`;

/** The same for every section that has none, by one press. */
export function noneHasOne(sections: number): string {
  return `${sections} sections have no heading: save each as "${NO_HEADING}"`;
}

export function documentProblemWords(problem: DocumentProblem): string {
  if (problem.kind === "no_sections") {
    return "This text has no sections yet. Make one from the text below.";
  }
  return overWords(
    "This document",
    problem.length,
    problem.most,
    problem.what === "sections" ? "sections" : "bytes",
  );
}

/** A text that is too long to be split at all. */
export function tooLongWords(bytes: number, most: number): string {
  return overWords("This text", bytes, most, "bytes");
}

// --- An amendment's section ------------------------------------------------------

type Named = { number: string; heading: string };

/** Above the text of the section that would be replaced. */
export function nowSays(number: string, title: string): string {
  return `Section ${number} in ${title}:`;
}
export function replacedAlready(amendment: string): string {
  return `${amendment} has replaced this section already.`;
}
/** A text longer than this is closed to a few lines. */
export const LONG_TEXT = 300;
export const SHOW_WHOLE = "Show the whole section";
export const SHOW_LESS = "Show less";

/** What a section does once its box is ticked, and would do before it. */
export function replacesWords(
  replaced: Named,
  amended: DocumentKind,
  ticked: boolean,
): string {
  return `${ticked ? "Replaces" : "Would replace"} section ${replaced.number}, ${replaced.heading}, of the ${oneOfKind(amended)}.`;
}

/** The two parts of what a section says whose number stands nowhere in the
 * document: the first is set strong. */
export const REPLACES_NOTHING = "Replaces nothing.";
export function noSuchSection(number: string, title: string): string {
  return `No section ${number} stands in ${title}. Give it the number of the section it replaces, or keep it as an addition.`;
}

/** A sentence of the section's own text that names a section, as pasted. */
export function saysWords(sentence: string): string {
  return `Its text says: "${sentence}"`;
}
export const NAMES_NONE =
  "No number is suggested for this text. Read it and choose.";

export function namesAnother(named: string, own: string): string {
  return `Its text names section ${named}, and its number is ${own}.`;
}
export function numberToUse(number: string): string {
  return `Use ${number}`;
}

/** The box itself: what a tick does. The old section goes whole. */
export function itReplaces(replaced: Named): string {
  return `This text takes the place of the whole of section ${replaced.number}, ${replaced.heading}`;
}
export const IT_IS_AN_ADDITION = "It is an addition";

/** Said once, above the sections of an amendment. A section must have a
 * number, and one whose number stands nowhere in the amended document replaces
 * nothing: so a change of a part is recorded, and both sections stand. A
 * number holds no bracket. */
export const ONLY_A_PART =
  "If a text changes only a part of a section, do not tick that it takes that section's place. Give it a number that the document does not have, such as 4.3.b, and keep it as an addition: the section you have now stays in force.";

export const LOOKING = "Looking at what this replaces…";
export const NOT_LOOKED = "Could not see what this replaces.";

// --- What keeps it waiting -------------------------------------------------------

/** Why the document cannot be saved yet, beside the button. */
export function waitsWords(sections: number): string {
  return sections === 1
    ? "1 section above needs you before this can be saved."
    : `${sections} sections above need you before this can be saved.`;
}

// --- What a call came to -----------------------------------------------------------

export const NOT_SPLIT = "The text could not be split. Try again.";

/** The refusals of the command, code to words, and whether the person goes
 * back to the first step to put it right. */
const REFUSED: Record<string, string> = {
  title_taken:
    "This association has a document with this title already. Give this one another title.",
  amends_amendment:
    "An amendment cannot amend another amendment. Choose the document it amends.",
  wrong_association:
    "The document it amends is of another association. Choose one of this association.",
};

export function isToPutRight(refused: Refused): boolean {
  return refused.code !== undefined && Object.hasOwn(REFUSED, refused.code);
}

export function refusalWords(refused: Refused): string {
  if (refused.code === "document_entry_off") {
    return ENTRY_OFF;
  }
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  return refused.code !== undefined && isToPutRight(refused)
    ? (REFUSED[refused.code] as string)
    : NOT_SAVED;
}

/** After a call that brought no answer. A press sent again is the same call,
 * and the server stores it once. */
export const NOT_KNOWN =
  "The result is not known. Press Save the document again: it is not saved twice. Nothing here can be changed until then.";

/** What Close says first where the result is not known: what the list has. */
export function listedWords(title: string, listed: boolean): string {
  return `"${title}" is ${listed ? "on" : "not on"} the list of documents${listed ? "" : " yet"}. Press Save the document again to finish: it is not saved twice. Close hides this form and keeps it.`;
}
export const LIST_NOT_READ =
  "The result is not known, and the list of documents could not be read. Press Save the document again: it is not saved twice.";

// --- What would be lost ------------------------------------------------------------

export const SPLITTING_LOSES =
  "What you changed in the sections is lost if the text is split again.";
export const SPLIT_AGAIN = "Split it again";
export const LEAVE_AS_IT_IS = "Leave it as it is";
/** Asked at a link away from the page and at Sign out. True of both. */
export const LEAVING =
  "The document you began is not saved. This tab keeps it only until you sign out, reload or close it. Go on?";
/** Where the form is closed and holds a text. */
export const DRAFT_KEPT =
  "The document you began is not saved. This tab keeps it until you sign out, reload or close it.";

// --- A PDF (docs/specs/m5-2-a-pdf-that-holds-text.md) --------------------------------

export const CHOOSE_A_PDF = "Choose a PDF";
export const OR_PASTE =
  "Choose a PDF that holds text, or paste the text below. A scan cannot be read yet.";
/** A line has to stand on three pages to be proposed. */
export const FEW_PAGES =
  "A PDF of one or two pages keeps its headers and its page numbers in the text. Take them out in the box below.";
/** Above the box, once the text is in it. */
export const TYPE_IN =
  "Look at these in the PDF, and type in below what is missing:";
export const STOP_READING = "Stop reading";
export const READING_STOPPED = "The reading was stopped.";
/** Where another file is refused or fails, and an earlier one was read. */
export const EARLIER_STAYS = "What was read before is still below.";
export const READING_PDF = "Reading the PDF. This can take 20 seconds.";
/** The file goes nowhere: only the text is saved, by the person. */
export const PDF_NOT_KEPT =
  "The PDF is not kept. Keep it: it is the record, and this is a copy of its words.";

/** Stands on every reading. */
export function pagesRead(pages: number): string {
  return `${pages === 1 ? "1 page was" : `${pages} pages were`} read. Compare this number with your PDF. Words that are struck out, or hidden in the PDF, as in white or beside the page, are read like any other and are in this text. Words that are a picture or are drawn as lines are not in this text. Check a marked-up document by eye.`;
}
export const LOOKED =
  "I looked at these pages in the PDF. What is missing I will type in, or it is not needed.";
export const USE_THIS_TEXT = "Use this text";
export const PDF_REPLACES =
  "The box below holds a text already. This text takes its place.";
export const PUT_IT_THERE = "Put it in the box";

export function lettersWords(letters: number): string {
  return letters === 1 ? "1 letter" : `${letters} letters`;
}
/** The pages with nothing to say of them, closed: all, or the rest. */
export function otherPages(pages: number, isAll: boolean): string {
  if (isAll) {
    return pages === 1 ? "The page" : `Every page: ${pages} pages`;
  }
  return pages === 1 ? "The other page" : `The other ${pages} pages`;
}

export const REPEATED_LINES = "Lines that repeat";
export const LEAVE_IT_OUT = "Leave it out";
export const LEAVE_THEM_OUT = "Leave them out";
/** Beside a line of an opened page. */
export const LEFT_OUT = "left out";
/** Opens the lines, where there are many. */
export function eachLine(lines: number, first: string, last: string): string {
  return `All ${lines} lines, from "${first}" to "${last}"`;
}
/** A line that is the same wherever it stands. */
export function repeatedWords(line: string, on: number, pages: number): string {
  return `"${line}" stands on ${on} of ${pages} pages.`;
}
/** Lines that count with the pages. Each is shown below this. */
export function countingWords(on: number, pages: number): string {
  return `These lines stand on ${on} of ${pages} pages, and their number goes up with the pages:`;
}

export function brokenWords(words: number): string {
  return words === 1
    ? "1 word is broken at a line's end"
    : `${words} words are broken at a line's end`;
}
export function settledWords(words: number): string {
  return words === 1
    ? "1 word that a line's end broke is written as it stands elsewhere"
    : `${words} words that a line's end broke are written as they stand elsewhere`;
}
export const JOIN = "Join";
export const KEEP_THE_HYPHEN = "Keep the hyphen";
export const LEAVE_BROKEN = "Leave it broken";

export function beginsOn(page: number): string {
  return `Begins on page ${page}.`;
}

function megabytes(bytes: number): string {
  return `${Math.ceil(bytes / 100_000) / 10} MB`;
}
/** Said before a file is sent, and where the server says it. */
export function tooLargeWords(bytes: number | null, most: number): string {
  return `This PDF ${bytes === null ? "is too large" : `has ${megabytes(bytes)}`}. At most ${megabytes(most)} can be read. Paste its text below.`;
}

const PDF_REFUSED: Record<string, string> = {
  not_a_pdf: "This file is not a PDF. Choose a PDF, or paste the text below.",
  not_sent_as_a_pdf:
    "This file is not a PDF. Choose a PDF, or paste the text below.",
  pdf_is_a_scan:
    "This PDF is a picture of its pages and holds little or no text. Scans cannot be read yet. Ask for the original file, or type the text below.",
  pdf_has_no_text: "No text was found in this PDF.",
  pdf_protected:
    "This PDF is protected. Ask for a copy without protection, or paste its text.",
  pdf_broken:
    "This PDF is damaged and cannot be opened. Ask for another copy, or paste its text.",
  pdf_too_slow:
    "This PDF took too long to read, so nothing of it is shown. Paste its text below.",
  pdf_too_slow_to_arrive:
    "This PDF took too long to arrive, so nothing of it was read. Try again, or paste its text below.",
  pdf_reader_busy:
    "Another PDF is being read. Try again in a moment. If you stopped a reading, the server can take half a minute to end it.",
  pdf_reader_failed:
    "This PDF could not be read, so nothing of it is shown. Paste its text below.",
  pdf_reader_unavailable:
    "PDFs cannot be read on this copy. Paste the text below.",
};

export const PDF_NOT_SENT = "The PDF could not be read. Try again.";

/** Why a PDF was refused. `number` is how many pages or bytes it holds. */
export function pdfRefusalWords(
  { status, code }: Refused,
  number: number | null,
  mostBytes: number,
): string {
  if (code === "pdf_too_many_pages") {
    return `This PDF has ${number ?? "too many"} pages. At most 300 can be read. Paste its text below.`;
  }
  if (code === "pdf_too_much_text") {
    return `${number === null ? "This PDF holds too much text." : `This PDF holds ${number} bytes of text.`} At most 500000 can be saved as one document.`;
  }
  if (code === "pdf_too_large") {
    return tooLargeWords(null, mostBytes);
  }
  if (code !== undefined && Object.hasOwn(PDF_REFUSED, code)) {
    return PDF_REFUSED[code] as string;
  }
  return status === 403 || status === 404
    ? refusalWords({ status, code, detail: undefined })
    : PDF_NOT_SENT;
}

// --- A line that looks like a title ----------------------------------------------------

export function looksLikeATitle(line: string): string {
  return `"${line}" looks like a title.`;
}
export const IT_BEGINS_A_SECTION = "It begins a section";
export const IT_IS_ABOVE = "It is a title above the next section";
export const IT_IS_PART = "It is part of the text";
export const THE_REST_ARE_PART = "The rest are part of the text";

export function titlesLeft(lines: number): string {
  return lines === 1
    ? "1 line looks like a title and is still in the text."
    : `${lines} lines look like titles and are still in the text.`;
}
