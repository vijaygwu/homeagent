// The check register and the general ledger on the Statements page
// (docs/specs/b1-the-boards-monthly-list.md, B1-13, B1-14 and the two
// reports' part of B1-11). Requests are stubbed: a request the test does
// not list fails the test by itself. No test makes a real file: a function
// of this file stands in the place of `saveFile` and keeps what it was
// handed.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { csvBytes } from "../csv";
import { json, renderAt, stubFetch } from "../test/helpers";
import { ASSOCIATION, ASSOCIATION_ID, period } from "../test/statements";
import { checkRegisterCsv, generalLedgerCsv } from "./reportCsv";
import { Statements } from "./Statements";

// What the page handed over, in the place of a real file; `fails` makes
// the hand-over throw.
const handed = vi.hoisted(() => ({
  files: [] as { name: string; bytes: Uint8Array }[],
  fails: false,
}));
vi.mock("../download", () => ({
  saveFile: (name: string, bytes: Uint8Array) => {
    if (handed.fails) {
      throw new Error("the browser refused the file");
    }
    handed.files.push({ name, bytes });
  },
}));
beforeEach(() => {
  handed.files.length = 0;
  handed.fails = false;
});

type RegisterData = components["schemas"]["CheckRegisterOut"];
type RegisterAccount = components["schemas"]["CheckRegisterAccountOut"];
type RegisterLine = components["schemas"]["CheckRegisterLineOut"];
type LedgerData = components["schemas"]["GeneralLedgerOut"];
type LedgerAccount = components["schemas"]["GeneralLedgerAccountOut"];
type Entry = components["schemas"]["AccountEntryOut"];

const PAGE = `/associations/${ASSOCIATION_ID}/statements`;
const BASE = `GET /api/associations/${ASSOCIATION_ID}`;
const PERIODS_ROUTE = `${BASE}/periods`;
const REGISTER_ROUTE = `${BASE}/check-register`;
const LEDGER_ROUTE = `${BASE}/general-ledger`;
const DASH = "–";

// January and February are closed and March is open.
const PERIODS = [
  period("2025-01", true),
  period("2025-02", true),
  period("2025-03", false),
];

function renderPage(path: string) {
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/statements"
        element={<Statements />}
      />
    </Routes>,
  );
}

function away(page: { unmount(): void }) {
  page.unmount();
  queryClient.clear();
}

/** The rows of a table's body and foot, as the texts of their cells. */
function rowTexts(table: HTMLElement): string[][] {
  return Array.from(table.querySelectorAll("tbody tr, tfoot tr"), (row) =>
    Array.from(row.children, (cell) => cell.textContent ?? ""),
  );
}

function headings(table: HTMLElement): string[] {
  return Array.from(
    table.querySelectorAll("thead th"),
    (cell) => cell.textContent ?? "",
  );
}

/** The heading of the report shown and the lines under it, in order. */
function headLines(): (string | null)[] {
  return Array.from(
    document.querySelectorAll(".statement-view > .sheet-head > *"),
    (line) => line.textContent,
  );
}

/** The row of the button, or null where the page draws none. */
function tools(): HTMLElement | null {
  return document.querySelector("div.table-tools");
}

function downloadButton(): HTMLElement | null {
  return screen.queryByRole("button", { name: "Download CSV" });
}

// --- The check register --------------------------------------------------------

function line(
  number: number,
  entryDate: string,
  kind: string,
  memo: string,
  amountCents: number,
  given: Partial<RegisterLine> = {},
): RegisterLine {
  return {
    id: `01960000-0000-7000-8000-0000000000${String(number).padStart(2, "0")}`,
    entry_date: entryDate,
    kind,
    method: null,
    check_number: null,
    reference: null,
    payee: null,
    invoice_number: null,
    description: null,
    memo,
    amount_cents: amountCents,
    ...given,
  };
}

function vendor(number: number, name: string) {
  return { id: `01960000-0000-7000-8000-0000000000c${number}`, name };
}

