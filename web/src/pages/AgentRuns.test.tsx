// The runs of the agents (docs/specs/m2-2-work-in-view.md, W-10, W-11):
// what the list and one run show of the answers of GET /api/agent-runs and
// GET /api/agent-runs/{id}, in the words the spec gives, and their place
// in the shell.
import { cleanup, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { EMAIL, PHOTOGRAPH, pillClass, QUESTIONNAIRE, REPORT } from "../states";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "../test/helpers";
import { TASKS } from "./AgentRuns";
import { KIND_TEXT as REPORT_KIND_TEXT } from "./BoardReports";
import { addressOf } from "./Work";

type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type Step = components["schemas"]["RunStepOut"];

const AGENT = {
  id: "01960000-0000-7000-8000-0000000000e1",
  name: "Invoice agent",
};
const APPROVED_ID = "invoice-coding:01960000-0000-7000-8000-0000000000f1";
const HANDED_ID = "invoice-coding:01960000-0000-7000-8000-0000000000f2";
const OLDER_ID = "invoice-coding:01960000-0000-7000-8000-0000000000f3";
const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};
// The reading of each agent's record, which the list asks after its runs
// (docs/specs/n1-names-and-records.md). Answered with no item, the page
// draws no card and reads as it read before it had cards.
const RECORDS_ROUTE = "GET /api/agent-records";
const noRecords = () => json(200, { items: [] });

function listed(fields: Partial<RunItem> & Pick<RunItem, "id">): RunItem {
  return {
    kind: "invoice_coding",
    agent: AGENT,
    subject: "Invoice DEMO-0001",
    outcome: "approved",
    started_at: "2026-12-01T17:03:11.482913Z",
    detail: null,
    ...fields,
  };
}

/** The address of one run as the page asks for it: the id as one part of
 * the path. */
function runPath(runId: string): string {
  return `/api/agent-runs/${encodeURIComponent(runId)}`;
}

// The five steps a proposal's run begins with.
const FOUND: Step[] = [
  { task: "read_email", result: "Invoice DEMO-0001", state: "done" },
  { task: "find_association", result: "Abbott Townhomes", state: "done" },
  { task: "find_vendor", result: "Greenway Lawn Care", state: "done" },
  {
    task: "choose_account",
    result: ["6100", "Landscaping", "Operating fund"],
    state: "done",
  },
  {
    task: "read_invoice",
    result: ["DEMO-0001", "2025-03-10", 125000],
    state: "done",
  },
];

function run(fields: Partial<Run> = {}): Run {
  return {
    id: APPROVED_ID,
    kind: "invoice_coding",
    agent: AGENT,
    outcome: "approved",
    trigger: {
      kind: "invoice_email",
      from_address: "Greenway Lawn Care <greenway-billing@example.com>",
      subject: "Invoice DEMO-0001",
      received_date: "2025-03-10",
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [
      ...FOUND,
      {
        task: "propose_bill",
        result: ["manager1@example.com", "2026-12-02"],
        state: "done",
      },
    ],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Invoice agent",
        command_name: "record_vendor_invoice",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_invoice_coding",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "manager1@example.com",
        command_name: "record_vendor_invoice",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "manager1@example.com",
        command_name: "approve_proposal",
        outcome: "executed",
      },
    ],
    ...fields,
  };
}

/** Each row of a table's body, as the text of its cells. */
function rowsOf(table: Element | null): (string | null)[][] {
  return Array.from(table?.querySelectorAll("tbody tr") ?? []).map((row) =>
    Array.from(row.children).map((cell) => cell.textContent),
  );
}

function headingsOf(table: Element | null): (string | null)[] {
  return Array.from(table?.querySelectorAll("thead th") ?? []).map(
    (cell) => cell.textContent,
  );
}

// protects=W-10: a person sees every run of the agents in one table, newest first as the server gives them: the agent, the subject of the email as a link to the run, what came of it in the inbox's own words and pill, and when it ran, a page at a time;
// fails_when=a heading or a row is missing or out of order, a run with no subject is shown empty, an outcome has other words or another pill than the inbox gives that status, the link leads elsewhere than the run, or Load more does not fetch the next page with the cursor;
// no_claim=the answers are stubbed, two pages of them.
test("the list shows each run with its agent, subject, outcome and time", async () => {
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/agent-runs": (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-handed"
        ? json(200, {
            items: [
              listed({
                id: OLDER_ID,
                subject: "Invoice OLD-1",
                outcome: "rejected",
                started_at: "2026-11-30T08:00:00.000000Z",
              }),
            ],
            next_cursor: null,
          })
        : json(200, {
            items: [
              listed({ id: APPROVED_ID }),
              listed({
                id: HANDED_ID,
                subject: null,
                outcome: "needs_person",
                agent: { ...AGENT, name: "Second agent" },
                started_at: "2026-12-01T17:03:10.000001Z",
              }),
            ],
            next_cursor: "after-handed",
          }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Invoice DEMO-0001")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/agent-runs?limit=50",
    "GET /api/agent-records",
  ]);
  expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
    "Agents",
  );
  const table = main.querySelector("table.runs");
  expect(table?.parentElement?.className).toBe("table-card runs-card");
  expect(headingsOf(table)).toEqual([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  // Neither run holds a detail here: the fourth cell is empty.
  expect(rowsOf(table)).toEqual([
    [
      "Invoice agent",
      "Invoice DEMO-0001",
      "Approved",
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Second agent",
      "(no subject)",
      "Needs a person",
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
  // Each row is a link to its run, and its outcome is the inbox's pill.
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    // Beside the title, the way to the page Track record.
    ["Track record", "/agents/record"],
    ["Invoice DEMO-0001", `/agents/${APPROVED_ID}`],
    ["(no subject)", `/agents/${HANDED_ID}`],
  ]);
  expect(
    Array.from(main.querySelectorAll("td .pill")).map((pill) => [
      pill.textContent,
      pill.className,
    ]),
  ).toEqual([
    ["Approved", "pill green"],
    ["Needs a person", "pill amber"],
  ]);

  // Load more: the next page, asked for with the cursor, under the first.
  await userEvent.click(
    within(main).getByRole("button", { name: "Load more" }),
  );
  expect(await within(main).findByText("Invoice OLD-1")).toBeTruthy();
  expect(fetched.seen()[4]).toBe(
    "GET /api/agent-runs?limit=50&cursor=after-handed",
  );
  expect(rowsOf(table).map((row) => row[1])).toEqual([
    "Invoice DEMO-0001",
    "(no subject)",
    "Invoice OLD-1",
  ]);
  expect(rowsOf(table)[2]?.[2]).toBe("Rejected");
  expect(main.querySelectorAll("td .pill")[2]?.className).toBe("pill grey");
  expect(within(main).queryByRole("button", { name: "Load more" })).toBeNull();
});

// protects=W-10: with no run the page says so, and a list that cannot be read says so and can be asked for again;
// fails_when=an empty list draws a table or says nothing, a failed request leaves the page empty, or Try again does not ask again;
// no_claim=one failure, a 500.
test("with no run the list says so, and a list that could not be loaded says so", async () => {
  let failing = true;
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      failing
        ? json(500, { detail: "Server error" })
        : json(200, { items: [], next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  const alert = await within(main).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the runs. Try again");

  failing = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await within(main).findByText("No agent has run yet.")).toBeTruthy();
  expect(main.textContent).toBe("AgentsTrack recordNo agent has run yet.");
  expect(main.querySelector("table")).toBeNull();
});

// protects=W-10 and rule 6: a run's page says who ran, what set it off, what came of it, each thing the record shows was established with its state in words, that the steps are worked out from the record, and every command that was part of it, oldest first;
// fails_when=the agent's name, the box of the email, the outcome's pill, a task's or a result's words, a state's word for a screen reader or its class, the line under the steps, or a row of the trail is missing, reworded or out of order;
// no_claim=the answer is stubbed: an approved proposal with a trail of four; the colours of the classes are the style sheet's.
test("an approved run shows its steps with their states, and its trail", async () => {
  const fetched = stubFetch({
    ...SESSION,
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
  });
  renderAt(`/agents/${APPROVED_ID}`, <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Propose the bill")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET ${runPath(APPROVED_ID)}`,
  ]);
  // Everything the page says, in order.
  expect(main.textContent).toBe(
    [
      "Agents",
      "Invoice agent",
      "An invoice came by email",
      "From Greenway Lawn Care <greenway-billing@example.com> · Mar 10, 2025",
      "Invoice DEMO-0001",
      "Approved",
      "TaskResult",
      "Done Read the email",
      "Invoice DEMO-0001",
      "Done Find the association",
      "Abbott Townhomes",
      "Done Find the vendor",
      "Greenway Lawn Care",
      "Done Choose the account",
      "6100 Landscaping (Operating fund)",
      "Done Read the invoice",
      "DEMO-0001 · Mar 10, 2025 · 1,250.00",
      "Done Propose the bill",
      "Approved by manager1@example.com on Dec 2, 2026",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Invoice agent",
      "Record a bill",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "system",
      "Recorded the coding of an invoice email",
      "Done",
      "Dec 2, 2026, 1:15:00 AM PST",
      "manager1@example.com",
      "Recorded a bill",
      "Done",
      "Dec 2, 2026, 1:15:00 AM PST",
      "manager1@example.com",
      "Approved a proposal",
      "Done",
    ].join(""),
  );
  expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
    "Agents",
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Invoice agent" }),
  ).toBeTruthy();
  expect(
    within(main).getByRole("heading", { level: 3, name: "Trail" }),
  ).toBeTruthy();

  // The box of what set the run off, and the outcome as a pill of its own.
  const box = main.querySelector(".run-trigger") as HTMLElement;
  expect(Array.from(box.children).map((line) => line.textContent)).toEqual([
    "An invoice came by email",
    "From Greenway Lawn Care <greenway-billing@example.com> · Mar 10, 2025",
    "Invoice DEMO-0001",
  ]);
  const outcome = box.nextElementSibling;
  expect([outcome?.tagName, outcome?.className, outcome?.textContent]).toEqual([
    "P",
    "pill green",
    "Approved",
  ]);

  // The steps: a table of Task and Result, each row with its state.
  const steps = main.querySelector("table.run-steps");
  expect(steps?.parentElement?.className).toBe("table-card");
  expect(headingsOf(steps)).toEqual(["Task", "Result"]);
  const rows = Array.from(steps?.querySelectorAll("tbody tr") ?? []);
  expect(rows.map((row) => row.className)).toEqual(Array(6).fill("step done"));
  for (const row of rows) {
    // The sign is drawn, hidden and holds no text; the state's word is
    // there for a screen reader.
    const sign = row.querySelector("svg");
    expect(sign?.getAttribute("aria-hidden")).toBe("true");
    expect(sign?.getAttribute("class")).toBe("step-sign done");
    expect(sign?.textContent).toBe("");
    expect(sign?.querySelector("title, desc, text")).toBeNull();
    expect(row.querySelector(".visually-hidden")?.textContent).toBe("Done");
    expect(row.querySelector("td")?.className).toBe("step-result");
  }

  // The trail: a table like the audit log's, in the answer's order.
  const trail = main.querySelector("table.audit");
  expect(trail?.parentElement?.className).toBe("table-card");
  expect(headingsOf(trail)).toEqual(["When", "Who", "Action", "Outcome"]);
  expect(rowsOf(trail).map((row) => row.slice(1))).toEqual([
    ["Invoice agent", "Record a bill", "Proposed"],
    ["system", "Recorded the coding of an invoice email", "Done"],
    ["manager1@example.com", "Recorded a bill", "Done"],
    ["manager1@example.com", "Approved a proposal", "Done"],
  ]);
  // No link in the page: nothing is done from here.
  expect(within(main).queryAllByRole("link")).toEqual([]);
  expect(within(main).queryAllByRole("button")).toEqual([]);
});

/** The steps a run's page shows: the state's word, the task and the
 * result, and the row's class. */
function shownSteps(main: HTMLElement): (string | null | undefined)[][] {
  return Array.from(main.querySelectorAll("table.run-steps tbody tr")).map(
    (row) => [
      row.querySelector(".visually-hidden")?.textContent,
      row.querySelector("th")?.textContent,
      row.querySelector("td")?.textContent,
      row.className,
      row.querySelector("svg")?.getAttribute("class"),
    ],
  );
}

