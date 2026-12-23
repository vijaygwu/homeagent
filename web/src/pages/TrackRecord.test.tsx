// The page Track record (docs/specs/a1-agent-track-record.md): what it says
// for a count and a bound the server sends, and that neither stands without
// the other.
import { cleanup, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { COMMAND_PHRASES, type CommandName } from "../commands";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";

type Schemas = components["schemas"];
type TrackRecordOut = Schemas["AgentTrackRecordOut"];
type Version = Schemas["CheckVersionOut"];
type Kind = Schemas["ProposalKindOut"];
type KindVersion = Schemas["KindVersionOut"];
type OnAutoBill = Schemas["OnAutoBillOut"];
type OnAutoSum = Schemas["OnAutoSumOut"];

function onAutoSum(
  made_by: OnAutoSum["made_by"],
  given: Partial<OnAutoSum> = {},
): OnAutoSum {
  return {
    made_by,
    total: 0,
    total_cents: 0,
    reported: 0,
    reported_cents: 0,
    then_right: 0,
    then_right_cents: 0,
    refused_anyway: 0,
    ...given,
  };
}

const id = (number: number) =>
  `01960000-0000-7000-8000-${String(number).padStart(12, "0")}`;
const ABBOTT = { id: id(11), name: "Abbott Townhomes" };
const GREENWAY = { id: id(21), name: "Greenway Lawn Care" };

function version(given: Partial<Version> = {}): Version {
  return {
    model: "claude-opus-5-5",
    prompt_version: "v2",
    by: "model",
    running: true,
    checked: 0,
    right: 0,
    wrong: 0,
    skipped: 0,
    ruled_right: 0,
    turned_right: 0,
    turned_wrong: 0,
    to_check: 0,
    to_settle: 0,
    most_in_100: null,
    first_on: null,
    last_on: null,
    ...given,
  };
}

/** A version with a count and the bound the server gives it. */
function counted(checked: number, wrong: number, bound: number): Version {
  return version({
    checked,
    wrong,
    right: checked - wrong,
    most_in_100: bound,
    first_on: "2026-12-01",
    last_on: "2026-12-22",
  });
}

function kindVersion(given: Partial<KindVersion> = {}): KindVersion {
  return {
    model: "claude-opus-5-5",
    prompt_version: "v2",
    by: "model",
    running: true,
    waiting: 0,
    as_proposed: 0,
    changed: 0,
    rejected: 0,
    ...given,
  };
}

// The fourteen kinds in the server's order, each with what it may do alone.
const KINDS: [string, CommandName, Kind["auto"], number | null][] = [
  ["Invoice agent", "record_vendor_invoice", "not_yet", 1],
  [
    "Lender questionnaire agent",
    "finalize_lender_questionnaire",
    "only_proposes",
    0,
  ],
  ["Board report agent", "make_board_packet", "runner_refuses", null],
  ["Close agent", "match_bank_statement", "runner_refuses", null],
  ["Close agent", "record_bank_item", "only_proposes", null],
  ["Close agent", "reconcile_bank_account", "runner_refuses", null],
  ["Close agent", "close_period", "runner_refuses", null],
  ["Inspection agent", "record_inspection_finding", "only_proposes", null],
  ["Inspection agent", "close_violation", "only_proposes", null],
  ["Inspection agent", "make_violation_notice", "only_proposes", null],
  ["Owner reply agent", "finalize_owner_reply", "only_proposes", 0],
  ["Homeowner assistant", "post_assistant_answer", "only_proposes", null],
  [
    "Architectural request agent",
    "record_architectural_decide_by_day",
    "only_proposes",
    null,
  ],
  ["Onboarding agent", "record_association_rules", "only_proposes", null],
];

function kinds(): Kind[] {
  return KINDS.map(([agent, command, auto, changed]) => ({
    agent,
    command,
    auto,
    versions: [kindVersion({ changed })],
    measured: null,
  }));
}

function record(given: {
  checks?: Partial<TrackRecordOut["checks"]>;
  on_auto?: {
    bills?: OnAutoBill[];
    model?: Partial<OnAutoSum>;
    stand_in?: Partial<OnAutoSum>;
  };
  kinds?: Kind[];
}): TrackRecordOut {
  return {
    checks: {
      one_in: 5,
      to_check: [],
      to_check_total: 0,
      to_settle: [],
      to_settle_total: 0,
      versions: [version()],
      books_differ: [],
      books_differ_total: 0,
      ...given.checks,
    },
    on_auto: {
      bills: given.on_auto?.bills ?? [],
      sums: [
        onAutoSum("model", given.on_auto?.model),
        onAutoSum("stand_in", given.on_auto?.stand_in),
      ],
    },
    kinds: given.kinds ?? kinds(),
  };
}

async function draw(body: TrackRecordOut) {
  cleanup();
  queryClient.clear();
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/agent-track-record": () => json(200, body),
  });
  renderAt("/agents/record", <App />);
  await screen.findByText("How often is the Invoice agent right?");
  return await screen.findByRole("main");
}

