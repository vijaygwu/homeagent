// The check of a bill the Invoice agent read
// (docs/specs/a1-agent-track-record.md): the parts the inbox's page draws
// for it. One bill in five is picked for a check. For those the page shows
// nothing of what the agent wrote: a person reads the email and enters the
// bill, the two are put side by side beside the email's own text, and where
// they differ a person says which is right. The page says that such a bill
// was picked, and not how: the demo's were picked by hand.
//
// Nothing here fills a field, offers a choice or says a word that would give
// the agent's answer away before the check. The form starts empty, and what
// it offers is what the company has: its active vendors, its associations
// and their expense accounts. The table of the two answers is drawn from the
// email's reading, which holds the agent's answer only once a person has
// entered one.
//
// A ruling cannot be taken back by the person who made it, so it is
// confirmed before it is sent. It goes out under the key the email's reading
// gives, `ruling_key`, and is never sent twice. Where the agent's answer is wrong
// the page then rejects the proposal, and `InvoiceInbox.tsx` opens the form
// that records the bill, filled with what the person entered.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  type FormEvent,
  type RefObject,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import { centsOf } from "../amounts";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor, randomKey } from "../idempotency";
import { formatCents } from "../money";
import { WAITING_KEY } from "../shell/waiting";
import { CHECK_FIELD, type CheckField } from "../states";
import { amountInWords } from "../things";
import { Time } from "../times";
import { today } from "../today";
import { AMOUNT_NOT_READ, NOT_ALLOWED, NOT_SAVED } from "./billRefusals";
import {
  type Answer,
  accountLine,
  answerOf,
  type EmailDetail,
  type StartValues,
  UNKNOWN,
  UNKNOWN_NOT_FETCHED,
  useAlive,
} from "./InvoiceInboxNextStep";

type Schemas = components["schemas"];
type Check = Schemas["InvoiceCheckOut"];
type Ruling = Schemas["InvoiceRulingOut"];
type Proposal = Schemas["InvoiceProposalOut"];
type Options = Schemas["BillOptionsOut"];
type CheckPayload = Schemas["CheckInvoiceCodingPayload"];
type SettlePayload = Schemas["SettleInvoiceCheckPayload"];
type MistakePayload = Schemas["ReportInvoiceMistakePayload"];
type RejectPayload = Schemas["RejectProposalPayload"];
export type Verdict = SettlePayload["verdict"];

const NO_SUCH_VENDOR =
  "No active vendor has this name. Choose one from the list.";
const NOTHING_REPORTED = "Choose what is wrong, or write it.";
const RULED_MEANWHILE = "Someone ruled on this meanwhile.";
/** What was sent is stored, and what the page shows is from before it. */
const SAVED_NOT_FETCHED = "Saved. The email could not be fetched again.";
/** What the rejection says that follows "The agent's answer is wrong". */
const FOUND_WRONG = "The check found it wrong";
export const BOOKS_DIFFER =
  "The bill in the books is not the answer that now counts. Do not approve it for payment.";

/** What the page says to each refusal of the three commands, by its code. */
const REFUSALS: Record<string, string> = {
  not_drawn: "This one does not need a check.",
  already_checked: "Someone has checked this one already.",
  proposal_not_pending: "This was decided meanwhile.",
  account_not_of_association:
    "This account is not one of that association's expense accounts.",
  nothing_to_settle: "You and the agent agree. There is nothing to rule on.",
  same_person: "Only another person can rule on this again.",
  same_verdict: "That is what the first ruling says.",
  already_settled: "This was ruled on twice already.",
  not_carried_out: "No bill was recorded from what the agent read.",
  already_reported: "A mistake in this bill is reported already.",
};

/** The three commands of a check. */
type CommandName = "check" | "rule" | "report";

/** What is said where a command named something the company no longer has. */
const GONE: Record<CommandName, string> = {
  check:
    "The email, the vendor, the association or the account was not found. Nothing was saved.",
  rule: "The check was not found. Nothing was saved.",
  report: "The email was not found. Nothing was saved.",
};

/** What is said where the server could not read a command and names no
 * field of it. */
const NOT_READ: Record<CommandName, string> = {
  check: "The check could not be read. Nothing was saved.",
  rule: "The ruling could not be read. Nothing was saved.",
  report: "The report could not be read. Nothing was saved.",
};

/** What is said of the field a refusal names, by the field's name in the
 * command. A ruling has none that a person fills in. */
