// What the reading of the photographs gave a photograph's pane
// (docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages" and "A
// photograph's state, widened", criteria 15 and 21): the agent's reading
// above the findings, with the rule lines it was held against; a proposed
// finding with its rule's own text and its two buttons; what approving
// and rejecting send and leave; a refused approval; who found nothing, in
// words; and the look a person records.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { KeyScope } from "../../idempotency";
import { json, stubFetch } from "../../test/helpers";
import {
  carriedOut,
  drawRound,
  finding,
  LIST_ROUTE,
  lost,
  PHOTOGRAPH_0043,
  photograph,
  photographRoute,
  photographs,
  ROUND_PAGE,
  ROW_0043,
  refused,
  sentBodies,
  TRAILER_SEEN,
  waitForBodies,
} from "../../test/inspectionRound";
import {
  ACCOUNTANT,
  AMENDMENT_TITLE,
  LAWN_RULE,
  MANAGER,
  READ_ONLY,
  RULES_TITLE,
  VEHICLES_RULE,
} from "../../test/inspections";
import type { Photograph, PhotographReading, ProposedFinding } from "./reading";

// What `keyFor` was asked with and what it gave, in order: the function
// is the real one, and each call of it is kept here beside it.
const keys = vi.hoisted(() => ({
  asked: [] as { scope: unknown; payload: unknown; key: string }[],
}));
vi.mock("../../idempotency", async (original) => {
  const real = await original<typeof import("../../idempotency")>();
  return {
    ...real,
    keyFor: (scope: KeyScope, payload: unknown) => {
      const key = real.keyFor(scope, payload);
      keys.asked.push({ scope, payload, key });
      return key;
    },
  };
});
beforeEach(() => {
  keys.asked.length = 0;
});

type Sent = { idempotency_key: string; payload: Record<string, unknown> };

const OPEN_ADDRESS = `${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`;
const APPROVE_ROUTE = "POST /api/commands/approve_proposal";
const REJECT_ROUTE = "POST /api/commands/reject_proposal";
const LOOK_ROUTE = "POST /api/commands/record_photograph_looked_at";
const APPROVE = "POST /api/commands/approve_proposal";
const REJECT = "POST /api/commands/reject_proposal";
const LOOK = "POST /api/commands/record_photograph_looked_at";
const SHOWN = `GET /api/inspection-photographs/${PHOTOGRAPH_0043}`;

const READ_BY = "Read by the Inspection agent:";
const TAKEN_BACK = "A finding was recorded here and taken back.";
const NO_LONGER = "This proposal can no longer be carried out. Reject it.";
// The name of the model a reading was made with, as the server stored it:
// a made-up one.
const MODEL = "stand-in-reader-1";
const AGENT = "Inspection agent";

const PROPOSAL_VEHICLES = "01960000-0000-7000-8000-000000000543";
const PROPOSAL_TRASH = "01960000-0000-7000-8000-000000000544";
const BINS_SEEN = "Two bins stand at the curb beside the driveway.";

/** A reading as a photograph's own reading sends one: it found nothing,
 * held against the three rule lines, which all stand, but for what a
 * test gives it. */
function agentRead(given: Partial<PhotographReading> = {}): PhotographReading {
  return {
    disposition: "read_nothing",
    outcome: "nothing_found",
    reason: null,
    number_seen: null,
    model: MODEL,
    read_at: "2026-12-02T09:00:00.000000Z",
    rules: [
      { kind: "lawn", section_number: "5.8", stands: true },
      { kind: "trash_containers", section_number: "3.2", stands: true },
      { kind: "vehicles", section_number: "4.1", stands: true },
    ],
    recorded_after: [],
    ...given,
  };
}

/** A finding the agent proposed on the photograph, which waits. */
function proposed(given: Partial<ProposedFinding> = {}): ProposedFinding {
  return {
    proposal_id: PROPOSAL_VEHICLES,
    kind: "vehicles",
    observation: TRAILER_SEEN,
    proposed_by: AGENT,
    proposed_at: "2026-12-02T09:00:00.000000Z",
    ...given,
  };
}

/** The photograph of home 0043 with a reading that proposed one finding,
 * of vehicles, which waits. */
function withProposal(given: Partial<Photograph> = {}): Photograph {
  return photograph({
    state: "finding_proposed",
    reading: agentRead({ disposition: "read_findings", outcome: "proposed" }),
    proposals: [proposed()],
    ...given,
  });
}

/** The pane: what stands beside the list while a photograph is open. */
function pane(): HTMLElement {
  return document.querySelector(".inspection-pane") as HTMLElement;
}

/** The element of the photograph inside the pane. */
function shownPart(): HTMLElement {
  return pane().querySelector(".inspection-photograph") as HTMLElement;
}

/** The words of the pane's buttons, in the pane's order. */
function buttons(): (string | null)[] {
  return within(pane())
    .queryAllByRole("button")
    .map((button) => button.textContent);
}

/** The children of an element, each as its tag, its class and its text. */
function partsOf(element: Element | null): [string, string, string | null][] {
  return Array.from(element?.children ?? []).map((child) => [
    child.tagName,
    child.className,
    child.textContent,
  ]);
}

/** What the pane says under the heading of the findings, before the list
 * of them: the words of the state and who found nothing. */
function underFindings(): [string, string | null][] {
  const lines: [string, string | null][] = [];
  let next = within(pane()).getByRole("heading", {
    name: "Findings",
  }).nextElementSibling;
  while (next !== null && next.tagName === "P") {
    lines.push([next.className, next.textContent]);
    next = next.nextElementSibling;
  }
  return lines;
}

/** The view with the photograph of home 0043 open, and its pane drawn. */
async function drawOpen(
  routes: Record<string, (request: Request) => Response | Promise<Response>>,
  given: Parameters<typeof drawRound>[1] = {},
) {
  const fetched = stubFetch(routes);
  const props = drawRound(OPEN_ADDRESS, given);
  await screen.findByRole("img");
  return { fetched, props };
}

