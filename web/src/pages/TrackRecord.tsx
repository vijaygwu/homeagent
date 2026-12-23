// The page Track record (docs/specs/a1-agent-track-record.md): what is known
// of how often the Invoice agent is right, what people found wrong, and what
// became of every agent's proposals.
//
// Only a blind check is proof: a bill picked for a check, entered by a person
// before seeing what the agent wrote. So the count of those stands first,
// and approvals stand last, folded, with a sentence that says they are not
// proof.
//
// The bound, "fewer than 5 in 100", is the server's number. This page works
// out none of it, and never writes it apart from the count it rests on: the
// two are one paragraph, made in one place, `CountText`. With nothing
// checked the page says that nothing is known. Each version of the agent has
// its own count, and none is added to another's; and what the demo's stand-in
// read is counted apart from what a model read, in every part of the page.
//
// A bill that is still to be checked is here by its email's subject and day
// alone.
import { useQuery } from "@tanstack/react-query";
import { Fragment, type ReactNode } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { commandPhrase } from "../commands";
import { dayInWords } from "../dates";
import { amountInWords } from "../things";
import { BOOKS_DIFFER, fieldsText } from "./InvoiceInboxCheck";

type Schemas = components["schemas"];
type TrackRecordOut = Schemas["AgentTrackRecordOut"];
type Checks = Schemas["ChecksOut"];
type Version = Schemas["CheckVersionOut"];
type CheckEmail = Schemas["CheckEmailOut"];
type OnAuto = Schemas["OnAutoOut"];
type OnAutoBill = Schemas["OnAutoBillOut"];
type OnAutoSum = Schemas["OnAutoSumOut"];
type Kind = Schemas["ProposalKindOut"];
type Measured = Schemas["MeasuredOut"];

const NO_SUBJECT = "(no subject)";
/** What a bound of 100 says: too little was checked. */
const NOTHING_SAID = 100;
const STAND_IN =
  "Made by the demo's stand-in, which calls no AI model. It says nothing about the agent.";

/** A number of bills with its noun: "1 bill", "3 bills". */
function billsText(count: number): string {
  return `${count} ${count === 1 ? "bill" : "bills"}`;
}

function EmailLink({ id, subject }: { id: string; subject: string }) {
  return (
    <Link to={`/invoices/${id}`}>{subject === "" ? NO_SUBJECT : subject}</Link>
  );
}

function versionName(version: { model: string; prompt_version: string }) {
  return `${version.model}, instructions ${version.prompt_version}`;
}

// --- How often is the Invoice agent right? --------------------------------------

/** One version's count and what it proves, in one paragraph: the bound never
 * stands without the number of bills it rests on. */
function CountText({ version }: { version: Version }) {
  if (version.checked === 0) {
    return (
      <p className="record-count">
        <strong>
          0 bills checked. Nothing is known yet about this version of the agent.
        </strong>
      </p>
    );
  }
  const bound = version.most_in_100;
  return (
    <p className="record-count">
      <strong>
        {billsText(version.checked)} checked. The agent had {version.right}{" "}
        right and {version.wrong} wrong.
      </strong>{" "}
      {bound === null || bound === NOTHING_SAID
        ? "That is too few to say anything about the rest."
        : `We can be 95% sure that fewer than ${bound} in 100 bills like these are wrong.`}
    </p>
  );
}

/** What a version's count rests on, folded: what the 95% means and what the
 * count does not say. */
function RestsOn({ version }: { version: Version }) {
  if (version.checked === 0) {
    return null;
  }
  const bound = version.most_in_100;
  return (
    <details className="record-rests">
      <summary>What this rests on</summary>
      <ul>
        {bound !== null && bound !== NOTHING_SAID && (
          <li>
            If {bound} in 100 were wrong, a run of checks this good would come
            up less than 1 time in 20.
          </li>
        )}
        <li>
          It counts bills, not dollars: one wrong bill of $40,000 weighs the
          same as one of $40.
        </li>
        <li>It takes what the person entered as right.</li>
        <li>
          It speaks of bills like the ones checked: if the emails that come
          change, it says less.
        </li>
        <li>
          And it is exact for one look. Each time you look again as checks come
          in, and stop when you like what you see, it weakens a little.
        </li>
      </ul>
    </details>
  );
}

