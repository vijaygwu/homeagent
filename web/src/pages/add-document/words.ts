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