/** Routes for a round with one photograph, which is open, and whatever
 * commands a test answers. */
function routes(
  shown: () => Photograph,
  commands: Record<
    string,
    (request: Request) => Response | Promise<Response>
  > = {},
) {
  return {
    [LIST_ROUTE]: () => json(200, photographs([ROW_0043])),
    [photographRoute(PHOTOGRAPH_0043)]: () => json(200, shown()),
    ...commands,
  };
}

// protects=M4-7-2, "Reading and the pages", criterion 21 and inspection rule 22 of the spec: above Findings the pane shows the agent's reading, as "Read by the Inspection agent:" with what it found, and the model's name under it, small; under that "Read against:" and, for each kind the reading was held against, the kind's name, "section" and the section's number; for a kind whose line or words differ now "The rule for" the kind "has changed since.", and for a kind in force the reading has no row for "The rule for" the kind "was recorded after this was read."; and a reading that found nothing is shown as the agent's, never as a person's look;
// fails_when=the reading stands under Findings or above the day the photograph was added, the sentence is worded otherwise, the model's name is missing or stands in the sentence, "Read against:" or a kind the reading was held against is missing, a section's number is another's, the sentence that a rule has changed stands beside a line that stands or is missing beside one that does not, the sentence of a kind recorded after is missing or names another kind, the pane says "Looked at" of a photograph no person marked, or the state's words are not "Nothing found" in the colour of a thing that is done;
// no_claim=the photograph is stubbed; that the server works `stands` and `recorded_after` out by `reading_stands` is the server's tests'. The words "Read against:" items are written "kind, section number": the spec names the three parts and not the mark between them.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "%s reads the agent's reading above Findings, with the rule lines it was held against and what changed since",
  async (_who, user, mayAct) => {
    const { fetched } = await drawOpen(
      routes(() =>
        photograph({
          state: "nothing_found",
          reading: agentRead({
            rules: [
              { kind: "lawn", section_number: "5.8", stands: true },
              {
                kind: "trash_containers",
                section_number: "3.2",
                stands: false,
              },
            ],
            recorded_after: ["vehicles"],
          }),
        }),
      ),
      { user, mayAct },
    );
    // The picture, the home, the two quiet lines, the reading, and then
    // the findings under the words of the state.
    expect(
      partsOf(shownPart())
        .slice(0, 7)
        .map(([tag, name]) => [tag, name]),
    ).toEqual([
      ["IMG", "inspection-picture"],
      ["H3", "inspection-photograph-home"],
      ["P", "inspection-photograph-fact"],
      ["P", "inspection-photograph-fact"],
      ["DIV", "inspection-reading"],
      ["H3", "inspection-photograph-part"],
      ["P", "inspection-photograph-state"],
    ]);
    const reading = shownPart().querySelector(".inspection-reading");
    expect(partsOf(reading)).toEqual([
      ["P", "inspection-reading-line", `${READ_BY} nothing found.`],
      ["P", "inspection-reading-model", MODEL],
      ["P", "inspection-reading-against", "Read against:"],
      [
        "UL",
        "inspection-reading-rules",
        "Lawn, section 5.8Trash containers, section 3.2The rule for Trash containers has changed since.",
      ],
      [
        "P",
        "inspection-reading-changed",
        "The rule for Vehicles was recorded after this was read.",
      ],
    ]);
    // Each kind is an item of its own, and what changed since stands in
    // an element of its own inside its kind's item.
    expect(
      Array.from(reading?.querySelectorAll("li") ?? []).map((item) => [
        item.firstChild?.textContent,
        ...Array.from(item.children).map((part) => [
          part.className,
          part.textContent,
        ]),
      ]),
    ).toEqual([
      ["Lawn"],
      [
        "Trash containers",
        [
          "inspection-reading-changed",
          "The rule for Trash containers has changed since.",
        ],
      ],
    ]);
    expect(
      Array.from(reading?.querySelectorAll("li") ?? []).map((item) =>
        Array.from(item.childNodes)
          .filter((node) => node.nodeType === 3)
          .map((node) => node.textContent)
          .join(""),
      ),
    ).toEqual(["Lawn, section 5.8", "Trash containers, section 3.2"]);

    // Nothing found, by the agent: the state's words, and no word of a
    // look anywhere in the pane.
    expect(underFindings()).toEqual([
      ["inspection-photograph-state", "Nothing found"],
    ]);
    expect(shownPart().querySelector(".pill")?.className).toBe("pill green");
    expect(pane().textContent).not.toMatch(/[Ll]ooked at/);
    // A photograph that is finished is not offered to be marked.
    expect(buttons()).toEqual(mayAct ? ["Record a finding", "Withdraw"] : []);
    expect(fetched.seen()).toContain(SHOWN);
  },
);