/** What stands behind a version's count, each line only where there is
 * something to say. */
function CountLines({ version }: { version: Version }) {
  return (
    <>
      {version.ruled_right > 0 && (
        <p>
          In {version.ruled_right} of these the two differed, and a person said
          the agent's answer was right.
        </p>
      )}
      {(version.turned_right > 0 || version.turned_wrong > 0) && (
        <p>
          {version.turned_right > 0 && (
            <>
              In {version.turned_right} a second person took back a "wrong" that
              the first had given the agent.{" "}
            </>
          )}
          {version.turned_wrong > 0 && (
            <>
              In {version.turned_wrong} a second person found the agent wrong
              where the first had not.{" "}
            </>
          )}
          The second ruling counts.
        </p>
      )}
      {version.skipped > 0 && (
        <p>
          {version.skipped === 1
            ? "1 was decided without the check. It counts as wrong."
            : `${version.skipped} were decided without the check. Each counts as wrong.`}
        </p>
      )}
    </>
  );
}

/** Emails that wait for a check, or for a ruling: each opens in the inbox. */
function ToDo({
  emails,
  total,
  what,
}: {
  emails: CheckEmail[];
  total: number;
  what: string;
}) {
  if (total === 0) {
    return null;
  }
  return (
    <div className="record-todo">
      <h3>
        {total} {what}
      </h3>
      <ul className="record-rows">
        {emails.map((email) => (
          <li key={email.email_id}>
            <EmailLink id={email.email_id} subject={email.subject} />
            <span className="record-day">
              received {dayInWords(email.received_date)}
            </span>
          </li>
        ))}
      </ul>
      <More total={total} shown={emails.length} />
    </div>
  );
}

function More({ total, shown }: { total: number; shown: number }) {
  return total > shown ? (
    <p className="record-more">and {total - shown} more</p>
  ) : null;
}

/** The bills whose books are not what the ruling that counts says. */
function BooksDiffer({ checks }: { checks: Checks }) {
  const total = checks.books_differ_total;
  if (total === 0) {
    return null;
  }
  return (
    <div className="record-differs">
      <h3>
        {total === 1
          ? "1 bill in the books is not what the ruling that counts says."
          : `${total} bills in the books are not what the ruling that counts says.`}
      </h3>
      <p>
        {total === 1
          ? BOOKS_DIFFER
          : "These bills are not the answers that now count. Do not approve them for payment."}
      </p>
      <ul className="record-rows">
        {checks.books_differ.map((bill) => (
          <li key={bill.bill_id}>
            <EmailLink id={bill.email_id} subject={bill.subject} />
            <span className="record-day">
              {bill.vendor.name} · {bill.invoice_number} ·{" "}
              {amountInWords(bill.amount_cents)}, {bill.association.name}. What
              differs: {fieldsText(bill.differs)}.
            </span>
          </li>
        ))}
      </ul>
      <More total={total} shown={checks.books_differ.length} />
    </div>
  );
}

/** How the version in use did on the made-up emails it was measured on: no
 * part of the count above it. */
function MeasuredText({
  measured,
  running,
}: {
  measured: Measured | null;
  running: Version;
}) {
  // A measurement of another version says nothing of this one.
  const own =
    measured !== null &&
    measured.model === running.model &&
    measured.prompt_version === running.prompt_version
      ? measured
      : null;
  const missed = measured?.missed_since ?? null;
  return (
    <>
      <p>
        {own === null
          ? "No passed measurement of this version is on record."
          : `Before it was used, this version read ${own.right} of ${own.of} made-up emails correctly, on ${dayInWords(own.on)}. Made-up emails are more alike than real ones, so this is not part of the count above.`}
      </p>
      {missed !== null && (
        <p>
          A newer wording was measured on {dayInWords(missed.on)} and missed its
          bar. It is not in use.
        </p>
      )}
    </>
  );
}

