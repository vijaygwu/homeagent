// The Homeowner assistant on the Agents page
// (docs/specs/m4-3-homeowner-assistant.md, "The Agents page"): a run of the
// kind `assistant_reading` in the list and on its own page, and the agent's
// card, the seventh of seven. What the answers hold is written out here, as
// `server/agents/api.py` sends it, and the page's words are held to text
// written out.
import { cleanup, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { OWNER_QUESTION, pillClass, runState } from "../states";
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
const AGENT = {
  id: "01960000-0000-7000-8000-0000000000e7",
  name: "Homeowner assistant",
};
const TAYLOR = "Taylor Homeowners Association";
const QUESTION_ID = "01960000-0000-7000-8000-0000000000d7";
const DANA = "Dana Whitcombe";

function runId(number: number): string {
  return `assistant-reading:01960000-0000-7000-8000-00000000${String(number).padStart(4, "0")}`;
}

// What a reading can come to: its question's status, the step the list is
// sent, and that step in the page's words.
const LISTED: [RunItem["outcome"], string, string, Step, string][] = [
  [
    "to_approve",
    "To decide",
    "pill amber",
    { task: "find_answer", result: ["usable", 2, 0], state: "done" },
    "2 sources picked · 0 not usable",
  ],
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    {
      task: "leave_to_person",
      result: ["report", "complaint"],
      state: "flagged",
    },
    "The owner reports something broken. The owner has a complaint.",
  ],
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    {
      task: "propose_answer",
      result: [DANA, "2026-12-03"],
      state: "flagged",
    },
    "Rejected by Dana Whitcombe on Dec 3, 2026",
  ],
  [
    "answered",
    "Answered",
    "pill green",
    { task: "post_answer", result: [DANA, "2026-12-02"], state: "done" },
    "Posted by Dana Whitcombe on Dec 2, 2026",
  ],
  [
    "replied",
    "Replied",
    "pill green",
    { task: "find_answer", result: ["call_failed", 0, 0], state: "flagged" },
    "The assistant could not be reached.",
  ],
  [
    "closed",
    "Closed",
    "pill grey",
    { task: "find_answer", result: ["level_off", 0, 0], state: "flagged" },
    "The assistant is switched off for this association.",
  ],
];