// protects=the three sentences of a reading in a pane, as in a row: what the one table says of how it ended, the stored reason under it, and the digits after "Number read:" where the number is why; a reading held against no rule line shows no "Read against:";
// fails_when=a reading that proposed or stopped is worded as one that found nothing, the reason is missing or stands before the sentence, the digits are shown for another way of stopping than a number that is not the home's or are missing for that one, or "Read against:" stands over an empty list;
// no_claim=three stubbed readings; the twelve ways one by one are held in a row, by `RoundReadings.test.tsx`, and as a table by `states.test.ts`.
test.each([
  ["read_findings", "proposed", null, ["something found."]],
  [
    "declined",
    "needs_person",
    "The picture shows no home.",
    ["handed to a person.", "The picture shows no home."],
  ],
  [
    "wrong_number",
    "needs_person",
    "The number on the home is not this home's.",
    [
      "handed to a person.",
      "The number on the home is not this home's.",
      "Number read: 0417",
    ],
  ],
] as const)(
  "a reading that ended %s reads in the pane as the table words it",
  async (disposition, outcome, reason, lines) => {
    await drawOpen(
      routes(() =>
        photograph({
          state: outcome === "proposed" ? "finding_proposed" : "needs_person",
          reading: agentRead({
            disposition,
            outcome,
            reason,
            number_seen: "0417",
            rules: [],
          }),
          proposals: outcome === "proposed" ? [proposed()] : [],
        }),
      ),
    );
    const reading = shownPart().querySelector(".inspection-reading");
    expect(
      Array.from(
        reading?.querySelectorAll(".inspection-reading-line > span") ?? [],
      ).map((line) => line.textContent),
    ).toEqual([`${READ_BY} ${lines[0]}`, ...lines.slice(1)]);
    expect(partsOf(reading).map(([, name]) => name)).toEqual([
      "inspection-reading-line",
      "inspection-reading-model",
    ]);
    expect(pane().textContent).not.toContain(disposition);
  },
);

// protects=M4-7-2, "Reading and the pages", and criterion 21: for each proposed finding that waits the pane shows the kind, the text of that kind's rule, the observation and who proposed it, beside the picture, and **Approve** and **Reject** for a person who may record; a photograph that holds a finding of one kind and a waiting proposal of another shows both, in the state "Finding proposed"; and while a proposal of a kind waits, the form that records a finding by hand does not offer that kind, stays for the others and starts empty;
// fails_when=a proposal lacks its kind, the rule's own source, section and text, what was seen or who proposed it, stands under Findings, the two buttons are missing for an admin or a manager, are worded otherwise or stand in another order, a role that may not record is shown a button, the state is another's or no pill of the colour that says a person must act, the by-hand form offers the kind whose proposal waits or the kind that holds a finding, leaves out the one that is free, or opens with a kind chosen or a sentence typed;
// no_claim=the photograph is stubbed with the three rule lines in force, a finding of the lawn and a proposal of vehicles. The line "Proposed by" is this part's: the spec names what a proposal shows and a proposal another agent made waits as the runner's does.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
] as const)(
  "%s reads a proposed finding with its rule's text beside the picture, and the two buttons only where the role may record",
  async (_who, user, mayAct) => {
    await drawOpen(
      routes(() =>
        withProposal({ findings: [finding()], may_withdraw: false }),
      ),
      { user, mayAct },
    );
    const block = shownPart().querySelector(
      ".inspection-proposal",
    ) as HTMLElement;
    // Above Findings, after the reading.
    expect(
      partsOf(shownPart())
        .slice(4, 8)
        .map(([tag, name]) => [tag, name]),
    ).toEqual([
      ["DIV", "inspection-reading"],
      ["DIV", "inspection-proposal"],
      ["H3", "inspection-photograph-part"],
      ["P", "inspection-photograph-state"],
    ]);
    expect(
      Array.from(block.querySelectorAll("p")).map((line) => [
        line.className,
        line.textContent,
      ]),
    ).toEqual([
      ["inspection-finding-kind", "Vehicles"],
      ["inspection-rule-source", `${RULES_TITLE}, section 4.1, Parking`],
      ["inspection-rule-replaced", `Replaced by ${AMENDMENT_TITLE}`],
      ["inspection-rule-body", VEHICLES_RULE.section.body],
      // On a line of its own, in the type of "Read against:", so that
      // the sentence is not read as the rule's last.
      ["inspection-reading-against", "The agent's observation:"],
      ["inspection-finding-seen", TRAILER_SEEN],
      ["inspection-finding-by", `Proposed by ${AGENT}`],
    ]);
    expect(
      within(block)
        .queryAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(mayAct ? ["Approve", "Reject"] : []);

    // The state, and the finding that was recorded, under Findings.
    expect(underFindings()).toEqual([
      ["inspection-photograph-state", "Finding proposed"],
    ]);
    expect(
      shownPart().querySelector(".inspection-photograph-state .pill")
        ?.className,
    ).toBe("pill amber");
    expect(
      Array.from(
        shownPart().querySelectorAll(
          ".inspection-findings .inspection-finding-kind",
        ),
      ).map((kind) => kind.textContent),
    ).toEqual(["Lawn"]);
    // The finding a person recorded is as it was: the words that say
    // whose sentence it is stand in the proposal, and nowhere under
    // Findings.
    expect(
      shownPart().querySelector(
        ".inspection-findings .inspection-reading-against",
      ),
    ).toBeNull();
    expect(
      shownPart().textContent?.split("The agent's observation:"),
    ).toHaveLength(2);
    expect(buttons()).toEqual(
      mayAct ? ["Approve", "Reject", "Record a finding"] : [],
    );
    if (!mayAct) {
      return;
    }

    // By hand: the lawn holds a finding and vehicles has a proposal that
    // waits, so one kind is offered, and nothing is filled in.
    await userEvent.click(
      screen.getByRole("button", { name: "Record a finding" }),
    );
    const kind = screen.getByLabelText("Kind") as HTMLSelectElement;
    expect(Array.from(kind.options).map((option) => option.text)).toEqual([
      "Choose a kind",
      "Trash containers",
    ]);
    expect(kind.value).toBe("");
    expect(
      (screen.getByLabelText("What is seen") as HTMLTextAreaElement).value,
    ).toBe("");
  },
);

// protects=the by-hand form is offered while a kind is free, and not where every kind in force holds a finding that stands or a proposal that waits: the proposal is decided first, by its two buttons;
// fails_when=Record a finding is offered though the three kinds are a finding that stands and two proposals that wait;
// no_claim=one stubbed photograph.
test("with every kind in force found or proposed, no finding can be recorded by hand", async () => {
  await drawOpen(
    routes(() =>
      withProposal({
        findings: [finding()],
        may_withdraw: false,
        proposals: [
          proposed(),
          proposed({
            proposal_id: PROPOSAL_TRASH,
            kind: "trash_containers",
            observation: BINS_SEEN,
          }),
        ],
      }),
    ),
  );
  expect(buttons()).toEqual(["Approve", "Reject", "Approve", "Reject"]);
  expect(LAWN_RULE.kind).toBe("lawn");
});

// protects=M4-7-2 criterion 15 and "Reading and the pages": **Approve** sends `approve_proposal` with the proposal and nothing else, under the key of the user, the command and the proposal; once it is carried out the readings are asked again, what waits is said to have changed, once, and the pane shows what the server then holds: the finding, recorded by the person who approved, and the state "Finding recorded";
// fails_when=the press sends another command, another proposal or a name more, the key is asked for another user, command or row, the photograph or the page's reading is not asked again, what waits is not said to have changed or is said twice, the proposal and its buttons stay after it was approved, the state stays "Finding proposed", or the finding is shown as the agent's;
// no_claim=the command and the readings are stubbed: the photograph's reading answers with the proposal until the command was sent and with the finding after it. That the server records the finding as the approver is the server's tests'.
test("Approve sends the proposal under its own key, and the photograph then holds the finding as the person's, in the state Finding recorded", async () => {
  let approved = false;
  const { fetched, props } = await drawOpen(
    routes(
      () =>
        approved
          ? photograph({
              state: "finding_recorded",
              reading: agentRead({
                disposition: "read_findings",
                outcome: "proposed",
              }),
              findings: [
                finding({
                  kind: "vehicles",
                  observation: TRAILER_SEEN,
                  recorded_by: MANAGER.label,
                }),
              ],
              may_withdraw: false,
            })
          : withProposal(),
      {
        [APPROVE_ROUTE]: () => {
          approved = true;
          return carriedOut({
            proposal_id: PROPOSAL_VEHICLES,
            status: "approved",
            result: {},
          });
        },
      },
    ),
  );
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Finding proposed"],
  ]);
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  await waitFor(() =>
    expect(underFindings()).toEqual([
      ["inspection-photograph-state", "Finding recorded"],
    ]),
  );

  // The one command, with the proposal and nothing else.
  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { proposal_id: PROPOSAL_VEHICLES },
  ]);
  expect(
    fetched.seen().filter((request) => request.startsWith("POST")),
  ).toEqual([APPROVE]);
  // Under the key of the user, the command and the proposal.
  expect(keys.asked).toEqual([
    {
      scope: {
        userId: "01960000-0000-7000-8000-000000000002",
        command: "approve_proposal",
        rowId: PROPOSAL_VEHICLES,
      },
      payload: { proposal_id: PROPOSAL_VEHICLES },
      key: bodies[0]?.idempotency_key,
    },
  ]);
  expect(MANAGER.id).toBe("01960000-0000-7000-8000-000000000002");
  expect(bodies[0]?.idempotency_key).toBeTruthy();

  // The readings were asked again, and what waits has changed, once.
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(fetched.seen().filter((request) => request === SHOWN)).toHaveLength(2);

  // The finding is the person's, and nothing of the proposal is left.
  expect(shownPart().querySelector(".inspection-proposal")).toBeNull();
  expect(
    shownPart().querySelector(".inspection-photograph-state .pill")?.className,
  ).toBe("pill blue");
  expect(
    Array.from(
      shownPart().querySelectorAll(".inspection-findings > li > p"),
    ).map((line) => line.textContent),
  ).toEqual([
    "Vehicles",
    TRAILER_SEEN,
    `Recorded by ${MANAGER.label}`,
    "Violation",
  ]);
  expect(buttons()).toEqual(["Record a finding"]);
});