function OtherVersions({ versions }: { versions: Version[] }) {
  if (versions.length === 0) {
    return null;
  }
  return (
    <>
      <h3>Earlier and other versions</h3>
      <p>None of this counts for the version in use.</p>
      {versions.map((version) => (
        <div
          key={`${version.model}|${version.prompt_version}|${version.by}`}
          className="record-version"
        >
          <h4>{versionName(version)}</h4>
          {version.by === "stand_in" && <p>{STAND_IN}</p>}
          <CountText version={version} />
          <CountLines version={version} />
          <RestsOn version={version} />
        </div>
      ))}
    </>
  );
}

function HowOften({
  checks,
  measured,
}: {
  checks: Checks;
  measured: Measured | null;
}) {
  const [running, ...others] = checks.versions;
  return (
    <section className="record-card">
      <h2>How often is the Invoice agent right?</h2>
      <p>
        One bill in {IN_WORDS[checks.one_in] ?? checks.one_in} is picked for a
        check. A person reads the email and enters the bill before seeing what
        the agent wrote. The two are then compared. Every bill the agent
        proposes still waits for a person.
      </p>
      {running !== undefined && (
        <>
          <CountText version={running} />
          <CountLines version={running} />
          <RestsOn version={running} />
        </>
      )}
      <ToDo
        emails={checks.to_check}
        total={checks.to_check_total}
        what="to check"
      />
      <ToDo
        emails={checks.to_settle}
        total={checks.to_settle_total}
        what="to settle"
      />
      <BooksDiffer checks={checks} />
      {running !== undefined && (
        <>
          <h3>The version in use</h3>
          <p>
            {versionName(running)}. A new model or new instructions start again
            at nothing.
          </p>
          {running.by === "stand_in" && <p>{STAND_IN}</p>}
          <MeasuredText measured={measured} running={running} />
        </>
      )}
      <OtherVersions versions={others} />
    </section>
  );
}

/** The share that is picked, as its sentence says it. */
const IN_WORDS: Record<number, string> = { 5: "five" };

// --- What would have gone wrong with nobody looking --------------------------------

/** What a person found wrong in a bill. */
function whyText(bill: OnAutoBill): ReactNode {
  switch (bill.why) {
    case "turned_down":
      return bill.reason === null
        ? "Turned down. No reason was given"
        : `Turned down: ${bill.reason}`;
    case "turned_down_then_right":
      return bill.reason === null
        ? "Turned down, then ruled right by another person"
        : `Turned down: ${bill.reason}. Then ruled right by another person`;
    case "found_wrong":
      return bill.fields.length === 0
        ? "Found wrong in a check"
        : `Found wrong in a check: ${fieldsText(bill.fields)}`;
    case "reported": {
      const said = [fieldsText(bill.fields), bill.reason ?? ""].filter(
        (part) => part !== "",
      );
      return `Reported later: ${said.join(". ")}`;
    }
  }
}

/** What would have become of the bills nobody recorded. A bill whose mistake
 * was reported later is none of them: it was recorded. */
function unseenText(sum: OnAutoSum): string {
  const unseen = sum.total - sum.reported;
  if (unseen === 0) {
    return "";
  }
  const which =
    sum.reported === 0 ? (unseen === 1 ? "it" : "they") : `${unseen} of them`;
  return ` Had nobody looked, ${which} would have been recorded.`;
}

