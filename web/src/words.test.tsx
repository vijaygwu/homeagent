// One set of words, across the pages (docs/specs/u3-one-set-of-words.md,
// U3-7 and U3-19): no page prints a command's name as stored, but for the
// Audit log under its phrase, and no staff page this piece owns writes a
// day, a month or a time as stored, moves a day by the reader's zone, or
// says how long ago a thing was.
//
// Every page is drawn through the app, as a signed-in admin sees it, with
// answers written here. Every text a person could have typed holds no
// digit, so that what has the shape of a stored day is a day.
import { cleanup, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "./App";
import { queryClient } from "./api/client";
import type { components, paths } from "./api/schema";
import { COMMAND_NAMES, COMMAND_PHRASES } from "./commands";
import sampleText from "./pages/board-packet-v1.sample.json?raw";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "./test/helpers";
import {
  balanceSheet,
  incomeStatement,
  payables,
  receivables,
} from "./test/statements";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file,
// for a reader in either zone. So a mark of what is overdue hangs on no
// day the tests run on.
vi.mock("./times", async (original) => ({
  ...(await original<typeof import("./times")>()),
  readersDay: () => "2026-12-15",
}));

type Schemas = components["schemas"];

const A = "01960000-0000-7000-8000-0000000000a1";
const UNDER = `/api/associations/${A}`;
const ABBOTT = { id: A, name: "Abbott Townhomes" };
const AGENT = { id: "01960000-0000-7000-8000-0000000000e1", name: "An agent" };
const EMAIL = "manager@alder.example.com";

/** An id of the kind the server gives, numbered. */
function id(number: number): string {
  return `01960000-0000-7000-8000-${String(number).padStart(12, "0")}`;
}

type Answers = Record<string, unknown>;

/** The app at a path, with the session and the header of an association
 * answered, and the answers given: each a body the request is answered
 * with, by "GET /path". A request with no answer fails the test. */
function draw(path: string, answers: Answers) {
  const header: Schemas["AssociationInViewOut"] = {
    id: A,
    name: ABBOTT.name,
    kind: "townhome",
    unit_count: 12,
    closed_through: "2025-02",
    open_from: "2025-03",
  };
  const all: Answers = {
    [`GET /api/work/associations/${A}`]: header,
    ...answers,
  };
  const fetched = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    ...Object.fromEntries(
      Object.entries(all).map(([key, body]) => [key, () => json(200, body)]),
    ),
  });
  renderAt(path, <App />);
  return fetched;
}

/** The text of an element without the elements a selector finds in it. */
function textWithout(element: HTMLElement, selector: string): string {
  const copy = element.cloneNode(true) as HTMLElement;
  for (const found of copy.querySelectorAll(selector)) {
    found.remove();
  }
  return copy.textContent ?? "";
}

// --- U3-7: no name as stored ----------------------------------------------

// The seven ways a call ends: each command is drawn with each.
const OUTCOMES: Schemas["AuditEntryOut"]["outcome"][] = [
  "executed",
  "proposed",
  "held_over_cap",
  "blocked_off",
  "denied_permission",
  "rejected_invalid",
  "failed",
];

/** Holds a page's text to no name of the table and no underscore. */
function expectNoNameAsStored(text: string) {
  expect(text.length).toBeGreaterThan(200);
  expect(text).not.toContain("_");
  for (const name of COMMAND_NAMES) {
    expect(text, name).not.toContain(name);
  }
}