// protects=M4-3, "The Agents page", and look rule 5: a reading is listed with its agent, its question named by association, home and day as the link to the run, its question's status in the one table's words and pill, and under Detail what the step it is sent reads as;
// fails_when=a day stands as stored, a status has words or a pill of the page's own, a disposition or a code is shown by its stored name, or the link leads elsewhere;
// no_claim=the answer is stubbed: that a run's outcome is its question's status is the server tests'.
test("a reading is listed by its question's home and day, with its question's status", async () => {
  const items: RunItem[] = LISTED.map(([outcome, , , detail], index) => ({
    id: runId(index + 1),
    kind: "assistant_reading",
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
  const subject = `${TAYLOR} · 0042 · Mar 5, 2025`;
  const links = await within(main).findAllByRole("link", { name: subject });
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
    LISTED.map(([, words, pill, , detail]) => [
      "Homeowner assistant",
      words,
      pill,
      detail,
    ]),
  );
  for (const [outcome, words, pill] of LISTED) {
    const state = OWNER_QUESTION[outcome as keyof typeof OWNER_QUESTION];
    expect([state.text, pillClass(state)]).toEqual([words, pill]);
    expect(runState("assistant_reading", outcome)).toBe(state);
  }
  expect(main.textContent).not.toContain("_");
});

/** The steps a run's page shows: the state's word with the task, the
 * result and the row's class. */
async function stepsOf(run: Run): Promise<(string | null | undefined)[][]> {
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

const READ: Step = {
  task: "read_documents",
  result: [9, TAYLOR],
  state: "done",
};

function readingRun(outcome: Run["outcome"], steps: Step[]): Run {
  return {
    id: runId(1),
    kind: "assistant_reading",
    agent: AGENT,
    outcome,
    trigger: {
      kind: "owner_question",
      question_id: QUESTION_ID,
      association: { id: "01960000-0000-7000-8000-0000000000a1", name: TAYLOR },
      unit: { id: "01960000-0000-7000-8000-0000000000b1", label: "0042" },
      asked_on: "2025-03-05",
    },
    model: "stand-in",
    prompt_version: "v1",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps,
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: "Homeowner assistant",
        command_name: "post_assistant_answer",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_assistant_reading",
        outcome: "executed",
      },
    ],
  };
}

// protects=M4-3, "The Agents page", and work rule 5: a run says that an owner asked in the portal, of which association, and names the question by its home and day as the link to its own page; its steps read as the record shows, for an answer that waits, one posted with a part left to a person, and one a person rejected; and its trail in phrases;
// fails_when=the link is missing or leads elsewhere, a step is missing or reworded, a rejected proposal reads as needing a person, a count of one reads in the plural, or a stored name is shown;
// no_claim=the answer is stubbed: that a run holds no text of a question or of a model is the server tests'.
test("a reading's run leads to its question and shows its steps and its trail", async () => {
  expect(
    await stepsOf(
      readingRun("to_approve", [
        READ,
        { task: "find_answer", result: ["usable", 1, 1], state: "flagged" },
        { task: "leave_to_person", result: ["request"], state: "flagged" },
        { task: "propose_answer", result: null, state: "waiting" },
      ]),
    ),
  ).toEqual([
    [
      `Done ${TASKS.read_documents.text}`,
      `9 sections · ${TAYLOR}`,
      "step done",
    ],
    [
      `Needs a person ${TASKS.find_answer.text}`,
      "1 source picked · 1 not usable",
      "step flagged",
    ],
    [
      `Needs a person ${TASKS.leave_to_person.text}`,
      "The owner asks for something to be done.",
      "step flagged",
    ],
    [`To decide ${TASKS.propose_answer.text}`, "To decide", "step waiting"],
  ]);
  const main = screen.getByRole("main");
  const box = main.querySelector(".run-trigger") as HTMLElement;
  expect(Array.from(box.children).map((line) => line.textContent)).toEqual([
    "An owner asked a question in the portal",
    `${TAYLOR} · 0042 · Mar 5, 2025`,
  ]);
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["0042 · Mar 5, 2025", `/owner-questions/${QUESTION_ID}`]]);
  expect(main.textContent).toContain("Post an answer to an owner's question");
  expect(main.textContent).toContain(
    "Recorded the reading of an owner's question",
  );
  expect(main.textContent).not.toContain("_");

  cleanup();
  queryClient.clear();
  const steps = await stepsOf(
    readingRun("needs_person", [
      READ,
      { task: "find_answer", result: ["usable", 1, 0], state: "done" },
      {
        task: "propose_answer",
        result: [DANA, "2026-12-03"],
        state: "flagged",
      },
    ]),
  );
  expect(steps[2]).toEqual([
    `Rejected ${TASKS.propose_answer.text}`,
    "Rejected by Dana Whitcombe on Dec 3, 2026",
    "step rejected",
  ]);
  expect(
    Object.entries(TASKS)
      .filter(([, task]) => task.proposes)
      .map(([name]) => name),
  ).toContain("propose_answer");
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

// protects=M4-3, "The Agents page", and work rule 5: the seventh card stands last with the six counts the spec names, each the record's own, and holds no rate and no figure of an eval;
// fails_when=a count is missing, reads another name of the record or stands in another place, the card is not the last, or it holds a percentage, a score or a word of a measurement;
// no_claim=the answer is stubbed: that the counts are the stored rows is the server tests'.
test("the Homeowner assistant's card is the seventh of seven, with its six counts and no rate", async () => {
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
          record("assistant_reading", "Homeowner assistant", {
            waiting: 5,
            posted_alone: 1,
            as_proposed: 3,
            rejected: 2,
            needs_person: 7,
            person_asked: 4,
          }),
        ],
      }),
  });
  renderAt("/agents", <App />);
  const card = await screen.findByRole("region", {
    name: "Homeowner assistant",
  });
  const cards = document.querySelectorAll(".agent-cards > *");
  expect(cards).toHaveLength(7);
  expect(cards[6]).toBe(card);
  expect(
    Array.from(card.querySelectorAll("dl > div")).map((row) => [
      row.className,
      row.querySelector("dt")?.textContent,
      row.querySelector("dd")?.textContent,
    ]),
  ).toEqual([
    ["agent-count", "To decide", "5"],
    ["agent-count", "Posted with no person between", "1"],
    ["agent-count", "Carried out as proposed", "3"],
    ["agent-count", "Rejected", "2"],
    ["agent-count", "Stopped: a person was needed", "7"],
    ["agent-count", "Its owner then asked for a person", "4"],
  ]);
  expect(
    Array.from(card.querySelectorAll("p")).map((line) => line.textContent),
  ).toEqual([
    "Reads a question an owner asked in the portal, picks what answers it from the association's documents and the home's account, and proposes the answer. A person approves it, rejects it or replies.",
    "An answer that a person posted with the figures of now, or replied past, is counted under Rejected. The last row counts answers that are counted above as well.",
  ]);
  expect(card.textContent).not.toMatch(
    /%|\brate\b|score|accura|\beval|measure|\bpass|golden/i,
  );
});
