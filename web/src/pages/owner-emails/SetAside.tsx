// The form that sets an owner's email aside
// (docs/specs/m4-2-1-owner-emails.md, "The form to set aside"): one of
// five reasons, and a few words for "Other" alone. It is drawn by the open
// email, in the place of its two buttons, and only while it is open.
//
// A note is text: it is sent as text, without a NUL character.
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { OWNER_EMAIL_REASON } from "../../states";
import { sent } from "./calls";
import { Notice, useSaid } from "./notice";
import { MAX_NOTE_LENGTH, type Reason, type SetAsidePayload } from "./reading";
import { clean, refusalWords } from "./words";

// The five reasons, in the order of the one table of their words: each
// choice sends the stored value.
const REASONS = Object.keys(OWNER_EMAIL_REASON) as Reason[];

type Props = {
  emailId: string;
  user: StaffUser;
  /** The email was set aside: the pane shows it as it then is. */
  onFinished: () => Promise<unknown>;
  /** Asks the email and the list again, after a call with no answer;
   * resolves to whether they were answered. */
  onRefresh: () => Promise<boolean>;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
};

export function SetAside({
  emailId,
  user,
  onFinished,
  onRefresh,
  onCancel,
}: Props) {
  // The keyboard's place is put in the form's first field when it opens.
  const first = useRef<HTMLSelectElement>(null);
  const words = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const [reason, setReason] = useState<Reason>("no_reply_needed");
  const [note, setNote] = useState("");
  const said = useSaid(onRefresh);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (said.blocked) {
      return;
    }
    const given = clean(note);
    // The note of "Other" is required: left empty, nothing is sent, and
    // the keyboard's place is put in it.
    if (reason === "other" && given === "") {
      words.current?.focus();
      return;
    }
    // The note is always sent: the few words for "Other", and null for
    // every other reason, which takes none.
    const payload: SetAsidePayload = {
      email_id: emailId,
      reason,
      note: reason === "other" ? given : null,
    };
    said.setBusy(true);
    said.say(null);
    // The scope of a key is the user, the command and the email, so the
    // same call sent again goes out under the key it had.
    const key = keyFor(
      { userId: user.id, command: "set_owner_email_aside", rowId: emailId },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/set_owner_email_aside", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      await onFinished();
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else {
      // The form stays as it was filled.
      said.say(refusalWords(answer.refused));
    }
    said.setBusy(false);
  }

  return (
    <form className="owner-email-aside-form" onSubmit={submit}>
      <label>
        Reason
        <select
          className="owner-email-field"
          ref={first}
          value={reason}
          onChange={(event) => setReason(event.target.value as Reason)}
        >
          {REASONS.map((value) => (
            <option key={value} value={value}>
              {OWNER_EMAIL_REASON[value]}
            </option>
          ))}
        </select>
      </label>
      {reason === "other" && (
        <label>
          Note
          <input
            className="owner-email-field"
            ref={words}
            type="text"
            required
            maxLength={MAX_NOTE_LENGTH}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
        </label>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={said.blocked}>
          Set aside
        </button>
        {/* Not while the form sends, nor while a result is not known. */}
        <button
          type="button"
          className="quiet"
          disabled={said.blocked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
      <Notice said={said} />
    </form>
  );
}