const OPERATING_ACCOUNT: RegisterAccount = {
  fund: { code: "operating", name: "Operating fund" },
  account: { code: "1000", name: "Operating cash" },
  bank_account: {
    id: "01960000-0000-7000-8000-0000000000b1",
    name: "Operating account",
  },
  count: 7,
  // The server's total, which is not the sum of the lines below: the page
  // shows it as it came.
  total_cents: 9999999,
  lines: [
    line(
      1,
      "2025-02-01",
      "vendor_payment",
      "Payment of invoice HS-11",
      126203,
      {
        method: "ach",
        reference: "ACH-000011",
        payee: vendor(1, "Henderson and Sons"),
        invoice_number: "HS-11",
        description: "Gutters, cleaned",
      },
    ),
    line(
      2,
      "2025-02-10",
      "vendor_payment",
      "Payment of invoice GKD-7",
      105874,
      {
        method: "check",
        check_number: 1017,
        payee: vendor(2, "Gonzalez, King and Dodson"),
        invoice_number: "GKD-7",
        description: "The gate <b>as quoted</b>",
      },
    ),
    line(3, "2025-02-25", "interfund_transfer", "Transfer to reserve", 2359600),
    line(4, "2025-02-28", "bank_item", "Monthly service fee", 2500),
    line(5, "2025-02-28", "general", "A correction <b>by hand</b>", 100),
    line(6, "2025-02-28", "reversal", "Posted in error", 200),
    // A kind the page has no word for.
    line(7, "2025-02-28", "owner_refund", "Refund of a credit", 300),
  ],
};

const RESERVE_ACCOUNT: RegisterAccount = {
  fund: { code: "reserve", name: "Reserve fund" },
  account: { code: "1500", name: "Reserve cash" },
  bank_account: null,
  count: 1,
  total_cents: 509241,
  lines: [
    line(
      8,
      "2025-02-19",
      "vendor_payment",
      "Payment of invoice BPB-2",
      509241,
      {
        method: "check",
        check_number: 5002,
        payee: vendor(3, "Brown, Phillips and Brown"),
        invoice_number: "BPB-2",
        description: "Roof of building two",
      },
    ),
  ],
};

function register(
  label = "2025-02",
  accounts: RegisterAccount[] = [OPERATING_ACCOUNT, RESERVE_ACCOUNT],
): RegisterData {
  return {
    association: ASSOCIATION,
    period: period(label, label !== "2025-03"),
    complete: true,
    max_lines: 10000,
    accounts,
  };
}

/** A cash account with no line: an empty list, a count of 0 and a total
 * of 0. */
function withNoLine(account: RegisterAccount): RegisterAccount {
  return { ...account, count: 0, total_cents: 0, lines: [] };
}

function registerRoutes(answer: (label: string) => RegisterData) {
  return {
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [REGISTER_ROUTE]: (request: Request) =>
      json(200, answer(new URL(request.url).searchParams.get("period") ?? "")),
  };
}

const REGISTER_PAGE = `${PAGE}?view=check-register`;

