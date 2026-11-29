// What boards commonly review, on the Board packets page
// (docs/specs/b1-the-boards-monthly-list.md): for a closed month, eight
// things a board commonly reviews, where each one is in the product, and
// whether the month's latest packet holds it.
//
// The section states what the product holds. It gives no advice and states
// no duty, and says so in plain words. Its answers are words in a cell and
// no pill. It holds no form: its one field chooses what is shown and sends
// nothing.
//
// It asks two things: the bank accounts, once as it is drawn, and the
// latest packet of the month shown, where the month has one. Each answer is
// kept under the key its own page has, as that page keeps it. What a packet
// holds never changes, so a packet this page holds is not asked for again.
// What a packet holds is read by `packetHolds.ts`, and by nothing here.
import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useId } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { monthInWords } from "../dates";
import { packetPath, packetsKey } from "./BoardPackets";
import { type Held, packetHolds, type Thing } from "./packetHolds";

type Period = components["schemas"]["PeriodOut"];
type PacketItem = components["schemas"]["BoardPacketItemOut"];
type Packet = components["schemas"]["BoardPacketOut"];
type BankAccount = components["schemas"]["BankAccountOut"];

// The words of the three answers.
const HELD_WORDS: Record<Held, string> = {
  in: "In the packet",
  part: "In part",
  not: "Not in the packet",
};

/** What a packet of version 1 holds of the check register, under "In part". */
const IN_PART_LINE =
  "The packet lists the payments made to vendors. It does not list a bank's fee or a transfer between the funds.";

/** Where the bank's statements are, since the product keeps no document. */
const BANK_STATEMENTS_LINE =
  "Not held as a document. The lines of each statement, as they were taken in, stand under its reconciliation on the Bank page.";

/** One row of the list: what a board commonly reviews, and where it is. */
type Row = { thing: Thing; reviews: string; inProduct: ReactNode };

/** The rows of the list for one month, with the product's own addresses. */
function rowsFor(
  associationId: string,
  month: string,
  bankAccounts: BankAccount[],
): Row[] {
  const statement = (view: string) =>
    `/associations/${associationId}/statements?period=${month}&view=${view}`;
  // The reconciliation of the bank account behind a fund's cash account.
  const reconciliation = (fund: "operating" | "reserve"): ReactNode => {
    const account = bankAccounts.find((one) => one.fund.code === fund);
    if (account === undefined) {
      return `No bank account is opened for the ${fund} fund.`;
    }
    return (
      <Link
        to={`/associations/${associationId}/bank?account=${account.id}&period=${month}`}
      >
        Bank reconciliation: {account.name}
      </Link>
    );
  };
  return [
    {
      thing: "operating-reconciliation",
      reviews: "Reconciliation of the operating account",
      inProduct: reconciliation("operating"),
    },
    {
      thing: "reserve-reconciliation",
      reviews: "Reconciliation of the reserve account",
      inProduct: reconciliation("reserve"),
    },
    {
      thing: "budget",
      reviews: "Actual income and expenses against the budget",
      inProduct: (
        <Link to={statement("income-statement")}>Income statement</Link>
      ),
    },
    {
      thing: "bank-statements",
      reviews: "The bank's statements",
      inProduct: BANK_STATEMENTS_LINE,
    },
    {
      thing: "income-statement",
      reviews: "Income and expense statement",
      inProduct: (
        <Link to={statement("income-statement")}>Income statement</Link>
      ),
    },
    {
      thing: "check-register",
      reviews: "Check register",
      inProduct: <Link to={statement("check-register")}>Check register</Link>,
    },
    {
      thing: "general-ledger",
      reviews: "General ledger",
      inProduct: <Link to={statement("general-ledger")}>General ledger</Link>,
    },
    {
      thing: "owners-behind",
      reviews: "Owners who are behind",
      inProduct: (
        <Link to={statement("receivables")}>Owners' balances by age</Link>
      ),
    },
  ];
}

