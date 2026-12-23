// The Owner reply agent on the Agents page
// (docs/specs/m4-2-2-owner-reply-agent.md, "The Agents page", criterion 17,
// its page part): a run of the kind `owner_reply_draft` in the list and on
// its own page, and the agent's card, the sixth of six. What the answers of
// GET /api/agent-runs, GET /api/agent-runs/{id} and GET /api/agent-records
// hold is written out here, as `server/agents/api.py` sends it, and the
// page's words are held to text written out.
import { cleanup, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { AGENT_RECORD, OWNER_EMAIL, pillClass, runState } from "../states";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { RECORD_WORDS, TASKS } from "./AgentRuns";
import { DISPOSITION } from "./owner-emails/words";
import { addressOf } from "./Work";

type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type AgentRecord = components["schemas"]["AgentRecordOut"];

const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};
const RECORDS_ROUTE = "GET /api/agent-records";
const noRecords = () => json(200, { items: [] });

const REPLY_AGENT = {
  id: "01960000-0000-7000-8000-0000000000e6",
  name: "Owner reply agent",
};
const TAYLOR = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Taylor Homeowners Association",
};
const EMAIL_ID = "01960000-0000-7000-8000-0000000000c7";
const RUN_ID = "owner-reply-draft:01960000-0000-7000-8000-0000000000f7";
// The email on its own page, written out.
const EMAIL_ADDRESS = `/owner-emails/${EMAIL_ID}`;
const SUBJECT = "Who repairs my roof";

/** A run's id, numbered so that each is another's. */
function runId(number: number): string {
  return `owner-reply-draft:01960000-0000-7000-8000-00000000${String(number).padStart(4, "0")}`;
}

/** The address of one run as the page asks for it: the id as one part of
 * the path. */
function runPath(id: string): string {
  return `/api/agent-runs/${encodeURIComponent(id)}`;
}

function listed(fields: Partial<RunItem> & Pick<RunItem, "id">): RunItem {
  return {
    kind: "owner_reply_draft",
    agent: REPLY_AGENT,
    subject: [SUBJECT, "2025-03-05"],
    outcome: "drafted",
    started_at: "2026-12-01T17:03:11.482913Z",
    detail: null,
    ...fields,
  };
}

// The two commands of a run whose proposal waits: the agent's call, which
// is a proposal, and the system's record of the draft.
const PROPOSED_TRAIL: Run["trail"] = [
  {
    occurred_at: "2026-12-01T17:03:11.100000Z",
    actor_label: "Owner reply agent",
    command_name: "finalize_owner_reply",
    outcome: "proposed",
  },
  {
    occurred_at: "2026-12-01T17:03:11.200000Z",
    actor_label: "system",
    command_name: "log_owner_reply_draft",
    outcome: "executed",
  },
];

/** A drafted reply whose proposal waits: sixty-four sections and the six
 * figures of home 0042 were sent, two answers were drafted, one part was
 * left out and one point left open, unless `fields` say otherwise. */
function replyRun(fields: Partial<Run> = {}): Run {
  return {
    id: RUN_ID,
    kind: "owner_reply_draft",
    agent: REPLY_AGENT,
    outcome: "drafted",
    trigger: {
      kind: "owner_email",
      email_id: EMAIL_ID,
      subject: SUBJECT,
      received_date: "2025-03-05",
      association: TAYLOR,
    },
    model: "stand-in",
    prompt_version: "stand-in",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps: [
      {
        task: "read_documents",
        result: [64, "Taylor Homeowners Association"],
        state: "done",
      },
      { task: "read_account", result: "0042", state: "done" },
      { task: "draft_reply", result: [2, 1, 1], state: "flagged" },
      { task: "propose_reply", result: null, state: "waiting" },
    ],
    trail: PROPOSED_TRAIL,
    ...fields,
  };
}

/** Each row of a table's body, as the text of its cells. */
function rowsOf(table: Element | null): (string | null)[][] {
  return Array.from(table?.querySelectorAll("tbody tr") ?? []).map((row) =>
    Array.from(row.children).map((cell) => cell.textContent),
  );
}

/** The steps a run's page shows: the state's word, the task and the
 * result, the row's class and the sign's. */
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

/** Start again: nothing drawn, and nothing kept of an earlier answer. */
async function startAgain(): Promise<void> {
  cleanup();
  (await import("../api/client")).queryClient.clear();
}