// protects=M4-7-2 criterion 15: **Reject** sends `reject_proposal` with the proposal, under the key of the user, the command and the proposal, a key of its own for each proposal; and once all of a photograph's proposals were rejected the pane says "Nothing found" with the person's label, "A proposed finding was rejected by" and the label, once for a person who rejected two, while the agent's reading still says that it found something;
// fails_when=the press sends `approve_proposal`, another proposal or a name more, two proposals share a key or a key is asked for another command or row, what waits is not said to have changed after each, the state stays "Finding proposed" once none waits, the person's label is missing, is written twice for one person, or the reading is reworded as one that found nothing;
// no_claim=the commands and the readings are stubbed: the photograph's reading leaves a proposal out once its command was sent, and names who rejected it. That the server gives "Nothing found" to a photograph whose proposals were all rejected is the server's tests'.
test("Reject sends each proposal under its own key, and with none left the pane says Nothing found with the person's label", async () => {
  const waiting = [
    proposed(),
    proposed({
      proposal_id: PROPOSAL_TRASH,
      kind: "trash_containers",
      observation: BINS_SEEN,
    }),
  ];
  const rejected: string[] = [];
  const { fetched, props } = await drawOpen(
    routes(
      () =>
        withProposal({
          state: rejected.length === 2 ? "nothing_found" : "finding_proposed",
          proposals: waiting.filter(
            (one) => !rejected.includes(one.proposal_id),
          ),
          rejected: waiting
            .filter((one) => rejected.includes(one.proposal_id))
            .map((one) => ({
              kind: one.kind,
              rejected_by: MANAGER.label,
              rejected_at: "2026-12-02T10:00:00.000000Z",
            })),
        }),
      {
        [REJECT_ROUTE]: async (request) => {
          const body = (await request.clone().json()) as Sent;
          rejected.push(String(body.payload.proposal_id));
          return carriedOut({
            proposal_id: body.payload.proposal_id,
            status: "rejected",
          });
        },
      },
    ),
  );
  expect(buttons()).toEqual([
    "Approve",
    "Reject",
    "Approve",
    "Reject",
    "Record a finding",
    "Withdraw",
  ]);

  // The first: one still waits, and the person who rejected is named.
  const [firstReject] = screen.getAllByRole("button", { name: "Reject" });
  await userEvent.click(firstReject as HTMLElement);
  await waitFor(() =>
    expect(shownPart().querySelectorAll(".inspection-proposal")).toHaveLength(
      1,
    ),
  );
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Finding proposed"],
    [
      "inspection-photograph-said",
      `A proposed finding was rejected by ${MANAGER.label}`,
    ],
  ]);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);

  // The second: none waits.
  await userEvent.click(screen.getByRole("button", { name: "Reject" }));
  await waitFor(() =>
    expect(shownPart().querySelector(".inspection-proposal")).toBeNull(),
  );
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Nothing found"],
    [
      "inspection-photograph-said",
      `A proposed finding was rejected by ${MANAGER.label}`,
    ],
  ]);
  expect(
    shownPart().querySelector(".inspection-photograph-state .pill")?.className,
  ).toBe("pill green");
  // The reading is the agent's record, and reads as it did.
  expect(
    shownPart().querySelector(".inspection-reading-line")?.textContent,
  ).toBe(`${READ_BY} something found.`);
  expect(pane().textContent).not.toMatch(/[Ll]ooked at/);

  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { proposal_id: PROPOSAL_VEHICLES },
    { proposal_id: PROPOSAL_TRASH },
  ]);
  expect(
    fetched.seen().filter((request) => request.startsWith("POST")),
  ).toEqual([REJECT, REJECT]);
  expect(keys.asked.map(({ scope, payload }) => [scope, payload])).toEqual([
    [
      {
        userId: MANAGER.id,
        command: "reject_proposal",
        rowId: PROPOSAL_VEHICLES,
      },
      { proposal_id: PROPOSAL_VEHICLES },
    ],
    [
      {
        userId: MANAGER.id,
        command: "reject_proposal",
        rowId: PROPOSAL_TRASH,
      },
      { proposal_id: PROPOSAL_TRASH },
    ],
  ]);
  expect(bodies.map((body) => body.idempotency_key)).toEqual(
    keys.asked.map(({ key }) => key),
  );
  expect(new Set(bodies.map((body) => body.idempotency_key)).size).toBe(2);
  expect(props.waitingChanged).toHaveBeenCalledTimes(2);
  expect(props.readAgain).toHaveBeenCalledTimes(2);
});