// protects=W-10: a proposal that waits is shown as To decide, a rejected one as Rejected, and a coding that was handed over shows its reason, each with the state's own word and class; an email with no subject says so;
// fails_when=a pending proposal is shown as done, a rejected one as done or with the approver's words, a coding that needs a person shows no reason, a state's word or class is another's, or an email with no subject is shown empty;
// no_claim=the answers are stubbed, one for each of the three.
test.each<[string, Partial<Run>, (string | null)[][], string, string]>([
  [
    "a pending proposal",
    {
      outcome: "proposed",
      steps: [
        ...FOUND,
        { task: "propose_bill", result: null, state: "waiting" },
      ],
    },
    [
      [
        "To decide",
        "To decide Propose the bill",
        "To decide",
        "step waiting",
        "step-sign waiting",
      ],
    ],
    "To decide",
    "pill amber",
  ],
  [
    "a rejected proposal",
    {
      outcome: "rejected",
      steps: [
        ...FOUND,
        {
          task: "propose_bill",
          result: ["accountant1@example.com", "2026-12-03"],
          state: "flagged",
        },
      ],
    },
    [
      [
        "Rejected",
        "Rejected Propose the bill",
        "Rejected by accountant1@example.com on Dec 3, 2026",
        "step rejected",
        "step-sign rejected",
      ],
    ],
    "Rejected",
    "pill grey",
  ],
  [
    "a coding that needs a person",
    {
      outcome: "needs_person",
      trigger: {
        kind: "invoice_email",
        from_address: "billing@example.com",
        subject: null,
        received_date: "2025-03-10",
      },
      steps: [
        { task: "read_email", result: null, state: "done" },
        {
          task: "code_invoice",
          result: "no association is named",
          state: "flagged",
        },
      ],
      trail: [],
    },
    [
      [
        "Done",
        "Done Read the email",
        "(no subject)",
        "step done",
        "step-sign done",
      ],
      [
        "Needs a person",
        "Needs a person Code the invoice",
        "no association is named",
        "step flagged",
        "step-sign flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
])("%s is shown with its own state", async (_, fields, last, words, pill) => {
  stubFetch({
    ...SESSION,
    [`GET ${runPath(HANDED_ID)}`]: () =>
      json(200, run({ id: HANDED_ID, ...fields })),
  });
  renderAt(`/agents/${HANDED_ID}`, <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");

  const steps = shownSteps(main);
  expect(steps.slice(-last.length)).toEqual(last);
  expect(steps).toHaveLength(fields.steps?.length ?? 0);
  const outcome = main.querySelector(".run-trigger")?.nextElementSibling;
  expect([outcome?.textContent, outcome?.className]).toEqual([words, pill]);
  if (
    fields.trigger?.kind === "invoice_email" &&
    fields.trigger.subject === null
  ) {
    expect(main.querySelector(".run-trigger-subject")?.textContent).toBe(
      "(no subject)",
    );
    // A run with no entry has the heading and an empty table.
    expect(rowsOf(main.querySelector("table.audit"))).toEqual([]);
  }
});

// protects=a run that cannot be read says so and can be asked for again, and what the server sends is shown as text;
// fails_when=a failed request leaves the page empty or shows steps, Try again does not ask again, or markup in a subject, a sender or a reason is drawn as markup;
// no_claim=one failure, a 404, as the server answers for an id that is no run's.
test("a run that could not be loaded says so, and its words are shown as text", async () => {
  let failing = true;
  const fetched = stubFetch({
    ...SESSION,
    [`GET ${runPath(HANDED_ID)}`]: () =>
      failing
        ? json(404, { detail: "not found" })
        : json(
            200,
            run({
              id: HANDED_ID,
              outcome: "needs_person",
              trigger: {
                kind: "invoice_email",
                from_address: "<i>Sender</i>",
                subject: "<b>Pay now</b>",
                received_date: "2025-03-10",
              },
              steps: [
                { task: "read_email", result: "<b>Pay now</b>", state: "done" },
                {
                  task: "code_invoice",
                  result: "<script>alert(1)</script>",
                  state: "flagged",
                },
              ],
              trail: [],
            }),
          ),
  });
  renderAt(`/agents/${HANDED_ID}`, <App />);
  const main = await screen.findByRole("main");
  const alert = await within(main).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the run. Try again");
  expect(main.textContent).toBe("AgentsCould not load the run. Try again");

  failing = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await within(main).findByText("<script>alert(1)</script>"),
  ).toBeTruthy();
  expect(within(main).getAllByText("<b>Pay now</b>")).toHaveLength(2);
  expect(within(main).getByText(/^From <i>Sender<\/i>/)).toBeTruthy();
  expect(main.querySelector("b, i, script")).toBeNull();
  expect(
    fetched.seen().filter((request) => request.includes("/api/agent-runs/")),
  ).toHaveLength(2);
});

// protects=W-11: on the agents' list and on a run under it the side navigation marks Agents, and there are no tabs of an association;
// fails_when=Agents is not the one link marked at /agents or at a run's address, or the tabs are drawn;
// no_claim=the ten links, their order and their icons are held by the shell's own test.
test.each(["/agents", `/agents/${APPROVED_ID}`])(
  "%s is drawn in the shell with Agents marked",
  async (path) => {
    stubFetch({
      ...SESSION,
      "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
      [RECORDS_ROUTE]: noRecords,
      [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
    });
    renderAt(path, <App />);
    const main = await screen.findByRole("main");
    await within(main).findByText(
      path === "/agents"
        ? "No agent has run yet."
        : "Worked out from what the agent recorded.",
    );
    const side = screen.getByRole("navigation", { name: "Main" });
    expect(
      within(side)
        .getAllByRole("link")
        .filter((link) => link.getAttribute("aria-current") === "page")
        .map((link) => link.textContent),
    ).toEqual(["Agents"]);
    expect(within(side).getAllByRole("link")).toHaveLength(12);
    expect(
      screen.queryByRole("navigation", { name: "Association" }),
    ).toBeNull();
    expect(screen.getAllByRole("main")).toHaveLength(1);
  },
);

// protects=following a row of the list opens that run, and the side navigation leads back to the list;
// fails_when=the link of a row opens another run or none, or Agents in the side navigation does not show the list again;
// no_claim=the answers are stubbed.
test("a row of the list opens its run, and Agents leads back", async () => {
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, { items: [listed({ id: APPROVED_ID })], next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await userEvent.click(
    await within(main).findByRole("link", { name: "Invoice DEMO-0001" }),
  );
  expect(await within(main).findByText("Propose the bill")).toBeTruthy();
  expect(fetched.seen()[4]).toBe(`GET ${runPath(APPROVED_ID)}`);
  expect(main.querySelector("table.runs")).toBeNull();

  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Agents",
    }),
  );
  expect(
    await within(main).findByRole("link", { name: "Invoice DEMO-0001" }),
  ).toBeTruthy();
  expect(main.querySelector("table.run-steps")).toBeNull();
});

// --- The runs of the two newer agents (docs/specs/
// c1-agents-in-view-and-small-repairs.md, C1-9 and C1-10) ---------------

const LENDER_AGENT = {
  id: "01960000-0000-7000-8000-0000000000e2",
  name: "Lender questionnaire agent",
};
const REPORT_AGENT = {
  id: "01960000-0000-7000-8000-0000000000e3",
  name: "Board report agent",
};
const ANSWERS_ID = "questionnaire-draft:01960000-0000-7000-8000-0000000000f4";
const REPORT_ID = "board-report-draft:01960000-0000-7000-8000-0000000000f5";
const TAYLOR = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Taylor Homeowners Association",
};

/** A run's id of a kind, numbered so that each is another's. */
function runId(kind: RunItem["kind"], number: number): string {
  return `${kind.replaceAll("_", "-")}:01960000-0000-7000-8000-00000000${String(number).padStart(4, "0")}`;
}

// Each of the thirteen pairs of a kind and an outcome, with the words and
// the pill the spec's table gives it, written out here. The invoice
// agent's last two are what a person did with a coding's email
// (docs/specs/i2-a-next-step-in-the-inbox.md).
const PAIRS: [RunItem["kind"], RunItem["outcome"], string, string][] = [
  ["invoice_coding", "proposed", "To decide", "pill amber"],
  ["invoice_coding", "needs_person", "Needs a person", "pill amber"],
  ["invoice_coding", "approved", "Approved", "pill green"],
  ["invoice_coding", "rejected", "Rejected", "pill grey"],
  ["invoice_coding", "recorded_by_hand", "Recorded by hand", "pill green"],
  ["invoice_coding", "set_aside", "Set aside", "pill grey"],
  ["questionnaire_draft", "drafted", "To decide", "pill amber"],
  ["questionnaire_draft", "needs_person", "Needs a person", "pill amber"],
  ["questionnaire_draft", "finalized", "Finalized", "pill green"],
  ["board_report_draft", "pending", "To decide", "pill amber"],
  ["board_report_draft", "approved", "Made as drafted", "pill green"],
  ["board_report_draft", "rejected", "Not used", "pill grey"],
  ["board_report_draft", "needs_person", "Needs a person", "pill amber"],
];

// What a run of each kind is listed with: its agent, what the server sends
// as its subject, and the subject as the page words it.
const LISTED_AS: Record<
  RunItem["kind"],
  { agent: RunItem["agent"]; subject: RunItem["subject"]; words: string }
> = {
  invoice_coding: {
    agent: AGENT,
    subject: "Invoice DEMO-0001",
    words: "Invoice DEMO-0001",
  },
  questionnaire_draft: {
    agent: LENDER_AGENT,
    subject: ["Larkmoor Home Loans", "Taylor Homeowners Association"],
    words: "Larkmoor Home Loans · Taylor Homeowners Association",
  },
  board_report_draft: {
    agent: REPORT_AGENT,
    subject: ["Taylor Homeowners Association", "2025-01"],
    words: "Taylor Homeowners Association · January 2025",
  },
  // A photograph's reading (docs/specs/m4-7-2-photograph-reading.md): the
  // association, the home and the round's day. No pair of the list above is
  // of this kind: its runs are held by the tests at this file's end.
  photograph_reading: {
    agent: {
      id: "01960000-0000-7000-8000-0000000000e5",
      name: "Inspection agent",
    },
    subject: ["Taylor Homeowners Association", "0042", "2025-03-03"],
    words: "Taylor Homeowners Association · 0042 · Mar 3, 2025",
  },
  // A drafted reply to an owner's email
  // (docs/specs/m4-2-2-owner-reply-agent.md): the email's subject and the
  // day it was received. No pair of the list above is of this kind: its
  // runs are held by `AgentRunsOwnerReply.test.tsx`.
  owner_reply_draft: {
    agent: {
      id: "01960000-0000-7000-8000-0000000000e6",
      name: "Owner reply agent",
    },
    subject: ["Who repairs my roof", "2025-03-05"],
    words: "Who repairs my roof · Mar 5, 2025",
  },
  // A reading of an owner's question
  // (docs/specs/m4-3-homeowner-assistant.md): the association, the home and
  // the day it was asked, and never its text. No pair of the list above is of this kind:
  // its runs are held by `AgentRunsAssistant.test.tsx`.
  assistant_reading: {
    agent: {
      id: "01960000-0000-7000-8000-0000000000e7",
      name: "Homeowner assistant",
    },
    subject: ["Taylor Homeowners Association", "0042", "2025-03-05"],
    words: "Taylor Homeowners Association · 0042 · Mar 5, 2025",
  },
  // A request to change a home
  // (docs/specs/m4-8-architectural-request-agent.md): the association, the
  // home and the day it was sent, and never its text. Its runs are held by
  // `AgentRunsArchitectural.test.tsx`.
  architectural_reading: {
    agent: {
      id: "01960000-0000-7000-8000-0000000000e8",
      name: "Architectural request agent",
    },
    subject: ["Taylor Homeowners Association", "0042", "2025-03-05"],
    words: "Taylor Homeowners Association · 0042 · Mar 5, 2025",
  },
  // An association's documents (docs/specs/m5-1-association-onboarding.md):
  // the association and the day a person asked. Its runs are held by
  // `AgentRunsSheet.test.tsx`.
  sheet_reading: {
    agent: {
      id: "01960000-0000-7000-8000-0000000000e9",
      name: "Onboarding agent",
    },
    subject: ["Taylor Homeowners Association", "2025-03-05"],
    words: "Taylor Homeowners Association · Mar 5, 2025",
  },
};

// protects=C1-9: the Agents page lists what every agent did: each run with its agent's name, what it worked on as the link to the run, and what came of it in the words and the pill its agent's own page gives that state;
// fails_when=a run of a new kind is listed with no agent's name, with a subject that is not the two values with " · " between them, with a link that leads elsewhere than its run, or with other words or another pill than the spec's table gives one of the eleven pairs of a kind and an outcome; a run that names no agent has a name in its cell; or a new outcome's words or pill differ from the constant its agent's own page exports;
// no_claim=the answer is stubbed: one run for each pair, and the last with no agent; the colours of the classes are the style sheet's.
test("the list shows the runs of every kind with their agents' own words and pills", async () => {
  const items = PAIRS.map(([kind, outcome], index) =>
    listed({
      id: runId(kind, index + 1),
      kind,
      outcome,
      agent: LISTED_AS[kind].agent,
      subject: LISTED_AS[kind].subject,
    }),
  );
  // The last, a month that needs a person in a company with no agent of
  // the report runner's name: it names none.
  const last = items.at(-1) as RunItem;
  last.agent = null;
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items, next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findAllByText(LISTED_AS.questionnaire_draft.words);

  const table = main.querySelector("table.runs");
  expect(headingsOf(table)).toEqual([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  expect(rowsOf(table)).toEqual(
    PAIRS.map(([kind, , words], index) => [
      index === PAIRS.length - 1 ? "" : (LISTED_AS[kind].agent?.name ?? ""),
      LISTED_AS[kind].words,
      words,
      // No run of this list holds a detail.
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ]),
  );
  // The agents' names, as the server sent them, and the one empty cell.
  expect(rowsOf(table).map((row) => row[0])).toEqual([
    ...Array(6).fill("Invoice agent"),
    ...Array(3).fill("Lender questionnaire agent"),
    ...Array(3).fill("Board report agent"),
    "",
  ]);
  expect(
    table?.querySelector("tbody tr:last-child td")?.childNodes,
  ).toHaveLength(0);
  // The subject is the link to the run, and the only link of its row.
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Track record", "/agents/record"],
    ...PAIRS.map(([kind], index) => [
      LISTED_AS[kind].words,
      `/agents/${runId(kind, index + 1)}`,
    ]),
  ]);
  // The outcome: a pill that holds the state and nothing else.
  const pills = Array.from(main.querySelectorAll("td:nth-child(3)")).map(
    (cell) => {
      expect(cell.children).toHaveLength(1);
      return [
        cell.firstElementChild?.textContent,
        cell.firstElementChild?.className,
      ];
    },
  );
  expect(pills).toEqual(PAIRS.map(([, , words, pill]) => [words, pill]));

  // One place: a kind's words and pill are those the table of states gives
  // the thing the run worked on, which its agent's own page shows too.
  for (const [index, [kind, outcome]] of PAIRS.entries()) {
    const [words, pill] = pills[index] ?? [];
    if (kind === "questionnaire_draft") {
      const state = outcome as keyof typeof QUESTIONNAIRE;
      expect(words).toBe(QUESTIONNAIRE[state].text);
      expect(pill).toBe(pillClass(QUESTIONNAIRE[state]));
    } else if (kind === "board_report_draft") {
      const state = outcome as keyof typeof REPORT;
      expect(words).toBe(REPORT[state].text);
      expect(pill).toBe(pillClass(REPORT[state]));
    } else {
      const state = outcome as keyof typeof EMAIL;
      expect(words).toBe(EMAIL[state].text);
      expect(pill).toBe(pillClass(EMAIL[state]));
    }
  }
});

/** A run of a questionnaire's draft, approved and finalized, unless
 * `fields` say otherwise. */
function answersRun(fields: Partial<Run> = {}): Run {
  return {
    id: ANSWERS_ID,
    kind: "questionnaire_draft",
    agent: LENDER_AGENT,
    outcome: "finalized",
    trigger: {
      kind: "lender_questionnaire",
      lender_name: "Larkmoor Home Loans",
      received_date: "2025-03-10",
      association: TAYLOR,
      unit: { id: "01960000-0000-7000-8000-0000000000b7", label: "101" },
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [
      { task: "read_questions", result: 5, state: "done" },
      { task: "read_figures", result: "2025-02", state: "done" },
      { task: "draft_answers", result: [3, 1, 1, 0], state: "done" },
      {
        task: "propose_answers",
        result: ["manager1@example.com", "2026-12-02"],
        state: "flagged",
      },
      {
        task: "finalize_answers",
        result: ["manager1@example.com", "2026-12-02"],
        state: "done",
      },
    ],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Lender questionnaire agent",
        command_name: "finalize_lender_questionnaire",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_questionnaire_draft",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "manager1@example.com",
        command_name: "reject_proposal",
        outcome: "executed",
      },
    ],
    ...fields,
  };
}

/** A run of a drafted report that waits, unless `fields` say otherwise. */
function reportRun(fields: Partial<Run> = {}): Run {
  return {
    id: REPORT_ID,
    kind: "board_report_draft",
    agent: REPORT_AGENT,
    outcome: "pending",
    trigger: { kind: "closed_month", association: TAYLOR, period: "2025-01" },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [
      { task: "read_figures", result: "2025-01", state: "done" },
      {
        task: "write_report",
        result: [
          "cash",
          "result",
          "over_budget",
          "over_budget",
          "owners",
          "bills_waiting",
        ],
        state: "done",
      },
      { task: "propose_packet", result: null, state: "waiting" },
    ],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Board report agent",
        command_name: "make_board_packet",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_board_report_draft",
        outcome: "executed",
      },
    ],
    ...fields,
  };
}

