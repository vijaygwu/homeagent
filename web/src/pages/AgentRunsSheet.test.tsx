// The Onboarding agent on the Agents page
// (docs/specs/m5-1-association-onboarding.md): its runs, a run's steps, and
// its card.
import { cleanup, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";

type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type Step = components["schemas"]["RunStepOut"];
type AgentRecord = components["schemas"]["AgentRecordOut"];

const NAME = "Onboarding agent";
const AGENT = { id: "01960000-0000-7000-8000-0000000000e9", name: NAME };
const TAYLOR = "Taylor Homeowners Association";
const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const DANA = "Dana Whitcombe";
const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};

const runId = (n: number) =>
  `sheet-reading:01960000-0000-7000-8000-00000000000${n}`;

const LISTED: [RunItem["outcome"], string, string, Step, string][] = [
  [
    "needs_person",
    "Needs a person",
    "pill amber",
    { task: "find_rules", result: ["call_failed"], state: "flagged" },
    "The documents could not be read.",
  ],
  [
    "pending",
    "To decide",
    "pill amber",
    { task: "propose_rules", result: "money", state: "waiting" },
    "Money owed · To decide",
  ],
  [
    "read",
    "Read",
    "pill green",
    {
      task: "propose_rules",
      result: ["upkeep", DANA, "2026-12-03"],
      state: "done",
    },
    "Who looks after what · Approved by Dana Whitcombe on Dec 3, 2026",
  ],
];