// protects=M4-7-2 criterion 15 and "A refused approval": a proposal whose command its handler refuses stays pending; the pane shows the first piece's words for the code and, under them, "This proposal can no longer be carried out. Reject it." with **Reject** and no **Approve**; and Reject then ends it;
// fails_when=a refused approval shows a code, other words than the table's or none, the sentence is missing, worded otherwise or stands above the refusal's words, Approve is still offered, Reject is not, what waits is said to have changed though nothing was decided, or the Reject that follows sends another command or proposal;
// no_claim=the commands are stubbed to refuse the approval with a code of the first piece and to carry the rejection out. That a refused approval leaves the proposal pending is the server's tests'.
test.each([
  [
    409,
    "already_recorded",
    "This photograph already holds a finding of this kind.",
  ],
  [409, "no_rule", "No rule of this kind is in force for this association."],
  [
    409,
    "not_after_cure",
    "A violation of this kind was put right at this home in the same round or a later one.",
  ],
  [409, "withdrawn", "This photograph was withdrawn."],
  [409, "something_new", "Could not save. Try again."],
] as const)(
  "an approval refused with %s %s shows its words, that the proposal can only be rejected, and Reject alone",
  async (status, code, words) => {
    let rejected = false;
    const { fetched, props } = await drawOpen(
      routes(
        () =>
          rejected
            ? withProposal({ state: "nothing_found", proposals: [] })
            : withProposal(),
        {
          [APPROVE_ROUTE]: () => refused(status, code),
          [REJECT_ROUTE]: () => {
            rejected = true;
            return carriedOut({
              proposal_id: PROPOSAL_VEHICLES,
              status: "rejected",
            });
          },
        },
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    const alert = await screen.findByRole("alert");
    const decide = shownPart().querySelector(".inspection-decide");
    expect(partsOf(decide)).toEqual([
      ["P", "error", words],
      ["P", "inspection-decide-stuck", NO_LONGER],
      ["DIV", "form-buttons", "Reject"],
    ]);
    expect(decide?.contains(alert)).toBe(true);
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
    // Nothing was decided: the proposal still stands, and what waits has
    // not changed.
    expect(shownPart().querySelectorAll(".inspection-proposal")).toHaveLength(
      1,
    );
    expect(props.waitingChanged).not.toHaveBeenCalled();
    // No code is printed: nothing of the pane reads as a stored name.
    expect(pane().textContent).not.toMatch(/[a-z]_[a-z]/);

    await userEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() =>
      expect(shownPart().querySelector(".inspection-proposal")).toBeNull(),
    );
    const bodies = await sentBodies<Sent>(fetched.calls);
    expect(bodies.map((body) => body.payload)).toEqual([
      { proposal_id: PROPOSAL_VEHICLES },
      { proposal_id: PROPOSAL_VEHICLES },
    ]);
    expect(
      fetched.seen().filter((request) => request.startsWith("POST")),
    ).toEqual([APPROVE, REJECT]);
    expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  },
);

// protects=an approval that was refused for another reason than the proposal's own command says so and keeps both buttons: a role that may not act, a proposal somebody decided meanwhile, after which the readings are asked again, and a call that failed on the server; and after a call with no answer the readings are asked again before the page says that the result is not known (Bills page rule 5);
// fails_when=a 403, `proposal_not_pending` or a 500 is followed by the sentence that the proposal can only be rejected, Approve is taken away, the words are not the page's own for the case, a proposal that was decided meanwhile is not read again, or a call with no answer is followed by nothing or by a second command;
// no_claim=the command is stubbed; the readings answer as they did. What the pane then shows of a proposal that was decided meanwhile is the reading's, which is stubbed unchanged here.
test.each([
  [
    "a role that may not act",
    () => refused(403, "forbidden"),
    "Your role cannot do this.",
    0,
  ],
  [
    "a proposal that was decided meanwhile",
    () => refused(409, "proposal_not_pending"),
    "This proposal was decided already.",
    1,
  ],
  [
    "a call that failed on the server",
    () => refused(500, "internal_error"),
    "Could not save. Try again.",
    0,
  ],
  [
    "a call with no answer",
    () => lost(),
    "The result is not known. The page has been read again.",
    1,
  ],
] as const)(
  "after %s the approval says so and both buttons stay",
  async (_what, answer, words, readings) => {
    const { fetched, props } = await drawOpen(
      routes(() => withProposal(), { [APPROVE_ROUTE]: answer }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(pane().textContent).not.toContain(NO_LONGER);
    expect(shownPart().querySelector(".inspection-decide-stuck")).toBeNull();
    expect(
      within(shownPart().querySelector(".inspection-decide") as HTMLElement)
        .getAllByRole("button")
        .map((button) => [
          button.textContent,
          (button as HTMLButtonElement).disabled,
        ]),
    ).toEqual([
      ["Approve", false],
      ["Reject", false],
    ]);
    expect(props.readAgain).toHaveBeenCalledTimes(readings);
    expect(props.waitingChanged).not.toHaveBeenCalled();
    await waitForBodies(fetched.calls, 1);
  },
);

// protects=M4-7-2, "A photograph's state, widened": the pane says in words who found nothing, and "A finding was recorded here and taken back." stands before the others where it holds, so that a photograph on which something was once found is never shown as one the agent read clean; then the agent's reading, and under the state's words "Looked at by" and the person's label, with the note they left, and "A proposed finding was rejected by" and the label of each person who rejected one;
// fails_when=the sentence of a finding that was taken back is missing, stands after the agent's reading, after the look or after a rejection, or is drawn where no finding was taken back; the look lacks the person's label or its note, or the note is set as markup; a person who rejected a finding is not named; or the look is worded as the agent's;
// no_claim=one stubbed photograph that holds all four at once, which the server's rules allow: a finding taken back, a reading that found nothing, a look and two rejections. The words "Looked at by" carry no time: the spec gives the words and the label.
test("who found nothing is said in words, and a finding that was taken back is said before the others", async () => {
  const note = "Looked again: <i>the trailer</i> is the neighbour's.";
  await drawOpen(
    routes(() =>
      photograph({
        state: "nothing_found",
        reading: agentRead(),
        look: {
          by: "Dana Whitcombe",
          at: "2026-12-03T08:00:00.000000Z",
          note,
        },
        rejected: [
          {
            kind: "lawn",
            rejected_by: MANAGER.label,
            rejected_at: "2026-12-02T10:00:00.000000Z",
          },
          {
            kind: "trash_containers",
            rejected_by: "Dana Whitcombe",
            rejected_at: "2026-12-02T11:00:00.000000Z",
          },
        ],
        findings: [
          finding({
            kind: "vehicles",
            observation: TRAILER_SEEN,
            taken_back: true,
          }),
        ],
        may_withdraw: false,
      }),
    ),
  );
  // What the pane says of who found nothing, in the pane's order.
  const said = Array.from(
    shownPart().querySelectorAll(
      ".inspection-photograph-said, .inspection-reading-line, .inspection-look-note",
    ),
  ).map((line) => line.textContent);
  expect(said).toEqual([
    TAKEN_BACK,
    `${READ_BY} nothing found.`,
    "Looked at by Dana Whitcombe",
    note,
    `A proposed finding was rejected by ${MANAGER.label}`,
    "A proposed finding was rejected by Dana Whitcombe",
  ]);
  // The sentence stands above the reading, which stands above Findings.
  expect(
    partsOf(shownPart())
      .slice(4, 8)
      .map(([tag, name]) => [tag, name]),
  ).toEqual([
    ["P", "inspection-photograph-said"],
    ["DIV", "inspection-reading"],
    ["H3", "inspection-photograph-part"],
    ["P", "inspection-photograph-state"],
  ]);
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Nothing found"],
    ["inspection-photograph-said", "Looked at by Dana Whitcombe"],
    ["inspection-look-note", note],
    [
      "inspection-photograph-said",
      `A proposed finding was rejected by ${MANAGER.label}`,
    ],
    [
      "inspection-photograph-said",
      "A proposed finding was rejected by Dana Whitcombe",
    ],
  ]);
  // A note is text.
  expect(shownPart().querySelector("i")).toBeNull();
  // The look is a person's: the agent is not named in it.
  expect(pane().textContent).not.toContain("Looked at by the Inspection agent");
  // It was marked: it is not offered again.
  expect(buttons()).toEqual(["Record a finding"]);
});

// protects=the same sentence where nothing was taken back: a photograph the agent read clean, or a person looked at, says nothing of a finding that was recorded and taken back;
// fails_when=the sentence is drawn for a photograph none of whose findings was taken back, or for one that holds no finding;
// no_claim=two stubbed photographs.
test.each([
  ["holds no finding", []],
  ["holds a finding that stands", [finding()]],
])(
  "a photograph that %s says nothing of a finding taken back",
  async (_what, findings) => {
    await drawOpen(
      routes(() =>
        photograph({
          state: findings.length > 0 ? "finding_recorded" : "nothing_found",
          reading: agentRead(),
          findings,
        }),
      ),
    );
    expect(pane().textContent).not.toContain(TAKEN_BACK);
    expect(shownPart().querySelector(".inspection-photograph-said")).toBeNull();
  },
);

// protects=M4-7-2, "Reading and the pages": **Mark as looked at** is offered, to a person who may record, on a photograph that needs a person or was not read, and on no other; it stands above Findings;
// fails_when=the button is offered on a photograph in which nothing was found, a finding is proposed or a finding is recorded, on one a person has marked already, or to a role that may not record, or is missing for a photograph that needs a person or was not read;
// no_claim=the photograph is stubbed in each of the five states; which state a photograph is in is the server's one rule.
test.each([
  ["needs_person", MANAGER, true, true],
  ["not_read", MANAGER, true, true],
  ["nothing_found", MANAGER, true, false],
  ["finding_proposed", MANAGER, true, false],
  ["finding_recorded", MANAGER, true, false],
  ["needs_person", ACCOUNTANT, false, false],
  ["not_read", READ_ONLY, false, false],
] as const)(
  "on a photograph that is %s, Mark as looked at is offered only where it can be marked",
  async (state, user, mayAct, offered) => {
    await drawOpen(
      routes(() =>
        photograph({
          state,
          proposals: state === "finding_proposed" ? [proposed()] : [],
          findings: state === "finding_recorded" ? [finding()] : [],
        }),
      ),
      { user, mayAct },
    );
    expect(buttons().includes("Mark as looked at")).toBe(offered);
    if (offered) {
      // Above Findings.
      const opener = screen.getByRole("button", { name: "Mark as looked at" });
      const heading = within(pane()).getByRole("heading", { name: "Findings" });
      expect(
        opener.compareDocumentPosition(heading) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      expect(opener.parentElement?.className).toBe("inspection-tools");
    }
  },
);

/** The form of a look, once its button was pressed. */
async function openLook(): Promise<HTMLFormElement> {
  await userEvent.click(
    screen.getByRole("button", { name: "Mark as looked at" }),
  );
  return shownPart().querySelector("form") as HTMLFormElement;
}

function noteField(): HTMLTextAreaElement {
  return screen.getByLabelText("Note") as HTMLTextAreaElement;
}

// protects=M4-7-2, "Reading and the pages" and "Commands", and look rule 14: the form of a look stands behind its button and opens in place, with one field, Note, which may stay empty and takes 300 characters; Mark sends `record_photograph_looked_at` with the photograph and the note, under the key of the user, the command and the photograph; once it is carried out the form closes, the readings are asked again, what waits is said to have changed, once, and the pane says "Nothing found" and "Looked at by" the person's label with the note, as text; Cancel closes the form and sends nothing;
// fails_when=the form is open when the pane opens, the button stays while it is open, the keyboard's place is not in Note on opening or not on the button after Cancel, Note is required or takes more than 300 characters, the command holds another photograph, a name more or a note that was changed, the key is asked for another user, command or row, the form stays open after the look, the readings are not asked again, what waits is not said to have changed, the pane does not say who looked, or a note that holds markup makes an element;
// no_claim=the command and the readings are stubbed: the photograph's reading answers with the look once the command was sent. That the server takes a photograph that is not withdrawn and refuses a second look is the server's tests'.
test("Mark as looked at opens a form with an optional note, sends the look under its own key, and the pane then says who looked", async () => {
  const typed = "Nothing to record: <b>the bins</b> are the neighbour's.";
  let look: Photograph["look"] = null;
  const { fetched, props } = await drawOpen(
    routes(
      () =>
        photograph({
          state: look === null ? "needs_person" : "nothing_found",
          reading: agentRead({
            disposition: "declined",
            outcome: "needs_person",
            reason: "The picture is too dark to read.",
          }),
          look,
        }),
      {
        [LOOK_ROUTE]: async (request) => {
          const body = (await request.clone().json()) as Sent;
          look = {
            by: MANAGER.label,
            at: "2026-12-03T08:00:00.000000Z",
            note: String(body.payload.note),
          };
          return carriedOut({
            look_id: "01960000-0000-7000-8000-000000000643",
          });
        },
      },
    ),
  );
  expect(document.querySelector("form")).toBeNull();
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Needs a person"],
  ]);

  // Open, and Cancel: closed, the place on the button, nothing sent.
  let form = await openLook();
  expect(form.className).toBe("inspection-form");
  expect(
    screen.queryByRole("button", { name: "Mark as looked at" }),
  ).toBeNull();
  expect(document.activeElement).toBe(noteField());
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(["Note"]);
  expect([
    noteField().tagName,
    noteField().required,
    noteField().maxLength,
    noteField().value,
  ]).toEqual(["TEXTAREA", false, 300, ""]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Mark", "Cancel"]);
  await userEvent.type(noteField(), "A note that is not kept.");
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Mark as looked at" }),
  );
  expect(await sentBodies(fetched.calls)).toEqual([]);

  // Open again: empty. Mark with a note.
  form = await openLook();
  expect(noteField().value).toBe("");
  await userEvent.type(noteField(), typed);
  await userEvent.click(within(form).getByRole("button", { name: "Mark" }));
  await waitFor(() =>
    expect(underFindings()[0]).toEqual([
      "inspection-photograph-state",
      "Nothing found",
    ]),
  );
  expect(document.querySelector("form")).toBeNull();

  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { photograph_id: PHOTOGRAPH_0043, note: typed },
  ]);
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(
    fetched.seen().filter((request) => request.startsWith("POST")),
  ).toEqual([LOOK]);
  expect(keys.asked).toEqual([
    {
      scope: {
        userId: MANAGER.id,
        command: "record_photograph_looked_at",
        rowId: PHOTOGRAPH_0043,
      },
      payload: { photograph_id: PHOTOGRAPH_0043, note: typed },
      key: bodies[0]?.idempotency_key,
    },
  ]);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);

  // Who looked, with the note as text; the reading is still the agent's.
  expect(underFindings()).toEqual([
    ["inspection-photograph-state", "Nothing found"],
    ["inspection-photograph-said", `Looked at by ${MANAGER.label}`],
    ["inspection-look-note", typed],
  ]);
  expect(shownPart().querySelector("b")).toBeNull();
  expect(
    shownPart().querySelector(".inspection-reading-line")?.textContent,
  ).toBe(`${READ_BY} handed to a person.The picture is too dark to read.`);
  // It is marked once: the button is gone.
  expect(buttons()).not.toContain("Mark as looked at");
});

