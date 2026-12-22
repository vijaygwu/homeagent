// The form that returns an invoice to its vendor
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md): one reason, which the
// vendor reads in its portal. Nothing is emailed. What became of the call
// is worked out and said by the view that draws this form.
import {
  type FormEvent,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { MAX_REASON_LENGTH } from "./reading";
import { THE_VENDOR_READS_THIS } from "./words";

export function ReturnForm({
  busy,
  blocked,
  said,
  onReturn,
  onCancel,
}: {
  /** Whether a request is on its way. */
  busy: boolean;
  /** Whether nothing may be sent now. */
  blocked: boolean;
  /** What the view says of the last call, drawn. */
  said: ReactNode;
  /** The reason with no white space at its ends, which may be empty. */
  onReturn: (reason: string) => void;
  onCancel: () => void;
}) {
  const [reason, setReason] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    field.current?.focus();
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!blocked) {
      onReturn(reason.trim());
    }
  }

  return (
    <form className="row-form" onSubmit={submit}>
      <label>
        Reason
        <textarea
          ref={field}
          rows={3}
          maxLength={MAX_REASON_LENGTH}
          aria-describedby="return-note"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
      </label>
      <p className="field-note" id="return-note">
        {THE_VENDOR_READS_THIS}
      </p>
      {said}
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          Return invoice
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
