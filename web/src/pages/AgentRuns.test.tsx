// The runs of the agents (docs/specs/m2-2-work-in-view.md, W-10, W-11):
// what the list and one run show of the answers of GET /api/agent-runs and
// GET /api/agent-runs/{id}, in the words the spec gives, and their place
// in the shell.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";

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

function listed(fields: Partial<RunItem> & Pick<RunItem, "id">): RunItem {
  return {
    kind: "invoice_coding",
    agent: AGENT,
    subject: "Invoice DEMO-0001",
    outcome: "approved",
    started_at: "2026-12-01T17:03:11.482913Z",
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
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Invoice DEMO-0001")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/agent-runs?limit=50",
  ]);
  expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
    "Agents",
  );
  const table = main.querySelector("table.runs");
  expect(table?.parentElement?.className).toBe("table-card runs-card");
  expect(headingsOf(table)).toEqual(["Agent", "Subject", "Outcome", "When"]);
  expect(rowsOf(table)).toEqual([
    [
      "Invoice agent",
      "Invoice DEMO-0001",
      "Approved",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Second agent",
      "(no subject)",
      "Needs a person",
      "2026-12-01 17:03:10 UTC",
    ],
  ]);
  // Each row is a link to its run, and its outcome is the inbox's pill.
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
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
  expect(fetched.seen()[3]).toBe(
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
  expect(main.textContent).toBe("AgentsNo agent has run yet.");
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
      "From Greenway Lawn Care <greenway-billing@example.com> · 2025-03-10",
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
      "DEMO-0001 · 2025-03-10 · 1,250.00",
      "Done Propose the bill",
      "Approved by manager1@example.com on 2026-12-02",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoCommandOutcome",
      "2026-12-01 17:03:11 UTC",
      "Invoice agent",
      "record_vendor_invoice",
      "proposed",
      "2026-12-01 17:03:11 UTC",
      "system",
      "log_invoice_coding",
      "executed",
      "2026-12-02 09:15:00 UTC",
      "manager1@example.com",
      "record_vendor_invoice",
      "executed",
      "2026-12-02 09:15:00 UTC",
      "manager1@example.com",
      "approve_proposal",
      "executed",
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
    "From Greenway Lawn Care <greenway-billing@example.com> · 2025-03-10",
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
  expect(headingsOf(trail)).toEqual(["When", "Who", "Command", "Outcome"]);
  expect(rowsOf(trail).map((row) => row.slice(1))).toEqual([
    ["Invoice agent", "record_vendor_invoice", "proposed"],
    ["system", "log_invoice_coding", "executed"],
    ["manager1@example.com", "record_vendor_invoice", "executed"],
    ["manager1@example.com", "approve_proposal", "executed"],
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

// protects=W-10: a proposal that waits is shown as waiting, a rejected one as needing a person, and a coding that was handed over shows its reason, each with the state's own word and class; an email with no subject says so;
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
        "Waiting",
        "Waiting Propose the bill",
        "Waiting for a person",
        "step waiting",
        "step-sign waiting",
      ],
    ],
    "Proposed",
    "pill blue",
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
        "Needs a person",
        "Needs a person Propose the bill",
        "Rejected by accountant1@example.com on 2026-12-03",
        "step flagged",
        "step-sign flagged",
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
  if (fields.trigger?.subject === null) {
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
// no_claim=the eight links, their order and their icons are held by the shell's own test.
test.each(["/agents", `/agents/${APPROVED_ID}`])(
  "%s is drawn in the shell with Agents marked",
  async (path) => {
    stubFetch({
      ...SESSION,
      "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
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
    expect(within(side).getAllByRole("link")).toHaveLength(8);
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
    [`GET ${runPath(APPROVED_ID)}`]: () => json(200, run()),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await userEvent.click(
    await within(main).findByRole("link", { name: "Invoice DEMO-0001" }),
  );
  expect(await within(main).findByText("Propose the bill")).toBeTruthy();
  expect(fetched.seen()[3]).toBe(`GET ${runPath(APPROVED_ID)}`);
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