// protects=a look with no note is a look: Mark sends an empty note, and the pane then names the person and shows no line of a note;
// fails_when=a press with an empty field sends nothing, sends no `note` at all or a note of white space, or the pane draws an empty line under the person;
// no_claim=the command and the reading are stubbed.
test("a look with no note sends an empty note, and no line of a note is drawn", async () => {
  let looked = false;
  const { fetched } = await drawOpen(
    routes(
      () =>
        photograph({
          state: looked ? "nothing_found" : "not_read",
          look: looked
            ? {
                by: MANAGER.label,
                at: "2026-12-03T08:00:00.000000Z",
                note: "",
              }
            : null,
        }),
      {
        [LOOK_ROUTE]: () => {
          looked = true;
          return carriedOut({
            look_id: "01960000-0000-7000-8000-000000000643",
          });
        },
      },
    ),
  );
  const form = await openLook();
  await userEvent.click(within(form).getByRole("button", { name: "Mark" }));
  await waitFor(() =>
    expect(underFindings()).toEqual([
      ["inspection-photograph-state", "Nothing found"],
      ["inspection-photograph-said", `Looked at by ${MANAGER.label}`],
    ]),
  );
  expect(
    (await sentBodies<Sent>(fetched.calls)).map((body) => body.payload),
  ).toEqual([{ photograph_id: PHOTOGRAPH_0043, note: "" }]);
  expect(shownPart().querySelector(".inspection-look-note")).toBeNull();
});