export function BoardList({
  associationId,
  closed,
  items,
}: {
  associationId: string;
  /** The association's closed months, the latest first: at least one. */
  closed: Period[];
  /** The packets the page holds, the highest version of a month first. */
  items: PacketItem[];
}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const headingId = useId();

  // The month shown: the one the address names if it is a closed month,
  // and else the latest closed month.
  const asked = searchParams.get("period");
  const month =
    asked !== null && closed.some((period) => period.label === asked)
      ? asked
      : (closed[0]?.label ?? "");
  // The latest packet of the month: the first of that month in the list
  // the page holds.
  const latest = items.find((item) => item.period.label === month);

  // The bank accounts, kept as the Bank page keeps them: the answer's
  // items, or null for an association with no ledger.
  const accounts = useQuery({
    queryKey: ["bank-accounts", associationId],
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/bank-accounts",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data.items;
      }
      if (response.status === 404) {
        return null;
      }
      throw new Error(`GET bank-accounts answered ${response.status}`);
    },
  });
  // The latest packet, kept as a packet's page keeps it: the packet, or
  // null for a 404. What a packet holds never changes, so this read is
  // never stale: a packet the page holds is not asked for again.
  const packetId = latest?.id ?? "";
  const packet = useQuery({
    queryKey: [...packetsKey(associationId), packetId],
    enabled: packetId !== "",
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: async (): Promise<Packet | null> => {
      const { data, response } = await api.GET(
        "/api/board-packets/{board_packet_id}",
        { params: { path: { board_packet_id: packetId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        return null;
      }
      throw new Error(`GET board-packet answered ${response.status}`);
    },
  });

  /** A change of the field puts the month in the address, as a new step of
   * the history, and leaves every other parameter as it is. */
  function choose(label: string) {
    const next = new URLSearchParams(searchParams);
    next.set("period", label);
    setSearchParams(next);
  }

  return (
    <section className="board-list" aria-labelledby={headingId}>
      <h2 id={headingId}>What boards commonly review</h2>
      <p className="board-list-note">
        Things boards commonly review each month, drawn from public guidance for
        community associations, with where each one is in the product for the
        month chosen and whether that month's latest packet holds it.
      </p>
      <p className="board-list-note">
        This is not a statement of what any law or any association's documents
        ask for. A board's own counsel and documents decide that.
      </p>
      <label>
        List for
        <select value={month} onChange={(event) => choose(event.target.value)}>
          {closed.map((period) => (
            <option key={period.label} value={period.label}>
              {monthInWords(period.label)}
            </option>
          ))}
        </select>
      </label>
      {list()}
    </section>
  );

  /** The line about the packet and the table, or what stands in their
   * place while a read is on its way and when one failed. */
  function list() {
    const wanted = packetId !== "";
    // A null of either is a failed read of the list, and a read that
    // failed wins over one that is still on its way.
    if (
      accounts.isError ||
      accounts.data === null ||
      (wanted && (packet.isError || packet.data === null))
    ) {
      return (
        <p className="error" role="alert">
          Could not load the list.{" "}
          <button
            type="button"
            disabled={accounts.isFetching || packet.isFetching}
            onClick={() => {
              accounts.refetch();
              if (wanted) {
                packet.refetch();
              }
            }}
          >
            Read the list again
          </button>
        </p>
      );
    }
    if (accounts.data === undefined || (wanted && packet.data === undefined)) {
      return <p className="status">Loading the list…</p>;
    }
    const words = monthInWords(month);
    const read = wanted ? packet.data : undefined;
    // What the packet holds, by the rule of its content version; null
    // where the month has no packet or the page has no rule for its form.
    const holds =
      read === undefined || read === null
        ? null
        : packetHolds(read.content_version, read.content);
    return (
      <>
        <p className="board-list-packet">{packetLine(words, holds !== null)}</p>
        <div className="table-card">
          <table aria-labelledby={headingId}>
            <thead>
              <tr>
                <th scope="col">A board commonly reviews</th>
                <th scope="col">In the product</th>
                {holds !== null && <th scope="col">In the packet</th>}
              </tr>
            </thead>
            <tbody>
              {rowsFor(associationId, month, accounts.data).map((row) => (
                <tr key={row.thing}>
                  <td>{row.reviews}</td>
                  <td className="board-list-where">{row.inProduct}</td>
                  {holds !== null && (
                    <td className="board-list-held">
                      {HELD_WORDS[holds[row.thing]]}
                      {holds[row.thing] === "part" && (
                        <>
                          {" "}
                          <span className="board-list-more">
                            {IN_PART_LINE}
                          </span>
                        </>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    );
  }

  /** The one line about the month's packet. */
  function packetLine(words: string, known: boolean): ReactNode {
    if (latest === undefined) {
      return `${words} has no packet yet.`;
    }
    if (!known) {
      return `The latest packet of ${words} is of a form this page does not know, so the list does not say what it holds.`;
    }
    return (
      <>
        Latest packet:{" "}
        <Link to={packetPath(associationId, latest.id)}>
          {words}, version {latest.version}
        </Link>
      </>
    );
  }
}
