// The form that adds an owner's email
// (docs/specs/m4-2-1-owner-emails.md, "The form to add one"). It is drawn
// only while it is open, behind the page's button, and keeps nothing once
// it is closed.
//
// What is typed is stored as it came and is read by everyone who signs in
// here, so the form says, on every copy, to use made-up text only. Nothing
// of the text is read by the page: it is sent as text, without a NUL
// character.
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, type StaffUser } from "../../api/client";
import { keyFor, randomKey } from "../../idempotency";
import { today } from "../../today";
import { sent } from "./calls";
import { Notice, useSaid } from "./notice";
import {
  MAX_FROM_LENGTH,
  MAX_MESSAGE_LENGTH,
  MAX_SUBJECT_LENGTH,
  type ReceivePayload,
} from "./reading";
import { addRefusalWords, clean, MADE_UP_ONLY } from "./words";

type Props = {
  user: StaffUser;
  /** Closes the form and opens the email that was just added. */
  onAdded: (emailId: string) => Promise<unknown>;
  /** Asks the list again; resolves to whether it was answered. */
  onRefresh: () => Promise<boolean>;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
};

export function AddEmail({ user, onAdded, onRefresh, onCancel }: Props) {
  // The form's first field: the keyboard's place is put there when the
  // form opens.
  const first = useRef<HTMLInputElement>(null);
  const day = useRef<HTMLInputElement>(null);
  const text = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  // The key the email is taken in under: made when the form opens and kept
  // until it closes. So the same email sent again after no answer is a
  // replay, and an email typed into the form twice is two emails.
  const [sourceKey] = useState(() => `form:${randomKey()}`);
  const [from, setFrom] = useState("");
  // The reader's own day to begin with.
  const [received, setReceived] = useState(() => today());
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  // After a call with no answer nothing more is sent until the list has
  // been asked again.
  const said = useSaid(onRefresh);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (said.blocked) {
      return;
    }
    const payload: ReceivePayload = {
      source_key: sourceKey,
      received_date: received,
      from_address: clean(from),
      subject: clean(subject),
      body: clean(body),
    };
    // A required field left empty sends nothing: the keyboard's place is
    // put in it.
    if (payload.from_address === "") {
      first.current?.focus();
      return;
    }
    if (payload.received_date === "") {
      day.current?.focus();
      return;
    }
    if (payload.body === "") {
      text.current?.focus();
      return;
    }
    said.setBusy(true);
    said.say(null);
    // The scope of a key is the user, the command and this form: the same
    // email sent again goes out under the key it had, and a changed one
    // under a new key.
    const key = keyFor(
      { userId: user.id, command: "receive_owner_email", rowId: "form" },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/receive_owner_email", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      // The form closes, and keeps nothing for the next email.
      await onAdded(answer.result.email_id);
      return;
    }
    if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else {
      // The form stays as it was typed.
      said.say(addRefusalWords(answer.refused));
    }
    said.setBusy(false);
  }

  return (
    <form className="owner-email-form" onSubmit={submit}>
      <p className="owner-email-note">{MADE_UP_ONLY}</p>
      <label>
        From
        <input
          className="owner-email-field"
          ref={first}
          type="text"
          required
          maxLength={MAX_FROM_LENGTH}
          value={from}
          onChange={(event) => setFrom(event.target.value)}
        />
      </label>
      <label>
        Received
        <input
          className="owner-email-field"
          ref={day}
          type="date"
          required
          value={received}
          onChange={(event) => setReceived(event.target.value)}
        />
      </label>
      <label>
        Subject
        <input
          className="owner-email-field"
          type="text"
          maxLength={MAX_SUBJECT_LENGTH}
          value={subject}
          onChange={(event) => setSubject(event.target.value)}
        />
      </label>
      <label>
        Message
        <textarea
          className="owner-email-field"
          ref={text}
          rows={8}
          required
          maxLength={MAX_MESSAGE_LENGTH}
          value={body}
          onChange={(event) => setBody(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={said.blocked}>
          Add an owner's email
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