// protects=B1-13: the check register is drawn as a sheet of the money pages: its heading with its month in words and the currency, a section for each cash account drawn as a fund's is, with the fund and the bank account in one line, the count with its noun, and a table of seven columns in which a day is in words, how the money left is in words and never a kind as stored, a check's number is its digits, and the total is the server's;
// fails_when=the heading or one of its lines is missing or a day or a month is written as stored, the line for an open month is shown under a closed one or missing under an open one, a cash account has no section or no heading of level 3, the line under it lacks the fund or the bank account or names a bank account where there is none, a count is written without its noun or one payment in the plural, a column is missing or out of order, a kind is shown as stored or a kind the page has no word for is not "Other entry", a payment to a vendor shows its memo and not its bill's description, another line shows no memo, the total is added up by the page, an account with no line has a table or a count, or what the server sent is set as HTML;
// no_claim=requests are stubbed; one answer of two accounts; the rules above and under the total are the style sheet's, held by styles.test.ts and by the browser test.
test("the check register is a sheet with a section and a table for each cash account", async () => {
  stubFetch(registerRoutes((label) => register(label)));
  let page = renderPage(REGISTER_PAGE);
  const first = await screen.findByRole("table", { name: "Operating cash" });

  // The heading, of level 2, and its two lines; the association's name is
  // the header's and not the page's.
  expect(headLines()).toEqual([
    "Check register",
    "For February 2025",
    "Amounts in US dollars",
  ]);
  expect(
    screen
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([
    ["H1", "Statements"],
    ["H2", "Check register"],
    ["H3", "Operating cash"],
    ["H3", "Reserve cash"],
  ]);
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(document.querySelector(".statement-view")?.className).toBe(
    "statement-view statement-check-register",
  );

  // A section for each cash account, drawn as a fund's is: named by its
  // heading, with the line of the fund and the bank account, the count,
  // and the table.
  const operating = screen.getByRole("region", { name: "Operating cash" });
  expect(operating.className).toBe("statement-fund");
  expect(
    Array.from(operating.children, (part) => [part.tagName, part.textContent]),
  ).toEqual([
    ["H3", "Operating cash"],
    ["P", "Operating fund · Operating account"],
    ["P", "7 payments"],
    ["TABLE", first.textContent],
  ]);
  expect(first.className).toBe("sheet");
  expect(headings(first)).toEqual([
    "Day",
    "Paid by",
    "Number or reference",
    "Paid to",
    "Invoice",
    "For",
    "Amount",
  ]);
  expect(rowTexts(first)).toEqual([
    [
      "Feb 1, 2025",
      "Bank transfer",
      "ACH-000011",
      "Henderson and Sons",
      "HS-11",
      "Gutters, cleaned",
      "1,262.03",
    ],
    [
      "Feb 10, 2025",
      "Check",
      "1017",
      "Gonzalez, King and Dodson",
      "GKD-7",
      "The gate <b>as quoted</b>",
      "1,058.74",
    ],
    [
      "Feb 25, 2025",
      "Transfer between funds",
      "",
      "",
      "",
      "Transfer to reserve",
      "23,596.00",
    ],
    ["Feb 28, 2025", "Bank fee", "", "", "", "Monthly service fee", "25.00"],
    [
      "Feb 28, 2025",
      "Journal entry",
      "",
      "",
      "",
      "A correction <b>by hand</b>",
      "1.00",
    ],
    ["Feb 28, 2025", "Reversal", "", "", "", "Posted in error", "2.00"],
    ["Feb 28, 2025", "Other entry", "", "", "", "Refund of a credit", "3.00"],
    // The server's total, which is not the sum of the lines.
    ["", "Total", "", "", "", "", "99,999.99"],
  ]);
  // Nothing the server sent is set as HTML, and no kind is shown as
  // stored.
  expect(operating.querySelector("b")).toBeNull();
  expect(operating.textContent).not.toMatch(
    /vendor_payment|interfund_transfer|bank_item|general|reversal|owner_refund/,
  );
  // The foot is a final total, and a figure's cell holds no sign.
  expect(first.querySelector("tfoot tr")?.className).toBe("sheet-total");
  for (const cell of first.querySelectorAll("td.number")) {
    expect(cell.textContent).not.toMatch(/[-−$]/);
  }

  // The reserve account has no bank account behind it: the fund alone,
  // and one payment in the singular.
  const reserve = screen.getByRole("region", { name: "Reserve cash" });
  expect(
    Array.from(reserve.children, (part) => [
      part.tagName,
      part.textContent,
    ]).slice(0, 3),
  ).toEqual([
    ["H3", "Reserve cash"],
    ["P", "Reserve fund"],
    ["P", "1 payment"],
  ]);
  expect(
    rowTexts(within(reserve).getByRole("table", { name: "Reserve cash" })),
  ).toEqual([
    [
      "Feb 19, 2025",
      "Check",
      "5002",
      "Brown, Phillips and Brown",
      "BPB-2",
      "Roof of building two",
      "5,092.41",
    ],
    ["", "Total", "", "", "", "", "5,092.41"],
  ]);
  expect(
    screen.queryByText("This month is not closed. Its figures can change."),
  ).toBeNull();
  away(page);

  // An open month has one line more, and that month alone.
  page = renderPage(`${REGISTER_PAGE}&period=2025-03`);
  await screen.findByRole("table", { name: "Operating cash" });
  expect(headLines()).toEqual([
    "Check register",
    "For March 2025",
    "Amounts in US dollars",
    "This month is not closed. Its figures can change.",
  ]);
  away(page);

  // An account with no line: one sentence, in place of the count and the
  // table.
  stubFetch(
    registerRoutes((label) =>
      register(label, [OPERATING_ACCOUNT, withNoLine(RESERVE_ACCOUNT)]),
    ),
  );
  renderPage(REGISTER_PAGE);
  await screen.findByRole("table", { name: "Operating cash" });
  const empty = screen.getByRole("region", { name: "Reserve cash" });
  expect(
    Array.from(empty.children, (part) => [part.tagName, part.textContent]),
  ).toEqual([
    ["H3", "Reserve cash"],
    ["P", "Reserve fund"],
    ["P", "No payment in this month."],
  ]);
  expect(screen.getAllByRole("table")).toHaveLength(1);
});

// protects=B1-13 and B1-11: a month of more payments than the reading holds is not shown cut off: the page says so, with the number the answer holds, and draws no table and offers no file;
// fails_when=past the limit the page draws a table, a section of an account, the button or its row, does not say the sentence, writes another number than the answer's `max_lines` or writes it without its comma, or drops the heading and its lines;
// no_claim=requests are stubbed; the answer says that it is past the limit: that the server says so for a month of more lines than its limit is held by its own test.
test("past the limit the check register says so, and draws no table and no button", async () => {
  const past: RegisterData = {
    ...register("2025-02", [
      { ...withNoLine(OPERATING_ACCOUNT), count: null, total_cents: null },
      { ...withNoLine(RESERVE_ACCOUNT), count: null, total_cents: null },
    ]),
    complete: false,
    max_lines: 12345,
  };
  stubFetch(registerRoutes(() => past));
  renderPage(REGISTER_PAGE);
  const said = await screen.findByText(
    "This month holds more than 12,345 payments, which is more than this page shows.",
  );
  expect(said.tagName).toBe("P");
  expect(headLines()).toEqual([
    "Check register",
    "For February 2025",
    "Amounts in US dollars",
  ]);
  expect(said.previousElementSibling?.className).toBe("sheet-head");
  expect(said.nextElementSibling).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
  expect(tools()).toBeNull();
  expect(downloadButton()).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  // The month's state is still the answer's.
  expect(screen.getByText("Closed")).toBeTruthy();
});

// protects=B1-11: the check register can be taken away as a file from the answer the page holds: the button stands in a row of its own between the row of the month and the report, a press hands over one file with the name of the association, the report and the month shown, and the bytes of the rows of that answer, and asks the server nothing; with no payment in either account there is nothing to write and no button; and a line whose day is no day, which the page shows as it came, makes no file and says so;
// fails_when=the row of the button is a child of the row of the month or of `div.statement-view` or stands elsewhere, the button is drawn with no payment in either account, a press sends a request, hands over no file, two files, another name or other bytes than `csvBytes` gives the rows of `checkRegisterCsv` for the answer shown, a day that is no day is written into a file or handed over, the page then says nothing, says it outside the button's row, or the table is gone;
// no_claim=requests are stubbed and the hand-over is this file's own function: that a browser saves a file is held by the browser test.
test("the check register's button hands over the file of the answer shown, or says that it could not", async () => {
  const { seen } = stubFetch(registerRoutes((label) => register(label)));
  let page = renderPage(REGISTER_PAGE);
  await screen.findByRole("table", { name: "Operating cash" });

  // The button's row: directly after the row of the month and no child of
  // it, directly before the report and no child of it.
  const row = tools() as HTMLElement;
  const filters = screen.getByLabelText("Month").closest(".filters");
  expect(row.previousElementSibling).toBe(filters);
  expect(row.nextElementSibling).toBe(
    document.querySelector(".statement-view"),
  );
  expect(Array.from(row.children, (part) => part.tagName)).toEqual(["BUTTON"]);
  expect(downloadButton()?.parentElement).toBe(row);
  expect(downloadButton()?.getAttribute("type")).toBe("button");
  expect(filters?.lastElementChild?.textContent).toBe("Closed");

  const asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toHaveLength(1);
  expect(handed.files[0]?.name).toBe(
    "abbott-townhomes-check-register-2025-02.csv",
  );
  const table = checkRegisterCsv(register("2025-02"));
  expect(Array.from(handed.files[0]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(table.columns, table.rows)),
  );
  // Seven payments and a total, one payment and a total, after the header.
  expect(table.rows).toHaveLength(8 + 2);
  expect(seen()).toHaveLength(asked);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getAllByRole("table")).toHaveLength(2);
  away(page);

  // No payment in either account: nothing to write, and no button.
  stubFetch(
    registerRoutes((label) =>
      register(label, [
        withNoLine(OPERATING_ACCOUNT),
        withNoLine(RESERVE_ACCOUNT),
      ]),
    ),
  );
  page = renderPage(REGISTER_PAGE);
  expect(await screen.findAllByText("No payment in this month.")).toHaveLength(
    2,
  );
  expect(tools()).toBeNull();
  expect(downloadButton()).toBeNull();
  away(page);

  // A line whose day is no day: the page shows it as it came, the writer
  // refuses it, and nothing is handed over.
  stubFetch(
    registerRoutes((label) =>
      register(label, [
        {
          ...OPERATING_ACCOUNT,
          lines: [line(1, "soon", "general", "A day that is none", 100)],
        },
        withNoLine(RESERVE_ACCOUNT),
      ]),
    ),
  );
  renderPage(REGISTER_PAGE);
  const drawn = await screen.findByRole("table", { name: "Operating cash" });
  expect(rowTexts(drawn)[0]?.[0]).toBe("soon");
  handed.files.length = 0;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toEqual([]);
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe("Could not make the file.");
  expect(alert.parentElement).toBe(tools());
  expect(alert.previousElementSibling).toBe(downloadButton());
  // The table stays as it is.
  expect(
    rowTexts(screen.getByRole("table", { name: "Operating cash" })),
  ).toEqual(rowTexts(drawn));
});

