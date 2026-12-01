// The button **Withdraw** and its form, in the pane of a photograph
// (docs/specs/m4-7-1-inspections.md, "A photograph"): a photograph that
// was added by mistake is withdrawn, with a reason. It is then shown to
// nobody and can be used for nothing, and its bytes are not deleted. The
// pane draws the button for a person who may act, where the photograph's
// reading says it may be withdrawn and this copy takes photographs in.
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import { useKeyboardPlace } from "./forms";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type WithdrawPayload =
  components["schemas"]["WithdrawInspectionPhotographPayload"];

// The most characters of a reason, and the least is one.
const MOST_CHARACTERS = 300;

/** What the button and its form are handed by the pane. */
type Props = {
  /** Who is signed in; an empty text where nobody is. */
  userId: string;
  photographId: string;
  /** Asks the page's reading, the round's list and the photograph again,
   * and gives whether the page's reading was answered: after a call with
   * no answer. */
  readAgain: () => Promise<boolean>;
  /** Once the photograph was withdrawn: closes the pane, since the
   * photograph is gone from the round, and asks the page's reading and
   * the round's list again. */
  onWithdrawn: () => Promise<void>;
};

/**
 * The button and, in its place while it is open, the form. The keyboard's
 * place goes to the form's field when it opens and to the button when it
 * closes on Cancel. Once the photograph was withdrawn the pane itself
 * closes, and the button with it.
 */
export function WithdrawPhotograph(props: Props) {
  const [open, setOpen] = useState(false);
  const { form, opener } = useKeyboardPlace(open);

  if (!open) {
    return (
      <div className="inspection-tools">
        <button type="button" ref={opener} onClick={() => setOpen(true)}>
          Withdraw
        </button>
      </div>
    );
  }
  return <WithdrawForm {...props} form={form} onClose={() => setOpen(false)} />;
}

/**
 * The form itself, drawn only while it is open: **Why**, the sentence
 * that says what a withdrawal does and does not do, and **Withdraw
 * photograph** and **Cancel**. The command goes out under the key of the
 * user, the command and the photograph, so that a second press of an
 * unchanged form replays.
 */
function WithdrawForm({
  userId,
  photographId,
  readAgain,
  onWithdrawn,
  form,
  onClose,
}: Props & {
  form: RefObject<HTMLFormElement | null>;
  onClose: () => void;
}) {
  const [why, setWhy] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    // A form with no reason sends nothing.
    if (busy || why === "") {
      return;
    }
    const payload: WithdrawPayload = { photograph_id: photographId, why };
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      {
        userId,
        command: "withdraw_inspection_photograph",
        rowId: photographId,
      },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/withdraw_inspection_photograph", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      // The pane closes, and this form with it.
      await onWithdrawn();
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
        Why
        <textarea
          required
          maxLength={MOST_CHARACTERS}
          rows={2}
          value={why}
          onChange={(event) => setWhy(event.target.value)}
        />
      </label>
      <p className="inspection-note">
        A withdrawn photograph is shown to nobody and cannot be used. It is not
        deleted.
      </p>
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Withdraw photograph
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
