// The Architectural request agent on the Agents page
// (docs/specs/m4-8-architectural-request-agent.md, "The table, the command
// and the readings"): a run of the kind `architectural_reading` in the list
// and on its own page, and the agent's card, the eighth of eight. What the
// answers hold is written out here, as `server/agents/api.py` sends it, and
// the page's words are held to text written out.
import { cleanup, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { TASKS } from "./AgentRuns";

type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type AgentRecord = components["schemas"]["AgentRecordOut"];
type Step = Run["steps"][number];

const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};
const NAME = "Architectural request agent";
const AGENT = { id: "01960000-0000-7000-8000-0000000000e8", name: NAME };
const TAYLOR = "Taylor Homeowners Association";
const REQUEST_ID = "01960000-0000-7000-8000-0000000000d8";
const DANA = "Dana Whitcombe";

function runId(number: number): string {
  return `architectural-reading:01960000-0000-7000-8000-00000000${String(number).padStart(4, "0")}`;
}

// What a reading can come to: its run's outcome with the pill it wears, the
// step the list is sent, and that step in the page's words.
const LISTED: [RunItem["outcome"], string, string, Step, string][] = [
  [
    "pending",
    "To decide",
    "pill amber",
    { task: "propose_day", result: null, state: "waiting" },
    "To decide",
  ],
  [
    "read",
    "Read",
    "pill green",
    { task: "work_out_day", result: "no_plain_days", state: "flagged" },
    "The sentence gives no plain number of days.",
  ],
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    { task: "read_request", result: ["level_off"], state: "flagged" },
    "The agent is switched off for this association.",
  ],
  [
    "approved",
    "Approved",
    "pill green",
    { task: "propose_day", result: [DANA, "2026-12-02"], state: "done" },
    "Approved by Dana Whitcombe on Dec 2, 2026",
  ],
  [
    "rejected",
    "Rejected",
    "pill grey",
    { task: "propose_day", result: [DANA, "2026-12-03"], state: "flagged" },
    "Rejected by Dana Whitcombe on Dec 3, 2026",
  ],
];

// protects=M4-8, "The Agents page": a reading is listed with its agent, its request named by association, home and day as the link to the run, its outcome in the one table's words and pill, and under Detail what the step it is sent reads as;
// fails_when=a day stands as stored, an outcome has other words or another pill, a stored name is shown, or the link leads elsewhere;
// no_claim=the answer is stubbed: which outcome a run has is the server tests'.
test("a reading is listed by its request's home and day, with what it came to", async () => {
  const items: RunItem[] = LISTED.map(([outcome, , , detail], index) => ({
    id: runId(index + 1),
    kind: "architectural_reading",
    agent: AGENT,
    subject: [TAYLOR, "0042", "2025-03-05"],
    outcome,
    started_at: "2026-12-01T17:03:11.482913Z",
    detail,
  }));
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items, next_cursor: null }),
    "GET /api/agent-records": () => json(200, { items: [] }),
  });
  renderAt("/agents", <App />);
  const main = await screen.findByRole("main");
  const links = await within(main).findAllByRole("link", {
    name: `${TAYLOR} · 0042 · Mar 5, 2025`,
  });
  expect(links.map((link) => link.getAttribute("href"))).toEqual(
    LISTED.map((_, index) => `/agents/${runId(index + 1)}`),
  );
  const rows = Array.from(main.querySelectorAll("table.runs tbody tr"));
  expect(
    rows.map((row) => [
      row.children[0]?.textContent,
      row.querySelector(".pill")?.textContent,
      row.querySelector(".pill")?.className,
      row.children[3]?.textContent,
    ]),
  ).toEqual(
    LISTED.map(([, words, pill, , detail]) => [NAME, words, pill, detail]),
  );
  expect(main.textContent).not.toContain("_");
});

function readingRun(outcome: Run["outcome"], steps: Step[]): Run {
  return {
    id: runId(1),
    kind: "architectural_reading",
    agent: AGENT,
    outcome,
    trigger: {
      kind: "architectural_request",
      request_id: REQUEST_ID,
      association: { id: "01960000-0000-7000-8000-0000000000a1", name: TAYLOR },
      unit: { id: "01960000-0000-7000-8000-0000000000b1", label: "0042" },
      sent_on: "2025-03-05",
    },
    model: "stand-in",
    prompt_version: "v1",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps,
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: NAME,
        command_name: "record_architectural_decide_by_day",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_architectural_reading",
        outcome: "executed",
      },
    ],
  };
}