// --- The general ledger --------------------------------------------------------

function entry(
  number: number,
  entryDate: string,
  memo: string,
  debitCents: number,
  creditCents: number,
  given: Partial<Entry> = {},
): Entry {
  return {
    id: `01960000-0000-7000-8000-0000000001${String(number).padStart(2, "0")}`,
    entry_date: entryDate,
    memo,
    unit_label: null,
    vendor_name: null,
    debit_cents: debitCents,
    credit_cents: creditCents,
    posted_by: "manager@alder.example.com",
    ...given,
  };
}

function ledgerAccount(
  code: string,
  name: string,
  type: LedgerAccount["type"],
  figures: [number, number, number, number, number, number],
  lines: Entry[] = [],
): LedgerAccount {
  return {
    code,
    name,
    type,
    opening_debit_cents: figures[0],
    opening_credit_cents: figures[1],
    debit_cents: figures[2],
    credit_cents: figures[3],
    closing_debit_cents: figures[4],
    closing_credit_cents: figures[5],
    lines,
  };
}

// Cash with three lines and a debit balance; receivables with a line for
// a unit; payables with a credit balance and a line for a vendor; and an
// account at nothing, with no line.
function ledger(label = "2025-02"): LedgerData {
  return {
    association: ASSOCIATION,
    period: period(label, label !== "2025-03"),
    complete: true,
    max_lines: 10000,
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        // The server's totals, which are not the sums of the accounts
        // below: the page shows them as they came.
        debit_cents: 7777700,
        credit_cents: 8888800,
        accounts: [
          ledgerAccount(
            "1000",
            "Operating cash",
            "asset",
            // The server's two figures of the month, which are not the
            // sums of the three lines.
            [100000, 0, 5555500, 6666600, 48826, 0],
            [
              entry(1, "2025-02-03", "Payment received", 34700, 0, {
                posted_by: "system",
              }),
              entry(
                2,
                "2025-02-10",
                "Payment of invoice <b>GKD-7</b>",
                0,
                105874,
              ),
              entry(3, "2025-02-12", "Payment received", 20000, 0, {
                posted_by: "Invoice agent",
              }),
            ],
          ),
          ledgerAccount(
            "1200",
            "Assessments receivable",
            "asset",
            [34700, 0, 0, 34700, 0, 0],
            [
              entry(4, "2025-02-03", "Payment received", 0, 34700, {
                unit_label: "101",
                posted_by: "system",
              }),
            ],
          ),
          ledgerAccount(
            "2000",
            "Accounts payable",
            "liability",
            [0, 300000, 105874, 0, 0, 194126],
            [
              entry(5, "2025-02-10", "Payment of invoice GKD-7", 105874, 0, {
                vendor_name: "Gonzalez, King and Dodson",
              }),
            ],
          ),
          ledgerAccount(
            "2100",
            "Prepaid assessments",
            "liability",
            [0, 0, 0, 0, 0, 0],
          ),
        ],
      },
      {
        code: "reserve",
        name: "Reserve fund",
        debit_cents: 0,
        credit_cents: 0,
        accounts: [
          ledgerAccount(
            "1500",
            "Reserve cash",
            "asset",
            [81056565, 0, 0, 0, 81056565, 0],
          ),
        ],
      },
    ],
  };
}

