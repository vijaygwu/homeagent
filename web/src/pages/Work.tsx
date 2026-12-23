// What waits for a person, by kind (docs/specs/m2-2-work-in-view.md): a
// staff member's own work, everybody's, or one association's, and one kind
// of it alone where the address names a kind. It reads GET /api/work/queue
// and writes nothing. An item arrives as names and values; this page words
// it, with the words the other pages have: a command by its phrase, a state
// by the one table, a day and a month in words
// (docs/specs/u3-one-set-of-words.md).
//
// The name of the thing that waits is the link, and it opens the thing
// itself; the association is text (docs/specs/u4-what-waits-first.md). The
// bills of a state of an association are one line, which says how many
// they are and what they come to. A proposal says what it is about: after
// its phrase stand the words of its thing, which `web/src/things.tsx`
// writes for this page and for the Audit log alike
// (docs/specs/u5-rows-that-name-the-thing.md).
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { commandPhrase } from "../commands";
import { dayInWords, monthInWords } from "../dates";
import { dueState, EMAIL, pillClass, RECONCILIATION } from "../states";
import { amountInWords, BETWEEN, ThingWords } from "../things";
import { today } from "../today";
import { KIND_WORDS, type Kind, kindCount, kindOf } from "../work";
import { architecturalRequestAddress } from "./architectural-requests/reading";
import {
  roundAddress,
  violationAddress,
  violationsAddress,
} from "./inspections/reading";
import { ownerEmailAddress } from "./owner-emails/reading";
import { ownerQuestionAddress } from "./owner-questions/reading";
import { ruleSheetAddress } from "./rule-sheet/reading";
import { ScopeLinks, scopeOf } from "./Today";
import { TRACK_RECORD_ADDRESS } from "./trackRecordAddress";
import { submissionAddress } from "./vendor-submissions/reading";

type Queue = components["schemas"]["QueueOut"];
type KindOfWork = components["schemas"]["WorkKindOut"];
type Item = components["schemas"]["WorkItemOut"];
type Target = components["schemas"]["TargetOut"];

/**
 * The address of the page an item is worked on, which holds what that page
 * reads and nothing more: an email's own address, a questionnaire's, the
 * drafted report of a month, the close desk of an association, the bills
 * of a state, a bank account and a month, a month's trial balance, the
 * form that makes a packet, open on a month, the violations of a state,
 * and an owner's email's own address. A name the target lacks is no part
 * of the address. A proposal no page decides has none: the audit log is
 * not where it is decided.
 */
export function addressOf(target: Target): string | null {
  const association = `/associations/${target.association_id}`;
  switch (target.page) {
    case "invoices":
      return target.email_id === null
        ? "/invoices"
        : `/invoices/${target.email_id}`;
    case "audit":
      return null;
    case "bills":
      return `${association}/bills?status=${target.status}`;
    case "bank":
      return `${association}/bank?account=${target.bank_account_id}&period=${target.period}`;
    case "trial-balance":
      return `${association}/trial-balance?period=${target.period}`;
    case "board-packets":
      return target.period === null
        ? `${association}/board-packets`
        : `${association}/board-packets?make=${target.period}`;
    case "questionnaire":
      return `/questionnaires/${target.questionnaire_id}`;
    case "board-reports":
      return target.period === null
        ? `${association}/board-packets/reports`
        : `${association}/board-packets/reports?period=${target.period}`;
    case "close":
      return `${association}/close`;
    case "inspections": {
      // By what the target names
      // (docs/specs/m4-7-2-photograph-reading.md): with a photograph, the
      // round with that photograph open, where a proposed finding is
      // decided; with a violation, that violation open beside the list,
      // where a proposed closing is; with a round alone, the round under
      // the filter the status names; and with none of the three, the
      // violations of the association under the filter the target names
      // (docs/specs/m4-7-1-inspections.md), or under the one the page
      // opens on where it names none.
      const associationId = String(target.association_id);
      if (target.round_id !== null && target.photograph_id !== null) {
        return roundAddress(associationId, target.round_id, {
          photograph: target.photograph_id,
        });
      }
      if (target.violation_id !== null) {
        return violationAddress(associationId, target.violation_id);
      }
      if (target.round_id !== null) {
        return roundAddress(associationId, target.round_id, {
          // The one status a round's list is asked with from Work.
          state: target.status === "needs_person" ? target.status : null,
        });
      }
      return violationsAddress(associationId, { status: target.status });
    }
    case "owner_email":
      // An owner's email's own address, where it is answered or set
      // aside (docs/specs/m4-2-1-owner-emails.md). It is written in the
      // page's own file.
      return ownerEmailAddress(target.email_id);
    case "owner_question":
      // An owner's question's own address, where a person replies to it or
      // closes it (docs/specs/m4-3-homeowner-assistant.md).
      return ownerQuestionAddress(target.question_id);
    case "vendor_submission":
      // The own address of an invoice a vendor sent, where a person records
      // its bill or returns it
      // (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
      return submissionAddress(target.submission_id);
    case "architectural_request":
      // An architectural request's own address, where a person records what
      // was decided (docs/specs/m2-3-architectural-requests.md).
      return architecturalRequestAddress(target.architectural_request_id);
    case "rule_sheet":
      // The association's rule sheet, where a person confirms a group of
      // its rules (docs/specs/m5-1-association-onboarding.md).
      return ruleSheetAddress(String(target.association_id));
    case "track_record":
      // The page that lists the bills to check. The target holds no id: which
      // association a bill is of is part of what the check hides
      // (docs/specs/a1-agent-track-record.md).
      return TRACK_RECORD_ADDRESS;
  }
}