const FIELD_NOT_READ: Partial<Record<CommandName, [string, string][]>> = {
  check: [
    ["vendor_id", "The vendor could not be read. Choose one from the list."],
    [
      "invoice_number",
      "The invoice number could not be read. It has 1 to 100 characters.",
    ],
    ["invoice_date", "The invoice date could not be read."],
    [
      "amount_cents",
      "The amount could not be read. It is more than 0, in dollars and cents.",
    ],
    ["association_id", "The association could not be read."],
    ["expense_account_id", "The account could not be read."],
  ],
  report: [
    ["note", "What is wrong could not be read. It has at most 500 characters."],
    ["fields", NOTHING_REPORTED],
  ],
};

/** The words of a refusal of one command. A key that holds another call says
 * that somebody else ruled meanwhile: every key but a ruling's is new. */
function refusal(
  command: CommandName,
  answer: Extract<Answer, { kind: "refused" }>,
): string {
  if (answer.status === 403) {
    return NOT_ALLOWED;
  }
  if (answer.status === 404) {
    return GONE[command];
  }
  if (answer.status === 422) {
    const place = answer.detail ?? "";
    const named = FIELD_NOT_READ[command]?.find(([name]) =>
      new RegExp(`\\b${name}\\b`).test(place),
    );
    return named?.[1] ?? NOT_READ[command];
  }
  if (command === "rule" && answer.errorCode === "key_reuse_mismatch") {
    return RULED_MEANWHILE;
  }
  if (answer.status === 409 && answer.errorCode !== undefined) {
    return REFUSALS[answer.errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

function postCheck(payload: CheckPayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/check_invoice_coding", {
      // A new key for each press: two people may check one email, and the
      // second is then told that the first has.
      body: { idempotency_key: randomKey(), payload },
    }),
  );
}

function postSettle(key: string, payload: SettlePayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/settle_invoice_check", {
      body: { idempotency_key: key, payload },
    }),
  );
}

function postMistake(payload: MistakePayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/report_invoice_mistake", {
      body: { idempotency_key: randomKey(), payload },
    }),
  );
}

function postReject(key: string, payload: RejectPayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/reject_proposal", {
      body: { idempotency_key: key, payload },
    }),
  );
}

// --- What an email's reading says of its check ---------------------------------

/** The ruling that counts: the last, or null where nobody has ruled. */
export function rulingOf(email: EmailDetail): Ruling | null {
  return email.check?.rulings.at(-1) ?? null;
}

/** Whether the ruling that counts says that the agent's answer is wrong. */
export function foundWrong(email: EmailDetail): boolean {
  return rulingOf(email)?.verdict === "agent_wrong";
}

/**
 * What the form that records the bill starts with: what the person entered
 * in the check, where the ruling that counts says that the agent's answer is
 * wrong, and nothing else. Every other form starts empty: null, also after a
 * check that said there is no bill. The description was never entered, so it
 * is no part of this.
 */
export function startValues(email: EmailDetail): StartValues | null {
  const bill = email.check?.bill ?? null;
  if (bill === null || !foundWrong(email)) {
    return null;
  }
  return {
    associationId: bill.association.id,
    vendorId: bill.vendor.id,
    number: bill.invoice_number,
    date: bill.invoice_date,
    amount: formatCents(bill.amount_cents),
    fundCode: bill.fund.code,
    accountId: bill.account.id,
  };
}

/** Whether a rejected email may still have a bill to record: the agent's was
 * turned down and no bill stands for it. That a check said there is none is
 * no reason to offer nothing: a check cannot be made again, and whoever
 * pressed the wrong button would have no way to the bill. */
export function recordsAfterRejection(email: EmailDetail): boolean {
  return (
    email.status === "rejected" &&
    email.coding !== null &&
    email.handling === null &&
    email.unlinked_bill === null &&
    email.check_state !== "to_settle"
  );
}

function isMine(byId: string, user: StaffUser | null): boolean {
  return user !== null && user.id === byId;
}

/** Who entered the check, as a sentence begins: "You" or a person's name. */
function who(check: Check, user: StaffUser | null): string {
  return isMine(check.by_id, user) ? "You" : check.by;
}

function dollars(cents: number): string {
  return `$${amountInWords(cents)}`;
}

type Row = {
  field: CheckField;
  entered: string;
  written: string;
  differs: boolean;
};

/** The two answers, field by field. A check that says there is no bill
 * differs in that alone, and the agent's fields then stand under it. */
function rowsOf(check: Check, proposal: Proposal): Row[] {
  const { bill } = check;
  const row = (field: CheckField, entered: string, written: string): Row => ({
    field,
    entered,
    written,
    differs: check.differs.includes(field),
  });
  const rows = [
    row("vendor", bill?.vendor.name ?? "", proposal.vendor.name),
    row("invoice_number", bill?.invoice_number ?? "", proposal.invoice_number),
    row(
      "invoice_date",
      bill === null ? "" : dayInWords(bill.invoice_date),
      dayInWords(proposal.invoice_date),
    ),
    row(
      "amount",
      bill === null ? "" : dollars(bill.amount_cents),
      dollars(proposal.amount_cents),
    ),
    row("association", bill?.association.name ?? "", proposal.association.name),
    row(
      "account",
      bill === null ? "" : accountLine(bill.account, bill.fund.name),
      accountLine(proposal.account, proposal.fund.name),
    ),
  ];
  return bill === null
    ? [row("not_a_bill", "Not a bill to record", "A bill"), ...rows]
    : rows;
}

