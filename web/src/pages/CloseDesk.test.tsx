// The close desk of an association (docs/specs/m4-5-1-close-desk.md, CD-12):
// the month that is next to close, what its close checks, what the bank's
// lines come to, each preparation of the close agent with its steps, and
// the two things a person can do with one. Every answer of the server is
// stubbed.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { associationHeaderKey } from "../shell/AssociationHeader";
import { WAITING_KEY } from "../shell/waiting";
import { ADMIN, json, renderAt, stubFetch } from "../test/helpers";
import { CloseDesk } from "./CloseDesk";

type Desk = components["schemas"]["CloseDeskOut"];
type Month = components["schemas"]["CloseMonthOut"];
type Account = components["schemas"]["CloseAccountOut"];
type Condition = components["schemas"]["CloseConditionOut"];
type Line = components["schemas"]["BankLineOut"];
type Preparation = components["schemas"]["ClosePreparationOut"];
type Step = components["schemas"]["CloseStepOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const UNDER = `/associations/${ASSOCIATION_ID}`;
const PAGE = `${UNDER}/close`;
const DESK_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/close-desk`;
const APPROVE_ROUTE = "POST /api/commands/approve_proposal";
const REJECT_ROUTE = "POST /api/commands/reject_proposal";
const ASSOCIATION = { id: ASSOCIATION_ID, name: "Gallagher Townhomes" };
const OPERATING = {
  id: "01960000-0000-7000-8000-0000000000b1",
  name: "Operating account",
};
const RESERVE = {
  id: "01960000-0000-7000-8000-0000000000b2",
  name: "Reserve account",
};
const PREPARATION_ID = "01960000-0000-7000-8000-0000000000c1";
const AUDIT_ID = "01960000-0000-7000-8000-0000000000f1";
const JANUARY = {
  label: "2025-01",
  first_day: "2025-01-01",
  last_day: "2025-01-31",
};

/** The id of the proposal of the step with that number. */
function proposal(number: number, of = "d"): string {
  return `01960000-0000-7000-8000-0000000000${of}${number}`;
}

function condition(
  code: Condition["code"],
  holds: boolean,
  parts: Partial<Condition> = {},
): Condition {
  return { code, holds, detail: null, bank_account: null, ...parts };
}

/** The five conditions of a month with two bank accounts, none of them
 * reconciled: the first three hold. */
const CONDITIONS: Condition[] = [
  condition("earlier_period_open", true),
  condition("prior_year_open", true),
  condition("not_tied", true),
  condition("not_reconciled", false, {
    detail: OPERATING.name,
    bank_account: OPERATING,
  }),
  condition("not_reconciled", false, {
    detail: RESERVE.name,
    bank_account: RESERVE,
  }),
];

const FEE: Line = {
  line_no: 57,
  posted_date: "2025-01-31",
  kind: "fee",
  direction: "out",
  amount_cents: 2_300,
  reference: "FEE-2025-01",
  description: "Monthly service fee",
  matched: false,
};
const INTEREST: Line = {
  line_no: 3,
  posted_date: "2025-01-31",
  kind: "interest",
  direction: "in",
  amount_cents: 82_910,
  reference: "INT-2025-01",
  description: "Interest earned",
  matched: false,
};

function account(parts: Partial<Account> = {}): Account {
  return {
    bank_account: OPERATING,
    statement: {
      opening_balance_cents: 19_000_000,
      closing_balance_cents: 20_220_044,
      line_count: 57,
    },
    lines: { matched: 0, by_rule: 56, to_record: 1, unplaced: 0 },
    to_record: [FEE],
    unplaced: [],
    after: {
      ledger_balance_cents: 20_531_044,
      deposits_in_transit_cents: 12_500,
      outstanding_payments_cents: 323_500,
      difference_cents: 0,
    },
    ...parts,
  };
}

const RESERVE_ACCOUNT = account({
  bank_account: RESERVE,
  statement: {
    opening_balance_cents: 59_000_000,
    closing_balance_cents: 59_659_588,
    line_count: 3,
  },
  lines: { matched: 0, by_rule: 2, to_record: 1, unplaced: 0 },
  to_record: [INTEREST],
  after: {
    ledger_balance_cents: 59_659_588,
    deposits_in_transit_cents: 0,
    outstanding_payments_cents: 0,
    difference_cents: 0,
  },
});

function month(parts: Partial<Month> = {}): Month {
  return {
    period: JANUARY,
    readiness: "ready",
    entries: 412,
    conditions: CONDITIONS,
    accounts: [account(), RESERVE_ACCOUNT],
    ...parts,
  };
}

function step(
  number: number,
  command: Step["command"],
  parts: Partial<Step> = {},
): Step {
  return {
    number,
    command,
    proposal_id: proposal(number),
    status: "pending",
    bank_account: null,
    line: null,
    ...parts,
  };
}

/** The seven steps of January's close, every one proposed. */
function sevenSteps(statuses: Step["status"][] = []): Step[] {
  const steps = [
    step(1, "match_bank_statement", { bank_account: OPERATING }),
    step(2, "record_bank_item", {
      bank_account: OPERATING,
      line: { line_no: 57, kind: "fee", amount_cents: 2_300 },
    }),
    step(3, "reconcile_bank_account", { bank_account: OPERATING }),
    step(4, "match_bank_statement", { bank_account: RESERVE }),
    step(5, "record_bank_item", {
      bank_account: RESERVE,
      line: { line_no: 3, kind: "interest", amount_cents: 82_910 },
    }),
    step(6, "reconcile_bank_account", { bank_account: RESERVE }),
    step(7, "close_period"),
  ];
  return steps.map((one, index) => ({
    ...one,
    status: statuses[index] ?? "pending",
  }));
}

/** A preparation of January that waits, unless `parts` say otherwise. */
function preparation(parts: Partial<Preparation> = {}): Preparation {
  return {
    id: PREPARATION_ID,
    number: 1,
    period: JANUARY,
    outcome: "prepared",
    reason: null,
    prepared_at: "2025-03-05T10:00:00.000000Z",
    state: "waiting",
    steps: sevenSteps(),
    ...parts,
  };
}

function desk(parts: Partial<Desk> = {}): Desk {
  return {
    association: ASSOCIATION,
    month: month(),
    preparations: [preparation()],
    ...parts,
  };
}

function staff(role: StaffUser["role"]): StaffUser {
  const email = `${role}@alder.example.com`;
  return { ...ADMIN, role, email, label: email };
}

function approved(proposalId: string): Response {
  return json(200, {
    outcome: "executed",
    result: { proposal_id: proposalId, status: "approved", result: {} },
    audit_id: AUDIT_ID,
  });
}

function rejected(proposalId: string): Response {
  return json(200, {
    outcome: "executed",
    result: { proposal_id: proposalId, status: "rejected" },
    audit_id: AUDIT_ID,
  });
}

function refused(status: number, errorCode: string): Response {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: errorCode,
    detail: errorCode,
    audit_id: AUDIT_ID,
  });
}

function noAnswer(): Promise<Response> {
  return Promise.reject(new TypeError("Failed to fetch"));
}

/** An approval or a rejection of whichever proposal the request names. */
async function carriedOut(
  request: Request,
  made: (proposalId: string) => Response,
): Promise<Response> {
  const body = await request.clone().json();
  return made(body.payload.proposal_id);
}

/** The page as a signed-in user sees it. */
function renderPage(user: StaffUser = staff("accountant")) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    PAGE,
    <Routes>
      <Route
        path="/associations/:associationId/close"
        element={<CloseDesk />}
      />
    </Routes>,
  );
}

/** The card of a preparation: a region named by its month and number. */
async function card(
  name = "January 2025, preparation 1",
): Promise<HTMLElement> {
  return screen.findByRole("region", { name });
}

/** What each command sent, in order: its name, its key and its payload. */
async function sent(
  calls: Request[],
): Promise<{ command: string; key: string; payload: unknown }[]> {
  const bodies = [];
  for (const request of calls) {
    if (request.method === "POST") {
      const body = await request.clone().json();
      bodies.push({
        command: new URL(request.url).pathname.replace("/api/commands/", ""),
        key: body.idempotency_key,
        payload: body.payload,
      });
    }
  }
  return bodies;
}

/** How many times the desk was read. */
function reads(seen: () => string[]): number {
  return seen().filter((line) => line === DESK_ROUTE).length;
}

/** Answers in turn, one for each call; a call too many fails the test. */
function inTurn<Args extends unknown[]>(
  ...answers: ((...args: Args) => Response | Promise<Response>)[]
) {
  let next = 0;
  return (...args: Args) => {
    const answer = answers[next];
    next += 1;
    if (!answer) {
      throw new Error("one call too many");
    }
    return answer(...args);
  };
}

/** The rows of a table, each as the text of its cells. */
function rowsOf(table: Element | null): (string | null)[][] {
  return Array.from(table?.querySelectorAll("tbody tr") ?? []).map((row) =>
    Array.from(row.querySelectorAll("th, td")).map((cell) => cell.textContent),
  );
}

// protects=a person sees the month that is next to close and what a prepared close will do: the page's heading with no line of links and no name of the association under it, the month in words, what the close checks in the close's order, each account's figures under their heading with the numbers of its lines and the lines to record, and the card with its seven steps;
// fails_when=a word, a figure, a row or a pill is missing, wrong or out of order, the figures are not under "After the prepared steps", the readiness sentence shows beside a card that waits, or the page asks the server for more than the one read;
// no_claim=requests are stubbed; how the page looks is judged from the photographs.
test("the desk of a month whose close is prepared", async () => {
  const { seen } = stubFetch({ [DESK_ROUTE]: () => json(200, desk()) });
  const { container } = renderPage();

  const waiting = await card();
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Close desk");
  // The page has no line of links and names no association: the tabs and
  // the side navigation have every link, and the header above the tabs has
  // the name (docs/specs/u1-the-association-in-view.md).
  expect(container.querySelector(".page-links")).toBeNull();
  expect(container.querySelector(".association-name")).toBeNull();
  expect(screen.queryAllByRole("link")).toEqual([]);
  expect(screen.queryAllByRole("heading", { level: 2 })).toEqual([]);
  expect(container.textContent).not.toContain("Gallagher Townhomes");

  // The month that waits, under its name in words, right under the title.
  // A card of it waits, so the sentence of its readiness is left out.
  const monthSection = screen.getByRole("region", { name: "January 2025" });
  expect(heading.nextElementSibling).toBe(monthSection);
  expect(monthSection.className).toBe("close-month");
  expect(container.querySelector(".close-readiness")).toBeNull();

  // What the close checks, in the close's order, each with its pill.
  const checks = within(monthSection).getByRole("table", {
    name: "What the close checks",
  });
  expect(checks.parentElement?.className).toBe("table-card");
  expect(rowsOf(checks)).toEqual([
    ["No earlier month is open", "Holds"],
    ["The year before is closed", "Holds"],
    ["The books tie", "Holds"],
    ["Operating account is reconciled", "Stops the close"],
    ["Reserve account is reconciled", "Stops the close"],
  ]);
  expect(
    Array.from(checks.querySelectorAll("td")).map(
      (cell) => cell.firstElementChild?.className,
    ),
  ).toEqual([
    "pill green",
    "pill green",
    "pill green",
    "pill amber",
    "pill amber",
  ]);
  expect(container.querySelector(".close-detail")).toBeNull();

  // Each account, under its name: the figures after the steps under their
  // heading, with the Bank page's four words, and In balance.
  const accounts = within(monthSection).getAllByRole("region");
  expect(accounts.map((one) => one.querySelector("h4")?.textContent)).toEqual([
    "Operating account",
    "Reserve account",
  ]);
  const figures = accounts.map((one) => {
    const summary = one.querySelector(".reconciliation-summary");
    return {
      heading: summary?.firstElementChild?.textContent,
      figures: Array.from(summary?.querySelectorAll("dl > div") ?? []).map(
        (line) => [
          line.querySelector("dt")?.textContent,
          line.querySelector("dd")?.textContent,
        ],
      ),
      balance: summary?.querySelector("p")?.textContent,
      balanceClass: summary?.querySelector("p")?.className,
    };
  });
  expect(figures).toEqual([
    {
      heading: "After the prepared steps",
      figures: [
        ["Statement closing balance", "202,200.44"],
        ["Balance in the books", "205,310.44"],
        ["Deposits in transit", "125.00"],
        ["Outstanding payments", "3,235.00"],
      ],
      balance: "In balance",
      balanceClass: "in-balance",
    },
    {
      heading: "After the prepared steps",
      figures: [
        ["Statement closing balance", "596,595.88"],
        ["Balance in the books", "596,595.88"],
        ["Deposits in transit", "0.00"],
        ["Outstanding payments", "0.00"],
      ],
      balance: "In balance",
      balanceClass: "in-balance",
    },
  ]);
  // The numbers of the statement's lines, by their places.
  expect(
    accounts.map((one) =>
      Array.from(one.querySelectorAll(".close-lines > div")).map((line) => [
        line.querySelector("dt")?.textContent,
        line.querySelector("dd")?.textContent,
      ]),
    ),
  ).toEqual([
    [
      ["Lines of the statement", "57"],
      ["Matched", "0"],
      ["Match by rule", "56"],
      ["To record", "1"],
      ["Match no rule", "0"],
    ],
    [
      ["Lines of the statement", "3"],
      ["Matched", "0"],
      ["Match by rule", "2"],
      ["To record", "1"],
      ["Match no rule", "0"],
    ],
  ]);
  // The lines to record: day, kind, description, amount. No line matches
  // no rule, so that table is not shown.
  const toRecord = within(monthSection).getAllByRole("table", {
    name: "To record",
  });
  expect(
    Array.from(toRecord[0]?.querySelectorAll("thead th") ?? []).map(
      (cell) => cell.textContent,
    ),
  ).toEqual(["Date", "Kind", "Description", "Amount"]);
  expect(toRecord.map(rowsOf)).toEqual([
    [["Jan 31, 2025", "Fee", "Monthly service fee", "23.00"]],
    [["Jan 31, 2025", "Interest", "Interest earned", "829.10"]],
  ]);
  expect(
    screen.queryByRole("table", { name: "Lines that match no rule" }),
  ).toBeNull();

  // The card: its month and number, its pill, and its seven steps.
  expect(waiting.className).toBe("close-preparation");
  expect(waiting.querySelector(".close-head .pill")?.className).toBe(
    "pill amber",
  );
  expect(waiting.querySelector(".close-head .pill")?.textContent).toBe(
    "To decide",
  );
  const steps = waiting.querySelector("table.close-steps");
  expect(steps?.parentElement?.className).toBe("table-card");
  expect(rowsOf(steps)).toEqual([
    ["1", "Match the statement by rule", "Operating account", "", "To decide"],
    ["2", "Record the fee", "Operating account", "23.00", "To decide"],
    ["3", "Reconcile the account", "Operating account", "", "To decide"],
    ["4", "Match the statement by rule", "Reserve account", "", "To decide"],
    ["5", "Record the interest", "Reserve account", "829.10", "To decide"],
    ["6", "Reconcile the account", "Reserve account", "", "To decide"],
    ["7", "Close the month", "", "", "To decide"],
  ]);
  expect(
    Array.from(steps?.querySelectorAll("tbody .pill") ?? []).map(
      (pill) => pill.className,
    ),
  ).toEqual(Array(7).fill("pill amber"));
  expect(
    within(waiting)
      .getAllByRole("button")
      .map((b) => b.textContent),
  ).toEqual(["Approve and close", "Reject"]);

  // Nothing but the one read was asked of the server.
  expect(seen()).toEqual([DESK_ROUTE]);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=a person is told what the page is doing and what there is not: that it is loading, that it could not load, with a way to read again, that the association has no ledger, that no month is open, and that nothing was prepared;
// fails_when=one of them says other words than the spec's, shows a card or a button it should not, or "Try again" does not read again;
// no_claim=requests are stubbed.
test("says that it is loading, that it could not load, that there is no ledger, no open month and nothing prepared", async () => {
  // Loading: the heading and the one line, right under it, and no link.
  stubFetch({ [DESK_ROUTE]: () => new Promise<Response>(() => {}) });
  let page = renderPage();
  const loading = await screen.findByText("Loading the close desk…");
  expect(loading.className).toBe("status");
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Close desk",
  );
  expect(screen.getByRole("heading", { level: 1 }).nextElementSibling).toBe(
    loading,
  );
  expect(screen.queryAllByRole("link")).toEqual([]);
  expect(page.container.querySelector(".page-links")).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  page.unmount();
  queryClient.clear();

  // A failure, and a way to read again.
  const failing = stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(500, { detail: "Server error" }),
      () => json(200, desk()),
    ),
  });
  page = renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the close desk. Try again");
  expect(screen.queryByRole("region")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await card();
  expect(reads(failing.seen)).toBe(2);
  page.unmount();
  queryClient.clear();

  // A 404: the association is not the company's, or has no ledger.
  stubFetch({ [DESK_ROUTE]: () => json(404, { detail: "not found" }) });
  page = renderPage();
  const none = await screen.findByText("This association has no ledger yet.");
  expect(none.className).toBe("status");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  page.unmount();
  queryClient.clear();

  // No open month, and nothing prepared.
  stubFetch({
    [DESK_ROUTE]: () => json(200, desk({ month: null, preparations: [] })),
  });
  page = renderPage();
  expect((await screen.findByText("No month is open.")).className).toBe(
    "status",
  );
  expect(screen.getByText("Nothing was prepared yet.").className).toBe(
    "status",
  );
  // The page names no association: the header above the tabs does.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(page.container.textContent).not.toContain("Gallagher Townhomes");
  expect(page.container.querySelector(".page-links")).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

// protects=a person reads in one sentence why a month waits or what must be looked at, and is not told that nothing is prepared beside a card that says otherwise;
// fails_when=a kind of readiness has another sentence than the spec's, none, or two; or the sentence shows while a preparation of the month waits or is out of date;
// no_claim=requests are stubbed.
test.each([
  ["not_ended", "This month has not ended."],
  ["no_statement", "A bank statement of this month is not in."],
  ["prior_year_open", "The year before is not closed."],
  ["not_tied", "The books do not tie."],
  ["unplaced_line", "A line of a bank statement matches no rule."],
  ["out_of_balance", "The bank and the books would not agree."],
  [
    "ready",
    "Nothing is prepared yet. The agent prepares this month at its next run.",
  ],
] as const)("a month that is %s says: %s", async (readiness, sentence) => {
  stubFetch({
    [DESK_ROUTE]: () =>
      json(200, desk({ month: month({ readiness }), preparations: [] })),
  });
  const { container } = renderPage();
  const line = await screen.findByText(sentence);
  expect(line.className).toBe("close-readiness");
  expect(container.querySelectorAll(".close-readiness")).toHaveLength(1);
  expect(line.previousElementSibling?.textContent).toBe("January 2025");
});

// protects=the sentence of the month gives way to a card of that month only while there is something to do on the card;
// fails_when=the sentence shows beside a card that waits or is out of date, or is left out beside one that is closed, not used or needs a person, or beside a waiting card of another month;
// no_claim=requests are stubbed.
test("the month's sentence is left out only beside a card of it that waits or is out of date", async () => {
  const cases: [Preparation[], boolean][] = [
    [[preparation({ state: "waiting" })], false],
    [[preparation({ state: "changed" })], false],
    [[preparation({ state: "not_used" })], true],
    [[preparation({ state: "closed" })], true],
    [
      [
        preparation({
          state: "needs_person",
          outcome: "needs_person",
          reason: "not_tied",
          steps: [],
        }),
      ],
      true,
    ],
    // A card that waits, of another month than the one that is open.
    [
      [
        preparation({
          period: {
            label: "2024-12",
            first_day: "2024-12-01",
            last_day: "2024-12-31",
          },
        }),
      ],
      true,
    ],
  ];
  for (const [preparations, shown] of cases) {
    stubFetch({ [DESK_ROUTE]: () => json(200, desk({ preparations })) });
    const page = renderPage();
    await screen.findByRole("region", { name: "January 2025" });
    expect(
      page.container.querySelectorAll(".close-readiness").length,
      preparations[0]?.state,
    ).toBe(shown ? 1 : 0);
    page.unmount();
    queryClient.clear();
  }
});

// protects=a person sees what stops the close as the close itself would say it, and nothing the server sends is ever drawn as markup;
// fails_when=a condition that does not hold is not marked, the first problem of the books is not under "The books tie", a detail shows for another condition, or a text that holds `<b>` is drawn as bold and not as those characters;
// no_claim=requests are stubbed; jsdom parses what is set as HTML, so an element appearing would show.
test("what stops the close, the lines no rule places, and text shown as text", async () => {
  const problem =
    "bank account <b>Operating</b> account, 2025-01: its reconciliation no longer agrees with the books";
  const odd: Line = {
    line_no: 12,
    posted_date: "2025-01-28",
    kind: "check",
    direction: "out",
    amount_cents: 90_000,
    reference: "<b>9999</b>",
    description: "Check <b>9999</b> & more",
    matched: false,
  };
  const second: Line = {
    line_no: 14,
    posted_date: "2025-01-29",
    kind: "deposit",
    direction: "in",
    amount_cents: 3_000_000,
    reference: "DEP-check-2025-01-10",
    description: "Deposit",
    matched: false,
  };
  stubFetch({
    [DESK_ROUTE]: () =>
      json(
        200,
        desk({
          association: {
            id: ASSOCIATION_ID,
            name: "Gallagher <b>Town</b>homes",
          },
          month: month({
            readiness: "not_tied",
            conditions: [
              condition("earlier_period_open", false),
              condition("prior_year_open", false),
              condition("not_tied", false, { detail: problem }),
              condition("not_reconciled", true, {
                detail: OPERATING.name,
                bank_account: OPERATING,
              }),
              condition("not_reconciled", false, {
                detail: "<i>Reserve</i>",
                bank_account: { id: RESERVE.id, name: "<i>Reserve</i>" },
              }),
            ],
            accounts: [
              account({
                lines: { matched: 2, by_rule: 53, to_record: 0, unplaced: 2 },
                to_record: [],
                unplaced: [odd, second],
                after: {
                  ledger_balance_cents: 20_531_044,
                  deposits_in_transit_cents: 12_500,
                  outstanding_payments_cents: 323_500,
                  difference_cents: -2_910_000,
                },
              }),
              account({
                bank_account: { id: RESERVE.id, name: "<i>Reserve</i>" },
                statement: null,
                lines: { matched: 0, by_rule: 0, to_record: 0, unplaced: 0 },
                to_record: [],
                after: null,
              }),
            ],
          }),
          preparations: [],
        }),
      ),
  });
  const { container } = renderPage();
  const monthSection = await screen.findByRole("region", {
    name: "January 2025",
  });

  // Nothing was drawn as markup. The page shows no name of the association,
  // with markup or without: that a name is shown as its characters is held
  // where it is shown, in the header's own test.
  expect(container.querySelector("b, i")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(container.textContent).not.toContain("Gallagher");

  const checks = within(monthSection).getByRole("table", {
    name: "What the close checks",
  });
  expect(rowsOf(checks)).toEqual([
    ["No earlier month is open", "Stops the close"],
    ["The year before is closed", "Stops the close"],
    [`The books tie${problem}`, "Stops the close"],
    ["Operating account is reconciled", "Holds"],
    ["<i>Reserve</i> is reconciled", "Stops the close"],
  ]);
  // The detail of `not_tied` alone stands under its words, as text.
  const details = container.querySelectorAll(".close-detail");
  expect(details).toHaveLength(1);
  expect(details[0]?.tagName).toBe("P");
  expect(details[0]?.textContent).toBe(problem);
  expect(details[0]?.closest("tr")?.textContent).toContain("The books tie");

  // The first account is out of balance by the amount, as the Bank page
  // says it; the lines no rule places are shown whole.
  const [first, last] = within(monthSection).getAllByRole("region");
  const off = within(first as HTMLElement).getByRole("alert");
  expect(off.textContent).toBe("Out of balance by 29,100.00");
  expect(off.className).toBe("error");
  expect(first?.querySelector(".in-balance")).toBeNull();
  const unplaced = within(first as HTMLElement).getByRole("table", {
    name: "Lines that match no rule",
  });
  expect(
    Array.from(unplaced.querySelectorAll("thead th")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual([
    "Date",
    "Kind",
    "Reference",
    "Description",
    "Money in",
    "Money out",
  ]);
  expect(rowsOf(unplaced)).toEqual([
    [
      "Jan 28, 2025",
      "Check",
      "<b>9999</b>",
      "Check <b>9999</b> & more",
      "",
      "900.00",
    ],
    [
      "Jan 29, 2025",
      "Deposit",
      "DEP-check-2025-01-10",
      "Deposit",
      "30,000.00",
      "",
    ],
  ]);
  expect(
    within(first as HTMLElement).queryByRole("table", { name: "To record" }),
  ).toBeNull();

  // An account with no statement of the month says so, and shows no
  // figure and no table.
  expect(last?.querySelector("h4")?.textContent).toBe("<i>Reserve</i>");
  expect(last?.querySelector(".status")?.textContent).toBe(
    "No statement for this month.",
  );
  expect(last?.querySelector("dl, table, .reconciliation-summary")).toBeNull();
});

// protects=each card says what its preparation has come to, in the look's colours, and each step where its proposal stands;
// fails_when=a state or a status has other words or another pill than the look spec's table gives it, a card that needs a person lacks its reason's sentence, or a card that is out of date lacks its own;
// no_claim=requests are stubbed; the colours themselves are the style sheet's.
test("every pill of a card and of a step", async () => {
  const period = (label: string) => ({
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
  });
  stubFetch({
    [DESK_ROUTE]: () =>
      json(
        200,
        desk({
          preparations: [
            preparation({ id: "p5", number: 5, state: "waiting" }),
            preparation({ id: "p4", number: 4, state: "changed" }),
            preparation({
              id: "p3",
              number: 3,
              state: "not_used",
              steps: sevenSteps([
                "approved",
                "approved",
                "rejected",
                "rejected",
              ]),
            }),
            preparation({
              id: "p2",
              number: 2,
              state: "needs_person",
              outcome: "needs_person",
              reason: "unplaced_line",
              steps: [],
            }),
            preparation({
              id: "p1",
              number: 1,
              period: period("2024-12"),
              state: "closed",
              steps: sevenSteps(Array(7).fill("approved")),
            }),
          ],
        }),
      ),
  });
  renderPage(staff("read_only"));
  await card("January 2025, preparation 5");

  const cards = screen
    .getAllByRole("region")
    .filter((region) => region.className === "close-preparation");
  expect(
    cards.map((one) => [
      one.querySelector("h3")?.textContent,
      one.querySelector(".close-head .pill")?.textContent,
      one.querySelector(".close-head .pill")?.className,
    ]),
  ).toEqual([
    ["January 2025, preparation 5", "To decide", "pill amber"],
    ["January 2025, preparation 4", "Out of date", "pill amber"],
    ["January 2025, preparation 3", "Not used", "pill grey"],
    ["January 2025, preparation 2", "Needs a person", "pill amber"],
    ["December 2024, preparation 1", "Closed", "pill green"],
  ]);
  // Each pill stands alone in its element.
  for (const one of cards) {
    const pill = one.querySelector(".close-head .pill");
    expect(pill?.tagName).toBe("SPAN");
    expect(pill?.children).toHaveLength(0);
  }

  // The steps of the card that was not used: each status with its pill.
  expect(
    Array.from(cards[2]?.querySelectorAll("tbody .pill") ?? []).map((pill) => [
      pill.textContent,
      pill.className,
    ]),
  ).toEqual([
    ["Approved", "pill green"],
    ["Approved", "pill green"],
    ["Rejected", "pill grey"],
    ["Rejected", "pill grey"],
    ["To decide", "pill amber"],
    ["To decide", "pill amber"],
    ["To decide", "pill amber"],
  ]);

  // What each card says under its head: that the books changed, or the
  // reason a person is needed; a card that waits or is closed says none.
  expect(
    cards.map((one) => one.querySelector(".close-reason")?.textContent ?? null),
  ).toEqual([
    null,
    "The books changed since this close was prepared. Reject it, and the next run prepares the month again.",
    null,
    "A line of a bank statement matches no rule.",
    null,
  ]);
  // A card that needs a person has no step, and so no table.
  expect(cards[3]?.querySelector("table")).toBeNull();
});

// protects=a card that needs a person says why, in the sentence of its reason;
// fails_when=one of the four reasons has another sentence than the month's own, or none;
// no_claim=requests are stubbed.
test.each([
  ["prior_year_open", "The year before is not closed."],
  ["not_tied", "The books do not tie."],
  ["unplaced_line", "A line of a bank statement matches no rule."],
  ["out_of_balance", "The bank and the books would not agree."],
] as const)(
  "a card that needs a person for %s says: %s",
  async (reason, sentence) => {
    stubFetch({
      [DESK_ROUTE]: () =>
        json(
          200,
          desk({
            month: month({ readiness: "ready" }),
            preparations: [
              preparation({
                state: "needs_person",
                outcome: "needs_person",
                reason,
                steps: [],
              }),
            ],
          }),
        ),
    });
    renderPage();
    const one = await card();
    expect(one.querySelector(".close-reason")?.textContent).toBe(sentence);
    expect(within(one).queryByRole("button")).toBeNull();
  },
);

// protects=one press approves the prepared steps in their order, one at a time, as the person who pressed, and the page says which step it is at;
// fails_when=a step is skipped, sent twice or out of order, a step that is already approved is sent, anything but `approve_proposal` is sent, the desk is not read first or not read again after the last step, or the page does not say "Step N of M" while it runs;
// no_claim=requests are stubbed; that each command is carried out as the person is the server's test.
test("Approve and close sends approve_proposal for the pending steps in order, and nothing else", async () => {
  // Three steps are approved already: the press sends the four that wait.
  const three: Step["status"][] = ["approved", "approved", "approved"];
  let release: (() => void) | undefined;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  const { calls, seen } = stubFetch({
    [DESK_ROUTE]: inTurn(
      () =>
        json(
          200,
          desk({ preparations: [preparation({ steps: sevenSteps(three) })] }),
        ),
      () =>
        json(
          200,
          desk({ preparations: [preparation({ steps: sevenSteps(three) })] }),
        ),
      () =>
        json(
          200,
          desk({
            month: month({
              period: {
                label: "2025-02",
                first_day: "2025-02-01",
                last_day: "2025-02-28",
              },
              readiness: "no_statement",
            }),
            preparations: [
              preparation({
                state: "closed",
                steps: sevenSteps(Array(7).fill("approved")),
              }),
            ],
          }),
        ),
    ),
    [APPROVE_ROUTE]: async (request) => {
      const body = await request.clone().json();
      // The sixth step is held, so that the page can be looked at while
      // it runs.
      if (body.payload.proposal_id === proposal(6)) {
        await held;
      }
      return approved(body.payload.proposal_id);
    },
  });
  renderPage(staff("accountant"));
  const one = await card();
  expect(one.querySelector(".close-running")).toBeNull();

  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  // While it runs: the step it is at, and the buttons off.
  const running = await within(one).findByText("Step 6 of 7");
  expect(running.className).toBe("close-running");
  expect(running.getAttribute("role")).toBe("status");
  for (const button of within(one).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(true);
  }
  release?.();

  // After the last step the desk is read again: the card is closed.
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe("Closed"),
  );
  expect(one.querySelector(".close-running")).toBeNull();
  expect(within(one).queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();

  // The desk was read, then read once more on the press, then the four
  // approvals went out in order, then the desk was read again.
  expect(seen()).toEqual([
    DESK_ROUTE,
    DESK_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    DESK_ROUTE,
  ]);
  const commands = await sent(calls);
  expect(commands.map((one) => [one.command, one.payload])).toEqual(
    [4, 5, 6, 7].map((number) => [
      "approve_proposal",
      { proposal_id: proposal(number) },
    ]),
  );
  // Each step under a key of its own.
  expect(new Set(commands.map((one) => one.key)).size).toBe(4);
});

// protects=the header above the tabs does not stand behind the desk: once the steps of a card were sent, which may have closed the month, the answer the header holds for this association is marked to be read again (docs/specs/u1-the-association-in-view.md);
// fails_when=the header's answer is still taken as it was after "Approve and close", is marked before the press, or another association's answer is marked;
// no_claim=requests are stubbed and the page is drawn without the shell: that a header in view then asks again is held by the header's own test and, in a browser, by the desk's browser file.
test("after Approve and close the header of the association is read again", async () => {
  const OTHER_ID = "01960000-0000-7000-8000-0000000000a2";
  const inView = {
    id: ASSOCIATION_ID,
    name: ASSOCIATION.name,
    kind: "townhome",
    unit_count: 206,
    closed_through: null,
    open_from: "2025-01",
  };
  const closed = desk({
    preparations: [
      preparation({
        state: "closed",
        steps: sevenSteps(Array(7).fill("approved")),
      }),
    ],
  });
  stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(200, desk()),
      () => json(200, desk()),
      () => json(200, closed),
    ),
    [APPROVE_ROUTE]: async (request) => {
      const body = await request.clone().json();
      return approved(body.payload.proposal_id);
    },
  });
  renderPage(staff("accountant"));
  queryClient.setQueryData(associationHeaderKey(ASSOCIATION_ID), inView);
  queryClient.setQueryData(associationHeaderKey(OTHER_ID), {
    ...inView,
    id: OTHER_ID,
  });
  const stale = (id: string) =>
    queryClient.getQueryState(associationHeaderKey(id))?.isInvalidated;
  const one = await card();
  expect(stale(ASSOCIATION_ID)).toBe(false);

  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe("Closed"),
  );
  expect(stale(ASSOCIATION_ID)).toBe(true);
  expect(stale(OTHER_ID)).toBe(false);
});

// protects=a close that is refused part of the way stops there: the steps after the refused one are not sent, and the person is told which step it was and why;
// fails_when=the page goes on after a refusal, does not name the step and the refusal's code, does not read the desk again, or loses the message when it has;
// no_claim=requests are stubbed; what the card then is, waiting or out of date, is the server's to say.
test("a refusal stops the steps, and the page says the step and the code", async () => {
  const afterwards = preparation({
    state: "changed",
    steps: sevenSteps(["approved", "approved", "approved"]),
  });
  const { calls, seen } = stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(200, desk()),
      () => json(200, desk()),
      () => json(200, desk({ preparations: [afterwards] })),
    ),
    [APPROVE_ROUTE]: inTurn<[Request]>(
      (request) => carriedOut(request, approved),
      (request) => carriedOut(request, approved),
      (request) => carriedOut(request, approved),
      () => refused(409, "already_matched"),
    ),
  });
  renderPage(staff("admin"));
  const one = await card();
  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );

  const alert = await within(one).findByRole("alert");
  expect(alert.textContent).toBe("Step 4 was not carried out: already_matched");
  expect(alert.className).toBe("error");
  // The desk was read again, and the card is shown as it now is; the
  // message stays.
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe(
      "Out of date",
    ),
  );
  expect(within(one).getByRole("alert").textContent).toBe(
    "Step 4 was not carried out: already_matched",
  );
  expect(one.querySelector(".close-running")).toBeNull();
  // Four approvals were sent, and no fifth.
  expect(seen()).toEqual([
    DESK_ROUTE,
    DESK_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    APPROVE_ROUTE,
    DESK_ROUTE,
  ]);
  expect((await sent(calls)).map((one) => one.payload)).toEqual(
    [1, 2, 3, 4].map((number) => ({ proposal_id: proposal(number) })),
  );
});

// protects=a person whose role may not carry a step out, and one whose request got no answer, is told so in the page's own words and nothing more is sent;
// fails_when=a 403 reads as anything but the role's sentence, no answer or an answer of 500 with no code reads as a refusal, a refusal with no code names none, or a step after it is sent;
// no_claim=requests are stubbed.
test.each([
  ["a 403", () => refused(403, "forbidden"), "Your role cannot do this."],
  ["no answer", () => noAnswer(), "The result is not known."],
  [
    "a 502 with no code",
    () => json(502, { detail: "Bad gateway" }),
    "The result is not known.",
  ],
  [
    "a refusal with no code",
    () => json(409, { detail: "conflict" }),
    "Step 1 was not carried out.",
  ],
] as const)(
  "for %s the page says its sentence and stops",
  async (_, answer, sentence) => {
    const { seen } = stubFetch({
      [DESK_ROUTE]: () => json(200, desk()),
      [APPROVE_ROUTE]: inTurn(answer),
    });
    renderPage(staff("accountant"));
    const one = await card();
    await userEvent.click(
      within(one).getByRole("button", { name: "Approve and close" }),
    );
    expect((await within(one).findByRole("alert")).textContent).toBe(sentence);
    await waitFor(() => expect(reads(seen)).toBe(3));
    expect(seen().filter((line) => line === APPROVE_ROUTE)).toHaveLength(1);
  },
);

// protects=a second press can never carry a step out twice: the same step goes out under the key it had, so the server replays it;
// fails_when=a step sent again has another key than the first time, also after another step was sent in between, or two steps share one;
// no_claim=requests are stubbed; the replay itself is the action layer's.
test("a second press sends the same key for a step", async () => {
  const { calls } = stubFetch({
    // The desk still gives every step as pending: the answers were lost
    // on their way, whatever the server did.
    [DESK_ROUTE]: () => json(200, desk()),
    // The first step is carried out and the second one's answer is lost,
    // on the first press and again on the second.
    [APPROVE_ROUTE]: inTurn<[Request]>(
      (request) => carriedOut(request, approved),
      () => noAnswer(),
      (request) => carriedOut(request, approved),
      () => noAnswer(),
    ),
  });
  renderPage(staff("accountant"));
  const one = await card();
  const press = () =>
    userEvent.click(
      within(one).getByRole("button", { name: "Approve and close" }),
    );
  await press();
  await within(one).findByRole("alert");
  await waitFor(() =>
    expect(
      (
        within(one).getByRole("button", {
          name: "Approve and close",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await press();
  await waitFor(async () => expect(await sent(calls)).toHaveLength(4));
  const commands = await sent(calls);
  expect(commands.map((one) => one.payload)).toEqual(
    [1, 2, 1, 2].map((number) => ({ proposal_id: proposal(number) })),
  );
  // Each step under the key it had the first time, and the two steps
  // under two keys.
  const [first, second, firstAgain, secondAgain] = commands;
  expect(first?.key).toBeTruthy();
  expect(second?.key).toBeTruthy();
  expect(first?.key).not.toBe(second?.key);
  expect(firstAgain?.key).toBe(first?.key);
  expect(secondAgain?.key).toBe(second?.key);
});

// protects=nothing is approved from a card that is no longer what the person saw: the desk is read once more on the press, and the steps are sent only if the card still waits with the same pending steps;
// fails_when=with the next read giving the card as out of date, as waiting with other pending steps, as closed, or not at all, the page sends an approval, or does not show the card as it was read;
// no_claim=requests are stubbed; after that read only the commands' own checks hold, as the spec says.
test.each([
  ["out of date", preparation({ state: "changed" }), "Out of date"],
  [
    "waiting with other pending steps",
    preparation({ steps: sevenSteps(["approved"]) }),
    "To decide",
  ],
  [
    "waiting with another proposal for a step",
    preparation({
      steps: sevenSteps().map((one) =>
        one.number === 7 ? { ...one, proposal_id: proposal(7, "e") } : one,
      ),
    }),
    "To decide",
  ],
  [
    "closed",
    preparation({
      state: "closed",
      steps: sevenSteps(Array(7).fill("approved")),
    }),
    "Closed",
  ],
] as const)(
  "pressed on a card the next read gives as %s, it sends nothing",
  async (_, now, pill) => {
    const { seen } = stubFetch({
      [DESK_ROUTE]: inTurn(
        () => json(200, desk()),
        () => json(200, desk({ preparations: [now] })),
      ),
    });
    renderPage(staff("accountant"));
    const one = await card();
    await userEvent.click(
      within(one).getByRole("button", { name: "Approve and close" }),
    );
    // The card is shown as it was read.
    await waitFor(() => expect(reads(seen)).toBe(2));
    await waitFor(() =>
      expect(one.querySelector(".close-head .pill")?.textContent).toBe(pill),
    );
    expect(
      Array.from(one.querySelectorAll("tbody .pill")).map(
        (status) => status.textContent,
      ),
    ).toEqual(
      now.steps.map((one) =>
        one.status === "approved" ? "Approved" : "To decide",
      ),
    );
    // Nothing was sent: a request for an approval has no route here and
    // would have failed the test.
    expect(seen()).toEqual([DESK_ROUTE, DESK_ROUTE]);
    expect(screen.queryByRole("alert")).toBeNull();
  },
);

// protects=the page offers a button only to a person the server would let through, and an approval only on a card that waits;
// fails_when=a manager or a read-only member is offered "Approve and close", a read-only member is offered "Reject", an admin, an accountant or a manager is not offered "Reject" on a card with a pending step, an approval is offered on a card that is out of date, not used, closed or needs a person, or the sentence that says who approves is missing where a person may not;
// no_claim=requests are stubbed; the server decides, and its own tests hold who may.
test("who is offered which button, on which card", async () => {
  const notUsed = preparation({
    state: "not_used",
    steps: sevenSteps(["approved", "rejected"]),
  });
  const allRejected = preparation({
    state: "not_used",
    steps: sevenSteps(Array(7).fill("rejected")),
  });
  const closed = preparation({
    state: "closed",
    steps: sevenSteps(Array(7).fill("approved")),
  });
  const needs = preparation({
    state: "needs_person",
    outcome: "needs_person",
    reason: "not_tied",
    steps: [],
  });
  const cases: [string, Preparation, Record<StaffUser["role"], string[]>][] = [
    [
      "waiting",
      preparation(),
      {
        admin: ["Approve and close", "Reject"],
        accountant: ["Approve and close", "Reject"],
        manager: ["Reject"],
        read_only: [],
      },
    ],
    [
      "changed",
      preparation({ state: "changed" }),
      {
        admin: ["Reject"],
        accountant: ["Reject"],
        manager: ["Reject"],
        read_only: [],
      },
    ],
    [
      "not used, with steps pending",
      notUsed,
      {
        admin: ["Reject"],
        accountant: ["Reject"],
        manager: ["Reject"],
        read_only: [],
      },
    ],
    [
      "not used, with none pending",
      allRejected,
      { admin: [], accountant: [], manager: [], read_only: [] },
    ],
    [
      "closed",
      closed,
      { admin: [], accountant: [], manager: [], read_only: [] },
    ],
    [
      "needs a person",
      needs,
      { admin: [], accountant: [], manager: [], read_only: [] },
    ],
  ];
  for (const [name, shown, offered] of cases) {
    for (const role of [
      "admin",
      "accountant",
      "manager",
      "read_only",
    ] as const) {
      stubFetch({
        [DESK_ROUTE]: () => json(200, desk({ preparations: [shown] })),
      });
      const page = renderPage(staff(role));
      const one = await card();
      expect(
        within(one)
          .queryAllByRole("button")
          .map((button) => button.textContent),
        `${name}, ${role}`,
      ).toEqual(offered[role]);
      // Who approves a close: said on a card that waits, to a member who
      // does not.
      const says = one.querySelector(".close-who")?.textContent ?? null;
      expect(says, `${name}, ${role}`).toBe(
        name === "waiting" && (role === "manager" || role === "read_only")
          ? "An accountant or an admin approves a close."
          : null,
      );
      page.unmount();
      queryClient.clear();
    }
  }
});

// protects=a person turns a prepared close down in one go: every step that waits is rejected, the close first, with the reason that was given;
// fails_when=a pending step is not rejected, an approved one is sent, the steps go out first to last, the reason is missing or changed, an empty reason is sent as text, anything but `reject_proposal` is sent, or the desk is not read again;
// no_claim=requests are stubbed; a manager presses, whom the server lets reject.
test("Reject sends reject_proposal for the pending steps, the last first, with the reason", async () => {
  const two: Step["status"][] = ["approved", "approved"];
  const after = preparation({
    state: "not_used",
    steps: sevenSteps([...two, ...Array(5).fill("rejected")]),
  });
  const { calls, seen } = stubFetch({
    [DESK_ROUTE]: inTurn(
      () =>
        json(
          200,
          desk({ preparations: [preparation({ steps: sevenSteps(two) })] }),
        ),
      () => json(200, desk({ preparations: [after] })),
    ),
    [REJECT_ROUTE]: (request) => carriedOut(request, rejected),
  });
  renderPage(staff("manager"));
  const one = await card();
  expect(within(one).queryByLabelText("Reason")).toBeNull();
  await userEvent.click(within(one).getByRole("button", { name: "Reject" }));
  // A field for the reason, and the two buttons of the form.
  const reason = within(one).getByLabelText("Reason") as HTMLInputElement;
  expect(reason.maxLength).toBe(2000);
  expect(
    within(one)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Record rejection", "Cancel"]);
  await userEvent.type(reason, "  the statement is wrong ");
  await userEvent.click(
    within(one).getByRole("button", { name: "Record rejection" }),
  );

  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe(
      "Not used",
    ),
  );
  // The form is gone, and with no step pending no button is left.
  expect(within(one).queryByLabelText("Reason")).toBeNull();
  expect(within(one).queryByRole("button")).toBeNull();
  expect(seen()).toEqual([
    DESK_ROUTE,
    ...Array(5).fill(REJECT_ROUTE),
    DESK_ROUTE,
  ]);
  const commands = await sent(calls);
  expect(commands.map((one) => [one.command, one.payload])).toEqual(
    [7, 6, 5, 4, 3].map((number) => [
      "reject_proposal",
      { proposal_id: proposal(number), reason: "the statement is wrong" },
    ]),
  );
  expect(new Set(commands.map((one) => one.key)).size).toBe(5);
});

// protects=a rejection with no reason sends none, "Cancel" sends nothing, a rejection that is refused says so and stops, and sent again it goes out under the key it had;
// fails_when=an empty reason is sent as an empty text, "Cancel" rejects, the page goes on after a refused rejection or is silent about it, the form closes on a failure, or a second press has another key;
// no_claim=requests are stubbed.
test("a rejection with no reason, a cancelled one and a refused one", async () => {
  const { calls, seen } = stubFetch({
    [DESK_ROUTE]: () => json(200, desk()),
    [REJECT_ROUTE]: inTurn<[Request]>(
      () => refused(409, "proposal_not_pending"),
      () => refused(403, "forbidden"),
      () => noAnswer(),
    ),
  });
  renderPage(staff("admin"));
  const one = await card();

  // Cancel: the form closes and nothing is sent.
  await userEvent.click(within(one).getByRole("button", { name: "Reject" }));
  await userEvent.click(within(one).getByRole("button", { name: "Cancel" }));
  expect(within(one).queryByLabelText("Reason")).toBeNull();
  expect(seen()).toEqual([DESK_ROUTE]);

  // No reason: none is sent. The rejection of the close is refused: the
  // page says so, sends no other, and keeps the form open.
  await userEvent.click(within(one).getByRole("button", { name: "Reject" }));
  const record = () =>
    userEvent.click(
      within(one).getByRole("button", { name: "Record rejection" }),
    );
  await record();
  expect((await within(one).findByRole("alert")).textContent).toBe(
    "The steps could not be rejected: proposal_not_pending",
  );
  await waitFor(() => expect(reads(seen)).toBe(2));
  expect(within(one).getByLabelText("Reason")).toBeTruthy();
  const first = await sent(calls);
  expect(first.map((one) => [one.command, one.payload])).toEqual([
    ["reject_proposal", { proposal_id: proposal(7) }],
  ]);

  // Sent again, the same step goes out under the same key.
  await waitFor(() =>
    expect(
      (
        within(one).getByRole("button", {
          name: "Record rejection",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await record();
  await waitFor(() =>
    expect(within(one).getByRole("alert").textContent).toBe(
      "Your role cannot do this.",
    ),
  );
  const second = await sent(calls);
  expect(second).toHaveLength(2);
  expect(second[1]?.key).toBe(second[0]?.key);

  // No answer: the result is not known.
  await waitFor(() =>
    expect(
      (
        within(one).getByRole("button", {
          name: "Record rejection",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await record();
  await waitFor(() =>
    expect(within(one).getByRole("alert").textContent).toBe(
      "The result is not known.",
    ),
  );
  expect(await sent(calls)).toHaveLength(3);
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

/** Puts an answer under the key of the shell's count, as a shell that was
 * drawn would hold one, and gives whether it has been invalidated since. */
function holdWaiting(): () => boolean | undefined {
  queryClient.setQueryData(WAITING_KEY, {
    work: 7,
    invoice_emails: 0,
    questionnaires: 0,
  });
  return () => queryClient.getQueryState(WAITING_KEY)?.isInvalidated;
}

// protects=U5-21: the count beside the side links follows the close desk: once the steps of a card were sent and at least one was carried out, approved or rejected, the page says that what waits has changed, once for the card's steps and at no other time;
// fails_when=the key of the shell's count is not invalidated after "Approve and close" carried its steps out, after a run that stopped part of the way with steps carried out before the refusal, or after "Record rejection" rejected the steps; or it is invalidated before the press, by a run whose first step was refused, by a rejection that was refused, by a rejection that was cancelled, or by a press that sends nothing because the card is no longer what the person saw; or the page sends a request it did not send, between two steps or after them;
// no_claim=requests are stubbed and the page is drawn without the shell, so the invalidated key asks nothing here; that the shell then asks its reading once more is held by the shell's own test. A step whose answer was lost is not known to be carried out and is counted as not carried out.
test("after the steps of a card were carried out the count of what waits is asked again", async () => {
  const closed = desk({
    preparations: [
      preparation({
        state: "closed",
        steps: sevenSteps(Array(7).fill("approved")),
      }),
    ],
  });

  // Approve and close: seven approvals, each carried out.
  const whole = stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(200, desk()),
      () => json(200, desk()),
      () => json(200, closed),
    ),
    [APPROVE_ROUTE]: (request) => carriedOut(request, approved),
  });
  let view = renderPage(staff("accountant"));
  let stale = holdWaiting();
  let one = await card();
  expect(stale()).toBe(false);
  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe("Closed"),
  );
  expect(stale()).toBe(true);
  // What the page sent is what it sent before: the desk, the desk once
  // more on the press, the seven steps and the desk again, and nothing
  // between two steps or after them.
  expect(whole.seenAll()).toEqual([
    DESK_ROUTE,
    DESK_ROUTE,
    ...Array(7).fill(APPROVE_ROUTE),
    DESK_ROUTE,
  ]);
  view.unmount();
  queryClient.clear();

  // A run that stops at its fourth step: three were carried out.
  stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(200, desk()),
      () => json(200, desk()),
      () =>
        json(
          200,
          desk({
            preparations: [
              preparation({
                state: "changed",
                steps: sevenSteps(["approved", "approved", "approved"]),
              }),
            ],
          }),
        ),
    ),
    [APPROVE_ROUTE]: inTurn<[Request]>(
      (request) => carriedOut(request, approved),
      (request) => carriedOut(request, approved),
      (request) => carriedOut(request, approved),
      () => refused(409, "already_matched"),
    ),
  });
  view = renderPage(staff("admin"));
  stale = holdWaiting();
  one = await card();
  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe(
      "Out of date",
    ),
  );
  expect(stale()).toBe(true);
  view.unmount();
  queryClient.clear();

  // A run whose first step is refused: nothing was carried out, and
  // nothing is said of what waits. The desk is still read again.
  const none = stubFetch({
    [DESK_ROUTE]: () => json(200, desk()),
    [APPROVE_ROUTE]: () => refused(403, "forbidden"),
  });
  view = renderPage(staff("accountant"));
  stale = holdWaiting();
  one = await card();
  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  expect((await within(one).findByRole("alert")).textContent).toBe(
    "Your role cannot do this.",
  );
  await waitFor(() => expect(reads(none.seen)).toBe(3));
  expect(stale()).toBe(false);
  expect(await sent(none.calls)).toHaveLength(1);
  view.unmount();
  queryClient.clear();

  // A press on a card that is no longer what the person saw: nothing is
  // sent, and nothing is said of what waits.
  const moved = stubFetch({
    [DESK_ROUTE]: inTurn(
      () => json(200, desk()),
      () => json(200, closed),
    ),
  });
  view = renderPage(staff("accountant"));
  stale = holdWaiting();
  one = await card();
  await userEvent.click(
    within(one).getByRole("button", { name: "Approve and close" }),
  );
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe("Closed"),
  );
  expect(await sent(moved.calls)).toEqual([]);
  expect(stale()).toBe(false);
  view.unmount();
  queryClient.clear();

  // Reject: cancelled, nothing; refused, nothing; carried out, the count
  // is asked again.
  const two: Step["status"][] = ["approved", "approved"];
  let rejectedNow = false;
  const turned = stubFetch({
    [DESK_ROUTE]: () =>
      json(
        200,
        desk({
          preparations: [
            rejectedNow
              ? preparation({
                  state: "not_used",
                  steps: sevenSteps([...two, ...Array(5).fill("rejected")]),
                })
              : preparation({ steps: sevenSteps(two) }),
          ],
        }),
      ),
    [REJECT_ROUTE]: inTurn<[Request]>(
      () => refused(409, "proposal_not_pending"),
      ...Array(5).fill((request: Request) => {
        rejectedNow = true;
        return carriedOut(request, rejected);
      }),
    ),
  });
  renderPage(staff("manager"));
  stale = holdWaiting();
  one = await card();
  await userEvent.click(within(one).getByRole("button", { name: "Reject" }));
  await userEvent.click(within(one).getByRole("button", { name: "Cancel" }));
  expect(await sent(turned.calls)).toEqual([]);
  expect(stale()).toBe(false);
  await userEvent.click(within(one).getByRole("button", { name: "Reject" }));
  const record = () =>
    userEvent.click(
      within(one).getByRole("button", { name: "Record rejection" }),
    );
  await record();
  expect((await within(one).findByRole("alert")).textContent).toBe(
    "The steps could not be rejected: proposal_not_pending",
  );
  await waitFor(() => expect(reads(turned.seen)).toBe(2));
  expect(stale()).toBe(false);
  await waitFor(() =>
    expect(
      (
        within(one).getByRole("button", {
          name: "Record rejection",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await record();
  await waitFor(() =>
    expect(one.querySelector(".close-head .pill")?.textContent).toBe(
      "Not used",
    ),
  );
  expect(stale()).toBe(true);
  expect(turned.seenAll()).toEqual([
    DESK_ROUTE,
    REJECT_ROUTE,
    DESK_ROUTE,
    ...Array(5).fill(REJECT_ROUTE),
    DESK_ROUTE,
  ]);
});