/** Whether a kind's items are lines: the bills of one state of one
 * association each, or its violations that wait for a notice, with how
 * many, or the photographs of one of its rounds that need a person, or the
 * bills of the company that wait for a check. */
function isLine(kind: Kind): boolean {
  return (
    kind === "bill_to_approve" ||
    kind === "bill_to_pay" ||
    kind === "violation_to_notice" ||
    kind === "photograph_to_look_at" ||
    kind === "bill_to_check"
  );
}

/** The name of the thing that waits, but for what a proposal is about,
 * which `What` draws after it. */
function what(kind: Kind, item: Item): string {
  if (kind === "photograph_to_look_at") {
    // A line of photographs is named by its count and, after a comma, by
    // its round: "3 photographs need a person, round of Mar 10, 2025". The
    // day stands here and in no other cell of the row, so that two rounds
    // of one association read apart.
    const count = kindCount(kind, item.count);
    return item.date === null
      ? count
      : `${count}, round of ${dayInWords(item.date)}`;
  }
  if (isLine(kind)) {
    // A line is named by its count: "24 bills to pay", "3 violations need
    // a notice".
    return kindCount(kind, item.count);
  }
  if (kind === "month_to_close" || kind === "packet_to_make") {
    return monthInWords(item.period ?? "");
  }
  if (kind === "invoice_email" || kind === "owner_email") {
    // An email is named by its subject, an owner's as an invoice's, and
    // by the words the pages have for an email with none.
    return item.title ?? "(no subject)";
  }
  if (kind === "owner_question" || kind === "architectural_request") {
    // A question and a request are named by the home they are about: nothing
    // of their text is sent here.
    return `Home ${item.title ?? ""}`;
  }
  if (kind === "proposal") {
    // A proposal's title is its command's name: the page writes the
    // command's phrase, as a thing proposed, and never the name.
    return commandPhrase(item.title ?? "", "proposed");
  }
  return item.title ?? "";
}

/**
 * The thing that waits, as the row's first cell holds it: its name, and
 * for a proposal, after " · ", the words of what it is about, so that two
 * proposals of one command read apart. A proposal with no thing holds its
 * phrase alone.
 */
function What({ kind, item }: { kind: Kind; item: Item }) {
  return (
    <>
      {what(kind, item)}
      {kind === "proposal" && item.thing !== null && (
        <>
          {BETWEEN}
          <ThingWords thing={item.thing} />
        </>
      )}
    </>
  );
}

/** What is to be known of an item beside what it is. A line of bills says
 * what its bills come to, and nothing more: no vendor and no day. A line
 * of violations says nothing more than its count. */