// protects=M5-1, "Files", the Agents page: a request to read an association's documents is listed with its agent, its association and day as the link to the run, its outcome in the one table's words and pill, and under Detail what the step it is sent reads as;
// fails_when=a day or a name stands as stored, an outcome has other words or another pill, or the link leads elsewhere;
// no_claim=the answer is stubbed: which outcome a run has is the server tests'.
test("a reading of the documents is listed by its association and its day", async () => {
  const items: RunItem[] = LISTED.map(([outcome, , , detail], index) => ({
    id: runId(index + 1),
    kind: "sheet_reading",
    agent: AGENT,
    subject: [TAYLOR, "2025-03-05"],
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
    name: `${TAYLOR} · Mar 5, 2025`,
  });
  expect(links.map((link) => link.getAttribute("href"))).toEqual(
    LISTED.map((_, index) => `/agents/${runId(index + 1)}`),
  );
  expect(
    Array.from(main.querySelectorAll("table.runs tbody tr")).map((row) => [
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

function sheetRun(outcome: Run["outcome"], steps: Step[]): Run {
  return {
    id: runId(1),
    kind: "sheet_reading",
    agent: AGENT,
    outcome,
    trigger: {
      kind: "rule_sheet",
      association: { id: ASSOCIATION_ID, name: TAYLOR },
      documents: 6,
      asked_on: "2025-03-05",
    },
    model: "stand-in",
    prompt_version: "v1",
    started_at: "2026-12-01T17:03:11.482913Z",
    steps,
    trail: [
      {
        occurred_at: "2026-12-01T17:03:11.100000Z",
        actor_label: NAME,
        command_name: "record_association_rules",
        outcome: "proposed",
      },
      {
        occurred_at: "2026-12-01T17:03:11.200000Z",
        actor_label: "system",
        command_name: "log_sheet_reading",
        outcome: "executed",
      },
    ],
  };
}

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
  result: [6, TAYLOR],
  state: "done",
};

// protects=M5-1, "Files", the Agents page: a run says that a person asked for the documents and leads to the rule sheet; its steps count whole documents and not sections, say how many rules were found and how many a person is needed for, how many sentences were left out, and what became of each group; its trail reads in phrases;
// fails_when=the link is missing or leads elsewhere, a step is missing or reworded, a group is shown by its key, or a dismissed group reads as needing a person;
// no_claim=the answer is stubbed: that a run holds no value and no sentence is the server tests'.
test("a run leads to the rule sheet and shows its steps and its trail", async () => {
  expect(
    await stepsOf(
      sheetRun("pending", [
        SENT,
        { task: "find_rules", result: ["usable", 28, 4], state: "done" },
        { task: "drop_entries", result: 2, state: "flagged" },
        { task: "propose_rules", result: "money", state: "waiting" },
        {
          task: "propose_rules",
          result: ["meetings", DANA, "2026-12-03"],
          state: "done",
        },
        {
          task: "propose_rules",
          result: ["upkeep", DANA, "2026-12-04"],
          state: "flagged",
        },
      ]),
    ),
  ).toEqual([
    ["Done Read the documents", `6 documents · ${TAYLOR}`, "step done"],
    ["Done Find the rules", "28 rules found · 4 for a person", "step done"],
    [
      "Needs a person Leave out what failed a check",
      "2 sentences",
      "step flagged",
    ],
    [
      "To decide Propose a group of rules",
      "Money owed · To decide",
      "step waiting",
    ],
    [
      "Done Propose a group of rules",
      "Meetings and the board · Approved by Dana Whitcombe on Dec 3, 2026",
      "step done",
    ],
    [
      "Rejected Propose a group of rules",
      "Who looks after what · Rejected by Dana Whitcombe on Dec 4, 2026",
      "step rejected",
    ],
  ]);
  const main = screen.getByRole("main");
  const box = main.querySelector(".run-trigger") as HTMLElement;
  expect(Array.from(box.children).map((line) => line.textContent)).toEqual([
    "A person asked for an association's documents to be read",
    `${TAYLOR} · Mar 5, 2025`,
  ]);
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([[TAYLOR, `/associations/${ASSOCIATION_ID}/rule-sheet`]]);
  expect(main.textContent).toContain("Record an association's rules");
  expect(main.textContent).toContain(
    "Recorded the reading of an association's documents",
  );
  expect(main.textContent).not.toContain("_");
});

// protects=M5-1, "The rule sheet": every way a reading can end with nothing read has words on its run;
// fails_when=one is shown by its stored name, or reads as another's;
// no_claim=the names are written out here from the spec: a new one is shown as it came.
test("why the documents were not read stands in words", async () => {
  const notRead = "The documents could not be read.";
  for (const [disposition, says] of [
    ["level_off", "The documents were not read: the agent is off."],
    [
      "tag_in_text",
      "The documents were not read: a section holds a mark the agent's request is built with.",
    ],
    ["too_large", "These documents are too long to read in one go."],
    ["call_failed", notRead],
    ["refused", notRead],
    ["truncated", notRead],
    ["invalid_answer", notRead],
    [
      "documents_changed",
      "A document was added while the documents were read.",
    ],
    [
      "level_changed",
      "The agent's level was changed while the documents were read.",
    ],
    ["superseded", "The documents were asked for again meanwhile."],
    ["another", "another"],
  ] as const) {
    const steps = await stepsOf(
      sheetRun("needs_person", [
        SENT,
        { task: "find_rules", result: [disposition], state: "flagged" },
      ]),
    );
    expect(steps[1]?.[1], disposition).toBe(says);
  }
});

// protects=M5-1, "Files", the Agents page: the agent's card holds the requests it read, the groups of rules it proposed with what became of them, and the requests that needed a person, and says how a changed group is counted; it holds no rate;
// fails_when=a count is missing, reads another name of the record or stands in another place, the groups proposed are not their three parts together, or the card holds a percentage;
// no_claim=the answer is stubbed: that the counts are the stored rows is the server tests'.
test("the agent's card counts its requests and its groups of rules", async () => {
  const record: AgentRecord = {
    kind: "sheet_reading",
    name: NAME,
    waiting: 1,
    as_proposed: 3,
    changed: null,
    rejected: 2,
    needs_person: 4,
    then_by_hand: null,
    then_set_aside: null,
    read: 5,
    nothing_found: null,
    closings_waiting: null,
    closings_as_proposed: null,
    closings_rejected: null,
    posted_alone: null,
    person_asked: null,
  };
  stubFetch({
    ...SESSION,
    "GET /api/agent-runs": () => json(200, { items: [], next_cursor: null }),
    "GET /api/agent-records": () => json(200, { items: [record] }),
  });
  renderAt("/agents", <App />);
  const card = await screen.findByRole("region", { name: NAME });
  expect(
    Array.from(card.querySelectorAll(".agent-count")).map((row) => [
      row.querySelector("dt")?.textContent,
      row.querySelector("dd")?.textContent,
      row.className,
    ]),
  ).toEqual([
    ["Requests read", "5", "agent-count"],
    ["Groups of rules proposed", "6", "agent-count"],
    ["To decide", "1", "agent-count part"],
    ["Carried out as proposed", "3", "agent-count part"],
    ["Rejected", "2", "agent-count part"],
    ["Stopped: a person was needed", "4", "agent-count"],
  ]);
  expect(card.textContent).toContain(
    "A group that a person recorded with a rule changed is counted under Rejected",
  );
  expect(card.textContent).not.toMatch(/%|percent|score/);
});