/** The steps a run's page shows: the state's word with the task, the
 * result and the row's class. */
async function stepsOf(run: Run): Promise<(string | null | undefined)[][]> {
  cleanup();
  queryClient.clear();
  stubFetch({
    ...SESSION,
    [`GET /api/agent-runs/${encodeURIComponent(run.id)}`]: () => json(200, run),
  });
  renderAt(`/agents/${run.id}`, <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Worked out from what the agent recorded.");
  return Array.from(main.querySelectorAll("table.run-steps tbody tr")).map(
    (row) => [
      row.querySelector("th")?.textContent,
      row.querySelector("td")?.textContent,
      row.className,
    ],
  );
}

const SENT: Step = {
  task: "read_documents",
  result: [4, TAYLOR],
  state: "done",
};

// protects=M4-8, "The Agents page": a run says that an owner asked to change their home and names the request by its home and day as the link to its own page; its steps are the sections sent, the parts found, the parts left out with the rule each broke, the day worked out or why none, and the proposal; and its trail reads in phrases;
// fails_when=the link is missing or leads elsewhere, a step is missing or reworded, a part or a rule is shown by its stored name, or a rejected day reads as needing a person;
// no_claim=the answer is stubbed: that a run holds no text of a request is the server tests'.
test("a reading's run leads to its request and shows its steps and its trail", async () => {
  expect(
    await stepsOf(
      readingRun("pending", [
        SENT,
        {
          task: "read_request",
          result: ["usable", "limit", "silence", "asked", "given"],
          state: "done",
        },
        {
          task: "leave_out",
          result: ["asked", "unknown_source", "upkeep", "who_not_quoted"],
          state: "flagged",
        },
        { task: "work_out_day", result: "2025-05-03", state: "done" },
        { task: "propose_day", result: null, state: "waiting" },
      ]),
    ),
  ).toEqual([
    [
      `Done ${TASKS.read_documents.text}`,
      `4 sections · ${TAYLOR}`,
      "step done",
    ],
    [
      "Done Find what the documents say",
      "Time to decide · What silence means · What the rules ask for · What the request names",
      "step done",
    ],
    [
      "Needs a person Leave out what failed a check",
      "What the rules ask for: a section that was not sent · Who looks after it: a party the sentence does not name",
      "step flagged",
    ],
    ["Done Work out the day to decide by", "May 3, 2025", "step done"],
    ["To decide Propose the day", "To decide", "step waiting"],
  ]);
  const main = screen.getByRole("main");
  const box = main.querySelector(".run-trigger") as HTMLElement;
  expect(Array.from(box.children).map((line) => line.textContent)).toEqual([
    "An owner asked to change their home",
    `${TAYLOR} · 0042 · Mar 5, 2025`,
  ]);
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["0042 · Mar 5, 2025", `/architectural-requests/${REQUEST_ID}`]]);
  expect(main.textContent).toContain(
    "Record the day to decide an architectural request by",
  );
  expect(main.textContent).toContain(
    "Recorded the reading of an architectural request",
  );
  expect(main.textContent).not.toContain("_");

  const rejected = await stepsOf(
    readingRun("rejected", [
      SENT,
      { task: "read_request", result: ["usable", "limit"], state: "done" },
      { task: "work_out_day", result: "2025-05-03", state: "done" },
      { task: "propose_day", result: [DANA, "2026-12-03"], state: "flagged" },
    ]),
  );
  expect(rejected[3]).toEqual([
    "Rejected Propose the day",
    "Rejected by Dana Whitcombe on Dec 3, 2026",
    "step rejected",
  ]);
});

