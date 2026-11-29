import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { pillClass, REPORT } from "../states";
import { MAX_NOTE_LENGTH, packetPath, packetsKey } from "./BoardPackets";
import { monthInWords } from "./packetText";

type DraftList = components["schemas"]["BoardReportDraftList"];
type Draft = components["schemas"]["BoardReportDraftOut"];
type Statement = components["schemas"]["ReportStatementOut"];
type MakePayload = components["schemas"]["MakeBoardPacketPayload"];
type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];
type Role = StaffUser["role"];

// The roles the server lets make a packet, and so decide a proposal to make
// one. The server decides; this only chooses who is offered the three ways
// on.
const MAY_MAKE: readonly Role[] = ["admin", "accountant", "manager"];

/** The reason the draft's proposal is rejected with once a packet was made
 * with a changed report. */
export const MADE_WITH_CHANGES = "made with changes";

export const KIND_TEXT: Record<Statement["kind"], string> = {
  cash: "Cash",
  result: "Result",
  over_budget: "Over budget",
  owners: "Owners",
  bills_waiting: "Bills waiting",
};

// What a draft has come to has its words and its colour in
// `web/src/states.ts`, as the Agents page has
// (docs/specs/u3-one-set-of-words.md).
type State = keyof typeof REPORT;

const PACKET_MADE_SINCE = "A packet of this month was made since.";
const FIGURES_CHANGED = "The figures changed since this draft.";
const STILL_WAITS = "The packet was made. The draft still waits: reject it.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_KNOWN = "The result is not known. The drafts have been read again.";
// What a refusal says of each of the two things a person can ask for.
const NOT_MADE = "The packet could not be made";
const NOT_REJECTED = "The draft could not be rejected";

/** The key the drafts of an association are kept under. */
export function reportsKey(associationId: string): string[] {
  return ["board-report-drafts", associationId];
}

/** Where the drafted reports of an association are shown. */
export function reportsPath(associationId: string): string {
  return `/associations/${associationId}/board-packets/reports`;
}

function stateOf(draft: Draft): State {
  return draft.outcome === "needs_person" || draft.status === null
    ? "needs_person"
    : draft.status;
}

/** How a command request ended. */
type Answer =
  // Carried out; with the packet it made, when it made one.
  | { kind: "executed"; packetId: string | null }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came, or one that says nothing of the command: it may or may
  // not have been carried out.
  | { kind: "unknown" };

/** The command's error code in an answer's body, if the body carries one. */
function errorCode(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

/** An answer that was not a success: a refusal, or nothing to go by. */
function notExecuted(status: number, body: unknown): Answer {
  const code = errorCode(body);
  // An answer of 500 or more with no code, such as a gateway's, says
  // nothing of what became of the command.
  return status >= 500 && code === undefined
    ? { kind: "unknown" }
    : { kind: "refused", status, errorCode: code };
}

/** The id of the packet a carried-out `make_board_packet` answered with. */
function packetIdOf(result: unknown): string | null {
  if (typeof result !== "object" || result === null) {
    return null;
  }
  const id = (result as Record<string, unknown>).board_packet_id;
  return typeof id === "string" && id !== "" ? id : null;
}

async function postApproval(
  key: string,
  payload: ApprovePayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/approve_proposal",
      { body: { idempotency_key: key, payload } },
    );
    // The approval's result holds the result of the command it carried
    // out: the packet that was made.
    return data
      ? { kind: "executed", packetId: packetIdOf(data.result.result) }
      : notExecuted(response.status, error);
  } catch {
    return { kind: "unknown" };
  }
}

async function postPacket(key: string, payload: MakePayload): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/make_board_packet",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed", packetId: data.result.board_packet_id }
      : notExecuted(response.status, error);
  } catch {
    return { kind: "unknown" };
  }
}

async function postRejection(
  key: string,
  payload: RejectPayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/reject_proposal",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed", packetId: null }
      : notExecuted(response.status, error);
  } catch {
    return { kind: "unknown" };
  }
}

/** What a refusal reads as: the role's sentence for a 403, and otherwise
 * what could not be done, with the refusal's code when it has one. */
