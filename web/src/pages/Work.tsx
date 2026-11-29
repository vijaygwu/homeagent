// What waits for a person, by kind (docs/specs/m2-2-work-in-view.md): a
// staff member's own work, everybody's, or one association's. It reads
// GET /api/work/queue and writes nothing. An item arrives as names and
// values; this page words it, with the words the other pages have: a
// command by its phrase, a state by the one table, a day and a month in
// words (docs/specs/u3-one-set-of-words.md).
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { commandPhrase } from "../commands";
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import { EMAIL, pillClass, RECONCILIATION } from "../states";
import { ScopeLinks, scopeOf } from "./Today";

type Queue = components["schemas"]["QueueOut"];
type KindOfWork = components["schemas"]["WorkKindOut"];
type Item = components["schemas"]["WorkItemOut"];
type Target = components["schemas"]["TargetOut"];
type Kind = KindOfWork["kind"];

// What a kind's card is headed by.
const KIND_TEXT: Record<Kind, string> = {
  proposal: "Proposals to decide",
  invoice_email: "Invoice emails for a person",
  bill_to_approve: "Bills to approve",
  bill_to_pay: "Bills to pay",
  bank_to_reconcile: "Bank accounts to reconcile",
  month_to_close: "Months ready to close",
  packet_to_make: "Packets to make",
};

/** The address of the page an item is worked on: one of eight, which the
 * pages read today. A draft that waits leads to the page where it is
 * decided: a questionnaire's to that questionnaire, a drafted report's to
 * the drafted reports of its association. */
export function addressOf(target: Target): string {
  const association = `/associations/${target.association_id}`;
  switch (target.page) {
    case "invoices":
      return "/invoices";
    case "audit":
      return "/audit";
    case "bills":
      return `${association}/bills?status=${target.status}`;
    case "bank":
      return `${association}/bank?account=${target.bank_account_id}&period=${target.period}`;
    case "trial-balance":
      return `${association}/trial-balance?period=${target.period}`;
    case "board-packets":
      return `${association}/board-packets`;
    case "questionnaire":
      return `/questionnaires/${target.questionnaire_id}`;
    case "board-reports":
      return `${association}/board-packets/reports`;
  }
}

/** What an item is. */
function what(kind: Kind, item: Item): string {
  if (kind === "month_to_close" || kind === "packet_to_make") {
    return monthInWords(item.period ?? "");
  }
  if (kind === "invoice_email") {
    return item.title ?? "(no subject)";
  }
  if (kind === "proposal") {
    // A proposal's title is its command's name: the page writes the
    // command's phrase, as a thing proposed, and never the name.
    return commandPhrase(item.title ?? "", "proposed");
  }
  return item.title ?? "";
}

/** What is to be known of an item beside what it is. */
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
      return (
        // Neither the number nor the amount is broken in two lines.
        <>
          <span className="nowrap">{item.invoice_number}</span>
          {" · "}
          <span className="nowrap">{formatCents(item.amount_cents ?? 0)}</span>
        </>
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
  }
}

/** The words of an item's link: its association, or the page it leads to
 * for an item of none. */
function linkText(item: Item): string {
  if (item.association !== null) {
    return item.association.name;
  }
  return item.target.page === "invoices" ? "Invoice inbox" : "Audit log";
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
  const more = kind.count - kind.items.length;
  return (
    <div className="table-card">
      <table className="work">
        <caption>
          {KIND_TEXT[kind.kind]} <span className="count">{kind.count}</span>
        </caption>
        <tbody>
          {keyed(kind.items).map(({ key, item }) => (
            <tr key={key}>
              <th scope="row" className="row-heading work-what">
                {what(kind.kind, item)}
              </th>
              <td>
                <Detail kind={kind.kind} item={item} />
              </td>
              <td>{dayInWords(item.date)}</td>
              <td>
                <Link className="row-link" to={addressOf(item.target)}>
                  {linkText(item)}
                </Link>
              </td>
            </tr>
          ))}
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
      {associationId === undefined ? (
        <ScopeLinks path="/work" used={queue.data?.scope} />
      ) : (
        <p className="page-links">
          <Link to="/work">All work</Link>
        </p>
      )}
      {content()}
    </section>
  );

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
    const withItems = kinds.filter((kind) => kind.count > 0);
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
