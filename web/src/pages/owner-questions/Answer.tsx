// What a question that waits offers a person who may act
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): the text
// box with "Reply", and "Close without a reply", which asks once more in
// the page before it sends anything.
//
// The typed text is the pane's, so that it outlives this form: no failure
// loses it. It is text, sent as text, without a NUL character.
import { type FormEvent, useEffect, useRef, useState } from "react";
import type { StaffUser } from "../../api/client";
import type { Sent } from "../owner-emails/calls";
import { Notice, useSaid } from "../owner-emails/notice";
import { clean } from "../owner-emails/words";
import { sendClose, sendReply } from "./calls";
import { type Handling, MAX_REPLY_LENGTH } from "./reading";
import {
  ASK_CLOSE,
  finishedFirst,
  READ_IN_THE_PORTAL,
  refusalWords,
  TYPED_IS_NOT_SENT,
} from "./words";

type Props = {
  questionId: string;
  user: StaffUser;
  typed: string;
  onTyped: (typed: string) => void;
  /** The call was carried out: the pane shows the question as it is. */
  onFinished: () => Promise<unknown>;
  /** Another person finished the question first. */
  onFinishedFirst: () => Promise<unknown>;
  /** Asks the question and the list again, after a call of this kind got
   * no answer; resolves to whether they were answered. */
  onRefresh: (tried: Handling["kind"]) => Promise<boolean>;
};

export function Answer({
  questionId,
  user,
  typed,
  onTyped,
  onFinished,
  onFinishedFirst,
  onRefresh,
}: Props) {
  const box = useRef<HTMLTextAreaElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const question = useRef<HTMLParagraphElement>(null);
  // Which of the two calls was sent last: what a reading after a call with
  // no answer is held against.
  const tried = useRef<Handling["kind"]>("replied");
  const said = useSaid(() => onRefresh(tried.current));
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

  async function send(
    kind: Handling["kind"],
    call: () => Promise<Sent<unknown>>,
  ) {
    if (said.blocked) {
      return;
    }
    tried.current = kind;
    said.setBusy(true);
    said.say(null);
    const answer = await call();
    if (answer.kind === "done") {
      await onFinished();
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else if (finishedFirst(answer.refused)) {
      await onFinishedFirst();
    } else {
      said.say(refusalWords(answer.refused));
    }
    said.setBusy(false);
  }

  function reply(event: FormEvent) {
    event.preventDefault();
    const text = clean(typed);
    if (text === "") {
      box.current?.focus();
      return;
    }
    void send("replied", () => sendReply(user, questionId, text));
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
      {asking ? (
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
              onClick={() => send("closed", () => sendClose(user, questionId))}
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
        </div>
      )}
      <Notice said={said} />
    </form>
  );
}