// protects=M4-7-2, "Commands": a look that was refused says why in the page's own words, in the form, which stays as it was: a photograph that was withdrawn, one that was marked already, a role that may not act, and a refusal the table does not list; and after a call with no answer the readings are asked again before the form says that the result is not known;
// fails_when=a refusal shows a code, other words than the table's or none, the form closes, loses what was typed or disables its buttons for good, what waits is said to have changed, or a call with no answer is followed by nothing;
// no_claim=the command is stubbed. The words of `already_looked_at` are this part's: the spec names the code and gives it no words; `withdrawn` has the first piece's.
test.each([
  [
    "409 withdrawn",
    () => refused(409, "withdrawn"),
    "This photograph was withdrawn.",
    0,
  ],
  [
    "409 already_looked_at",
    () => refused(409, "already_looked_at"),
    "This photograph was marked as looked at already.",
    0,
  ],
  [
    "403 forbidden",
    () => refused(403, "forbidden"),
    "Your role cannot do this.",
    0,
  ],
  [
    "409 something_new",
    () => refused(409, "something_new"),
    "Could not save. Try again.",
    0,
  ],
  [
    "no answer",
    () => lost(),
    "The result is not known. The page has been read again.",
    1,
  ],
] as const)(
  "a look that ends with %s says so in the form, which stays",
  async (_what, answer, words, readings) => {
    const { props } = await drawOpen(
      routes(() => photograph({ state: "not_read" }), {
        [LOOK_ROUTE]: answer,
      }),
    );
    const form = await openLook();
    await userEvent.type(noteField(), "Looked.");
    await userEvent.click(within(form).getByRole("button", { name: "Mark" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(alert.className).toBe("error");
    expect(form.contains(alert)).toBe(true);
    expect(noteField().value).toBe("Looked.");
    expect(
      within(form)
        .getAllByRole("button")
        .map((button) => (button as HTMLButtonElement).disabled),
    ).toEqual([false, false]);
    expect(props.readAgain).toHaveBeenCalledTimes(readings);
    expect(props.waitingChanged).not.toHaveBeenCalled();
  },
);

// protects=what must hold whatever else: everything the server sends of a reading, a proposal and a rejection is shown as text and never set as HTML: a reason, the digits, the model's name, a section's number, what the agent saw and a label;
// fails_when=a text that holds markup makes an element of the pane or runs a script;
// no_claim=one stubbed photograph whose every text of this piece holds markup. That no file of the view names a way to set HTML is `Round.test.tsx`'s scan of the sources.
test("a reading's reason, its digits, its model, a proposal's words and a label are text, whatever they hold", async () => {
  const bad = (name: string) =>
    `<em>${name}</em><script>window.owned = "${name}"</script>`;
  await drawOpen(
    routes(() =>
      photograph({
        state: "finding_proposed",
        reading: agentRead({
          disposition: "wrong_number",
          outcome: "needs_person",
          reason: bad("reason"),
          number_seen: bad("digits"),
          model: bad("model"),
          rules: [
            { kind: "lawn", section_number: bad("section"), stands: true },
          ],
        }),
        proposals: [
          proposed({ observation: bad("seen"), proposed_by: bad("agent") }),
        ],
        rejected: [
          {
            kind: "lawn",
            rejected_by: bad("person"),
            rejected_at: "2026-12-02T10:00:00.000000Z",
          },
        ],
      }),
    ),
  );
  const text = pane().textContent ?? "";
  for (const name of [
    "reason",
    "digits",
    "model",
    "section",
    "seen",
    "agent",
    "person",
  ]) {
    expect(text, name).toContain(bad(name));
  }
  expect(pane().querySelector("em, script")).toBeNull();
  expect((window as unknown as { owned?: string }).owned).toBeUndefined();
  expect(
    shownPart().querySelector(".inspection-reading-number")?.textContent,
  ).toBe(`Number read: ${bad("digits")}`);
});
