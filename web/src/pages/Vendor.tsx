// One vendor's page (docs/specs/m3-3-vendor-page.md): what the firm's
// associations were billed by the vendor, what they have paid, what is
// unpaid and how long payment takes, then the same by association and by
// month, and the vendor's bills in every association. The page reads and
// changes nothing. A bill's state is worded and coloured by
// `web/src/states.ts`, and a day and a month are written in words
// (docs/specs/u3-one-set-of-words.md).
//
// Since docs/specs/v2-vendor-records.md the page also shows what is on
// file for the vendor, a tax form, insurance certificates and licenses,
// its standing on a day, and what each association paid it in a calendar
// year, held against that year's reporting threshold. The day is the one
// the address names, or the reader's own, which `web/src/today.ts` gives:
// the page reads no clock, and a day it shows in words is one the server
// sent. A person records a tax form, a certificate or a license from the
// page, each through its command. The page states what is on file and
// what was paid, and gives no tax advice.
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  type FormEvent,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords, monthInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { SESSION_KEY } from "../session";
import {
  BILL,
  IN_GOOD_STANDING,
  pillClass,
  recordState,
  standingState,
  UNPAID,
  VENDOR,
  VENDOR_RECORD_WORDS,
  VENDOR_STANDING,
} from "../states";
import { dayAsked } from "../today";
import { amountText } from "./packetText";
import { FIRST_DAY, LAST_DAY, onOf, tradeText } from "./Vendors";

type VendorDetail = components["schemas"]["VendorDetailOut"];
type TaxForm = components["schemas"]["VendorTaxFormOut"];
type Certificate = components["schemas"]["VendorInsuranceOut"];
type License = components["schemas"]["VendorLicenseOut"];
type Year = components["schemas"]["VendorYearOut"];
type TaxFormPayload = components["schemas"]["RecordVendorTaxFormPayload"];
type InsurancePayload = components["schemas"]["RecordVendorInsurancePayload"];
type LicensePayload = components["schemas"]["RecordVendorLicensePayload"];
type Role = StaffUser["role"];
type Totals = components["schemas"]["VendorTotalsOut"];
type AssociationRow = components["schemas"]["VendorAssociationOut"];
type MonthRow = components["schemas"]["VendorMonthOut"];
type Bill = components["schemas"]["VendorBillOut"];
type BillPage = components["schemas"]["VendorBillPage"];
type Status = Bill["status"];

const PAGE_SIZE = 50;

// The states of a bill, in the table's order, and the words of a fund, as
// the bills page of an association shows them.
const STATUSES = Object.keys(BILL) as Status[];
const FUND_TEXT: Record<Bill["fund"], string> = {
  operating: "Operating",
  reserve: "Reserve",
};

/** What stands where there are no days to pay: no bill is paid yet. */
const NO_DAYS = "—";

function daysText(days: number | null): string {
  return days === null ? NO_DAYS : String(days);
}

/** "1 bill", and "0 bills" or "7 bills" for any other number. */
function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

/** Over how many paid bills the days to pay are an average. */
function averageText(paidCount: number): string {
  if (paidCount === 0) {
    return "no paid bill yet";
  }
  return paidCount === 1
    ? "average of 1 paid bill"
    : `average of ${paidCount} paid bills`;
}

function statusOf(value: string | null): Status | undefined {
  return STATUSES.find((status) => status === value);
}

// --- What is on file (docs/specs/v2-vendor-records.md) ---------------------

// The roles the server lets record a tax form, a certificate and a
// license. The server decides; this only chooses who is offered a button.
const MAY_RECORD: readonly Role[] = ["admin", "manager", "accountant"];

const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const NOT_KNOWN = "The result is not known. The page has been read again.";

// The seven classifications a vendor can give, in the order the form they
// were read on lists them, each in words.
const CLASSIFICATION_TEXT: Record<
  TaxFormPayload["tax_classification"],
  string