function Detail({ kind, item }: { kind: Kind; item: Item }) {
  switch (kind) {
    case "proposal":
      return <>Proposed by {item.agent}</>;
    case "invoice_email":
      if (item.reason === null) {
        return <>Not coded yet</>;
      }
      return (
        // A reason is the stored text, framed as the inbox frames it. It
        // stands in an element of its own and is shown character for
        // character, as text: nothing here changes its case, its end or
        // its words.
        <>
          {EMAIL.needs_person.text}:{" "}
          <span className="work-reason">{item.reason}</span>
        </>
      );
    case "bill_to_approve":
    case "bill_to_pay":
    case "vendor_submission":
      // The line's total, which the server summed: the page adds nothing.
      // An invoice a vendor sent is named by the vendor, and holds its
      // amount there.
      return item.total_cents === null ? null : (
        <span className="nowrap">{amountInWords(item.total_cents)}</span>
      );
    case "bank_to_reconcile": {
      const state = RECONCILIATION[item.reconciliation ?? "none"];
      return (
        <>
          {monthInWords(item.period ?? "")}{" "}
          <span className={pillClass(state)}>{state.text}</span>
        </>
      );
    }
    case "month_to_close":
      return <>Every bank account is reconciled</>;
    case "packet_to_make":
      return <>Closed, with no packet</>;
    case "violation_to_notice":
      // A line of violations holds its count, which names it, and nothing
      // else: no total and no day.
      return null;
    case "photograph_to_look_at":
      // A line of photographs holds its count and its round's day, which
      // name it, and nothing else.
      return null;
    case "owner_email":
      // An owner's email holds its subject, which names it, and the day
      // it was received: nothing more is to be known of it here.
      return null;
    case "owner_question":
      // A question holds its home, which names it, and the day it was asked.
      return null;
    case "architectural_request":
      // A request holds its home, which names it, the day it was sent and
      // the day to decide it by.
      return null;
    case "bill_to_check":
      // A line of bills to check holds its count, which names it, and
      // nothing else: no vendor, no total and no day.
      return null;
  }
}

/** What stands before the day an item is due by. */
function dueWords(kind: Kind): string {
  switch (kind) {
    case "bill_to_approve":
    case "bill_to_pay":
      return "First due";
    case "architectural_request":
      return "Decide by";
    default:
      return "Return by";
  }
}

/**
 * What a row's third cell, the day's, holds. An item with no `due` is
 * drawn as it was: the day of the item, and nothing for a line of bills.
 *
 * An item that is due by a day (docs/specs/w1-when-it-is-due.md) says so
 * under that, each part a block of its own: a line of bills "First due"
 * and the day its first bill is due; the proposal of a questionnaire's
 * draft the day it was proposed and, under it, "Return by" and the
 * questionnaire's day; an architectural request the day it was sent and, under it,
 * "Decide by" and that day; and under each the amber pill
 * `web/src/states.ts` gives, where the reader's own day `on` is after
 * that day. An item on Work waits, so the state is asked with `waits`
 * true. On a line of bills the pill says that the bill due first is
 * overdue, and no more: the line counts nothing overdue and does not say
 * whether that day is stored or the default.
 */
function DayCell({ kind, item, on }: { kind: Kind; item: Item; on: string }) {
  if (kind === "photograph_to_look_at") {
    // The day a line of photographs carries is its round's, and is
    // written in the line's name: it stands in no other cell of the row.
    return null;
  }
  const day = item.date === null ? "" : dayInWords(item.date);
  if (item.due === null || item.due === undefined) {
    return <>{day}</>;
  }
  const mark = dueState(item.due, on, true);
  return (
    <>
      {day !== "" && (
        <span className="day-line">
          <span className="nowrap">{day}</span>
        </span>
      )}
      {/* The words and the day each stay whole, and the line may break
          between the two: the cell keeps its width. */}
      <span className="day-line">
        <span className="nowrap">{dueWords(kind)}</span>{" "}
        <span className="nowrap">{dayInWords(item.due)}</span>
      </span>
      {mark !== null && <span className={pillClass(mark)}>{mark.text}</span>}
    </>
  );
}

/**
 * Each item with a key of its own. An item has no id, so the key is what
 * the item says, followed by how many items before it said the same.
 */
