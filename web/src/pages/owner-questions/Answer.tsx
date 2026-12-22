// What a question nobody has finished offers a person who may act
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): the text
// box with "Reply", and, where something of it is open, "Close without a
// reply", which asks once more in the page before it sends anything. The
// pane sends the calls.
//
// The typed text is the pane's, so that it outlives this form: no failure
// loses it. It is text, sent as text, without a NUL character.
import { type FormEvent, useEffect, useRef, useState } from "react";
import type { StaffUser } from "../../api/client";
import { rejectDraft } from "../owner-emails/calls";
import type { Said } from "../owner-emails/notice";
import { clean } from "../owner-emails/words";
import { sendClose, sendReply } from "./calls";
import { type Act, type Detail, MAX_REPLY_LENGTH, mayClose } from "./reading";
import {
  ASK_CLOSE,
  READ_IN_THE_PORTAL,
  REPLIED_BY_A_PERSON,
  TYPED_IS_NOT_SENT,
} from "./words";

type Props = {
  question: Detail;
  user: StaffUser;
  typed: string;
  onTyped: (typed: string) => void;
  /** What the pane holds of its last call. */
  said: Said;
  /** Sends these calls in their order, and stops at the first that is not
   * carried out. */
  onAct: (acts: Act[]) => void;
};

export function Answer({
  question: { id: questionId, status, answer, draft },
  user,
  typed,
  onTyped,
  said,
  onAct,
}: Props) {
  const box = useRef<HTMLTextAreaElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const question = useRef<HTMLParagraphElement>(null);
  const [asking, setAsking] = useState(false);
  // The keyboard's place goes to the question when it is asked, and not to
  // its button, so that one key held down does not answer it; and back to
  // the button that asked when it is cancelled.
  const wasAsking = useRef(false);
  useEffect(() => {
    if (asking) {
      question.current?.focus();
    } else if (wasAsking.current) {
      closeButton.current?.focus();
    }
    wasAsking.current = asking;
  }, [asking]);

  function reply(event: FormEvent) {
    event.preventDefault();
    const text = clean(typed);
    if (text === "") {
      box.current?.focus();
      return;
    }
    const acts: Act[] = [
      {
        kind: "replied",
        send: () => sendReply(user, questionId, text, answer),
      },
    ];
    // A draft that waits is not needed any more once a person replied.
    if (draft !== null) {
      acts.push({
        kind: "rejected",
        send: () =>
          rejectDraft(user, questionId, draft.proposal_id, REPLIED_BY_A_PERSON),
      });
    }
    onAct(acts);
  }

  return (
    <form className="owner-question-answer" onSubmit={reply}>
      <p className="owner-question-note" id="owner-question-note">
        {READ_IN_THE_PORTAL}
      </p>
      <label>
        Your reply
        {/* Not changed while it is away, nor while a result is not known:
            what is read then is held against what was sent. */}
        <textarea
          className="owner-question-field"
          ref={box}
          rows={6}
          required
          maxLength={MAX_REPLY_LENGTH}
          aria-describedby="owner-question-note"
          readOnly={said.blocked}
          value={typed}
          onChange={(event) => onTyped(event.target.value)}
        />
      </label>
      {asking && mayClose(status) ? (
        <div className="owner-question-confirm">
          <p ref={question} tabIndex={-1}>
            {ASK_CLOSE}
            {clean(typed) !== "" && ` ${TYPED_IS_NOT_SENT}`}
          </p>
          <div className="form-buttons">
            <button
              type="button"
              className="primary"
              disabled={said.blocked}
              onClick={() =>
                onAct([
                  {
                    kind: "closed",
                    send: () => sendClose(user, questionId, answer),
                  },
                ])
              }
            >
              Close the question
            </button>
            <button
              type="button"
              className="quiet"
              disabled={said.blocked}
              onClick={() => setAsking(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="form-buttons">
          <button type="submit" disabled={said.blocked}>
            Reply
          </button>
          {mayClose(status) && (
            <button
              type="button"
              className="quiet"
              ref={closeButton}
              disabled={said.blocked}
              onClick={() => {
                said.say(null);
                setAsking(true);
              }}
            >
              Close without a reply
            </button>
          )}
        </div>
      )}
    </form>
  );
}