> = {
  individual: "Individual or sole proprietor",
  c_corporation: "C corporation",
  s_corporation: "S corporation",
  partnership: "Partnership",
  trust_or_estate: "Trust or estate",
  limited_liability_company: "Limited liability company",
  other: "Other",
};
const CLASSIFICATIONS = Object.keys(
  CLASSIFICATION_TEXT,
) as TaxFormPayload["tax_classification"][];

/** A classification in words; one the page does not know, as it came. */
function classificationText(stored: string): string {
  return Object.hasOwn(CLASSIFICATION_TEXT, stored)
    ? CLASSIFICATION_TEXT[stored as keyof typeof CLASSIFICATION_TEXT]
    : stored;
}

// The two kinds of cover, in words.
const COVER_TEXT: Record<InsurancePayload["kind"], string> = {
  general_liability: "General liability",
  workers_compensation: "Workers' compensation",
};
const COVERS = Object.keys(COVER_TEXT) as InsurancePayload["kind"][];

/** The longest carrier and issuer, and the longest policy number and
 * license number, a field takes: the server's limits. */
const MAX_NAME_LENGTH = 200;
const MAX_NUMBER_LENGTH = 40;

/** The state of a row in its cell: an amber pill for one that has run out
 * or expires soon, plain words for the other three, and nothing where the
 * answer gives no state. */
function StateCell({
  state,
  soonDays,
}: {
  state: string | null;
  soonDays: number;
}) {
  const pill = recordState(state, soonDays);
  if (pill !== null) {
    return (
      <td>
        <span className={pillClass(pill)}>{pill.text}</span>
      </td>
    );
  }
  const words =
    state !== null && Object.hasOwn(VENDOR_RECORD_WORDS, state)
      ? VENDOR_RECORD_WORDS[state as keyof typeof VENDOR_RECORD_WORDS]
      : "";
  return <td>{words}</td>;
}

/** How a command a form sent ended. */
type Sent =
  | { kind: "done" }
  | { kind: "refused"; status: number }
  // No answer came: the connection failed, so the result is not known.
  | { kind: "unknown" };

async function postTaxForm(
  key: string,
  payload: TaxFormPayload,
): Promise<Sent> {
  try {
    const { data, response } = await api.POST(
      "/api/commands/record_vendor_tax_form",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "done" }
      : { kind: "refused", status: response.status };
  } catch {
    return { kind: "unknown" };
  }
}

async function postInsurance(
  key: string,
  payload: InsurancePayload,
): Promise<Sent> {
  try {
    const { data, response } = await api.POST(
      "/api/commands/record_vendor_insurance",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "done" }
      : { kind: "refused", status: response.status };
  } catch {
    return { kind: "unknown" };
  }
}

async function postLicense(
  key: string,
  payload: LicensePayload,
): Promise<Sent> {
  try {
    const { data, response } = await api.POST(
      "/api/commands/record_vendor_license",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "done" }
      : { kind: "refused", status: response.status };
  } catch {
    return { kind: "unknown" };
  }
}

/** What a card of records is given to record with. */
type Recording = {
  /** The vendor the records are of. */
  vendorId: string;
  /** Who is signed in; null when the page does not know. */
  user: StaffUser | null;
  /** Reads the vendor again. */
  onRead: () => Promise<unknown>;
};

type RecordCardProps<Payload> = {
  /** The card's heading, and the id it names its table by. */
  heading: string;
  headingId: string;
  /** The words of the button that opens the form, of the form's own
   * button, and of the line that says a record was made. */
  openWords: string;
  submitWords: string;
  recordedWords: string;
  command: string;
  recording: Recording;
  /** Sends the command under a key. */
  post: (key: string, payload: Payload) => Promise<Sent>;
  /** The payload the form holds; null while a required field is empty. */
  payload: () => Payload | null;
  /** Empties the form's fields. */
  onClose: () => void;
  /** The fields of the form. */
  fields: ReactNode;
  /** The table of the rows on file, or the one line that says there is
   * none. */
  children: ReactNode;
};

/**
 * One card of what is on file: its heading, its table or its one line,
 * and, for a role that may record, a button that opens a form under them.
 * No form is open when the page opens. The form's own button sends the one
 * command, under a key of the user, the command and the vendor, so that a
 * second press of an unchanged form replays; "Cancel" sends nothing.
 */