/** The bills of one maker, a model or the demo's stand-in, in sentences. */
function SumText({ sum }: { sum: OnAutoSum }) {
  return (
    <>
      {sum.total > 0 && (
        <p>
          {sum.total === 1
            ? `1 bill, of $${amountInWords(sum.total_cents)}, was turned down or found wrong.`
            : `${sum.total} bills, $${amountInWords(sum.total_cents)} in all, were turned down or found wrong.`}
          {unseenText(sum)}
        </p>
      )}
      {sum.reported > 0 && (
        <p>
          {sum.reported === 1
            ? `1, of $${amountInWords(sum.reported_cents)}, was recorded, and the mistake was reported later.`
            : `${sum.reported}, $${amountInWords(sum.reported_cents)} in all, were recorded, and the mistakes were reported later.`}
        </p>
      )}
      {sum.then_right > 0 && (
        <p>
          {sum.then_right === 1
            ? `1 more, of $${amountInWords(sum.then_right_cents)}, was turned down, and another person then ruled that the agent's answer was right.`
            : `${sum.then_right} more, $${amountInWords(sum.then_right_cents)} in all, were turned down, and another person then ruled that the agent's answers were right.`}
        </p>
      )}
      {sum.refused_anyway > 0 && (
        <p>
          {sum.refused_anyway} more would have been refused by the books, since
          that vendor's invoice number was already recorded.
        </p>
      )}
    </>
  );
}

/** Whether there is anything to say of one maker's bills. */
function holds(sum: OnAutoSum): boolean {
  return sum.total + sum.then_right + sum.refused_anyway > 0;
}