// A run for each thing a drafted reply can come to, with the words and the
// pill the one table of an owner's email's states gives that status,
// written out here, the step the list is sent as its detail, and that step
// as the page words it. The second and the third both need a person: a
// draft that could not be made, and one whose proposal a person rejected.
const REPLIES_LISTED: [
  RunItem["outcome"],
  string,
  string,
  RunItem["detail"],
  string,
][] = [
  [
    "drafted",
    "To decide",
    "pill amber",
    { task: "draft_reply", result: [2, 1, 1], state: "flagged" },
    "2 answers drafted · 1 answer not usable · 1 point left open",
  ],
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    { task: "draft_reply", result: "nothing_to_cite", state: "flagged" },
    "The reply held no answer.",
  ],
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    {
      task: "propose_reply",
      result: ["Dana Whitcombe", "2026-12-03"],
      state: "flagged",
    },
    "Rejected by Dana Whitcombe on Dec 3, 2026",
  ],
  [
    "replied",
    "Replied",
    "pill green",
    {
      task: "finalize_reply",
      result: ["replied", "Dana Whitcombe", "2026-12-02"],
      state: "done",
    },
    "Replied by Dana Whitcombe on Dec 2, 2026",
  ],
  [
    "set_aside",
    "Set aside",
    "pill grey",
    {
      task: "finalize_reply",
      result: ["set_aside", "Dana Whitcombe", "2026-12-04"],
      state: "done",
    },
    "Set aside by Dana Whitcombe on Dec 4, 2026",
  ],
];