function ledgerRoutes(answer: (label: string) => LedgerData) {
  return {
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [LEDGER_ROUTE]: (request: Request) =>
      json(200, answer(new URL(request.url).searchParams.get("period") ?? "")),
  };
}

const LEDGER_PAGE = `${PAGE}?view=general-ledger`;

// protects=B1-14: the general ledger is drawn as a sheet of the money pages: its heading with its month in words and the currency, a section and one table of six columns for each fund, and each account a group of rows: its heading row, its opening balance, its lines with the amount under its side, its total and its closing balance; a balance is written as the Trial balance writes one, with its side, and every figure is the server's;
// fails_when=the heading or one of its lines is missing, a fund has no section, no heading of level 3 or more than one table, a column is missing or out of order, an account's heading row does not hold its code and its name or is not a section's heading, a balance has no side, a credit balance reads "Dr", a balance of nothing is not the dash alone, a line's amount stands under the wrong side or both cells are filled, a line holds a balance, an entry is not worded as the Trial balance words it, who posted it is missing, an account's total or a fund's is added up by the page, an account with no line has not exactly its four rows, a row of totals is not a subtotal or the foot not a final total, a cell of a figure holds a minus sign or a dollar sign, or what the server sent is set as HTML;
// no_claim=requests are stubbed; one answer of two funds; the rules above and under the totals are the style sheet's, held by styles.test.ts and by the browser test.
test("the general ledger is a sheet with a table for each fund and a group of rows for each account", async () => {
  stubFetch(ledgerRoutes((label) => ledger(label)));
  let page = renderPage(LEDGER_PAGE);
  const operating = await screen.findByRole("table", {
    name: "Operating fund",
  });

  expect(headLines()).toEqual([
    "General ledger",
    "For February 2025",
    "Amounts in US dollars",
  ]);
  expect(
    screen
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([
    ["H1", "Statements"],
    ["H2", "General ledger"],
    ["H3", "Operating fund"],
    ["H3", "Reserve fund"],
  ]);
  expect(document.querySelector(".statement-view")?.className).toBe(
    "statement-view statement-general-ledger",
  );
  // A section for each fund, drawn as a fund's is, with one table.
  const section = screen.getByRole("region", { name: "Operating fund" });
  expect(section.className).toBe("statement-fund");
  expect(Array.from(section.children, (part) => part.tagName)).toEqual([
    "H3",
    "TABLE",
  ]);
  expect(operating.className).toBe("sheet");
  expect(screen.getAllByRole("table")).toHaveLength(2);
  expect(headings(operating)).toEqual([
    "Day",
    "Entry",
    "Posted by",
    "Debit",
    "Credit",
    "Balance",
  ]);

  expect(rowTexts(operating)).toEqual([
    // An account with three lines.
    ["1000 Operating cash"],
    ["", "Opening balance", "", "", "", "1,000.00 Dr"],
    ["Feb 3, 2025", "Payment received", "system", "347.00", "", ""],
    [
      "Feb 10, 2025",
      "Payment of invoice <b>GKD-7</b>",
      "manager@alder.example.com",
      "",
      "1,058.74",
      "",
    ],
    ["Feb 12, 2025", "Payment received", "Invoice agent", "200.00", "", ""],
    // The two figures the answer holds, which are not the lines' sums.
    ["", "Total", "", "55,555.00", "66,666.00", ""],
    ["", "Closing balance", "", "", "", "488.26 Dr"],
    // An entry with a unit, as the Trial balance writes one.
    ["1200 Assessments receivable"],
    ["", "Opening balance", "", "", "", "347.00 Dr"],
    ["Feb 3, 2025", "Payment received · Unit 101", "system", "", "347.00", ""],
    ["", "Total", "", DASH, "347.00", ""],
    // A balance of nothing is the dash alone.
    ["", "Closing balance", "", "", "", DASH],
    // A credit balance, and an entry with a vendor.
    ["2000 Accounts payable"],
    ["", "Opening balance", "", "", "", "3,000.00 Cr"],
    [
      "Feb 10, 2025",
      "Payment of invoice GKD-7 · Gonzalez, King and Dodson",
      "manager@alder.example.com",
      "1,058.74",
      "",
      "",
    ],
    ["", "Total", "", "1,058.74", DASH, ""],
    ["", "Closing balance", "", "", "", "1,941.26 Cr"],
    // An account with no line has four rows.
    ["2100 Prepaid assessments"],
    ["", "Opening balance", "", "", "", DASH],
    ["", "Total", "", DASH, DASH, ""],
    ["", "Closing balance", "", "", "", DASH],
    // The fund's foot: the fund's two totals, as the answer holds them.
    ["", "Total", "", "77,777.00", "88,888.00", ""],
  ]);
  // An account's heading row is a section's heading over all six columns,
  // its row of totals a subtotal, and the foot a final total.
  const rows = Array.from(operating.querySelectorAll("tbody tr, tfoot tr"));
  const classes = rows.map((row) =>
    `${row.parentElement?.tagName} ${row.className}`.trim(),
  );
  expect(classes).toEqual([
    ...[
      "TBODY sheet-section",
      "TBODY",
      "TBODY",
      "TBODY",
      "TBODY",
      "TBODY sheet-subtotal",
      "TBODY",
    ],
    ...[
      "TBODY sheet-section",
      "TBODY",
      "TBODY",
      "TBODY sheet-subtotal",
      "TBODY",
    ],
    ...[
      "TBODY sheet-section",
      "TBODY",
      "TBODY",
      "TBODY sheet-subtotal",
      "TBODY",
    ],
    ...["TBODY sheet-section", "TBODY", "TBODY sheet-subtotal", "TBODY"],
    "TFOOT sheet-total",
  ]);
  const heading = rows[0]?.firstElementChild;
  expect([heading?.tagName, heading?.getAttribute("colspan")]).toEqual([
    "TH",
    "6",
  ]);
  // No cell of a figure holds a minus sign or a dollar sign, and nothing
  // the server sent is set as HTML.
  const figures = Array.from(operating.querySelectorAll("td.number"));
  expect(figures).toHaveLength((rows.length - 4) * 3);
  for (const cell of figures) {
    expect(cell.textContent).not.toMatch(/[-−$]/);
  }
  expect(section.querySelector("b")).toBeNull();

  // The reserve fund: one account with no line, and its foot.
  expect(rowTexts(screen.getByRole("table", { name: "Reserve fund" }))).toEqual(
    [
      ["1500 Reserve cash"],
      ["", "Opening balance", "", "", "", "810,565.65 Dr"],
      ["", "Total", "", DASH, DASH, ""],
      ["", "Closing balance", "", "", "", "810,565.65 Dr"],
      ["", "Total", "", DASH, DASH, ""],
    ],
  );
  away(page);

  // An open month has one line more.
  page = renderPage(`${LEDGER_PAGE}&period=2025-03`);
  await screen.findByRole("table", { name: "Operating fund" });
  expect(headLines()).toEqual([
    "General ledger",
    "For March 2025",
    "Amounts in US dollars",
    "This month is not closed. Its figures can change.",
  ]);
  away(page);
});

// protects=B1-14 and B1-11: a month of more lines than the reading holds is not shown cut off: the page says so, with the number the answer holds, says where an account's lines are, and draws no table and offers no file;
// fails_when=past the limit the page draws a table, a fund's section, the button or its row, does not say the two sentences, writes another number than the answer's `max_lines` or writes it without its comma, or drops the heading and its lines;
// no_claim=requests are stubbed; the answer says that it is past the limit and still holds every account's figures, which the page does not show.
test("past the limit the general ledger says so, and draws no table and no button", async () => {
  const whole = ledger();
  const past: LedgerData = {
    ...whole,
    complete: false,
    max_lines: 10000,
    funds: whole.funds.map((fund) => ({
      ...fund,
      accounts: fund.accounts.map((account) => ({ ...account, lines: [] })),
    })),
  };
  stubFetch(ledgerRoutes(() => past));
  renderPage(LEDGER_PAGE);
  const said = await screen.findByText(
    "This month holds more than 10,000 lines, which is more than this page shows. An account's balances and its lines are on the Trial balance page.",
  );
  expect(said.tagName).toBe("P");
  expect(headLines()).toEqual([
    "General ledger",
    "For February 2025",
    "Amounts in US dollars",
  ]);
  expect(said.previousElementSibling?.className).toBe("sheet-head");
  expect(said.nextElementSibling).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
  expect(tools()).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("Closed")).toBeTruthy();
});