function RecordCard<Payload>({
  heading,
  headingId,
  openWords,
  submitWords,
  recordedWords,
  command,
  recording,
  post,
  payload,
  onClose,
  fields,
  children,
}: RecordCardProps<Payload>) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{
    text: string;
    tone: "status" | "alert";
  } | null>(null);
  const { vendorId, user, onRead } = recording;
  const mayRecord = user !== null && MAY_RECORD.includes(user.role);
  // The keyboard's place (look rule 14): in the form's first field when
  // the form opens, and on the button that opened it when it closes, on
  // Cancel and once its command is carried out.
  const form = useRef<HTMLFormElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (open && !wasOpen.current) {
      form.current?.querySelector<HTMLElement>("input, select")?.focus();
    } else if (!open && wasOpen.current) {
      opener.current?.focus();
    }
    wasOpen.current = open;
  }, [open]);

  function close() {
    setOpen(false);
    onClose();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const held = payload();
    // A required field left empty sends nothing.
    if (busy || held === null) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      { userId: user?.id ?? "", command, rowId: vendorId },
      held,
    );
    const sent = await post(key, held);
    if (sent.kind === "done") {
      close();
      await onRead();
      setMessage({ text: recordedWords, tone: "status" });
    } else if (sent.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage({
        text: sent.status === 403 ? NOT_ALLOWED : NOT_SAVED,
        tone: "alert",
      });
    } else {
      await onRead();
      setMessage({ text: NOT_KNOWN, tone: "alert" });
    }
    setBusy(false);
  }

  return (
    <div className="table-card vendor-record">
      <h2 className="vendor-heading" id={headingId}>
        {heading}
      </h2>
      {children}
      {mayRecord && !open && (
        <p className="record-actions">
          <button
            type="button"
            ref={opener}
            onClick={() => {
              setMessage(null);
              setOpen(true);
            }}
          >
            {openWords}
          </button>
        </p>
      )}
      {mayRecord && open && (
        <form className="record-form" ref={form} onSubmit={submit}>
          <div className="record-fields">{fields}</div>
          <div className="form-buttons">
            <button type="submit" className="primary" disabled={busy}>
              {submitWords}
            </button>
            <button type="button" disabled={busy} onClick={close}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {message !== null && (
        <p
          className={
            message.tone === "alert" ? "error record-message" : "record-message"
          }
          role={message.tone}
        >
          {message.text}
        </p>
      )}
    </div>
  );
}

type RecordsProps = { recording: Recording; soonDays: number };

function TaxForms({ rows, recording }: { rows: TaxForm[] } & RecordsProps) {
  const [receivedOn, setReceivedOn] = useState("");
  const [classification, setClassification] = useState("");

  function payload(): TaxFormPayload | null {
    const chosen = CLASSIFICATIONS.find((stored) => stored === classification);
    if (receivedOn === "" || chosen === undefined) {
      return null;
    }
    return {
      vendor_id: recording.vendorId,
      received_on: receivedOn,
      tax_classification: chosen,
    };
  }

  return (
    <RecordCard
      heading="Tax form"
      headingId="vendor-tax-forms-heading"
      openWords="Record a tax form"
      submitWords="Record tax form"
      recordedWords="Tax form recorded."
      command="record_vendor_tax_form"
      recording={recording}
      post={postTaxForm}
      payload={payload}
      onClose={() => {
        setReceivedOn("");
        setClassification("");
      }}
      fields={
        <>
          <label>
            Received on
            <input
              className="vendor-field"
              type="date"
              required
              min={FIRST_DAY}
              max={LAST_DAY}
              value={receivedOn}
              onChange={(event) => setReceivedOn(event.target.value)}
            />
          </label>
          <label>
            Tax classification
            <select
              className="vendor-field"
              required
              value={classification}
              onChange={(event) => setClassification(event.target.value)}
            >
              <option value="">Choose a classification</option>
              {CLASSIFICATIONS.map((stored) => (
                <option key={stored} value={stored}>
                  {CLASSIFICATION_TEXT[stored]}
                </option>
              ))}
            </select>
          </label>
        </>
      }
    >
      {rows.length === 0 ? (
        <p className="status">{VENDOR_STANDING.no_tax_form.text}.</p>
      ) : (
        <table
          className="vendor-tax-forms"
          aria-labelledby="vendor-tax-forms-heading"
        >
          <thead>
            <tr>
              <th scope="col">Received</th>
              <th scope="col">Classification</th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{dayInWords(row.received_on)}</td>
                {/* Text, as the server sent it: never set as HTML. */}
                <td>{classificationText(row.tax_classification)}</td>
                <td>{VENDOR_RECORD_WORDS[row.state]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </RecordCard>
  );
}

function Insurance({
  rows,
  recording,
  soonDays,
}: { rows: Certificate[] } & RecordsProps) {
  const [kind, setKind] =
    useState<InsurancePayload["kind"]>("general_liability");
  const [carrier, setCarrier] = useState("");
  const [policyNumber, setPolicyNumber] = useState("");
  const [expiresOn, setExpiresOn] = useState("");

  function payload(): InsurancePayload | null {
    if (
      carrier.trim() === "" ||
      policyNumber.trim() === "" ||
      expiresOn === ""
    ) {
      return null;
    }
    return {
      vendor_id: recording.vendorId,
      kind,
      carrier: carrier.trim(),
      policy_number: policyNumber.trim(),
      expires_on: expiresOn,
    };
  }

  return (
    <RecordCard
      heading="Insurance"
      headingId="vendor-insurance-heading"
      openWords="Record a certificate"
      submitWords="Record certificate"
      recordedWords="Certificate recorded."
      command="record_vendor_insurance"
      recording={recording}
      post={postInsurance}
      payload={payload}
      onClose={() => {
        setKind("general_liability");
        setCarrier("");
        setPolicyNumber("");
        setExpiresOn("");
      }}
      fields={
        <>
          <label>
            Cover
            <select
              className="vendor-field"
              required
              value={kind}
              onChange={(event) =>
                setKind(
                  COVERS.find((stored) => stored === event.target.value) ??
                    "general_liability",
                )
              }
            >
              {COVERS.map((stored) => (
                <option key={stored} value={stored}>
                  {COVER_TEXT[stored]}
                </option>
              ))}
            </select>
          </label>
          <label>
            Carrier
            <input
              className="vendor-field"
              type="text"
              required
              maxLength={MAX_NAME_LENGTH}
              value={carrier}
              onChange={(event) => setCarrier(event.target.value)}
            />
          </label>
          <label>
            Policy number
            <input
              className="vendor-field"
              type="text"
              required
              maxLength={MAX_NUMBER_LENGTH}
              value={policyNumber}
              onChange={(event) => setPolicyNumber(event.target.value)}
            />
          </label>
          <label>
            Expires on
            <input
              className="vendor-field"
              type="date"
              required
              min={FIRST_DAY}
              max={LAST_DAY}
              value={expiresOn}
              onChange={(event) => setExpiresOn(event.target.value)}
            />
          </label>
        </>
      }
    >
      {rows.length === 0 ? (
        <p className="status">No certificate on file.</p>
      ) : (
        <table
          className="vendor-insurance"
          aria-labelledby="vendor-insurance-heading"
        >
          <thead>
            <tr>
              <th scope="col">Cover</th>
              <th scope="col">Carrier</th>
              <th scope="col">Policy number</th>
              <th scope="col">Expires</th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{COVER_TEXT[row.kind]}</td>
                {/* Text, as the server sent it: never set as HTML. */}
                <td>{row.carrier}</td>
                <td>{row.policy_number}</td>
                <td>{dayInWords(row.expires_on)}</td>
                <StateCell state={row.state} soonDays={soonDays} />
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </RecordCard>
  );
}

function Licenses({
  rows,
  recording,
  soonDays,
}: { rows: License[] } & RecordsProps) {
  const [licenseNumber, setLicenseNumber] = useState("");
  const [issuedBy, setIssuedBy] = useState("");
  const [expiresOn, setExpiresOn] = useState("");

  function payload(): LicensePayload | null {
    if (
      licenseNumber.trim() === "" ||
      issuedBy.trim() === "" ||
      expiresOn === ""
    ) {
      return null;
    }
    return {
      vendor_id: recording.vendorId,
      license_number: licenseNumber.trim(),
      issued_by: issuedBy.trim(),
      expires_on: expiresOn,
    };
  }

  return (
    <RecordCard
      heading="Licenses"
      headingId="vendor-licenses-heading"
      openWords="Record a license"
      submitWords="Record license"
      recordedWords="License recorded."
      command="record_vendor_license"
      recording={recording}
      post={postLicense}
      payload={payload}
      onClose={() => {
        setLicenseNumber("");
        setIssuedBy("");
        setExpiresOn("");
      }}
      fields={
        <>
          <label>
            License number
            <input
              className="vendor-field"
              type="text"
              required
              maxLength={MAX_NUMBER_LENGTH}
              value={licenseNumber}
              onChange={(event) => setLicenseNumber(event.target.value)}
            />
          </label>
          <label>
            Issued by
            <input
              className="vendor-field"
              type="text"
              required
              maxLength={MAX_NAME_LENGTH}
              value={issuedBy}
              onChange={(event) => setIssuedBy(event.target.value)}
            />
          </label>
          <label>
            Expires on
            <input
              className="vendor-field"
              type="date"
              required
              min={FIRST_DAY}
              max={LAST_DAY}
              value={expiresOn}
              onChange={(event) => setExpiresOn(event.target.value)}
            />
          </label>
        </>
      }
    >
      {rows.length === 0 ? (
        <p className="status">No license on file.</p>
      ) : (
        <table
          className="vendor-licenses"
          aria-labelledby="vendor-licenses-heading"
        >
          <thead>
            <tr>
              <th scope="col">License number</th>
              <th scope="col">Issued by</th>
              <th scope="col">Expires</th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                {/* Text, as the server sent it: never set as HTML. */}
                <td>{row.license_number}</td>
                <td>{row.issued_by}</td>
                <td>{dayInWords(row.expires_on)}</td>
                <StateCell state={row.state} soonDays={soonDays} />
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </RecordCard>
  );
}

/** The year an address asks for, when the vendor has payments dated in
 * it; the newest year otherwise. Undefined for a vendor with no payment. */
function yearShown(years: Year[], asked: string | null): Year | undefined {
  return years.find((year) => String(year.year) === asked) ?? years[0];
}

/**
 * What each association paid the vendor in one calendar year, held against
 * that year's reporting threshold. Each association is a payer of its own:
 * the verdict stands in its row, and the sum of the rows carries none. A
 * verdict is plain words and no state.
 */
function PaymentsByYear({
  years,
  taxForm,
}: {
  years: Year[];
  /** The tax form that stands, or undefined where none is on file. */
  taxForm: TaxForm | undefined;
}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const shown = yearShown(years, searchParams.get("year"));

  /** Put the year in the address. The bills' filter and the day are kept. */
  function choose(year: string) {
    setSearchParams((before) => {
      const next = new URLSearchParams(before);
      next.set("year", year);
      return next;
    });
  }

  return (
    <>
      {shown !== undefined && (
        <div className="filters">
          <label>
            Year
            <select
              value={String(shown.year)}
              onChange={(event) => choose(event.target.value)}
            >
              {years.map((year) => (
                <option key={year.year} value={String(year.year)}>
                  {year.year}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      <div className="table-card vendor-record vendor-years">
        <h2 className="vendor-heading" id="vendor-years-heading">
          Payments by year
        </h2>
        {shown === undefined ? (
          <p className="status">No payment yet.</p>
        ) : (
          <>
            {shown.threshold === null ? (
              <p className="year-threshold">
                No threshold is set for {shown.year}.
              </p>
            ) : (
              <>
                <p className="year-threshold">
                  Reporting threshold for payments made in {shown.year}:{" "}
                  {formatCents(shown.threshold.cents)} for each association that
                  pays.
                </p>
                {/* The name of the instructions is text, as the server
                    sent it. */}
                <p className="year-note">
                  Read in {shown.threshold.read_in}. A setting: check it against
                  the IRS's own text.
                </p>
              </>
            )}
            <table
              className="vendor-year"
              aria-labelledby="vendor-years-heading"
            >
              <thead>
                <tr>
                  <th scope="col">Association</th>
                  <th scope="col" className="number">
                    Paid in {shown.year}
                  </th>
                  <th scope="col">Against the threshold</th>
                </tr>
              </thead>
              <tbody>
                {shown.associations.map((row) => (
                  <tr key={row.association.id}>
                    <td>{row.association.name}</td>
                    <td className="number">{formatCents(row.paid_cents)}</td>
                    {/* A verdict in plain words; an empty cell where the
                        year has no threshold. */}
                    <td>{verdictText(row.reached)}</td>
                  </tr>
                ))}
                {/* The sum of the rows: a plain sum, with no verdict. */}
                <tr className="year-total">
                  <td>All associations</td>
                  <td className="number">{formatCents(shown.paid_cents)}</td>
                  <td />
                </tr>
              </tbody>
            </table>
            <p className="year-tax-form">
              Tax form:{" "}
              {taxForm === undefined
                ? VENDOR_STANDING.no_tax_form.text
                : `${VENDOR_RECORD_WORDS.on_file}, received ${dayInWords(taxForm.received_on)}`}
            </p>
            <p className="year-note">
              The amounts are the books' own, by the day each payment was made.
              "Reached" compares the two amounts and says nothing of whether a
              payment is to be reported. This page gives no tax advice and files
              nothing.
            </p>
          </>
        )}
      </div>
    </>
  );
}

/** Whether what an association paid is the year's threshold or more, in
 * plain words: a comparison of two amounts, and no state. */
function verdictText(reached: boolean | null): string {
  if (reached === null) {
    return "";
  }
  return reached ? "Reached" : "Not reached";
}

/** The four figures of the vendor, each with a line of small text under it. */
function Figures({ totals }: { totals: Totals }) {
  return (
    <div className="vendor-figures">
      <dl>
        <div>
          <dt>Billed</dt>
          <dd>{amountText(totals.billed_cents)}</dd>
          <dd className="figure-note">{billsText(totals.bill_count)}</dd>
        </div>
        <div>
          <dt>Paid</dt>
          <dd>{amountText(totals.paid_cents)}</dd>
          <dd className="figure-note">{billsText(totals.paid_count)}</dd>
        </div>
        <div>
          <dt>{UNPAID}</dt>
          <dd>{amountText(totals.waiting_cents)}</dd>
          {/* Each count with its noun and what its bills wait for. */}
          <dd className="figure-note">
            {billsText(totals.open_count)} to approve,{" "}
            {billsText(totals.approved_count)} to pay
          </dd>
        </div>
        <div>
          <dt>Days to pay</dt>
          <dd>{daysText(totals.days_to_pay)}</dd>
          <dd className="figure-note">{averageText(totals.paid_count)}</dd>
        </div>
      </dl>
    </div>
  );
}

function ByAssociation({ rows }: { rows: AssociationRow[] }) {
  return (
    <div className="table-card">
      <table className="vendor-associations">
        <caption>By association</caption>
        <thead>
          <tr>
            <th scope="col">Association</th>
            <th scope="col" className="number">
              Bills
            </th>
            <th scope="col" className="number">
              Billed
            </th>
            <th scope="col" className="number">
              Paid
            </th>
            <th scope="col" className="number">
              {UNPAID}
            </th>
            <th scope="col" className="number">
              Days to pay
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.association.id}>
              <td>
                <Link
                  className="row-link"
                  to={`/associations/${row.association.id}/bills`}
                >
                  {row.association.name}
                </Link>
              </td>
              <td className="number">{row.bill_count}</td>
              <td className="number">{formatCents(row.billed_cents)}</td>
              <td className="number">{formatCents(row.paid_cents)}</td>
              <td className="number">{formatCents(row.waiting_cents)}</td>
              <td className="number">{daysText(row.days_to_pay)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ByMonth({ rows }: { rows: MonthRow[] }) {
  return (
    <div className="table-card">
      <table className="vendor-months">
        <caption>By month</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            <th scope="col" className="number">
              Billed
            </th>
            <th scope="col" className="number">
              Paid
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.month}>
              <td>{monthInWords(row.month)}</td>
              <td className="number">{formatCents(row.billed_cents)}</td>
              <td className="number">{formatCents(row.paid_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * The vendor's bills in every association, with a filter by state that is
 * kept in the address. The table asks for itself, apart from the vendor:
 * at every change of the filter and at "Load more".
 */
function VendorBills({ vendorId }: { vendorId: string }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const status = statusOf(searchParams.get("status"));

  const bills = useInfiniteQuery({
    // The filter is part of the key, so changing it fetches afresh.
    queryKey: ["vendor-bills", vendorId, status ?? "all"],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<BillPage> => {
      const { data, response } = await api.GET(
        "/api/vendors/{vendor_id}/bills",
        {
          params: {
            path: { vendor_id: vendorId },
            query: { status, limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (!data) {
        throw new Error(`GET vendor bills answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  return (
    <>
      <div className="filters">
        <label>
          Status
          <select
            value={status ?? ""}
            onChange={(event) => {
              const chosen = event.target.value;
              // The year and the day of the address are kept.
              setSearchParams((before) => {
                const next = new URLSearchParams(before);
                if (chosen === "") {
                  next.delete("status");
                } else {
                  next.set("status", chosen);
                }
                return next;
              });
            }}
          >
            <option value="">All</option>
            {STATUSES.map((option) => (
              <option key={option} value={option}>
                {BILL[option].text}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="table-card">
        <h2 className="vendor-heading" id="vendor-bills-heading">
          Bills
        </h2>
        {content()}
      </div>
      {bills.hasNextPage && !bills.isError && (
        <button
          type="button"
          className="load-more"
          disabled={bills.isFetchingNextPage}
          onClick={() => bills.fetchNextPage()}
        >
          Load more
        </button>
      )}
    </>
  );

  function content() {
    if (bills.isPending) {
      return <p className="status">Loading bills…</p>;
    }
    if (bills.isError) {
      return (
        <p className="error" role="alert">
          Could not load the bills.{" "}
          <button type="button" onClick={() => bills.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = bills.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">No bills to show.</p>;
    }
    return (
      <table className="vendor-bills" aria-labelledby="vendor-bills-heading">
        <thead>
          <tr>
            <th scope="col">Invoice date</th>
            <th scope="col">Association</th>
            <th scope="col">Invoice number</th>
            <th scope="col">Description</th>
            <th scope="col">Fund</th>
            <th scope="col" className="number">
              Amount
            </th>
            <th scope="col">Status</th>
            <th scope="col">Approved</th>
            <th scope="col">Paid</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((bill) => (
            <tr key={bill.id}>
              <td>{dayInWords(bill.invoice_date)}</td>
              <td>{bill.association.name}</td>
              <td>{bill.invoice_number}</td>
              <td>{bill.description}</td>
              <td>{FUND_TEXT[bill.fund]}</td>
              <td className="number">{formatCents(bill.amount_cents)}</td>
              <td>
                <span className={pillClass(BILL[bill.status])}>
                  {BILL[bill.status].text}
                </span>
              </td>
              {/* A bill with no approval or no payment has an empty cell. */}
              <td>{dayInWords(bill.approved_on ?? "")}</td>
              <td>{dayInWords(bill.paid_date ?? "")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
}

export function Vendor() {
  const { vendorId = "" } = useParams();
  const [searchParams] = useSearchParams();
  // The day the address names, and the day the vendor is asked with: that
  // one, or the reader's own.
  const onInAddress = onOf(searchParams);
  const on = dayAsked(searchParams);
  // Who is signed in, as the app's one session holds it. It is read and
  // never asked for: the app fills it before any page is drawn, and a page
  // drawn without it offers no button.
  const user =
    useQueryClient().getQueryData<StaffUser | null>(SESSION_KEY) ?? null;

  const vendor = useQuery({
    // The day is part of the key, so another day fetches afresh.
    queryKey: ["vendor", vendorId, on],
    queryFn: async (): Promise<VendorDetail | null> => {
      const { data, response } = await api.GET("/api/vendors/{vendor_id}", {
        params: { path: { vendor_id: vendorId }, query: { on } },
      });
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: no vendor of the company has that id, or the
        // address holds no id at all.
        return null;
      }
      throw new Error(`GET vendor answered ${response.status}`);
    },
  });

  // The link back to the list carries the day the address names.
  const links = (
    <p className="page-links">
      <Link
        to={onInAddress === null ? "/vendors" : `/vendors?on=${onInAddress}`}
      >
        Vendors
      </Link>
    </p>
  );

  /** The page while there is no vendor to show: its heading, its link,
   * and what is the matter. */
  function without(status: ReactNode) {
    return (
      <section>
        <h1>Vendor</h1>
        {links}
        {status}
      </section>
    );
  }

  if (vendor.isPending) {
    return without(<p className="status">Loading vendor…</p>);
  }
  if (vendor.isError) {
    return without(
      <p className="error" role="alert">
        Could not load the vendor.{" "}
        <button type="button" onClick={() => vendor.refetch()}>
          Try again
        </button>
      </p>,
    );
  }
  const data = vendor.data;
  if (data === null) {
    return without(<p className="status">This vendor was not found.</p>);
  }
  // The trade, then the email and the phone where the vendor has them.
  const line = [tradeText(data.trade), data.email, data.phone]
    .filter((part) => part !== null && part !== "")
    .join(" · ");
  return (
    <section>
      {/* Text, as the server sent it: never set as HTML. */}
      <h1>{data.name}</h1>
      {links}
      <p className="vendor-line">{line}</p>
      {standing(data)}
      <Figures totals={data.totals} />
      <TaxForms
        rows={data.tax_forms}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
      />
      <Insurance
        rows={data.insurance}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
      />
      <Licenses
        rows={data.licenses}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
      />
      <PaymentsByYear
        years={data.by_year}
        taxForm={data.tax_forms.find((row) => row.state === "on_file")}
      />
      {data.totals.bill_count === 0 ? (
        <p className="status">No bills yet.</p>
      ) : (
        <>
          <ByAssociation rows={data.by_association} />
          <ByMonth rows={data.by_month} />
          <VendorBills vendorId={data.id} />
        </>
      )}
    </section>
  );

  /** What a card of records records with. */
  function recording(id: string): Recording {
    return { vendorId: id, user, onRead: () => vendor.refetch() };
  }

  /** The number of days that count as soon, as the answer gives it with
   * its standing. A row has a state only where the answer has a standing,
   * so the number is never written by the page. */
  function soonDays(detail: VendorDetail): number {
    return detail.standing?.soon_days ?? 0;
  }

  /**
   * The vendor's standing, where its state stands: the grey pill for a
   * vendor that is not active; then, where the answer holds a standing, an
   * amber pill with its words, or plain words for good standing; and under
   * them a quiet line with the day the standing is of, which is the
   * answer's own.
   */
  function standing(detail: VendorDetail) {
    const mark = standingState(detail.standing);
    if (detail.is_active && detail.standing === null) {
      return null;
    }
    return (
      <>
        <p className="vendor-status">
          {!detail.is_active && (
            <span className={pillClass(VENDOR.inactive)}>
              {VENDOR.inactive.text}
            </span>
          )}
          {detail.standing !== null &&
            (mark !== null ? (
              <span className={pillClass(mark)}>{mark.text}</span>
            ) : (
              <span className="standing-good">{IN_GOOD_STANDING}</span>
            ))}
        </p>
        {detail.standing !== null && (
          <p className="vendor-standing-day">
            Standing as of {dayInWords(detail.standing.on)}
          </p>
        )}
      </>
    );
  }
}
