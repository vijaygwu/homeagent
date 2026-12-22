// The words of the card "Found in the documents"
// (docs/specs/m4-8-architectural-request-agent.md, "The card"), and
// nowhere else. A model returns quotations and codes, and every sentence of
// the card is written here, by code. The card says what the documents say
// and never what to decide: a test holds this file to that.
//
// The mark of a day that has passed is `web/src/states.ts`'s, and the one
// of a section that was replaced is a decision's own.
import { dayInWords, daysBetween } from "../../dates";
import type { Refused } from "../owner-emails/words";
import type {
  ArchitecturalReading,
  ByHand,
  MayBeMissing,
  Proposal,
} from "./reading";

export const FOUND = "Found in the documents";

/** The card's first line. */
export function readFrom(association: string): string {
  return `Read by software from ${association}'s documents. It does not say whether to approve.`;
}

/** A request with no reading, and one that was not sent or brought no
 * answer. What stands second in each leads to the documents' search. */
export const NOTHING_READ = {
  says: "Nothing has been read for this request.",
  look: "Look in the documents.",
};
export const NOT_READ = {
  says: "The documents were not read for this request.",
  look: "Look for the limit yourself.",
};

// --- The time to decide --------------------------------------------------------

function days(count: number): string {
  return count === 1 ? "1 day" : `${count} days`;
}

/** The limit: its number of days, or null where no day was worked out. */
export function limitWords(count: number | null): string {
  return count === null
    ? "The documents set a time to decide, and no day was worked out from it. Read the sentence and record the day."
    : `The association has ${days(count)} to decide.`;
}

export const NO_LIMIT = {
  says: "No time limit was found.",
  look: "Look for it in the documents.",
};

/** The proposed day, and what it was counted from. */
export function proposedWords(proposal: Proposal): string {
  const { day, counted_from: from } = proposal;
  // Both are days the server worked out, so the days between them are a
  // number, and the number the limit names.
  const count = daysBetween(from, day) ?? 0;
  return `Decide by ${dayInWords(day)}. That is ${days(count)} from ${dayInWords(from)}, the earliest day it can have been sent. If the request became complete later, record a later day.`;
}

export const NO_LONGER_NEEDED = "This proposed day is no longer needed.";
export const WAS_DISMISSED = "The proposed day was dismissed.";

export const RECORD_THIS_DAY = "Record this day";
export const RECORD_ANOTHER_DAY = "Record another day";
export const DISMISS = "Dismiss";

// --- Silence -------------------------------------------------------------------

export const SILENCE: Record<
  NonNullable<ArchitecturalReading["silence"]>["means"],
  string
> = {
  approved: "If nobody answers in time, the request counts as approved.",
  denied: "If nobody answers in time, the request counts as denied.",
  other:
    "The documents say what happens when nobody answers. Read the sentence.",
};
export const NO_SILENCE =
  "Nothing was found on what happens when nobody answers.";

// --- What the rules ask for ----------------------------------------------------

const THE: Record<MayBeMissing, string> = {
  colors: "the colors",
  materials: "the materials",
};

/** Words as a list in a sentence: "a", "a and b", "a, b and c". */
function listed(words: readonly string[]): string {
  return words.length < 2
    ? words.join("")
    : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

function named(things: readonly MayBeMissing[]): string {
  return listed(things.map((thing) => THE[thing]));
}

/** Colors and materials: what the rules ask for of the two, and which of
 * them the request does not name. */
export function askedWords(
  asked: readonly MayBeMissing[],
  missing: readonly MayBeMissing[],
  givenRead: boolean,
): string {
  const rule = `The rules ask for ${named(asked)}.`;
  if (!givenRead) {
    return `${rule} The request was not read for them.`;
  }
  if (missing.length === 0) {
    return `${rule} The request names what applies to it.`;
  }
  const what = missing.length === asked.length ? "them" : named(missing);
  return `${rule} The request does not name ${what}.`;
}

/** Plans, drawings and samples, which a person looks for: alone, or after
 * what the rules ask for of the other two. */
export function byHandWords(files: readonly ByHand[], also: boolean): string {
  return `${also ? "They also" : "The rules"} ask for ${listed(files)}. Check whether the company has them.`;
}

export const ASK_FOR_THESE = "Ask for these";

/** The text the button fills in, which the person can change. */
export function askText(
  missing: readonly MayBeMissing[],
  files: readonly ByHand[],
  company: string,
): string {
  const asks = `Please send your request again and name ${named(missing)} you want to use. The association's rules ask for them.`;
  return files.length === 0
    ? asks
    : `${asks} They also ask for ${listed(files)}. If you have not given these to ${company}, please do.`;
}

/** What the button asks where the form already holds a text. */
export const ASK_REPLACE =
  "The form already holds a text. Put this one in its place?";
export const REPLACE = "Replace the text";
export const KEEP = "Keep it";

// --- Who looks after it ----------------------------------------------------------

export const UPKEEP: Record<
  NonNullable<ArchitecturalReading["upkeep"]>["who"],
  string
> = {
  association: "The association looks after this part of the home.",
  owner: "The owner looks after this part of the home.",
  shared:
    "The association and the owner share looking after this part of the home.",
};

// --- What a press came to --------------------------------------------------------

/** The reasons a proposed day is rejected with. */
export const ANOTHER_DAY_RECORDED = "A person recorded another day.";
export const REQUEST_DECIDED = "The request was decided.";
export const DISMISSED_BY_A_PERSON = "A person dismissed the proposed day.";

/** The first call was carried out, and the one that rejects was not. */
export const STILL_WAITS = {
  day: "The day was recorded. The proposed day still waits: dismiss it.",
  decision:
    "The decision was recorded. The proposed day still waits: dismiss it.",
};

export const DAY_RECORDED_MEANWHILE =
  "Somebody recorded a day in the meantime. That day stands.";
export const ALREADY_DEALT_WITH =
  "Somebody has already dealt with this proposed day.";

/** The words of a refusal that is of the proposed day itself, or null for
 * every other: a person recorded a day first, or it no longer waits. */
export function proposalRefusal(refused: Refused): string | null {
  if (refused.status !== 409) {
    return null;
  }
  switch (refused.code) {
    case "day_recorded_meanwhile":
      return DAY_RECORDED_MEANWHILE;
    case "proposal_not_pending":
      return ALREADY_DEALT_WITH;
    default:
      return null;
  }
}