// protects=B1-11: the general ledger can be taken away as a file from the answer the page holds: the button stands in a row of its own between the row of the month and the report, a press hands over one file with the name of the association, the report and the month shown and the bytes of the rows of that answer, and asks the server nothing; another month's file is that month's; and a line whose day is no day makes no file and says so;
// fails_when=the row of the button is a child of the row of the month or of `div.statement-view` or stands elsewhere, a press sends a request, hands over no file, another name or other bytes than `csvBytes` gives the rows of `generalLedgerCsv` for the answer shown, the file after another month is chosen is the first month's, a day that is no day is handed over, or the page then says nothing or loses its table;
// no_claim=requests are stubbed and the hand-over is this file's own function: that a browser saves a file is held by the browser test.
test("the general ledger's button hands over the file of the month shown, or says that it could not", async () => {
  const { seen } = stubFetch(ledgerRoutes((label) => ledger(label)));
  const page = renderPage(LEDGER_PAGE);
  await screen.findByRole("table", { name: "Operating fund" });

  const row = tools() as HTMLElement;
  const filters = screen.getByLabelText("Month").closest(".filters");
  expect(row.previousElementSibling).toBe(filters);
  expect(row.nextElementSibling).toBe(
    document.querySelector(".statement-view"),
  );
  expect(Array.from(row.children, (part) => part.tagName)).toEqual(["BUTTON"]);

  let asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files.map((file) => file.name)).toEqual([
    "abbott-townhomes-general-ledger-2025-02.csv",
  ]);
  const february = generalLedgerCsv(ledger("2025-02"));
  expect(Array.from(handed.files[0]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(february.columns, february.rows)),
  );
  expect(seen()).toHaveLength(asked);

  // Another month is chosen: a press hands over that month's file.
  await userEvent.selectOptions(screen.getByLabelText("Month"), "March 2025");
  await screen.findByText("For March 2025");
  asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files.map((file) => file.name)).toEqual([
    "abbott-townhomes-general-ledger-2025-02.csv",
    "abbott-townhomes-general-ledger-2025-03.csv",
  ]);
  expect(seen()).toHaveLength(asked);
  expect(screen.queryByRole("alert")).toBeNull();
  away(page);

  // A line whose day is no day: shown as it came, and no file.
  const odd = ledger();
  const cash = odd.funds[0]?.accounts[0];
  if (cash === undefined) {
    throw new Error("the answer has no account");
  }
  cash.lines = [entry(1, "soon", "A day that is none", 100, 0)];
  stubFetch(ledgerRoutes(() => odd));
  renderPage(LEDGER_PAGE);
  const drawn = await screen.findByRole("table", { name: "Operating fund" });
  expect(rowTexts(drawn)[2]?.[0]).toBe("soon");
  handed.files.length = 0;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toEqual([]);
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe("Could not make the file.");
  expect(alert.parentElement).toBe(tools());
  expect(
    rowTexts(screen.getByRole("table", { name: "Operating fund" })),
  ).toEqual(rowTexts(drawn));
});

