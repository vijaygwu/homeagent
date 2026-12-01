// **Approve** and **Reject**, for a proposal that waits on a photograph or
// on a violation (docs/specs/m4-7-2-photograph-reading.md, "Reading and the
// pages"): a proposed finding, beside its picture, and a proposed closing,
// beside its two. The agent proposes and a person decides: approving
// carries the proposal's own command out as that person, through
// `approve_proposal`, and rejecting ends it, through `reject_proposal`.
//
// Each press goes out under the key of the user, the command and the
// proposal, so that a second press of the same button replays. A proposal
// whose command its handler refuses stays pending: the page then says the
// refusal in the page's own words and, under them, that the proposal can
// no longer be carried out, with **Reject** alone.
import { useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import {
  canOnlyBeRejected,
  NO_LONGER,
  NOT_KNOWN,
  refusalWords,
  type Sent,
  sent,
} from "./refusals";

type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];

/** The two commands that decide a proposal. */
export type Decision = "approve_proposal" | "reject_proposal";

/** Sends one decision of one proposal, under the key of the user, the
 * command and the proposal, and gives how it ended. */
export function decide(
  userId: string,
  command: Decision,
  proposalId: string,
): Promise<Sent<unknown>> {
  if (command === "approve_proposal") {
    const payload: ApprovePayload = { proposal_id: proposalId };
    return sent(
      api.POST("/api/commands/approve_proposal", {
        body: {
          idempotency_key: keyFor(
            { userId, command, rowId: proposalId },
            payload,
          ),
          payload,
        },
      }),
    );
  }
  const payload: RejectPayload = { proposal_id: proposalId };
  return sent(
    api.POST("/api/commands/reject_proposal", {
      body: {
        idempotency_key: keyFor(
          { userId, command, rowId: proposalId },
          payload,
        ),
        payload,
      },
    }),
  );
}

/**
 * The two buttons of one proposal that waits, and what a press came to.
 *
 * `mayApprove` false leaves **Approve** out: a proposed closing is not
 * offered for approval while a proposed finding of its kind waits on a
 * later photograph. `onDecided` is called once a decision was carried
 * out, to ask the readings again and to say that what waits has changed;
 * `readAgain` asks them after a call with no answer, and after a refusal
 * that says somebody else decided the proposal meanwhile.
 *
 * After an approval the proposal's own command refused, **Approve** is no
 * longer offered: the refusal's words stand, under them that the proposal
 * can no longer be carried out, and **Reject**.
 */
export function Decide({
  userId,
  proposalId,
  mayApprove = true,
  readAgain,
  onDecided,
}: {
  /** Who is signed in; an empty text where nobody is. */
  userId: string;
  proposalId: string;
  mayApprove?: boolean;
  /** Asks the readings the proposal is shown from again, and gives
   * whether the page's reading was answered. */
  readAgain: () => Promise<boolean>;
  /** Once a decision was carried out. */
  onDecided: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  // Whether an approval was refused by the proposal's own command, so
  // that the proposal can only be rejected.
  const [stuck, setStuck] = useState(false);

  async function send(command: Decision) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const answer = await decide(userId, command, proposalId);
    if (answer.kind === "done") {
      // The readings are asked again: the proposal no longer waits, and
      // these buttons go with it.
      await onDecided();
    } else if (answer.kind === "refused") {
      setMessage(refusalWords(answer));
      if (command === "approve_proposal" && canOnlyBeRejected(answer)) {
        setStuck(true);
      }
      if (answer.code === "proposal_not_pending") {
        // Somebody decided it meanwhile: the readings say what became of
        // it.
        await readAgain();
      }
    } else if (await readAgain()) {
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  const reject = (
    <button
      type="button"
      disabled={busy}
      onClick={() => send("reject_proposal")}
    >
      Reject
    </button>
  );

  if (stuck) {
    return (
      <div className="inspection-decide">
        {message !== null && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
        <p className="inspection-decide-stuck">{NO_LONGER}</p>
        <div className="form-buttons">{reject}</div>
      </div>
    );
  }
  return (
    <div className="inspection-decide">
      <div className="form-buttons">
        {mayApprove && (
          <button
            type="button"
            disabled={busy}
            onClick={() => send("approve_proposal")}
          >
            Approve
          </button>
        )}
        {reject}
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </div>
  );
}
