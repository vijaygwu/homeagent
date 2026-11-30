// The drafted reports of an association (docs/specs/m4-4-board-report-agent.md,
// BR-9): what the board report agent made of its closed months, each draft
// with its statements and what they rest on, and the three ways on from a
// draft that waits. Every answer of the server is stubbed.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { BoardPackets, packetsKey } from "./BoardPackets";
import { BoardReports, reportsKey } from "./BoardReports";

type Draft = components["schemas"]["BoardReportDraftOut"];
type DraftList = components["schemas"]["BoardReportDraftList"];
type Statement = components["schemas"]["ReportStatementOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PACKETS = `/associations/${ASSOCIATION_ID}/board-packets`;
const PAGE = `${PACKETS}/reports`;
const LIST_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/board-report-drafts`;
const PACKETS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/board-packets`;
const PERIODS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/periods`;
const APPROVE_ROUTE = "POST /api/commands/approve_proposal";
const MAKE_ROUTE = "POST /api/commands/make_board_packet";
const REJECT_ROUTE = "POST /api/commands/reject_proposal";
const ASSOCIATION = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };
const DRAFT_ID = "01960000-0000-7000-8000-0000000000b1";
const OTHER_DRAFT_ID = "01960000-0000-7000-8000-0000000000b2";
const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000d1";
const PACKET_ID = "01960000-0000-7000-8000-0000000000c1";
const AUDIT_ID = "01960000-0000-7000-8000-0000000000f1";

const CASH_TEXT =
  "The operating fund held $254,855.29 and the reserve fund $805,473.24.";
const RESULT_TEXT =
  "January ended $9,177.64 ahead, $0.40 ahead of the budget of $9,177.24.";
const OVER_TEXT =
  "Plumbing has spent $5,000.00 against a budget of $1,000.00, over by " +
  "$4,000.00; its largest bills came from Rivera Plumbing, LLC and Ash & Co.";
const OWNERS_TEXT = "No home owes anything.";
const WAITING_TEXT =
  "25 vendors are owed $38,865.65; the largest bill is from Ash & Co.";

// A report of five statements, in the plan's order: the cash of two funds,
// the result against its budget, one account over its budget with its two
// largest bills, the owners with no figure, and the bills that wait with
// the largest of them.
const STATEMENTS: Statement[] = [
  {
    kind: "cash",
    text: CASH_TEXT,
    figures: [
      {
        name: "cash.operating",
        text: "Cash of the Operating fund at the month's end",
        value: "254,855.29",
      },
      {
        name: "cash.reserve",
        text: "Cash of the Reserve fund at the month's end",
        value: "805,473.24",
      },
    ],
    bills: [],
  },
  {
    kind: "result",
    text: RESULT_TEXT,
    figures: [
      {
        name: "result_month.operating",
        text: "Result of the month, operating fund",
        value: "9,177.64",
      },
      {
        name: "result_ytd.operating",
        text: "Result of the year so far, operating fund",
        value: "9,177.64",
      },
      {
        name: "budget_result_ytd.operating",
        text: "Budgeted result of the year so far, operating fund",
        value: "9,177.24",
      },
      {
        name: "ahead_ytd.operating",
        text: "The year so far is ahead of its budget by",
        value: "0.40",
      },
    ],
    bills: [],
  },
  {
    kind: "over_budget",
    text: OVER_TEXT,
    figures: [
      {
        name: "spent_ytd.6200",
        text: "Plumbing, spent in the year so far",
        value: "5,000.00",
      },
      {
        name: "budget_ytd.6200",
        text: "Plumbing, budget of the year so far",
        value: "1,000.00",
      },
      {
        name: "over_ytd.6200",
        text: "Plumbing, over its budget of the year so far by",
        value: "4,000.00",
      },
    ],
    bills: [
      {
        vendor: "Rivera Plumbing, LLC",
        invoice_number: "RP-0042",
        invoice_date: "2025-01-14",
        amount: "3,100.00",
      },
      {
        vendor: "Ash & Co",
        invoice_number: "AC-7",
        invoice_date: "2025-01-20",
        amount: "1,900.00",
      },
    ],
  },
  { kind: "owners", text: OWNERS_TEXT, figures: [], bills: [] },
  {
    kind: "bills_waiting",
    text: WAITING_TEXT,
    figures: [
      { name: "vendors.vendors_owed", text: "Vendors owed", value: "25" },
      { name: "vendors.owed", text: "Owed to vendors", value: "38,865.65" },
    ],
    bills: [
      {
        vendor: "Ash & Co",
        invoice_number: "AC-9",
        invoice_date: "2025-01-28",
        amount: "6,250.00",
      },
    ],
  },
];
const NOTE = STATEMENTS.map((statement) => statement.text).join("\n\n");

/** A draft of January 2025 that waits, unless `parts` say otherwise. */
function draft(parts: Partial<Draft> = {}): Draft {
  return {
    id: DRAFT_ID,
    period: { label: "2025-01", first_day: "2025-01-01" },
    outcome: "drafted",
    disposition: null,
    reason: null,
    drafted_at: "2025-03-05T10:00:00.000000Z",
    model: "stand-in",
    prompt_version: "stand-in",
    note: NOTE,
    statements: STATEMENTS,
    proposal_id: PROPOSAL_ID,
    status: "pending",
    packet_made: false,
    figures_changed: false,
    ...parts,
  };
}

/** A month the agent could not draft. */
function needsPerson(parts: Partial<Draft> = {}): Draft {
  return draft({
    id: OTHER_DRAFT_ID,
    period: { label: "2024-12", first_day: "2024-12-01" },
    outcome: "needs_person",
    disposition: "refused",
    reason: "The model refused to write this month's report.",
    note: null,
    statements: [],
    proposal_id: null,
    status: null,
    ...parts,
  });
}

function list(items: Draft[]): DraftList {
  return { association: ASSOCIATION, items };
}

function staff(role: StaffUser["role"]): StaffUser {
  const email = `${role}@alder.example.com`;
  return { ...ADMIN, role, email, label: email };
}

/** `approve_proposal` carried out: the approval, with the result of the
 * command it ran, which is the packet that was made. */
function approved(): Response {
  return json(200, {
    outcome: "executed",
    result: {
      proposal_id: PROPOSAL_ID,
      status: "approved",
      result: { board_packet_id: PACKET_ID, version: 1 },
    },
    audit_id: AUDIT_ID,
  });
}

function packetMade(): Response {
  return json(200, {
    outcome: "executed",
    result: { board_packet_id: PACKET_ID, version: 1 },
    audit_id: AUDIT_ID,
  });
}

function rejected(): Response {
  return json(200, {
    outcome: "executed",
    result: { proposal_id: PROPOSAL_ID, status: "rejected" },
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

/** The page as a signed-in user sees it. */
function renderPage(user: StaffUser = staff("manager")) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    PAGE,
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/reports"
        element={<BoardReports />}
      />
    </Routes>,
  );
}

/** The card of a month: a region named by the month in words. */
async function card(month = "January 2025"): Promise<HTMLElement> {
  return screen.findByRole("region", { name: month });
}

function button(name: string): HTMLButtonElement {
  return screen.getByRole("button", { name }) as HTMLButtonElement;
}

function noteBox(): HTMLTextAreaElement {
  return screen.getByLabelText("Manager's note") as HTMLTextAreaElement;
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

/** How many times the drafts were read. */
function reads(seen: () => string[]): number {
  return seen().filter((line) => line === LIST_ROUTE).length;
}

/** Answers in turn, one for each call; a call too many fails the test. */
function inTurn(...answers: (() => Response | Promise<Response>)[]) {
  let next = 0;
  return () => {
    const answer = answers[next];
    next += 1;
    if (!answer) {
      throw new Error("one call too many");
    }
    return answer();
  };
}

// protects=a person reads what the agent drafted for a month: the page's heading and links, the association's name, the month, and each statement with its kind in words, its sentence and under it the figures and the bills it rests on;
// fails_when=a statement, a figure or a bill is missing or out of order, a kind is not in words, or the page's links lead elsewhere;
// no_claim=requests are stubbed; how the card looks is judged from the photograph.
test("test_drafted_reports_page", async () => {
  const { seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list([draft(), needsPerson()])),
  });
  const { container } = renderPage();

  const january = await card();
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Drafted reports");
  // No line of links under the title: the tab Packets leads back, and the
  // side navigation has the associations. And no line with the
  // association's name: the header above the tabs names it. The first
  // card follows the title.
  expect(container.querySelector("p.page-links")).toBeNull();
  expect(container.querySelector("h2.association-name")).toBeNull();
  expect(heading.nextElementSibling?.className).toBe("report-draft");
  expect(screen.queryByRole("link", { name: "Associations" })).toBeNull();
  expect(screen.queryByRole("link", { name: "Board packets" })).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();

  // One card for each draft, the newest month first, as the server lists
  // them; each is named by its month in words.
  expect(
    screen.getAllByRole("region").map((region) => region.className),
  ).toEqual(["report-draft", "report-draft"]);
  expect(
    screen.getAllByRole("heading", { level: 3 }).map((h3) => h3.textContent),
  ).toEqual(["January 2025", "December 2024"]);

  // The statements: the kind in words, the sentence, and what it rests on.
  const statements = Array.from(january.querySelectorAll(".report-statement"));
  expect(
    statements.map((statement) => [
      statement.querySelector("h4")?.textContent,
      statement.querySelector(".statement-text")?.textContent,
    ]),
  ).toEqual([
    ["Cash", CASH_TEXT],
    ["Result", RESULT_TEXT],
    ["Over budget", OVER_TEXT],
    ["Owners", OWNERS_TEXT],
    ["Bills waiting", WAITING_TEXT],
  ]);
  const rests = statements.map((statement) =>
    Array.from(statement.querySelectorAll(".statement-rests > div")).map(
      (line) => [
        line.querySelector("dt")?.textContent,
        line.querySelector("dd")?.textContent,
      ],
    ),
  );
  expect(rests).toEqual([
    [
      ["Cash of the Operating fund at the month's end", "254,855.29"],
      ["Cash of the Reserve fund at the month's end", "805,473.24"],
    ],
    [
      ["Result of the month, operating fund", "9,177.64"],
      ["Result of the year so far, operating fund", "9,177.64"],
      ["Budgeted result of the year so far, operating fund", "9,177.24"],
      ["The year so far is ahead of its budget by", "0.40"],
    ],
    [
      ["Plumbing, spent in the year so far", "5,000.00"],
      ["Plumbing, budget of the year so far", "1,000.00"],
      ["Plumbing, over its budget of the year so far by", "4,000.00"],
      ["Rivera Plumbing, LLC, invoice RP-0042", "3,100.00"],
      ["Ash & Co, invoice AC-7", "1,900.00"],
    ],
    // No home owes: the statement rests on no figure, and shows no list.
    [],
    [
      ["Vendors owed", "25"],
      ["Owed to vendors", "38,865.65"],
      ["Ash & Co, invoice AC-9", "6,250.00"],
    ],
  ]);
  expect(statements[3]?.querySelector("dl")).toBeNull();

  // A month that needs a person has its reason and no statement.
  const december = await card("December 2024");
  expect(december.querySelector(".report-statement")).toBeNull();
  expect(december.querySelector(".report-reason")?.textContent).toBe(
    "The model refused to write this month's report.",
  );

  // Nothing but the one read was asked of the server.
  expect(seen()).toEqual([LIST_ROUTE]);
  expect(container.querySelector("table")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=a person is told what the page is doing and what went wrong: that it is loading, that it could not load, with a way to read again, that there is no such association, and that nothing was drafted yet;
// fails_when=one of the four says other words than the spec's, shows a card or a button it should not, or "Try again" does not read again;
// no_claim=requests are stubbed.
test("says that it is loading, that it could not load, that there is no such association, and that nothing was drafted", async () => {
  // Loading: the heading, the links and the one line.
  stubFetch({ [LIST_ROUTE]: () => new Promise<Response>(() => {}) });
  let page = renderPage();
  const loading = await screen.findByText("Loading drafted reports…");
  expect(loading.className).toBe("status");
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Drafted reports",
  );
  expect(screen.queryByRole("link")).toBeNull();
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  page.unmount();
  queryClient.clear();

  // A failed read, and "Try again", which reads again.
  const answers = inTurn(
    () => json(500, { detail: "Server error" }),
    () => json(200, list([])),
  );
  const failing = stubFetch({ [LIST_ROUTE]: answers });
  page = renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "Could not load the drafted reports. Try again",
  );
  expect(screen.queryByText("Loading drafted reports…")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  await userEvent.click(button("Try again"));
  // With no draft: the association's name and the one line.
  const none = await screen.findByText("No report was drafted yet.");
  expect(none.className).toBe("status");
  // The one line stands right under the title: no line names the
  // association.
  expect(none.previousElementSibling?.tagName).toBe("H1");
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(failing.seen()).toEqual([LIST_ROUTE, LIST_ROUTE]);
  page.unmount();
  queryClient.clear();

  // A 404: the sentence the packets page has for it, and nothing else
  // under the heading and the links.
  stubFetch({ [LIST_ROUTE]: () => json(404, { detail: "not found" }) });
  renderPage();
  const said = await screen.findByText("No such association.");
  const heading = screen.getByRole("heading", { level: 1 });
  // Right under the heading: the page has no line of links.
  expect(heading.nextElementSibling).toBe(said);
  expect(said.nextElementSibling).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

// protects=what a draft has come to is a pill of the look's colour, and only where an element holds the state and nothing else: Waiting in amber, Made as drafted in green, Not used in grey, Needs a person in amber with the stored reason under it;
// fails_when=a state reads other words, has another colour, is not a pill, or the reason is itself drawn as a pill;
// no_claim=the colours behind the classes are the style sheet's, which styles.test.ts reads.
test("each state of a draft is its pill", async () => {
  const months = [
    ["2025-04", "pending", "To decide", "pill amber"],
    ["2025-03", "approved", "Made as drafted", "pill green"],
    ["2025-02", "rejected", "Not used", "pill grey"],
  ] as const;
  stubFetch({
    [LIST_ROUTE]: () =>
      json(
        200,
        list([
          ...months.map(([label, status], place) =>
            draft({
              id: `01960000-0000-7000-8000-00000000010${place}`,
              period: { label, first_day: `${label}-01` },
              status,
            }),
          ),
          needsPerson(),
        ]),
      ),
  });
  renderPage(staff("read_only"));

  await card("April 2025");
  const pills = Array.from(document.querySelectorAll(".pill")).map((pill) => [
    pill.closest("section")?.querySelector("h3")?.textContent,
    pill.textContent,
    pill.className,
    pill.tagName,
  ]);
  expect(pills).toEqual([
    ["April 2025", "To decide", "pill amber", "SPAN"],
    ["March 2025", "Made as drafted", "pill green", "SPAN"],
    ["February 2025", "Not used", "pill grey", "SPAN"],
    ["December 2024", "Needs a person", "pill amber", "SPAN"],
  ]);
  // The pill stands beside the month, in the card's head, and the reason
  // under it is a sentence, not a pill.
  const december = await card("December 2024");
  const head = december.querySelector(".report-head") as HTMLElement;
  expect(Array.from(head.children).map((child) => child.tagName)).toEqual([
    "H3",
    "SPAN",
  ]);
  const reason = head.nextElementSibling as HTMLElement;
  expect(reason.className).toBe("report-reason");
  expect(reason.textContent).toBe(
    "The model refused to write this month's report.",
  );
  // No other draft shows a reason.
  expect(document.querySelectorAll(".report-reason")).toHaveLength(1);
});

// protects=a manager makes the packet as it was drafted: one press approves the draft's proposal, the drafts are read again, and the packet that was made can be opened;
// fails_when=another command or another proposal is sent, the drafts are not read again, the link leads to another packet, or cached packets are kept;
// no_claim=requests are stubbed; that the approval makes the packet with the draft's note is the server's.
test("Make packet as drafted approves the proposal and links to the packet", async () => {
  let items = [draft()];
  const { calls, seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    [APPROVE_ROUTE]: () => {
      items = [draft({ status: "approved", packet_made: true })];
      return approved();
    },
  });
  // What the packets pages had read is forgotten once a packet is made.
  queryClient.setQueryData(packetsKey(ASSOCIATION_ID), { stale: true });
  renderPage();

  const january = await card();
  expect(within(january).getByText("To decide")).toBeTruthy();
  expect(
    within(january)
      .getAllByRole("button")
      .map((each) => each.textContent),
  ).toEqual(["Make packet as drafted", "Change the report", "Reject"]);
  expect(button("Make packet as drafted").className).toBe("primary");
  expect(screen.queryByRole("link", { name: "Open the packet" })).toBeNull();

  await userEvent.click(button("Make packet as drafted"));
  expect(await within(january).findByText("Made as drafted")).toBeTruthy();
  const posted = await sent(calls);
  expect(posted.map(({ command, payload }) => [command, payload])).toEqual([
    ["approve_proposal", { proposal_id: PROPOSAL_ID }],
  ]);
  expect(posted[0]?.key).toMatch(/^[0-9a-f-]{36}$/);
  // Read once at first and once after the command.
  expect(reads(seen)).toBe(2);
  // The draft no longer waits: none of the three ways on is offered.
  expect(within(january).queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  const link = within(january).getByRole("link", { name: "Open the packet" });
  expect(link.getAttribute("href")).toBe(`${PACKETS}/${PACKET_ID}`);
  expect(queryClient.getQueryData(packetsKey(ASSOCIATION_ID))).toBeUndefined();
  // The drafts themselves are kept under a key of their own.
  expect(queryClient.getQueryData(reportsKey(ASSOCIATION_ID))).toBeTruthy();
});

// protects=a draft is not made into a packet as drafted once a packet of the month exists or the month's figures have changed: the button is not offered, and the page says which;
// fails_when=the button is offered in one of the three cases, the sentence is missing or another, or both sentences show when both are so;
// no_claim=requests are stubbed; the two flags are the server's.
test.each([
  ["a packet was made", true, false, "A packet of this month was made since."],
  ["the figures changed", false, true, "The figures changed since this draft."],
  [
    "both are so, with the packet's sentence",
    true,
    true,
    "A packet of this month was made since.",
  ],
])(
  "Make packet as drafted is not offered when %s",
  async (_name, packetMadeSince, figuresChanged, sentence) => {
    const { calls } = stubFetch({
      [LIST_ROUTE]: () =>
        json(
          200,
          list([
            draft({
              packet_made: packetMadeSince,
              figures_changed: figuresChanged,
            }),
          ]),
        ),
    });
    renderPage();
    const january = await card();
    expect(
      within(january)
        .getAllByRole("button")
        .map((each) => each.textContent),
    ).toEqual(["Change the report", "Reject"]);
    const said = within(january).getByText(sentence);
    expect(said.className).toBe("report-since");
    expect(january.querySelectorAll(".report-since")).toHaveLength(1);
    // It is said as a sentence, not as an error.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(await sent(calls)).toEqual([]);
  },
);

// protects=a manager changes the report and makes the packet with it: the packet is made with the changed note and the draft's proposal is then rejected with the spec's reason, in that order, and the packet can be opened;
// fails_when=the rejection is sent first or not at all, the note sent is the draft's, the reason is another, or the drafts are not read again;
// no_claim=requests are stubbed.
test("Make packet with changes makes the packet and then rejects the draft", async () => {
  let items = [draft()];
  const { calls, seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    [MAKE_ROUTE]: () => {
      items = [draft({ packet_made: true })];
      return packetMade();
    },
    [REJECT_ROUTE]: () => {
      items = [draft({ status: "rejected", packet_made: true })];
      return rejected();
    },
  });
  renderPage(staff("accountant"));
  const january = await card();
  expect(screen.queryByLabelText("Manager's note")).toBeNull();

  // "Change the report" opens the note, filled with the draft's.
  await userEvent.click(button("Change the report"));
  expect(noteBox().value).toBe(NOTE);
  expect(noteBox().maxLength).toBe(5000);
  expect(
    within(january)
      .getAllByRole("button")
      .map((each) => each.textContent),
  ).toEqual(["Make packet with changes", "Cancel"]);
  // "Cancel" closes it and sends nothing.
  await userEvent.click(button("Cancel"));
  expect(screen.queryByLabelText("Manager's note")).toBeNull();
  expect(await sent(calls)).toEqual([]);

  await userEvent.click(button("Change the report"));
  fireEvent.change(noteBox(), {
    target: { value: "  The roof was repaired.\n\nDues are on time. " },
  });
  await userEvent.click(button("Make packet with changes"));
  expect(await within(january).findByText("Not used")).toBeTruthy();

  const posted = await sent(calls);
  expect(posted.map(({ command, payload }) => [command, payload])).toEqual([
    [
      "make_board_packet",
      {
        association_id: ASSOCIATION_ID,
        period: "2025-01",
        note: "The roof was repaired.\n\nDues are on time.",
      },
    ],
    [
      "reject_proposal",
      { proposal_id: PROPOSAL_ID, reason: "made with changes" },
    ],
  ]);
  expect(posted[0]?.key).not.toBe(posted[1]?.key);
  expect(reads(seen)).toBe(2);
  expect(within(january).queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(
    within(january)
      .getByRole("link", { name: "Open the packet" })
      .getAttribute("href"),
  ).toBe(`${PACKETS}/${PACKET_ID}`);
});

// protects=the changed report is held to the 5,000 characters a packet's note may have, as the packet's own form holds its note;
// fails_when=a 5,001st character is taken, typed or pasted, or the line that says how many are left is wrong;
// no_claim=requests are stubbed; the server holds the note to the same length itself.
test("the changed report takes 5,000 characters and no more", async () => {
  const { calls } = stubFetch({
    [LIST_ROUTE]: () => json(200, list([draft({ note: "A short report." })])),
    [MAKE_ROUTE]: () => refused(409, "period_open"),
  });
  renderPage();
  await card();
  await userEvent.click(button("Change the report"));
  expect(noteBox().value).toBe("A short report.");
  expect(screen.getByText("4,985 characters left")).toBeTruthy();
  fireEvent.change(noteBox(), { target: { value: "x".repeat(4999) } });
  expect(screen.getByText("1 character left")).toBeTruthy();
  await userEvent.type(noteBox(), "yz");
  expect(noteBox().value).toHaveLength(5000);
  expect(noteBox().value.endsWith("xy")).toBe(true);
  expect(screen.getByText("0 characters left")).toBeTruthy();
  fireEvent.change(noteBox(), { target: { value: "w".repeat(5001) } });
  expect(noteBox().value).toBe("w".repeat(5000));
  await userEvent.click(button("Make packet with changes"));
  await screen.findByRole("alert");
  expect((await sent(calls))[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    period: "2025-01",
    note: "w".repeat(5000),
  });
});

// protects=a report that was emptied is sent as no note, and a note is sent trimmed and with no NUL character, as the packet's form sends its own;
// fails_when=an empty text, white space or a NUL character reaches the server as a note;
// no_claim=requests are stubbed.
test.each([
  ["an emptied note", "", null],
  ["a note of spaces only", "  \n \t ", null],
  ["a note of a NUL character and spaces", " \u0000 \u0000", null],
  [
    "a note with a NUL character in it",
    " Dues\u0000 are up.\u0000 ",
    "Dues are up.",
  ],
])("sends %s as it should be sent", async (_name, typed, note) => {
  const { calls } = stubFetch({
    [LIST_ROUTE]: () => json(200, list([draft()])),
    [MAKE_ROUTE]: () => refused(409, "period_open"),
  });
  renderPage();
  await card();
  await userEvent.click(button("Change the report"));
  fireEvent.change(noteBox(), { target: { value: typed } });
  await userEvent.click(button("Make packet with changes"));
  await screen.findByRole("alert");
  expect((await sent(calls))[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    period: "2025-01",
    note,
  });
});

// protects=when the packet is made and the draft's rejection then fails, the person is told so in the spec's words, can open the packet, and still has the draft to reject; when the packet itself is not made, nothing is rejected;
// fails_when=a failed second call is silent or reads as a failed first, the draft is rejected after a packet that was not made, or the packet's link is missing;
// no_claim=requests are stubbed.
test.each([
  ["is refused", () => refused(409, "proposal_not_pending")],
  ["gets no answer", () => noAnswer()],
  [
    "fails at a gateway",
    () => new Response("<html>Bad Gateway</html>", { status: 502 }),
  ],
])(
  "says the draft still waits when the second call %s",
  async (_name, second) => {
    let items = [draft()];
    const { calls, seen } = stubFetch({
      [LIST_ROUTE]: () => json(200, list(items)),
      [MAKE_ROUTE]: () => {
        items = [draft({ packet_made: true })];
        return packetMade();
      },
      [REJECT_ROUTE]: second,
    });
    renderPage();
    const january = await card();
    await userEvent.click(button("Change the report"));
    fireEvent.change(noteBox(), { target: { value: "Changed." } });
    await userEvent.click(button("Make packet with changes"));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(
      "The packet was made. The draft still waits: reject it.",
    );
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect((await sent(calls)).map(({ command }) => command)).toEqual([
      "make_board_packet",
      "reject_proposal",
    ]);
    // The drafts were read again: the draft still waits, a packet of its
    // month exists, and so it is no longer offered as drafted.
    expect(reads(seen)).toBe(2);
    expect(within(january).getByText("To decide")).toBeTruthy();
    expect(
      within(january).getByText("A packet of this month was made since."),
    ).toBeTruthy();
    expect(
      within(january)
        .getAllByRole("button")
        .map((each) => each.textContent),
    ).toEqual(["Change the report", "Reject"]);
    expect(
      within(january)
        .getByRole("link", { name: "Open the packet" })
        .getAttribute("href"),
    ).toBe(`${PACKETS}/${PACKET_ID}`);
  },
);

// protects=when the packet could not be made with the changed report, the draft is left as it is: nothing is rejected, the refusal shows with its code, and the form keeps what was typed;
// fails_when=the rejection is sent after a packet that was not made, the refusal is silent, or what was typed is lost;
// no_claim=requests are stubbed.
test("rejects nothing when the packet could not be made", async () => {
  const { calls, seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list([draft()])),
    [MAKE_ROUTE]: () => refused(409, "period_open"),
  });
  renderPage();
  const january = await card();
  await userEvent.click(button("Change the report"));
  fireEvent.change(noteBox(), { target: { value: "Changed." } });
  await userEvent.click(button("Make packet with changes"));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("The packet could not be made: period_open");
  expect((await sent(calls)).map(({ command }) => command)).toEqual([
    "make_board_packet",
  ]);
  expect(reads(seen)).toBe(2);
  // The form stays open with what was typed, ready to be sent again.
  expect(noteBox().value).toBe("Changed.");
  expect(button("Make packet with changes").disabled).toBe(false);
  expect(
    within(january).queryByRole("link", { name: "Open the packet" }),
  ).toBeNull();
});

// protects=a manager rejects a draft, with a reason or with none, as the invoice inbox rejects a coding;
// fails_when=another command is sent, an empty reason is sent as a reason, the reason typed is lost, or the drafts are not read again;
// no_claim=requests are stubbed.
test.each([
  [
    "with a reason",
    "  The auditor will write it. ",
    "The auditor will write it.",
  ],
  ["with no reason", "   ", undefined],
])("Reject sends reject_proposal %s", async (_name, typed, reason) => {
  let items = [draft()];
  const { calls, seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    [REJECT_ROUTE]: () => {
      items = [draft({ status: "rejected" })];
      return rejected();
    },
  });
  renderPage(staff("admin"));
  const january = await card();
  await userEvent.click(button("Reject"));
  const box = screen.getByLabelText("Reason") as HTMLInputElement;
  expect(box.maxLength).toBe(2000);
  expect(
    within(january)
      .getAllByRole("button")
      .map((each) => each.textContent),
  ).toEqual(["Record rejection", "Cancel"]);
  await userEvent.type(box, typed);
  await userEvent.click(button("Record rejection"));

  expect(await within(january).findByText("Not used")).toBeTruthy();
  const posted = await sent(calls);
  expect(posted.map(({ command, payload }) => [command, payload])).toEqual([
    [
      "reject_proposal",
      reason === undefined
        ? { proposal_id: PROPOSAL_ID }
        : { proposal_id: PROPOSAL_ID, reason },
    ],
  ]);
  expect(reads(seen)).toBe(2);
  expect(within(january).queryByRole("button")).toBeNull();
  // No packet was made from the page: there is none to open.
  expect(screen.queryByRole("link", { name: "Open the packet" })).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=a press whose answer was lost, sent again, is the same call: it goes out under the same key, so the server replays it and nothing is done twice, for each of the three ways on;
// fails_when=a second press of the same thing sends a new key, or two different commands share one;
// no_claim=requests are stubbed; the key lives as long as the page, so not across a reload.
test("test_a_second_press_sends_the_same_key", async () => {
  let items = [draft()];
  const { calls } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    // As drafted: no answer, and then no answer again.
    [APPROVE_ROUTE]: inTurn(noAnswer, noAnswer),
    // With changes: the packet is made, twice asked for and once made.
    [MAKE_ROUTE]: inTurn(() => {
      items = [draft({ packet_made: true })];
      return packetMade();
    }, packetMade),
    // The rejection after it gets no answer, and then no answer again; a
    // rejection by "Reject" gets none, and then is carried out.
    [REJECT_ROUTE]: inTurn(noAnswer, noAnswer, noAnswer, () => {
      items = [draft({ status: "rejected", packet_made: true })];
      return rejected();
    }),
  });
  renderPage();
  const january = await card();

  // "Make packet as drafted", twice.
  await userEvent.click(button("Make packet as drafted"));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The drafts have been read again.",
  );
  await userEvent.click(button("Make packet as drafted"));
  await vi.waitFor(async () => expect(await sent(calls)).toHaveLength(2));

  // "Make packet with changes", twice, with the same changed note.
  await userEvent.click(button("Change the report"));
  fireEvent.change(noteBox(), { target: { value: "Changed." } });
  await userEvent.click(button("Make packet with changes"));
  await vi.waitFor(async () => expect(await sent(calls)).toHaveLength(4));
  await within(january).findByText("A packet of this month was made since.");
  await userEvent.click(button("Change the report"));
  // What was typed is still there.
  expect(noteBox().value).toBe("Changed.");
  await userEvent.click(button("Make packet with changes"));
  await vi.waitFor(async () => expect(await sent(calls)).toHaveLength(6));
  await vi.waitFor(() => expect(button("Reject").disabled).toBe(false));

  // "Reject", twice, with the same reason.
  await userEvent.click(button("Reject"));
  await userEvent.type(screen.getByLabelText("Reason"), "Not needed.");
  await userEvent.click(button("Record rejection"));
  await vi.waitFor(async () => expect(await sent(calls)).toHaveLength(7));
  await vi.waitFor(() =>
    expect(button("Record rejection").disabled).toBe(false),
  );
  await userEvent.click(button("Record rejection"));
  expect(await within(january).findByText("Not used")).toBeTruthy();

  const posted = await sent(calls);
  expect(posted.map(({ command }) => command)).toEqual([
    "approve_proposal",
    "approve_proposal",
    "make_board_packet",
    "reject_proposal",
    "make_board_packet",
    "reject_proposal",
    "reject_proposal",
    "reject_proposal",
  ]);
  const keys = posted.map(({ key }) => key);
  // The same call again has the key it had.
  expect(keys[1]).toBe(keys[0]);
  expect(keys[4]).toBe(keys[2]);
  expect(keys[5]).toBe(keys[3]);
  expect(keys[7]).toBe(keys[6]);
  expect(posted[4]?.payload).toEqual(posted[2]?.payload);
  // Another command, and the same command with another payload, has a key
  // of its own: four keys for the four different calls.
  expect(new Set(keys).size).toBe(4);
  expect(posted[6]?.payload).toEqual({
    proposal_id: PROPOSAL_ID,
    reason: "Not needed.",
  });
});

// protects=a command that is refused says so with the refusal's code, and the drafts are read again, so that a draft someone else decided meanwhile shows its new state, with the message still there;
// fails_when=a refusal is silent, shows no code, the drafts are not read again, or the message goes when the draft no longer waits;
// no_claim=requests are stubbed; the codes are the server's.
test.each([
  [
    "Make packet as drafted",
    APPROVE_ROUTE,
    () => refused(409, "proposal_not_pending"),
    "The packet could not be made: proposal_not_pending",
  ],
  [
    "Make packet as drafted",
    APPROVE_ROUTE,
    () =>
      json(500, {
        outcome: "failed",
        error_code: "internal_error",
        detail: "internal error",
        audit_id: AUDIT_ID,
      }),
    "The packet could not be made: internal_error",
  ],
  [
    "Make packet as drafted",
    APPROVE_ROUTE,
    () => refused(403, "forbidden"),
    "Your role cannot do this.",
  ],
  [
    "Make packet as drafted",
    APPROVE_ROUTE,
    () => json(400, { detail: "Bad request" }),
    "The packet could not be made.",
  ],
  [
    "Record rejection",
    REJECT_ROUTE,
    () => refused(409, "proposal_not_pending"),
    "The draft could not be rejected: proposal_not_pending",
  ],
  [
    "Record rejection",
    REJECT_ROUTE,
    () => noAnswer(),
    "The result is not known. The drafts have been read again.",
  ],
  // An answer of 500 or more with no code, such as a gateway's, says
  // nothing of what became of the command: it is not read as a refusal.
  [
    "Make packet as drafted",
    APPROVE_ROUTE,
    () => new Response("<html>Bad Gateway</html>", { status: 502 }),
    "The result is not known. The drafts have been read again.",
  ],
])(
  "a refusal of %s is shown and the drafts are read again",
  async (name, route, answer, message) => {
    let items = [draft()];
    const { calls, seen } = stubFetch({
      [LIST_ROUTE]: () => json(200, list(items)),
      [route]: () => {
        // Someone else rejected the draft meanwhile.
        items = [draft({ status: "rejected" })];
        return answer();
      },
    });
    renderPage();
    const january = await card();
    if (name === "Record rejection") {
      await userEvent.click(button("Reject"));
    }
    await userEvent.click(button(name));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(message);
    expect(alert.className).toBe("error");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(await sent(calls)).toHaveLength(1);
    // Read again: the draft shows its new state, with the message still
    // in its card, and nothing more can be sent for it.
    expect(reads(seen)).toBe(2);
    expect(await within(january).findByText("Not used")).toBeTruthy();
    expect(within(january).queryByText("To decide")).toBeNull();
    expect(january.contains(alert)).toBe(true);
    expect(within(january).queryByRole("button")).toBeNull();
  },
);

// protects=a draft stays on the page while the drafts are read again after a command, so that what the command left in its card, the link to the packet it made, is not lost;
// fails_when=the cards give way to the loading line while the second read is on its way, or the link to the packet is gone once it has come back;
// no_claim=requests are stubbed; the second read is held by the test.
test("a draft stays on the page while the drafts are read again", async () => {
  let release: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [LIST_ROUTE]: inTurn(
      () => json(200, list([draft()])),
      () =>
        new Promise<Response>((resolve) => {
          release = resolve;
        }),
    ),
    [APPROVE_ROUTE]: () => approved(),
  });
  renderPage();
  const january = await card();
  await userEvent.click(button("Make packet as drafted"));
  await vi.waitFor(() => expect(release).toBeDefined());
  // The second read is on its way: the card is still there, as it was.
  expect(reads(seen)).toBe(2);
  expect(screen.queryByText("Loading drafted reports…")).toBeNull();
  expect(document.body.contains(january)).toBe(true);
  expect(within(january).getByText("To decide")).toBeTruthy();

  release?.(
    json(200, list([draft({ status: "approved", packet_made: true })])),
  );
  expect(await within(january).findByText("Made as drafted")).toBeTruthy();
  expect(document.body.contains(january)).toBe(true);
  expect(
    within(january)
      .getByRole("link", { name: "Open the packet" })
      .getAttribute("href"),
  ).toBe(`${PACKETS}/${PACKET_ID}`);
});

// protects=nothing more is sent for a draft while a command of it is on its way;
// fails_when=a second press while the first is unanswered sends a second call;
// no_claim=requests are stubbed.
test("the buttons are disabled while a command is on its way", async () => {
  let answer: ((response: Response) => void) | undefined;
  let items = [draft()];
  const { calls } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    [APPROVE_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage();
  const january = await card();
  await userEvent.click(button("Make packet as drafted"));
  await vi.waitFor(() => expect(answer).toBeDefined());
  for (const each of within(january).getAllByRole("button")) {
    expect((each as HTMLButtonElement).disabled).toBe(true);
  }
  await userEvent.click(button("Make packet as drafted"));
  expect(await sent(calls)).toHaveLength(1);

  items = [draft({ status: "approved", packet_made: true })];
  answer?.(approved());
  expect(await within(january).findByText("Made as drafted")).toBeTruthy();
});

// protects=only a member who may make a packet is offered the three ways on; a read-only member reads the draft and can do nothing with it;
// fails_when=a read-only member is shown one of the three buttons or one of the two sentences about them, or one of the three roles is shown none;
// no_claim=the server decides who may; this only chooses what is shown.
test("a read-only member is offered none of the three ways on", async () => {
  const { calls } = stubFetch({
    [LIST_ROUTE]: () =>
      json(200, list([draft({ packet_made: true }), needsPerson()])),
  });
  renderPage(staff("read_only"));
  const january = await card();
  expect(within(january).getByText("To decide")).toBeTruthy();
  expect(january.querySelectorAll(".report-statement")).toHaveLength(5);
  expect(screen.queryByRole("button")).toBeNull();
  expect(january.querySelector(".report-ways")).toBeNull();
  expect(
    screen.queryByText("A packet of this month was made since."),
  ).toBeNull();
  expect(screen.queryByLabelText("Manager's note")).toBeNull();
  expect(await sent(calls)).toEqual([]);
});

// protects=each of the three roles that may make a packet is offered the three ways on, for a draft that waits and for no other draft;
// fails_when=one of the roles is offered none, or a draft that was decided or needs a person is offered a way on;
// no_claim=the server decides who may; this only chooses what is shown.
test.each(["admin", "accountant", "manager"] as const)(
  "a member of the role %s is offered the three ways on, for a draft that waits and for no other",
  async (role) => {
    stubFetch({
      [LIST_ROUTE]: () =>
        json(
          200,
          list([
            draft(),
            needsPerson(),
            draft({
              id: "01960000-0000-7000-8000-0000000000b3",
              period: { label: "2024-11", first_day: "2024-11-01" },
              status: "approved",
              packet_made: true,
            }),
            draft({
              id: "01960000-0000-7000-8000-0000000000b4",
              period: { label: "2024-10", first_day: "2024-10-01" },
              status: "rejected",
            }),
          ]),
        ),
    });
    renderPage(staff(role));
    const january = await card();
    expect(
      within(january)
        .getAllByRole("button")
        .map((each) => each.textContent),
    ).toEqual(["Make packet as drafted", "Change the report", "Reject"]);
    // Every button of the page is one of that card's.
    expect(screen.getAllByRole("button")).toHaveLength(3);
    expect(document.querySelectorAll(".report-ways")).toHaveLength(1);
  },
);

// protects=whatever the server sends is shown as text: a sentence, a reason, a vendor's name, an invoice number, a figure's text, a note and an association's name can hold markup and none of it is drawn as markup;
// fails_when=a `b`, `i`, `u`, `em` or `script` element is made from a text of the server's;
// no_claim=React escapes text; this holds the page to never setting HTML.
test("a text with markup in it is shown as text", async () => {
  const marked = "<b>bold</b> & <script>alert(1)</script>";
  stubFetch({
    [LIST_ROUTE]: () =>
      json(200, {
        association: { id: ASSOCIATION_ID, name: "<i>Abbott</i> Townhomes" },
        items: [
          draft({
            note: `<u>${marked}</u>`,
            statements: [
              {
                kind: "bills_waiting",
                text: marked,
                figures: [
                  {
                    name: "vendors.owed",
                    text: "<em>Owed</em> to vendors",
                    value: "<b>1.00</b>",
                  },
                ],
                bills: [
                  {
                    vendor: "<b>Ash</b> & Co",
                    invoice_number: "<i>AC-9</i>",
                    invoice_date: "2025-01-28",
                    amount: "<u>6,250.00</u>",
                  },
                ],
              },
            ],
          }),
          needsPerson({ reason: `<b>Refused</b>: ${marked}` }),
        ],
      }),
  });
  const { container } = renderPage();
  const january = await card();
  expect(container.querySelector("b, i, u, em, script")).toBeNull();
  // The page shows no name of the association: that a name with markup is
  // shown as text is held where the name is shown, in the header's test.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(january.querySelector(".statement-text")?.textContent).toBe(marked);
  expect(january.querySelector(".statement-rests")?.textContent).toBe(
    "<em>Owed</em> to vendors<b>1.00</b><b>Ash</b> & Co, invoice <i>AC-9</i><u>6,250.00</u>",
  );
  expect(
    (await card("December 2024")).querySelector(".report-reason")?.textContent,
  ).toBe(`<b>Refused</b>: ${marked}`);
  // The note, in the box that changes it.
  await userEvent.click(button("Change the report"));
  expect(noteBox().value).toBe(`<u>${marked}</u>`);
  expect(container.querySelector("b, i, u, em, script")).toBeNull();
  expect(container.innerHTML).not.toContain("<script");
});

/** The page's own links and every other word of the packets page in one
 * of its states: the text of each element under the page's `section`. */
function packetsPageWords(): string[] {
  const section = screen.getByRole("heading", { level: 1 })
    .parentElement as HTMLElement;
  return Array.from(section.children).map((child) => child.textContent ?? "");
}

// protects=the packets page leads to the drafted reports from every state, by a line under its title that holds that one link and no other, names the association in no line of its own, and says nothing else it did not say before;
// fails_when=the link is missing in a state or leads elsewhere, another link stands beside it, a line with the association's name is shown, or another word of the page changed;
// no_claim=requests are stubbed; the page's own tests hold its form and its table.
test("the packets page links to the drafted reports in every state, and its other words are as they were", async () => {
  const periods = [
    {
      label: "2025-01",
      first_day: "2025-01-01",
      last_day: "2025-01-31",
      status: "closed",
      closed_at: "2025-02-04T00:05:00.000000Z",
    },
  ];
  const states: [
    string,
    () => Response | Promise<Response>,
    () => Response | Promise<Response>,
    string[],
  ][] = [
    [
      "loading",
      () => new Promise<Response>(() => {}),
      () => new Promise<Response>(() => {}),
      ["Loading packets…"],
    ],
    [
      "a failed read",
      () => json(500, { detail: "Server error" }),
      () => json(200, { items: periods }),
      ["Could not load the packets. Read again"],
    ],
    [
      "no such association",
      () => json(404, { detail: "not found" }),
      () => json(404, { detail: "not found" }),
      ["No such association."],
    ],
    [
      "no ledger",
      () =>
        json(200, {
          association: ASSOCIATION,
          items: [],
          drafts_to_decide: [],
        }),
      () => json(404, { detail: "not found" }),
      ["This association has no ledger yet."],
    ],
    [
      "no packet yet",
      () =>
        json(200, {
          association: ASSOCIATION,
          items: [],
          drafts_to_decide: [],
        }),
      () => json(200, { items: periods }),
      // The button that opens the form, above the table: the form waits
      // behind it, and is not drawn. January is closed and has no packet,
      // so the table stands with its seven headings and January's row, and
      // the sentence of a page with nothing to list is not shown. Last, the
      // list of what boards commonly review
      // (docs/specs/b1-the-boards-monthly-list.md), for the one closed
      // month, which has no packet: its heading, its two sentences, its
      // field, its line about the packet, and its table of two columns.
      [
        "Make a packet",
        [
          "Month",
          "Version",
          "Made",
          "By",
          "Note",
          "Given to the board",
          "Ratified",
          "January 2025",
          "No packet yet",
          "What stands under Given to the board and under Ratified is what the person named recorded here. The product sent nothing to the board.",
        ].join(""),
        [
          "What boards commonly review",
          "Things boards commonly review each month, drawn from public guidance for community associations, with where each one is in the product for the month chosen and whether that month's latest packet holds it.",
          "This is not a statement of what any law or any association's documents ask for. A board's own counsel and documents decide that.",
          "List for",
          "January 2025",
          "January 2025 has no packet yet.",
          "A board commonly reviews",
          "In the product",
          "Reconciliation of the operating account",
          "Bank reconciliation: Operating account",
          "Reconciliation of the reserve account",
          "Bank reconciliation: Reserve account",
          "Actual income and expenses against the budget",
          "Income statement",
          "The bank's statements",
          "Not held as a document. The lines of each statement, as they were taken in, stand under its reconciliation on the Bank page.",
          "Income and expense statement",
          "Income statement",
          "Check register",
          "Check register",
          "General ledger",
          "General ledger",
          "Owners who are behind",
          "Owners' balances by age",
        ].join(""),
      ],
    ],
  ];
  for (const [name, packets, months, words] of states) {
    stubFetch({
      [PACKETS_ROUTE]: packets,
      [PERIODS_ROUTE]: months,
      // What the list reads, where it is drawn: the bank accounts.
      [`GET /api/associations/${ASSOCIATION_ID}/bank-accounts`]: () =>
        json(200, {
          items: [
            {
              id: "01960000-0000-7000-8000-0000000000e1",
              name: "Operating account",
              opened_on: "2025-01-01",
              account: { code: "1000", name: "Operating cash" },
              fund: { code: "operating", name: "Operating fund" },
            },
            {
              id: "01960000-0000-7000-8000-0000000000e2",
              name: "Reserve account",
              opened_on: "2025-01-01",
              account: { code: "1500", name: "Reserve cash" },
              fund: { code: "reserve", name: "Reserve fund" },
            },
          ],
        }),
    });
    queryClient.setQueryData(SESSION_KEY, staff("manager"));
    const page = renderAt(
      PACKETS,
      <Routes>
        <Route
          path="/associations/:associationId/board-packets"
          element={<BoardPackets />}
        />
      </Routes>,
    );
    await screen.findByText(words[0]?.split(" Read again")[0] ?? "");
    if (name === "no packet yet") {
      // The state that has a closed month: the list's words are read once
      // its table is drawn.
      await screen.findByRole("table", {
        name: "What boards commonly review",
      });
    }
    const links = screen.getByRole("heading", { level: 1 })
      .nextElementSibling as HTMLElement;
    expect(links.className, name).toBe("page-links");
    expect(
      within(links)
        .getAllByRole("link")
        .map((link) => [link.textContent, link.getAttribute("href")]),
      name,
    ).toEqual([["Drafted reports", PAGE]]);
    // The heading, the one link, and then the words the state had before,
    // but for the line with the association's name, which is gone.
    expect(packetsPageWords(), name).toEqual([
      "Board packets",
      "Drafted reports",
      ...words,
    ]);
    expect(screen.queryByText("Abbott Townhomes"), name).toBeNull();
    page.unmount();
    queryClient.clear();
    vi.unstubAllGlobals();
  }
});

// protects=the app draws the drafted reports at their own address, before the route of a packet, inside the shell with the Board packets tab marked, and the packets page's link leads there;
// fails_when=the address is taken for a packet's, the link leads elsewhere, or another tab is marked;
// no_claim=requests are stubbed; the browser test follows the same link against the real server.
test("the app shows the drafted reports at their route, and the packets page leads there", async () => {
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [PACKETS_ROUTE]: () =>
      json(200, {
        association: ASSOCIATION,
        items: [],
        drafts_to_decide: [],
      }),
    [PERIODS_ROUTE]: () => json(200, { items: [] }),
    [LIST_ROUTE]: () => json(200, list([draft()])),
  });
  renderAt(PACKETS, <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("No packet yet.");
  await userEvent.click(
    within(main).getByRole("link", { name: "Drafted reports" }),
  );
  expect(
    await within(main).findByRole("heading", {
      level: 1,
      name: "Drafted reports",
    }),
  ).toBeTruthy();
  expect(await within(main).findByText("To decide")).toBeTruthy();
  // It is not read as a packet: no packet was asked for.
  expect(screen.queryByText("No such packet.")).toBeNull();
  expect(seen().filter((line) => line.includes("/api/board-packets/"))).toEqual(
    [],
  );
  const tabs = screen.getByRole("navigation", { name: "Association" });
  expect(
    within(tabs)
      .getAllByRole("link")
      .filter((link) => link.hasAttribute("aria-current"))
      .map((link) => link.textContent),
  ).toEqual(["Board packets"]);
  // And back, by the tab: the drafted reports have no line of links.
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(
    within(main).queryByRole("link", { name: "Board packets" }),
  ).toBeNull();
  await userEvent.click(
    within(tabs).getByRole("link", { name: "Board packets" }),
  );
  expect(
    await within(main).findByRole("heading", {
      level: 1,
      name: "Board packets",
    }),
  ).toBeTruthy();
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

/** The page at an address of its own, as a signed-in manager sees it. */
function renderAtAddress(search: string) {
  queryClient.setQueryData(SESSION_KEY, staff("manager"));
  return renderAt(
    `${PAGE}${search}`,
    <Routes>
      <Route
        path="/associations/:associationId/board-packets/reports"
        element={<BoardReports />}
      />
    </Routes>,
  );
}

// protects=U4-28: a drafted report has an address of its own: with a month in the address the page shows that month's draft alone, and a link leads to all of them; a month with no draft is said, and without a month the page is as it was;
// fails_when=with `?period=` the page draws another month's card beside the month's, asks another reading or asks twice, lacks the link "All drafted reports" in a line of links under its title or leads it elsewhere than to the page without the month, the link is missing while the page loads, after a read that failed or for no such association, a month with no draft or a value that is no month shows every draft or the words of a page with none, or without `period` the page gains a line of links or another word;
// no_claim=the readings are stubbed: a draft of January 2025 that waits and one of December 2024 that needs a person.
test("with a month in the address the page shows that month's draft alone", async () => {
  const drafts = [draft(), needsPerson()];
  const { seen } = stubFetch({
    [LIST_ROUTE]: () => json(200, list(drafts)),
  });
  const all = (container: HTMLElement) => {
    const line = container.querySelector("p.page-links");
    return line === null
      ? null
      : Array.from(line.querySelectorAll("a")).map((link) => [
          link.textContent,
          link.getAttribute("href"),
        ]);
  };

  // January's card alone, under the title and the one link.
  let view = renderAtAddress("?period=2025-01");
  await card();
  expect(
    screen.getAllByRole("region").map((region) => region.className),
  ).toEqual(["report-draft"]);
  expect(
    screen.getAllByRole("heading", { level: 3 }).map((h3) => h3.textContent),
  ).toEqual(["January 2025"]);
  expect(screen.queryByRole("region", { name: "December 2024" })).toBeNull();
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Drafted reports");
  expect(heading.nextElementSibling?.className).toBe("page-links");
  expect(heading.nextElementSibling?.textContent).toBe("All drafted reports");
  expect(all(view.container)).toEqual([["All drafted reports", PAGE]]);
  // The page asks its one reading, once, with no month.
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-report-drafts`,
  ]);
  view.unmount();
  queryClient.clear();

  // December's, which needs a person.
  view = renderAtAddress("?period=2024-12");
  await card("December 2024");
  expect(screen.getAllByRole("region")).toHaveLength(1);
  expect(all(view.container)).toEqual([["All drafted reports", PAGE]]);
  view.unmount();
  queryClient.clear();

  // A month with no draft, and a value that is no month: the page says
  // so, under the same link, and draws no card.
  for (const search of ["?period=2025-02", "?period=soon", "?period="]) {
    view = renderAtAddress(search);
    const said = await screen.findByText(
      "No report was drafted for that month.",
    );
    expect(said.previousElementSibling?.className, search).toBe("page-links");
    expect(all(view.container), search).toEqual([
      ["All drafted reports", PAGE],
    ]);
    expect(screen.queryByRole("region"), search).toBeNull();
    expect(screen.queryByText("No report was drafted yet."), search).toBeNull();
    expect(view.container.textContent, search).toBe(
      [
        "Drafted reports",
        "All drafted reports",
        "No report was drafted for that month.",
      ].join(""),
    );
    view.unmount();
    queryClient.clear();
  }

  // The link stands in every state of the page while the address names a
  // month: while it loads, after a read that failed, and for no such
  // association.
  const states: [string, () => Response | Promise<Response>, string][] = [
    [
      "loading",
      () => new Promise<Response>(() => {}),
      "Loading drafted reports…",
    ],
    [
      "a failed read",
      () => json(500, { detail: "Server error" }),
      "Could not load the drafted reports.",
    ],
    [
      "no such association",
      () => json(404, { detail: "not found" }),
      "No such association.",
    ],
  ];
  for (const [name, answer, words] of states) {
    stubFetch({ [LIST_ROUTE]: answer });
    view = renderAtAddress("?period=2025-01");
    await screen.findByText(words, { exact: false });
    expect(all(view.container), name).toEqual([["All drafted reports", PAGE]]);
    expect(
      screen.getByRole("heading", { level: 1 }).nextElementSibling?.className,
      name,
    ).toBe("page-links");
    view.unmount();
    queryClient.clear();
    // And without a month, the same state has no line of links.
    stubFetch({ [LIST_ROUTE]: answer });
    view = renderAtAddress("");
    await screen.findByText(words, { exact: false });
    expect(all(view.container), name).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // Without a month the page is as it was: every draft, the newest month
  // first, and no line of links under its title.
  stubFetch({ [LIST_ROUTE]: () => json(200, list(drafts)) });
  view = renderAtAddress("");
  await card();
  expect(
    screen.getAllByRole("heading", { level: 3 }).map((h3) => h3.textContent),
  ).toEqual(["January 2025", "December 2024"]);
  expect(all(view.container)).toBeNull();
  expect(
    screen.getByRole("heading", { level: 1 }).nextElementSibling?.className,
  ).toBe("report-draft");
  expect(screen.queryByText("All drafted reports")).toBeNull();
  view.unmount();
  queryClient.clear();
  // And with no draft at all it says what it said.
  stubFetch({ [LIST_ROUTE]: () => json(200, list([])) });
  view = renderAtAddress("");
  expect(await screen.findByText("No report was drafted yet.")).toBeTruthy();
  expect(view.container.textContent).toBe(
    ["Drafted reports", "No report was drafted yet."].join(""),
  );

  // Following the link from a month's address shows every draft.
  view.unmount();
  queryClient.clear();
  stubFetch({ [LIST_ROUTE]: () => json(200, list(drafts)) });
  renderAtAddress("?period=2025-01");
  await card();
  await userEvent.click(
    screen.getByRole("link", { name: "All drafted reports" }),
  );
  await card("December 2024");
  expect(screen.getAllByRole("region")).toHaveLength(2);
  expect(
    screen.queryByRole("link", { name: "All drafted reports" }),
  ).toBeNull();
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

/** Whether the key of the shell's count has been invalidated since a test
 * put an answer under it. */
function waitingIsStale(): boolean | undefined {
  return queryClient.getQueryState(WAITING_KEY)?.isInvalidated;
}

/** Puts an answer under the key of the shell's count, as a shell that was
 * drawn would hold one. */
function holdWaiting(): void {
  queryClient.setQueryData(WAITING_KEY, {
    work: 5,
    invoice_emails: 0,
    questionnaires: 0,
  });
}

// protects=U5-21: the count beside the side links follows a drafted report that was decided: each of the three ways on says that what waits has changed, once, when its command or its run of two commands was carried out, and at no other time;
// fails_when=the key of the shell's count is not invalidated after "Make packet as drafted", after "Make packet with changes", also where the rejection that follows the packet fails, or after "Record rejection"; or it is invalidated by a way on whose command was refused or got no answer, by a packet that could not be made with the changed report, or by a form that was opened and cancelled; or the page itself asks the count;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here; that the shell then asks its reading once more is held by the shell's own test. Whether the key is invalidated before or after the drafts are read again is not held: it is held once the drafts have been read again.
test("each of the three ways on says that what waits has changed, and a refusal and a cancel do not", async () => {
  // What each case presses, what the server answers, the words that stand
  // once the drafts were read again, and whether what waits has changed.
  const cases: {
    name: string;
    routes: Record<string, () => Response | Promise<Response>>;
    press: () => Promise<void>;
    /** What the draft has come to when the drafts are read again. */
    left: Partial<Draft>;
    after: string;
    changed: boolean;
  }[] = [
    {
      name: "made as drafted",
      routes: { [APPROVE_ROUTE]: () => approved() },
      press: () => userEvent.click(button("Make packet as drafted")),
      left: { status: "approved", packet_made: true },
      after: "Made as drafted",
      changed: true,
    },
    {
      name: "as drafted, refused",
      routes: {
        [APPROVE_ROUTE]: () => refused(409, "proposal_not_pending"),
      },
      press: () => userEvent.click(button("Make packet as drafted")),
      left: {},
      after: "The packet could not be made: proposal_not_pending",
      changed: false,
    },
    {
      name: "as drafted, with no answer",
      routes: { [APPROVE_ROUTE]: () => noAnswer() },
      press: () => userEvent.click(button("Make packet as drafted")),
      left: {},
      after: "The result is not known. The drafts have been read again.",
      changed: false,
    },
    {
      name: "made with changes",
      routes: {
        [MAKE_ROUTE]: () => packetMade(),
        [REJECT_ROUTE]: () => rejected(),
      },
      press: async () => {
        await userEvent.click(button("Change the report"));
        fireEvent.change(noteBox(), { target: { value: "Changed." } });
        await userEvent.click(button("Make packet with changes"));
      },
      left: { status: "rejected", packet_made: true },
      after: "Open the packet",
      changed: true,
    },
    {
      name: "made with changes, the rejection refused",
      routes: {
        [MAKE_ROUTE]: () => packetMade(),
        [REJECT_ROUTE]: () => refused(409, "proposal_not_pending"),
      },
      press: async () => {
        await userEvent.click(button("Change the report"));
        fireEvent.change(noteBox(), { target: { value: "Changed." } });
        await userEvent.click(button("Make packet with changes"));
      },
      left: { packet_made: true },
      after: "The packet was made. The draft still waits: reject it.",
      changed: true,
    },
    {
      name: "with changes, the packet refused",
      routes: { [MAKE_ROUTE]: () => refused(409, "period_open") },
      press: async () => {
        await userEvent.click(button("Change the report"));
        fireEvent.change(noteBox(), { target: { value: "Changed." } });
        await userEvent.click(button("Make packet with changes"));
      },
      left: {},
      after: "The packet could not be made: period_open",
      changed: false,
    },
    {
      name: "rejected",
      routes: { [REJECT_ROUTE]: () => rejected() },
      press: async () => {
        await userEvent.click(button("Reject"));
        await userEvent.click(button("Record rejection"));
      },
      left: { status: "rejected" },
      after: "Not used",
      changed: true,
    },
    {
      name: "the rejection refused",
      routes: { [REJECT_ROUTE]: () => refused(403, "forbidden") },
      press: async () => {
        await userEvent.click(button("Reject"));
        await userEvent.click(button("Record rejection"));
      },
      left: {},
      after: "Your role cannot do this.",
      changed: false,
    },
  ];
  for (const { name, routes, press, left, after, changed } of cases) {
    let read = 0;
    const { calls, seen, seenAll } = stubFetch({
      [LIST_ROUTE]: () => {
        read += 1;
        return json(200, list([draft(read === 1 ? {} : left)]));
      },
      ...routes,
    });
    const view = renderPage();
    holdWaiting();
    await card();
    expect(waitingIsStale(), name).toBe(false);

    await press();
    // The drafts were read again: once at first and once after the way on.
    await vi.waitFor(() => expect(reads(seen), name).toBe(2));
    await vi.waitFor(() =>
      expect(document.body.textContent, name).toContain(after),
    );
    expect(waitingIsStale(), name).toBe(changed);
    expect(await sent(calls), name).toHaveLength(Object.keys(routes).length);
    // The page asked nothing for the count.
    expect(
      seenAll().filter((request) => request.includes("/api/work/waiting")),
      name,
    ).toEqual([]);
    view.unmount();
    queryClient.clear();
    vi.unstubAllGlobals();
  }

  // A form that was opened and cancelled, twice over: nothing is sent and
  // nothing is said of what waits.
  const { calls } = stubFetch({
    [LIST_ROUTE]: () => json(200, list([draft()])),
  });
  renderPage();
  holdWaiting();
  await card();
  await userEvent.click(button("Change the report"));
  fireEvent.change(noteBox(), { target: { value: "Changed." } });
  await userEvent.click(button("Cancel"));
  await userEvent.click(button("Reject"));
  await userEvent.type(screen.getByLabelText("Reason"), "No.");
  await userEvent.click(button("Cancel"));
  expect(await sent(calls)).toEqual([]);
  expect(waitingIsStale()).toBe(false);
});

// protects=U5-21: the line of a draft on the Board packets page does not outlive its draft: after a draft is rejected the packets' list is gone from what the page keeps, as it is after a packet was made, so that the Board packets page, opened next, asks its list again and draws no line for that draft;
// fails_when=after a rejection that was carried out the list kept under `packetsKey` is still kept; a rejection that was refused, or that got no answer, takes the kept list away; or the Board packets page, opened after a rejection, draws the line of the rejected draft from the list it kept, for however short a time, or does not ask its list again;
// no_claim=requests are stubbed. The second half draws the whole app, whose shell's own readings are answered by the stub and are not held here.
test("a rejected draft leaves the packets' list, so the packets page draws no line for it", async () => {
  // A rejection that was carried out: the kept list is gone.
  let items = [draft()];
  stubFetch({
    [LIST_ROUTE]: () => json(200, list(items)),
    [REJECT_ROUTE]: () => {
      items = [draft({ status: "rejected" })];
      return rejected();
    },
  });
  queryClient.setQueryData(packetsKey(ASSOCIATION_ID), { stale: true });
  let view = renderPage();
  let january = await card();
  await userEvent.click(button("Reject"));
  await userEvent.click(button("Record rejection"));
  expect(await within(january).findByText("Not used")).toBeTruthy();
  expect(queryClient.getQueryData(packetsKey(ASSOCIATION_ID))).toBeUndefined();
  // The drafts themselves are kept under a key of their own.
  expect(queryClient.getQueryData(reportsKey(ASSOCIATION_ID))).toBeTruthy();
  view.unmount();
  queryClient.clear();
  vi.unstubAllGlobals();

  // A rejection that was refused, and one with no answer: the kept list is
  // left as it was.
  for (const answer of [
    () => refused(409, "proposal_not_pending"),
    () => noAnswer(),
  ]) {
    const { seen } = stubFetch({
      [LIST_ROUTE]: () => json(200, list([draft()])),
      [REJECT_ROUTE]: answer,
    });
    queryClient.setQueryData(packetsKey(ASSOCIATION_ID), { stale: true });
    view = renderPage();
    january = await card();
    await userEvent.click(button("Reject"));
    await userEvent.click(button("Record rejection"));
    await screen.findByRole("alert");
    await vi.waitFor(() => expect(reads(seen)).toBe(2));
    expect(queryClient.getQueryData(packetsKey(ASSOCIATION_ID))).toEqual({
      stale: true,
    });
    view.unmount();
    queryClient.clear();
    vi.unstubAllGlobals();
  }

  // In the app: the packets page says that January's draft waits; the
  // draft is rejected on the drafted reports; and the packets page, opened
  // next by its tab, asks its list again and draws no line meanwhile.
  const january2025 = {
    label: "2025-01",
    first_day: "2025-01-01",
    last_day: "2025-01-31",
  };
  let waits = true;
  let answerSecond: ((response: Response) => void) | undefined;
  let listsAsked = 0;
  const packetsList = () => ({
    association: ASSOCIATION,
    items: [],
    drafts_to_decide: waits ? [january2025] : [],
  });
  const { calls } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [PACKETS_ROUTE]: () => {
      listsAsked += 1;
      if (listsAsked === 1) {
        return json(200, packetsList());
      }
      return new Promise<Response>((resolve) => {
        answerSecond = resolve;
      });
    },
    [PERIODS_ROUTE]: () =>
      json(200, {
        items: [
          {
            ...january2025,
            status: "closed",
            closed_at: "2025-02-04T00:05:00.000000Z",
          },
        ],
      }),
    [LIST_ROUTE]: () =>
      json(200, list([draft(waits ? {} : { status: "rejected" })])),
    [REJECT_ROUTE]: () => {
      waits = false;
      return rejected();
    },
  });
  renderAt(PACKETS, <App />);
  const main = await screen.findByRole("main");
  const line = await within(main).findByText(
    /A drafted report waits for a decision\./,
  );
  expect(line.className).toBe("waiting-note");
  await userEvent.click(
    within(line).getByRole("link", { name: "Read the draft of January 2025" }),
  );
  january = await card();
  await userEvent.click(
    within(january).getByRole("button", { name: "Reject" }),
  );
  await userEvent.click(
    within(january).getByRole("button", { name: "Record rejection" }),
  );
  expect(await within(january).findByText("Not used")).toBeTruthy();
  expect((await sent(calls)).map(({ command }) => command)).toEqual([
    "reject_proposal",
  ]);

  // Back to the packets, by the tab: the list is asked a second time, and
  // while it is on its way the page shows no line of the draft.
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Association" })).getByRole(
      "link",
      { name: "Board packets" },
    ),
  );
  await within(main).findByRole("heading", { level: 1, name: "Board packets" });
  await vi.waitFor(() => expect(answerSecond).toBeDefined());
  expect(listsAsked).toBe(2);
  expect(within(main).getByText("Loading packets…")).toBeTruthy();
  expect(main.querySelector("p.waiting-note")).toBeNull();
  answerSecond?.(json(200, packetsList()));
  await within(main).findByRole("table", { name: "Board packets" });
  expect(main.querySelector("p.waiting-note")).toBeNull();
  expect(main.textContent).not.toContain("A drafted report waits");
});