const counts = (main: HTMLElement) =>
  [...main.querySelectorAll(".record-count")].map((line) => line.textContent);

// protects=A1, "The screens": the page says what the count proves and no more: with nothing checked, that nothing is known; with too few, that they say nothing of the rest; else the server's bound, and always in one paragraph with the number checked, right and wrong;
// fails_when=a bound or "95%" stands in a sentence without its count, one is drawn at 0 or at a bound of 100, one bill reads as several, a bound is worked out by the page, or the first line under "What this rests on" stands at 100;
// no_claim=the figures are the server's, written here as its table gives them; that they are right is `server/agents/tests/test_bound.py`'s.
test("the bound never stands without its count, and nothing checked says so", async () => {
  const cases: [Version, string, string | null][] = [
    [
      version(),
      "0 bills checked. Nothing is known yet about this version of the agent.",
      null,
    ],
    [
      counted(1, 0, 95),
      "1 bill checked. The agent had 1 right and 0 wrong. We can be 95% sure that fewer than 95 in 100 bills like these are wrong.",
      "If 95 in 100 were wrong, a run of checks this good would come up less than 1 time in 20.",
    ],
    [
      counted(1, 1, 100),
      "1 bill checked. The agent had 0 right and 1 wrong. That is too few to say anything about the rest.",
      null,
    ],
    [
      counted(3, 0, 64),
      "3 bills checked. The agent had 3 right and 0 wrong. We can be 95% sure that fewer than 64 in 100 bills like these are wrong.",
      "If 64 in 100 were wrong, a run of checks this good would come up less than 1 time in 20.",
    ],
    [
      counted(59, 0, 5),
      "59 bills checked. The agent had 59 right and 0 wrong. We can be 95% sure that fewer than 5 in 100 bills like these are wrong.",
      "If 5 in 100 were wrong, a run of checks this good would come up less than 1 time in 20.",
    ],
    [
      counted(500, 0, 1),
      "500 bills checked. The agent had 500 right and 0 wrong. We can be 95% sure that fewer than 1 in 100 bills like these are wrong.",
      "If 1 in 100 were wrong, a run of checks this good would come up less than 1 time in 20.",
    ],
  ];
  for (const [running, words, rests] of cases) {
    const main = await draw(record({ checks: { versions: [running] } }));
    expect(counts(main)).toEqual([words]);
    // Nowhere else on the page is anything said to be sure.
    expect(main.textContent?.match(/% sure/g)?.length ?? 0).toBe(
      words.includes("% sure") ? 1 : 0,
    );
    const details = main.querySelector<HTMLDetailsElement>(
      "details.record-rests",
    );
    if (running.checked === 0) {
      expect(details).toBeNull();
      continue;
    }
    expect(details?.open).toBe(false);
    expect(details?.querySelector("summary")?.textContent).toBe(
      "What this rests on",
    );
    const points = [...(details?.querySelectorAll("li") ?? [])].map(
      (point) => point.textContent,
    );
    expect(points).toHaveLength(rests === null ? 4 : 5);
    expect(points[0] === rests).toBe(rests !== null);
    expect(points.at(-4)).toBe(
      "It counts bills, not dollars: one wrong bill of $40,000 weighs the same as one of $40.",
    );
  }
});

