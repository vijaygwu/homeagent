// The words of the Architectural requests page
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"). A
// state's words and its colour are `web/src/states.ts`'s, and what the
// owner reads of a decision is `web/src/changeDecision.tsx`'s.
import { dayInWords } from "../../dates";
import { NOT_ALLOWED, NOT_SAVED, type Refused } from "../owner-emails/words";
import type { DecidedBy, Outcome, Status } from "./reading";

/** What an empty list says: under Not finished, and under any other
 * choice. */
export const NONE_WAITS = "No request waits for a decision.";
export const NONE = "No requests to show.";

/** What a request that waits says of a day nobody recorded: on the list,
 * and open. */
export const NO_DAY = "No day to decide by";
export const NO_DAY_RECORDED =
  "No day to decide by is recorded. The association's documents may set a time limit and say what silence means.";

/** What a request says whose owner does not own the home today. */
export const NO_LONGER_OWNS =
  "This owner no longer owns this home and will not see a decision here.";

/** What became of an earlier request, in the sentence that names it. The
 * owner sends again one that was denied or for which more information was
 * asked, and such a request is not corrected after that. */
const WHICH: Partial<Record<Status, string>> = {
  denied: "which was denied",
  more_information: "for which more information was asked",
};

/** What stands after the linked day of the request this one follows. */
export function followsWords(status: Status): string {
  const which = WHICH[status];
  return which === undefined ? "." : `, ${which}.`;
}

/** The answers to "What was decided?", in the order the form offers them.
 * The last is offered in a correction alone. */
export const ANSWER: Record<Outcome, string> = {
  approved: "Approved",
  approved_with_conditions: "Approved with conditions",
  denied: "Denied",
  more_information: "Ask for more information",
  closed: "Close without a decision",
  not_decided: "Nothing was decided",
};

/** Who can have decided. */
export const DECIDED_BY: Record<DecidedBy, string> = {
  committee: "The architectural committee",
  board: "The board",
};

/** What the field of the text is called, by the answer it goes with. */
export const TEXT_LABEL: Partial<Record<Outcome, string>> = {
  approved_with_conditions: "Conditions",
  denied: "Reason",
  more_information: "What is needed",
  closed: "Reason",
};

/** What stands above the text. */
export const READ_IN_THE_PORTAL =
  "The owner reads this in the portal. Nothing is emailed.";

/** What the field Section says where Continue was pressed without one. */
export const SECTION_NEEDED =
  "Choose the section this rests on, from What the documents say.";

/** What the form says of a record that puts a request back. */
export const WAITS_AGAIN =
  "The request waits again, with the day to decide by it had.";

/** What stands under what the owner will read. */
export const KEPT_FOR_GOOD =
  "This is kept for good. If it is wrong, you can correct it, and both stay on record.";
export const TELL_THEM_YOURSELF =
  "The owner may have acted on what was shown before. Nothing is emailed: tell them yourself.";

/** After a call that brought no answer. */
export const UNKNOWN =
  "The result is not known. The request has been fetched again.";
/** Where asking again failed: nothing else is sent until it is there. */
export const UNKNOWN_NOT_FETCHED =
  "The result is not known. The request could not be fetched again.";

/** What stands above a text that was typed and not stored, once its form
 * is gone. */
export const NOT_STORED =
  "What you typed was not saved. Copy it if you still need it.";

export const ALREADY_RECORDED =
  "Somebody has already recorded something on this request.";
export const SENT_AGAIN_SINCE =
  "The owner has sent this again since. Decide the later request.";

// The refusals a person can put right in the form, code to words.
const TO_PUT_RIGHT: Record<string, string> = {
  decide_by_before_sent: "The day to decide by is before the request was sent.",
  decided_in_the_future: "The day of the decision is in the future.",
  decided_before_sent:
    "The day of the decision is before the request was sent.",
  unknown_source:
    "This section was not found in the association's documents. Choose it again.",
  replaced_source:
    "An amendment has replaced this section. Choose the section that stands now.",
};

function codeOf(refused: Refused): string | undefined {
  return refused.status === 409 ? refused.code : undefined;
}

/** Whether a refusal says that the request is not what the person was
 * shown: `already_decided`, `duplicate`, which a call ends with where
 * another's row was stored at the same moment, and `already_followed`. The
 * words, or null for every other refusal. */
export function changedWords(refused: Refused): string | null {
  switch (codeOf(refused)) {
    case "already_decided":
    case "duplicate":
      return ALREADY_RECORDED;
    case "already_followed":
      return SENT_AGAIN_SINCE;
    default:
      return null;
  }
}

/** Whether a refusal is of a field of the form. */
export function isToPutRight(refused: Refused): boolean {
  const code = codeOf(refused);
  return code !== undefined && Object.hasOwn(TO_PUT_RIGHT, code);
}

/** Whether a refusal is of the section that was chosen. */
export function isOfSection(refused: Refused): boolean {
  const code = codeOf(refused);
  return code === "unknown_source" || code === "replaced_source";
}

/** The words of a refusal after which the form stays. */
export function refusalWords(refused: Refused): string {
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  const code = codeOf(refused);
  return code !== undefined && Object.hasOwn(TO_PUT_RIGHT, code)
    ? (TO_PUT_RIGHT[code] as string)
    : NOT_SAVED;
}

/** A section as the form names the one that was chosen: the document, the
 * number and the heading. */
export function sectionName(section: {
  title: string;
  number: string;
  heading: string;
}): string {
  return `${section.title}, section ${section.number}, ${section.heading}`;
}

/** The day under a request that waits. */
export function decideByWords(day: string | null): string {
  return day === null ? NO_DAY : `Decide by ${dayInWords(day)}`;
}