function NobodyLooking({ onAuto }: { onAuto: OnAuto }) {
  const total = onAuto.sums.reduce(
    (all, sum) => all + sum.total + sum.then_right,
    0,
  );
  return (
    <section className="record-card">
      <h2>What would have gone wrong with nobody looking</h2>
      {onAuto.sums.map((sum) =>
        sum.made_by === "model" ? (
          <Fragment key={sum.made_by}>
            {sum.total === 0 && (
              <p>
                No bill of the Invoice agent was turned down or found wrong.
              </p>
            )}
            <SumText sum={sum} />
          </Fragment>
        ) : (
          holds(sum) && (
            <div key={sum.made_by} className="record-stand-in">
              <h3>The demo's stand-in</h3>
              <p>{STAND_IN}</p>
              <SumText sum={sum} />
            </div>
          )
        ),
      )}
      <p>This is a list of what people found, and not a rate.</p>
      {onAuto.bills.length > 0 && (
        <div className="table-card">
          <table className="record-wrong">
            <thead>
              <tr>
                <th scope="col">Email</th>
                <th scope="col">Vendor</th>
                <th scope="col">Association</th>
                <th scope="col" className="number">
                  Amount
                </th>
                <th scope="col">What was wrong</th>
                <th scope="col">Who</th>
                <th scope="col">Day</th>
              </tr>
            </thead>
            <tbody>
              {onAuto.bills.map((bill) => (
                <tr key={`${bill.email_id}|${bill.why}`}>
                  <td>
                    <EmailLink id={bill.email_id} subject={bill.subject} />
                    {bill.made_by === "stand_in" && (
                      <p className="record-note">By the demo's stand-in</p>
                    )}
                  </td>
                  <td>{bill.vendor.name}</td>
                  <td>{bill.association.name}</td>
                  <td className="number">{amountInWords(bill.amount_cents)}</td>
                  <td>{whyText(bill)}</td>
                  <td>{bill.by}</td>
                  <td>{dayInWords(bill.on)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <More total={total} shown={onAuto.bills.length} />
    </section>
  );
}

// --- What became of each agent's proposals --------------------------------------------

const ALONE: Record<Kind["auto"], string> = {
  only_proposes: "No: a person must decide this",
  not_yet: "No: this agent only proposes in this version",
  runner_refuses: "No: this agent only proposes in this version",
};

type KindVersion = Kind["versions"][number];
type Count = "as_proposed" | "rejected" | "waiting";

/** A kind's row, and a second one for what the demo's stand-in proposed of
 * it: the two are never added together. A kind that the stand-in alone
 * proposed has the second and no first. */
function rowsOf(kind: Kind): { versions: KindVersion[]; standIn: boolean }[] {
  const standIn = kind.versions.filter((version) => version.by === "stand_in");
  const others = kind.versions.filter((version) => version.by !== "stand_in");
  return [
    ...(others.length > 0 || standIn.length === 0
      ? [{ versions: others, standIn: false }]
      : []),
    ...(standIn.length > 0 ? [{ versions: standIn, standIn: true }] : []),
  ];
}

function sumOf(versions: KindVersion[], count: Count): number {
  return versions.reduce((total, version) => total + version[count], 0);
}

/** How many ended another way, over the versions of a row; null where the
 * record cannot tell for one of them. A kind that proposed nothing yet has
 * none. */
function changed(versions: KindVersion[]): number | null {
  let total = 0;
  for (const version of versions) {
    if (version.changed === null) {
      return null;
    }
    total += version.changed;
  }
  return total;
}

function Kinds({ kinds }: { kinds: Kind[] }) {
  return (
    <details className="record-card record-kinds">
      <summary>What became of each agent's proposals</summary>
      <p>
        An approval says that a person pressed Approve. It is not proof that the
        agent was right.
      </p>
      <div className="table-card">
        <table>
          <thead>
            <tr>
              <th scope="col">What it proposes</th>
              <th scope="col" className="number">
                As proposed
              </th>
              <th scope="col" className="number">
                Another way
              </th>
              <th scope="col" className="number">
                Turned down
              </th>
              <th scope="col" className="number">
                Waiting
              </th>
              <th scope="col">Can it act alone</th>
            </tr>
          </thead>
          <tbody>
            {kinds.flatMap((kind) =>
              rowsOf(kind).map(({ versions, standIn }) => {
                const another = changed(versions);
                return (
                  <tr key={`${kind.command}|${standIn}`}>
                    <th scope="row" className="row-heading">
                      {commandPhrase(kind.command, "proposed")}
                      <p className="record-note">{kind.agent}</p>
                      {standIn && <p className="record-note">{STAND_IN}</p>}
                    </th>
                    <td className="number">{sumOf(versions, "as_proposed")}</td>
                    <td className={another === null ? undefined : "number"}>
                      {another ?? "The record cannot tell"}
                    </td>
                    <td className="number">{sumOf(versions, "rejected")}</td>
                    <td className="number">{sumOf(versions, "waiting")}</td>
                    <td>{ALONE[kind.auto]}</td>
                  </tr>
                );
              }),
            )}
          </tbody>
        </table>
      </div>
    </details>
  );
}

// --- The page ---------------------------------------------------------------------------

export function TrackRecord() {
  const record = useQuery({
    queryKey: ["agent-track-record"],
    queryFn: async (): Promise<TrackRecordOut> => {
      const { data, response } = await api.GET("/api/agent-track-record");
      if (!data) {
        throw new Error(`GET agent track record answered ${response.status}`);
      }
      return data;
    },
  });
  return (
    <section className="track-record">
      <h1>Track record</h1>
      <p className="page-links">
        <Link to="/agents">Agents</Link>
      </p>
      {record.isPending && <p className="status">Loading the track record…</p>}
      {record.isError && (
        <p className="error" role="alert">
          Could not load the track record.{" "}
          <button type="button" onClick={() => record.refetch()}>
            Try again
          </button>
        </p>
      )}
      {/* A reading that was had stays while a later one fails, with the
          failure above it. */}
      {record.data !== undefined && (
        <>
          <HowOften
            checks={record.data.checks}
            measured={record.data.kinds[0]?.measured ?? null}
          />
          <NobodyLooking onAuto={record.data.on_auto} />
          <Kinds kinds={record.data.kinds} />
        </>
      )}
    </section>
  );
}
