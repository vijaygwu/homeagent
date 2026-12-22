import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { centsOf } from "../amounts";
import { dayInWords } from "../dates";
import { randomKey } from "../idempotency";
import { amountText } from "../pages/packetText";
import { pillClass, type State, VENDOR_SENT } from "../states";
import {
  type VendorMe,
  type VendorSubmission,
  type VendorSubmissionForm,
  type VendorSubmissionList,
  vendorApi,
} from "./client";
import { VENDOR_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";
import { type SignOut, VendorHeader } from "./VendorHeader";
import { NONE_HERE, SignedOut, useLeaveWhenSignedOut } from "./VendorHome";

const FORM_KEY = [VENDOR_DATA_KEY, "submission-form"];
const LIST_KEY = [VENDOR_DATA_KEY, "submissions"];

// The most characters the server takes in each text.
const MOST_IN_A_NUMBER = 100;
const MOST_IN_A_TEXT = 200;

// The values of the field Association: one that is not chosen yet, the one
// that opens the field for a name, and a name of the list behind a mark of
// its own, so that no association's name is ever read as one of the two.
const NOT_CHOSEN = "";
const ANOTHER = "another";
const NAMED = "named:";

const AMOUNT_NOT_READ =
  "Write the amount as dollars and cents, as in 1,250.00.";
const CHECK_THE_FIELDS =
  "Check the fields: one of them cannot be used as it is.";
const NOT_SENT = "Could not send. Try again.";
// No answer: the page cannot know whether the invoice was stored, and says
// so. The same values go under the same press, so they are stored once.
const UNKNOWN =
  "We could not confirm that your invoice was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";

function inactiveText(company: string): string {
  return `${company} is not taking invoices from you here. Contact them directly.`;
}

/** What the page says of a refusal of the command's, by its code. The two
 * that take the form away, `login_disabled` and `vendor_inactive`, are not
 * said in the form. */
function refusalText(code: string | undefined, company: string): string {
  switch (code) {
    case "date_in_the_future":
      return "The invoice date is in the future.";
    case "not_your_association":
      return "Choose the association again, or choose Another association and type its name.";
    case "already_on_record":
      return `${company} already has an invoice with this number from you.`;
    case "already_sent":
      return "You have already sent an invoice with this number. It is waiting for the staff.";
    case "too_many_today":
      return `You have sent twenty invoices today. You can send more tomorrow, or contact ${company} directly.`;
    case "key_reuse_mismatch":
      return "This form was already sent with other values. Check the list below before you send it again.";
    default:
      return NOT_SENT;
  }
}

/** What the page says of an invoice the server holds. A press that is sent
 * again is answered with what became of the invoice since. */
function sentText(state: VendorSubmission["state"], company: string): string {
  switch (state) {
    case "recorded":
      return `Your invoice had been sent, and the staff of ${company} have recorded it.`;
    case "returned":
      return `Your invoice had been sent, and the staff of ${company} returned it. See below.`;
    default:
      return `Your invoice was sent to the staff of ${company}.`;
  }
}

/** The form: the invoice's five fields and the button that sends it. */
function SendForm({
  associations,
  company,
  onInactive,
  onSignedOut,
}: {
  /** The names of the associations the vendor has a bill of. */
  associations: string[];
  company: string;
  /** The server refused: the vendor is not active any more. */
  onInactive: () => void;
  onSignedOut: () => void;
}) {
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState(NOT_CHOSEN);
  const [typedName, setTypedName] = useState("");
  const [number, setNumber] = useState("");
  const [date, setDate] = useState("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [away, setAway] = useState(false);
  const [sent, setSent] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // Whether an invoice is away, for a second press that comes before the
  // button is drawn as one that cannot be pressed.
  const sending = useRef(false);
  // The press of each invoice whose fate is not known, by its values.
  const presses = useRef(new Map<string, string>());

  // With no name to choose, the one choice there is stands chosen. A name
  // that has left the list since it was chosen is no choice.
  const named = associations.find((name) => `${NAMED}${name}` === chosen);
  const another = associations.length === 0 || chosen === ANOTHER;
  let choice = NOT_CHOSEN;
  if (another) {
    choice = ANOTHER;
  } else if (named !== undefined) {
    choice = chosen;
  }

  function clear() {
    setChosen(NOT_CHOSEN);
    setTypedName("");
    setNumber("");
    setDate("");
    setAmount("");
    setDescription("");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) {
      return;
    }
    setSent(null);
    setProblem(null);
    // As the server stores them: with no white space around them.
    const association = another ? typedName.trim() : named;
    const invoiceNumber = number.trim();
    const words = description.trim();
    if (!association || !invoiceNumber || !date || !words) {
      setProblem(CHECK_THE_FIELDS);
      return;
    }
    const cents = centsOf(amount);
    if (cents === null) {
      setProblem(AMOUNT_NOT_READ);
      return;
    }
    const values = {
      // Exactly one of the two: a name that was chosen, or one typed.
      ...(another
        ? { other_association: association }
        : { association_name: association }),
      invoice_number: invoiceNumber,
      invoice_date: date,
      amount_cents: cents,
      description: words,
    };
    const typed = JSON.stringify(values);
    const press = presses.current.get(typed) ?? randomKey();
    presses.current.set(typed, press);
    sending.current = true;
    setAway(true);
    try {
      const { data, error, response } = await vendorApi.POST(
        "/api/vendor-portal/submissions",
        { body: { press_id: press, ...values } },
      );
      if (data) {
        presses.current.delete(typed);
        clear();
        setSent(sentText(data.state, company));
        askAgain();
        return;
      }
      if (response.status === 401) {
        onSignedOut();
        return;
      }
      if (response.status === 409) {
        // Refused, and not stored under this press: the next is a new one.
        presses.current.delete(typed);
        // A refusal that is no JSON is a text.
        const code =
          typeof error === "object" && "error" in error
            ? error.error
            : undefined;
        if (code === "login_disabled") {
          onSignedOut();
          return;
        }
        // It rests on something that changed since the page was read.
        askAgain();
        if (code === "vendor_inactive") {
          onInactive();
          return;
        }
        setProblem(refusalText(code, company));
        return;
      }
      if (response.status === 422) {
        presses.current.delete(typed);
        setProblem(CHECK_THE_FIELDS);
        return;
      }
      if (response.status === 403) {
        // A missing or an old CSRF token is mended by nothing else here.
        await vendorApi.GET("/api/auth/csrf").catch(() => undefined);
      }
      // The press is kept: an answer such as a 500 does not say for
      // certain that nothing was stored.
      setProblem(NOT_SENT);
    } catch {
      setProblem(UNKNOWN);
    } finally {
      sending.current = false;
      setAway(false);
    }
  }

  /** The associations to choose from and the list below are asked again. */
  function askAgain() {
    void queryClient.invalidateQueries({ queryKey: [VENDOR_DATA_KEY] });
  }

  // The texts are read-only and not disabled while an invoice is away, so
  // that nothing typed then is lost when the form is cleared.
  return (
    <form className="invoice-form" onSubmit={submit}>
      <label>
        Association
        <select
          required
          value={choice}
          disabled={away}
          onChange={(event) => setChosen(event.target.value)}
        >
          {associations.length > 0 && (
            <option value={NOT_CHOSEN}>Choose an association</option>
          )}
          {associations.map((name) => (
            <option key={name} value={`${NAMED}${name}`}>
              {name}
            </option>
          ))}
          <option value={ANOTHER}>Another association</option>
        </select>
      </label>
      {another && (
        <label>
          Name of the association
          <input
            required
            maxLength={MOST_IN_A_TEXT}
            value={typedName}
            readOnly={away}
            onChange={(event) => setTypedName(event.target.value)}
          />
        </label>
      )}
      <label>
        Invoice number
        <input
          required
          maxLength={MOST_IN_A_NUMBER}
          value={number}
          readOnly={away}
          onChange={(event) => setNumber(event.target.value)}
        />
      </label>
      <label>
        Invoice date
        <input
          type="date"
          required
          value={date}
          readOnly={away}
          onChange={(event) => setDate(event.target.value)}
        />
      </label>
      <label>
        Amount
        <input
          required
          inputMode="decimal"
          value={amount}
          readOnly={away}
          aria-invalid={problem === AMOUNT_NOT_READ}
          onChange={(event) => setAmount(event.target.value)}
        />
      </label>
      <label>
        What it was for
        <input
          required
          maxLength={MOST_IN_A_TEXT}
          value={description}
          readOnly={away}
          onChange={(event) => setDescription(event.target.value)}
        />
      </label>
      {problem !== null && (
        <p className="error" role="alert">
          {problem}
        </p>
      )}
      {sent !== null && (
        <p className="status" role="status">
          {sent}
        </p>
      )}
      <button type="submit" disabled={away}>
        Send invoice
      </button>
    </form>
  );
}

/** The state of what was sent, as a pill shows it. The list holds the two
 * of the table; another is shown as it came, on the quiet pill. */
function stateOf(state: string): State {
  return Object.hasOwn(VENDOR_SENT, state)
    ? VENDOR_SENT[state as keyof typeof VENDOR_SENT]
    : { text: state, colour: "grey" };
}

/** What this vendor sent that is no bill yet, sent last first. */
function NotRecorded({
  mayCorrect,
  onSignedOut,
}: {
  /** The vendor may send an invoice, and so send one again. */
  mayCorrect: boolean;
  onSignedOut: () => void;
}) {
  const list = useQuery({
    queryKey: LIST_KEY,
    queryFn: async (): Promise<VendorSubmissionList> => {
      const { data, response } = await vendorApi.GET(
        "/api/vendor-portal/submissions",
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET submissions answered ${response.status}`);
    },
  });
  useLeaveWhenSignedOut(list.error, onSignedOut);

  if (list.isPending) {
    return <p className="status">{LOADING}</p>;
  }
  // A list that could not be asked again may lack what was just sent, or
  // hold what is a bill by now: the page says so beside it.
  const failed = list.isError && (
    <p className="error" role="alert">
      {FAILED}
    </p>
  );
  if (list.data === undefined) {
    return failed;
  }
  const { items, more } = list.data;
  // An item has no id of its own: its place in the list names it.
  const named = items.map((item, place) => ({ item, name: `${place}` }));
  return (
    <>
      {failed}
      {items.length === 0 ? (
        <p className="status">{NONE_HERE}</p>
      ) : (
        <ul className="invoice-sent">
          {named.map(({ item, name }) => {
            const state = stateOf(item.state);
            return (
              <li key={name}>
                <p>
                  <strong>{item.invoice_number}</strong>{" "}
                  <span className={pillClass(state)}>{state.text}</span>
                </p>
                <p>{item.association_name}</p>
                <p>
                  {dayInWords(item.invoice_date)},{" "}
                  {amountText(item.amount_cents)}
                </p>
                {item.state === "returned" && (
                  <>
                    <p className="invoice-reason">{item.reason}</p>
                    {mayCorrect && <p>Correct it and send it again.</p>}
                  </>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {more && <p className="status">Only the last 100 are shown.</p>}
    </>
  );
}

/**
 * Send an invoice (docs/specs/m3-6-a-vendor-sends-an-invoice.md): the
 * vendor types an invoice's fields for the company's staff, and reads here
 * what it sent that is no bill yet. What it sends is a claim: a person of
 * the staff records the bill, and the page says so. Everything a person
 * typed is drawn as text and never set as HTML.
 */
export function VendorSend({
  vendor,
  signOut,
  onSignedOut,
}: {
  vendor: VendorMe;
  /** The two facts of a sign-out and the press, for the header. */
  signOut: SignOut;
  /** A request answered 401: the session ended without the vendor. */
  onSignedOut: () => void;
}) {
  // The session is over. What reads for the vendor is taken off the page
  // first and the page is left after that: a reading still drawn while the
  // app forgets what it cached would be asked, and cached, once more.
  const [over, setOver] = useState(false);
  useEffect(() => {
    if (over) {
      onSignedOut();
    }
  }, [over, onSignedOut]);

  return (
    <>
      <VendorHeader vendor={vendor} signOut={signOut} />
      <main>
        {over ? (
          <p className="status">{LOADING}</p>
        ) : (
          <SendPage
            company={vendor.company.name}
            onSignedOut={() => setOver(true)}
          />
        )}
      </main>
    </>
  );
}

/** What the page holds under its header, for a session that stands. */
function SendPage({
  company,
  onSignedOut,
}: {
  company: string;
  onSignedOut: () => void;
}) {
  // A press was refused because the vendor was made inactive while the
  // form stood open. It is this page's own, and holds whether or not the
  // form's reading can be asked again.
  const [madeInactive, setMadeInactive] = useState(false);
  const form = useQuery({
    queryKey: FORM_KEY,
    queryFn: async (): Promise<VendorSubmissionForm> => {
      const { data, response } = await vendorApi.GET(
        "/api/vendor-portal/submission-form",
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET submission form answered ${response.status}`);
    },
  });
  useLeaveWhenSignedOut(form.error, onSignedOut);
  const maySend = form.data?.can_send === true && !madeInactive;

  return (
    <>
      <h1>Send an invoice</h1>
      <p className="invoice-line">
        <Link to="/vendor-portal">Back to your invoices</Link>
      </p>
      <p className="invoice-line">
        Send an invoice to {company}. It is not a bill until their staff record
        it.
      </p>
      {content()}
      <h2>Not recorded yet</h2>
      <NotRecorded mayCorrect={maySend} onSignedOut={onSignedOut} />
    </>
  );

  function content() {
    if (form.isPending) {
      return <p className="status">{LOADING}</p>;
    }
    if (form.data === undefined) {
      return (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    if (!maySend) {
      return (
        <p className="status" role="alert">
          {inactiveText(company)}
        </p>
      );
    }
    return (
      <SendForm
        associations={form.data.associations}
        company={company}
        onInactive={() => setMadeInactive(true)}
        onSignedOut={onSignedOut}
      />
    );
  }
}