// protects=no version's count is taken for another's: the version in use comes first with its own count, also where it has none, and every other stands under its own heading with its own count and the sentence that none of it counts, the stand-in's with the line that it is no AI model;
// fails_when=the counts are added up, the stand-in's bound reads as the agent's, the sentence or the stand-in's line is missing, or a measurement of another version is said to be this one's;
// no_claim=which version is in use is the server's to say.
test("each version has a count of its own, and the stand-in's says nothing of the agent", async () => {
  const standIn = {
    ...counted(3, 1, 87),
    model: "stand-in",
    prompt_version: "stand-in",
    by: "stand_in" as const,
    running: false,
  };
  const measured = {
    on: "2026-11-26",
    model: "claude-opus-5-5",
    prompt_version: "v2",
    right: 500,
    of: 500,
    missed_since: { on: "2026-12-20", prompt_version: "v3" },
  };
  const withMeasured = (given: Kind["measured"]) =>
    kinds().map((kind, place) =>
      place === 0 ? { ...kind, measured: given } : kind,
    );
  let main = await draw(
    record({
      checks: { versions: [version(), standIn] },
      kinds: withMeasured(measured),
    }),
  );
  expect(counts(main)).toEqual([
    "0 bills checked. Nothing is known yet about this version of the agent.",
    "3 bills checked. The agent had 2 right and 1 wrong. We can be 95% sure that fewer than 87 in 100 bills like these are wrong.",
  ]);
  const other = main.querySelector<HTMLElement>(".record-version");
  expect(other?.textContent).toContain("fewer than 87 in 100");
  expect(other?.textContent).toContain(
    "Made by the demo's stand-in, which calls no AI model. It says nothing about the agent.",
  );
  const text = main.textContent ?? "";
  expect(text.indexOf("Nothing is known yet")).toBeLessThan(
    text.indexOf("None of this counts for the version in use."),
  );
  expect(text).toContain(
    "claude-opus-5-5, instructions v2. A new model or new instructions start again at nothing.",
  );
  expect(text).toContain(
    "Before it was used, this version read 500 of 500 made-up emails correctly, on Nov 26, 2026. Made-up emails are more alike than real ones, so this is not part of the count above.",
  );
  expect(text).toContain(
    "A newer wording was measured on Dec 20, 2026 and missed its bar. It is not in use.",
  );

  // A measurement of another version is not this one's, and none is none.
  for (const given of [{ ...measured, prompt_version: "v1" }, null]) {
    main = await draw(record({ kinds: withMeasured(given) }));
    expect(main.textContent).toContain(
      "No passed measurement of this version is on record.",
    );
    expect(main.textContent).not.toContain("500 of 500");
  }
});

// protects=a copy that holds bills an older wording read says so apart: the wording in use starts at nothing and is shown with its own measurement;
// fails_when=the older wording's bills count for the one in use, its count is not under its own heading, or the measurement shown is said of the older one or of another day;
// no_claim=which wording is in use, and which measurement is its own, are the server's.
test("a new wording starts at nothing, and the bills of the older one stand apart", async () => {
  const measured = {
    on: "2026-12-23",
    model: "claude-opus-5-5",
    prompt_version: "v3",
    right: 500,
    of: 500,
    missed_since: null,
  };
  const main = await draw(
    record({
      checks: {
        versions: [
          version({ prompt_version: "v3" }),
          { ...counted(3, 0, 64), running: false },
        ],
      },
      kinds: kinds().map((kind, place) =>
        place === 0 ? { ...kind, measured } : kind,
      ),
    }),
  );
  expect(counts(main)).toEqual([
    "0 bills checked. Nothing is known yet about this version of the agent.",
    "3 bills checked. The agent had 3 right and 0 wrong. We can be 95% sure that fewer than 64 in 100 bills like these are wrong.",
  ]);
  const older = main.querySelector<HTMLElement>(".record-version");
  expect(older?.querySelector("h4")?.textContent).toBe(
    "claude-opus-5-5, instructions v2",
  );
  expect(older?.textContent).toContain("3 bills checked.");
  expect(older?.textContent).not.toContain("500 of 500");
  expect(main.textContent).toContain(
    "claude-opus-5-5, instructions v3. A new model or new instructions start again at nothing.",
  );
  expect(main.textContent).toContain(
    "Before it was used, this version read 500 of 500 made-up emails correctly, on Dec 23, 2026.",
  );
  expect(main.textContent).not.toContain("missed its bar");
});