function keyed(items: Item[]): { key: string; item: Item }[] {
  const seen = new Map<string, number>();
  return items.map((item) => {
    const said = JSON.stringify(item);
    const before = seen.get(said) ?? 0;
    seen.set(said, before + 1);
    return { key: `${said}|${before}`, item };
  });
}

function KindCard({ kind }: { kind: KindOfWork }) {
  // What the card does not show: the kind's count less what its rows stand
  // for. A card of bills holds every line, so it never has any.
  const shown = kind.items.reduce((sum, item) => sum + item.count, 0);
  const more = kind.count - shown;
  // The reader's own day, as the card is drawn: what a mark is of.
  const on = today();
  return (
    <div className="table-card">
      <table className="work">
        <caption>
          {KIND_WORDS[kind.kind].heading}{" "}
          <span className="count">{kind.count}</span>
        </caption>
        <tbody>
          {keyed(kind.items).map(({ key, item }) => {
            const name = <What kind={kind.kind} item={item} />;
            const address = addressOf(item.target);
            return (
              <tr key={key}>
                <th scope="row" className="row-heading work-what">
                  {address === null ? (
                    // A proposal no page decides: its name and what it is
                    // about, and no link.
                    name
                  ) : (
                    <Link className="row-link" to={address}>
                      {name}
                    </Link>
                  )}
                </th>
                <td>
                  <Detail kind={kind.kind} item={item} />
                </td>
                <td>
                  <DayCell kind={kind.kind} item={item} on={on} />
                </td>
                <td>{item.association?.name ?? ""}</td>
              </tr>
            );
          })}
          {more > 0 && (
            <tr className="more">
              <td colSpan={4}>and {more} more</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export function Work() {
  const [searchParams] = useSearchParams();
  // One association's work, when the address names one; the scope is then
  // not looked at.
  const associationId = searchParams.get("association_id") ?? undefined;
  const asked =
    associationId === undefined
      ? scopeOf(searchParams.get("scope"))
      : undefined;
  // One kind's card alone, when the address names a kind. The kind is not
  // sent: the page asks what it asks without it.
  const onlyKind = kindOf(searchParams.get("kind"));

  const queue = useQuery({
    queryKey: ["work-queue", associationId ?? "", asked ?? "default"],
    queryFn: async (): Promise<Queue> => {
      const { data, response } = await api.GET("/api/work/queue", {
        params: { query: { scope: asked, association_id: associationId } },
      });
      if (!data) {
        throw new Error(`GET /api/work/queue answered ${response.status}`);
      }
      return data;
    },
  });

  return (
    <section>
      <h1>Work</h1>
      {links()}
      {content()}
    </section>
  );

  /** The links under the title: the two of the scope, or for one
   * association the way back to all the work; and for one kind the way
   * back to the whole of the list the page shows a part of. */
  function links() {
    if (associationId !== undefined) {
      return (
        <p className="page-links">
          <Link to="/work">All work</Link>
        </p>
      );
    }
    if (onlyKind === undefined) {
      return <ScopeLinks path="/work" used={queue.data?.scope} />;
    }
    // The same address without the kind.
    const rest = new URLSearchParams(searchParams);
    rest.delete("kind");
    const search = rest.toString();
    return (
      <>
        <ScopeLinks path="/work" used={queue.data?.scope} kind={onlyKind} />
        <p className="page-links">
          <Link to={search === "" ? "/work" : `/work?${search}`}>All work</Link>
        </p>
      </>
    );
  }

  function content() {
    if (queue.isPending) {
      return <p className="status">Loading the work…</p>;
    }
    if (queue.isError) {
      return (
        <p className="error" role="alert">
          Could not load the work.{" "}
          <button type="button" onClick={() => queue.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const { association, kinds } = queue.data;
    const withItems = kinds.filter(
      (kind) =>
        kind.count > 0 && (onlyKind === undefined || kind.kind === onlyKind),
    );
    return (
      <>
        {association !== null && (
          <h2 className="association-name">{association.name}</h2>
        )}
        {withItems.length === 0 ? (
          <p className="status">Nothing waits.</p>
        ) : (
          withItems.map((kind) => <KindCard key={kind.kind} kind={kind} />)
        )}
      </>
    );
  }
}
