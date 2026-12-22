// The words of the Owner questions page
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"). A state's
// words and its colour are `web/src/states.ts`'s, and the words of a call
// that failed are the Owner emails page's, so that the two read alike.
import { NOT_ALLOWED, NOT_SAVED, type Refused } from "../owner-emails/words";

/** What stands above the text box of a reply. */
export const READ_IN_THE_PORTAL =
  "The owner reads this in the portal. Nothing is emailed.";

/** What a question that waits says in the place of a reply. */
export const NOBODY_YET = "Nobody has replied yet.";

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