// protects=what stands behind a count is said where there is something to say: ruled right, turned round, skipped, and the bills whose books are not what now counts, each with its warning;
// fails_when=a line stands at nothing or is missing at something, one reads as several, or the warning not to pay is left out;
// no_claim=the counting is the server's.
test("what stands behind the count is said only where there is something", async () => {
  const bill = {
    email_id: id(2),
    bill_id: id(71),
    subject: "Corrected invoice",
    association: ABBOTT,
    vendor: GREENWAY,
    invoice_number: "CHECK-0003",
    amount_cents: 105000,
    differs: ["amount" as const],
  };
  let main = await draw(
    record({
      checks: {
        versions: [
          {
            ...counted(9, 2, 50),
            ruled_right: 2,
            turned_right: 1,
            turned_wrong: 3,
            skipped: 1,
          },
        ],
        books_differ: [bill],
        books_differ_total: 1,
      },
    }),
  );
  for (const words of [
    "In 2 of these the two differed, and a person said the agent's answer was right.",
    'In 1 a second person took back a "wrong" that the first had given the agent. In 3 a second person found the agent wrong where the first had not. The second ruling counts.',
    "1 was decided without the check. It counts as wrong.",
    "1 bill in the books is not what the ruling that counts says.",
    "The bill in the books is not the answer that now counts. Do not approve it for payment.",
    "Greenway Lawn Care · CHECK-0003 · 1,050.00, Abbott Townhomes. What differs: Amount.",
  ]) {
    expect(main.textContent).toContain(words);
  }
  expect(
    within(main)
      .getByRole("link", { name: "Corrected invoice" })
      .getAttribute("href"),
  ).toBe(`/invoices/${id(2)}`);

  main = await draw(
    record({
      checks: {
        versions: [{ ...counted(9, 2, 50), skipped: 2 }],
        books_differ: [bill],
        books_differ_total: 60,
      },
    }),
  );
  expect(main.textContent).toContain(
    "2 were decided without the check. Each counts as wrong.",
  );
  expect(main.textContent).toContain(
    "60 bills in the books are not what the ruling that counts says.",
  );
  expect(main.textContent).toContain("and 59 more");
  expect(main.textContent).not.toContain("In 0");
  expect(main.textContent).not.toContain("The second ruling counts.");
});

// protects=the blind check on this page: an email to check is named by its subject and its day alone, leads to the inbox, and the count is of all of them and not of those drawn;
// fails_when=anything but the subject and the day is drawn of a covered email, the link leads elsewhere, or a list of fifty hides that there are more;
// no_claim=that the server sends nothing else of such an email is its own tests'.
test("what is to check and to settle is listed by its email alone", async () => {
  const main = await draw(
    record({
      checks: {
        to_check: [
          { email_id: id(1), subject: "", received_date: "2025-03-10" },
          {
            email_id: id(2),
            subject: "Invoice 2",
            received_date: "2025-03-11",
          },
        ],
        to_check_total: 7,
        to_settle: [
          {
            email_id: id(3),
            subject: "Invoice 3",
            received_date: "2025-03-12",
          },
        ],
        to_settle_total: 1,
      },
    }),
  );
  expect(
    [...main.querySelectorAll(".record-todo")].map((list) => list.textContent),
  ).toEqual([
    "7 to check(no subject)received Mar 10, 2025Invoice 2received Mar 11, 2025and 5 more",
    "1 to settleInvoice 3received Mar 12, 2025",
  ]);
  expect(
    within(main).getByRole("link", { name: "Invoice 2" }).getAttribute("href"),
  ).toBe(`/invoices/${id(2)}`);
});

