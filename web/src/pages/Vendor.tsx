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
//
// Since docs/specs/v3-insurance-required.md a certificate is recorded with
// what stands on it, both kinds of cover in one call, and the card says
// under a certificate what of it is short of what the company requires. A
// cover that has not begun is not recorded: that is told by the reader's own
// day, `today()`, and never by the day of the address.
//
// Since docs/specs/m3-5-a-vendors-own-view.md the page also holds the card
// "Portal access": the state of the vendor's login to the vendor's portal
// and, for an admin and a manager, the buttons that invite the vendor,
// make a sign-up link and turn the access off and on, as a row of the
// Owners page holds them for an owner. The card asks for itself, when it
// is drawn and after a press. The product sends nothing: a person hands
// the link over.
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  type FormEvent,
  Fragment,
  type ReactNode,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { centsOf } from "../amounts";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords, monthInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents, requiredMoney } from "../money";
import { SESSION_KEY } from "../session";
import {
  BILL,
  IN_GOOD_STANDING,
  OWNER_ACCESS,
  pillClass,
  recordState,
  type State,
  standingState,
  UNPAID,
  VENDOR,
  VENDOR_RECORD_WORDS,
  VENDOR_STANDING,
} from "../states";
import { dayAsked, today } from "../today";
import { signInAddress as vendorSignInAddress } from "../vendor-portal/company";
import { AmountField, amountProblem } from "./InsuranceRequired";
import { amountText, utcDay } from "./packetText";
import { FIRST_DAY, LAST_DAY, onOf, tradeText } from "./Vendors";

type VendorDetail = components["schemas"]["VendorDetailOut"];
type Access = components["schemas"]["VendorPortalAccessOut"];
type TaxForm = components["schemas"]["VendorTaxFormOut"];
type Certificate = components["schemas"]["VendorInsuranceOut"];
type License = components["schemas"]["VendorLicenseOut"];
type Year = components["schemas"]["VendorYearOut"];
type TaxFormPayload = components["schemas"]["RecordVendorTaxFormPayload"];
type CertificatePayload =
  components["schemas"]["Command_record_insurance_certificate_Body"]["payload"];