// protects=U3-7: a person never meets a command's name as the code has it: on Work, in a run's trail and in the Audit log every command of the product reads as its phrase, and the name as stored stands in one place only, small, under the phrase in the Audit log;
// fails_when=Work prints a proposal's title as it came, a trail or the Audit log prints a name for any one of the 99 commands, a command has no phrase and falls to its name, or the Audit log shows the name anywhere but in `span.command-name`;
// no_claim=the answers are stubbed: a proposal and an entry of every command of the table, which no world holds. That the table holds every command of the product is `commands.test.ts`'s.
test("no page prints a command's name as stored, but the Audit log under its phrase", async () => {
  expect(COMMAND_NAMES).toHaveLength(99);
  // The four commands of who checked and what was sent
  // (docs/specs/r1-who-checked-and-what-was-sent.md, R1-32), each with
  // its two phrases written out: a proposal, a trail entry and an audit
  // entry of each is held to them below.
  const signoffs = (
    [
      [
        "record_answer_sheet_sent",
        "Record an answer sheet sent",
        "Recorded an answer sheet sent",
      ],
      [
        "record_packet_given",
        "Record a packet given to the board",
        "Recorded a packet given to the board",
      ],
      [
        "record_packet_ratified",
        "Record a board's ratification",
        "Recorded a board's ratification",
      ],
      [
        "review_bank_reconciliation",
        "Review a bank reconciliation",
        "Reviewed a bank reconciliation",
      ],
    ] as const
  ).map(([name, proposed, done]) => ({
    place: COMMAND_NAMES.indexOf(name),
    name,
    proposed,
    done,
  }));
  for (const { place, name } of signoffs) {
    expect(place, name).toBeGreaterThanOrEqual(0);
  }

  // Work, with a proposal of every command.
  const queue: Schemas["QueueOut"] = {
    scope: "all",
    association: null,
    kinds: (
      [
        "proposal",
        "invoice_email",
        "bill_to_approve",
        "bill_to_pay",
        "bank_to_reconcile",
        "month_to_close",
        "packet_to_make",
      ] as const
    ).map((kind) => ({
      kind,
      count: kind === "proposal" ? COMMAND_NAMES.length : 0,
      items:
        kind === "proposal"
          ? COMMAND_NAMES.map((name) => ({
              association: ABBOTT,
              date: "2025-03-01",
              title: name,
              agent: AGENT.name,
              reason: null,
              period: null,
              reconciliation: null,
              count: 1,
              target: {
                page: "audit" as const,
                association_id: null,
                period: null,
                bank_account_id: null,
                status: null,
                questionnaire_id: null,
                email_id: null,
                round_id: null,
                photograph_id: null,
                violation_id: null,
                question_id: null,
                submission_id: null,
                architectural_request_id: null,
                reserve_plan_id: null,
              },
              thing: null,
              total_cents: null,
              due: null,
            }))
          : [],
    })),
  };
  draw("/work?scope=all", { "GET /api/work/queue": queue });
  let main = await screen.findByRole("main");
  await within(main).findByText("Make a board packet");
  expect(main.querySelectorAll("tbody tr")).toHaveLength(99);
  // A proposal of each of the four reads as its phrase for a thing asked
  // for.
  for (const { place, name, proposed } of signoffs) {
    expect(
      main.querySelectorAll("th.work-what")[place]?.textContent,
      name,
    ).toBe(proposed);
  }
  // The command that gives a bill its due day among them, by its phrase.
  const dueDay = COMMAND_NAMES.indexOf("record_vendor_bill_due_day");
  expect(dueDay).toBeGreaterThanOrEqual(0);
  expect(main.querySelectorAll("th.work-what")[dueDay]?.textContent).toBe(
    "Record a bill's due day",
  );
  expect(
    Array.from(main.querySelectorAll("th.work-what")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual(COMMAND_NAMES.map((name) => COMMAND_PHRASES[name].proposed));
  expectNoNameAsStored(main.textContent ?? "");
  cleanup();
  queryClient.clear();

  // A run, with a trail entry of every command, ended each of seven ways.
  const runId = `invoice-coding:${id(1)}`;
  const run: Schemas["AgentRunDetailOut"] = {
    id: runId,
    kind: "invoice_coding",
    agent: AGENT,
    outcome: "approved",
    trigger: {
      kind: "invoice_email",
      from_address: "billing@example.com",
      subject: "An invoice",
      received_date: "2025-03-01",
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [{ task: "read_email", result: "An invoice", state: "done" }],
    trail: COMMAND_NAMES.map((name, place) => ({
      occurred_at: "2026-12-01T17:03:11.100000Z",
      actor_label: "system",
      command_name: name,
      outcome: OUTCOMES[place % OUTCOMES.length] ?? "executed",
    })),
  };
  draw(`/agents/${runId}`, {
    [`GET /api/agent-runs/${encodeURIComponent(runId)}`]: run,
  });
  main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");
  const trail = Array.from(main.querySelectorAll("table.audit tbody tr"));
  expect(trail).toHaveLength(99);
  // A trail entry of each of the four reads as one of its two phrases, by
  // how the call ended.
  for (const { place, name, proposed, done } of signoffs) {
    expect(trail[place]?.children[2]?.textContent, name).toBe(
      OUTCOMES[place % OUTCOMES.length] === "executed" ? done : proposed,
    );
  }
  expect(trail.map((row) => row.children[2]?.textContent)).toEqual(
    COMMAND_NAMES.map(
      (name, place) =>
        COMMAND_PHRASES[name][
          OUTCOMES[place % OUTCOMES.length] === "executed" ? "done" : "proposed"
        ],
    ),
  );
  expect(main.querySelector(".command-name")).toBeNull();
  expectNoNameAsStored(main.textContent ?? "");
  // A trail entry of the command that gives a bill its due day reads as
  // one of its two phrases, by how the call ended.
  expect(trail[dueDay]?.children[2]?.textContent).toBe(
    OUTCOMES[dueDay % OUTCOMES.length] === "executed"
      ? "Recorded a bill's due day"
      : "Record a bill's due day",
  );
  cleanup();
  queryClient.clear();

  // The Audit log, with an entry of every command: one carried out and one
  // that failed.
  const entries: Schemas["AuditEntryOut"][] = COMMAND_NAMES.flatMap(
    (name, place) =>
      (["executed", "failed"] as const).map((outcome, half) => ({
        id: id(1000 + place * 2 + half),
        occurred_at: "2026-12-01T17:03:11.482913Z",
        association_id: null,
        association_name: null,
        actor_type: "staff",
        actor_id: ADMIN.id,
        actor_label: ADMIN.email,
        command_name: name,
        payload: {},
        outcome,
        proposal_id: null,
        error_code: null,
        error_detail: null,
        withheld: false,
        thing: null,
      })),
  );
  draw("/audit", {
    "GET /api/audit": { items: entries, next_cursor: null },
    // The commands the log holds, for the filter Action: here every one.
    "GET /api/audit/commands": { items: COMMAND_NAMES },
    // The actors the log holds, for the filter Actor: here none is sent.
    "GET /api/audit/actors": { items: [] },
  });
  main = await screen.findByRole("main");
  await within(main).findAllByText("Made a board packet");
  const rows = Array.from(main.querySelectorAll("table.audit tbody tr"));
  expect(rows).toHaveLength(198);
  // An audit entry of each of the four, carried out and failed: its two
  // phrases, each with the name as stored under it.
  for (const { place, name, proposed, done } of signoffs) {
    expect(
      rows
        .slice(place * 2, place * 2 + 2)
        .map((row) => [
          row.querySelector("span.command-phrase")?.textContent,
          row.querySelector("span.command-name")?.textContent,
        ]),
      name,
    ).toEqual([
      [done, name],
      [proposed, name],
    ]);
  }
  // Under each phrase stands the name as stored, in its own element.
  expect(
    rows.map((row) => [
      row.querySelector("span.command-phrase")?.textContent,
      row.querySelector("span.command-name")?.textContent,
    ]),
  ).toEqual(
    COMMAND_NAMES.flatMap((name) => [
      [COMMAND_PHRASES[name].done, name],
      [COMMAND_PHRASES[name].proposed, name],
    ]),
  );
  expect(main.querySelectorAll("span.command-name")).toHaveLength(198);
  // An entry of the command that gives a bill its due day, carried out
  // and failed: its two phrases, each with the name as stored under it.
  expect(
    rows
      .slice(dueDay * 2, dueDay * 2 + 2)
      .map((row) => [
        row.querySelector("span.command-phrase")?.textContent,
        row.querySelector("span.command-name")?.textContent,
      ]),
  ).toEqual([
    ["Recorded a bill's due day", "record_vendor_bill_due_day"],
    ["Record a bill's due day", "record_vendor_bill_due_day"],
  ]);
  // Outside those elements: no name, and no underscore. The filter's
  // choices are among what is read.
  expect(main.querySelectorAll("option").length).toBe(8 + 100 + 1);
  expectNoNameAsStored(textWithout(main, "span.command-name"));
  // And the scan sees a name where one stands.
  expect(main.textContent).toContain("make_board_packet");
});

// --- U3-19: no day moves, and none is left --------------------------------

// A time early in a UTC day, which is the day before in Los Angeles, and
// one late in a UTC day, which is the day after in Kolkata: a page that
// took its day from either through a calendar object would move it.
const EARLY = "2026-12-01T02:30:00.000000Z";
const LATE = "2026-11-27T22:30:00.000000Z";

type Page = {
  name: string;
  path: string;
  answers: Answers;
  /** A text of `main` that is there once the page has its answers. */
  ready: string;
  /** What is pressed, if anything, before the page is read. */
  open?: (main: HTMLElement) => Promise<void>;
  /** Each day and month the page writes in words. */
  words: string[];
  /** How many times of day the page shows. */
  times: number;
};

const period = (label: string, lastDay: string, closed: boolean) => ({
  label,
  first_day: `${label}-01`,
  last_day: `${label}-${lastDay}`,
  status: closed ? ("closed" as const) : ("open" as const),
  closed_at: closed ? EARLY : null,
});

const target = (
  page: Schemas["TargetOut"]["page"],
  fields: Partial<Schemas["TargetOut"]> = {},
): Schemas["TargetOut"] => ({
  page,
  association_id: null,
  period: null,
  bank_account_id: null,
  status: null,
  questionnaire_id: null,
  email_id: null,
  round_id: null,
  photograph_id: null,
  violation_id: null,
  question_id: null,
  submission_id: null,
  architectural_request_id: null,
  ...fields,
});

const item = (
  fields: Partial<Schemas["WorkItemOut"]> &
    Pick<Schemas["WorkItemOut"], "target">,
): Schemas["WorkItemOut"] => ({
  association: ABBOTT,
  date: "2025-03-01",
  title: null,
  agent: null,
  reason: null,
  period: null,
  reconciliation: null,
  count: 1,
  thing: null,
  total_cents: null,
  due: null,
  ...fields,
});

const WORK: Record<Schemas["WorkKindOut"]["kind"], Schemas["WorkItemOut"][]> = {
  proposal: [
    item({
      title: "make_board_packet",
      agent: AGENT.name,
      target: target("audit"),
    }),
  ],
  invoice_email: [
    item({
      date: "2025-04-01",
      title: "An invoice",
      reason: "no association is named",
      target: target("invoices", { email_id: id(71) }),
    }),
  ],
  // The bills of a state are one line, which has a count and no day.
  bill_to_approve: [
    item({
      date: null,
      count: 2,
      target: target("bills", { association_id: A, status: "open" }),
    }),
  ],
  bill_to_pay: [
    item({
      date: null,
      count: 3,
      target: target("bills", { association_id: A, status: "approved" }),
    }),
  ],
  bank_to_reconcile: [
    item({
      date: "2025-07-01",
      title: "Operating account",
      period: "2025-07",
      reconciliation: "stale",
      target: target("bank", {
        association_id: A,
        period: "2025-07",
        bank_account_id: id(2),
      }),
    }),
  ],
  month_to_close: [
    item({
      date: "2025-08-01",
      period: "2025-08",
      target: target("trial-balance", { association_id: A, period: "2025-08" }),
    }),
  ],
  packet_to_make: [
    item({
      date: "2025-09-01",
      period: "2025-09",
      target: target("board-packets", {
        association_id: A,
        period: "2025-09",
      }),
    }),
  ],
  // The violations that wait for a notice are one line, which has a count
  // and no day (docs/specs/m4-7-1-inspections.md).
  violation_to_notice: [
    item({
      date: null,
      count: 2,
      target: target("inspections", {
        association_id: A,
        status: "to_notice",
      }),
    }),
  ],
  // The photographs of a round that need a person are one line, which has
  // a count and the day the round was walked
  // (docs/specs/m4-7-2-photograph-reading.md).
  photograph_to_look_at: [
    item({
      date: "2025-03-10",
      count: 3,
      target: target("inspections", {
        association_id: A,
        status: "needs_person",
        round_id: id(7),
      }),
    }),
  ],
  // An owner's email that is not finished is one item, of no association,
  // with the day it was received (docs/specs/m4-2-1-owner-emails.md).
  owner_email: [
    item({
      association: null,
      title: "A second dog",
      target: target("owner_email", { email_id: id(72) }),
    }),
  ],
  // A question an owner asked that is not finished is one item, named by
  // its home (docs/specs/m4-3-homeowner-assistant.md).
  owner_question: [
    item({
      title: "12",
      target: target("owner_question", { question_id: id(73) }),
    }),
  ],
  // An invoice a vendor sent that waits to be recorded is one item, named by
  // its vendor (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  vendor_submission: [
    item({
      title: "Greenway Lawn Care",
      total_cents: 125000,
      target: target("vendor_submission", { submission_id: id(74) }),
    }),
  ],
  // A request to change the outside of a home that waits is one item, named
  // by its home (docs/specs/m2-3-architectural-requests.md).
  architectural_request: [
    item({
      title: "14",
      due: "2025-04-30",
      target: target("architectural_request", {
        architectural_request_id: id(75),
      }),
    }),
  ],
  // Every bill to check is one line, which has a count and no day.
  bill_to_check: [item({ count: 3, target: target("track_record") })],
};

const TRAIL: Schemas["RunTrailEntryOut"][] = [
  {
    occurred_at: EARLY,
    actor_label: AGENT.name,
    command_name: "record_vendor_invoice",
    outcome: "proposed",
  },
  {
    occurred_at: LATE,
    actor_label: EMAIL,
    command_name: "approve_proposal",
    outcome: "executed",
  },
];

const RUNS: Schemas["AgentRunDetailOut"][] = [
  {
    id: `invoice-coding:${id(11)}`,
    kind: "invoice_coding",
    agent: AGENT,
    outcome: "approved",
    trigger: {
      kind: "invoice_email",
      from_address: "billing@example.com",
      subject: "An invoice",
      received_date: "2025-03-01",
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: EARLY,
    steps: [
      { task: "read_email", result: "An invoice", state: "done" },
      {
        task: "read_invoice",
        result: ["LS-A", "2025-02-01", 125000],
        state: "done",
      },
      { task: "propose_bill", result: [EMAIL, "2026-12-01"], state: "done" },
    ],
    trail: TRAIL,
  },
  {
    id: `questionnaire-draft:${id(12)}`,
    kind: "questionnaire_draft",
    agent: AGENT,
    outcome: "finalized",
    trigger: {
      kind: "lender_questionnaire",
      lender_name: "Larkmoor Home Loans",
      received_date: "2025-03-01",
      association: ABBOTT,
      unit: { id: id(3), label: "Unit A" },
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: LATE,
    steps: [
      { task: "read_figures", result: "2025-02", state: "done" },
      {
        task: "propose_answers",
        result: [EMAIL, "2026-11-01"],
        state: "flagged",
      },
      {
        task: "finalize_answers",
        result: [EMAIL, "2026-10-01"],
        state: "done",
      },
    ],
    trail: TRAIL,
  },
  {
    id: `board-report-draft:${id(13)}`,
    kind: "board_report_draft",
    agent: AGENT,
    outcome: "pending",
    trigger: { kind: "closed_month", association: ABBOTT, period: "2025-01" },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: EARLY,
    steps: [
      { task: "read_figures", result: "2025-01", state: "done" },
      { task: "propose_packet", result: null, state: "waiting" },
    ],
    trail: TRAIL,
  },
];

const QUESTIONNAIRE = {
  id: id(21),
  lender_name: "Larkmoor Home Loans",
  received_date: "2025-03-01",
  association: ABBOTT,
  unit: { id: id(3), label: "Unit A" },
};
const ANSWER = {
  question: 1,
  label: "supported" as const,
  answer: "Pets are limited.",
  value: "Two",
};
const QUESTIONNAIRE_OPTIONS: Schemas["QuestionnaireOptionsOut"] = {
  association: ABBOTT,
  closed_months: [
    { label: "2025-02", last_day: "2025-02-28" },
    { label: "2025-01", last_day: "2025-01-31" },
  ],
  units: [{ id: id(3), label: "Unit A" }],
};
// The drafted questionnaire came with a return-by day, which is past on
// the file's fixed day, and with a lender's contact. The contact is made
// up: a name nobody has, an address at example.com, and a phone number of
// the world's kind, whose digits do not have the shape of a stored day.
const RETURN_BY = "2025-03-15";
const CONTACT = {
  name: "Marlow Quince",
  email: "marlow.quince@example.com",
  phone: "555-0147",
};
const DRAFTED: Schemas["QuestionnaireDetailOut"] = {
  ...QUESTIONNAIRE,
  return_by: RETURN_BY,
  contact: CONTACT,
  status: "drafted",
  questions: ["How many pets may a home keep?"],
  answer_sheet: null,
  draft: {
    as_of: { label: "2025-02", last_day: "2025-02-28" },
    disposition: "drafted",
    documents_recorded_since: false,
    drafted_at: EARLY,
    model: "stand-in",
    outcome: "proposed",
    reason: null,
    unusable: [],
    proposal: {
      id: id(22),
      status: "pending",
      answers: [
        {
          ...ANSWER,
          sources: [
            {
              kind: "section",
              document_id: id(31),
              title: "Rules",
              number: "A",
              heading: "Pets",
              replaced: true,
            },
            {
              kind: "figure",
              figure: "reserve_cash",
              text: "Reserve cash",
              value: "Plenty",
              changed: true,
            },
          ],
        },
      ],
    },
  },
};
const FINALIZED: Schemas["QuestionnaireDetailOut"] = {
  ...QUESTIONNAIRE,
  // The finalized one came with neither.
  return_by: null,
  contact: { name: null, email: null, phone: null },
  status: "finalized",
  questions: ["How many pets may a home keep?"],
  draft: null,
  answer_sheet: {
    id: id(23),
    finalized_at: LATE,
    finalized_by: { type: "staff", id: ADMIN.id, label: EMAIL },
    as_of: { label: "2025-01", last_day: "2025-01-31" },
    answers: [
      {
        ...ANSWER,
        sources: [
          {
            kind: "section",
            document_id: id(31),
            title: "Rules",
            number: "A",
            heading: "Pets",
          },
        ],
      },
    ],
    // The preparer's block and the record that the sheet was sent
    // (docs/specs/r1-who-checked-and-what-was-sent.md). The record that
    // stands was recorded at a time early in a UTC day and the earlier
    // one late in one: a page that took either day through a calendar
    // object would move it for one of the two readers. Neither text a
    // person typed holds a digit.
    company_name: "Alder Management",
    deliveries: [
      {
        id: id(24),
        sent_on: "2026-11-30",
        method: "email",
        sent_to: "Larkmoor Home Loans",
        recorded_by: { type: "staff", id: ADMIN.id, label: EMAIL },
        recorded_at: EARLY,
      },
      {
        id: id(25),
        sent_on: "2026-11-28",
        method: "mail",
        sent_to: "The lender's office",
        recorded_by: { type: "staff", id: ADMIN.id, label: EMAIL },
        recorded_at: LATE,
      },
    ],
  },
};
const questionnaires = (status: "drafted" | "finalized") => ({
  items: [
    {
      ...QUESTIONNAIRE,
      return_by: status === "drafted" ? RETURN_BY : null,
      question_count: 1,
      status,
    },
  ],
  next_cursor: null,
});

const BILL: Schemas["BillOut"] = {
  id: id(41),
  // The vendor carries a standing that is not good, so that the row shows
  // its mark.
  vendor: {
    id: id(42),
    name: "Greenway Lawn Care",
    standing: { state: "insurance_expired", soon_days: 30 },
  },
  invoice_number: "LS-A",
  invoice_date: "2025-03-01",
  // Thirty days after the invoice day, which nobody gave: the bill waits
  // past it on the file's fixed day, so the row shows the mark too.
  due_date: "2025-03-31",
  due_stored: false,
  description: "Mowing of the common areas",
  amount_cents: 125000,
  account: { code: "6100", name: "Landscaping" },
  fund: "operating",
  status: "open",
  approval: null,
  payment: null,
};

const VENDOR: Schemas["VendorDetailOut"] = {
  id: id(42),
  name: "Greenway Lawn Care",
  trade: "landscaping",
  email: "billing@example.com",
  phone: null,
  is_active: true,
  totals: {
    bill_count: 3,
    billed_cents: 375000,
    paid_cents: 125000,
    paid_count: 1,
    open_cents: 125000,
    open_count: 1,
    approved_cents: 125000,
    approved_count: 1,
    waiting_cents: 250000,
    waiting_count: 2,
    days_to_pay: 12,
  },
  by_association: [
    {
      association: ABBOTT,
      bill_count: 3,
      billed_cents: 375000,
      paid_cents: 125000,
      waiting_cents: 250000,
      days_to_pay: 12,
    },
  ],
  by_month: [
    { month: "2025-03", billed_cents: 250000, paid_cents: 0 },
    { month: "2025-01", billed_cents: 125000, paid_cents: 125000 },
  ],
  // The vendors' records: a standing, one row of each kind and a year. A
  // text a person could have typed holds no digit.
  standing: {
    state: "insurance_expiring",
    soon_days: 30,
    on: "2026-12-15",
    tax_form_on_file: true,
    insured_through: "2027-01-09",
    licensed_through: "2031-03-01",
    insurance_missing: false,
    insurance_below: false,
  },
  requirement: null,
  tax_forms: [
    {
      id: id(44),
      received_on: "2024-10-11",
      tax_classification: "individual",
      state: "on_file",
    },
  ],
  insurance: [
    {
      id: id(45),
      kind: "general_liability",
      carrier: "Fenwright Surety Mutual",
      policy_number: "DEMO-GL-A",
      begins_on: "2026-01-09",
      expires_on: "2027-01-09",
      each_occurrence_cents: 100000000,
      total_cents: 200000000,
      insured_name: "Greenway Lawn Care",
      also_insured: [],
      name_differs: false,
      state: "expiring",
    },
  ],
  licenses: [
    {
      id: id(46),
      license_number: "DEMO-LIC-A",
      issued_by: "Demo licensing board",
      expires_on: "2031-03-01",
      state: "in_force",
    },
  ],
  by_year: [
    {
      year: 2025,
      threshold: { cents: 60000, read_in: "The instructions of the test" },
      associations: [
        { association: ABBOTT, paid_cents: 125000, reached: true },
      ],
      paid_cents: 125000,
    },
  ],
};
const VENDOR_BILLS: Schemas["VendorBillPage"] = {
  items: [
    {
      id: id(43),
      association: ABBOTT,
      invoice_number: "LS-C",
      invoice_date: "2025-01-01",
      description: "Mowing",
      fund: "operating",
      amount_cents: 125000,
      status: "paid",
      approved_on: "2025-02-01",
      paid_date: "2025-03-01",
    },
  ],
  next_cursor: null,
};

const DESK_PERIOD = {
  label: "2025-01",
  first_day: "2025-01-01",
  last_day: "2025-01-31",
};
const OPERATING = { id: id(2), name: "Operating account" };
const CLOSE_DESK: Schemas["CloseDeskOut"] = {
  association: ABBOTT,
  month: {
    period: DESK_PERIOD,
    readiness: "unplaced_line",
    entries: 3,
    conditions: [
      { code: "not_tied", holds: true, detail: null, bank_account: null },
      {
        code: "not_reconciled",
        holds: false,
        detail: null,
        bank_account: OPERATING,
      },
    ],
    accounts: [
      {
        bank_account: OPERATING,
        statement: {
          opening_balance_cents: 0,
          closing_balance_cents: 100,
          line_count: 2,
        },
        lines: { matched: 0, by_rule: 0, to_record: 1, unplaced: 1 },
        to_record: [
          {
            line_no: 1,
            posted_date: "2025-01-31",
            kind: "fee",
            reference: "",
            description: "Monthly service fee",
            direction: "out",
            amount_cents: 2300,
            matched: false,
          },
        ],
        unplaced: [
          {
            line_no: 2,
            posted_date: "2025-01-01",
            kind: "deposit",
            reference: "DEP-A",
            description: "A deposit no rule places",
            direction: "in",
            amount_cents: 5000,
            matched: false,
          },
        ],
        after: {
          ledger_balance_cents: 100,
          deposits_in_transit_cents: 0,
          outstanding_payments_cents: 0,
          difference_cents: 0,
        },
      },
    ],
  },
  preparations: [
    {
      id: id(51),
      number: 1,
      period: DESK_PERIOD,
      outcome: "prepared",
      reason: null,
      prepared_at: EARLY,
      state: "waiting",
      steps: [
        {
          number: 1,
          command: "close_period",
          proposal_id: id(52),
          status: "pending",
          bank_account: null,
          line: null,
        },
      ],
    },
  ],
};

const ACCOUNT = {
  code: "1000",
  name: "Operating cash",
  type: "asset" as const,
  opening_debit_cents: 100000,
  opening_credit_cents: 0,
  debit_cents: 5000,
  credit_cents: 0,
  closing_debit_cents: 105000,
  closing_credit_cents: 0,
};
const TRIAL_BALANCE: Schemas["TrialBalanceOut"] = {
  association: ABBOTT,
  period: period("2025-02", "28", true),
  closing_debit_cents: 105000,
  closing_credit_cents: 105000,
  funds: [
    {
      code: "operating",
      name: "Operating fund",
      debit_cents: 5000,
      credit_cents: 5000,
      closing_debit_cents: 105000,
      closing_credit_cents: 105000,
      accounts: [
        ACCOUNT,
        {
          ...ACCOUNT,
          code: "3000",
          name: "Operating fund balance",
          type: "equity",
          opening_debit_cents: 0,
          opening_credit_cents: 100000,
          debit_cents: 0,
          credit_cents: 5000,
          closing_debit_cents: 0,
          closing_credit_cents: 105000,
        },
      ],
      groups: [
        {
          type: "asset",
          debit_cents: 5000,
          credit_cents: 0,
          closing_debit_cents: 105000,
          closing_credit_cents: 0,
        },
        {
          type: "equity",
          debit_cents: 0,
          credit_cents: 5000,
          closing_debit_cents: 0,
          closing_credit_cents: 105000,
        },
      ],
    },
  ],
};

// The two money pages (docs/specs/u6-money-pages.md), which joined the
// list below when the two pieces were joined. The reconciliation stands
// since a time early in a UTC day, which is the day before in Los Angeles:
// the Bank page takes that day with `utcDay`, so no reader sees another.
// The statements are the answers the two pages' own tests draw, with the
// units named without a digit.
const MONEY_MONTHS = {
  items: [period("2025-01", "31", true), period("2025-02", "28", true)],
};
const BANK_ACCOUNT: Schemas["BankAccountOut"] = {
  ...OPERATING,
  opened_on: "2025-01-01",
  account: { code: "1000", name: "Operating cash" },
  fund: { code: "operating", name: "Operating fund" },
};
const RECONCILED: Schemas["ReconciliationOut"] = {
  bank_account: OPERATING,
  association: ABBOTT,
  period: period("2025-02", "28", true),
  statement: {
    opening_balance_cents: 100000,
    closing_balance_cents: 116000,
    lines: [
      {
        line_no: 1,
        posted_date: "2025-02-11",
        kind: "deposit",
        direction: "in",
        amount_cents: 30000,
        reference: "DEP-A",
        description: "A deposit of checks",
        matched: true,
      },
      {
        line_no: 2,
        posted_date: "2025-02-24",
        kind: "check",
        direction: "out",
        amount_cents: 12500,
        reference: "CHK-B",
        description: "A check",
        matched: true,
      },
      {
        line_no: 3,
        posted_date: "2025-02-28",
        kind: "fee",
        direction: "out",
        amount_cents: 1500,
        reference: "FEE-C",
        description: "Monthly service fee",
        matched: true,
      },
    ],
  },
  ledger_balance_cents: 129000,
  deposits_in_transit: {
    total_cents: 20000,
    items: [
      {
        entry_date: "2025-02-28",
        memo: "A payment received",
        amount_cents: 20000,
      },
    ],
  },
  outstanding_payments: {
    total_cents: 7000,
    items: [
      {
        entry_date: "2025-02-27",
        memo: "A payment of an invoice",
        amount_cents: 7000,
      },
    ],
  },
  difference_cents: 0,
  reconciliation: {
    reconciled_at: EARLY,
    by: { type: "staff", id: ADMIN.id, email: ADMIN.email },
    current: true,
  },
  // Who checked (docs/specs/r1-who-checked-and-what-was-sent.md): the
  // admin reconciled, and a second person reviewed that, at the same time
  // early in a UTC day: the Bank page takes the review's day with `utcDay`
  // too, so no reader sees another.
  review: {
    reconciliation_id: id(4),
    reconciled_by: { type: "staff", id: ADMIN.id, label: ADMIN.label },
    reviewed_at: EARLY,
    reviewed_by: { type: "staff", id: id(5), label: EMAIL },
    reviewer_payments: 3,
  },
};
const OWNERS_BY_AGE: Schemas["ReceivablesAgingOut"] = (() => {
  const answer = receivables();
  const letters = ["A", "B", "C"];
  return {
    ...answer,
    items: answer.items.map((row, place) => ({
      ...row,
      unit: { ...row.unit, label: `Unit ${letters[place] ?? "Z"}` },
    })),
  };
})();
// The two reports of the Statements page
// (docs/specs/b1-the-boards-monthly-list.md), each with days of its own:
// a check and a transfer in the register, and two lines of cash in the
// ledger. No text a person could have typed holds a digit.
const CHECK_REGISTER: Schemas["CheckRegisterOut"] = {
  association: ABBOTT,
  period: period("2025-02", "28", true),
  complete: true,
  max_lines: 10000,
  accounts: [
    {
      fund: { code: "operating", name: "Operating fund" },
      account: { code: "1000", name: "Operating cash" },
      bank_account: OPERATING,
      count: 2,
      total_cents: 2465474,
      lines: [
        {
          id: id(91),
          entry_date: "2025-02-10",
          kind: "vendor_payment",
          method: "check",
          check_number: 1017,
          reference: null,
          payee: { id: id(92), name: "A vendor" },
          invoice_number: "INV-A",
          description: "A gate, mended",
          memo: "A payment of an invoice",
          amount_cents: 105874,
        },
        {
          id: id(93),
          entry_date: "2025-02-25",
          kind: "interfund_transfer",
          method: null,
          check_number: null,
          reference: null,
          payee: null,
          invoice_number: null,
          description: null,
          memo: "Transfer to reserve",
          amount_cents: 2359600,
        },
      ],
    },
    {
      fund: { code: "reserve", name: "Reserve fund" },
      account: { code: "1500", name: "Reserve cash" },
      bank_account: null,
      count: 0,
      total_cents: 0,
      lines: [],
    },
  ],
};
const GENERAL_LEDGER: Schemas["GeneralLedgerOut"] = {
  association: ABBOTT,
  period: period("2025-02", "28", true),
  complete: true,
  max_lines: 10000,
  funds: [
    {
      code: "operating",
      name: "Operating fund",
      debit_cents: 34700,
      credit_cents: 105874,
      accounts: [
        {
          code: "1000",
          name: "Operating cash",
          type: "asset",
          opening_debit_cents: 100000,
          opening_credit_cents: 0,
          debit_cents: 34700,
          credit_cents: 105874,
          closing_debit_cents: 28826,
          closing_credit_cents: 0,
          lines: [
            {
              id: id(94),
              entry_date: "2025-02-03",
              memo: "A payment received",
              unit_label: null,
              vendor_name: null,
              debit_cents: 34700,
              credit_cents: 0,
              posted_by: "system",
            },
            {
              id: id(95),
              entry_date: "2025-02-10",
              memo: "A payment of an invoice",
              unit_label: null,
              vendor_name: null,
              debit_cents: 0,
              credit_cents: 105874,
              posted_by: EMAIL,
            },
          ],
        },
      ],
    },
  ],
};
const statementsPage = (
  name: string,
  view: string,
  endpoint: string,
  answer: unknown,
  ready: string,
  words: string[],
): Page => ({
  name,
  path: `/associations/${A}/statements?view=${view}`,
  answers: {
    [`GET ${UNDER}/periods`]: MONEY_MONTHS,
    [`GET ${UNDER}/${endpoint}`]: answer,
  },
  ready,
  words: ["January 2025", "February 2025", ...words],
  times: 0,
});

/** Presses a button of `main` by its name. */
async function press(main: HTMLElement, name: string) {
  await userEvent.click(within(main).getByRole("button", { name }));
}

const PAGES: Page[] = [
  {
    name: "Today",
    path: "/today?scope=all",
    answers: {
      "GET /api/work/board": {
        scope: "all",
        unplaced: 0,
        items: [
          {
            association_id: A,
            name: ABBOTT.name,
            mine: true,
            state: "waiting",
            waiting: 3,
            kinds: { bill_to_pay: 3 },
            closed_through: "2025-02",
          },
        ],
        totals: { bill_to_pay: 3 },
      } satisfies Schemas["BoardOut"],
    },
    ready: "Abbott Townhomes",
    words: ["Closed through February 2025"],
    times: 0,
  },
  {
    name: "Work",
    path: "/work?scope=all",
    answers: {
      "GET /api/work/queue": {
        scope: "all",
        association: null,
        kinds: Object.entries(WORK).map(([kind, items]) => ({
          kind: kind as Schemas["WorkKindOut"]["kind"],
          // The sum of what the items stand for: a line of bills is
          // several.
          count: items.reduce((sum, one) => sum + one.count, 0),
          items,
        })),
      } satisfies Schemas["QueueOut"],
    },
    ready: "Operating account",
    // A line of bills has no day: the page writes none for it.
    words: [
      "Mar 1, 2025",
      "Apr 1, 2025",
      "July 2025",
      "Jul 1, 2025",
      "August 2025",
      "Aug 1, 2025",
      "September 2025",
      "Sep 1, 2025",
    ],
    times: 0,
  },
  {
    name: "the Audit log",
    path: "/audit",
    answers: {
      "GET /api/audit": {
        items: [EARLY, LATE].map((occurredAt, place) => ({
          id: id(60 + place),
          occurred_at: occurredAt,
          association_id: null,
          association_name: null,
          actor_type: "staff" as const,
          actor_id: ADMIN.id,
          actor_label: ADMIN.email,
          command_name: "create_vendor",
          payload: {},
          outcome: "executed" as const,
          proposal_id: null,
          error_code: null,
          error_detail: null,
          withheld: false,
          // The first entry names nothing; the second a line of a bank
          // statement, by its account, its amount and its day, with the
          // month of the Bank page it is shown on.
          thing:
            place === 0
              ? null
              : {
                  kind: "bank_line" as const,
                  command_name: null,
                  name: "Operating account",
                  home: null,
                  invoice_number: null,
                  amount_cents: 1250,
                  day: "2025-01-31",
                  period: null,
                  version: null,
                  target: {
                    page: "bank" as const,
                    association_id: A,
                    period: "2025-01",
                    bank_account_id: id(2),
                    packet_id: null,
                    questionnaire_id: null,
                    email_id: null,
                    vendor_id: null,
                    document_id: null,
                    round_id: null,
                    photograph_id: null,
                    violation_id: null,
                    question_id: null,
                    submission_id: null,
                    architectural_request_id: null,
                    reserve_plan_id: null,
                  },
                },
        })),
        next_cursor: null,
      } satisfies { items: Schemas["AuditEntryOut"][]; next_cursor: null },
      // The commands the log holds, for the filter Action.
      "GET /api/audit/commands": { items: COMMAND_NAMES },
      // The actors the log holds, for the filter Actor: here none is sent.
      "GET /api/audit/actors": { items: [] },
    },
    ready: "Company",
    // The day of the line the second entry names, in the column What.
    words: ["Jan 31, 2025"],
    times: 2,
  },
  {
    name: "the list of runs",
    path: "/agents",
    answers: {
      "GET /api/agent-runs": {
        items: RUNS.map((run, place) => ({
          id: run.id,
          kind: run.kind,
          agent: run.agent,
          outcome: run.outcome,
          started_at: run.started_at,
          subject: [
            "An invoice",
            ["Larkmoor Home Loans", ABBOTT.name],
            [ABBOTT.name, "2025-01"],
          ][place] as Schemas["AgentRunOut"]["subject"],
          // The last of the run's steps that holds a result, as the
          // server gives a run of the list its detail.
          detail:
            [...run.steps].reverse().find((step) => step.result !== null) ??
            null,
        })),
        next_cursor: null,
      } satisfies Schemas["AgentRunPage"],
      // Each agent's record, which the list asks after its runs: here with
      // no item, so that the page draws no card.
      "GET /api/agent-records": { items: [] },
    },
    ready: "An invoice",
    words: ["Abbott Townhomes · January 2025"],
    times: 3,
  },
  {
    name: "a run of an invoice's coding",
    path: `/agents/${RUNS[0]?.id}`,
    answers: {
      [`GET /api/agent-runs/${encodeURIComponent(RUNS[0]?.id ?? "")}`]: RUNS[0],
    },
    ready: "Worked out from what the agent recorded.",
    words: [
      "billing@example.com · Mar 1, 2025",
      "LS-A · Feb 1, 2025 · 1,250.00",
      `Approved by ${EMAIL} on Dec 1, 2026`,
    ],
    times: 2,
  },
  {
    name: "a run of a questionnaire's draft",
    path: `/agents/${RUNS[1]?.id}`,
    answers: {
      [`GET /api/agent-runs/${encodeURIComponent(RUNS[1]?.id ?? "")}`]: RUNS[1],
    },
    ready: "Worked out from what the agent recorded.",
    words: [
      "From Larkmoor Home Loans · Mar 1, 2025",
      "February 2025",
      `Rejected by ${EMAIL} on Nov 1, 2026`,
      `Finalized by ${EMAIL} on Oct 1, 2026`,
    ],
    times: 2,
  },
  {
    name: "a run of a drafted report",
    path: `/agents/${RUNS[2]?.id}`,
    answers: {
      [`GET /api/agent-runs/${encodeURIComponent(RUNS[2]?.id ?? "")}`]: RUNS[2],
    },
    ready: "Worked out from what the agent recorded.",
    words: ["Abbott Townhomes · January 2025", "January 2025"],
    times: 2,
  },
  {
    name: "the inbox with an email open",
    path: `/invoices/${id(71)}`,
    answers: {
      "GET /api/invoice-emails": {
        items: [
          {
            id: id(71),
            from_address: "billing@example.com",
            subject: "An invoice",
            received_date: "2025-03-01",
            status: "proposed",
            // What the agent found, as the email's own reading gives it
            // under its proposal.
            association: ABBOTT,
            vendor: { id: id(42), name: "Greenway Lawn Care" },
            amount_cents: 125000,
            to_check: false,
            reason: null,
            possible_duplicates: [],
          },
        ],
        next_cursor: null,
      } satisfies Schemas["InvoiceEmailPage"],
      [`GET /api/invoice-emails/${id(71)}`]: {
        id: id(71),
        from_address: "billing@example.com",
        subject: "An invoice",
        received_date: "2025-03-01",
        status: "proposed",
        body: "Please pay what is owed.",
        bill_key: `invoice-inbox:bill:${id(71)}`,
        handling: null,
        unlinked_bill: null,
        duplicate_details: [],
        to_check: false,
        check_state: null,
        check: null,
        mistake: null,
        can_report_mistake: false,
        books_differ: null,
        coding: {
          coded_at: EARLY,
          model: "stand-in",
          outcome: "proposed",
          reason: null,
          proposal: {
            id: id(72),
            status: "pending",
            association: ABBOTT,
            vendor: { id: id(42), name: "Greenway Lawn Care" },
            account: { code: "6100", name: "Landscaping" },
            fund: { code: "operating", name: "Operating fund" },
            invoice_number: "LS-A",
            invoice_date: "2025-02-01",
            amount_cents: 125000,
            description: "Mowing of the common areas",
            proposed_by: { agent_id: AGENT.id, name: AGENT.name },
          },
        },
      } satisfies Schemas["InvoiceEmailDetailOut"],
    },
    ready: "An invoice",
    // The email is open at its own address: nothing is pressed.
    open: async (main) => {
      await within(main).findByText("Please pay what is owed.");
    },
    words: ["Mar 1, 2025", "Feb 1, 2025"],
    times: 0,
  },
  {
    // An email a person recorded by hand
    // (docs/specs/i2-a-next-step-in-the-inbox.md): its row names a
    // possible duplicate with that email's day, and its pane says who
    // finished it and when, in the reader's zone, with the bill's day.
    name: "the inbox with a finished email open",
    path: `/invoices/${id(73)}?status=all`,
    answers: {
      "GET /api/invoice-emails": {
        items: [
          {
            id: id(73),
            from_address: "billing@example.com",
            subject: "A second invoice",
            received_date: "2025-03-02",
            status: "recorded_by_hand",
            association: ABBOTT,
            vendor: { id: id(42), name: "Greenway Lawn Care" },
            amount_cents: 125000,
            to_check: false,
            reason: null,
            possible_duplicates: [
              {
                id: id(71),
                received_date: "2025-03-01",
                subject: "An invoice",
                status: "proposed",
              },
            ],
          },
        ],
        next_cursor: null,
      } satisfies Schemas["InvoiceEmailPage"],
      [`GET /api/invoice-emails/${id(73)}`]: {
        id: id(73),
        from_address: "billing@example.com",
        subject: "A second invoice",
        received_date: "2025-03-02",
        status: "recorded_by_hand",
        body: "Please pay what is owed, again.",
        coding: null,
        bill_key: `invoice-inbox:bill:${id(73)}`,
        handling: {
          kind: "recorded_by_hand",
          reason: null,
          note: null,
          by: "manager@example.com",
          at: EARLY,
          bill: {
            id: id(74),
            association: ABBOTT,
            vendor: { id: id(42), name: "Greenway Lawn Care" },
            account: { code: "6100", name: "Landscaping" },
            fund: { code: "operating", name: "Operating fund" },
            invoice_number: "LS-B",
            invoice_date: "2025-02-03",
            amount_cents: 125000,
            description: "Mowing of the common areas",
          },
        },
        unlinked_bill: null,
        duplicate_details: [
          {
            email: {
              id: id(71),
              received_date: "2025-03-01",
              subject: "An invoice",
              status: "proposed",
            },
            bill: null,
          },
        ],
        to_check: false,
        check_state: null,
        check: null,
        mistake: null,
        can_report_mistake: false,
        books_differ: null,
      } satisfies Schemas["InvoiceEmailDetailOut"],
    },
    ready: "A second invoice",
    // The email is open at its own address: nothing is pressed.
    open: async (main) => {
      await within(main).findByText("Please pay what is owed, again.");
    },
    words: ["Mar 2, 2025", "received Mar 1, 2025", "Feb 3, 2025"],
    // The time a person finished the email.
    times: 1,
  },
  {
    name: "the questionnaires with a draft open",
    path: `/questionnaires/${QUESTIONNAIRE.id}`,
    answers: {
      "GET /api/lender-questionnaires": questionnaires("drafted"),
      [`GET /api/lender-questionnaires/${QUESTIONNAIRE.id}`]: DRAFTED,
      [`GET ${UNDER}/questionnaire-options`]: QUESTIONNAIRE_OPTIONS,
    },
    ready: "How many pets may a home keep?",
    words: ["Mar 1, 2025", "Figures as of Feb 28, 2025"],
    times: 0,
  },
  {
    name: "the questionnaires with a sheet open",
    path: `/questionnaires/${QUESTIONNAIRE.id}`,
    answers: {
      "GET /api/lender-questionnaires": questionnaires("finalized"),
      [`GET /api/lender-questionnaires/${QUESTIONNAIRE.id}`]: FINALIZED,
      [`GET ${UNDER}/questionnaire-options`]: QUESTIONNAIRE_OPTIONS,
    },
    ready: "How many pets may a home keep?",
    words: [
      "Mar 1, 2025",
      `Finalized Nov 27, 2026 by ${EMAIL}`,
      "Figures as of Jan 31, 2025",
      // The preparer's block: the UTC day of a time that is Nov 28 in
      // Kolkata.
      "Completed on Nov 27, 2026",
      // The record that stands, recorded at a time that is Nov 30 in Los
      // Angeles, and the earlier one, at a time that is Nov 28 in Kolkata.
      "Nov 30, 2026",
      "By email, to Larkmoor Home Loans",
      `Recorded by ${EMAIL} on Dec 1, 2026`,
      `Earlier record: Nov 28, 2026 · By mail, to The lender's office · Recorded by ${EMAIL} on Nov 27, 2026`,
    ],
    times: 0,
  },
  {
    name: "the packets",
    path: `/associations/${A}/board-packets`,
    answers: {
      [`GET ${UNDER}/board-packets`]: {
        association: ABBOTT,
        items: [
          {
            id: id(81),
            version: 1,
            has_note: false,
            made_at: EARLY,
            made_by: { type: "system", id: null, label: null },
            period: {
              label: "2025-02",
              first_day: "2025-02-01",
              last_day: "2025-02-28",
            },
            // Nobody recorded anything of February's packet
            // (docs/specs/r1-who-checked-and-what-was-sent.md).
            deliveries: [],
            ratifications: [],
          },
          {
            id: id(82),
            version: 1,
            has_note: true,
            made_at: LATE,
            made_by: { type: "staff", id: ADMIN.id, label: EMAIL },
            period: {
              label: "2025-01",
              first_day: "2025-01-01",
              last_day: "2025-01-31",
            },
            // January's was recorded as given twice and as ratified once.
            // The record that stands was recorded at a time early in a
            // UTC day and the earlier one late in one, and no text a
            // person typed holds a digit.
            deliveries: [
              {
                id: id(83),
                given_on: "2026-11-30",
                method: "meeting",
                given_to: "The five directors",
                recorded_by: { type: "staff", id: ADMIN.id, label: EMAIL },
                recorded_at: EARLY,
              },
              {
                id: id(84),
                given_on: "2026-11-28",
                method: "email",
                given_to: "The board",
                recorded_by: { type: "staff", id: ADMIN.id, label: EMAIL },
                recorded_at: LATE,
              },
            ],
            ratifications: [
              {
                id: id(85),
                ratified_on: "2026-12-10",
                recorded_by: { type: "staff", id: ADMIN.id, label: EMAIL },
                recorded_at: EARLY,
              },
            ],
          },
        ],
        // A drafted report of January waits for a decision: the page
        // writes its month in a line above the table.
        drafts_to_decide: [
          {
            label: "2025-01",
            first_day: "2025-01-01",
            last_day: "2025-01-31",
          },
        ],
      } satisfies Schemas["BoardPacketList"],
      [`GET ${UNDER}/periods`]: {
        items: [period("2025-01", "31", true), period("2025-02", "28", true)],
      },
      // What the list of what boards commonly review reads
      // (docs/specs/b1-the-boards-monthly-list.md): the bank accounts, and
      // the packet of February, the latest closed month.
      [`GET ${UNDER}/bank-accounts`]: { items: [BANK_ACCOUNT] },
      [`GET /api/board-packets/${id(81)}`]: {
        ...(JSON.parse(sampleText) as Schemas["BoardPacketOut"]),
        id: id(81),
        version: 1,
      },
    },
    // The page is read once the list's table is drawn, so that the list's
    // words are held too.
    ready: "In the packet",
    words: [
      "February 2025",
      "Dec 1, 2026",
      "January 2025",
      "Nov 27, 2026",
      "Latest packet: February 2025, version 1",
      // What was recorded of January's packet: the record that stands,
      // recorded at a time that is Nov 30 in Los Angeles; the earlier one,
      // at a time that is Nov 28 in Kolkata; and the ratification.
      "Nov 30, 2026",
      "At a meeting, to The five directors",
      `Recorded by ${EMAIL} on Dec 1, 2026`,
      `Earlier record: Nov 28, 2026 · By email, to The board · Recorded by ${EMAIL} on Nov 27, 2026`,
      "Dec 10, 2026",
    ],
    times: 0,
  },
  {
    name: "the drafted reports",
    path: `/associations/${A}/board-packets/reports`,
    answers: {
      [`GET ${UNDER}/board-report-drafts`]: {
        association: ABBOTT,
        items: [
          {
            id: id(91),
            period: { label: "2025-01", first_day: "2025-01-01" },
            outcome: "drafted",
            status: "pending",
            proposal_id: id(92),
            disposition: null,
            reason: null,
            note: null,
            packet_made: false,
            figures_changed: false,
            drafted_at: EARLY,
            model: "stand-in",
            prompt_version: "stand-in",
            statements: [
              {
                kind: "cash",
                text: "Cash stands where it stood.",
                figures: [
                  {
                    name: "operating_cash",
                    text: "Operating cash",
                    value: "Plenty",
                  },
                ],
                bills: [],
              },
            ],
          },
        ],
      } satisfies Schemas["BoardReportDraftList"],
    },
    ready: "Cash stands where it stood.",
    words: ["January 2025"],
    times: 0,
  },
  {
    name: "the owners",
    path: `/associations/${A}/owners`,
    answers: {
      [`GET ${UNDER}/owners`]: {
        items: [
          {
            unit: { id: id(3), label: "Unit A" },
            person: { id: id(101), full_name: "Avery Lee", email: null },
            portal: "invited",
            invite: { id: id(102), kind: "new", expires_at: LATE },
            last_invite_id: id(102),
            access_changed_at: null,
          },
          {
            unit: { id: id(4), label: "Unit B" },
            person: { id: id(103), full_name: "Blake Ray", email: null },
            portal: "invited",
            invite: { id: id(104), kind: "reset", expires_at: EARLY },
            last_invite_id: id(104),
            access_changed_at: EARLY,
          },
        ],
        next_cursor: null,
      } satisfies Schemas["OwnerPage"],
    },
    ready: "Avery Lee",
    words: [
      "Invited, link expires Nov 27, 2026",
      "Invited, link expires Dec 1, 2026",
    ],
    times: 0,
  },
  {
    name: "the documents",
    path: `/associations/${A}/documents`,
    answers: {
      [`GET ${UNDER}/document-entry`]: { open: true },
      [`GET ${UNDER}/documents`]: {
        association: ABBOTT,
        items: [
          {
            id: id(31),
            kind: "rules",
            title: "Rules",
            effective_date: "2020-01-01",
            recorded_at: EARLY,
            section_count: 1,
            amends_document_id: null,
            amended_by: [],
          },
        ],
      } satisfies Schemas["DocumentListOut"],
      [`GET /api/documents/${id(31)}`]: {
        id: id(31),
        association_id: A,
        kind: "rules",
        title: "Rules",
        effective_date: "2020-01-01",
        recorded_at: EARLY,
        section_count: 1,
        amends_document_id: null,
        amended_by: [],
        sections: [
          {
            number: "A",
            heading: "Pets",
            body: "A home may keep two pets.",
            replaced_by: null,
          },
        ],
      } satisfies Schemas["DocumentOut"],
    },
    ready: "A home may keep two pets.",
    words: ["Jan 1, 2020"],
    times: 0,
  },
  {
    name: "the vendors",
    path: "/vendors",
    answers: {
      "GET /api/vendors": {
        items: [
          {
            id: id(42),
            name: "Greenway Lawn Care",
            trade: "landscaping",
            is_active: true,
            bill_count: 3,
            billed_cents: 375000,
            paid_cents: 125000,
            waiting_cents: 250000,
            standing: { state: "license_expiring", soon_days: 30 },
          },
        ],
        next_cursor: null,
      } satisfies Schemas["VendorPage"],
      // The card of what insurance is required
      // (docs/specs/v3-insurance-required.md), set at a time that is the day
      // after in Kolkata.
      "GET /api/liability-requirement": {
        requirement: {
          certificate_required: false,
          least_each_cents: null,
          least_total_cents: null,
          set_by: { type: "staff", id: id(47), label: "Dana Whitcombe" },
          set_at: LATE,
        },
        counts: null,
      } satisfies paths["/api/liability-requirement"]["get"]["responses"][200]["content"]["application/json"],
    },
    ready: "Greenway Lawn Care",
    words: ["Set by Dana Whitcombe on Nov 27, 2026."],
    times: 0,
  },
  {
    name: "a vendor's page",
    path: `/vendors/${id(42)}`,
    answers: {
      [`GET /api/vendors/${id(42)}`]: VENDOR,
      // The card "Portal access" asks for itself
      // (docs/specs/m3-5-a-vendors-own-view.md): a vendor that is invited,
      // whose link expires at a time that is the day after in Kolkata.
      [`GET /api/vendors/${id(42)}/portal`]: {
        portal: "invited",
        access_changed_at: null,
        last_invite_id: id(43),
        invite: { id: id(43), kind: "new", expires_at: LATE },
        login_email: null,
      } satisfies Schemas["VendorPortalAccessOut"],
      [`GET /api/vendors/${id(42)}/bills`]: VENDOR_BILLS,
    },
    ready: "LS-C",
    words: [
      // The day the vendor's sign-up link expires, the UTC day of its time.
      "Invited, link expires Nov 27, 2026",
      "March 2025",
      "January 2025",
      "Jan 1, 2025",
      "Feb 1, 2025",
      "Mar 1, 2025",
      // The day the standing is of, which is the answer's own; the day
      // the tax form was received; and the days a certificate and a
      // license end.
      "Standing as of Dec 15, 2026",
      "Oct 11, 2024",
      "On file, received Oct 11, 2024",
      // The first and the last day of the certificate.
      "Jan 9, 2026",
      "Jan 9, 2027",
      "Mar 1, 2031",
    ],
    times: 0,
  },
  {
    name: "the close desk",
    path: `/associations/${A}/close`,
    answers: { [`GET ${UNDER}/close-desk`]: CLOSE_DESK },
    ready: "Monthly service fee",
    words: ["January 2025", "Jan 31, 2025", "Jan 1, 2025"],
    times: 0,
  },
  {
    name: "Bills",
    path: `/associations/${A}/bills`,
    answers: {
      [`GET ${UNDER}/bills`]: { items: [BILL], next_cursor: null },
      [`GET ${UNDER}/bills/summary`]: {
        open: { count: 1, amount_cents: 125000 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 1, amount_cents: 125000 },
        overdue: { count: 1, amount_cents: 125000 },
      } satisfies Schemas["BillSummaryOut"],
    },
    ready: "LS-A",
    // The invoice day and, under it, the due day as the page writes it.
    words: ["Mar 1, 2025", "Mar 31, 2025"],
    times: 0,
  },
  {
    name: "a trial balance",
    path: `/associations/${A}/trial-balance`,
    answers: {
      [`GET ${UNDER}/periods`]: {
        items: [period("2025-01", "31", true), period("2025-02", "28", true)],
      },
      [`GET ${UNDER}/trial-balance`]: TRIAL_BALANCE,
      [`GET ${UNDER}/accounts/1000/entries`]: {
        items: [
          {
            id: id(111),
            entry_date: "2025-02-01",
            memo: "A payment received",
            debit_cents: 5000,
            credit_cents: 0,
            posted_by: "system",
            unit_label: "Unit A",
            vendor_name: null,
          },
        ],
        next_cursor: null,
      } satisfies Schemas["AccountEntryPage"],
    },
    ready: "Operating cash",
    open: async (main) => {
      await press(main, "Operating cash");
      await within(main).findByText(/A payment received/);
    },
    words: ["January 2025", "February 2025", "Feb 1, 2025"],
    times: 0,
  },
  {
    name: "the bank reconciliation",
    path: `/associations/${A}/bank`,
    answers: {
      [`GET ${UNDER}/bank-accounts`]: { items: [BANK_ACCOUNT] },
      [`GET ${UNDER}/periods`]: MONEY_MONTHS,
      [`GET /api/bank-accounts/${OPERATING.id}/reconciliation`]: RECONCILED,
    },
    ready: "Adjusted bank balance",
    words: [
      "January 2025",
      "February 2025",
      "As of February 28, 2025",
      // The UTC day of a time that is Nov 30 in Los Angeles.
      "on Dec 1, 2026",
      // The review's day, the UTC day of that same time, and the month of
      // the reviewer's payments.
      `Reviewed by ${EMAIL} on Dec 1, 2026`,
      "dated in February 2025.",
      "Feb 11, 2025",
      "Feb 24, 2025",
      "Feb 27, 2025",
      "Feb 28, 2025",
    ],
    times: 0,
  },
  statementsPage(
    "the balance sheet",
    "balance-sheet",
    "balance-sheet",
    balanceSheet(),
    "Total assets",
    ["As of February 28, 2025"],
  ),
  statementsPage(
    "the income statement",
    "income-statement",
    "income-statement",
    incomeStatement(),
    "Total revenue",
    [
      "For February 2025 and the fiscal year to date",
      "Fiscal year January 2025 to December 2025",
      "Against the budget adopted on Jan 1, 2025",
    ],
  ),
  statementsPage(
    "owners' balances by age",
    "receivables",
    "receivables-aging",
    OWNERS_BY_AGE,
    "Agrees with the books",
    ["As of February 28, 2025"],
  ),
  statementsPage(
    "vendors' bills by age",
    "payables",
    "payables-aging",
    payables(),
    "Nothing is owed.",
    ["As of February 28, 2025"],
  ),
  // The two reports of docs/specs/b1-the-boards-monthly-list.md, the
  // fifth and the sixth tab of the Statements page.
  statementsPage(
    "the check register",
    "check-register",
    "check-register",
    CHECK_REGISTER,
    "Transfer between funds",
    ["For February 2025", "Feb 10, 2025", "Feb 25, 2025"],
  ),
  statementsPage(
    "the general ledger",
    "general-ledger",
    "general-ledger",
    GENERAL_LEDGER,
    "Opening balance",
    ["For February 2025", "Feb 3, 2025", "Feb 10, 2025"],
  ),
];

// What a stored day, a stored month or a stored time has in it: a year, a
// dash and a month from 01 to 12, where no digit and no dash stands before
// the year, so that an id in an address is none. And what a relative time
// reads like.
const STORED = /(?<![0-9-])[0-9]{4}-(0[1-9]|1[0-2])(?![0-9])/;
const RELATIVE =
  /\b(yesterday|today at|tomorrow|just now|[0-9]+ (seconds?|minutes?|hours?|days?|weeks?|months?|years?) ago)\b/i;

/** A page of the list, drawn and read: the text of `main` without its
 * times of day, and each time's own text and title. */
async function read(page: Page) {
  draw(page.path, page.answers);
  const main = await screen.findByRole("main");
  await within(main).findAllByText(page.ready);
  await page.open?.(main);
  const whole = main.textContent ?? "";
  const times = Array.from(main.querySelectorAll("time")).map((time) => ({
    text: time.textContent ?? "",
    title: time.getAttribute("title"),
    sent: time.getAttribute("datetime"),
  }));
  const rest = textWithout(main, "time");
  cleanup();
  queryClient.clear();
  return { whole, times, rest };
}

// protects=U3-19: on the staff pages of this piece no day, month or time is left as stored, none is written as how long ago it was, and no day moves with the reader's zone: a day the server sent as a day, and a day taken from a time by `utcDay`, read the same to a reader in Los Angeles and to one in Kolkata, and only a time of day is the reader's own;
// fails_when=a page prints a day, a month or a time as stored, writes "N hours ago" or "yesterday", writes a day through a calendar object so that a reader west of UTC sees the day before or one east of it the day after, leaves a day or a month of the answers unwritten, or shows a time of day that is not in a `time` element with its UTC value;
// no_claim=the answers are stubbed, and every text a person could have typed in them holds no digit, so a stored day in a subject or a memo is not tried: such text is shown as it came. A board packet's own page keeps its three days as stored and is not drawn. The Bank page and the four statements of the Statements page (docs/specs/u6-money-pages.md) joined this list when the two pieces were joined; a bank line's reference and description are shown as they came, and here hold no day. Two zones are not every zone.
test.each(PAGES.map((page) => [page.name, page] as const))(
  "%s leaves no day as stored and moves none with the reader's zone",
  async (_, page) => {
    // In the zone of the run, Los Angeles.
    const west = await read(page);
    // And again for a reader in Kolkata.
    zoneForThisTest("Asia/Kolkata");
    const east = await read(page);

    for (const [zone, shown] of [
      ["America/Los_Angeles", west],
      ["Asia/Kolkata", east],
    ] as const) {
      expect(shown.whole.length, zone).toBeGreaterThan(40);
      expect(shown.whole, zone).not.toMatch(STORED);
      expect(shown.whole, zone).not.toMatch(RELATIVE);
      // Each day and month of the answers is there, in words.
      for (const words of page.words) {
        expect(shown.rest, `${zone}: ${words}`).toContain(words);
      }
      expect(shown.times, zone).toHaveLength(page.times);
    }
    // Everything but a time of day reads the same in both zones.
    expect(east.rest).toBe(west.rest);
    // A time of day is the reader's own, and its title is not.
    for (const [place, time] of west.times.entries()) {
      const other = east.times[place];
      expect(time.text).toMatch(/ (AM|PM) P[SD]T$/);
      expect(other?.text).toMatch(/ (AM|PM) GMT\+5:30$/);
      expect(other?.text).not.toBe(time.text);
      expect(time.title).toMatch(
        /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC$/,
      );
      expect(other?.title).toBe(time.title);
      expect(other?.sent).toBe(time.sent);
    }
  },
);

// --- W1-37: what is due, in two zones --------------------------------------

// Work with what is due by a day (docs/specs/w1-when-it-is-due.md): the
// proposal of a questionnaire's draft with that questionnaire's return-by
// day, and a line of bills with the day its first bill is due, each past
// the file's fixed day. It is drawn beside the list above and is no page
// of it.
const WORK_DUE: Page = {
  name: "Work with what is due",
  path: "/work?scope=all",
  answers: {
    "GET /api/work/queue": {
      scope: "all",
      association: null,
      kinds: (Object.keys(WORK) as Schemas["WorkKindOut"]["kind"][]).map(
        (kind) => {
          const items =
            kind === "proposal"
              ? [
                  item({
                    title: "finalize_lender_questionnaire",
                    agent: AGENT.name,
                    due: RETURN_BY,
                    target: target("questionnaire", {
                      questionnaire_id: QUESTIONNAIRE.id,
                    }),
                  }),
                ]
              : kind === "bill_to_pay"
                ? [
                    item({
                      date: null,
                      count: 3,
                      total_cents: 375000,
                      due: "2025-03-04",
                      target: target("bills", {
                        association_id: A,
                        status: "approved",
                      }),
                    }),
                  ]
                : [];
          return {
            kind,
            count: items.reduce((sum, one) => sum + one.count, 0),
            items,
          };
        },
      ),
    } satisfies Schemas["QueueOut"],
  },
  ready: "Abbott Townhomes",
  words: [
    "Mar 1, 2025",
    "Return by Mar 15, 2025",
    "First due Mar 4, 2025",
    "Overdue",
  ],
  times: 0,
};

/** A page of the list above, by its name. */
function pageNamed(name: string): Page {
  const page = PAGES.find((one) => one.name === name);
  if (page === undefined) {
    throw new Error(`no page named ${name}`);
  }
  return page;
}

// protects=W1-37: a due day, a return-by day, the mark of what is overdue and a lender's contact read the same to a reader in Los Angeles and to one in Kolkata, and none is left as stored: each day is the server's, written in words from its text, and the mark is of the reader's own day, which is fixed here for both;
// fails_when=Bills leaves a due day as stored or unwritten, or writes no terms or no mark for a bill that waits past an assumed day; the questionnaires leave a return-by day as stored or unwritten in the list or on the opened one, write no mark for one that is not finished past its day, or do not show the contact's name, address and phone number as they came; Work writes a `due` as stored, without "First due" for a line of bills or "Return by" for a questionnaire's proposal, or with no mark; or any of the three reads otherwise in Kolkata than in Los Angeles;
// no_claim=the answers are stubbed and the reader's day is fixed at 2026-12-15 for both zones: what two zones do to the mark around midnight is `dueDay.test.tsx`'s. Two zones are not every zone.
test.each([
  [
    "Bills",
    pageNamed("Bills"),
    ["Mar 1, 2025", "Mar 31, 2025", "Net 30, the default", "Overdue"],
  ],
  [
    "the questionnaires with a draft open",
    pageNamed("the questionnaires with a draft open"),
    [
      "Mar 1, 2025",
      "Mar 15, 2025",
      "Overdue",
      "Return by",
      "Lender's contact",
      CONTACT.name,
      CONTACT.email,
      CONTACT.phone,
    ],
  ],
  ["Work", WORK_DUE, WORK_DUE.words],
] as const)(
  "%s reads what is due the same in Los Angeles and in Kolkata, with no day as stored",
  async (_, page, said) => {
    const west = await read(page);
    zoneForThisTest("Asia/Kolkata");
    const east = await read(page);
    for (const [zone, shown] of [
      ["America/Los_Angeles", west],
      ["Asia/Kolkata", east],
    ] as const) {
      expect(shown.whole, zone).not.toMatch(STORED);
      expect(shown.whole, zone).not.toMatch(RELATIVE);
      for (const words of said) {
        expect(shown.rest, `${zone}: ${words}`).toContain(words);
      }
      expect(shown.times, zone).toHaveLength(page.times);
    }
    expect(east.rest).toBe(west.rest);
    // The stored forms of the days this piece adds are in neither.
    for (const stored of [RETURN_BY, BILL.due_date, "2025-03-04"]) {
      expect(west.whole, stored).not.toContain(stored);
    }
  },
);

// protects=the list above is the pages the spec names for U3-19, so that a page cannot drop out of it unseen;
// fails_when=a page of the list is taken out, or one is drawn twice under two names;
// no_claim=a page added to the app later is not seen here: whoever adds one adds it to the list.
test("the pages drawn are the ones the spec names", () => {
  expect(PAGES.map((page) => page.name)).toEqual([
    "Today",
    "Work",
    "the Audit log",
    "the list of runs",
    "a run of an invoice's coding",
    "a run of a questionnaire's draft",
    "a run of a drafted report",
    "the inbox with an email open",
    "the inbox with a finished email open",
    "the questionnaires with a draft open",
    "the questionnaires with a sheet open",
    "the packets",
    "the drafted reports",
    "the owners",
    "the documents",
    "the vendors",
    "a vendor's page",
    "the close desk",
    "Bills",
    "a trial balance",
    // The two money pages, since the two pieces were joined.
    "the bank reconciliation",
    "the balance sheet",
    "the income statement",
    "owners' balances by age",
    "vendors' bills by age",
    // The two new tabs of the Statements page.
    "the check register",
    "the general ledger",
  ]);
  // Between them the pages show days, months and times.
  expect(PAGES.flatMap((page) => page.words).length).toBeGreaterThan(40);
  expect(PAGES.reduce((sum, page) => sum + page.times, 0)).toBe(12);
});

// --- Names and records (docs/specs/n1-names-and-records.md, N1-38) ---------

// A made-up name a staff member was given, and the thing of the call that
// gave it: the person by the email address, which names a login, and the
// name that call set. A call that removed the name has none there.
const NAMED = "Dana Whitcombe";
const namedThing = (nameSet: string | null): Schemas["ThingOut"] => ({
  kind: "named",
  command_name: null,
  name: EMAIL,
  name_set: nameSet,
  home: null,
  invoice_number: null,
  amount_cents: null,
  day: null,
  period: null,
  version: null,
  target: null,
});

// protects=N1-38 and look rule 11: the command that gives a staff member a name is named to a person by its two phrases and never by its name as stored: a proposal of it on Work, an entry of it in a run's trail and its entries in the Audit log read "Change a staff member's name" where it was proposed or refused and "Changed a staff member's name" where it was carried out, with the name as stored only under the phrase in the Audit log; and what it names reads as the person's email address and the name the call set, on Work after the phrase and in the Audit log's column What, and as the address alone for a call that removed the name;
// fails_when=Work, a trail or the Audit log prints `set_staff_name` outside `span.command-name`, the command has no phrase and falls to its name, one of its two phrases reads otherwise or both read alike, the name a call set is left out of what the entry names or is written before the address, or an entry that removed a name shows a name;
// no_claim=the answers are stubbed: that the server sends the address as a thing's name and the name the call set as its `name_set` is the server tests'. The first test of this file draws every command of the table, this one among them, with no thing.
test("a proposal, a trail entry and an audit entry of the command that names a person read as its phrases", async () => {
  expect(COMMAND_PHRASES.set_staff_name).toEqual({
    proposed: "Change a staff member's name",
    done: "Changed a staff member's name",
  });

  // Work: a proposal of the command, with what it would name.
  const queue: Schemas["QueueOut"] = {
    scope: "all",
    association: null,
    kinds: [
      {
        kind: "proposal",
        count: 1,
        items: [
          item({
            title: "set_staff_name",
            agent: AGENT.name,
            target: target("audit"),
            thing: namedThing(NAMED),
          }),
        ],
      },
    ],
  };
  draw("/work?scope=all", { "GET /api/work/queue": queue });
  let main = await screen.findByRole("main");
  await within(main).findByText(/Change a staff member's name/);
  expect(
    Array.from(main.querySelectorAll("th.work-what")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual([`Change a staff member's name · ${EMAIL} · ${NAMED}`]);
  expect(main.textContent).not.toContain("set_staff_name");
  expect(main.textContent).not.toContain("_");
  cleanup();
  queryClient.clear();

  // A run's trail: the command proposed, and then carried out by the
  // person who approved it.
  const runId = `invoice-coding:${id(1)}`;
  const run: Schemas["AgentRunDetailOut"] = {
    id: runId,
    kind: "invoice_coding",
    agent: AGENT,
    outcome: "approved",
    trigger: {
      kind: "invoice_email",
      from_address: "billing@example.com",
      subject: "An invoice",
      received_date: "2025-03-01",
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [{ task: "read_email", result: "An invoice", state: "done" }],
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: AGENT.name,
        command_name: "set_staff_name",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:04:11.100000Z",
        actor_label: NAMED,
        command_name: "set_staff_name",
        outcome: "executed",
      },
    ],
  };
  draw(`/agents/${runId}`, {
    [`GET /api/agent-runs/${encodeURIComponent(runId)}`]: run,
  });
  main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");
  expect(
    Array.from(main.querySelectorAll("table.audit tbody tr")).map((row) => [
      row.children[1]?.textContent,
      row.children[2]?.textContent,
    ]),
  ).toEqual([
    [AGENT.name, "Change a staff member's name"],
    [NAMED, "Changed a staff member's name"],
  ]);
  expect(main.querySelector(".command-name")).toBeNull();
  expect(main.textContent).not.toContain("set_staff_name");
  expect(main.textContent).not.toContain("_");
  cleanup();
  queryClient.clear();

  // The Audit log: a call that set a name, one that removed it, and one
  // that was refused as not valid, which names nothing.
  const entry = (
    place: number,
    outcome: Schemas["AuditEntryOut"]["outcome"],
    thing: Schemas["ThingOut"] | null,
  ): Schemas["AuditEntryOut"] => ({
    id: id(2000 + place),
    occurred_at: "2026-12-01T17:03:11.482913Z",
    association_id: null,
    association_name: null,
    actor_type: "staff",
    actor_id: ADMIN.id,
    actor_label: ADMIN.label,
    actor_email: ADMIN.email,
    command_name: "set_staff_name",
    payload: {},
    outcome,
    proposal_id: null,
    error_code: null,
    error_detail: null,
    withheld: false,
    thing,
  });
  draw("/audit", {
    "GET /api/audit": {
      items: [
        entry(0, "executed", namedThing(NAMED)),
        entry(1, "executed", namedThing(null)),
        entry(2, "rejected_invalid", null),
      ],
      next_cursor: null,
    },
    "GET /api/audit/commands": { items: ["set_staff_name"] },
    "GET /api/audit/actors": { items: [] },
  });
  main = await screen.findByRole("main");
  await within(main).findAllByText("Changed a staff member's name");
  expect(
    Array.from(main.querySelectorAll("table.audit tbody tr")).map((row) => [
      row.querySelector("span.command-phrase")?.textContent,
      row.querySelector("span.command-name")?.textContent,
      row.children[3]?.textContent,
    ]),
  ).toEqual([
    ["Changed a staff member's name", "set_staff_name", `${EMAIL} · ${NAMED}`],
    ["Changed a staff member's name", "set_staff_name", EMAIL],
    ["Change a staff member's name", "set_staff_name", ""],
  ]);
  // The filter Action offers the command by its phrase, and outside the
  // three elements under the phrases the page holds no name as stored.
  expect(
    Array.from(
      within(main).getByLabelText("Action").querySelectorAll("option"),
      (option) => option.textContent,
    ),
  ).toEqual(["All", "Change a staff member's name"]);
  expectNoNameAsStored(textWithout(main, "span.command-name"));
  expect(main.textContent).toContain("set_staff_name");
});

// The three pages of the piece that the criterion names: the Staff page,
// with its form open; the Audit log with its five filters set, an actor
// chosen and both days given, and an entry of a named person with the
// address under the name; and the Agents page with its five cards above
// the runs. They stand in a list of their own, read as the pages of the
// list above are read, so that the list the spec of U3-19 names is as it
// was.
const NAMES_PAGES: Page[] = [
  {
    name: "the staff with the form open",
    path: "/staff",
    answers: {
      "GET /api/staff": {
        items: [
          {
            id: id(91),
            email: EMAIL,
            name: NAMED,
            label: NAMED,
            role: "manager",
          },
          {
            id: ADMIN.id,
            email: ADMIN.email,
            name: "Morgan Ellery",
            label: "Morgan Ellery",
            role: "admin",
          },
          {
            id: id(92),
            email: "readonly@alder.example.com",
            name: null,
            label: "readonly@alder.example.com",
            role: "read_only",
          },
        ],
      } satisfies Schemas["StaffListOut"],
    },
    ready: NAMED,
    // The form of the person with no name, behind that row's button.
    open: (main) => press(main, "Set a name"),
    words: [],
    times: 0,
  },
  {
    name: "the Audit log by an actor and by two days",
    path: "/audit",
    answers: {
      "GET /api/audit": {
        items: [EARLY, LATE].map((occurredAt, place) => ({
          id: id(93 + place),
          occurred_at: occurredAt,
          association_id: null,
          association_name: null,
          actor_type: "staff" as const,
          actor_id: id(91),
          // A named person: the name, and the address under it.
          actor_label: NAMED,
          actor_email: EMAIL,
          command_name: place === 0 ? "set_staff_name" : "create_vendor",
          payload: {},
          outcome: "executed" as const,
          proposal_id: null,
          error_code: null,
          error_detail: null,
          withheld: false,
          // The first entry gave a person a name; the second names a line
          // of a bank statement, by its account, its amount and its day.
          thing:
            place === 0
              ? namedThing("Morgan Ellery")
              : {
                  kind: "bank_line" as const,
                  command_name: null,
                  name: "Operating account",
                  home: null,
                  invoice_number: null,
                  amount_cents: 1250,
                  day: "2025-01-31",
                  period: null,
                  version: null,
                  target: null,
                },
        })),
        next_cursor: null,
      } satisfies { items: Schemas["AuditEntryOut"][]; next_cursor: null },
      "GET /api/audit/commands": { items: COMMAND_NAMES },
      "GET /api/audit/actors": {
        items: [
          { type: "staff", id: id(91), label: NAMED },
          { type: "agent", id: AGENT.id, label: AGENT.name },
          { type: "system", id: null, label: "system" },
        ],
      } satisfies Schemas["AuditActorsOut"],
    },
    ready: "Company",
    // An actor is chosen and both days are given: the list is asked again
    // under them, and the same two entries are drawn.
    open: async (main) => {
      const actor = within(main).getByLabelText<HTMLSelectElement>("Actor");
      const from = within(main).getByLabelText<HTMLInputElement>("From");
      const to = within(main).getByLabelText<HTMLInputElement>("To");
      await userEvent.selectOptions(actor, NAMED);
      await userEvent.type(from, "2026-11-27");
      await userEvent.type(to, "2026-12-01");
      await within(main).findAllByText("Company");
      // The three fields hold what was chosen and typed.
      expect(actor.selectedOptions[0]?.textContent).toBe(NAMED);
      expect(from.value).toBe("2026-11-27");
      expect(to.value).toBe("2026-12-01");
    },
    // The day of the line the second entry names, in the column What.
    words: ["Jan 31, 2025"],
    times: 2,
  },
  {
    name: "the list of runs under the agents' cards",
    path: "/agents",
    answers: {
      // The runs of the list above, as that page is answered them.
      "GET /api/agent-runs": PAGES.find(
        (page) => page.name === "the list of runs",
      )?.answers["GET /api/agent-runs"],
      "GET /api/agent-records": {
        items: [
          {
            kind: "invoice_coding",
            name: "Invoice agent",
            waiting: 0,
            as_proposed: 1,
            changed: null,
            rejected: 0,
            needs_person: 2,
            then_by_hand: 1,
            then_set_aside: 1,
            read: null,
            nothing_found: null,
            closings_waiting: null,
            closings_as_proposed: null,
            closings_rejected: null,
            posted_alone: null,
            person_asked: null,
          },
          {
            kind: "questionnaire_draft",
            name: "Lender questionnaire agent",
            waiting: 0,
            as_proposed: 0,
            changed: 1,
            rejected: 0,
            needs_person: 0,
            then_by_hand: null,
            then_set_aside: null,
            read: null,
            nothing_found: null,
            closings_waiting: null,
            closings_as_proposed: null,
            closings_rejected: null,
            posted_alone: null,
            person_asked: null,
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
            read: null,
            nothing_found: null,
            closings_waiting: null,
            closings_as_proposed: null,
            closings_rejected: null,
            posted_alone: null,
            person_asked: null,
          },
          {
            kind: "close_preparation",
            name: "Close agent",
            waiting: 0,
            as_proposed: 7,
            changed: null,
            rejected: 0,
            needs_person: 0,
            then_by_hand: null,
            then_set_aside: null,
            read: null,
            nothing_found: null,
            closings_waiting: null,
            closings_as_proposed: null,
            closings_rejected: null,
            posted_alone: null,
            person_asked: null,
          },
          // The Inspection agent's
          // (docs/specs/m4-7-2-photograph-reading.md): its card writes no
          // day and no time, and reads the same in every zone.
          {
            kind: "photograph_reading",
            name: "Inspection agent",
            waiting: 1,
            as_proposed: 0,
            changed: null,
            rejected: 0,
            needs_person: 1,
            then_by_hand: null,
            then_set_aside: null,
            read: 3,
            nothing_found: 1,
            closings_waiting: 1,
            closings_as_proposed: 0,
            closings_rejected: 0,
            posted_alone: null,
            person_asked: null,
          },
        ],
      } satisfies Schemas["AgentRecordsOut"],
    },
    ready: "An invoice",
    // The cards are there once the records have come.
    open: async (main) => {
      await within(main).findByText("Close agent");
    },
    words: ["Abbott Townhomes · January 2025"],
    times: 3,
  },
];

// What each of the three pages must hold of the piece when it is read, so
// that a page that drew nothing of it would not pass by saying nothing.
const NAMES_TEXTS: Record<string, string[]> = {
  "the staff with the form open": [
    NAMED,
    "No name set",
    "Read only",
    "Name for readonly@alder.example.com",
    "Save the name",
  ],
  "the Audit log by an actor and by two days": [
    "An entry is never changed or deleted.",
    "From and To are days in UTC.",
    `${NAMED} ${EMAIL}`,
    `${EMAIL} · Morgan Ellery`,
    "Download CSV",
  ],
  "the list of runs under the agents' cards": [
    "What became of each agent's proposals",
    "Carried out as proposed",
    "Stopped: a person was needed",
    "Runs",
  ],
};

// protects=N1-38 and U3-19 for the pages of this piece: the Staff page with its form open, the Audit log with its five filters set by an actor and by two days, and the Agents page with its five cards read the same to a reader in Los Angeles and to one in Kolkata, but for a time of day: no day, month or time is left as stored, none is written as how long ago it was, a day of a filter is no text of the page, and the words of a name, a role, a count and the two lines of the log do not move with the reader's zone;
// fails_when=one of the three pages prints a day, a month or a time as stored, as the day a filter holds or the time of an entry, writes how long ago a thing was, writes a day through a calendar object so that it moves with the zone, reads otherwise in one zone than in the other outside a `time` element, shows a time of day that is not in a `time` element with its UTC value, or draws nothing of what the piece gave it;
// no_claim=the answers are stubbed, and the list's reading is answered the same entries whatever the filters ask: that the filters select is the server tests', and that they are sent is the page test's. A field of a day holds its day as a value and not as text, so the page's text holds none; how a browser shows that field to a reader is the browser's own. Two zones are not every zone.
test.each(NAMES_PAGES.map((page) => [page.name, page] as const))(
  "%s reads the same in two zones, but for a time of day",
  async (name, page) => {
    // In the zone of the run, Los Angeles.
    const west = await read(page);
    // And again for a reader in Kolkata.
    zoneForThisTest("Asia/Kolkata");
    const east = await read(page);

    for (const [zone, shown] of [
      ["America/Los_Angeles", west],
      ["Asia/Kolkata", east],
    ] as const) {
      expect(shown.whole.length, zone).toBeGreaterThan(40);
      expect(shown.whole, zone).not.toMatch(STORED);
      expect(shown.whole, zone).not.toMatch(RELATIVE);
      for (const words of [...page.words, ...(NAMES_TEXTS[name] ?? [])]) {
        expect(shown.rest, `${zone}: ${words}`).toContain(words);
      }
      expect(shown.times, zone).toHaveLength(page.times);
    }
    // Everything but a time of day reads the same in both zones.
    expect(east.rest).toBe(west.rest);
    // A time of day is the reader's own, and its title is not.
    for (const [place, time] of west.times.entries()) {
      const other = east.times[place];
      expect(time.text).toMatch(/ (AM|PM) P[SD]T$/);
      expect(other?.text).toMatch(/ (AM|PM) GMT\+5:30$/);
      expect(other?.text).not.toBe(time.text);
      expect(time.title).toMatch(
        /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC$/,
      );
      expect(other?.title).toBe(time.title);
      expect(other?.sent).toBe(time.sent);
    }
    // Each of the three pages has what the piece gave it written out.
    expect(Object.keys(NAMES_TEXTS)).toEqual(
      NAMES_PAGES.map((one) => one.name),
    );
  },
);