function refusalText(
  what: string,
  status: number,
  code: string | undefined,
): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  return code === undefined ? `${what}.` : `${what}: ${code}`;
}

/** How many more characters the note box takes. */
function charactersLeft(typed: number): string {
  const left = MAX_NOTE_LENGTH - typed;
  return left === 1
    ? "1 character left"
    : `${left.toLocaleString("en-US")} characters left`;
}

/** What tells a statement from the others of its report: its kind and the
 * names of its figures. Two statements of one kind are about two accounts,
 * whose figures have other names. */
function statementKey(statement: Statement): string {
  return [
    statement.kind,
    ...statement.figures.map((figure) => figure.name),
  ].join(" ");
}

/** One statement of a report: its kind in words, its sentence, and under
 * it what the sentence rests on. Everything here is text and is shown as
 * text: React escapes it, and nothing here ever sets HTML. */
function StatementView({ statement }: { statement: Statement }) {
  return (
    <li className="report-statement">
      <h4 className="statement-kind">{KIND_TEXT[statement.kind]}</h4>
      <p className="statement-text">{statement.text}</p>
      {(statement.figures.length > 0 || statement.bills.length > 0) && (
        <dl className="statement-rests">
          {statement.figures.map((figure) => (
            <div key={figure.name}>
              <dt>{figure.text}</dt>
              <dd>{figure.value}</dd>
            </div>
          ))}
          {statement.bills.map((bill) => (
            <div key={`${bill.vendor} ${bill.invoice_number}`}>
              <dt>
                {bill.vendor}, invoice {bill.invoice_number}
              </dt>
              <dd>{bill.amount}</dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  );
}

type WaysOnProps = {
  associationId: string;
  draft: Draft;
  proposalId: string;
  user: StaffUser;
  /** Reads the drafts again; resolves to whether that worked. */
  onRefresh: () => Promise<boolean>;
  /** Called with the packet a command of this card made. */
  onMade: (packetId: string) => void;
  /** Called with what a command that was not carried out says, or with
   * null when a new one is sent. */
  onMessage: (message: string | null) => void;
};

/** The three ways on from a draft that waits, for a person who may make a
 * packet: make it as drafted, change the report and make it, or reject. */
function WaysOn({
  associationId,
  draft,
  proposalId,
  user,
  onRefresh,
  onMade,
  onMessage,
}: WaysOnProps) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState<"changing" | "rejecting" | null>(null);
  const [note, setNote] = useState(draft.note ?? "");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  // The scope of a key is the user, the command and the draft, so the
  // three commands never share a key, and the same command sent again with
  // the same payload goes out under the key it had: a second press replays.
  function key(command: string, payload: unknown): string {
    return keyFor({ userId: user.id, command, rowId: draft.id }, payload);
  }

  /** A packet was made: the list of packets and each packet are read
   * afresh when they are next opened. */
  function made(packetId: string | null) {
    queryClient.removeQueries({ queryKey: packetsKey(associationId) });
    if (packetId !== null) {
      onMade(packetId);
    }
  }

  /** A way on was taken: what waits has changed, so the count beside the
   * side links is asked again (docs/specs/u5-rows-that-name-the-thing.md).
   * It is said once for a way on, where the drafts are read again, and
   * never for a command that was not carried out. */
  function waitingChanged() {
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  }

  /** What a call that was not carried out leaves on the page: its message,
   * and the drafts as they are now, so that a draft someone else decided
   * meanwhile shows its new state. */
  async function notDone(what: string, answer: Answer) {
    if (answer.kind === "refused") {
      onMessage(refusalText(what, answer.status, answer.errorCode));
    } else {
      onMessage(NOT_KNOWN);
    }
    await onRefresh();
  }

  async function approve() {
    if (busy) {
      return;
    }
    setBusy(true);
    onMessage(null);
    const payload: ApprovePayload = { proposal_id: proposalId };
    const answer = await postApproval(
      key("approve_proposal", payload),
      payload,
    );
    if (answer.kind === "executed") {
      made(answer.packetId);
      waitingChanged();
      await onRefresh();
    } else {
      await notDone(NOT_MADE, answer);
    }
    setBusy(false);
  }

  async function makeWithChanges(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    onMessage(null);
    // As the packet's form sends its note: no NUL character, which the
    // server cannot record, trimmed, and an emptied note as no note.
    const text = note.replaceAll("\u0000", "").trim();
    const payload: MakePayload = {
      association_id: associationId,
      period: draft.period.label,
      note: text === "" ? null : text,
    };
    const first = await postPacket(key("make_board_packet", payload), payload);
    if (first.kind !== "executed") {
      // No packet is known to have been made, so the draft is left as it
      // is: nothing is rejected.
      await notDone(NOT_MADE, first);
      setBusy(false);
      return;
    }
    made(first.packetId);
    // The packet is made. The draft was not used as it stood, so its
    // proposal is rejected, with the reason the spec gives.
    const rejection: RejectPayload = {
      proposal_id: proposalId,
      reason: MADE_WITH_CHANGES,
    };
    const second = await postRejection(
      key("reject_proposal", rejection),
      rejection,
    );
    if (second.kind !== "executed") {
      onMessage(STILL_WAITS);
    }
    setOpen(null);
    // Once for the run of the two commands: the packet was made, whatever
    // became of the rejection.
    waitingChanged();
    await onRefresh();
    setBusy(false);
  }

  async function reject(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    onMessage(null);
    // The reason is optional: left empty, none is sent.
    const given = reason.trim();
    const payload: RejectPayload =
      given === ""
        ? { proposal_id: proposalId }
        : { proposal_id: proposalId, reason: given };
    const answer = await postRejection(
      key("reject_proposal", payload),
      payload,
    );
    if (answer.kind === "executed") {
      // The draft no longer waits: the list of the packets, which says
      // that a drafted report waits, is read afresh when it is next
      // opened, as it is after a packet was made.
      queryClient.removeQueries({ queryKey: packetsKey(associationId) });
      waitingChanged();
      setOpen(null);
      await onRefresh();
    } else {
      await notDone(NOT_REJECTED, answer);
    }
    setBusy(false);
  }

  function show(which: "changing" | "rejecting" | null) {
    onMessage(null);
    setOpen(which);
  }

  return (
    <div className="report-ways">
      {draft.packet_made && <p className="report-since">{PACKET_MADE_SINCE}</p>}
      {!draft.packet_made && draft.figures_changed && (
        <p className="report-since">{FIGURES_CHANGED}</p>
      )}
      {open === "changing" && (
        <form className="report-change" onSubmit={makeWithChanges}>
          <label>
            Manager's note
            <textarea
              rows={10}
              maxLength={MAX_NOTE_LENGTH}
              value={note}
              disabled={busy}
              onChange={(event) =>
                setNote(event.target.value.slice(0, MAX_NOTE_LENGTH))
              }
            />
          </label>
          <p className="characters-left">{charactersLeft(note.length)}</p>
          <div className="report-buttons">
            <button type="submit" disabled={busy}>
              Make packet with changes
            </button>
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={() => show(null)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}
      {open === "rejecting" && (
        <form className="report-reject" onSubmit={reject}>
          <label>
            Reason
            <input
              type="text"
              maxLength={2000}
              value={reason}
              disabled={busy}
              onChange={(event) => setReason(event.target.value)}
            />
          </label>
          <div className="report-buttons">
            <button type="submit" disabled={busy}>
              Record rejection
            </button>
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={() => show(null)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}
      {open === null && (
        <div className="report-buttons">
          {!draft.packet_made && !draft.figures_changed && (
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={approve}
            >
              Make packet as drafted
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() => show("changing")}
          >
            Change the report
          </button>
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => show("rejecting")}
          >
            Reject
          </button>
        </div>
      )}
    </div>
  );
}

type DraftCardProps = {
  associationId: string;
  draft: Draft;
  user: StaffUser | null;
  onRefresh: () => Promise<boolean>;
};

/** One draft: its month, what it has come to, its statements with what
 * they rest on, and, while it waits, the ways on. */
function DraftCard({ associationId, draft, user, onRefresh }: DraftCardProps) {
  // The packet a command of this card made, while the page is open.
  const [packetId, setPacketId] = useState<string | null>(null);
  // What the last command of this card said when it was not carried out.
  // It is kept here, so that it still shows when the draft has been read
  // again and no longer waits.
  const [message, setMessage] = useState<string | null>(null);
  const state = stateOf(draft);
  const headingId = `report-${draft.id}`;
  const mayDecide =
    user !== null &&
    state === "pending" &&
    draft.proposal_id !== null &&
    MAY_MAKE.includes(user.role);

  return (
    <section className="report-draft" aria-labelledby={headingId}>
      <div className="report-head">
        <h3 id={headingId}>{monthInWords(draft.period.label)}</h3>
        <span className={pillClass(REPORT[state])}>{REPORT[state].text}</span>
      </div>
      {state === "needs_person" && (
        // The stored reason is a fixed sentence of the server's; it is
        // text all the same, and is shown as text.
        <p className="report-reason">{draft.reason}</p>
      )}
      {draft.statements.length > 0 && (
        <ol className="report-statements">
          {draft.statements.map((statement) => (
            <StatementView
              key={statementKey(statement)}
              statement={statement}
            />
          ))}
        </ol>
      )}
      {mayDecide && user !== null && draft.proposal_id !== null && (
        <WaysOn
          associationId={associationId}
          draft={draft}
          proposalId={draft.proposal_id}
          user={user}
          onRefresh={onRefresh}
          onMade={setPacketId}
          onMessage={setMessage}
        />
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
      {packetId !== null && (
        <p className="report-made">
          <Link to={packetPath(associationId, packetId)}>Open the packet</Link>
        </p>
      )}
    </section>
  );
}

export function BoardReports() {
  const { associationId = "" } = useParams();
  // With `?period=YYYY-MM` the page shows the draft of that month alone,
  // and a link to all of them (docs/specs/u4-what-waits-first.md). The
  // page asks what it asks without it.
  const [searchParams] = useSearchParams();
  const month = searchParams.get("period");
  const session = useSession();

  const drafts = useQuery({
    queryKey: reportsKey(associationId),
    queryFn: async (): Promise<DraftList | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/board-report-drafts",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not an error: there is no such association with a ledger.
        return null;
      }
      throw new Error(`GET board-report-drafts answered ${response.status}`);
    },
  });

  /** Read the drafts again; resolves to whether that worked. */
  async function refresh(): Promise<boolean> {
    const result = await drafts.refetch();
    return !result.isError;
  }

  return (
    <section className="board-reports">
      <h1>Drafted reports</h1>
      {/* The one link that neither the tabs nor the side navigation has:
          it stands in every state of the page while the address names a
          month. */}
      {month !== null && (
        <p className="page-links">
          <Link to={`/associations/${associationId}/board-packets/reports`}>
            All drafted reports
          </Link>
        </p>
      )}
      {content()}
    </section>
  );

  function content() {
    if (drafts.data === null) {
      return <p className="status">No such association.</p>;
    }
    if (drafts.isError) {
      return (
        <p className="error" role="alert">
          Could not load the drafted reports.{" "}
          <button
            type="button"
            disabled={drafts.isFetching}
            onClick={() => drafts.refetch()}
          >
            Try again
          </button>
        </p>
      );
    }
    if (drafts.data === undefined) {
      return <p className="status">Loading drafted reports…</p>;
    }
    // A month has one draft. A value that is no month names none.
    const shown =
      month === null
        ? drafts.data.items
        : drafts.data.items.filter((draft) => draft.period.label === month);
    return (
      <>
        {shown.length === 0 ? (
          <p className="status">
            {month === null
              ? "No report was drafted yet."
              : "No report was drafted for that month."}
          </p>
        ) : (
          shown.map((draft) => (
            // A draft keeps its own state: another month's is not carried
            // over, and it stays while the drafts are read again.
            <DraftCard
              key={draft.id}
              associationId={associationId}
              draft={draft}
              user={session.data ?? null}
              onRefresh={refresh}
            />
          ))
        )}
      </>
    );
  }
}