// protects=the second part of the page: what people found wrong is a list with what was wrong, who found it and when, with its number and its sum, and is said to be no rate;
// fails_when=a cause is not told apart from another, a rejection with no reason says nothing, the sum is the drawn rows' and not the server's, one bill reads as several, a bill that was recorded is said to have been stopped, one that was then ruled right is counted as wrong, what the stand-in read is added to what a model read, or the last sentence is missing;
// no_claim=which bills are on the list is the server's to say.
test("what would have gone wrong is a list, and not a rate", async () => {
  const bill = (number: number, given: Partial<OnAutoBill>): OnAutoBill => ({
    email_id: id(number),
    subject: `Invoice ${number}`,
    vendor: GREENWAY,
    association: ABBOTT,
    amount_cents: 125000,
    why: "found_wrong",
    fields: [],
    reason: null,
    by: "person1@example.com",
    on: "2026-12-22",
    made_by: "model",
    model: "claude-opus-5-5",
    prompt_version: "v2",
    ...given,
  });
  let main = await draw(
    record({
      on_auto: {
        bills: [
          bill(1, { fields: ["amount"], made_by: "stand_in" }),
          bill(2, { why: "turned_down" }),
          bill(3, { why: "turned_down", reason: "Paid already" }),
          bill(4, {
            why: "reported",
            fields: ["vendor"],
            reason: "Not theirs",
          }),
          bill(5, { why: "reported", reason: "Wrong year" }),
          bill(6, {
            why: "turned_down_then_right",
            reason: "The check found it wrong",
          }),
          bill(7, { why: "turned_down_then_right" }),
        ],
        model: {
          total: 6,
          total_cents: 750000,
          reported: 2,
          reported_cents: 250000,
          then_right: 2,
          then_right_cents: 200000,
          refused_anyway: 2,
        },
        stand_in: { total: 1, total_cents: 125000 },
      },
    }),
  );
  const table = main.querySelector<HTMLTableElement>("table.record-wrong");
  expect(
    [...(table?.tBodies[0]?.rows ?? [])].map(
      (row) => row.cells[4]?.textContent,
    ),
  ).toEqual([
    "Found wrong in a check: Amount",
    "Turned down. No reason was given",
    "Turned down: Paid already",
    "Reported later: Vendor. Not theirs",
    "Reported later: Wrong year",
    "Turned down: The check found it wrong. Then ruled right by another person",
    "Turned down, then ruled right by another person",
  ]);
  // The stand-in's row says whose it is, and no other does.
  expect(
    [...(table?.tBodies[0]?.rows ?? [])].map((row) =>
      row.textContent?.includes("By the demo's stand-in"),
    ),
  ).toEqual([true, false, false, false, false, false, false]);
  expect(
    [...(table?.tBodies[0]?.rows[1]?.cells ?? [])].map(
      (cell) => cell.textContent,
    ),
  ).toEqual([
    "Invoice 2",
    GREENWAY.name,
    ABBOTT.name,
    "1,250.00",
    "Turned down. No reason was given",
    "person1@example.com",
    "Dec 22, 2026",
  ]);
  for (const words of [
    "6 bills, $7,500.00 in all, were turned down or found wrong. Had nobody looked, 4 of them would have been recorded.",
    "2, $2,500.00 in all, were recorded, and the mistakes were reported later.",
    "2 more, $2,000.00 in all, were turned down, and another person then ruled that the agent's answers were right.",
    "2 more would have been refused by the books, since that vendor's invoice number was already recorded.",
    "This is a list of what people found, and not a rate.",
    // Of the nine there are, seven are drawn.
    "and 2 more",
  ]) {
    expect(main.textContent).toContain(words);
  }
  expect(main.querySelector(".record-stand-in")?.textContent).toBe(
    "The demo's stand-inMade by the demo's stand-in, which calls no AI model. It says nothing about the agent.1 bill, of $1,250.00, was turned down or found wrong. Had nobody looked, it would have been recorded.",
  );

  // Bills that were all recorded, and found wrong later.
  main = await draw(
    record({
      on_auto: {
        bills: [bill(5, { why: "reported", reason: "Wrong year" })],
        model: {
          total: 1,
          total_cents: 125000,
          reported: 1,
          reported_cents: 125000,
        },
      },
    }),
  );
  expect(main.textContent).toContain(
    "1 bill, of $1,250.00, was turned down or found wrong.1, of $1,250.00, was recorded, and the mistake was reported later.",
  );
  expect(main.textContent).not.toContain("Had nobody looked");
  expect(main.querySelector(".record-stand-in")).toBeNull();

  main = await draw(record({}));
  expect(main.textContent).toContain(
    "No bill of the Invoice agent was turned down or found wrong.",
  );
  expect(main.textContent).toContain(
    "This is a list of what people found, and not a rate.",
  );
  expect(main.querySelector("table.record-wrong")).toBeNull();
});

