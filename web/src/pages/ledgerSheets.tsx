// The check register and the general ledger of one month, as the Statements
// page draws them on its fifth and its sixth tab
// (docs/specs/b1-the-boards-monthly-list.md).
//
// Both are sheets of the money pages, drawn with what `statementSheets.tsx`
// has: a heading with its lines, a fund's section, a figure's cell and the
// rule of a row of totals. Every amount is written by `tableCents`, and no
// cell holds a sign of a currency. The page adds nothing and takes nothing
// away: every count, every total and every balance is the server's.
//
// No packet is drawn with these tables, and nothing the server sends is set
// as HTML. The words a file of comma-separated values shares with a table
// are made here once, and `reportCsv.ts` takes them from here.
import { Fragment } from "react";
import type { components } from "../api/schema";
import { dayInWords, monthInWords } from "../dates";
import { tableCents } from "../money";
import { methodText } from "./packetText";
import {
  CURRENCY_LINE,
  FigureCell,
  FundSection,
  linesOf,
  rowClass,
  SheetHead,
} from "./statementSheets";
import { entryText } from "./TrialBalance";

export type CheckRegisterData = components["schemas"]["CheckRegisterOut"];
type RegisterAccount = components["schemas"]["CheckRegisterAccountOut"];
type RegisterLine = components["schemas"]["CheckRegisterLineOut"];
export type GeneralLedgerData = components["schemas"]["GeneralLedgerOut"];
type LedgerFund = components["schemas"]["GeneralLedgerFundOut"];
type LedgerAccount = components["schemas"]["GeneralLedgerAccountOut"];

// --- The words a table and its file share --------------------------------------

/** The word of a row of totals, in both reports. */
export const TOTAL = "Total";
/** The words of an account's two balances in the general ledger. */
export const OPENING_BALANCE = "Opening balance";
export const CLOSING_BALANCE = "Closing balance";

// What took the money out, where it was no payment to a vendor: by the
// kind of the entry. A kind is never shown as stored.
const KIND_WORDS = new Map([
  ["bank_item", "Bank fee"],
  ["interfund_transfer", "Transfer between funds"],
  ["general", "Journal entry"],
  ["reversal", "Reversal"],
]);
const OTHER_ENTRY = "Other entry";

/** How the money left: a payment's method, or what the entry was. */
export function paidByText(line: RegisterLine): string {
  if (line.method !== null) {
    return methodText(line.method);
  }
  return KIND_WORDS.get(line.kind) ?? OTHER_ENTRY;
}

/** A check's number as its digits, or a bank transfer's reference; empty
 * where the line has neither. */
export function numberText(line: RegisterLine): string {
  if (line.check_number !== null) {
    return String(line.check_number);
  }
  return line.reference ?? "";
}

/** What the money was for: the bill's description for a payment to a
 * vendor, and the entry's memo otherwise. */
export function forText(line: RegisterLine): string {
  return line.description ?? line.memo;
}

/** The fund of a cash account and, after a middle dot, the bank account
 * behind it where one is opened. */
export function fundLine(account: RegisterAccount): string {
  return account.bank_account === null
    ? account.fund.name
    : `${account.fund.name} · ${account.bank_account.name}`;
}

/** A count of payments with its noun, one in the singular. */
function paymentsText(count: number): string {
  return count === 1
    ? "1 payment"
    : `${count.toLocaleString("en-US")} payments`;
}

/** The lines under a report's heading: its month, and the currency. */
function monthLines(data: CheckRegisterData | GeneralLedgerData): string[] {
  return linesOf(data.period, [
    `For ${monthInWords(data.period.label)}`,
    CURRENCY_LINE,
  ]);
}

// --- The check register --------------------------------------------------------

