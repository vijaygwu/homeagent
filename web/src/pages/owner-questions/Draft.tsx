// An answer the assistant drafted, which waits for a person
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): the
// answer as the owner will read it, and what a person can do with it. The
// pane sends the calls.
import type { StaffUser } from "../../api/client";
import { AssistantAnswer } from "../../assistantAnswer";
import { approveDraft, rejectDraft } from "../owner-emails/calls";
import type { Said } from "../owner-emails/notice";
import { postAnswer } from "./calls";
import type { Act, Detail, Draft as Drafted } from "./reading";
import {
  ACCOUNT_CHANGED,
  NO_LONGER_USED,
  POSTED_WITH_FIGURES,
  STOPPED_BY,
} from "./words";

export function Draft({
  question,
  draft,
  user,
  said,
  onAct,
}: {
  question: Detail;
  draft: Drafted;
  /** The person who is offered the buttons, or null for a reader. */
  user: StaffUser | null;
  said: Said;
  /** Sends these calls in their order, and stops at the first that is not
   * carried out. */
  onAct: (acts: Act[]) => void;
}) {
  const stopped = draft.stopped_by;
  const changed = stopped === null && draft.figures_changed;
  return (
    <section className="owner-question-draft">
      <h3>Drafted answer</h3>
      {stopped !== null && (
        <>
          <p className="owner-question-stopped">{NO_LONGER_USED}</p>
          <p>{STOPPED_BY[stopped]}</p>
        </>
      )}
      {changed && <p className="owner-question-stopped">{ACCOUNT_CHANGED}</p>}
      {/* The day is of the figures of now, which a draft that can no longer
          be used may not hold. */}
      <AssistantAnswer
        parts={changed ? draft.parts_now : draft.parts}
        asOf={stopped === null ? draft.as_of : null}
      />
      {user !== null && buttons(user)}
    </section>
  );

  function buttons(person: StaffUser) {
    const reject = (reason?: string): Act => ({
      kind: "rejected",
      send: () => rejectDraft(person, question.id, draft.proposal_id, reason),
    });
    return (
      <div className="form-buttons">
        {stopped === null && !changed && (
          <button
            type="button"
            className="primary"
            disabled={said.blocked}
            onClick={() =>
              onAct([
                {
                  kind: "posted",
                  send: () =>
                    approveDraft(person, question.id, draft.proposal_id),
                },
              ])
            }
          >
            Approve
          </button>
        )}
        {changed && (
          <button
            type="button"
            className="primary"
            disabled={said.blocked}
            onClick={() =>
              onAct([
                {
                  kind: "posted",
                  send: () => postAnswer(person, question, draft.picks_now),
                },
                reject(POSTED_WITH_FIGURES),
              ])
            }
          >
            Post with these figures
          </button>
        )}
        <button
          type="button"
          className="quiet"
          disabled={said.blocked}
          onClick={() => onAct([reject()])}
        >
          {stopped === null ? "Reject" : "Reject the draft"}
        </button>
      </div>
    );
  }
}