// protects=approvals are shown last, folded, and never as proof: fourteen kinds by their commands' phrases, each with its counts over every version of a model, what the stand-in proposed in a row of its own, what the record cannot tell said so, and that none can act alone;
// fails_when=the part is open when the page opens or stands before the others, its sentence is missing, a kind reads as the code names it, an unknown is drawn as 0, a version's count is left out, the stand-in's are added to a model's or its line stands on a model's row, or a kind is said to act alone;
// no_claim=the counts are the server's.
test("what became of the proposals stands last, folded, and is no proof", async () => {
  const given = kinds();
  given[0] = {
    ...(given[0] as Kind),
    versions: [
      kindVersion({ waiting: 1, as_proposed: 4, changed: 1, rejected: 2 }),
      kindVersion({
        prompt_version: "v1",
        running: false,
        as_proposed: 36,
        rejected: 1,
      }),
      kindVersion({
        model: "stand-in",
        prompt_version: "stand-in",
        by: "stand_in",
        running: false,
        waiting: 3,
        as_proposed: 1,
        changed: 1,
        rejected: 0,
      }),
    ],
  };
  given[1] = { ...(given[1] as Kind), versions: [] };
  const main = await draw(record({ kinds: given }));
  const parts = [...main.querySelectorAll(".record-card")];
  const last = parts.at(-1) as HTMLDetailsElement;
  expect(parts).toHaveLength(3);
  expect(last.tagName).toBe("DETAILS");
  expect(last.open).toBe(false);
  expect(last.textContent).toContain(
    "An approval says that a person pressed Approve. It is not proof that the agent was right.",
  );
  const rows = [...(last.querySelector("tbody")?.rows ?? [])].map((row) =>
    [...row.cells].map((cell) => cell.textContent),
  );
  expect(rows).toHaveLength(15);
  expect(rows.shift()).toEqual([
    "Record a billInvoice agent",
    "40",
    "1",
    "3",
    "1",
    "No: this agent only proposes in this version",
  ]);
  expect(rows[0]).toEqual([
    "Record a billInvoice agentMade by the demo's stand-in, which calls no AI model. It says nothing about the agent.",
    "1",
    "1",
    "0",
    "3",
    "No: this agent only proposes in this version",
  ]);
  expect(rows[1]).toEqual([
    "Finalize a lender questionnaireLender questionnaire agent",
    "0",
    "0",
    "0",
    "0",
    "No: a person must decide this",
  ]);
  expect(rows[2]?.[2]).toBe("The record cannot tell");
  for (const [place, [agent, command]] of KINDS.entries()) {
    expect(rows[place]?.[0]).toContain(
      `${COMMAND_PHRASES[command].proposed}${agent}`,
    );
    expect(rows[place]?.[5]).toMatch(/^No: /);
  }
  expect(main.textContent).not.toContain("_");
});

// protects=the way to the page and back, and its failure: the Agents page links to it, it links back, and a reading that failed can be asked again;
// fails_when=the page has no way back, or a failure shows a count;
// no_claim=nothing.
test("a failed reading says so and shows no count", async () => {
  queryClient.clear();
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/agent-track-record": () => json(500, {}),
  });
  renderAt("/agents/record", <App />);
  expect(
    await screen.findByText(/Could not load the track record/),
  ).toBeTruthy();
  const main = screen.getByRole("main");
  expect(within(main).getByRole("button", { name: "Try again" })).toBeTruthy();
  expect(main.textContent).not.toContain("checked");
  expect(
    within(main).getByRole("link", { name: "Agents" }).getAttribute("href"),
  ).toBe("/agents");
});

// protects=a reading that was had stays on the page while a later one fails, with the failure above it;
// fails_when=the counts go from the page, or nothing says that they could not be read again;
// no_claim=nothing.
test("a failed second reading keeps what the page had", async () => {
  queryClient.clear();
  let down = false;
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/agent-track-record": () =>
      down
        ? json(500, {})
        : json(200, record({ checks: { versions: [counted(59, 0, 5)] } })),
  });
  renderAt("/agents/record", <App />);
  await screen.findByText(
    "59 bills checked. The agent had 59 right and 0 wrong.",
  );
  down = true;
  await queryClient.invalidateQueries({ queryKey: ["agent-track-record"] });
  const alert = await screen.findByText(/Could not load the track record/);
  const count = screen.getByText(
    "59 bills checked. The agent had 59 right and 0 wrong.",
  );
  expect(
    alert.compareDocumentPosition(count) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
});
