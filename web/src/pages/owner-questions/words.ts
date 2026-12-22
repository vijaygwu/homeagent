// The words of the Owner questions page
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"). A state's
// words and its colour are `web/src/states.ts`'s, and the words of a call
// that failed are the Owner emails page's, so that the two read alike.
import { NOT_ALLOWED, NOT_SAVED, type Refused } from "../owner-emails/words";
import type { Detail } from "./reading";

/** What stands above the text box of a reply. */
export const READ_IN_THE_PORTAL =
  "The owner reads this in the portal. Nothing is emailed.";

/** Why a person is needed, by the name the server gives. Two dispositions
 * of a reading, which a run of the Agents page words as well, read as the
 * name the server gives a question for them. */
const NOT_ANSWERED = "The assistant found nothing that answers this.";
const LEFT_OUT =
  "Part of the assistant's answer failed a check and was not used.";
const NO_USABLE = "The assistant gave no usable answer.";
const NOT_SENT = "This question could not be sent to the assistant.";
const WHY: Record<string, string> = {
  person_asked: "The owner asked for a person after this answer.",
  not_answered: NOT_ANSWERED,
  nothing_picked: NOT_ANSWERED,
  report: "The owner reports something broken.",
  complaint: "The owner has a complaint.",
  request: "The owner asks for something to be done.",
  other: "Something here needs a person.",
  part_left_out: LEFT_OUT,
  nothing_usable: LEFT_OUT,
  invalid_answer: NO_USABLE,
  refused: NO_USABLE,
  truncated: NO_USABLE,
  unparsed: NO_USABLE,
  too_large: NOT_SENT,
  nothing_to_send: NOT_SENT,
  tag_in_text: NOT_SENT,
  call_failed: "The assistant could not be reached.",
  not_cleared: "The assistant may not answer by itself here.",
  level_off: "The assistant is switched off for this association.",
  not_the_askers_home: "The owner no longer owns this home.",
  blocked: "The assistant's answer was not accepted.",
  proposal_rejected: "The assistant's answer was rejected.",
  not_read: "The assistant has not read this yet.",
};

/** A reason in words. One this page does not know is shown as it came. */
export function whyWords(name: string): string {
  return Object.hasOwn(WHY, name) ? (WHY[name] as string) : name;
}

/** What stands above a draft whose figures are no longer the account's. */
export const ACCOUNT_CHANGED =
  "The account has changed since this answer was drafted";

/** What stands above a draft that can no longer be approved, and under it
 * the reason, by the name the server gives. */
export const NO_LONGER_USED = "This draft can no longer be used";
export const STOPPED_BY: Record<
  NonNullable<NonNullable<Detail["draft"]>["stopped_by"]>,
  string
> = {
  answered: "This question was already answered.",
  replied: "Somebody already replied to this question.",
  closed: "This question was already closed.",
  not_the_askers_home: "The owner no longer owns this home.",
  replaced_source: "An amendment has replaced a section it quotes.",
};

/** What the rejections of a draft give as their reason, each after an act
 * of the person's own that went before it. */
export const POSTED_WITH_FIGURES = "posted with current figures";
export const REPLIED_BY_A_PERSON = "replied by a person";

/** What the page says once an answer was posted while a person was typing
 * or deciding. */
export const ANSWERED_MEANWHILE =
  "An answer was posted in the meantime. Read it before you reply or close the question.";

/** What the page says of a draft that is not what it was. */
export const DRAFT_CHANGED =
  "This draft has changed or was already decided. It is shown as it is now.";

/** What the page says where the first of two calls was carried out and the
 * draft's rejection was not. */
export const DRAFT_STAYS =
  "It was saved, but the draft was not rejected. Reject it to finish.";

/** What a question says whose asker does not own the home today. */
export const NO_LONGER_OWNS =
  "This owner no longer owns this home and will not see a reply here.";

/** What the page asks before it closes a question. */
export const ASK_CLOSE =
  "Close this question without a reply? It cannot be opened again.";

/** What it adds where a reply was typed. */
export const TYPED_IS_NOT_SENT = "The reply you typed will not be sent.";

/** What a call says that came after another person's. */
export const ALREADY_FINISHED = "Somebody has already finished this question.";

/** What stands above a reply that was typed and not stored, once the
 * question is finished and offers no text box. */
export const NOT_STORED =
  "Your reply was not saved. Copy it if you still need it.";

/** What a closing says of a question that has nothing left to close. */
export const NOTHING_OPEN =
  "Nothing of this question is left open, so there is nothing to close.";

/** What the page says of a refusal after which it reads the question
 * again: the thing the person acted on is not what it was. A refusal of a
 * call about the draft is of that kind whatever its code, but for a key
 * that holds another call. Null for every other refusal. */
export function readAgainWords(
  refused: Refused,
  ofDraft: boolean,
): string | null {
  if (refused.status !== 409 || refused.code === "key_reuse_mismatch") {
    return null;
  }
  switch (refused.code) {
    case "answered_meanwhile":
      return ANSWERED_MEANWHILE;
    case "nothing_open":
      return NOTHING_OPEN;
    default:
      return ofDraft ? DRAFT_CHANGED : null;
  }
}

/** Whether a refusal says that the question was finished first:
 * `already_finished`, and `duplicate`, which a call ends with where
 * another's row was stored at the same moment. */
export function finishedFirst(refused: Refused): boolean {
  return (
    refused.status === 409 &&
    (refused.code === "already_finished" || refused.code === "duplicate")
  );
}

/** The words of every other refusal. */
export function refusalWords(refused: Refused): string {
  return refused.status === 403 ? NOT_ALLOWED : NOT_SAVED;
}