/** Draw one run's page from a stubbed answer, and wait for its steps. */
async function drawRun(shown: Run): Promise<HTMLElement> {
  stubFetch({
    ...SESSION,
    [`GET ${runPath(shown.id)}`]: () => json(200, shown),
  });
  renderAt(`/agents/${shown.id}`, <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");
  return main;
}

/** The lines of the tinted box, and the outcome's pill after it. */
function boxOf(main: HTMLElement) {
  const box = main.querySelector(".run-trigger") as HTMLElement;
  const outcome = box.nextElementSibling;
  return {
    lines: Array.from(box.children).map((line) => line.textContent),
    outcome: [outcome?.tagName, outcome?.textContent, outcome?.className],
  };
}

// protects=C1-10: the run of a questionnaire's draft says who ran, that a lender's questionnaire was added, from whom, when and for which home, what came of it, each thing the record shows with its state in words, and the commands that were part of it;
// fails_when=the agent's name, a line of the box, the outcome's pill, a task's or a result's words, a state's word, the line under the steps or a row of the trail is missing, reworded or out of order; a count of answers set aside is shown where none was; or a rejected proposal reads as approved;
// no_claim=the answer is stubbed: a draft a person finalized with changes; the colours of the classes are the style sheet's.
test("a questionnaire draft's run shows its box, its steps and its trail", async () => {
  const main = await drawRun(answersRun());

  expect(main.textContent).toBe(
    [
      "Agents",
      "Lender questionnaire agent",
      "A lender's questionnaire was added",
      "From Larkmoor Home Loans · Mar 10, 2025",
      "Taylor Homeowners Association · 101",
      "Finalized",
      "TaskResult",
      "Done Read the questions",
      "5 questions",
      "Done Read the month's figures",
      "February 2025",
      "Done Draft the answers",
      "3 Supported · 1 Needs confirmation · 1 Not found",
      "Rejected Propose the answers",
      "Rejected by manager1@example.com on Dec 2, 2026",
      "Done Finalize the answers",
      "Finalized by manager1@example.com on Dec 2, 2026",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Lender questionnaire agent",
      "Finalize a lender questionnaire",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "system",
      "Recorded a drafted questionnaire",
      "Done",
      "Dec 2, 2026, 1:15:00 AM PST",
      "manager1@example.com",
      "Rejected a proposal",
      "Done",
    ].join(""),
  );
  expect(
    within(main).getByRole("heading", {
      level: 2,
      name: "Lender questionnaire agent",
    }),
  ).toBeTruthy();
  expect(boxOf(main)).toEqual({
    lines: [
      "A lender's questionnaire was added",
      "From Larkmoor Home Loans · Mar 10, 2025",
      "Taylor Homeowners Association · 101",
    ],
    outcome: ["P", "Finalized", "pill green"],
  });
  expect(shownSteps(main).map((row) => row[3])).toEqual([
    "step done",
    "step done",
    "step done",
    "step rejected",
    "step done",
  ]);
  // Nothing is done from here: the page has no link and no button.
  expect(within(main).queryAllByRole("link")).toEqual([]);
  expect(within(main).queryAllByRole("button")).toEqual([]);
});

// protects=C1-10: the run of a drafted report says who ran, that a month was closed and whose, what came of it, the statements the report holds in the drafted reports' own words, and whether its packet waits;
// fails_when=the agent's name, a line of the box, the outcome's pill, a task's or a result's words, a state's word or a row of the trail is missing, reworded or out of order, or a kind of statement is shown as the server names it;
// no_claim=the answer is stubbed: a draft whose packet waits.
test("a drafted report's run shows its box, its steps and its trail", async () => {
  const main = await drawRun(reportRun());

  expect(main.textContent).toBe(
    [
      "Agents",
      "Board report agent",
      "A month was closed",
      "Taylor Homeowners Association · January 2025",
      "To decide",
      "TaskResult",
      "Done Read the month's figures",
      "January 2025",
      "Done Write the report",
      "Cash · Result · Over budget · Over budget · Owners · Bills waiting",
      "To decide Propose the packet",
      "To decide",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Board report agent",
      "Make a board packet",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "system",
      "Recorded a drafted board report",
      "Done",
    ].join(""),
  );
  expect(boxOf(main)).toEqual({
    lines: [
      "A month was closed",
      "Taylor Homeowners Association · January 2025",
    ],
    outcome: ["P", "To decide", "pill amber"],
  });
  expect(shownSteps(main).map((row) => row[3])).toEqual([
    "step done",
    "step done",
    "step waiting",
  ]);
  // A kind of statement is worded as the drafted reports word it.
  expect(shownSteps(main)[1]?.[2]).toBe(
    [
      REPORT_KIND_TEXT.cash,
      REPORT_KIND_TEXT.result,
      REPORT_KIND_TEXT.over_budget,
      REPORT_KIND_TEXT.over_budget,
      REPORT_KIND_TEXT.owners,
      REPORT_KIND_TEXT.bills_waiting,
    ].join(" · "),
  );
});

// protects=C1-10: every step a run of either new kind can hold is shown with its task's words, what it established in words and its state's word, whichever way the draft went;
// fails_when=one question is written "1 questions", a count of answers set aside is left out above zero or shown at zero, a proposal that waits reads as decided or a decided one as waiting, an approval reads as a rejection, who finalized is shown as the server names the system or an agent, a kind of statement is left out, or a reason is not shown;
// no_claim=the answers are stubbed, one for each way a draft can go; the steps of the two tests above are not drawn again.
test.each<[string, Run, (string | null)[][], string, string]>([
  [
    "a questionnaire's draft that waits, with one answer set aside",
    answersRun({
      outcome: "drafted",
      steps: [
        { task: "read_questions", result: 1, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
        { task: "draft_answers", result: [0, 0, 0, 1], state: "flagged" },
        { task: "propose_answers", result: null, state: "waiting" },
      ],
    }),
    [
      ["Done", "Done Read the questions", "1 question", "step done"],
      ["Done", "Done Read the month's figures", "February 2025", "step done"],
      [
        "Needs a person",
        "Needs a person Draft the answers",
        "0 Supported · 0 Needs confirmation · 0 Not found · 1 with no usable answer",
        "step flagged",
      ],
      [
        "To decide",
        "To decide Propose the answers",
        "To decide",
        "step waiting",
      ],
    ],
    "To decide",
    "pill amber",
  ],
  [
    "a questionnaire's draft that was approved",
    answersRun({
      steps: [
        { task: "read_questions", result: 12, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
        { task: "draft_answers", result: [7, 2, 1, 2], state: "flagged" },
        {
          task: "propose_answers",
          result: ["manager1@example.com", "2026-12-02"],
          state: "done",
        },
        {
          task: "finalize_answers",
          result: ["manager1@example.com", "2026-12-02"],
          state: "done",
        },
      ],
    }),
    [
      ["Done", "Done Read the questions", "12 questions", "step done"],
      ["Done", "Done Read the month's figures", "February 2025", "step done"],
      [
        "Needs a person",
        "Needs a person Draft the answers",
        "7 Supported · 2 Needs confirmation · 1 Not found · 2 with no usable answer",
        "step flagged",
      ],
      [
        "Done",
        "Done Propose the answers",
        "Approved by manager1@example.com on Dec 2, 2026",
        "step done",
      ],
      [
        "Done",
        "Done Finalize the answers",
        "Finalized by manager1@example.com on Dec 2, 2026",
        "step done",
      ],
    ],
    "Finalized",
    "pill green",
  ],
  [
    "a questionnaire's draft that needs a person, finalized by the system",
    answersRun({
      steps: [
        { task: "read_questions", result: 2, state: "done" },
        { task: "read_figures", result: "2025-01", state: "done" },
        {
          task: "draft_questionnaire",
          result: "The model refused to answer for this questionnaire.",
          state: "flagged",
        },
        {
          task: "finalize_answers",
          result: ["system", "2026-12-03"],
          state: "done",
        },
      ],
    }),
    [
      ["Done", "Done Read the questions", "2 questions", "step done"],
      ["Done", "Done Read the month's figures", "January 2025", "step done"],
      [
        "Needs a person",
        "Needs a person Draft the questionnaire",
        "The model refused to answer for this questionnaire.",
        "step flagged",
      ],
      [
        "Done",
        "Done Finalize the answers",
        "Finalized by the system on Dec 3, 2026",
        "step done",
      ],
    ],
    "Finalized",
    "pill green",
  ],
  [
    "a questionnaire's draft that an agent finalized, were one ever to",
    answersRun({
      outcome: "needs_person",
      steps: [
        { task: "read_questions", result: 2, state: "done" },
        { task: "read_figures", result: "2025-01", state: "done" },
        {
          task: "finalize_answers",
          result: ["agent", "2026-12-03"],
          state: "done",
        },
      ],
    }),
    [
      ["Done", "Done Read the questions", "2 questions", "step done"],
      ["Done", "Done Read the month's figures", "January 2025", "step done"],
      [
        "Done",
        "Done Finalize the answers",
        "Finalized by an agent on Dec 3, 2026",
        "step done",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
  [
    "a drafted report whose packet was made as drafted",
    reportRun({
      outcome: "approved",
      steps: [
        { task: "read_figures", result: "2025-12", state: "done" },
        { task: "write_report", result: ["cash", "owners"], state: "done" },
        {
          task: "propose_packet",
          result: ["accountant1@example.com", "2026-12-04"],
          state: "done",
        },
      ],
    }),
    [
      ["Done", "Done Read the month's figures", "December 2025", "step done"],
      ["Done", "Done Write the report", "Cash · Owners", "step done"],
      [
        "Done",
        "Done Propose the packet",
        "Approved by accountant1@example.com on Dec 4, 2026",
        "step done",
      ],
    ],
    "Made as drafted",
    "pill green",
  ],
  [
    "a drafted report that was not used",
    reportRun({
      outcome: "rejected",
      steps: [
        { task: "read_figures", result: "2025-01", state: "done" },
        { task: "write_report", result: ["cash"], state: "done" },
        {
          task: "propose_packet",
          result: ["manager1@example.com", "2026-12-05"],
          state: "flagged",
        },
      ],
    }),
    [
      ["Done", "Done Read the month's figures", "January 2025", "step done"],
      ["Done", "Done Write the report", "Cash", "step done"],
      [
        "Rejected",
        "Rejected Propose the packet",
        "Rejected by manager1@example.com on Dec 5, 2026",
        "step rejected",
      ],
    ],
    "Not used",
    "pill grey",
  ],
  [
    "a month that needs a person",
    reportRun({
      outcome: "needs_person",
      steps: [
        { task: "read_figures", result: "2025-04", state: "done" },
        {
          task: "draft_report",
          result: "The model refused to write this month's report.",
          state: "flagged",
        },
      ],
      trail: [],
    }),
    [
      ["Done", "Done Read the month's figures", "April 2025", "step done"],
      [
        "Needs a person",
        "Needs a person Draft the report",
        "The model refused to write this month's report.",
        "step flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
])("%s is shown step by step", async (_, shown, rows, words, pill) => {
  const main = await drawRun(shown);
  expect(shownSteps(main).map((row) => row.slice(0, 4))).toEqual(rows);
  // The sign of each row is its state's.
  expect(shownSteps(main).map((row) => row[4])).toEqual(
    rows.map((row) => row[3]?.replace("step ", "step-sign ")),
  );
  expect(boxOf(main).outcome).toEqual(["P", words, pill]);
});

// protects=C1-10: a run that names no agent has no second heading, and what the server sends for a run of a new kind is shown as text;
// fails_when=a run with no agent draws an empty heading or another's name, or markup in a lender's name, an association's name, a home's label or a reason is drawn as markup;
// no_claim=the answers are stubbed; nothing in the page sets HTML, which the test of the three pages' sources holds as well.
test("a run with no agent has no second heading, and a new kind's words are shown as text", async () => {
  const first = await drawRun(
    reportRun({
      agent: null,
      outcome: "needs_person",
      trigger: {
        kind: "closed_month",
        association: { ...TAYLOR, name: "<i>Taylor</i> Association" },
        period: "2025-01",
      },
      steps: [
        { task: "read_figures", result: "2025-01", state: "done" },
        { task: "draft_report", result: "<b>too large</b>", state: "flagged" },
      ],
      trail: [],
    }),
  );
  // The title, and then the box: no heading of level 2 between them.
  expect(within(first).queryAllByRole("heading", { level: 2 })).toEqual([]);
  expect(first.querySelector("h1")?.nextElementSibling?.className).toBe(
    "run-trigger",
  );
  expect(first.textContent).toBe(
    [
      "Agents",
      "A month was closed",
      "<i>Taylor</i> Association · January 2025",
      "Needs a person",
      "TaskResult",
      "Done Read the month's figures",
      "January 2025",
      "Needs a person Draft the report",
      "<b>too large</b>",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
    ].join(""),
  );
  expect(first.querySelector("b, i")).toBeNull();
  cleanup();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  const second = await drawRun(
    answersRun({
      outcome: "needs_person",
      trigger: {
        kind: "lender_questionnaire",
        lender_name: "<b>Larkmoor</b> Home Loans",
        received_date: "2025-03-10",
        association: TAYLOR,
        unit: { id: "01960000-0000-7000-8000-0000000000b7", label: "<i>1</i>" },
      },
      steps: [
        { task: "read_questions", result: 5, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
        {
          task: "draft_questionnaire",
          result: "<script>alert(1)</script> and <b>more</b>",
          state: "flagged",
        },
      ],
      trail: [],
    }),
  );
  expect(boxOf(second).lines).toEqual([
    "A lender's questionnaire was added",
    "From <b>Larkmoor</b> Home Loans · Mar 10, 2025",
    "Taylor Homeowners Association · <i>1</i>",
  ]);
  expect(
    within(second).getByText("<script>alert(1)</script> and <b>more</b>"),
  ).toBeTruthy();
  expect(second.querySelector("b, i, script")).toBeNull();
});

// --- One set of words (docs/specs/u3-one-set-of-words.md) ----------------

// protects=U3-6 and U3-13: a run's trail names each command by its phrase alone, done only where the call was carried out, and says how each call ended in the words and the colour the Audit log has: quiet where nothing went wrong, red where a call failed or was refused;
// fails_when=a trail prints a command's name as stored, shows the done phrase for a call that was proposed, held, refused or failed, prints an outcome as stored, draws a refusal or a failure grey, or draws "Done", "Proposed" or "Held" red;
// no_claim=the trail is stubbed, one entry of each of the seven outcomes; no run of the world holds a refused call.
test("a trail reads each command's phrase by how its call ended, and each outcome in words", async () => {
  const endings: [
    Run["trail"][number]["outcome"],
    string,
    string,
    string,
    string,
  ][] = [
    [
      "executed",
      "log_invoice_coding",
      "Recorded the coding of an invoice email",
      "Done",
      "pill grey",
    ],
    [
      "proposed",
      "record_vendor_invoice",
      "Record a bill",
      "Proposed",
      "pill grey",
    ],
    [
      "held_over_cap",
      "pay_vendor_bill",
      "Pay a bill",
      "Held: over the spend cap",
      "pill grey",
    ],
    [
      "blocked_off",
      "make_board_packet",
      "Make a board packet",
      "Refused: turned off for agents",
      "pill red",
    ],
    [
      "denied_permission",
      "finalize_lender_questionnaire",
      "Finalize a lender questionnaire",
      "Refused: not allowed",
      "pill red",
    ],
    [
      "rejected_invalid",
      "record_vendor_invoice",
      "Record a bill",
      "Refused: not valid",
      "pill red",
    ],
    [
      "failed",
      "log_invoice_coding",
      "Record the coding of an invoice email",
      "Failed",
      "pill red",
    ],
  ];
  const main = await drawRun(
    run({
      trail: endings.map(([outcome, command], place) => ({
        occurred_at: `2026-12-01T17:03:1${place}.000000Z`,
        actor_label: "Invoice agent",
        command_name: command,
        outcome,
      })),
    }),
  );
  const trail = main.querySelector("table.audit");
  expect(headingsOf(trail)).toEqual(["When", "Who", "Action", "Outcome"]);
  expect(rowsOf(trail).map((row) => row.slice(2))).toEqual(
    endings.map(([, , phrase, words]) => [phrase, words]),
  );
  // Each outcome is a pill that holds its words and nothing else.
  expect(
    Array.from(trail?.querySelectorAll("tbody td:nth-child(4)") ?? []).map(
      (cell) => [
        cell.children.length,
        cell.firstElementChild?.textContent,
        cell.firstElementChild?.className,
      ],
    ),
  ).toEqual(endings.map(([, , , words, pill]) => [1, words, pill]));
  // No name as stored anywhere in the page, and no element for one.
  expect(main.querySelector(".command-name")).toBeNull();
  expect(main.textContent).not.toContain("_");
});

/** The sign of a row of the steps: its class, whether it is hidden, its
 * text and what it draws. */
function signOf(row: Element | undefined) {
  const sign = row?.querySelector("svg");
  return {
    class: sign?.getAttribute("class"),
    hidden: sign?.getAttribute("aria-hidden"),
    text: sign?.textContent,
    named: sign?.querySelector("title, desc, text") ?? null,
    drawing: Array.from(sign?.querySelectorAll("*") ?? []).map(
      (shape) => `${shape.tagName} ${shape.getAttribute("d") ?? ""}`,
    ),
  };
}

// protects=U3-12: a step of a run reads and looks as its state does everywhere: one that waits says "To decide", one whose proposal a person rejected says "Rejected" on the quiet ground under a cross, and only a step an agent could not finish says "Needs a person";
// fails_when=a rejected step is read out as "Needs a person" or keeps the class or the sign of a flagged one, a step that proposes and waits says "Waiting", a flagged step that does not propose reads "Rejected", the cross holds text or is not hidden from assistive technology, or the cross is drawn as another state's sign;
// no_claim=the steps are stubbed, each of the three that propose in each of its three states and three that do not propose; the tints themselves are the style sheet's test's.
test("a step that proposes reads To decide, Approved or Rejected, and any other flagged step needs a person", async () => {
  const proposing: [Step["task"], Run, string][] = [
    ["propose_bill", run(), "Propose the bill"],
    ["propose_answers", answersRun(), "Propose the answers"],
    ["propose_packet", reportRun(), "Propose the packet"],
  ];
  const drawings = new Set<string>();
  for (const [task, base, words] of proposing) {
    const main = await drawRun({
      ...base,
      steps: [
        { task, result: null, state: "waiting" },
        { task: "read_figures", result: "2025-02", state: "done" },
      ],
    });
    const [waiting] = Array.from(main.querySelectorAll("tr.step"));
    expect(shownSteps(main)[0]).toEqual([
      "To decide",
      `To decide ${words}`,
      "To decide",
      "step waiting",
      "step-sign waiting",
    ]);
    drawings.add(signOf(waiting).drawing.join("|"));
    cleanup();
    (await import("../api/client")).queryClient.clear();

    const rejected = await drawRun({
      ...base,
      steps: [
        {
          task,
          result: ["manager1@example.com", "2026-12-02"],
          state: "flagged",
        },
      ],
    });
    expect(shownSteps(rejected)[0]).toEqual([
      "Rejected",
      `Rejected ${words}`,
      "Rejected by manager1@example.com on Dec 2, 2026",
      "step rejected",
      "step-sign rejected",
    ]);
    // The cross: drawn, hidden from assistive technology, with no text.
    const cross = signOf(rejected.querySelector("tr.step") ?? undefined);
    expect(cross.hidden).toBe("true");
    expect(cross.text).toBe("");
    expect(cross.named).toBeNull();
    expect(cross.drawing).toEqual(["path m6.5 6.5 11 11M17.5 6.5l-11 11"]);
    drawings.add(cross.drawing.join("|"));
    expect(rejected.textContent).not.toContain("Needs a person");
    cleanup();
    (await import("../api/client")).queryClient.clear();

    const approved = await drawRun({
      ...base,
      steps: [
        {
          task,
          result: ["manager1@example.com", "2026-12-02"],
          state: "done",
        },
      ],
    });
    expect(shownSteps(approved)[0]).toEqual([
      "Done",
      `Done ${words}`,
      "Approved by manager1@example.com on Dec 2, 2026",
      "step done",
      "step-sign done",
    ]);
    drawings.add(
      signOf(approved.querySelector("tr.step") ?? undefined).drawing.join("|"),
    );
    cleanup();
    (await import("../api/client")).queryClient.clear();
  }

  // A flagged step that does not propose still needs a person.
  const flagged: [Step["task"], string][] = [
    ["code_invoice", "Code the invoice"],
    ["draft_questionnaire", "Draft the questionnaire"],
    ["draft_report", "Draft the report"],
  ];
  const main = await drawRun(
    run({
      steps: flagged.map(([task]) => ({
        task,
        result: "no association is named",
        state: "flagged",
      })),
    }),
  );
  expect(shownSteps(main)).toEqual(
    flagged.map(([, words]) => [
      "Needs a person",
      `Needs a person ${words}`,
      "no association is named",
      "step flagged",
      "step-sign flagged",
    ]),
  );
  drawings.add(
    signOf(main.querySelector("tr.step") ?? undefined).drawing.join("|"),
  );
  // Four states, four signs, each drawn another way.
  expect(drawings.size).toBe(4);
});

// protects=U3-17: a time on the Agents page is the reader's own: a trail's to the second, since its entries share a minute and their order matters, the list's to the minute, each in an element that keeps the value sent and says the exact UTC value to a pointer;
// fails_when=a time is written in UTC on its face, a trail's time loses its seconds, the list's shows them, the zone's name is left off, the `datetime` is not the value sent, or the title holds the reader's time;
// no_claim=two zones are tried, the run's and UTC; a browser's own zone is the browser file's.
test("a trail's times have their seconds and the list's the minute, each with its UTC value as its title", async () => {
  function times(selector: string): (string | null)[][] {
    return Array.from(document.querySelectorAll(`${selector} tbody time`)).map(
      (time) => [
        time.textContent,
        time.getAttribute("datetime"),
        time.getAttribute("title"),
      ],
    );
  }
  const main = await drawRun(run());
  expect(
    main.querySelectorAll("table.audit tbody td:first-child"),
  ).toHaveLength(4);
  expect(times("table.audit")).toEqual([
    [
      "Dec 1, 2026, 9:03:11 AM PST",
      "2026-12-01T17:03:11.100000Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 1, 2026, 9:03:11 AM PST",
      "2026-12-01T17:03:11.200000Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 2, 2026, 1:15:00 AM PST",
      "2026-12-02T09:15:00.000000Z",
      "2026-12-02 09:15:00 UTC",
    ],
    [
      "Dec 2, 2026, 1:15:00 AM PST",
      "2026-12-02T09:15:00.000000Z",
      "2026-12-02 09:15:00 UTC",
    ],
  ]);
  // The day a step names is the day the server sent, and no time.
  expect(main.querySelector("table.run-steps time")).toBeNull();
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // Drawn again for a reader in UTC: the other text, and the same title.
  zoneForThisTest("UTC");
  await drawRun(run());
  expect(times("table.audit")).toEqual([
    [
      "Dec 1, 2026, 5:03:11 PM UTC",
      "2026-12-01T17:03:11.100000Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 1, 2026, 5:03:11 PM UTC",
      "2026-12-01T17:03:11.200000Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 2, 2026, 9:15:00 AM UTC",
      "2026-12-02T09:15:00.000000Z",
      "2026-12-02 09:15:00 UTC",
    ],
    [
      "Dec 2, 2026, 9:15:00 AM UTC",
      "2026-12-02T09:15:00.000000Z",
      "2026-12-02 09:15:00 UTC",
    ],
  ]);
  // The step's day is the day sent, in any zone.
  expect(shownSteps(document.body).at(-1)?.[2]).toBe(
    "Approved by manager1@example.com on Dec 2, 2026",
  );
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // The list of runs: to the minute, in UTC and then in the run's zone.
  const items = [
    listed({ id: APPROVED_ID }),
    listed({ id: HANDED_ID, started_at: "2026-07-01T03:30:59.000000Z" }),
  ];
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items, next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  const inUtc = renderAt("/agents", <App />);
  await screen.findAllByText("Invoice DEMO-0001");
  expect(times("table.runs")).toEqual([
    [
      "Dec 1, 2026, 5:03 PM UTC",
      "2026-12-01T17:03:11.482913Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Jul 1, 2026, 3:30 AM UTC",
      "2026-07-01T03:30:59.000000Z",
      "2026-07-01 03:30:59 UTC",
    ],
  ]);
  inUtc.unmount();
  zoneForThisTest("America/Los_Angeles");
  renderAt("/agents", <App />);
  await screen.findAllByText("Invoice DEMO-0001");
  expect(times("table.runs")).toEqual([
    [
      "Dec 1, 2026, 9:03 AM PST",
      "2026-12-01T17:03:11.482913Z",
      "2026-12-01 17:03:11 UTC",
    ],
    // The evening before, in summer time.
    [
      "Jun 30, 2026, 8:30 PM PDT",
      "2026-07-01T03:30:59.000000Z",
      "2026-07-01 03:30:59 UTC",
    ],
  ]);
});

// protects=U3-18: a month the Agents page shows is in words where it is a month, and a text that only looks like one is left as it came: the subject of a report's run, and no other kind's;
// fails_when=a report's month is listed as stored, a lender named as a month is written is turned into a month in the list or in the box, or an email's subject that is a month's label is rewritten;
// no_claim=the answers are stubbed; a lender of the world has a name in words.
test("a report's month is in words, and a lender named 2025-02 is shown as it came", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: [
          listed({
            id: runId("board_report_draft", 1),
            kind: "board_report_draft",
            agent: REPORT_AGENT,
            subject: ["Taylor Homeowners Association", "2025-02"],
            outcome: "pending",
          }),
          listed({
            id: runId("questionnaire_draft", 2),
            kind: "questionnaire_draft",
            agent: LENDER_AGENT,
            subject: ["2025-02", "Taylor Homeowners Association"],
            outcome: "drafted",
          }),
          listed({
            id: runId("questionnaire_draft", 3),
            kind: "questionnaire_draft",
            agent: LENDER_AGENT,
            subject: ["Larkmoor Home Loans", "2025-02"],
            outcome: "drafted",
          }),
          listed({ id: runId("invoice_coding", 4), subject: "2025-02" }),
        ],
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText(
    "Taylor Homeowners Association · February 2025",
  );
  expect(rowsOf(main.querySelector("table.runs")).map((row) => row[1])).toEqual(
    [
      "Taylor Homeowners Association · February 2025",
      "2025-02 · Taylor Homeowners Association",
      "Larkmoor Home Loans · 2025-02",
      "2025-02",
    ],
  );
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // The box of a questionnaire's run: the lender as it came, the day in
  // words.
  const lender = await drawRun(
    answersRun({
      trigger: {
        kind: "lender_questionnaire",
        lender_name: "2025-02",
        received_date: "2025-03-10",
        association: TAYLOR,
        unit: { id: "01960000-0000-7000-8000-0000000000b7", label: "101" },
      },
    }),
  );
  expect(boxOf(lender).lines).toEqual([
    "A lender's questionnaire was added",
    "From 2025-02 · Mar 10, 2025",
    "Taylor Homeowners Association · 101",
  ]);
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md,
// U5-16) ---------------------------------------------------------------------

const REASON_WITH_MARKUP =
  '<b>no</b> figure of the month <script>window.planted = "ran"</script>';

// A run for each row of the spec's table of part 4, and one with no detail:
// what the list holds as the run's detail, the run's own page with that
// step among its steps, the last of them that holds a result, and the
// words the cell must hold, written out.
const DETAILS: { item: RunItem; page: Run | null; words: string }[] = (
  [
    // A questionnaire's draft that waits, with an answer set aside.
    {
      kind: "questionnaire_draft",
      outcome: "drafted",
      detail: { task: "draft_answers", result: [3, 1, 1, 1], state: "flagged" },
      before: [
        { task: "read_questions", result: 6, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
      ],
      after: [{ task: "propose_answers", result: null, state: "waiting" }],
      words:
        "3 Supported · 1 Needs confirmation · 1 Not found · 1 with no usable answer",
    },
    // And one with none set aside: the fourth number is not said.
    {
      kind: "questionnaire_draft",
      outcome: "drafted",
      detail: { task: "draft_answers", result: [3, 1, 1, 0], state: "done" },
      before: [
        { task: "read_questions", result: 5, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
      ],
      after: [{ task: "propose_answers", result: null, state: "waiting" }],
      words: "3 Supported · 1 Needs confirmation · 1 Not found",
    },
    // A coding that waits: the invoice's number, its day and its amount.
    {
      kind: "invoice_coding",
      outcome: "proposed",
      detail: {
        task: "read_invoice",
        result: ["DEMO-0001", "2025-03-10", 125000],
        state: "done",
      },
      before: FOUND.slice(0, 4),
      after: [{ task: "propose_bill", result: null, state: "waiting" }],
      words: "DEMO-0001 · Mar 10, 2025 · 1,250.00",
    },
    // A drafted report that waits: the kinds of its statements.
    {
      kind: "board_report_draft",
      outcome: "pending",
      detail: {
        task: "write_report",
        result: ["cash", "result", "over_budget"],
        state: "done",
      },
      before: [{ task: "read_figures", result: "2025-01", state: "done" }],
      after: [{ task: "propose_packet", result: null, state: "waiting" }],
      words: "Cash · Result · Over budget",
    },
    // Where the agent stopped: the reason, as it was stored.
    {
      kind: "invoice_coding",
      outcome: "needs_person",
      detail: {
        task: "code_invoice",
        result: "the sender is not a vendor on file",
        state: "flagged",
      },
      before: FOUND.slice(0, 1),
      after: [],
      words: "the sender is not a vendor on file",
    },
    {
      kind: "questionnaire_draft",
      outcome: "needs_person",
      detail: {
        task: "draft_questionnaire",
        result: "the association has no closed month",
        state: "flagged",
      },
      before: [
        { task: "read_questions", result: 5, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
      ],
      after: [],
      words: "the association has no closed month",
    },
    {
      kind: "board_report_draft",
      outcome: "needs_person",
      detail: {
        task: "draft_report",
        result: REASON_WITH_MARKUP,
        state: "flagged",
      },
      before: [{ task: "read_figures", result: "2025-04", state: "done" }],
      after: [],
      words: REASON_WITH_MARKUP,
    },
    // A proposal that was decided: who decided, and the day.
    {
      kind: "invoice_coding",
      outcome: "approved",
      detail: {
        task: "propose_bill",
        result: ["manager1@example.com", "2026-12-02"],
        state: "done",
      },
      before: FOUND,
      after: [],
      words: "Approved by manager1@example.com on Dec 2, 2026",
    },
    {
      kind: "questionnaire_draft",
      outcome: "needs_person",
      detail: {
        task: "propose_answers",
        result: ["manager1@example.com", "2026-12-04"],
        state: "flagged",
      },
      before: [
        { task: "read_questions", result: 5, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
        { task: "draft_answers", result: [3, 1, 1, 0], state: "done" },
      ],
      after: [],
      words: "Rejected by manager1@example.com on Dec 4, 2026",
    },
    {
      kind: "board_report_draft",
      outcome: "rejected",
      detail: {
        task: "propose_packet",
        result: ["manager1@example.com", "2026-12-05"],
        state: "flagged",
      },
      before: [
        { task: "read_figures", result: "2025-01", state: "done" },
        { task: "write_report", result: ["cash"], state: "done" },
      ],
      after: [],
      words: "Rejected by manager1@example.com on Dec 5, 2026",
    },
    // A questionnaire a person finalized: who did, and the day.
    {
      kind: "questionnaire_draft",
      outcome: "finalized",
      detail: {
        task: "finalize_answers",
        result: ["manager1@example.com", "2026-12-03"],
        state: "done",
      },
      before: [
        { task: "read_questions", result: 5, state: "done" },
        { task: "read_figures", result: "2025-02", state: "done" },
        { task: "draft_answers", result: [3, 1, 1, 0], state: "done" },
        {
          task: "propose_answers",
          result: ["manager1@example.com", "2026-12-02"],
          state: "flagged",
        },
      ],
      after: [],
      words: "Finalized by manager1@example.com on Dec 3, 2026",
    },
    // A run none of whose steps holds a result: no detail.
    {
      kind: "invoice_coding",
      outcome: "proposed",
      detail: null,
      before: [],
      after: [],
      words: "",
    },
  ] satisfies {
    kind: RunItem["kind"];
    outcome: RunItem["outcome"];
    detail: Step | null;
    before: Step[];
    after: Step[];
    words: string;
  }[]
).map(({ kind, outcome, detail, before, after, words }, index) => {
  const id = runId(kind, 100 + index);
  const item = listed({
    id,
    kind,
    outcome,
    agent: LISTED_AS[kind].agent,
    subject: LISTED_AS[kind].subject,
    detail,
  });
  if (detail === null) {
    return { item, page: null, words };
  }
  const steps = [...before, detail, ...after];
  const draw = { id, outcome, steps };
  const page =
    kind === "invoice_coding"
      ? run(draw)
      : kind === "questionnaire_draft"
        ? answersRun(draw)
        : reportRun(draw);
  return { item, page, words };
});

// protects=U5-16: a run of the list says what waits in it or what it came to: under Detail, the last of its steps that holds a result, in exactly the words the run's own page writes for that step, since one function words both;
// fails_when=the headings are not the five in order, with Detail the fourth; for a run of a row of the spec's table the cell holds other words than the run's own page writes for that step, as when a second function words the cell; the questionnaire's cell does not read "3 Supported · 1 Needs confirmation · 1 Not found · 1 with no usable answer", as when the answers set aside are counted among those that stand; a run with a null `detail` has anything in its cell; a reason that holds markup is set as HTML; or the cell holds an element of its own, a pill among them;
// no_claim=the answers are stubbed: that the server sends the last step with a result is held by the server's tests; a detail whose step waits is not drawn, since a step that waits holds no result.
test("the list's Detail holds what the run's own page writes for that step", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: DETAILS.map(({ item }) => item),
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findAllByText(LISTED_AS.questionnaire_draft.words);

  const table = main.querySelector("table.runs");
  expect(headingsOf(table)).toEqual([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  // The fourth cell of each row: the words written out, as text and with
  // no element of its own.
  const cells = Array.from(
    main.querySelectorAll("table.runs tbody td:nth-child(4)"),
  );
  expect(cells.map((cell) => cell.textContent)).toEqual(
    DETAILS.map(({ words }) => words),
  );
  expect(cells[0]?.textContent).toBe(
    "3 Supported · 1 Needs confirmation · 1 Not found · 1 with no usable answer",
  );
  for (const cell of cells) {
    expect(cell.className).toBe("");
    expect(cell.children).toHaveLength(0);
  }
  // A run with no detail: an empty cell, with nothing in it.
  expect(cells.at(-1)?.childNodes).toHaveLength(0);
  // A reason that holds markup is shown as those characters.
  expect(main.querySelector("table.runs b, table.runs script")).toBeNull();
  expect((window as { planted?: unknown }).planted).toBeUndefined();
  // The other cells of a row are as they were: the status is a pill, and
  // the detail is none.
  expect(main.querySelectorAll("table.runs .pill")).toHaveLength(
    DETAILS.length,
  );
  expect(
    main.querySelectorAll("table.runs td:nth-child(3) .pill"),
  ).toHaveLength(DETAILS.length);
  const listWords = cells.map((cell) => cell.textContent);
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // Each run's own page: what it writes for that step is what the list's
  // cell held.
  let drawn = 0;
  for (const [index, { item, page }] of DETAILS.entries()) {
    if (page === null || item.detail === null) {
      continue;
    }
    const shown = await drawRun(page);
    const place = page.steps.indexOf(item.detail);
    expect(place, item.id).toBeGreaterThanOrEqual(0);
    // The step is the last of the run's that holds a result.
    expect(
      page.steps.slice(place + 1).every((step) => step.result === null),
      item.id,
    ).toBe(true);
    const written = shownSteps(shown)[place]?.[2];
    expect(written, item.id).toBeTruthy();
    expect(listWords[index], item.id).toBe(written);
    drawn += 1;
    cleanup();
    (await import("../api/client")).queryClient.clear();
  }
  expect(drawn).toBe(DETAILS.length - 1);
});

// --- A next step in the inbox (docs/specs/i2-a-next-step-in-the-inbox.md,
// I2-30) ---------------------------------------------------------------------

// protects=I2-30, work rule 5 and look rule 5: the run of a coding whose email a person finished ends with what the person did, who and on which day, in the words the table of states gives that state, and says nothing of what a model did;
// fails_when=a run whose last step is `record_by_hand` does not read "Record the bill by hand" and "Recorded by hand by" the person "on" the day in words, or one whose last step is `set_email_aside` "Set the email aside" and "Set aside by" the person "on" the day; the first words of the result are not those of `EMAIL` in `web/src/states.ts`; the row is not `step done`; the list's Detail reads otherwise for a run whose `detail` is such a step; the step `code_invoice` before it reads otherwise than it read; the page's note that the steps are worked out from the record is gone; the record of tasks lacks one of the two or says that it proposes; or the page's source holds "Recorded by hand" or "Set aside" as a text of its own;
// no_claim=the answers are stubbed: that the server sends the step for an email a person finished, with the person and the UTC day of the handling, is held by the server's tests.
test("a finished email's run ends with what a person did, in the table's words", async () => {
  const reason = "the sender is not a vendor on file";
  const finished: [Step["task"], "recorded_by_hand" | "set_aside", string][] = [
    ["record_by_hand", "recorded_by_hand", "Record the bill by hand"],
    ["set_email_aside", "set_aside", "Set the email aside"],
  ];
  const lasts: Step[] = [];
  for (const [task, outcome, words] of finished) {
    const last: Step = {
      task,
      result: ["manager1@example.com", "2025-03-10"],
      state: "done",
    };
    lasts.push(last);
    const main = await drawRun(
      run({
        id: HANDED_ID,
        outcome,
        steps: [
          { task: "read_email", result: "Invoice DEMO-0003", state: "done" },
          { task: "code_invoice", result: reason, state: "flagged" },
          last,
        ],
        trail: [],
      }),
    );
    // The first words of the result are the state's own, read from the
    // table here.
    const state = EMAIL[outcome];
    expect(shownSteps(main)).toEqual([
      [
        "Done",
        "Done Read the email",
        "Invoice DEMO-0003",
        "step done",
        "step-sign done",
      ],
      // The agent's step is as the record has it, with its reason.
      [
        "Needs a person",
        "Needs a person Code the invoice",
        reason,
        "step flagged",
        "step-sign flagged",
      ],
      [
        "Done",
        `Done ${words}`,
        `${state.text} by manager1@example.com on Mar 10, 2025`,
        "step done",
        "step-sign done",
      ],
    ]);
    // The run reads as its email does: the state's words on its pill.
    const pill = main.querySelector(".run-trigger")?.nextElementSibling;
    expect([pill?.textContent, pill?.className]).toEqual([
      state.text,
      pillClass(state),
    ]);
    // The note that the steps are worked out from the record stands.
    expect(
      within(main).getByText("Worked out from what the agent recorded."),
    ).toBeTruthy();
    cleanup();
    (await import("../api/client")).queryClient.clear();
  }
  expect(EMAIL.recorded_by_hand).toEqual({
    text: "Recorded by hand",
    colour: "green",
  });
  expect(EMAIL.set_aside).toEqual({ text: "Set aside", colour: "grey" });

  // The list: under Detail, the same words, as text with no element of
  // its own, beside the state's pill.
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: finished.map(([, outcome], index) =>
          listed({
            id: runId("invoice_coding", index + 1),
            outcome,
            subject: "Invoice DEMO-0003",
            detail: lasts[index] ?? null,
          }),
        ),
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findAllByText("Invoice DEMO-0003");
  const rows = Array.from(main.querySelectorAll("table.runs tbody tr"));
  expect(
    rows.map((row) => [
      row.children[2]?.textContent,
      row.children[2]?.querySelector(".pill")?.className,
      row.children[3]?.textContent,
      row.children[3]?.children.length,
    ]),
  ).toEqual([
    [
      "Recorded by hand",
      "pill green",
      "Recorded by hand by manager1@example.com on Mar 10, 2025",
      0,
    ],
    [
      "Set aside",
      "pill grey",
      "Set aside by manager1@example.com on Mar 10, 2025",
      0,
    ],
  ]);

  // The record of tasks holds both, and says of neither that it proposes.
  expect(TASKS.record_by_hand).toEqual({
    text: "Record the bill by hand",
    proposes: false,
  });
  expect(TASKS.set_email_aside).toEqual({
    text: "Set the email aside",
    proposes: false,
  });
  // The page's source holds neither state's words as a text of its own:
  // the result's first words come from the table.
  type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
  const node = globalThis as unknown as {
    process: {
      cwd(): string;
      getBuiltinModule(name: "node:fs"): FileSystem;
    };
  };
  const code = node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/src/pages/AgentRuns.tsx`, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*\/\/.*$/gm, "");
  expect(code).not.toContain("Recorded by hand");
  expect(code).not.toContain("Set aside");
  expect(code).toContain("Record the bill by hand");
});

// --- Each agent's record, above the runs
// (docs/specs/n1-names-and-records.md, N1-37 and N1-42) ---------------------

type AgentRecord = components["schemas"]["AgentRecordOut"];

const RECORDS_HEADING = "What became of each agent's proposals";
const RECORDS_NOTE =
  "Counted from what this company's records hold today. A count says what people decided. It does not say how well an agent works.";

// The five names the Inspection agent's record gave every record
// (docs/specs/m4-7-2-photograph-reading.md), as the other four agents'
// records hold them: null.
const NO_READINGS = {
  read: null,
  nothing_found: null,
  closings_waiting: null,
  closings_as_proposed: null,
  closings_rejected: null,
  posted_alone: null,
  person_asked: null,
};

// The five records, in the reading's order, with counts of every kind: a
// zero, a number of two digits, and null where the record cannot tell. The
// fifth holds every count of its own, each another number, and so do the
// two sums its card shows, 7 and 20: a count read from another name reads
// another number.
const RECORDS: AgentRecord[] = [
  {
    kind: "invoice_coding",
    name: "Invoice agent",
    waiting: 0,
    as_proposed: 1,
    changed: null,
    rejected: 0,
    needs_person: 2,
    then_by_hand: 1,
    then_set_aside: 0,
    ...NO_READINGS,
  },
  {
    kind: "questionnaire_draft",
    name: "Lender questionnaire agent",
    waiting: 3,
    as_proposed: 12,
    changed: 1,
    rejected: 0,
    needs_person: 4,
    then_by_hand: null,
    then_set_aside: null,
    ...NO_READINGS,
  },
  {
    kind: "board_report_draft",
    name: "Board report agent",
    waiting: 0,
    as_proposed: 0,
    changed: null,
    rejected: 1,
    needs_person: 0,
    then_by_hand: null,
    then_set_aside: null,
    ...NO_READINGS,
  },
  {
    kind: "close_preparation",
    name: "Close agent",
    waiting: 7,
    as_proposed: 14,
    changed: null,
    rejected: 1,
    needs_person: 2,
    then_by_hand: null,
    then_set_aside: null,
    ...NO_READINGS,
  },
  {
    kind: "photograph_reading",
    name: "Inspection agent",
    waiting: 4,
    as_proposed: 2,
    changed: null,
    rejected: 1,
    needs_person: 3,
    then_by_hand: null,
    then_set_aside: null,
    read: 98,
    nothing_found: 88,
    closings_waiting: 5,
    closings_as_proposed: 6,
    closings_rejected: 9,
    posted_alone: null,
    person_asked: null,
  },
];

// The Inspection agent's card for that record, whole: its line word for
// word, and its eleven rows, the parts set in under what they are parts
// of.
const INSPECTION_LINE =
  "Reads the photographs of a round and proposes a finding where it sees one, or hands the photograph to a person. Code proposes closing a violation where its later readings found nothing of that kind. A person approves or rejects each proposal.";
const INSPECTION_CARD = {
  name: "Inspection agent",
  lines: [["agent-card-line", INSPECTION_LINE]],
  rows: [
    ["agent-count", "Photographs read", "98"],
    ["agent-count part", "Nothing found", "88"],
    ["agent-count part", "Handed to a person", "3"],
    ["agent-count", "Findings proposed", "7"],
    ["agent-count part", "To decide", "4"],
    ["agent-count part", "Carried out as proposed", "2"],
    ["agent-count part", "Rejected", "1"],
    ["agent-count", "Closings proposed", "20"],
    ["agent-count part", "To decide", "5"],
    ["agent-count part", "Carried out as proposed", "6"],
    ["agent-count part", "Rejected", "9"],
  ],
};

/** What a card holds, read from the page: its name, its paragraphs with
 * their classes, and each row of its counts as its class, its label and
 * its number. */
function cardOf(card: Element) {
  return {
    name: card.querySelector("h3")?.textContent,
    lines: Array.from(card.querySelectorAll("p")).map((line) => [
      line.className,
      line.textContent,
    ]),
    rows: Array.from(card.querySelectorAll("dl > div")).map((row) => [
      row.className,
      row.querySelector("dt")?.textContent,
      row.querySelector("dd")?.textContent,
    ]),
  };
}

/** The elements directly under the page's section, as their tag and their
 * class: what the page holds from its top, in order. */
function partsOf(main: HTMLElement): string[] {
  return Array.from(main.querySelector("section")?.children ?? []).map(
    (part) =>
      part.className === ""
        ? part.tagName
        : `${part.tagName}.${part.className}`,
  );
}

// protects=N1-37: above the runs the Agents page says what became of each agent's proposals: a heading, a card for each of the five agents in the reading's order, each named by its agent, with its line word for word and its counts in one order under the words of the one table, a count the record cannot establish with no row, a zero written 0, the two counts of what a person did after the invoice agent stopped set in under the fifth, the board report agent's and the close agent's line on what a count holds, one line under the cards, and the heading "Runs" above the table of the runs, which is as it was;
// fails_when=a card is missing or out of the reading's order, a line or a label reads otherwise, a null count is drawn as a row with a dash or a zero, a zero is left empty, the invoice agent's last two rows are not set in, a card holds a pill, a rate, a percentage or any text beside its name, its lines and its counts, the line under the cards or one of the two headings is missing or misplaced, or the runs' table has other columns;
// no_claim=the answers are stubbed: that the counts are the stored rows is the server tests'. Nothing is laid out: that the cards stand side by side or one under another is the style sheet's and the browser's.
test("above the runs a card for each agent says what became of its proposals", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, { items: [listed({ id: APPROVED_ID })], next_cursor: null }),
    [RECORDS_ROUTE]: () => json(200, { items: RECORDS }),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Invoice DEMO-0001");
  await within(main).findByRole("heading", { level: 2, name: RECORDS_HEADING });

  // From its top: the title, the heading, the cards, the line under them,
  // the heading of the runs and the runs' card.
  expect(partsOf(main)).toEqual([
    "DIV.title-row",
    "H2.records-heading",
    "DIV.agent-cards",
    "P.records-note",
    "H2.runs-heading",
    "DIV.table-card runs-card",
  ]);
  expect(
    within(main)
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent),
  ).toEqual([RECORDS_HEADING, "Runs"]);
  expect(main.querySelector(".records-note")?.textContent).toBe(RECORDS_NOTE);

  // Five cards, each a section named by its agent, in the reading's order:
  // the Inspection agent's is the last.
  const cards = Array.from(main.querySelectorAll(".agent-cards > *"));
  expect(cards.map((card) => `${card.tagName}.${card.className}`)).toEqual([
    "SECTION.agent-card",
    "SECTION.agent-card",
    "SECTION.agent-card",
    "SECTION.agent-card",
    "SECTION.agent-card",
  ]);
  expect(
    within(main)
      .getAllByRole("region")
      .map((region) => region.getAttribute("aria-labelledby"))
      .map((id) => document.getElementById(id ?? "")?.textContent),
  ).toEqual([
    "Invoice agent",
    "Lender questionnaire agent",
    "Board report agent",
    "Close agent",
    "Inspection agent",
  ]);
  expect(
    within(main)
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual([
    "Invoice agent",
    "Lender questionnaire agent",
    "Board report agent",
    "Close agent",
    "Inspection agent",
  ]);

  // Each card, whole: six, five, four, four and eleven rows.
  expect(cards.map(cardOf)).toEqual([
    {
      name: "Invoice agent",
      lines: [
        [
          "agent-card-line",
          "Reads a vendor's invoice that came by email and proposes the bill. A person approves or rejects it.",
        ],
      ],
      rows: [
        ["agent-count", "To decide", "0"],
        ["agent-count", "Carried out as proposed", "1"],
        ["agent-count", "Rejected", "0"],
        ["agent-count", "Stopped: a person was needed", "2"],
        ["agent-count part", "Then recorded by hand", "1"],
        ["agent-count part", "Then set aside", "0"],
      ],
    },
    {
      name: "Lender questionnaire agent",
      lines: [
        [
          "agent-card-line",
          "Drafts answers to a lender's questionnaire and proposes them. A person finalizes them, as drafted or with changes.",
        ],
      ],
      rows: [
        ["agent-count", "To decide", "3"],
        ["agent-count", "Carried out as proposed", "12"],
        ["agent-count", "Carried out after a change", "1"],
        ["agent-count", "Rejected", "0"],
        ["agent-count", "Stopped: a person was needed", "4"],
      ],
    },
    {
      name: "Board report agent",
      lines: [
        [
          "agent-card-line",
          "Drafts the manager's report of a closed month and proposes the month's board packet with it. A manager makes the packet or rejects the draft.",
        ],
        [
          "agent-card-note",
          "A draft that a manager changed before making the packet is counted under Rejected. The record does not tie a packet to a draft.",
        ],
      ],
      rows: [
        ["agent-count", "To decide", "0"],
        ["agent-count", "Carried out as proposed", "0"],
        ["agent-count", "Rejected", "1"],
        ["agent-count", "Stopped: a person was needed", "0"],
      ],
    },
    {
      name: "Close agent",
      lines: [
        [
          "agent-card-line",
          "Works out the steps that close a month and proposes each one. It is code and calls no model. An accountant or an admin approves the steps.",
        ],
        [
          "agent-card-note",
          "The first three rows count steps, and the close of one month is several steps. The last row counts months.",
        ],
      ],
      rows: [
        ["agent-count", "To decide", "7"],
        ["agent-count", "Carried out as proposed", "14"],
        ["agent-count", "Rejected", "1"],
        ["agent-count", "Stopped: a person was needed", "2"],
      ],
    },
    INSPECTION_CARD,
  ]);
  for (const card of cards) {
    const { name, lines, rows } = cardOf(card);
    // The card's parts in order: the name, the line, the counts, and the
    // second line where the card has one.
    expect(
      Array.from(card.children).map((part) => part.tagName),
      name ?? "",
    ).toEqual(lines.length === 2 ? ["H3", "P", "DL", "P"] : ["H3", "P", "DL"]);
    // A card holds its name, its lines and its counts, and nothing else:
    // no rate, no percentage, no score.
    const [line, note] = lines.map(([, text]) => text);
    expect(card.textContent, name ?? "").toBe(
      [
        name,
        line,
        ...rows.map(([, label, number]) => `${label}${number}`),
        note ?? "",
      ].join(""),
    );
    expect(card.textContent, name ?? "").not.toMatch(/%|rate|score|accuracy/i);
    // A count is no pill, and a number is digits alone.
    expect(card.querySelector(".pill"), name ?? "").toBeNull();
    for (const [, , number] of rows) {
      expect(number, name ?? "").toMatch(/^[0-9]+$/);
    }
  }

  // The runs under their heading, as they were: five columns.
  const table = main.querySelector("table.runs");
  expect(main.querySelector(".runs-heading")?.nextElementSibling).toBe(
    table?.parentElement,
  );
  expect(headingsOf(table)).toEqual([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  expect(rowsOf(table)).toEqual([
    [
      "Invoice agent",
      "Invoice DEMO-0001",
      "Approved",
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
});

// protects=N1-37: a kind of record the page does not know is drawn with its name and its counts and no line, and an agent's name is shown as text whatever it holds;
// fails_when=a card of an unknown kind is left out, breaks the page or is given another kind's line, a count of it is lost, or a name that holds markup is set as HTML;
// no_claim=the answers are stubbed, and the unknown kind is one the generated schema does not hold: the server sends five kinds today.
test("a kind the page does not know has a card with no line, and a name is text", async () => {
  const unknown = {
    kind: "later_agent",
    name: "<b>Later</b> agent",
    waiting: 2,
    as_proposed: 0,
    changed: 5,
    rejected: 0,
    needs_person: 1,
    then_by_hand: null,
    then_set_aside: null,
  };
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
    [RECORDS_ROUTE]: () => json(200, { items: [RECORDS[0], unknown] }),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByRole("heading", { level: 2, name: RECORDS_HEADING });
  const cards = Array.from(main.querySelectorAll("section.agent-card"));
  expect(cards).toHaveLength(2);
  const last = cards[1] as Element;
  expect(cardOf(last)).toEqual({
    name: "<b>Later</b> agent",
    lines: [],
    rows: [
      ["agent-count", "To decide", "2"],
      ["agent-count", "Carried out as proposed", "0"],
      ["agent-count", "Carried out after a change", "5"],
      ["agent-count", "Rejected", "0"],
      ["agent-count", "Stopped: a person was needed", "1"],
    ],
  });
  expect(main.querySelector(".agent-card b")).toBeNull();
  // With no run the cards stand above the words that say so.
  expect(partsOf(main)).toEqual([
    "DIV.title-row",
    "H2.records-heading",
    "DIV.agent-cards",
    "P.records-note",
    "H2.runs-heading",
    "P.status",
  ]);
  expect(main.querySelector("p.status")?.textContent).toBe(
    "No agent has run yet.",
  );
});

// protects=N1-37: the records are asked once, after the runs: their request stands after the runs' in what the page sent, also where the runs are answered late, and it is not sent again when more runs are loaded; the cards are drawn as soon as the records arrive, whatever the runs do;
// fails_when=the records are asked before the runs, as when their query stands in a component drawn above the list; they are asked only once the runs have answered, as when their query stands in a component drawn under the list's table; or they are asked again when Load more fetches the next page;
// no_claim=the answers are stubbed, and the order held is the order the requests were sent in, by the stub's own record of them.
test("the records are asked once, after the runs, also where the runs answer late", async () => {
  let answerRuns: (answer: Response) => void = () => {};
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/agent-runs": (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-first"
        ? json(200, {
            items: [listed({ id: OLDER_ID, subject: "Invoice OLD-1" })],
            next_cursor: null,
          })
        : new Promise<Response>((resolve) => {
            answerRuns = resolve;
          }),
    [RECORDS_ROUTE]: () => json(200, { items: RECORDS }),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");

  // The runs are still out: the cards are drawn, and both requests have
  // been sent, the runs' first.
  await within(main).findByRole("heading", { level: 2, name: RECORDS_HEADING });
  expect(main.querySelectorAll("section.agent-card")).toHaveLength(5);
  expect(within(main).getByText("Loading the runs…")).toBeTruthy();
  expect(main.querySelector("table.runs")).toBeNull();
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/agent-runs?limit=50",
    "GET /api/agent-records",
  ]);

  // The runs arrive, and more are loaded: the records are not asked again.
  answerRuns(
    json(200, {
      items: [listed({ id: APPROVED_ID })],
      next_cursor: "after-first",
    }),
  );
  await within(main).findByText("Invoice DEMO-0001");
  await userEvent.click(
    within(main).getByRole("button", { name: "Load more" }),
  );
  await within(main).findByText("Invoice OLD-1");
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/agent-runs?limit=50",
    "GET /api/agent-records",
    "GET /api/agent-runs?limit=50&cursor=after-first",
  ]);
  expect(main.querySelectorAll("section.agent-card")).toHaveLength(5);
});

// protects=N1-37: when the records cannot be read the page says so in their place and can be asked again, and the runs are drawn as they are, under no heading of their own; when the answer holds no record the page has neither heading, no card and no line, and reads as it read before it had cards; and a run's own page has no card and does not ask for the records;
// fails_when=a failed reading leaves the place empty, breaks the runs or draws a heading over nothing, Try again does not ask again, an empty answer draws a heading, a card or the line under the cards, or a run's page asks for the records or draws a card;
// no_claim=the answers are stubbed; one failure, a 500.
test("records that could not be loaded say so, and with none the page reads as it read", async () => {
  let failing = true;
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, { items: [listed({ id: APPROVED_ID })], next_cursor: null }),
    [RECORDS_ROUTE]: () =>
      failing
        ? json(500, { detail: "Server error" })
        : json(200, { items: RECORDS }),
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
  });
  const failed = renderAt("/agents", <App />);
  let main = await screen.findByRole("main");
  await within(main).findByText("Invoice DEMO-0001");
  const alert = await within(main).findByRole("alert");
  expect(alert.textContent).toBe(
    "Could not load the agents' records. Try again",
  );
  // The line stands in the cards' place, and the runs are as they are.
  expect(partsOf(main)).toEqual([
    "DIV.title-row",
    "P.error records-error",
    "DIV.table-card runs-card",
  ]);
  expect(within(main).queryAllByRole("heading", { level: 2 })).toEqual([]);
  expect(main.querySelector(".agent-card")).toBeNull();
  expect(rowsOf(main.querySelector("table.runs")).map((row) => row[1])).toEqual(
    ["Invoice DEMO-0001"],
  );

  // Try again asks again, and the cards stand where the line stood.
  failing = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await within(main).findByRole("heading", { level: 2, name: RECORDS_HEADING });
  expect(within(main).queryByRole("alert")).toBeNull();
  expect(main.querySelectorAll("section.agent-card")).toHaveLength(5);
  expect(
    fetched.seen().filter((request) => request === "GET /api/agent-records"),
  ).toHaveLength(2);
  failed.unmount();
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // With no item: neither heading, no card and no line.
  const empty = stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, { items: [listed({ id: APPROVED_ID })], next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  const bare = renderAt("/agents", <App />);
  main = await screen.findByRole("main");
  await within(main).findByText("Invoice DEMO-0001");
  expect(empty.seen()).toContain("GET /api/agent-records");
  expect(partsOf(main)).toEqual(["DIV.title-row", "DIV.table-card runs-card"]);
  expect(within(main).queryAllByRole("heading", { level: 2 })).toEqual([]);
  expect(main.querySelector(".agent-card, .records-note")).toBeNull();
  expect(within(main).queryByRole("alert")).toBeNull();
  bare.unmount();
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // A run's own page: no card, and the records are not asked, though the
  // stub would answer them.
  const one = stubFetch({
    ...SESSION,
    [RECORDS_ROUTE]: () => json(200, { items: RECORDS }),
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
  });
  renderAt(`/agents/${APPROVED_ID}`, <App />);
  main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");
  expect(one.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET ${runPath(APPROVED_ID)}`,
  ]);
  expect(main.querySelector(".agent-card, .records-note")).toBeNull();
  expect(
    within(main).queryByRole("heading", { name: RECORDS_HEADING }),
  ).toBeNull();
  expect(within(main).queryByRole("heading", { name: "Runs" })).toBeNull();
});

// protects=N1-42, a run and the list: where the answers hold a person's name, a run's step that proposes, its step that finalizes, the step of what a person did with an email, its trail's column Who and the list's Detail show that name, as it came, and the system and an agent still read "the system" and "an agent";
// fails_when=the page writes anything but the first value of such a step as it came, as when it looks the value up as an address or cuts it at a space, the trail's Who shows another value than `actor_label`, the list's Detail words the step otherwise than the run's page, or a name that holds markup is set as HTML;
// no_claim=the answers are stubbed: that the server sends the label and not the email is the server tests' (N1-11). The page changed in the name of one value alone.
test("a run's steps, its trail and the list's Detail show a person by the name the answer holds", async () => {
  const proposed: Step = {
    task: "propose_bill",
    result: ["Dana Whitcombe", "2026-12-02"],
    state: "done",
  };
  const rejected: Step = {
    task: "propose_answers",
    result: ["Mei-Ling Zhao", "2026-12-02"],
    state: "flagged",
  };
  const finalized: Step = {
    task: "finalize_answers",
    result: ["<b>Tomas</b> Villaseca", "2026-12-03"],
    state: "done",
  };
  const byHand: Step = {
    task: "record_by_hand",
    result: ["Priya Venkat", "2026-12-04"],
    state: "done",
  };
  const approved = run({
    steps: [...FOUND, proposed],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Invoice agent",
        command_name: "record_vendor_invoice",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_invoice_coding",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "Dana Whitcombe",
        command_name: "approve_proposal",
        outcome: "executed",
      },
    ],
  });
  const answers = answersRun({ steps: [rejected, finalized] });
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: [
          listed({ id: APPROVED_ID, detail: proposed }),
          listed({
            id: ANSWERS_ID,
            kind: "questionnaire_draft",
            agent: LENDER_AGENT,
            subject: ["Larkmoor Home Loans", "Taylor Homeowners Association"],
            outcome: "finalized",
            detail: finalized,
          }),
          listed({
            id: HANDED_ID,
            outcome: "recorded_by_hand",
            subject: "Invoice DEMO-0003",
            detail: byHand,
          }),
          listed({
            id: OLDER_ID,
            kind: "questionnaire_draft",
            agent: LENDER_AGENT,
            subject: ["Larkmoor Home Loans", "Taylor Homeowners Association"],
            outcome: "finalized",
            detail: {
              task: "finalize_answers",
              result: ["system", "2026-12-03"],
              state: "done",
            },
          }),
        ],
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, approved),
    [`GET ${runPath(ANSWERS_ID)}`]: () => json(200, answers),
  });

  // The list: under Detail, each step in the words of the run's page.
  const list = renderAt("/agents", <App />);
  let main = await screen.findByRole("main");
  await within(main).findByText("Invoice DEMO-0001");
  expect(rowsOf(main.querySelector("table.runs")).map((row) => row[3])).toEqual(
    [
      "Approved by Dana Whitcombe on Dec 2, 2026",
      "Finalized by <b>Tomas</b> Villaseca on Dec 3, 2026",
      "Recorded by hand by Priya Venkat on Dec 4, 2026",
      "Finalized by the system on Dec 3, 2026",
    ],
  );
  expect(main.querySelector("table.runs b")).toBeNull();
  list.unmount();
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // A run of the invoice agent: the step that proposes, and the trail.
  const first = renderAt(`/agents/${APPROVED_ID}`, <App />);
  main = await screen.findByRole("main");
  await within(main).findByText("Propose the bill");
  expect(rowsOf(main.querySelector("table.run-steps")).at(-1)).toEqual([
    "Done Propose the bill",
    "Approved by Dana Whitcombe on Dec 2, 2026",
  ]);
  expect(
    rowsOf(main.querySelector("table.audit")).map((row) => row[1]),
  ).toEqual(["Invoice agent", "system", "Dana Whitcombe"]);
  first.unmount();
  cleanup();
  (await import("../api/client")).queryClient.clear();

  // A run of the lender questionnaire agent: who rejected the draft, and
  // who finalized.
  renderAt(`/agents/${ANSWERS_ID}`, <App />);
  main = await screen.findByRole("main");
  await within(main).findByText("Finalize the answers");
  expect(
    rowsOf(main.querySelector("table.run-steps")).map((row) => row[1]),
  ).toEqual([
    "Rejected by Mei-Ling Zhao on Dec 2, 2026",
    "Finalized by <b>Tomas</b> Villaseca on Dec 3, 2026",
  ]);
  expect(main.querySelector("table.run-steps b")).toBeNull();
});

// --- The Inspection agent's runs and its card
// (docs/specs/m4-7-2-photograph-reading.md, criterion 16) ---------------------

const INSPECTION_AGENT = {
  id: "01960000-0000-7000-8000-0000000000e5",
  name: "Inspection agent",
};
const HOME = { id: "01960000-0000-7000-8000-0000000000d1", label: "0042" };
const ROUND_ID = "01960000-0000-7000-8000-0000000000b1";
const PHOTOGRAPH_ID = "01960000-0000-7000-8000-0000000000c1";
const READING_ID = "photograph-reading:01960000-0000-7000-8000-0000000000f6";
// The photograph open in its round, written out.
const PHOTOGRAPH_ADDRESS = `/associations/${TAYLOR.id}/inspections/rounds/${ROUND_ID}?photograph=${PHOTOGRAPH_ID}`;

/** A photograph's reading that proposed two findings, of which a person
 * approved the first and the second waits, unless `fields` say otherwise. */
function readingRun(fields: Partial<Run> = {}): Run {
  return {
    id: READING_ID,
    kind: "photograph_reading",
    agent: INSPECTION_AGENT,
    outcome: "finding_proposed",
    trigger: {
      kind: "inspection_photograph",
      association: TAYLOR,
      unit: HOME,
      walked_on: "2025-03-03",
      round_id: ROUND_ID,
      photograph_id: PHOTOGRAPH_ID,
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [
      { task: "read_photograph", result: ["lawn", "vehicles"], state: "done" },
      {
        task: "propose_finding",
        result: ["lawn", "Dana Whitcombe", "2026-12-02"],
        state: "done",
      },
      { task: "propose_finding", result: "vehicles", state: "waiting" },
    ],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Inspection agent",
        command_name: "record_inspection_finding",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "Inspection agent",
        command_name: "record_inspection_finding",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.300000Z",
        actor_label: "system",
        command_name: "log_photograph_reading",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "Dana Whitcombe",
        command_name: "record_inspection_finding",
        outcome: "executed",
      },
      {
        occurred_at: "2026-12-02T09:15:00.000000Z",
        actor_label: "Dana Whitcombe",
        command_name: "approve_proposal",
        outcome: "executed",
      },
    ],
    ...fields,
  };
}

// A run of a reading for each state its photograph can be in, with the
// words and the pill the spec gives that state, written out here, the step
// the list is sent as its detail, and that step as the page words it.
const READINGS_LISTED: [
  RunItem["outcome"],
  string,
  string,
  RunItem["detail"],
  string,
][] = [
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    {
      task: "read_photograph",
      result: "The picture is too dark to read.",
      state: "flagged",
    },
    "The picture is too dark to read.",
  ],
  [
    "finding_proposed",
    "Finding proposed",
    "pill amber",
    { task: "propose_finding", result: "vehicles", state: "waiting" },
    "Vehicles · To decide",
  ],
  [
    "finding_recorded",
    "Finding recorded",
    "pill blue",
    {
      task: "propose_finding",
      result: ["lawn", "Dana Whitcombe", "2026-12-02"],
      state: "done",
    },
    "Lawn · Approved by Dana Whitcombe on Dec 2, 2026",
  ],
  [
    "nothing_found",
    "Nothing found",
    "pill green",
    {
      task: "propose_finding",
      result: ["trash_containers", "Dana Whitcombe", "2026-12-03"],
      state: "flagged",
    },
    "Trash containers · Rejected by Dana Whitcombe on Dec 3, 2026",
  ],
  ["not_read", "Not read", "pill grey", null, ""],
];

// protects=criterion 16 of docs/specs/m4-7-2-photograph-reading.md, its page part: a run of the kind `photograph_reading` is listed with the Inspection agent's name, its photograph as its subject, the association, the home and the round's day in words, as the link to the run, its photograph's state as its outcome, in the words and the pill the one table of a photograph's states gives that state, and under Detail what the run's own page writes for the step it is sent;
// fails_when=a reading's run is listed with no agent, with its round's day as stored or its subject joined otherwise, with a link that leads elsewhere than its run, with other words or another pill than the spec gives one of the five states of a photograph, as when the page or the table of runs keeps words of its own for a reading's outcome, or with a detail that leaves out the kind, the words of what became of the proposal or the stored reason;
// no_claim=the answer is stubbed: one run for each of the five states, though the server lists a reading only while it proposed or needs a person; that a run's outcome is its photograph's state is the server tests'. The colours of the classes are the style sheet's.
test("a reading's run is listed with its photograph as its subject and its photograph's state as its outcome", async () => {
  const items = READINGS_LISTED.map(([outcome, , , detail], index) =>
    listed({
      id: runId("photograph_reading", index + 1),
      kind: "photograph_reading",
      outcome,
      agent: INSPECTION_AGENT,
      subject: LISTED_AS.photograph_reading.subject,
      detail,
    }),
  );
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items, next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findAllByText(LISTED_AS.photograph_reading.words);

  const table = main.querySelector("table.runs");
  expect(rowsOf(table)).toEqual([
    [
      "Inspection agent",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Needs a person",
      "The picture is too dark to read.",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Inspection agent",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Finding proposed",
      "Vehicles · To decide",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Inspection agent",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Finding recorded",
      "Lawn · Approved by Dana Whitcombe on Dec 2, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Inspection agent",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Nothing found",
      "Trash containers · Rejected by Dana Whitcombe on Dec 3, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Inspection agent",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Not read",
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
  expect(rowsOf(table).map((row) => row[3])).toEqual(
    READINGS_LISTED.map(([, , , , words]) => words),
  );
  // The subject is the link to the run, and the only link of its row.
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Track record", "/agents/record"],
    ...READINGS_LISTED.map((_, index) => [
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      `/agents/${runId("photograph_reading", index + 1)}`,
    ]),
  ]);
  // The outcome: a pill that holds the state and nothing else, with the
  // words and the class written out above.
  const pills = Array.from(main.querySelectorAll("td:nth-child(3)")).map(
    (cell) => {
      expect(cell.children).toHaveLength(1);
      return [
        cell.firstElementChild?.textContent,
        cell.firstElementChild?.className,
      ];
    },
  );
  expect(pills).toEqual(
    READINGS_LISTED.map(([, words, pill]) => [words, pill]),
  );
  // One place: they are those the table of a photograph's states gives,
  // which the round's own page shows too.
  expect(READINGS_LISTED.map(([outcome]) => outcome)).toEqual(
    Object.keys(PHOTOGRAPH),
  );
  for (const [index, [outcome]] of READINGS_LISTED.entries()) {
    const state = PHOTOGRAPH[outcome as keyof typeof PHOTOGRAPH];
    expect(pills[index]).toEqual([state.text, pillClass(state)]);
  }
});

// protects=criterion 16, its page part, and work rule 5: the run of a photograph's reading says who ran, that a photograph was added to a round, whose and which, the home and the round's day as a link to the photograph open in its round, its photograph's state as its outcome, and as its steps what the record shows: that the photograph was read, with the kinds that were found in the names every page has for them, and each finding it proposed as a step of its own with its kind and what became of it, the one a person approved done with who and when and the one that waits to decide, and its trail;
// fails_when=the agent's name, a line of the box, the outcome's pill, a task's or a result's words, a state's word or a row of the trail is missing, reworded or out of order; the two proposals are drawn as one step or the second takes the first's place; a kind is shown by its stored name; the link is missing, is named otherwise, or leads elsewhere than the address Work gives a proposed finding on that photograph; or the page offers anything else to press;
// no_claim=the answer is stubbed: a reading with two proposals. That the address opens the photograph's pane is the round's own tests' and the browser file's.
test("a reading's run shows its photograph as a link, its steps and its trail", async () => {
  const main = await drawRun(readingRun());

  expect(main.textContent).toBe(
    [
      "Agents",
      "Inspection agent",
      "A photograph was added to a round",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
      "Finding proposed",
      "TaskResult",
      "Done Read the photograph",
      "Lawn · Vehicles",
      "Done Propose a finding",
      "Lawn · Approved by Dana Whitcombe on Dec 2, 2026",
      "To decide Propose a finding",
      "Vehicles · To decide",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Inspection agent",
      "Record a finding",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Inspection agent",
      "Record a finding",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "system",
      "Recorded the reading of a photograph",
      "Done",
      "Dec 2, 2026, 1:15:00 AM PST",
      "Dana Whitcombe",
      "Recorded a finding",
      "Done",
      "Dec 2, 2026, 1:15:00 AM PST",
      "Dana Whitcombe",
      "Approved a proposal",
      "Done",
    ].join(""),
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Inspection agent" }),
  ).toBeTruthy();
  expect(boxOf(main)).toEqual({
    lines: [
      "A photograph was added to a round",
      "Taylor Homeowners Association · 0042 · Mar 3, 2025",
    ],
    outcome: ["P", "Finding proposed", "pill amber"],
  });
  expect(boxOf(main).outcome).toEqual([
    "P",
    PHOTOGRAPH.finding_proposed.text,
    pillClass(PHOTOGRAPH.finding_proposed),
  ]);
  expect(shownSteps(main)).toEqual([
    [
      "Done",
      "Done Read the photograph",
      "Lawn · Vehicles",
      "step done",
      "step-sign done",
    ],
    [
      "Done",
      "Done Propose a finding",
      "Lawn · Approved by Dana Whitcombe on Dec 2, 2026",
      "step done",
      "step-sign done",
    ],
    [
      "To decide",
      "To decide Propose a finding",
      "Vehicles · To decide",
      "step waiting",
      "step-sign waiting",
    ],
  ]);

  // The photograph is the one link of the page: the home and the round's
  // day name it, the association before it is text, and it leads to the
  // photograph open in its round, where Work leads for a proposed finding.
  const links = within(main).getAllByRole("link");
  expect(
    links.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["0042 · Mar 3, 2025", PHOTOGRAPH_ADDRESS]]);
  expect(within(main).getByRole("link", { name: "0042 · Mar 3, 2025" })).toBe(
    links[0],
  );
  expect(links[0]?.parentElement?.className).toBe("run-trigger-subject");
  expect(links[0]?.parentElement?.firstChild?.textContent).toBe(
    "Taylor Homeowners Association",
  );
  expect(PHOTOGRAPH_ADDRESS).toBe(
    addressOf({
      page: "inspections",
      association_id: TAYLOR.id,
      round_id: ROUND_ID,
      photograph_id: PHOTOGRAPH_ID,
      violation_id: null,
      question_id: null,
      submission_id: null,
      architectural_request_id: null,
      status: null,
      period: null,
      email_id: null,
      bank_account_id: null,
      questionnaire_id: null,
    }),
  );
  expect(within(main).queryAllByRole("button")).toEqual([]);
});

// protects=criterion 16, its page part: the steps of a reading's run read as the record shows for each way a reading can end and each thing that can become of a finding it proposed: one handed to a person shows the stored reason on the step that needs a person, one whose number is not the home's the reason and then "Number read:" with the digits, and a proposal a person rejected reads Rejected with who and when on the quiet ground, since the task proposes;
// fails_when=a reading that was handed over shows no reason or is drawn as done, the digits are left out, stand before the reason or without the words before them, digits with no reason print an empty reason, a rejected finding reads "Needs a person" or keeps the class of a flagged step, as when `propose_finding` is said not to propose, or a waiting, an approved and a rejected proposal of one run are not three steps;
// no_claim=the answers are stubbed, one for each row; the reason is whatever the server stored.
test.each<[string, Partial<Run>, (string | null)[][], string, string]>([
  [
    "handed to a person with its stored reason",
    {
      outcome: "needs_person",
      steps: [
        {
          task: "read_photograph",
          result: "The picture is too dark to read.",
          state: "flagged",
        },
      ],
    },
    [
      [
        "Needs a person",
        "Needs a person Read the photograph",
        "The picture is too dark to read.",
        "step flagged",
        "step-sign flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
  [
    "a number that is not the home's, with its digits",
    {
      outcome: "needs_person",
      steps: [
        {
          task: "read_photograph",
          result: ["The number in the picture is not the home's.", "0417"],
          state: "flagged",
        },
      ],
    },
    [
      [
        "Needs a person",
        "Needs a person Read the photograph",
        "The number in the picture is not the home's. · Number read: 0417",
        "step flagged",
        "step-sign flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
  [
    "digits with no stored reason",
    {
      outcome: "needs_person",
      steps: [{ task: "read_photograph", result: ["", 417], state: "flagged" }],
    },
    [
      [
        "Needs a person",
        "Needs a person Read the photograph",
        "Number read: 417",
        "step flagged",
        "step-sign flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
  [
    "handed to a person with nothing stored",
    {
      outcome: "needs_person",
      steps: [{ task: "read_photograph", result: null, state: "flagged" }],
    },
    [
      [
        "Needs a person",
        "Needs a person Read the photograph",
        "",
        "step flagged",
        "step-sign flagged",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
  [
    "three findings: one rejected, one approved and one that waits",
    {
      outcome: "finding_proposed",
      steps: [
        {
          task: "read_photograph",
          result: ["lawn", "trash_containers", "vehicles"],
          state: "done",
        },
        {
          task: "propose_finding",
          result: ["lawn", "Dana Whitcombe", "2026-12-03"],
          state: "flagged",
        },
        {
          task: "propose_finding",
          result: ["trash_containers", "Mei-Ling Zhao", "2026-12-02"],
          state: "done",
        },
        { task: "propose_finding", result: "vehicles", state: "waiting" },
      ],
    },
    [
      [
        "Done",
        "Done Read the photograph",
        "Lawn · Trash containers · Vehicles",
        "step done",
        "step-sign done",
      ],
      [
        "Rejected",
        "Rejected Propose a finding",
        "Lawn · Rejected by Dana Whitcombe on Dec 3, 2026",
        "step rejected",
        "step-sign rejected",
      ],
      [
        "Done",
        "Done Propose a finding",
        "Trash containers · Approved by Mei-Ling Zhao on Dec 2, 2026",
        "step done",
        "step-sign done",
      ],
      [
        "To decide",
        "To decide Propose a finding",
        "Vehicles · To decide",
        "step waiting",
        "step-sign waiting",
      ],
    ],
    "Finding proposed",
    "pill amber",
  ],
  // The six kinds a reading can find since
  // docs/specs/m4-7-3-three-more-kinds.md, in the order of the kinds, and
  // a finding of each of the three new ones: each by the name the one
  // table gives it, and none as stored.
  [
    "the six kinds, and a finding of each of the three new ones",
    {
      outcome: "finding_proposed",
      steps: [
        {
          task: "read_photograph",
          result: [
            "lawn",
            "trash_containers",
            "vehicles",
            "weeds",
            "mildew",
            "mailbox",
          ],
          state: "done",
        },
        {
          task: "propose_finding",
          result: ["weeds", "Dana Whitcombe", "2026-12-03"],
          state: "flagged",
        },
        {
          task: "propose_finding",
          result: ["mildew", "Mei-Ling Zhao", "2026-12-02"],
          state: "done",
        },
        { task: "propose_finding", result: "mailbox", state: "waiting" },
      ],
    },
    [
      [
        "Done",
        "Done Read the photograph",
        "Lawn · Trash containers · Vehicles · Weeds · Mildew · Mailbox",
        "step done",
        "step-sign done",
      ],
      [
        "Rejected",
        "Rejected Propose a finding",
        "Weeds · Rejected by Dana Whitcombe on Dec 3, 2026",
        "step rejected",
        "step-sign rejected",
      ],
      [
        "Done",
        "Done Propose a finding",
        "Mildew · Approved by Mei-Ling Zhao on Dec 2, 2026",
        "step done",
        "step-sign done",
      ],
      [
        "To decide",
        "To decide Propose a finding",
        "Mailbox · To decide",
        "step waiting",
        "step-sign waiting",
      ],
    ],
    "Finding proposed",
    "pill amber",
  ],
  [
    "a finding that was approved, on a photograph whose finding is recorded",
    {
      outcome: "finding_recorded",
      steps: [
        { task: "read_photograph", result: ["lawn"], state: "done" },
        {
          task: "propose_finding",
          result: ["lawn", "Dana Whitcombe", "2026-12-02"],
          state: "done",
        },
      ],
    },
    [
      [
        "Done",
        "Done Read the photograph",
        "Lawn",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Propose a finding",
        "Lawn · Approved by Dana Whitcombe on Dec 2, 2026",
        "step done",
        "step-sign done",
      ],
    ],
    "Finding recorded",
    "pill blue",
  ],
])("a reading's steps: %s", async (_name, fields, steps, outcome, pill) => {
  const main = await drawRun(readingRun(fields));
  expect(shownSteps(main)).toEqual(steps);
  expect(boxOf(main).outcome).toEqual(["P", outcome, pill]);
  cleanup();
});

// protects=M4-7-2, "The Agents page": where a reading proposed several findings each proposal is a step of its own, a row under a key of its own, so that a row is neither lost nor drawn twice when the run is read again;
// fails_when=the steps of a run are keyed by their task alone, as they were while a task stood in a run once: the two proposals of a reading then share a key, which the page's library reports and under which a row can be left out or doubled when the steps change;
// no_claim=the answer is stubbed. What is held is that the library reports no two rows under one key while the run is drawn, and that the rows are there: a second reading of a changed run is not made here.
test("each finding a reading proposed is a row under a key of its own", async () => {
  const reported = vi.spyOn(console, "error").mockImplementation(() => {});
  try {
    const main = await drawRun(readingRun());
    expect(shownSteps(main).map((row) => row[1])).toEqual([
      "Done Read the photograph",
      "Done Propose a finding",
      "To decide Propose a finding",
    ]);
    expect(
      reported.mock.calls
        .map((call) => call.map(String).join(" "))
        .filter((said) => /same key/.test(said)),
    ).toEqual([]);
  } finally {
    reported.mockRestore();
  }
});

// protects=inspection rule 19 and work rule 4 on the Agents page: everything the server sends of a reading's run is shown as text and never set as HTML: the association's name, the home's label, the stored reason, the digits that were read, a kind this page does not know, and the label of the person who decided, in the run's page and in the list;
// fails_when=a reason, digits, a kind, a label, a home or an association that holds markup is set as HTML, in a step's result, in the box, in the list's subject or under Detail, so that an element of it is in the page or its script runs;
// no_claim=the answers are stubbed; the markup is this test's, and no reply of a model is in it.
test("what a reading's run holds is shown as text, in the run and in the list", async () => {
  const reason =
    '<b>no</b> number <script>window.planted = "ran"</script> on the door';
  const marked = readingRun({
    outcome: "needs_person",
    trigger: {
      kind: "inspection_photograph",
      association: { id: TAYLOR.id, name: "<i>Taylor</i> Association" },
      unit: { id: HOME.id, label: "<u>0042</u>" },
      walked_on: "2025-03-03",
      round_id: ROUND_ID,
      photograph_id: PHOTOGRAPH_ID,
    },
    steps: [
      {
        task: "read_photograph",
        result: [reason, "<em>12</em>"],
        state: "flagged",
      },
      {
        task: "propose_finding",
        result: ["<b>fences</b>", "<b>Tomas</b> Villaseca", "2026-12-03"],
        state: "done",
      },
      { task: "propose_finding", result: "<i>sheds</i>", state: "waiting" },
    ],
    trail: [],
  });
  const main = await drawRun(marked);
  expect(boxOf(main).lines).toEqual([
    "A photograph was added to a round",
    "<i>Taylor</i> Association · <u>0042</u> · Mar 3, 2025",
  ]);
  expect(
    rowsOf(main.querySelector("table.run-steps")).map((row) => row[1]),
  ).toEqual([
    `${reason} · Number read: <em>12</em>`,
    "<b>fences</b> · Approved by <b>Tomas</b> Villaseca on Dec 3, 2026",
    "<i>sheds</i> · To decide",
  ]);
  expect(main.querySelector("b, i, u, em, script")).toBeNull();
  expect((window as { planted?: string }).planted).toBeUndefined();
  cleanup();

  // The list: the subject and the detail.
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: [
          listed({
            id: READING_ID,
            kind: "photograph_reading",
            outcome: "needs_person",
            agent: INSPECTION_AGENT,
            subject: ["<i>Taylor</i> Association", "<u>0042</u>", "2025-03-03"],
            detail: {
              task: "read_photograph",
              result: [reason, "<em>12</em>"],
              state: "flagged",
            },
          }),
        ],
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const list = await screen.findByRole("main");
  await within(list).findByText("Needs a person");
  expect(rowsOf(list.querySelector("table.runs"))).toEqual([
    [
      "Inspection agent",
      "<i>Taylor</i> Association · <u>0042</u> · Mar 3, 2025",
      "Needs a person",
      `${reason} · Number read: <em>12</em>`,
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
  expect(list.querySelector("b, i, u, em, script")).toBeNull();
  expect((window as { planted?: string }).planted).toBeUndefined();
});

// protects=work rule 3 for the fifth agent: each of the two tasks of a reading is said to propose or not in the record of tasks, with the words the spec gives it: "Read the photograph" does not propose, and "Propose a finding" does;
// fails_when=a task's words differ from the spec's by a letter, `propose_finding` is said not to propose, so that a rejected finding would read as a step an agent could not finish, or `read_photograph` is said to propose, so that a reading handed to a person would read as rejected;
// no_claim=that the words stand in `web/src/states.ts` and nowhere else is that file's own test's.
test("the record of tasks says of a reading's two tasks whether they propose", () => {
  expect(TASKS.read_photograph).toEqual({
    text: "Read the photograph",
    proposes: false,
  });
  expect(TASKS.propose_finding).toEqual({
    text: "Propose a finding",
    proposes: true,
  });
});

/** The cards of the page, once the records have come. */
async function cardsFor(records: unknown[]): Promise<Element[]> {
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
    [RECORDS_ROUTE]: () => json(200, { items: records }),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByRole("heading", { level: 2, name: RECORDS_HEADING });
  return Array.from(main.querySelectorAll(".agent-cards > *"));
}

/** A card's whole text: its name, its lines and its rows, and nothing
 * between them. */
function textOf(card: { name: string; lines: string[][]; rows: string[][] }) {
  return [
    card.name,
    ...card.lines.map(([, text]) => text),
    ...card.rows.map(([, label, number]) => `${label}${number}`),
  ].join("");
}

// protects=criterion 16, its page part, work rule 5 and inspection rule 26: the Inspection agent's card stands last, after the close agent's, a region named by its agent, with its line word for word and eleven rows in one order: "Photographs read" and, set in under it, "Nothing found" and "Handed to a person"; "Findings proposed" and "Closings proposed", each the three counts under it added, and set in under each what waits, what was carried out as proposed and what was rejected, in the words every card has; each count is the record's own, by its own name; and the card holds no rate, no percentage, no score, no figure of an eval and nothing of photographs of real homes;
// fails_when=the card is not the last or is not a region of that name, one of its five words or of the three every card has reads otherwise, a row is missing, out of order or not set in, a count is read from another name of the record, as the closings' from the findings' or the photographs handed over from those with nothing found, a sum is of other counts, the line reads otherwise, or the card holds any text beside its name, its line and its rows;
// no_claim=the answer is stubbed, with every count of the record another number: that the counts are the stored rows is the server tests'. The reading sends the kinds in one order, and the page draws them as they come: that the fifth is sent last is the server tests'.
test("the Inspection agent's card stands last and says what became of what it read and proposed", async () => {
  const cards = await cardsFor(RECORDS);
  expect(cards).toHaveLength(5);
  const card = cards.at(-1) as HTMLElement;
  const main = screen.getByRole("main");
  expect(within(main).getByRole("region", { name: "Inspection agent" })).toBe(
    card,
  );
  expect(card.previousElementSibling).toBe(
    within(main).getByRole("region", { name: "Close agent" }),
  );
  expect(card.nextElementSibling).toBeNull();

  expect(cardOf(card)).toEqual(INSPECTION_CARD);
  expect(cardOf(card)).toEqual({
    name: "Inspection agent",
    lines: [
      [
        "agent-card-line",
        "Reads the photographs of a round and proposes a finding where it sees one, or hands the photograph to a person. Code proposes closing a violation where its later readings found nothing of that kind. A person approves or rejects each proposal.",
      ],
    ],
    rows: [
      ["agent-count", "Photographs read", "98"],
      ["agent-count part", "Nothing found", "88"],
      ["agent-count part", "Handed to a person", "3"],
      ["agent-count", "Findings proposed", "7"],
      ["agent-count part", "To decide", "4"],
      ["agent-count part", "Carried out as proposed", "2"],
      ["agent-count part", "Rejected", "1"],
      ["agent-count", "Closings proposed", "20"],
      ["agent-count part", "To decide", "5"],
      ["agent-count part", "Carried out as proposed", "6"],
      ["agent-count part", "Rejected", "9"],
    ],
  });
  // Its parts in order, and its whole text: nothing beside its name, its
  // line and its rows.
  expect(Array.from(card.children).map((part) => part.tagName)).toEqual([
    "H3",
    "P",
    "DL",
  ]);
  expect(card.textContent).toBe(textOf(INSPECTION_CARD));
  expect(card.textContent).not.toMatch(
    /%|rate|score|accura|eval|measure|pass|golden|real|drawing|[0-9]\s*(of|in|\/)\s*[0-9]/i,
  );
  // No count is a pill, though three of the labels are states' words
  // elsewhere: no element of the card carries a pill's class or a
  // colour's, a label and a number are plain text with no class of their
  // own, and each number is digits alone (look rule 5).
  expect(card.querySelector(".pill")).toBeNull();
  for (const element of [card, ...card.querySelectorAll("*")]) {
    expect(element.getAttribute("class") ?? "", element.outerHTML).not.toMatch(
      /\b(pill|blue|green|amber|grey|red)\b/,
    );
  }
  for (const row of card.querySelectorAll("dl > div")) {
    const label = row.querySelector("dt");
    const number = row.querySelector("dd");
    expect(row.children).toHaveLength(2);
    expect(label?.getAttribute("class")).toBeNull();
    expect(number?.getAttribute("class")).toBeNull();
    expect(label?.children).toHaveLength(0);
    expect(number?.children).toHaveLength(0);
    expect(number?.textContent).toMatch(/^[0-9]+$/);
  }
});

// protects=criterion 16, its page part, and work rule 3: with nothing counted the Inspection agent's card holds every row with a zero, written 0, and a count the record cannot establish has no row: a sum one of whose three counts is null is not shown, and nothing stands in a null count's place; an agent's name that holds markup is shown as text;
// fails_when=a zero is left empty or its row is not drawn, a null count is drawn as a row with a zero or a dash, a sum is shown that leaves a null count out or counts it as nothing, a row that can be told is lost with one that cannot, or the name is set as HTML;
// no_claim=the answers are stubbed. The server sends a number for each of this card's counts today: a null is what the shape allows, and what an older reading would hold.
test("a card with nothing counted shows zeros, and a count that is null has no row", async () => {
  const nothing: AgentRecord = {
    kind: "photograph_reading",
    name: "<b>Inspection</b> agent",
    waiting: 0,
    as_proposed: 0,
    changed: null,
    rejected: 0,
    needs_person: 0,
    then_by_hand: null,
    then_set_aside: null,
    read: 0,
    nothing_found: 0,
    closings_waiting: 0,
    closings_as_proposed: 0,
    closings_rejected: 0,
    posted_alone: null,
    person_asked: null,
  };
  let [card] = await cardsFor([nothing]);
  const zeros = {
    name: "<b>Inspection</b> agent",
    lines: [["agent-card-line", INSPECTION_LINE]],
    rows: [
      ["agent-count", "Photographs read", "0"],
      ["agent-count part", "Nothing found", "0"],
      ["agent-count part", "Handed to a person", "0"],
      ["agent-count", "Findings proposed", "0"],
      ["agent-count part", "To decide", "0"],
      ["agent-count part", "Carried out as proposed", "0"],
      ["agent-count part", "Rejected", "0"],
      ["agent-count", "Closings proposed", "0"],
      ["agent-count part", "To decide", "0"],
      ["agent-count part", "Carried out as proposed", "0"],
      ["agent-count part", "Rejected", "0"],
    ],
  };
  expect(cardOf(card as Element)).toEqual(zeros);
  expect(card?.textContent).toBe(textOf(zeros));
  expect(card?.querySelector("b")).toBeNull();
  cleanup();

  // What the record cannot tell: how many photographs were read, how many
  // were handed over, how many findings were rejected, and anything of the
  // closings. `changed` is null for this agent always, and has no row on
  // its card whatever it holds.
  [card] = await cardsFor([
    {
      ...nothing,
      name: "Inspection agent",
      read: null,
      nothing_found: 12,
      needs_person: null,
      waiting: 4,
      as_proposed: 2,
      changed: 31,
      rejected: null,
      closings_waiting: null,
      closings_as_proposed: null,
      closings_rejected: null,
      posted_alone: null,
      person_asked: null,
    },
  ]);
  const told = {
    name: "Inspection agent",
    lines: [["agent-card-line", INSPECTION_LINE]],
    rows: [
      ["agent-count part", "Nothing found", "12"],
      ["agent-count part", "To decide", "4"],
      ["agent-count part", "Carried out as proposed", "2"],
    ],
  };
  expect(cardOf(card as Element)).toEqual(told);
  expect(card?.textContent).toBe(textOf(told));
  cleanup();

  // One count of the closings alone: its row, and no sum.
  [card] = await cardsFor([
    {
      ...nothing,
      name: "Inspection agent",
      closings_waiting: null,
      closings_as_proposed: 6,
      closings_rejected: null,
      posted_alone: null,
      person_asked: null,
    },
  ]);
  expect(cardOf(card as Element).rows.slice(7)).toEqual([
    ["agent-count part", "Carried out as proposed", "6"],
  ]);
});