// --- Names and records (docs/specs/n1-names-and-records.md) -----------------

// protects=N1-42, the general ledger: the column Posted by shows who posted a line by the label the answer holds, a person's name where the server sends one, as it came, beside an agent's name and the system's word;
// fails_when=the cell holds anything but the line's `posted_by`, as when the page looks the value up as an address or cuts a name at its space, or a name that holds markup is set as HTML;
// no_claim=the answer is stubbed: that the server sends the label and not the email is the server tests' (N1-11); the file's column of that name is `reportCsv.test.tsx`'s. The page did not change with this piece.
test("the general ledger shows who posted each line by the name the answer holds", async () => {
  const named = ledger();
  const cash = named.funds[0]?.accounts[0];
  if (!cash) {
    throw new Error("the ledger has an operating fund with a first account");
  }
  cash.lines = [
    entry(1, "2025-02-03", "Payment received", 34700, 0, {
      posted_by: "Dana Whitcombe",
    }),
    entry(2, "2025-02-10", "Payment of invoice GKD-7", 0, 105874, {
      posted_by: "<b>Mei-Ling</b> Zhao",
    }),
    entry(3, "2025-02-12", "Payment received", 20000, 0, {
      posted_by: "Invoice agent",
    }),
    entry(4, "2025-02-14", "Bank fee", 0, 500, { posted_by: "system" }),
  ];
  stubFetch(ledgerRoutes(() => named));
  renderPage(LEDGER_PAGE);
  const operating = await screen.findByRole("table", {
    name: "Operating fund",
  });
  expect(headings(operating)[2]).toBe("Posted by");
  // The four lines of the first account stand after its heading row and
  // its opening balance.
  expect(
    rowTexts(operating)
      .slice(2, 6)
      .map((row) => row[2]),
  ).toEqual([
    "Dana Whitcombe",
    "<b>Mei-Ling</b> Zhao",
    "Invoice agent",
    "system",
  ]);
  expect(operating.querySelector("b")).toBeNull();
});
