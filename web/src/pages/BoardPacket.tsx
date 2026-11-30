import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useId } from "react";
import { Link, useParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import { useSession } from "../session";
import { packetPath, packetsKey } from "./BoardPackets";
import {
  amountText,
  makerText,
  methodText,
  monthInWords,
  savedActorText,
  utcDay,
} from "./packetText";
import {
  BalanceSheet,
  FundSection,
  IncomeStatement,
  Payables,
  Receivables,
} from "./statementTables";

type Packet = components["schemas"]["BoardPacketOut"];
type Summary = components["schemas"]["PacketSummaryOut"];
type BankAccount = components["schemas"]["PacketBankAccountOut"];
type Payment = components["schemas"]["PacketPaymentOut"];

/**
 * One section of the packet: a region named by its heading. On paper each
 * starts a new page, but for the note, which follows the cover.
 */
function PacketSection({
  title,
  note = false,
  children,
}: {
  title: string;
  note?: boolean;
  children: ReactNode;
}) {
  const headingId = useId();
  return (
    <section
      className={note ? "packet-section packet-note-section" : "packet-section"}
      aria-labelledby={headingId}
    >
      <h2 id={headingId}>{title}</h2>
      {children}
    </section>
  );
}

/** The cover: whose packet it is, for which month, and which version. */
function Cover({
  packet,
  associationId,
  companyName,
}: {
  packet: Packet;
  associationId: string;
  companyName: string;
}) {
  return (
    <header className="packet-cover">
      {/* The name as the content saved it, not as it reads today. */}
      <h1>{packet.content.balance_sheet.association.name}</h1>
      <p className="packet-title">Board packet</p>
      <p>{monthInWords(packet.period.label)}</p>
      {/* The maker's label of the day the packet is opened: the name where
          one is set, as the server sent it. */}
      <p>
        Prepared on {utcDay(packet.made_at)} by {makerText(packet.made_by)}
      </p>
      <p>{companyName}</p>
      <p>
        Version {packet.version} of {packet.latest_version}
      </p>
      {packet.latest_id !== packet.id && (
        <p className="newer-version">
          A newer version of this packet exists.{" "}
          <Link to={packetPath(associationId, packet.latest_id)}>
            Open the latest version
          </Link>
        </p>
      )}
    </header>
  );
}

// The rows of the first summary table: a heading, and each fund's figure.
// A budget that is missing has no figure.
const FUND_ROWS: {
  label: string;
  cents: (fund: Summary["funds"][number]) => number | null;
}[] = [
  { label: "Cash", cents: (fund) => fund.cash_cents },
  {
    label: "Result of the month",
    cents: (fund) => fund.net_income_month_cents,
  },
  {
    label: "Result of the year so far",
    cents: (fund) => fund.net_income_ytd_cents,
  },
  {
    label: "Budgeted result of the year so far",
    cents: (fund) => fund.budget_net_ytd_cents,
  },
  { label: "Fund balance", cents: (fund) => fund.fund_balance_cents },
];

function SummaryTables({ summary }: { summary: Summary }) {
  const { owners, vendors, payments, bank } = summary;
  // A count is written as a number, 0 included; an amount of zero is
  // written out.
  const rows: [string, string][] = [
    ["Units that owe", String(owners.units_owing)],
    ["Owed by owners", amountText(owners.owed_cents)],
    ["Owed by owners over 90 days", amountText(owners.over_90_cents)],
    ["Units in credit", String(owners.units_in_credit)],
    ["Paid ahead by owners", amountText(owners.prepaid_cents)],
    ["Vendors owed", String(vendors.vendors_owed)],
    ["Owed to vendors", amountText(vendors.owed_cents)],
    ["Owed to vendors over 90 days", amountText(vendors.over_90_cents)],
    ["Payments made", String(payments.count)],
    ["Total of payments", amountText(payments.total_cents)],
    ["Bank accounts reconciled", String(bank.accounts)],
  ];
  return (
    <>
      <table className="statement packet-summary" aria-label="Summary by fund">
        <thead>
          <tr>
            <td />
            {summary.funds.map((fund) => (
              <th key={fund.code} scope="col" className="number">
                {fund.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {FUND_ROWS.map((row) => (
            <tr key={row.label}>
              <th scope="row" className="row-heading">
                {row.label}
              </th>
              {summary.funds.map((fund) => {
                const cents = row.cents(fund);
                return (
                  <td key={fund.code} className="number">
                    {cents === null ? "" : amountText(cents)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <table
        className="statement packet-summary"
        aria-label="Summary of owners, vendors, payments and bank"
      >
        <tbody>
          {rows.map(([label, value]) => (
            <tr key={label}>
              <th scope="row" className="row-heading">
                {label}
              </th>
              <td className="number">{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/**
 * Each bank account's reconciliation, in totals. A packet is made for a
 * closed month, so every account has a statement and a reconciliation with
 * a difference of zero: there is no other state to show. The single
 * deposits and payments are in the saved content and are not listed.
 */
function BankReconciliations({ accounts }: { accounts: BankAccount[] }) {
  if (accounts.length === 0) {
    return (
      <p className="statement-note">This association has no bank account.</p>
    );
  }
  return accounts.map((account) => {
    const name = account.bank_account.name;
    const rows: [string, number][] = [
      ["Statement closing balance", account.statement.closing_balance_cents],
      ["Deposits in transit", account.deposits_in_transit.total_cents],
      ["Outstanding payments", account.outstanding_payments.total_cents],
      ["Books' balance", account.ledger_balance_cents],
    ];
    return (
      <FundSection key={account.bank_account.id} name={name}>
        <p className="statement-scope">Fund: {account.fund.name}</p>
        <table className="statement" aria-label={name}>
          <tbody>
            {rows.map(([label, cents]) => (
              <tr key={label}>
                <th scope="row" className="row-heading">
                  {label}
                </th>
                <td className="number">{amountText(cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="in-balance">In balance</p>
        {/* Who reconciled, as the content saved it: the email the person
            had when the packet was made, and no label of today. */}
        <p className="statement-note">
          Reconciled on {utcDay(account.reconciliation.reconciled_at)} by{" "}
          {savedActorText(account.reconciliation.by)}
        </p>
      </FundSection>
    );
  });
}

/** "1 payment" or "37 payments", and their total. */
function paymentsText(count: number, cents: number): string {
  return `${count} ${count === 1 ? "payment" : "payments"}, ${amountText(cents)}`;
}

function PaymentsMade({ payments }: { payments: Payment[] }) {
  if (payments.length === 0) {
    return <p className="statement-note">No payment was made in the month.</p>;
  }
  // One line for each fund that made a payment, in fund code order.
  const funds = new Map<
    string,
    { name: string; count: number; cents: number }
  >();
  for (const payment of payments) {
    const fund = funds.get(payment.fund.code) ?? {
      name: payment.fund.name,
      count: 0,
      cents: 0,
    };
    fund.count += 1;
    fund.cents += payment.amount_cents;
    funds.set(payment.fund.code, fund);
  }
  const codes = [...funds.keys()].sort();
  const total = payments.reduce(
    (sum, payment) => sum + payment.amount_cents,
    0,
  );
  return (
    <>
      <table className="statement" aria-label="Payments made">
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">Vendor</th>
            <th scope="col">Invoice</th>
            <th scope="col">Fund</th>
            <th scope="col">Method</th>
            <th scope="col">Number or reference</th>
            <th scope="col" className="number">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {payments.map((payment) => (
            // A vendor uses an invoice number once, and a bill is paid once.
            <tr key={`${payment.vendor.id}|${payment.invoice_number}`}>
              <td>{payment.paid_date}</td>
              <td>{payment.vendor.name}</td>
              <td>{payment.invoice_number}</td>
              <td>{payment.fund.name}</td>
              <td>{methodText(payment.method)}</td>
              {/* A check's number is its digits, with no separator. */}
              <td>
                {payment.check_number === null
                  ? (payment.reference ?? "")
                  : String(payment.check_number)}
              </td>
              <td className="number">{formatCents(payment.amount_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {codes.map((code) => {
        const fund = funds.get(code);
        return (
          fund && (
            <p key={code} className="statement-note">
              {fund.name}: {paymentsText(fund.count, fund.cents)}
            </p>
          )
        );
      })}
      <p className="statement-note">
        All funds: {paymentsText(payments.length, total)}
      </p>
    </>
  );
}

export function BoardPacket() {
  const { associationId = "", packetId = "" } = useParams();
  const session = useSession();

  const packet = useQuery({
    queryKey: [...packetsKey(associationId), packetId],
    queryFn: async (): Promise<Packet | null> => {
      const { data, response } = await api.GET(
        "/api/board-packets/{board_packet_id}",
        { params: { path: { board_packet_id: packetId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not an error: there is no such packet.
        return null;
      }
      throw new Error(`GET board-packet answered ${response.status}`);
    },
  });

  // A packet is read on its own and printed: this one link leads back to
  // its list.
  const links = (
    <p className="page-links">
      <Link to={`/associations/${associationId}/board-packets`}>
        Board packets
      </Link>
    </p>
  );

  /** The page while there is no packet to show: its heading, the link
   * back, and what is the matter. */
  function without(status: ReactNode) {
    return (
      <section className="board-packet">
        <h1>Board packet</h1>
        {links}
        {status}
      </section>
    );
  }

  if (packet.isPending) {
    return without(<p className="status">Loading packet…</p>);
  }
  if (packet.isError) {
    return without(
      <p className="error" role="alert">
        Could not load the packet.{" "}
        <button type="button" onClick={() => packet.refetch()}>
          Try again
        </button>
      </p>,
    );
  }
  const data = packet.data;
  // A packet of another association than the address names is not shown
  // under that address.
  if (data === null || data.association.id !== associationId) {
    return without(<p className="status">No such packet.</p>);
  }
  const content = data.content;
  return (
    <section className="board-packet">
      {links}
      <button
        type="button"
        className="print-button"
        onClick={() => window.print()}
      >
        Print
      </button>
      <Cover
        packet={data}
        associationId={associationId}
        companyName={session.data?.company.name ?? ""}
      />
      {data.note !== null && (
        <PacketSection title="Manager's note" note>
          {/* Text, as it was written: never set as HTML. */}
          <p className="packet-note">{data.note}</p>
        </PacketSection>
      )}
      <PacketSection title="Summary">
        <SummaryTables summary={content.summary} />
      </PacketSection>
      <PacketSection title="Balance sheet">
        <BalanceSheet data={content.balance_sheet} />
      </PacketSection>
      <PacketSection title="Income statement against the budget">
        <IncomeStatement data={content.income_statement} />
      </PacketSection>
      <PacketSection title="Owners who owe">
        <Receivables data={content.receivables_aging} owingOnly />
      </PacketSection>
      <PacketSection title="Unpaid bills">
        <Payables data={content.payables_aging} />
      </PacketSection>
      <PacketSection title="Bank reconciliations">
        <BankReconciliations accounts={content.bank_accounts} />
      </PacketSection>
      <PacketSection title="Payments made">
        <PaymentsMade payments={content.payments} />
      </PacketSection>
    </section>
  );
}