type Kind = Certificate["kind"];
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
const COVER_TEXT: Record<Kind, string> = {
  general_liability: "General liability",
  workers_compensation: "Workers' compensation",
};
const COVERS = Object.keys(COVER_TEXT) as Kind[];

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
  payload: CertificatePayload,
): Promise<Sent> {
  try {
    const { data, response } = await api.POST(
      "/api/commands/record_insurance_certificate",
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
  /** A class of the card's own, for what is drawn otherwise in it alone. */
  own?: string;
  recording: Recording;
  /** Sends the command under a key. */
  post: (key: string, payload: Payload) => Promise<Sent>;
  /** The payload the form holds; null while a required field is empty. */
  payload: () => Payload | null;
  /** Whether the form's own button is off, where the form says why. */
  held?: boolean;
  /** Told of each press of the form's own button, before anything is sent. */
  onTry?: () => void;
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
  own,
  recording,
  post,
  payload,
  held: off = false,
  onTry,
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
    onTry?.();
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
    <div
      className={
        own === undefined
          ? "table-card vendor-record"
          : `table-card vendor-record ${own}`
      }
    >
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
            <button type="submit" className="primary" disabled={busy || off}>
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

/** What a person types of one kind of cover. */
type CoverFields = {
  ticked: boolean;
  carrier: string;
  policyNumber: string;
  beginsOn: string;
  expiresOn: string;
  each: string;
  total: string;
};

const NO_COVER: CoverFields = {
  ticked: false,
  carrier: "",
  policyNumber: "",
  beginsOn: "",
  expiresOn: "",
  each: "",
  total: "",
};

/** The most names of others insured a certificate is recorded with: the
 * server's limit. */
const MAX_ALSO_INSURED = 10;

const LAST_BEFORE_FIRST = "The last day is before the first day.";
const NOTHING_TICKED = "Tick at least one kind of cover.";
const TOO_MANY_NAMES = `At most ${MAX_ALSO_INSURED} names, one a line.`;
const NAME_TOO_LONG = `A name has at most ${MAX_NAME_LENGTH} characters.`;
const TOTAL_BELOW =
  "The total is less than the amount for each occurrence. Is that what it says?";

/** The names typed one a line, without the empty lines. */
function namesOf(text: string): string[] {
  return text
    .split("\n")
    .map((name) => name.trim())
    .filter((name) => name !== "");
}

/** What is wrong with the names of others insured; null for none. */
function namesProblem(names: string[]): string | null {
  if (names.length > MAX_ALSO_INSURED) {
    return TOO_MANY_NAMES;
  }
  return names.some((name) => name.length > MAX_NAME_LENGTH)
    ? NAME_TOO_LONG
    : null;
}

/** Whether a cover begins after today. The day is the reader's own, and
 * never the one an address names: the certificate recorded last is the one
 * that counts, whatever day the page is read for. */
function notBegun(cover: CoverFields): boolean {
  return cover.beginsOn !== "" && cover.beginsOn > today();
}

/** Whether the last day stands before the first. */
function endsBeforeItBegins(cover: CoverFields): boolean {
  return (
    cover.beginsOn !== "" &&
    cover.expiresOn !== "" &&
    cover.expiresOn < cover.beginsOn
  );
}

/** One kind of cover on the form: the box to tick and, once it is ticked,
 * its fields. Workers' compensation has no amounts. */
function CoverPart({
  kind,
  cover,
  onChange,
  tried,
}: {
  kind: Kind;
  cover: CoverFields;
  onChange: (changed: Partial<CoverFields>) => void;
  tried: boolean;
}) {
  const id = useId();
  const each = centsOf(cover.each);
  const total = centsOf(cover.total);
  const disordered = endsBeforeItBegins(cover);
  return (
    <fieldset className="insurance-cover" aria-label={COVER_TEXT[kind]}>
      <label className="insurance-tick">
        <input
          type="checkbox"
          checked={cover.ticked}
          onChange={(event) => onChange({ ticked: event.target.checked })}
        />
        {COVER_TEXT[kind]}
      </label>
      {cover.ticked && (
        <>
          <div className="record-fields">
            <label>
              Carrier
              <input
                className="vendor-field"
                type="text"
                required
                maxLength={MAX_NAME_LENGTH}
                value={cover.carrier}
                onChange={(event) => onChange({ carrier: event.target.value })}
              />
            </label>
            <label>
              Policy number
              <input
                className="vendor-field"
                type="text"
                required
                maxLength={MAX_NUMBER_LENGTH}
                value={cover.policyNumber}
                onChange={(event) =>
                  onChange({ policyNumber: event.target.value })
                }
              />
            </label>
            <label>
              First day
              <input
                className="vendor-field"
                type="date"
                required
                min={FIRST_DAY}
                max={LAST_DAY}
                value={cover.beginsOn}
                onChange={(event) => onChange({ beginsOn: event.target.value })}
              />
            </label>
            <div className="insurance-field">
              <label>
                Last day
                <input
                  className="vendor-field"
                  type="date"
                  required
                  min={FIRST_DAY}
                  max={LAST_DAY}
                  value={cover.expiresOn}
                  aria-invalid={disordered}
                  aria-describedby={disordered ? id : undefined}
                  onChange={(event) =>
                    onChange({ expiresOn: event.target.value })
                  }
                />
              </label>
              {disordered && (
                <p className="insurance-problem" id={id}>
                  {LAST_BEFORE_FIRST}
                </p>
              )}
            </div>
            {kind === "general_liability" && (
              <>
                <AmountField
                  label="Amount for each occurrence (optional)"
                  value={cover.each}
                  onChange={(value) => onChange({ each: value })}
                  tried={tried}
                />
                <AmountField
                  label="Amount in total (optional)"
                  value={cover.total}
                  onChange={(value) => onChange({ total: value })}
                  tried={tried}
                />
              </>
            )}
          </div>
          {/* It is recorded as it is, since it is what the paper says. */}
          {kind === "general_liability" &&
            each !== null &&
            total !== null &&
            total < each && <p className="insurance-note">{TOTAL_BELOW}</p>}
          {notBegun(cover) && (
            <p className="insurance-problem" role="status">
              {`This cover begins on ${dayInWords(cover.beginsOn)}. Record it on or after that day: the certificate recorded last is the one that counts.`}
            </p>
          )}
        </>
      )}
    </fieldset>
  );
}

/** A sentence that ends in a name, with one dot at its end: a name may
 * bring its own, as "Bright Roofs Inc." does. */
function endingIn(sentence: string): string {
  return sentence.endsWith(".") ? sentence : `${sentence}.`;
}

/** What stands under the row of a certificate that stands, each line only
 * where it applies and in the spec's order. A certificate that a newer one
 * replaced has none. */
function linesUnder(
  row: Certificate,
  vendorName: string,
  requirement: VendorDetail["requirement"],
): { about: string; text: string }[] {
  if (row.state === "replaced") {
    return [];
  }
  const lines: { about: string; text: string }[] = [];
  if (row.kind === "general_liability" && requirement !== null) {
    const amounts = [
      {
        about: "for each occurrence",
        recorded: row.each_occurrence_cents,
        least: requirement.least_each_cents,
      },
      {
        about: "in total",
        recorded: row.total_cents,
        least: requirement.least_total_cents,
      },
    ];
    for (const { about, recorded, least } of amounts) {
      if (recorded !== null && least !== null && recorded < least) {
        lines.push({
          about: `below ${about}`,
          text: `${requiredMoney(recorded)} ${about}. ${requiredMoney(least)} is required.`,
        });
      }
    }
    for (const { about, recorded, least } of amounts) {
      if (recorded === null && least !== null) {
        lines.push({
          about: `missing ${about}`,
          text: `The amount ${about} is not recorded. ${requiredMoney(least)} is required.`,
        });
      }
    }
  }
  if (row.name_differs && row.insured_name !== null) {
    lines.push({
      about: "name",
      text: `${endingIn(`The certificate names ${row.insured_name}`)} ${endingIn(`This vendor is ${vendorName}`)}`,
    });
  }
  if (row.also_insured.length > 0) {
    lines.push({
      about: "also insured",
      text: endingIn(`Also insured: ${row.also_insured.join(", ")}`),
    });
  }
  return lines;
}

function Insurance({
  rows,
  recording,
  soonDays,
  vendorName,
  requirement,
}: {
  rows: Certificate[];
  vendorName: string;
  requirement: VendorDetail["requirement"];
} & RecordsProps) {
  const [insuredName, setInsuredName] = useState("");
  const [alsoInsured, setAlsoInsured] = useState("");
  const [covers, setCovers] = useState<Record<Kind, CoverFields>>({
    general_liability: NO_COVER,
    workers_compensation: NO_COVER,
  });
  const [tried, setTried] = useState(false);
  const namesId = useId();

  const names = namesOf(alsoInsured);
  const wrongNames = namesProblem(names);
  const ticked = COVERS.filter((kind) => covers[kind].ticked);

  function payload(): CertificatePayload | null {
    if (
      insuredName.trim() === "" ||
      wrongNames !== null ||
      ticked.length === 0 ||
      ticked.some((kind) => {
        const cover = covers[kind];
        return (
          cover.carrier.trim() === "" ||
          cover.policyNumber.trim() === "" ||
          cover.beginsOn === "" ||
          cover.expiresOn === "" ||
          endsBeforeItBegins(cover) ||
          notBegun(cover) ||
          (kind === "general_liability" &&
            (amountProblem(cover.each) !== null ||
              amountProblem(cover.total) !== null))
        );
      })
    ) {
      return null;
    }
    return {
      vendor_id: recording.vendorId,
      insured_name: insuredName.trim(),
      also_insured: names,
      covers: ticked.map((kind) => {
        const cover = covers[kind];
        const amounts = kind === "general_liability";
        return {
          kind,
          carrier: cover.carrier.trim(),
          policy_number: cover.policyNumber.trim(),
          begins_on: cover.beginsOn,
          expires_on: cover.expiresOn,
          each_occurrence_cents: amounts ? centsOf(cover.each) : null,
          total_cents: amounts ? centsOf(cover.total) : null,
        };
      }),
    };
  }

  const has = (kind: Kind) => rows.some((row) => row.kind === kind);
  const oneRequired = requirement?.certificate_required === true;

  return (
    <RecordCard
      heading="Insurance"
      headingId="vendor-insurance-heading"
      openWords="Record a certificate"
      submitWords="Record certificate"
      recordedWords="Certificate recorded."
      command="record_insurance_certificate"
      own="insurance-card"
      recording={recording}
      post={postInsurance}
      payload={payload}
      held={ticked.some((kind) => notBegun(covers[kind]))}
      onTry={() => setTried(true)}
      onClose={() => {
        setInsuredName("");
        setAlsoInsured("");
        setCovers({
          general_liability: NO_COVER,
          workers_compensation: NO_COVER,
        });
        setTried(false);
      }}
      fields={
        <>
          <label className="insurance-names">
            Insured name
            <input
              className="vendor-field"
              type="text"
              required
              maxLength={MAX_NAME_LENGTH}
              value={insuredName}
              onChange={(event) => setInsuredName(event.target.value)}
            />
          </label>
          <div className="insurance-field insurance-names">
            <label>
              Others insured, one a line (optional)
              <textarea
                rows={3}
                value={alsoInsured}
                aria-invalid={wrongNames !== null}
                aria-describedby={wrongNames === null ? undefined : namesId}
                onChange={(event) => setAlsoInsured(event.target.value)}
              />
            </label>
            {wrongNames !== null && (
              <p className="insurance-problem" id={namesId}>
                {wrongNames}
              </p>
            )}
          </div>
          {COVERS.map((kind) => (
            <CoverPart
              key={kind}
              kind={kind}
              cover={covers[kind]}
              tried={tried}
              onChange={(changed) =>
                setCovers((before) => ({
                  ...before,
                  [kind]: { ...before[kind], ...changed },
                }))
              }
            />
          ))}
          {tried && ticked.length === 0 && (
            <p className="insurance-problem" role="alert">
              {NOTHING_TICKED}
            </p>
          )}
        </>
      }
    >
      {rows.length > 0 && (
        <table
          className="vendor-insurance"
          aria-labelledby="vendor-insurance-heading"
        >
          <thead>
            <tr>
              <th scope="col">Cover</th>
              <th scope="col">Carrier</th>
              <th scope="col">Policy number</th>
              <th scope="col">Begins</th>
              <th scope="col">Expires</th>
              <th scope="col" className="number">
                Each occurrence
              </th>
              <th scope="col" className="number">
                In total
              </th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const lines = linesUnder(row, vendorName, requirement);
              return (
                <Fragment key={row.id}>
                  <tr
                    className={lines.length > 0 ? "insurance-over" : undefined}
                  >
                    <td>{COVER_TEXT[row.kind]}</td>
                    {/* Text, as the server sent it: never set as HTML. */}
                    <td>{row.carrier}</td>
                    <td>{row.policy_number}</td>
                    {/* A certificate recorded before its first day and its
                        amounts were asked for has empty cells. */}
                    <td>{dayInWords(row.begins_on ?? "")}</td>
                    <td>{dayInWords(row.expires_on)}</td>
                    <td className="number">
                      {formatCents(row.each_occurrence_cents ?? 0)}
                    </td>
                    <td className="number">
                      {formatCents(row.total_cents ?? 0)}
                    </td>
                    <StateCell state={row.state} soonDays={soonDays} />
                  </tr>
                  {lines.length > 0 && (
                    <tr className="insurance-lines">
                      <td colSpan={8}>
                        {/* A name is text, as the server sent it. */}
                        {lines.map((line) => (
                          <p key={line.about}>{line.text}</p>
                        ))}
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      )}
      {rows.length === 0 && !oneRequired && (
        <p className="status">No certificate on file.</p>
      )}
      {oneRequired && !has("general_liability") && (
        <p className="insurance-missing">
          No general liability certificate is on file. One is required.
        </p>
      )}
      {(rows.length > 0 || oneRequired) && !has("workers_compensation") && (
        <p className="insurance-absent">
          No workers' compensation certificate is on file.
        </p>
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

// --- Portal access (docs/specs/m3-5-a-vendors-own-view.md) -----------------

// The roles the server lets invite a vendor, take a link and change a
// vendor's access. The server decides; this only chooses who is offered a
// button.
const MAY_INVITE: readonly Role[] = ["admin", "manager"];

const ACCESS_CHANGED = "This has changed. The card has been refreshed.";
const NO_EMAIL = "This vendor has no email on file.";

// What a 409 says, by the command's error code.
const ACCESS_REFUSALS: Record<string, string> = {
  no_email: NO_EMAIL,
  login_disabled: "This login is disabled. Enable it first.",
  email_in_use: "Another login already uses this email.",
  no_access: ACCESS_CHANGED,
};

/** How a request of the card ended. */
type Answer<Result> =
  | { kind: "done"; result: Result }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed, so the result is not known.
  | { kind: "unknown" };

function accessRefusalText(
  status: number,
  errorCode: string | undefined,
): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  // A code the table does not hold, a name every object has among them,
  // says only that it could not be saved.
  if (
    status === 409 &&
    errorCode !== undefined &&
    Object.hasOwn(ACCESS_REFUSALS, errorCode)
  ) {
    return ACCESS_REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

/** The day a link expires, in words: the UTC day of the time the server
 * sends. The card shows no time of day. */
function expiryDay(time: string): string {
  return dayInWords(utcDay(time));
}

/** When the invite of a vendor that is invited expires; null for a vendor
 * in any other state. An invited vendor reads as a sentence that begins
 * "Invited", which is no state of the table and has no pill. */
function invitedUntil(access: Access): string | null {
  return access.portal === "invited" && access.invite
    ? access.invite.expires_at
    : null;
}

/** The state of a vendor's access that is not such a sentence, as the one
 * table has it for an owner's. */
function accessState(access: Access): State {
  if (access.portal === "active") {
    return OWNER_ACCESS.active;
  }
  if (access.portal === "disabled") {
    return OWNER_ACCESS.disabled;
  }
  return OWNER_ACCESS.none;
}

async function postVendorInvite(
  key: string,
  vendorId: string,
): Promise<Answer<{ inviteId: string; expiresAt: string }>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/invite_vendor",
      { body: { idempotency_key: key, payload: { vendor_id: vendorId } } },
    );
    return data
      ? {
          kind: "done",
          result: {
            inviteId: data.result.invite_id,
            expiresAt: data.result.expires_at,
          },
        }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postVendorAccess(
  key: string,
  vendorId: string,
  active: boolean,
): Promise<Answer<null>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/set_vendor_portal_access",
      {
        body: {
          idempotency_key: key,
          payload: { vendor_id: vendorId, active },
        },
      },
    );
    return data
      ? { kind: "done", result: null }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

/** Take the link of an invite. The answer is the link's path. */
async function takeVendorLink(inviteId: string): Promise<Answer<string>> {
  try {
    const { data, response } = await api.POST(
      "/api/vendor-invites/{invite_id}/link",
      { params: { path: { invite_id: inviteId } } },
    );
    return data
      ? { kind: "done", result: data.path }
      : { kind: "refused", status: response.status, errorCode: undefined };
  } catch {
    return { kind: "unknown" };
  }
}

// How many readings of a vendor's access the cards have asked for, for as
// long as the document is open. A reading and a link each keep the number
// that stood when they were asked for or made, so that the card can tell a
// reading asked after a link was made from one asked before it. It lives
// outside the component, as the memory of `keyFor` does, so that a reading
// kept from an earlier visit of the page is never taken for a later one.
let readingsAsked = 0;

/** One reading of a vendor's access, and which reading it was. */
type AccessReading = { access: Access; asked: number };

/** A link a staff member has just taken, to hand to the vendor. */
type ShownLink = {
  address: string;
  expiresOn: string;
  /** The invite the link is of. */
  inviteId: string;
  /** When the vendor's access had last been changed, as the link was made. */
  accessChangedAt: string | null;
  /** How many readings had been asked for when the link was made. */
  asked: number;
};

/**
 * A vendor's access to the vendor's portal: what a row of the Owners page
 * holds for an owner, as a card. Under its heading stand its lines, then
 * the state, and for an admin and a manager the buttons, a link that was
 * made and what a press answered. It asks for itself: when it is drawn,
 * and again after each press that was answered.
 */
function PortalAccess({
  vendorId,
  email,
  user,
}: {
  vendorId: string;
  /** The address on the vendor's record, or null. */
  email: string | null;
  /** Who is signed in; null when the page does not know. */
  user: StaffUser | null;
}) {
  const reading = useQuery({
    queryKey: ["vendor-portal-access", vendorId],
    queryFn: async (): Promise<AccessReading> => {
      readingsAsked += 1;
      const asked = readingsAsked;
      const { data, response } = await api.GET(
        "/api/vendors/{vendor_id}/portal",
        { params: { path: { vendor_id: vendorId } } },
      );
      if (!data) {
        throw new Error(`GET vendor portal answered ${response.status}`);
      }
      return { access: data, asked };
    },
  });
  // Kept in the card for as long as the page is open: reading the card
  // again does not by itself take a shown link away. Another link made
  // here replaces it.
  const [made, setLink] = useState<ShownLink | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const mayAct = user !== null && MAY_INVITE.includes(user.role);
  // The server takes a vendor with no address, or with an empty one, to
  // have no email, and refuses its invite.
  const hasEmail = email !== null && email.trim() !== "";

  /** Reads the card again. */
  const onRefresh = () => reading.refetch();

  /**
   * The link that is still shown. It goes away when the vendor's access is
   * changed, from this card or by somebody else: a change of access spends
   * every link made before it. And it goes away when a reading asked after
   * the link was made holds no usable invite or another than the link's:
   * the link was used, a newer invite took its place, or the vendor's
   * address was changed, and it opens nothing any more.
   */
  function shownLink(held: AccessReading): ShownLink | null {
    if (
      made === null ||
      made.accessChangedAt !== held.access.access_changed_at
    ) {
      return null;
    }
    if (held.asked > made.asked && held.access.invite?.id !== made.inviteId) {
      return null;
    }
    return made;
  }

  /**
   * The key of a call for this card belongs to the card as it is now: the
   * vendor, its newest invite, the state of its access and when it last
   * changed. So a retry of a call whose answer was lost reuses its key,
   * and the same button pressed after any of those has changed, such as a
   * second link once the first was used, sends a new one.
   */
  function keyOf(access: Access, command: string, payload: unknown): string {
    const rowId = [
      vendorId,
      access.last_invite_id ?? "none",
      access.portal,
      access.access_changed_at ?? "none",
    ].join(":");
    return keyFor({ userId: user?.id ?? "", command, rowId }, payload);
  }

  /** Says why a press was refused, and reads the card again. */
  async function refuse(status: number, errorCode: string | undefined) {
    setMessage(accessRefusalText(status, errorCode));
    await onRefresh();
  }

  /** Invite the vendor, then take the invite's link and show it. */
  async function makeLink(access: Access) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload = { vendor_id: vendorId };
    const invited = await postVendorInvite(
      keyOf(access, "invite_vendor", payload),
      vendorId,
    );
    if (invited.kind === "unknown") {
      // Nothing is read again: the card stays as it is, so that the same
      // button sends the same key, and the server answers with what it
      // stored if the invite had in fact been made.
      setMessage(NOT_SAVED);
    } else if (invited.kind === "refused") {
      await refuse(invited.status, invited.errorCode);
    } else {
      // A link shown before is spent now: the new invite took its place.
      setLink(null);
      const taken = await takeVendorLink(invited.result.inviteId);
      if (taken.kind === "done") {
        setLink({
          address: `${window.location.origin}${taken.result}`,
          expiresOn: expiryDay(invited.result.expiresAt),
          inviteId: invited.result.inviteId,
          // An invite does not change it: this is what the card holds now.
          accessChangedAt: access.access_changed_at,
          asked: readingsAsked,
        });
      } else if (taken.kind === "refused" && taken.status === 404) {
        setMessage(ACCESS_CHANGED);
      } else if (taken.kind === "refused" && taken.status === 403) {
        setMessage(NOT_ALLOWED);
      } else {
        setMessage(NOT_SAVED);
      }
      // The command was carried out, whatever became of the link.
      await onRefresh();
    }
    setBusy(false);
  }

  async function setAccess(access: Access, active: boolean) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload = { vendor_id: vendorId, active };
    const answer = await postVendorAccess(
      keyOf(access, "set_vendor_portal_access", payload),
      vendorId,
      active,
    );
    if (answer.kind === "unknown") {
      // Nothing is read again, as after an invite with no answer.
      setMessage(NOT_SAVED);
    } else if (answer.kind === "refused") {
      await refuse(answer.status, answer.errorCode);
    } else {
      await onRefresh();
    }
    setBusy(false);
  }

  /** To the clipboard where the browser has one; otherwise the field's
   * text is selected, for the person to copy by hand. */
  async function copy(address: string) {
    try {
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(address);
        return;
      }
    } catch {
      // Refused by the browser: fall through to selecting the text.
    }
    field.current?.select();
  }

  const held = reading.data;
  const fieldId = `vendor-sign-up-link-${vendorId}`;
  return (
    <div className="vendor-access">
      <h2 className="vendor-heading" id="vendor-access-heading">
        Portal access
      </h2>
      <p className="access-line">
        The product sends nothing. Copy the link and send it to the vendor
        yourself.
      </p>
      {/* Where the page holds no session it holds no company, and the
          address is not drawn. */}
      {user !== null && (
        <p className="access-line">
          Vendors sign in at <span>{vendorSignInAddress(user.company.id)}</span>
        </p>
      )}
      {/* Text, as the server sent it: never set as HTML. */}
      {held !== undefined &&
        held.access.portal === "active" &&
        held.access.login_email !== null && (
          <p className="access-line">
            Signs in as <span>{held.access.login_email}</span>.
          </p>
        )}
      {content()}
    </div>
  );

  /** What stands when the reading failed, with a way to ask again. */
  function failure() {
    return (
      <p className="error" role="alert">
        Could not load the portal access.{" "}
        <button type="button" onClick={() => reading.refetch()}>
          Try again
        </button>
      </p>
    );
  }

  function content() {
    // A failed first reading has nothing to show. A failed later one keeps
    // what the card held, with any link shown in it, and says so above it.
    if (held === undefined) {
      return reading.isError ? (
        failure()
      ) : (
        <p className="status">Loading portal access…</p>
      );
    }
    const { access } = held;
    const until = invitedUntil(access);
    const state = accessState(access);
    const link = shownLink(held);
    return (
      <>
        {reading.isError && failure()}
        <p className="access-state">
          {until !== null ? (
            `Invited, link expires ${expiryDay(until)}`
          ) : (
            <span className={pillClass(state)}>{state.text}</span>
          )}
        </p>
        {!hasEmail && <p className="access-line">{NO_EMAIL}</p>}
        {buttons(access)}
        {link !== null && (
          <div className="sign-up-link">
            <label htmlFor={fieldId}>Sign-up link</label>
            <input
              id={fieldId}
              ref={field}
              type="text"
              readOnly
              value={link.address}
            />
            <button type="button" onClick={() => copy(link.address)}>
              Copy
            </button>
            <p>
              Give this link to the vendor. It works once and expires on{" "}
              {link.expiresOn}.
            </p>
          </div>
        )}
        {message !== null && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
      </>
    );
  }

  /** The buttons of a state, each where the Owners page offers it. A
   * vendor with no email is offered no invite: the button that makes a
   * link is left out, and the two that turn the access off and on stay. */
  function buttons(access: Access) {
    if (!mayAct) {
      return null;
    }
    const linkName = !hasEmail
      ? null
      : access.portal === "none"
        ? "Invite"
        : access.portal === "invited"
          ? "New link"
          : access.portal === "active"
            ? "Reset link"
            : null;
    const disable = access.portal === "invited" || access.portal === "active";
    const enable = access.portal === "disabled";
    if (linkName === null && !disable && !enable) {
      return null;
    }
    return (
      <div className="row-actions">
        {linkName !== null && (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={() => makeLink(access)}
          >
            {linkName}
          </button>
        )}
        {disable && (
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => setAccess(access, false)}
          >
            Disable
          </button>
        )}
        {enable && (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={() => setAccess(access, true)}
          >
            Enable
          </button>
        )}
      </div>
    );
  }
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
    // The day is part of the key, so another day fetches afresh. While it
    // does, what was read of the same vendor stands, so that a form that is
    // open when the reader's day turns keeps what was typed in it.
    queryKey: ["vendor", vendorId, on],
    placeholderData: (before, query) =>
      query?.queryKey[1] === vendorId ? before : undefined,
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
  // The last vendor read at this address. The reading of another day holds
  // nothing of its own where it fails, and what stood before then stays.
  const [last, setLast] = useState<{ id: string; data: VendorDetail } | null>(
    null,
  );
  if (vendor.data && !vendor.isPlaceholderData && last?.data !== vendor.data) {
    setLast({ id: vendorId, data: vendor.data });
  }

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
  const failure = vendor.isError ? (
    <p className="error" role="alert">
      Could not load the vendor.{" "}
      <button type="button" onClick={() => vendor.refetch()}>
        Try again
      </button>
    </p>
  ) : null;
  const data =
    vendor.data === undefined && last?.id === vendorId
      ? last.data
      : vendor.data;
  // A failed first reading has nothing to show. A failed later one says so
  // above what the page held: a form that is open keeps what was typed.
  if (data === undefined) {
    return without(failure);
  }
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
      {failure}
      <p className="vendor-line">{line}</p>
      {standing(data)}
      <Figures totals={data.totals} />
      <TaxForms
        rows={data.tax_forms}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
      />
      <Insurance
        key={`insurance-${data.id}`}
        rows={data.insurance}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
        vendorName={data.name}
        requirement={data.requirement}
      />
      <Licenses
        rows={data.licenses}
        recording={recording(data.id)}
        soonDays={soonDays(data)}
      />
      {/* One card for one vendor: what it holds of a link is not carried
          to another vendor's page. */}
      <PortalAccess
        key={data.id}
        vendorId={data.id}
        email={data.email}
        user={user}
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