// protects=criterion 17 of docs/specs/m4-2-2-owner-reply-agent.md, its page part, and look rule 5: a run of the kind `owner_reply_draft` is listed with the Owner reply agent's name, its email's subject and received day in words as the link to the run, "(no subject)" for an email with none, its email's status as its outcome, in the words and the pill the one table of an owner's email's states gives that status, and under Detail what the run's own page writes for the step it is sent;
// fails_when=a drafted reply's run is listed with no agent, with its received day as stored, with an empty subject shown empty, with its two values joined otherwise, with a link that leads elsewhere than its run, with other words or another pill than the table gives one of the four statuses, as when the page or the table of runs keeps words of its own for a drafted reply's outcome, or with a detail that words the three counts, the disposition, the decision or what the person did otherwise;
// no_claim=the answer is stubbed: one run for each thing a drafted reply can come to, and one whose email has no subject; that a run's outcome is its email's status by the one rule is the server tests'. The colours of the classes are the style sheet's.
test("a drafted reply's run is listed with its email as its subject and its email's status as its outcome", async () => {
  const items = [
    ...REPLIES_LISTED.map(([outcome, , , detail], index) =>
      listed({ id: runId(index + 1), outcome, detail }),
    ),
    // An email with no subject is sent with an empty one.
    listed({ id: runId(9), subject: ["", "2025-03-06"] }),
  ];
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items, next_cursor: null }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  await within(main).findAllByText("Who repairs my roof · Mar 5, 2025");

  const table = main.querySelector("table.runs");
  expect(rowsOf(table)).toEqual([
    [
      "Owner reply agent",
      "Who repairs my roof · Mar 5, 2025",
      "To decide",
      "2 answers drafted · 1 answer not usable · 1 point left open",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Owner reply agent",
      "Who repairs my roof · Mar 5, 2025",
      "Needs a person",
      "The reply held no answer.",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Owner reply agent",
      "Who repairs my roof · Mar 5, 2025",
      "Needs a person",
      "Rejected by Dana Whitcombe on Dec 3, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Owner reply agent",
      "Who repairs my roof · Mar 5, 2025",
      "Replied",
      "Replied by Dana Whitcombe on Dec 2, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Owner reply agent",
      "Who repairs my roof · Mar 5, 2025",
      "Set aside",
      "Set aside by Dana Whitcombe on Dec 4, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
    [
      "Owner reply agent",
      "(no subject) · Mar 6, 2025",
      "To decide",
      "",
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
  expect(
    rowsOf(table)
      .slice(0, 5)
      .map((row) => row[3]),
  ).toEqual(REPLIES_LISTED.map(([, , , , words]) => words));
  // The subject is the link to the run, and the only link of its row.
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Track record", "/agents/record"],
    ...REPLIES_LISTED.map((_, index) => [
      "Who repairs my roof · Mar 5, 2025",
      `/agents/${runId(index + 1)}`,
    ]),
    ["(no subject) · Mar 6, 2025", `/agents/${runId(9)}`],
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
  expect(pills.slice(0, 5)).toEqual(
    REPLIES_LISTED.map(([, words, pill]) => [words, pill]),
  );
  // One place: they are those the table of an owner's email's states
  // gives, which the owners' emails' own page shows too, and the very
  // states of that table.
  for (const [index, [outcome]] of REPLIES_LISTED.entries()) {
    const state = OWNER_EMAIL[outcome as keyof typeof OWNER_EMAIL];
    expect(pills[index]).toEqual([state.text, pillClass(state)]);
    expect(runState("owner_reply_draft", outcome)).toBe(state);
  }
  // The detail is plain text, with no element of its own.
  for (const cell of main.querySelectorAll("table.runs td:nth-child(4)")) {
    expect(cell.children).toHaveLength(0);
  }
});

// protects=criterion 17, its page part, and work rule 5: the run of a drafted reply says who ran, that an owner's email was added, of which association and when, the email's subject as a link to the email on its own page, its email's status as its outcome, and as its steps what the draft's row and its proposal show: how many sections of which association were sent, that the six figures of a home were sent, how many answers were drafted, how many were not usable and how many points were left open, and that the proposal waits, and its trail;
// fails_when=the agent's name, a line of the box, the outcome's pill, a task's or a result's words, a state's word or a row of the trail is missing, reworded or out of order; the three counts are worded in another order; the link is missing, is named otherwise, or leads elsewhere than the address Work gives a proposal on that email; the sender's line or anything of the email's text is drawn; or the page offers anything else to press;
// no_claim=the answer is stubbed: a draft with a home, a part left out and a point left open, whose proposal waits. That the address opens the email is the owners' emails' own tests' and the browser file's.
test("a drafted reply's run shows its email as a link, its steps and its trail", async () => {
  const main = await drawRun(replyRun());

  expect(main.textContent).toBe(
    [
      "Agents",
      "Owner reply agent",
      "An owner's email was added",
      "Taylor Homeowners Association · Mar 5, 2025",
      "Who repairs my roof",
      "To decide",
      "TaskResult",
      "Done Read the documents",
      "64 sections · Taylor Homeowners Association",
      "Done Read the home's account",
      "The six figures of home 0042",
      "Needs a person Draft the reply",
      "2 answers drafted · 1 answer not usable · 1 point left open",
      "To decide Propose the reply",
      "To decide",
      "Worked out from what the agent recorded.",
      "Trail",
      "WhenWhoActionOutcome",
      "Dec 1, 2026, 9:03:11 AM PST",
      "Owner reply agent",
      "Finalize a reply to an owner",
      "Proposed",
      "Dec 1, 2026, 9:03:11 AM PST",
      "system",
      "Recorded a drafted reply to an owner",
      "Done",
    ].join(""),
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Owner reply agent" }),
  ).toBeTruthy();
  expect(boxOf(main)).toEqual({
    lines: [
      "An owner's email was added",
      "Taylor Homeowners Association · Mar 5, 2025",
      "Who repairs my roof",
    ],
    outcome: ["P", "To decide", "pill amber"],
  });
  expect(boxOf(main).outcome).toEqual([
    "P",
    OWNER_EMAIL.drafted.text,
    pillClass(OWNER_EMAIL.drafted),
  ]);
  expect(shownSteps(main)).toEqual([
    [
      "Done",
      "Done Read the documents",
      "64 sections · Taylor Homeowners Association",
      "step done",
      "step-sign done",
    ],
    [
      "Done",
      "Done Read the home's account",
      "The six figures of home 0042",
      "step done",
      "step-sign done",
    ],
    [
      "Needs a person",
      "Needs a person Draft the reply",
      "2 answers drafted · 1 answer not usable · 1 point left open",
      "step flagged",
      "step-sign flagged",
    ],
    [
      "To decide",
      "To decide Propose the reply",
      "To decide",
      "step waiting",
      "step-sign waiting",
    ],
  ]);

  // The email is the one link of the page, named by its subject, in the
  // box's last line, and leads to the email on its own page: the address
  // Work gives the proposal of a drafted reply.
  const links = within(main).getAllByRole("link");
  expect(
    links.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Who repairs my roof", EMAIL_ADDRESS]]);
  expect(within(main).getByRole("link", { name: "Who repairs my roof" })).toBe(
    links[0],
  );
  expect(links[0]?.parentElement?.className).toBe("run-trigger-subject");
  expect(links[0]?.parentElement?.children).toHaveLength(1);
  expect(EMAIL_ADDRESS).toBe(
    addressOf({
      page: "owner_email",
      association_id: null,
      round_id: null,
      photograph_id: null,
      violation_id: null,
      question_id: null,
      submission_id: null,
      architectural_request_id: null,
      status: null,
      period: null,
      email_id: EMAIL_ID,
      bank_account_id: null,
      questionnaire_id: null,
    }),
  );
  expect(within(main).queryAllByRole("button")).toEqual([]);
});

// What a person's two commands add to a trail, for a draft finalized as
// drafted.
const APPROVED_TRAIL: Run["trail"] = [
  ...PROPOSED_TRAIL,
  {
    occurred_at: "2026-12-02T09:15:00.000000Z",
    actor_label: "Dana Whitcombe",
    command_name: "finalize_owner_reply",
    outcome: "executed",
  },
  {
    occurred_at: "2026-12-02T09:15:00.000000Z",
    actor_label: "Dana Whitcombe",
    command_name: "approve_proposal",
    outcome: "executed",
  },
];

// protects=criterion 17, its page part, work rule 5 and look rule 5: the steps of a drafted reply's run read as the record shows for each thing a draft can come to: one finalized as drafted reads Approved on its proposal and "Replied by" the person on the day; one finalized with changes and one set aside read Rejected on the quiet ground, since `propose_reply` proposes, and then what the person did, "Replied by" or "Set aside by", in the words the table of an owner's email's states gives that status; one whose proposal a person rejected ends there and needs a person; a draft with no home says that no figures were sent; and a count of one reads in the singular and a zero in the plural;
// fails_when=an approved proposal reads otherwise than "Approved by" who "on" the day, a rejected one reads "Needs a person" or keeps the class of a flagged step, as when `propose_reply` is said not to propose, the last step's first words are not those of `OWNER_EMAIL`, a set-aside email reads as replied, the day is shown as stored, a home's label is shown where none was sent or the sentence of no figures is missing, "1 section", "1 answer drafted" or "1 point left open" is written in the plural or a zero in the singular, or the outcome's pill is another than the email's status's;
// no_claim=the answers are stubbed, one for each row; that the server sends these steps for these rows is the server tests'.
test.each<[string, Partial<Run>, (string | null)[][], string, string]>([
  [
    "finalized as drafted, with sections alone",
    {
      outcome: "replied",
      steps: [
        {
          task: "read_documents",
          result: [1, "Taylor Homeowners Association"],
          state: "done",
        },
        { task: "read_account", result: null, state: "done" },
        { task: "draft_reply", result: [1, 0, 0], state: "done" },
        {
          task: "propose_reply",
          result: ["Dana Whitcombe", "2026-12-02"],
          state: "done",
        },
        {
          task: "finalize_reply",
          result: ["replied", "Dana Whitcombe", "2026-12-02"],
          state: "done",
        },
      ],
      trail: APPROVED_TRAIL,
    },
    [
      [
        "Done",
        "Done Read the documents",
        "1 section · Taylor Homeowners Association",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Read the home's account",
        "No figures were sent",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Draft the reply",
        "1 answer drafted · 0 answers not usable · 0 points left open",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Propose the reply",
        "Approved by Dana Whitcombe on Dec 2, 2026",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Finish the email",
        "Replied by Dana Whitcombe on Dec 2, 2026",
        "step done",
        "step-sign done",
      ],
    ],
    "Replied",
    "pill green",
  ],
  [
    "finalized with changes",
    {
      outcome: "replied",
      steps: [
        {
          task: "read_documents",
          result: [64, "Taylor Homeowners Association"],
          state: "done",
        },
        { task: "read_account", result: "0042", state: "done" },
        { task: "draft_reply", result: [3, 2, 0], state: "flagged" },
        {
          task: "propose_reply",
          result: ["Dana Whitcombe", "2026-12-03"],
          state: "flagged",
        },
        {
          task: "finalize_reply",
          result: ["replied", "Dana Whitcombe", "2026-12-03"],
          state: "done",
        },
      ],
    },
    [
      [
        "Needs a person",
        "Needs a person Draft the reply",
        "3 answers drafted · 2 answers not usable · 0 points left open",
        "step flagged",
        "step-sign flagged",
      ],
      [
        "Rejected",
        "Rejected Propose the reply",
        "Rejected by Dana Whitcombe on Dec 3, 2026",
        "step rejected",
        "step-sign rejected",
      ],
      [
        "Done",
        "Done Finish the email",
        "Replied by Dana Whitcombe on Dec 3, 2026",
        "step done",
        "step-sign done",
      ],
    ],
    "Replied",
    "pill green",
  ],
  [
    "set aside",
    {
      outcome: "set_aside",
      steps: [
        {
          task: "read_documents",
          result: [64, "Taylor Homeowners Association"],
          state: "done",
        },
        { task: "read_account", result: "0042", state: "done" },
        { task: "draft_reply", result: [1, 0, 2], state: "done" },
        {
          task: "propose_reply",
          result: ["Omar Castellan", "2026-12-04"],
          state: "flagged",
        },
        {
          task: "finalize_reply",
          result: ["set_aside", "Omar Castellan", "2026-12-04"],
          state: "done",
        },
      ],
    },
    [
      [
        "Done",
        "Done Draft the reply",
        "1 answer drafted · 0 answers not usable · 2 points left open",
        "step done",
        "step-sign done",
      ],
      [
        "Rejected",
        "Rejected Propose the reply",
        "Rejected by Omar Castellan on Dec 4, 2026",
        "step rejected",
        "step-sign rejected",
      ],
      [
        "Done",
        "Done Finish the email",
        "Set aside by Omar Castellan on Dec 4, 2026",
        "step done",
        "step-sign done",
      ],
    ],
    "Set aside",
    "pill grey",
  ],
  [
    "a proposal a person rejected, with nothing done since",
    {
      outcome: "needs_person",
      steps: [
        {
          task: "read_documents",
          result: [64, "Taylor Homeowners Association"],
          state: "done",
        },
        { task: "read_account", result: "0042", state: "done" },
        { task: "draft_reply", result: [2, 0, 1], state: "done" },
        {
          task: "propose_reply",
          result: ["Dana Whitcombe", "2026-12-03"],
          state: "flagged",
        },
      ],
    },
    [
      [
        "Done",
        "Done Draft the reply",
        "2 answers drafted · 0 answers not usable · 1 point left open",
        "step done",
        "step-sign done",
      ],
      [
        "Rejected",
        "Rejected Propose the reply",
        "Rejected by Dana Whitcombe on Dec 3, 2026",
        "step rejected",
        "step-sign rejected",
      ],
    ],
    "Needs a person",
    "pill amber",
  ],
])(
  "a drafted reply that was %s is shown with what the record holds",
  async (_, fields, last, words, pill) => {
    const main = await drawRun(replyRun(fields));
    const steps = shownSteps(main);
    expect(steps.slice(-last.length)).toEqual(last);
    expect(steps).toHaveLength(fields.steps?.length ?? 0);
    expect(boxOf(main).outcome).toEqual(["P", words, pill]);
    const state = OWNER_EMAIL[fields.outcome as keyof typeof OWNER_EMAIL];
    expect([words, pill]).toEqual([state.text, pillClass(state)]);
    // The words of the last step that says what a person did are the
    // table's own, with who and the day after them.
    const finished = (fields.steps ?? []).find(
      (step) => step.task === "finalize_reply",
    );
    if (finished !== undefined && Array.isArray(finished.result)) {
      const [how, by] = finished.result as [keyof typeof OWNER_EMAIL, string];
      expect(steps.at(-1)?.[2]).toMatch(
        new RegExp(`^${OWNER_EMAIL[how].text} by ${by} on Dec [234], 2026$`),
      );
    }
  },
);

// The nine ways a draft ends that need a person, each with the sentence
// the owners' emails' own table has for it, written out here.
const NEEDS_PERSON: [string, string][] = [
  ["nothing_to_cite", "The reply held no answer."],
  ["nothing_usable", "No answer of the reply could be used."],
  ["invalid_answer", "The reply held more than a draft may."],
  ["refused", "The model declined to answer."],
  ["truncated", "The reply was cut short."],
  ["unparsed", "The reply could not be read."],
  ["too_large", "The request was too large to send."],
  ["tag_in_text", "The email holds a line that is never sent."],
  ["blocked", "The proposal was not taken."],
];

// protects=criterion 17, its page part, and work rule 4: a drafted reply that needs a person has no draft to count: its step `draft_reply` holds how the draft ended, by its name, and the page words it by the one table of the owners' emails' page, on the step that needs a person, for each of the nine ways; a name the table does not hold is shown as it came, as text; and a draft that was not sent reads that no section and no figure was;
// fails_when=a way a draft ended is shown by its stored name, by another way's sentence or by the sentence of a draft that waits, the step is drawn as done or as rejected, a name the page does not know breaks the page or is drawn empty, "0 sections" is written in the singular, or the outcome is not the pill of an email that needs a person;
// no_claim=the answers are stubbed, one for each way. The stored reason, which is code's own sentence, is the email's page's to show and is not sent for a run.
test("a drafted reply that needs a person says how its draft ended, in the owners' emails' own words", async () => {
  expect(NEEDS_PERSON.map(([name]) => name)).toEqual(
    Object.keys(DISPOSITION).filter((name) => name !== "drafted"),
  );
  for (const [name, sentence] of [
    ...NEEDS_PERSON,
    // A way the page does not know, as it came.
    ["later_way", "later_way"],
  ]) {
    const main = await drawRun(
      replyRun({
        outcome: "needs_person",
        steps: [
          {
            task: "read_documents",
            result: [0, "Taylor Homeowners Association"],
            state: "done",
          },
          { task: "read_account", result: null, state: "done" },
          { task: "draft_reply", result: name as string, state: "flagged" },
        ],
        trail: PROPOSED_TRAIL.slice(1),
      }),
    );
    expect(shownSteps(main), name).toEqual([
      [
        "Done",
        "Done Read the documents",
        "0 sections · Taylor Homeowners Association",
        "step done",
        "step-sign done",
      ],
      [
        "Done",
        "Done Read the home's account",
        "No figures were sent",
        "step done",
        "step-sign done",
      ],
      [
        "Needs a person",
        "Needs a person Draft the reply",
        sentence,
        "step flagged",
        "step-sign flagged",
      ],
    ]);
    if (Object.hasOwn(DISPOSITION, name as string)) {
      expect(sentence, name).toBe(
        DISPOSITION[name as keyof typeof DISPOSITION],
      );
    }
    expect(boxOf(main).outcome, name).toEqual([
      "P",
      "Needs a person",
      "pill amber",
    ]);
    await startAgain();
  }
  // The sentence of a draft that waits is none of the nine.
  expect(NEEDS_PERSON.map(([, sentence]) => sentence)).not.toContain(
    DISPOSITION.drafted,
  );
});

// protects=owner email rule 7 and the spec's "Every text of a draft … is shown as text and never set as HTML", for a run: what a drafted reply's run holds of an email, an association, a home and a person is shown as text, in the run and in the list, and an email with no subject reads "(no subject)" as the link;
// fails_when=markup in a subject, an association's name, a home's label or a person's label is drawn as markup, in the box, in a step or in the list's row, a planted script runs, or an email with no subject has an empty link or none;
// no_claim=the answers are stubbed. The server sends no text of an email and no sender's line for a run: only the subject.
test("what a drafted reply's run holds is shown as text, and an email with no subject says so", async () => {
  const subject = '<b>Roof</b><script>window.planted = "run"</script>';
  const association = { ...TAYLOR, name: "<i>Taylor</i> Homeowners" };
  const main = await drawRun(
    replyRun({
      outcome: "replied",
      trigger: {
        kind: "owner_email",
        email_id: EMAIL_ID,
        subject,
        received_date: "2025-03-05",
        association,
      },
      steps: [
        {
          task: "read_documents",
          result: [2, "<i>Taylor</i> Homeowners"],
          state: "done",
        },
        { task: "read_account", result: "<u>0042</u>", state: "done" },
        { task: "draft_reply", result: [1, 0, 0], state: "done" },
        {
          task: "propose_reply",
          result: ["<em>Dana</em>", "2026-12-02"],
          state: "done",
        },
        {
          task: "finalize_reply",
          result: ["replied", "<em>Dana</em>", "2026-12-02"],
          state: "done",
        },
      ],
    }),
  );
  expect(boxOf(main).lines).toEqual([
    "An owner's email was added",
    "<i>Taylor</i> Homeowners · Mar 5, 2025",
    subject,
  ]);
  expect(shownSteps(main).map((row) => row[2])).toEqual([
    "2 sections · <i>Taylor</i> Homeowners",
    "The six figures of home <u>0042</u>",
    "1 answer drafted · 0 answers not usable · 0 points left open",
    "Approved by <em>Dana</em> on Dec 2, 2026",
    "Replied by <em>Dana</em> on Dec 2, 2026",
  ]);
  expect(main.querySelector("b, i, u, em, script")).toBeNull();
  expect((window as { planted?: string }).planted).toBeUndefined();
  await startAgain();

  // An email with no subject: the trigger holds none, and the link reads
  // "(no subject)".
  const unnamed = await drawRun(
    replyRun({
      trigger: {
        kind: "owner_email",
        email_id: EMAIL_ID,
        subject: null,
        received_date: "2025-03-05",
        association: TAYLOR,
      },
    }),
  );
  expect(boxOf(unnamed).lines).toEqual([
    "An owner's email was added",
    "Taylor Homeowners Association · Mar 5, 2025",
    "(no subject)",
  ]);
  expect(
    within(unnamed)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["(no subject)", EMAIL_ADDRESS]]);
  await startAgain();

  // The list: the subject with markup is the link's text.
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () =>
      json(200, {
        items: [
          listed({
            id: runId(1),
            subject: [subject, "2025-03-05"],
            outcome: "replied",
            detail: {
              task: "finalize_reply",
              result: ["replied", "<em>Dana</em>", "2026-12-02"],
              state: "done",
            },
          }),
        ],
        next_cursor: null,
      }),
    [RECORDS_ROUTE]: noRecords,
  });
  renderAt("/agents", <App />);
  const list = await screen.findByRole("main");
  await within(list).findByText(`${subject} · Mar 5, 2025`);
  expect(rowsOf(list.querySelector("table.runs"))).toEqual([
    [
      "Owner reply agent",
      `${subject} · Mar 5, 2025`,
      "Replied",
      "Replied by <em>Dana</em> on Dec 2, 2026",
      "Dec 1, 2026, 9:03 AM PST",
    ],
  ]);
  expect(list.querySelector("b, i, u, em, script")).toBeNull();
  expect((window as { planted?: string }).planted).toBeUndefined();
});

// protects=work rule 3 for the sixth agent: each of the five tasks of a drafted reply is said to propose or not in the record of tasks, with its words, and `propose_reply` is the one that proposes;
// fails_when=a task's words differ by a letter, `propose_reply` is said not to propose, so that a draft a person rejected or finalized with changes would read as a step an agent could not finish, or another of the five is said to propose, so that a draft that needs a person would read as rejected;
// no_claim=that the words stand in `web/src/states.ts` and nowhere else is that file's own test's.
test("the record of tasks says of a drafted reply's five tasks whether they propose", () => {
  expect(TASKS.read_documents).toEqual({
    text: "Read the documents",
    proposes: false,
  });
  expect(TASKS.read_account).toEqual({
    text: "Read the home's account",
    proposes: false,
  });
  expect(TASKS.draft_reply).toEqual({
    text: "Draft the reply",
    proposes: false,
  });
  expect(TASKS.propose_reply).toEqual({
    text: "Propose the reply",
    proposes: true,
  });
  expect(TASKS.finalize_reply).toEqual({
    text: "Finish the email",
    proposes: false,
  });
  const five: (keyof typeof TASKS)[] = [
    "read_documents",
    "read_account",
    "draft_reply",
    "propose_reply",
    "finalize_reply",
  ];
  expect(five.filter((task) => TASKS[task].proposes)).toEqual([
    "propose_reply",
  ]);
});

// --- The card -----------------------------------------------------------------

const RECORDS_HEADING = "What became of each agent's proposals";

// The five names the Inspection agent's record gave every record, as the
// other agents' records hold them: null.
const NO_READINGS = {
  read: null,
  nothing_found: null,
  closings_waiting: null,
  closings_as_proposed: null,
  closings_rejected: null,
  posted_alone: null,
  person_asked: null,
};

/** A record of one of the first four agents, with nothing counted. */
function bare(kind: AgentRecord["kind"], name: string): AgentRecord {
  return {
    kind,
    name,
    waiting: 0,
    as_proposed: 0,
    changed: null,
    rejected: 0,
    needs_person: 0,
    then_by_hand: null,
    then_set_aside: null,
    ...NO_READINGS,
  };
}

// The Owner reply agent's record, with every count another number, so that
// a count read from another name reads another number.
const REPLY_RECORD: AgentRecord = {
  kind: "owner_reply_draft",
  name: "Owner reply agent",
  waiting: 5,
  as_proposed: 3,
  changed: 2,
  rejected: 1,
  needs_person: 7,
  then_by_hand: 4,
  then_set_aside: 6,
  ...NO_READINGS,
};

// The six records, in the reading's order.
const SIX: AgentRecord[] = [
  bare("invoice_coding", "Invoice agent"),
  bare("questionnaire_draft", "Lender questionnaire agent"),
  bare("board_report_draft", "Board report agent"),
  bare("close_preparation", "Close agent"),
  {
    ...bare("photograph_reading", "Inspection agent"),
    read: 0,
    nothing_found: 0,
    closings_waiting: 0,
    closings_as_proposed: 0,
    closings_rejected: 0,
    posted_alone: null,
    person_asked: null,
  },
  REPLY_RECORD,
];

const REPLY_LINE =
  "Drafts a reply to an owner's email from the association's documents and the home's account, and proposes it. A person finalizes it, as drafted or with changes.";
const REPLY_NOTE =
  "A draft that cites a figure of an account can be finalized as drafted only on the day it was drafted. Later the figures are read again, and the draft is counted under Carried out after a change. So is a reply a person wrote after the draft was rejected: the record does not compare a reply with its draft.";

// The card for that record, whole: its line and its note letter for
// letter, and its seven rows in the order of a card, the last two set in
// under the fifth.
const REPLY_CARD = {
  name: "Owner reply agent",
  lines: [
    ["agent-card-line", REPLY_LINE],
    ["agent-card-note", REPLY_NOTE],
  ],
  rows: [
    ["agent-count", "To decide", "5"],
    ["agent-count", "Carried out as proposed", "3"],
    ["agent-count", "Carried out after a change", "2"],
    ["agent-count", "Rejected", "1"],
    ["agent-count", "Stopped: a person was needed", "7"],
    ["agent-count part", "Then replied to by hand", "4"],
    ["agent-count part", "Then set aside", "6"],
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

/** A card's whole text: its name, its line, its rows and its note, and
 * nothing between them. */
function textOf(card: { name: string; lines: string[][]; rows: string[][] }) {
  const [line, note] = card.lines.map(([, text]) => text);
  return [
    card.name,
    line,
    ...card.rows.map(([, label, number]) => `${label}${number}`),
    note ?? "",
  ].join("");
}

// protects=criterion 17, its page part, work rule 5 and the tenth of the spec's rules: the Owner reply agent's card is the sixth of six and stands last, after the Inspection agent's, a region named by its agent, with its line and its note letter for letter and seven rows in the order of a card under the words every card has, but for the sixth, which on this card reads "Then replied to by hand", the last two set in under the fifth; each count is the record's own, by its own name; and the card holds no rate, no percentage, no score and no figure of an eval, and nothing that says it was measured on real owners' emails;
// fails_when=the card is not the sixth or not the last, or is not a region of that name, a count's label reads otherwise or stands in another place, the sixth reads "Then recorded by hand" as a bill's card does, a count is read from another name of the record, the last two are not set in, the line or the note reads otherwise, the note names the count of a change by other words than the card's own row, or the card holds any text beside its name, its line, its rows and its note;
// no_claim=the answer is stubbed, six records with every count of the sixth another number: that the counts are the stored rows, and that the sixth is sent last, is the server tests'.
test("the Owner reply agent's card is the sixth of six and says what became of its drafts", async () => {
  const cards = await cardsFor(SIX);
  expect(cards).toHaveLength(6);
  const main = screen.getByRole("main");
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
    "Owner reply agent",
  ]);
  const card = cards[5] as HTMLElement;
  expect(within(main).getByRole("region", { name: "Owner reply agent" })).toBe(
    card,
  );
  expect(card.previousElementSibling).toBe(
    within(main).getByRole("region", { name: "Inspection agent" }),
  );
  expect(card.nextElementSibling).toBeNull();
  expect(card.tagName).toBe("SECTION");
  expect(card.className).toBe("agent-card");

  expect(cardOf(card)).toEqual(REPLY_CARD);
  // Its parts in order, and its whole text: nothing beside its name, its
  // line, its rows and its note.
  expect(Array.from(card.children).map((part) => part.tagName)).toEqual([
    "H3",
    "P",
    "DL",
    "P",
  ]);
  expect(card.textContent).toBe(textOf(REPLY_CARD));
  expect(card.textContent).not.toMatch(
    /%|\brate\b|score|accura|\beval|measure|\bpass|golden|\breal\b|[0-9]\s*(of|in|\/)\s*[0-9]/i,
  );
  // The words of six of its counts are every card's, the sixth its own,
  // and the note names the count of a change by that count's own label.
  const labels = REPLY_CARD.rows.map(([, label]) => label);
  expect(labels).toEqual([
    AGENT_RECORD.waiting,
    AGENT_RECORD.as_proposed,
    AGENT_RECORD.changed,
    AGENT_RECORD.rejected,
    AGENT_RECORD.needs_person,
    "Then replied to by hand",
    AGENT_RECORD.then_set_aside,
  ]);
  expect(labels).not.toContain(AGENT_RECORD.then_by_hand);
  expect(REPLY_NOTE).toContain(`counted under ${AGENT_RECORD.changed}.`);
  expect(RECORD_WORDS.owner_reply_draft).toEqual({
    line: REPLY_LINE,
    note: REPLY_NOTE,
  });
  // No count is a pill, though two of the labels are states' words
  // elsewhere, and each number is digits alone (look rule 5).
  expect(card.querySelector(".pill")).toBeNull();
  for (const element of [card, ...card.querySelectorAll("*")]) {
    expect(element.getAttribute("class") ?? "", element.outerHTML).not.toMatch(
      /\b(pill|blue|green|amber|grey|red)\b/,
    );
  }
  for (const row of card.querySelectorAll("dl > div")) {
    expect(row.children).toHaveLength(2);
    expect(row.querySelector("dd")?.textContent).toMatch(/^[0-9]+$/);
  }

  // The five cards before it read by the words every card has: the bill's
  // word stays the invoice agent's.
  await startAgain();
  const [invoice] = await cardsFor([
    { ...bare("invoice_coding", "Invoice agent"), then_by_hand: 1 },
    REPLY_RECORD,
  ]);
  expect(cardOf(invoice as Element).rows.map(([, label]) => label)).toContain(
    "Then recorded by hand",
  );
  expect(
    cardOf(invoice as Element).rows.map(([, label]) => label),
  ).not.toContain("Then replied to by hand");
});

// protects=criterion 17, its page part, and work rule 3: with nothing counted the Owner reply agent's card holds each of its seven rows with a zero, written 0, as every card draws one, and a count the record cannot establish has no row, with nothing in its place; an agent's name that holds markup is shown as text;
// fails_when=a zero is left empty or its row is not drawn, a null count is drawn as a row with a zero or a dash, a row that can be told is lost with one that cannot, or the name is set as HTML;
// no_claim=the answers are stubbed. The server sends a number for each of this card's seven counts today: a null is what the shape allows.
test("the Owner reply agent's card shows zeros, and a count that is null has no row", async () => {
  const nothing: AgentRecord = {
    ...REPLY_RECORD,
    name: "<b>Owner reply</b> agent",
    waiting: 0,
    as_proposed: 0,
    changed: 0,
    rejected: 0,
    needs_person: 0,
    then_by_hand: 0,
    then_set_aside: 0,
  };
  let [card] = await cardsFor([nothing]);
  const zeros = {
    name: "<b>Owner reply</b> agent",
    lines: REPLY_CARD.lines,
    rows: REPLY_CARD.rows.map(([name, label]) => [name, label, "0"]),
  };
  expect(cardOf(card as Element)).toEqual(zeros);
  expect(card?.textContent).toBe(textOf(zeros as typeof REPLY_CARD));
  expect(card?.querySelector("b")).toBeNull();
  await startAgain();

  // What a record could not tell: a change from a rejection, and what a
  // person then did.
  [card] = await cardsFor([
    {
      ...REPLY_RECORD,
      changed: null,
      then_by_hand: null,
      then_set_aside: null,
    },
  ]);
  expect(cardOf(card as Element).rows).toEqual([
    ["agent-count", "To decide", "5"],
    ["agent-count", "Carried out as proposed", "3"],
    ["agent-count", "Rejected", "1"],
    ["agent-count", "Stopped: a person was needed", "7"],
  ]);
});