// protects=M4-8, "The Agents page": every way a reading can end with nothing read, and every reason for no day, has words;
// fails_when=one is shown by its stored name, or reads as another's;
// no_claim=the names are written out here from `server/architectural/models.py`: a new one is shown as it came.
test("why nothing was read, and why there is no day, stand in words", async () => {
  const notSent = "This request could not be sent to the agent.";
  const noUsable = "The agent gave no usable answer.";
  for (const [disposition, says] of [
    ["level_off", "The agent is switched off for this association."],
    ["nothing_to_send", notSent],
    ["tag_in_text", notSent],
    ["too_large", notSent],
    ["call_failed", "The agent could not be reached."],
    ["refused", noUsable],
    ["truncated", noUsable],
    ["unparsed", noUsable],
    ["invalid_answer", noUsable],
  ] as const) {
    const steps = await stepsOf(
      readingRun("needs_person", [
        SENT,
        { task: "read_request", result: [disposition], state: "flagged" },
      ]),
    );
    expect(steps[1]?.[1], disposition).toBe(says);
  }
  for (const [noDay, says] of [
    ["no_limit", "No time limit was found."],
    ["no_plain_days", "The sentence gives no plain number of days."],
    ["number_not_quoted", "The number of days is not in the sentence."],
    ["other_number", "The sentence holds two different times."],
    ["out_of_range", "The number of days is under 1 or over 365."],
  ] as const) {
    const steps = await stepsOf(
      readingRun("read", [
        SENT,
        { task: "read_request", result: ["usable"], state: "done" },
        { task: "work_out_day", result: noDay, state: "flagged" },
      ]),
    );
    expect(steps[1]?.[1]).toBe("Nothing was found.");
    expect(steps[2]?.[1], noDay).toBe(says);
  }
});

function record(
  kind: AgentRecord["kind"],
  name: string,
  given: Partial<AgentRecord> = {},
): AgentRecord {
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
    read: null,
    nothing_found: null,
    closings_waiting: null,
    closings_as_proposed: null,
    closings_rejected: null,
    posted_alone: null,
    person_asked: null,
    ...given,
  };
}

// protects=M4-8, "The Agents page": the eighth card stands last with the requests read, the days proposed with what became of them, and the requests that needed a person, and holds no rate and no figure of an eval;
// fails_when=a count is missing, reads another name of the record or stands in another place, the days proposed are not their three parts together, the card is not the last, or it holds a percentage, a score or a word of a measurement;
// no_claim=the answer is stubbed: that the counts are the stored rows is the server tests'.
test("the agent's card is the eighth of eight, with its counts and no rate", async () => {
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
    "GET /api/agent-records": () =>
      json(200, {
        items: [
          record("invoice_coding", "Invoice agent"),
          record("questionnaire_draft", "Lender questionnaire agent"),
          record("board_report_draft", "Board report agent"),
          record("close_preparation", "Close agent"),
          record("photograph_reading", "Inspection agent"),
          record("owner_reply_draft", "Owner reply agent"),
          record("assistant_reading", "Homeowner assistant"),
          record("architectural_reading", NAME, {
            read: 11,
            waiting: 5,
            as_proposed: 3,
            rejected: 2,
            needs_person: 7,
          }),
        ],
      }),
  });
  renderAt("/agents", <App />);
  const card = await screen.findByRole("region", { name: NAME });
  const cards = document.querySelectorAll(".agent-cards > *");
  expect(cards).toHaveLength(8);
  expect(cards[7]).toBe(card);
  expect(
    Array.from(card.querySelectorAll("dl > div")).map((row) => [
      row.querySelector("dt")?.textContent,
      row.querySelector("dd")?.textContent,
    ]),
  ).toEqual([
    ["Requests read", "11"],
    ["Days proposed", "10"],
    ["To decide", "5"],
    ["Carried out as proposed", "3"],
    ["Rejected", "2"],
    ["Stopped: a person was needed", "7"],
  ]);
  expect(
    Array.from(card.querySelectorAll("p")).map((line) => line.textContent),
  ).toEqual([
    "Reads a request to change a home and the association's documents, shows what they say of it, and proposes the day to decide by where they set a time limit. It does not say what to decide. A person records the day, records another or dismisses it.",
    "A proposed day that a person did not use, since they recorded another or the request was decided first, is counted under Rejected.",
  ]);
  expect(card.textContent).not.toMatch(
    /%|\brate\b|score|accura|\beval|measure|\bpass|golden/i,
  );
});