function RegisterTable({ account }: { account: RegisterAccount }) {
  return (
    <table className="sheet" aria-label={account.account.name}>
      <thead>
        <tr>
          <th scope="col">Day</th>
          <th scope="col">Paid by</th>
          <th scope="col">Number or reference</th>
          <th scope="col">Paid to</th>
          <th scope="col">Invoice</th>
          <th scope="col">For</th>
          <th scope="col" className="number">
            Amount
          </th>
        </tr>
      </thead>
      <tbody>
        {account.lines.map((line) => (
          <tr key={line.id}>
            <td>{dayInWords(line.entry_date)}</td>
            <td>{paidByText(line)}</td>
            <td>{numberText(line)}</td>
            <td>{line.payee?.name ?? ""}</td>
            <td>{line.invoice_number ?? ""}</td>
            <td className="sheet-text">{forText(line)}</td>
            <FigureCell text={tableCents(line.amount_cents)} />
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr className={rowClass("double", true)}>
          <td />
          <td>{TOTAL}</td>
          <td />
          <td />
          <td />
          <td />
          {/* The server's total: the page adds nothing. */}
          <FigureCell
            text={
              account.total_cents === null
                ? ""
                : tableCents(account.total_cents)
            }
          />
        </tr>
      </tfoot>
    </table>
  );
}

/**
 * The check register: the money that left each cash account in the month,
 * one section for each account, the operating fund's first.
 */
export function CheckRegister({ data }: { data: CheckRegisterData }) {
  return (
    <>
      <SheetHead title="Check register" lines={monthLines(data)} />
      {data.complete ? (
        data.accounts.map((account) => (
          <FundSection key={account.account.code} name={account.account.name}>
            <p className="statement-note">{fundLine(account)}</p>
            {account.lines.length === 0 ? (
              <p className="statement-note">No payment in this month.</p>
            ) : (
              <>
                {account.count !== null && (
                  <p className="statement-note">
                    {paymentsText(account.count)}
                  </p>
                )}
                <RegisterTable account={account} />
              </>
            )}
          </FundSection>
        ))
      ) : (
        <p className="statement-note">
          This month holds more than {data.max_lines.toLocaleString("en-US")}{" "}
          payments, which is more than this page shows.
        </p>
      )}
    </>
  );
}

// --- The general ledger --------------------------------------------------------

/**
 * A balance, as the Trial balance writes an opening balance: the figure, a
 * space, and its side. A balance of nothing is the dash alone.
 */
function balanceText(debitCents: number, creditCents: number): string {
  if (debitCents !== 0) {
    return `${tableCents(debitCents)} Dr`;
  }
  if (creditCents !== 0) {
    return `${tableCents(creditCents)} Cr`;
  }
  return tableCents(0);
}

/** A row that holds a balance and nothing else: its words under Entry. */
function BalanceRow({
  words,
  debitCents,
  creditCents,
}: {
  words: string;
  debitCents: number;
  creditCents: number;
}) {
  return (
    <tr>
      <td />
      <td>{words}</td>
      <td />
      <td className="number" />
      <td className="number" />
      <td className="number">{balanceText(debitCents, creditCents)}</td>
    </tr>
  );
}

/** A row of totals: the word under Entry, and the two figures. */
function TotalCells({
  debitCents,
  creditCents,
}: {
  debitCents: number;
  creditCents: number;
}) {
  return (
    <>
      <td />
      <td>{TOTAL}</td>
      <td />
      <FigureCell text={tableCents(debitCents)} />
      <FigureCell text={tableCents(creditCents)} />
      <td className="number" />
    </>
  );
}

/** One account of the general ledger: a group of rows. */
function AccountRows({ account }: { account: LedgerAccount }) {
  return (
    <>
      <tr className="sheet-section">
        <th colSpan={6} scope="colgroup">
          {account.code} {account.name}
        </th>
      </tr>
      <BalanceRow
        words={OPENING_BALANCE}
        debitCents={account.opening_debit_cents}
        creditCents={account.opening_credit_cents}
      />
      {account.lines.map((line) => (
        <tr key={line.id}>
          <td>{dayInWords(line.entry_date)}</td>
          <td className="sheet-text">{entryText(line)}</td>
          <td>{line.posted_by}</td>
          {/* The amount stands under its side, and the other cell is
              empty: the column has no figure for the line. */}
          <FigureCell
            text={line.debit_cents === 0 ? "" : tableCents(line.debit_cents)}
          />
          <FigureCell
            text={line.credit_cents === 0 ? "" : tableCents(line.credit_cents)}
          />
          <td className="number" />
        </tr>
      ))}
      <tr className={rowClass("single")}>
        <TotalCells
          debitCents={account.debit_cents}
          creditCents={account.credit_cents}
        />
      </tr>
      <BalanceRow
        words={CLOSING_BALANCE}
        debitCents={account.closing_debit_cents}
        creditCents={account.closing_credit_cents}
      />
    </>
  );
}

function LedgerFundTable({ fund }: { fund: LedgerFund }) {
  return (
    <FundSection name={fund.name}>
      <table className="sheet" aria-label={fund.name}>
        <thead>
          <tr>
            <th scope="col">Day</th>
            <th scope="col">Entry</th>
            <th scope="col">Posted by</th>
            <th scope="col" className="number">
              Debit
            </th>
            <th scope="col" className="number">
              Credit
            </th>
            <th scope="col" className="number">
              Balance
            </th>
          </tr>
        </thead>
        <tbody>
          {fund.accounts.map((account) => (
            <Fragment key={account.code}>
              <AccountRows account={account} />
            </Fragment>
          ))}
        </tbody>
        <tfoot>
          <tr className={rowClass("double", true)}>
            <TotalCells
              debitCents={fund.debit_cents}
              creditCents={fund.credit_cents}
            />
          </tr>
        </tfoot>
      </table>
    </FundSection>
  );
}

/**
 * The general ledger: every account of the chart with its month, one
 * section and one table for each fund.
 */
export function GeneralLedger({ data }: { data: GeneralLedgerData }) {
  return (
    <>
      <SheetHead title="General ledger" lines={monthLines(data)} />
      {data.complete ? (
        data.funds.map((fund) => (
          <LedgerFundTable key={fund.code} fund={fund} />
        ))
      ) : (
        <p className="statement-note">
          This month holds more than {data.max_lines.toLocaleString("en-US")}{" "}
          lines, which is more than this page shows. An account's balances and
          its lines are on the Trial balance page.
        </p>
      )}
    </>
  );
}