/** The two answers side by side, with each field that differs marked by a
 * word and not by its ground alone. */
function CompareTable({
  check,
  proposal,
  user,
}: {
  check: Check;
  proposal: Proposal;
  user: StaffUser | null;
}) {
  return (
    <table className="check-compare">
      <thead>
        <tr>
          <th scope="col">
            <span className="visually-hidden">Field</span>
          </th>
          <th scope="col">
            What {isMine(check.by_id, user) ? "you" : check.by} entered
          </th>
          <th scope="col">What the agent wrote</th>
        </tr>
      </thead>
      <tbody>
        {rowsOf(check, proposal).map((row) => (
          <tr key={row.field} className={row.differs ? "differs" : undefined}>
            <th scope="row">
              {CHECK_FIELD[row.field]}
              {row.differs && <span className="check-differs">Differs</span>}
            </th>
            <td>{row.entered}</td>
            <td>{row.written}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const VERDICT: Record<Verdict, string> = {
  agent_right: "the agent's answer is right",
  agent_wrong: "the agent's answer is wrong",
};

/** What a button says that rules so. */
const VERDICT_BUTTON: Record<Verdict, string> = {
  agent_right: "The agent's answer is right",
  agent_wrong: "The agent's answer is wrong",
};

// --- What the page keeps and sends ----------------------------------------------

/** A ruling that waits to be confirmed, and the key it was asked under. The
 * key names which ruling it would be, the first or the second. */
type Asking = { verdict: Verdict; key: string };

/** What came before a fetch of the email: a command that was refused, one
 * whose result is not known, or one that was carried out. */
type Before = "refused" | "unknown" | "saved";

export type CheckWork = {
  /** What a command came to, where it is to be said. */
  said: string | null;
  busy: boolean;
  /** Whether a request was carried out, or ended with no answer, and the
   * email was not fetched since: nothing more is sent until it is. */
  stale: boolean;
  /** The ruling that waits to be confirmed, or none. */
  asking: Verdict | null;
  ask: (asked: Asking | null) => void;
  say: (text: string | null) => void;
  check: (payload: CheckPayload) => Promise<void>;
  rule: (email: EmailDetail, verdict: Verdict) => Promise<void>;
  reject: (email: EmailDetail) => Promise<void>;
  report: (payload: MistakePayload) => Promise<void>;
  fetchAgain: () => Promise<void>;
};

type WorkProps = {
  emailId: string;
  /** The key the next ruling on the email goes out under, as the page now
   * holds the email; null where nobody may rule. */
  rulingKey: string | null;
  user: StaffUser | null;
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Moves the keyboard's place to the check's heading. */
  onMoved: () => void;
  /** Opens the form that records the bill, once the proposal is rejected. */
  onRecord: () => void;
};

/**
 * The commands of a check, for the one email that is open. They are kept
 * here and not in the parts below, since a part goes from the page as soon
 * as the email is fetched again, and what follows a ruling is still to be
 * sent. Nothing is sent and nothing is written once another email is open or
 * the page is left.
 */
export function useCheckWork({
  emailId,
  rulingKey,
  user,
  onRefresh,
  onMoved,
  onRecord,
}: WorkProps): CheckWork {
  const queryClient = useQueryClient();
  const [said, setSaid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const [asking, setAsking] = useState<Asking | null>(null);
  // Whether what could not be fetched is an email whose proposal was being
  // rejected: once it is, the page goes on to the form that records the bill.
  const [goesOn, setGoesOn] = useState(false);
  const [before, setBefore] = useState<Before>("refused");
  const alive = useAlive();
  const open = useRef(emailId);
  const [shownFor, setShownFor] = useState(emailId);
  if (shownFor !== emailId) {
    setShownFor(emailId);
    setSaid(null);
    setBusy(false);
    setStale(false);
    setAsking(null);
    setGoesOn(false);
  } else if (asking !== null && !busy && asking.key !== rulingKey) {
    // Somebody else ruled while the question stood. The same press would now
    // be the second ruling, which nobody can change: the question goes, and
    // the page shows what the other person said.
    setAsking(null);
    setSaid(RULED_MEANWHILE);
    onMoved();
  }
  useEffect(() => {
    open.current = emailId;
  }, [emailId]);
  const here = () => alive.current && open.current === emailId;

  /** Fetches the email again and says `text`. Where that failed after a
   * command that was carried out, or may have been, the page says so and
   * sends nothing more: what it shows is from before the command. */
  async function refetch(
    text: string | null,
    after: Before,
  ): Promise<EmailDetail | null | undefined> {
    const fetched = await onRefresh();
    if (here()) {
      const failed = after !== "refused" && fetched === undefined;
      setBefore(after);
      setStale(failed);
      setSaid(
        failed
          ? after === "saved"
            ? SAVED_NOT_FETCHED
            : UNKNOWN_NOT_FETCHED
          : text,
      );
      setAsking(null);
    }
    return fetched;
  }

  /** One command and what follows it: the words of a refusal, and the email
   * as it then is. Resolves to whether it was carried out. */
  async function run(
    command: CommandName,
    send: () => Promise<Answer>,
  ): Promise<boolean> {
    if (busy || stale || user === null) {
      return false;
    }
    setBusy(true);
    setSaid(null);
    const answer = await send();
    if (!here()) {
      return false;
    }
    if (answer.kind === "executed") {
      return true;
    }
    if (answer.kind === "unknown") {
      await refetch(UNKNOWN, "unknown");
      // It may have been carried out, and fewer then wait.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    } else {
      await refetch(refusal(command, answer), "refused");
    }
    end();
    return false;
  }

  function end() {
    if (here()) {
      setBusy(false);
      onMoved();
    }
  }

  /** Rejects the proposal after a check that found it wrong, and opens the
   * form that records the bill where there is one to record. Called with the
   * page still busy; `ruled` says whether a ruling was saved just before. A
   * rejection that failed says nothing of its own: the email, fetched again,
   * says that the proposal still waits. */
  async function turnDown(email: EmailDetail, ruled: boolean) {
    setGoesOn(true);
    const proposal = email.coding?.proposal ?? null;
    if (user !== null && proposal?.status === "pending") {
      const payload: RejectPayload = {
        proposal_id: proposal.id,
        reason: FOUND_WRONG,
      };
      // The same call goes out under one key, so that a rejection that was
      // carried out after all is answered with its stored result.
      const key = keyFor(
        { userId: user.id, command: "reject_proposal", rowId: proposal.id },
        payload,
      );
      const answer = await postReject(key, payload);
      if (!here()) {
        return;
      }
      const fetched = await refetch(
        answer.kind === "refused" && answer.status === 403 ? NOT_ALLOWED : null,
        answer.kind === "unknown"
          ? "unknown"
          : answer.kind === "executed" || ruled
            ? "saved"
            : "refused",
      );
      if (
        here() &&
        fetched === undefined &&
        answer.kind === "refused" &&
        !ruled
      ) {
        setSaid(NOT_SAVED);
      }
      // What waits has changed, or may have.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      follow(fetched);
      return;
    }
    follow(await refetch(null, "saved"));
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  }

  function follow(fetched: EmailDetail | null | undefined) {
    if (!here()) {
      return;
    }
    setBusy(false);
    if (fetched !== undefined) {
      setGoesOn(false);
      if (
        fetched !== null &&
        recordsAfterRejection(fetched) &&
        startValues(fetched) !== null
      ) {
        // The form takes the keyboard's place itself, and shows how the
        // rejection ended.
        setSaid(null);
        onRecord();
        return;
      }
    }
    onMoved();
  }

  return {
    said,
    busy,
    stale,
    asking: asking?.verdict ?? null,
    say: setSaid,
    ask(asked) {
      setSaid(null);
      setAsking(asked);
      onMoved();
    },
    async check(payload) {
      if (await run("check", () => postCheck(payload))) {
        await refetch(null, "saved");
        // One fewer waits for a check, and what the agent wrote is no
        // longer covered.
        queryClient.invalidateQueries({ queryKey: WAITING_KEY });
        end();
      }
    },
    async rule(email, verdict) {
      const { check } = email;
      // The key the question was asked under, and no newer one.
      const key = asking?.key ?? null;
      if (check === null || key === null || key !== check.ruling_key) {
        return;
      }
      const sent = await run("rule", () =>
        postSettle(key, { check_id: check.id, verdict }),
      );
      if (!sent) {
        return;
      }
      if (verdict === "agent_wrong" && check.rulings.length === 0) {
        await turnDown(email, true);
        return;
      }
      // A second ruling changes the record alone: it moves no proposal and
      // no bill.
      await refetch(null, "saved");
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      end();
    },
    async reject(email) {
      if (busy || stale) {
        return;
      }
      setBusy(true);
      setSaid(null);
      await turnDown(email, false);
    },
    async report(payload) {
      if (await run("report", () => postMistake(payload))) {
        await refetch(null, "saved");
        end();
      }
    },
    async fetchAgain() {
      setBusy(true);
      const fetched = await refetch(
        before === "unknown" ? UNKNOWN : null,
        before,
      );
      if (goesOn) {
        follow(fetched);
      } else {
        end();
      }
    },
  };
}

/** What a command came to, with its way to go on where the email could not
 * be fetched. */
export function CheckSaid({ work }: { work: CheckWork }) {
  if (work.said === null) {
    return null;
  }
  return (
    <p className="error check-said" role="alert">
      {work.said}
      {work.stale && (
        <button type="button" disabled={work.busy} onClick={work.fetchAgain}>
          Fetch the email again
        </button>
      )}
    </p>
  );
}

// --- The card beside the email ---------------------------------------------------

/** Whether a person who may rule meets the card beside the email: the form
 * of the check, the two answers with nobody's ruling, or the question before
 * a second ruling. */
export function hasCheckCard(email: EmailDetail, work: CheckWork): boolean {
  return (
    email.to_check ||
    email.check_state === "to_settle" ||
    (work.asking !== null && email.check !== null)
  );
}

type CardProps = {
  email: EmailDetail;
  user: StaffUser;
  work: CheckWork;
  heading: RefObject<HTMLHeadingElement | null>;
};

/**
 * The check, in a card of its own beside the email, in the place of the
 * list, so that each value is checked by looking across: first the form,
 * then the two answers, then the question before a ruling is sent.
 */
export function CheckCard({ email, user, work, heading }: CardProps) {
  if (email.to_check) {
    return <CheckForm email={email} work={work} heading={heading} />;
  }
  const { check } = email;
  const proposal = email.coding?.proposal ?? null;
  if (check === null || proposal === null) {
    return null;
  }
  return (
    <>
      <h2 ref={heading} tabIndex={-1}>
        {who(check, user)} and the agent differ.
      </h2>
      <div className="check-body">
        {work.asking === null ? (
          <>
            <CompareTable check={check} proposal={proposal} user={user} />
            <CheckSaid work={work} />
            <div className="form-buttons">
              {(["agent_right", "agent_wrong"] as const).map((verdict) => (
                <button
                  key={verdict}
                  type="button"
                  disabled={
                    work.busy || work.stale || check.ruling_key === null
                  }
                  onClick={() =>
                    check.ruling_key !== null &&
                    work.ask({ verdict, key: check.ruling_key })
                  }
                >
                  {VERDICT_BUTTON[verdict]}
                </button>
              ))}
            </div>
          </>
        ) : (
          <Confirm
            email={email}
            check={check}
            proposal={proposal}
            user={user}
            verdict={work.asking}
            work={work}
          />
        )}
      </div>
    </>
  );
}

/** The question before a ruling: each field that differs with both values,
 * what the ruling says, and that it stands. Nothing was sent yet. */
function Confirm({
  email,
  check,
  proposal,
  user,
  verdict,
  work,
}: {
  email: EmailDetail;
  check: Check;
  proposal: Proposal;
  user: StaffUser;
  verdict: Verdict;
  work: CheckWork;
}) {
  const mine = isMine(check.by_id, user);
  return (
    <>
      {rowsOf(check, proposal)
        .filter((row) => row.differs)
        .map((row) => (
          <p key={row.field} className="check-line">
            {row.field === "not_a_bill" ? (
              <>
                {mine ? "You" : check.by} said that this is not a bill to
                record. The agent wrote a bill of{" "}
                {dollars(proposal.amount_cents)}.
              </>
            ) : (
              <>
                {CHECK_FIELD[row.field]}: {mine ? "you" : check.by} entered{" "}
                <strong>{row.entered}</strong>. The agent wrote{" "}
                <strong>{row.written}</strong>.
              </>
            )}
          </p>
        ))}
      <p className="check-line">
        Read the email once more. You are saying that{" "}
        <strong>{VERDICT[verdict]}</strong>.{" "}
        {check.rulings.length === 0
          ? "You cannot change this afterwards; another person can."
          : "This is the second ruling, and the last: nobody can change it afterwards."}
      </p>
      <CheckSaid work={work} />
      <div className="form-buttons">
        <button
          type="button"
          className="primary"
          disabled={work.busy || work.stale || check.ruling_key === null}
          onClick={() => work.rule(email, verdict)}
        >
          Confirm
        </button>
        <button
          type="button"
          className="quiet"
          disabled={work.busy}
          onClick={() => work.ask(null)}
        >
          Go back
        </button>
      </div>
    </>
  );
}

/** The vendor a person typed the name of, by its whole name: first as it is
 * written, then in other letters' case where one alone has it. */
function vendorNamed(options: Options, typed: string) {
  const name = typed.trim();
  const same = options.vendors.find((vendor) => vendor.name === name);
  if (same !== undefined || name === "") {
    return same;
  }
  const alike = options.vendors.filter(
    (vendor) => vendor.name.toLowerCase() === name.toLowerCase(),
  );
  return alike.length === 1 ? alike[0] : undefined;
}

/**
 * The form of the check. Every field is empty when it opens and none is
 * filled for the person, also where an association has one account alone.
 * What was typed stays when a command was refused.
 */
function CheckForm({ email, work, heading }: Omit<CardProps, "user">) {
  const [vendor, setVendor] = useState("");
  const [number, setNumber] = useState("");
  const [date, setDate] = useState("");
  const [amount, setAmount] = useState("");
  const [associationId, setAssociationId] = useState("");
  const [accountId, setAccountId] = useState("");
  const [noVendor, setNoVendor] = useState(false);
  // Whether the page asks if this is no bill at all. What was typed stays in
  // the fields' own state meanwhile.
  const [asksNone, setAsksNone] = useState(false);
  const question = useRef<HTMLParagraphElement>(null);
  const noneButton = useRef<HTMLButtonElement>(null);
  const moved = useRef(false);
  const numberField = useRef<HTMLInputElement>(null);
  const listId = useId();
  const vendorNote = useId();
  const vendorField = useRef<HTMLInputElement>(null);
  const on = today();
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
  const blocked = work.busy || work.stale;

  // The keyboard's place goes to the question, and back to its button.
  useEffect(() => {
    if (moved.current) {
      (asksNone ? question : noneButton).current?.focus();
    }
  }, [asksNone]);

  function askNone(asks: boolean) {
    moved.current = true;
    setNoVendor(false);
    work.say(null);
    setAsksNone(asks);
  }

  const funds =
    options.data?.associations.find((entry) => entry.id === associationId)
      ?.funds ?? [];

  function compare(event: FormEvent) {
    event.preventDefault();
    const choices = options.data;
    if (blocked || choices === undefined) {
      return;
    }
    const chosen = vendorNamed(choices, vendor);
    setNoVendor(chosen === undefined);
    if (chosen === undefined) {
      work.say(null);
      vendorField.current?.focus();
      return;
    }
    // The browser stops at a field left empty, and takes spaces for a text.
    if (number.trim() === "") {
      work.say("Enter the invoice number.");
      numberField.current?.focus();
      return;
    }
    const empty = [
      [date, "Enter the invoice date."],
      [associationId, "Choose the association."],
      [accountId, "Choose the account."],
    ].find(([value]) => value === "");
    if (empty !== undefined) {
      work.say(empty[1] ?? null);
      return;
    }
    const cents = centsOf(amount);
    if (cents === null) {
      work.say(AMOUNT_NOT_READ);
      return;
    }
    work.check({
      email_id: email.id,
      not_a_bill: false,
      bill: {
        association_id: associationId,
        vendor_id: chosen.id,
        invoice_number: number.trim(),
        invoice_date: date,
        amount_cents: cents,
        expense_account_id: accountId,
      },
    });
  }

  if (asksNone) {
    return (
      <>
        <h2 ref={heading} tabIndex={-1}>
          Check this one yourself first.
        </h2>
        <div className="check-body">
          <p className="check-line" ref={question} tabIndex={-1}>
            Read the email once more. You are saying that{" "}
            <strong>this is not a bill to record</strong>. This is final: the
            check cannot be made again. Nothing you typed is sent.
          </p>
          <CheckSaid work={work} />
          <div className="form-buttons">
            <button
              type="button"
              className="primary"
              disabled={blocked}
              onClick={() =>
                work.check({ email_id: email.id, not_a_bill: true, bill: null })
              }
            >
              Confirm
            </button>
            <button
              type="button"
              className="quiet"
              disabled={work.busy}
              onClick={() => askNone(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      </>
    );
  }

  return (
    <form onSubmit={compare} autoComplete="off">
      <h2 ref={heading} tabIndex={-1}>
        Check this one yourself first.
      </h2>
      <div className="bill-fields check-fields">
        <p className="check-line">
          It was picked for a check. Read the email and enter the bill. You will
          then see what the agent wrote.
        </p>
        {options.isPending && <p className="status">Loading the form…</p>}
        {options.isError && (
          <p className="error" role="alert">
            Could not load the form.{" "}
            <button type="button" onClick={() => options.refetch()}>
              Try again
            </button>
          </p>
        )}
        {options.data !== undefined && (
          <>
            <label>
              Vendor
              <input
                ref={vendorField}
                type="text"
                required
                list={listId}
                autoComplete="off"
                value={vendor}
                aria-invalid={noVendor || undefined}
                aria-describedby={noVendor ? vendorNote : undefined}
                onChange={(event) => {
                  setVendor(event.target.value);
                  setNoVendor(false);
                }}
              />
            </label>
            {/* The company's active vendors, every one, whatever the email
                or the agent says. */}
            <datalist id={listId}>
              {options.data.vendors.map((entry) => (
                <option key={entry.id} value={entry.name} />
              ))}
            </datalist>
            {noVendor && (
              <p className="error" id={vendorNote} role="alert">
                {NO_SUCH_VENDOR}
              </p>
            )}
            <label>
              Invoice number
              <input
                ref={numberField}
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
              Association
              <select
                required
                value={associationId}
                onChange={(event) => {
                  setAssociationId(event.target.value);
                  // An account belongs to one association.
                  setAccountId("");
                }}
              >
                <option value="" />
                {options.data.associations.map((entry) => (
                  <option key={entry.id} value={entry.id}>
                    {entry.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Account
              <select
                required
                value={accountId}
                onChange={(event) => setAccountId(event.target.value)}
              >
                <option value="" />
                {funds.map((fund) => (
                  <optgroup key={fund.code} label={fund.name}>
                    {fund.accounts.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.code} {account.name}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>
          </>
        )}
        <CheckSaid work={work} />
        <div className="form-buttons">
          {options.data !== undefined && (
            <button type="submit" className="primary" disabled={blocked}>
              Compare
            </button>
          )}
          <button
            type="button"
            className="quiet"
            ref={noneButton}
            disabled={blocked}
            onClick={() => askNone(true)}
          >
            This is not a bill to record
          </button>
        </div>
      </div>
    </form>
  );
}

// --- What the email's own pane says of its check -----------------------------------

type ResultProps = {
  email: EmailDetail;
  /** The person who may rule; null for a reader who may not. */
  may: StaffUser | null;
  /** Whoever reads the page, to say "you" of what they entered. */
  user: StaffUser | null;
  work: CheckWork;
  heading: RefObject<HTMLHeadingElement | null>;
};

/**
 * What came of an email's check, in its pane: that it waits, for a reader
 * who may not check it; that the two agree; or the two answers, who ruled
 * and when, and what may still be done. An email that was not picked has no
 * such part, and one that a person is asked to check or to settle has the
 * card beside it instead.
 */
export function CheckResult({ email, may, user, work, heading }: ResultProps) {
  const { check, check_state: state } = email;
  if (state === null || (may !== null && hasCheckCard(email, work))) {
    return null;
  }
  return (
    <>
      <h3 ref={heading} tabIndex={-1}>
        Check
      </h3>
      <div className="check-result">{content()}</div>
    </>
  );

  function content() {
    if (email.to_check) {
      return (
        <p>
          It was picked for a check. What the agent wrote is shown once a person
          has checked it.
        </p>
      );
    }
    if (check === null) {
      return <p>This was decided without the check. It counts as wrong.</p>;
    }
    if (check.differs.length === 0) {
      return (
        <p>
          <strong>{who(check, user)} and the agent agree.</strong>
        </p>
      );
    }
    const proposal = email.coding?.proposal ?? null;
    const [first] = check.rulings;
    const waits = foundWrong(email) && proposal?.status === "pending";
    return (
      <>
        <p>
          <strong>
            {state === "to_settle"
              ? `${who(check, user)} and the agent differ.`
              : state === "right"
                ? "Counted as right."
                : "Counted as wrong."}
          </strong>
          {waits && " The proposal still waits."}
        </p>
        {waits && may !== null && (
          <button
            type="button"
            className="quiet"
            disabled={work.busy || work.stale}
            onClick={() => work.reject(email)}
          >
            Reject
          </button>
        )}
        {email.books_differ !== null && (
          <p className="check-warning">
            {BOOKS_DIFFER} What differs:{" "}
            {fieldsText(email.books_differ.differs)}.
          </p>
        )}
        {proposal !== null && (
          <CompareTable check={check} proposal={proposal} user={user} />
        )}
        {check.rulings.map((ruling) => (
          <p key={ruling.id}>
            {ruling.by} ruled that {VERDICT[ruling.verdict]} ·{" "}
            <Time value={ruling.at} />
            {check.rulings.length > 1 && ruling.counts && (
              <>
                {" "}
                <strong>This one counts.</strong>
              </>
            )}
          </p>
        ))}
        {may !== null &&
          first !== undefined &&
          check.rulings.length === 1 &&
          (isMine(first.by_id, may) ? (
            <p className="field-note">
              Only another person can rule on this again.
            </p>
          ) : (
            <button
              type="button"
              className="quiet"
              disabled={work.busy || work.stale || check.ruling_key === null}
              onClick={() =>
                check.ruling_key !== null &&
                work.ask({
                  verdict:
                    first.verdict === "agent_right"
                      ? "agent_wrong"
                      : "agent_right",
                  key: check.ruling_key,
                })
              }
            >
              I see it otherwise
            </button>
          ))}
      </>
    );
  }
}

/** The names of fields, one after another: "Vendor, Amount". */
export function fieldsText(fields: readonly CheckField[]): string {
  return fields.map((field) => CHECK_FIELD[field]).join(", ");
}

// --- A mistake found later -----------------------------------------------------------

const FIELDS = Object.keys(CHECK_FIELD) as CheckField[];

/** What cannot be done about a mistake here, said before it is reported. */
const REPORT_NOTE =
  "This is counted in the agent's record. It does not change the bill, and nothing here can take it back. Do not approve it for payment. The right bill cannot be recorded under the same invoice number.";

/** A mistake that was reported, and for an approved email that a person may
 * report one in, the button, the form it opens and the question before the
 * report is sent. */
export function Mistake({
  email,
  may,
  work,
}: {
  email: EmailDetail;
  may: StaffUser | null;
  work: CheckWork;
}) {
  const { mistake } = email;
  if (mistake !== null) {
    return (
      <>
        <h3>A mistake in this bill</h3>
        <div className="check-result">
          <p>
            Reported by {mistake.by} · <Time value={mistake.at} />
          </p>
          {mistake.fields.length > 0 && (
            <p>What is wrong: {fieldsText(mistake.fields)}.</p>
          )}
          {/* The note is text a person typed, and is shown as text. */}
          {mistake.note !== null && (
            <p className="check-note">{mistake.note}</p>
          )}
          <p className="check-warning">Do not approve it for payment.</p>
        </div>
      </>
    );
  }
  return email.can_report_mistake && may !== null ? (
    <ReportForm email={email} work={work} />
  ) : null;
}

function ReportForm({ email, work }: { email: EmailDetail; work: CheckWork }) {
  const [step, setStep] = useState<"closed" | "form" | "confirm">("closed");
  const [fields, setFields] = useState<CheckField[]>([]);
  const [note, setNote] = useState("");
  const first = useRef<HTMLInputElement>(null);
  const question = useRef<HTMLParagraphElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const moved = useRef(false);
  const blocked = work.busy || work.stale;
  const given = note.trim();

  // The keyboard's place goes to the first box when the form opens, to the
  // question when it is asked, and back to the button on Cancel.
  useEffect(() => {
    if (!moved.current) {
      return;
    }
    (step === "form"
      ? first
      : step === "confirm"
        ? question
        : button
    ).current?.focus();
  }, [step]);

  function go(next: typeof step) {
    moved.current = true;
    work.say(null);
    setStep(next);
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (fields.length === 0 && given === "") {
      work.say(NOTHING_REPORTED);
      return;
    }
    go("confirm");
  }

  if (step === "closed") {
    return (
      <div className="next-step">
        <button
          type="button"
          className="quiet"
          ref={button}
          disabled={blocked}
          onClick={() => go("form")}
        >
          Report a mistake in this bill
        </button>
      </div>
    );
  }
  if (step === "confirm") {
    return (
      <div className="next-step">
        <p ref={question} tabIndex={-1}>
          You are reporting a mistake in this bill
          {fields.length > 0 && <>: {fieldsText(fields)}</>}.
        </p>
        {given !== "" && <p className="check-note">{given}</p>}
        <p>{REPORT_NOTE}</p>
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            disabled={blocked}
            onClick={() =>
              work.report({
                email_id: email.id,
                fields,
                note: given === "" ? null : given,
              })
            }
          >
            Confirm
          </button>
          <button
            type="button"
            className="quiet"
            disabled={work.busy}
            onClick={() => go("form")}
          >
            Go back
          </button>
        </div>
      </div>
    );
  }
  return (
    <form className="next-step check-report" onSubmit={ask}>
      <fieldset>
        <legend>Report a mistake in this bill</legend>
        {FIELDS.map((field, place) => (
          <label key={field} className="check-field">
            <input
              ref={place === 0 ? first : undefined}
              type="checkbox"
              checked={fields.includes(field)}
              onChange={(event) =>
                setFields(
                  // In the order the server names them.
                  FIELDS.filter((one) =>
                    one === field ? event.target.checked : fields.includes(one),
                  ),
                )
              }
            />
            {CHECK_FIELD[field]}
          </label>
        ))}
      </fieldset>
      <label>
        What is wrong
        <textarea
          rows={3}
          maxLength={500}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          Report
        </button>
        <button
          type="button"
          className="quiet"
          disabled={work.busy}
          onClick={() => go("closed")}
        >
          Cancel
        </button>
      </div>
      <p className="field-note">{REPORT_NOTE}</p>
    </form>
  );
}
