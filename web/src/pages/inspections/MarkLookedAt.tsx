// The button **Mark as looked at** and its form, in the pane of a
// photograph (docs/specs/m4-7-2-photograph-reading.md, "Reading and the
// pages"): a person's word that they looked at a photograph and recorded
// what there was to record, with a note of their own where they have one.
// The pane draws the button for a person who may act, on a photograph
// that needs a person or was not read.
//
// A look is a person's, and a photograph is marked once: the agent's
// reading is never shown or counted as one.
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import { useKeyboardPlace } from "./forms";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type LookPayload = components["schemas"]["RecordPhotographLookedAtPayload"];

// The most characters of a note, and it may be empty.
const MOST_CHARACTERS = 300;

/** What the button and its form are handed by the pane. */
type Props = {
  /** Who is signed in; an empty text where nobody is. */
  userId: string;
  photographId: string;
  /** Asks the page's reading, the round's list and the photograph again,
   * and gives whether the page's reading was answered. */
  readAgain: () => Promise<boolean>;
  /** Says that what waits has changed. */
  waitingChanged: () => void;
};

/**
 * The button and, in its place while it is open, the form. The keyboard's
 * place goes to the form's field when it opens and to the button when it
 * closes on Cancel. Once the photograph was marked it no longer needs a
 * person, and the pane draws neither.
 */
export function MarkLookedAt(props: Props) {
  const [open, setOpen] = useState(false);
  const { form, opener } = useKeyboardPlace(open);

  if (!open) {
    return (
      <div className="inspection-tools">
        <button type="button" ref={opener} onClick={() => setOpen(true)}>
          Mark as looked at
        </button>
      </div>
    );
  }
  return <LookForm {...props} form={form} onClose={() => setOpen(false)} />;
}

/**
 * The form itself, drawn only while it is open: **Note**, which may stay
 * empty, and **Mark** and **Cancel**. The command goes out under the key
 * of the user, the command and the photograph, so that a second press of
 * an unchanged form replays.
 */
function LookForm({
  userId,
  photographId,
  readAgain,
  waitingChanged,
  form,
  onClose,
}: Props & {
  form: RefObject<HTMLFormElement | null>;
  onClose: () => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    const payload: LookPayload = { photograph_id: photographId, note };
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      { userId, command: "record_photograph_looked_at", rowId: photographId },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/record_photograph_looked_at", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      await readAgain();
      waitingChanged();
      return;
    }
    if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer));
    } else if (await readAgain()) {
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <label className="inspection-sentence">
        Note
        <textarea
          maxLength={MOST_CHARACTERS}
          rows={2}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Mark
        </button>
        <button type="button" disabled={busy} onClick={onClose}>
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </form>
  );
}
