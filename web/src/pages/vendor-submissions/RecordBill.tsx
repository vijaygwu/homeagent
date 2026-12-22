// The form that records the bill of an invoice a vendor sent
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The form that records the
// bill"). It opens with what the vendor typed and with the account of the
// vendor's trade, for a person to check and change. The vendor is text and
// no field: the session of the one who sent it settled it.
//
// It is no copy of the inbox's form, which takes an email, starts empty and
// sends up to three commands. This one hands the seven fields of the
// ledger's one command to the view that draws it, which sends them and says
// what became of them.
import { useQuery } from "@tanstack/react-query";
import {
  type FormEvent,
  type ReactNode,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import { centsOf } from "../../amounts";
import { api } from "../../api/client";
import { formatCents } from "../../money";
import { pillClass, standingState } from "../../states";
import { AMOUNT_NOT_READ } from "../billRefusals";
import {
  accountOfTrade,
  type Detail,
  type Options,
  type RecordPayload,
} from "./reading";
import { FROM_THE_VENDOR } from "./words";

type Props = {
  submission: Detail;
  /** The reader's own day, for the vendor's standing. */
  on: string;
  /** Whether a request is on its way. */
  busy: boolean;
  /** Whether nothing may be sent now. */
  blocked: boolean;
  /** What the view says of the last call, drawn. */
  said: ReactNode;
  /** Says something of the form before anything is sent. */
  onSay: (text: string) => void;
  onRecord: (payload: RecordPayload) => void;
  onCancel: () => void;
};

export function RecordBill(props: Props) {
  const { on, busy, said, onCancel } = props;
  // The same choices the inbox's form asks, and kept under the same key.
  const options = useQuery({
    queryKey: ["bill-options", on],
    queryFn: async (): Promise<Options> => {
      const { data, response } = await api.GET("/api/bill-options", {
        params: { query: { on } },
      });
      if (!data) {
        throw new Error(`GET bill options answered ${response.status}`);
      }
      return data;
    },
  });
  const loaded = options.data;

  return (
    <div className="inbox-record">
      <h2>Record the bill</h2>
      {loaded !== undefined && loaded.associations.length > 0 ? (
        <Fields {...props} options={loaded} />
      ) : (
        <div className="bill-fields">
          {options.isPending && <p className="status">Loading the form…</p>}
          {options.isError && (
            <p className="error" role="alert">
              Could not load the form.{" "}
              <button type="button" onClick={() => options.refetch()}>
                Try again
              </button>
            </p>
          )}
          {loaded !== undefined && (
            <p className="status">No association has a ledger yet.</p>
          )}
          {said}
          <div className="form-buttons">
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={onCancel}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

/** The fields, once their choices are there. */
function Fields({
  submission,
  busy,
  blocked,
  said,
  onSay,
  onRecord,
  onCancel,
  options,
}: Props & { options: Options }) {
  const [associationId, setAssociationId] = useState(() =>
    options.associations.some((one) => one.id === submission.association.id)
      ? (submission.association.id ?? "")
      : "",
  );
  const association = options.associations.find(
    (one) => one.id === associationId,
  );
  const [number, setNumber] = useState(submission.invoice_number);
  const [date, setDate] = useState(submission.invoice_date);
  const [amount, setAmount] = useState(() =>
    formatCents(submission.amount_cents),
  );
  // A fund and an account belong to one association, so the two are set
  // together whenever it changes.
  const [coding, setCoding] = useState(() =>
    accountOfTrade(association, submission.suggested_account_code),
  );
  const [description, setDescription] = useState(submission.description);
  const first = useRef<HTMLSelectElement>(null);
  const typedId = useId();
  useEffect(() => {
    first.current?.focus();
  }, []);

  const funds = association?.funds ?? [];
  const accounts =
    funds.find((fund) => fund.code === coding.fundCode)?.accounts ?? [];
  const mark = standingState(submission.vendor.standing);
  const typed = submission.association.id === null;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (
      blocked ||
      associationId === "" ||
      number.trim() === "" ||
      date === "" ||
      coding.accountId === "" ||
      description.trim() === ""
    ) {
      return;
    }
    const cents = centsOf(amount);
    if (cents === null) {
      onSay(AMOUNT_NOT_READ);
      return;
    }
    // The seven fields of the ledger's command, and no other: the fund is
    // not sent, since the account names it.
    onRecord({
      association_id: associationId,
      vendor_id: submission.vendor.id,
      invoice_number: number.trim(),
      invoice_date: date,
      amount_cents: cents,
      expense_account_id: coding.accountId,
      description: description.trim(),
    });
  }

  return (
    <form className="bill-fields" onSubmit={submit}>
      <p className="submission-note">{FROM_THE_VENDOR}</p>
      <label>
        Association
        <select
          ref={first}
          required
          value={associationId}
          aria-describedby={typed ? typedId : undefined}
          onChange={(event) => {
            const chosen = event.target.value;
            setAssociationId(chosen);
            setCoding(
              accountOfTrade(
                options.associations.find((one) => one.id === chosen),
                submission.suggested_account_code,
              ),
            );
          }}
        >
          <option value="" />
          {options.associations.map((one) => (
            <option key={one.id} value={one.id}>
              {one.name}
            </option>
          ))}
        </select>
      </label>
      {typed && (
        <p className="field-note" id={typedId}>
          The vendor typed: {submission.association.name}
        </p>
      )}
      <dl className="submission-vendor">
        <dt>Vendor</dt>
        <dd>{submission.vendor.name}</dd>
      </dl>
      {mark !== null && (
        <p className="vendor-mark">
          <span className={pillClass(mark)}>{mark.text}</span>
        </p>
      )}
      <label>
        Invoice number
        <input
          type="text"
          required
          maxLength={100}
          value={number}
          onChange={(event) => setNumber(event.target.value)}
        />
      </label>
      <label>
        Invoice date
        <input
          type="date"
          required
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
      </label>
      <label>
        Amount
        <input
          type="text"
          inputMode="decimal"
          required
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
      </label>
      <label>
        Fund
        <select
          required
          value={coding.fundCode}
          onChange={(event) =>
            // An account belongs to one fund.
            setCoding({ fundCode: event.target.value, accountId: "" })
          }
        >
          <option value="" />
          {funds.map((fund) => (
            <option key={fund.code} value={fund.code}>
              {fund.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Account
        <select
          required
          value={coding.accountId}
          onChange={(event) =>
            setCoding({ ...coding, accountId: event.target.value })
          }
        >
          <option value="" />
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.code} {account.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Description
        <input
          type="text"
          required
          maxLength={200}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </label>
      {said}
      <div className="form-buttons">
        <button type="submit" className="primary" disabled={blocked}>
          Record bill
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
