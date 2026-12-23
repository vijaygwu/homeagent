// The card "Found in the documents" of an open request
// (docs/specs/m4-8-architectural-request-agent.md, "The card"): what it says
// in each state, who is offered what, the day it proposes with the calls
// that approve, replace and dismiss it, and the text it fills in. Its
// sentences are held letter for letter by `foundWords.test.ts`.
import { cleanup, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import type {
  ArchitecturalReading,
  Detail,
  Outcome,
  Proposal,
} from "./reading";
import {
  ABBOTT,
  APPROVE_PATH,
  address,
  button,
  DAY_PATH,
  DECIDE_PATH,
  DOCUMENT_ID,
  detail,
  executed,
  field,
  fill,
  fillDecision,
  goOn,
  holdWaiting,
  NEEDS_PERSON,
  noAnswer,
  open,
  PROPOSAL_ID,
  pane,
  paneButtons,
  proposal,
  REJECT_PATH,
  ROLES,
  reading,
  record,
  refusal,
  row,
  saidWaitingChanged,
  sentTo,
  server,
  source,
  staff,
  whatWasDecided,
  words,
} from "./support";

vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const FIRST_LINE =
  "Read by software from Abbott Townhomes's documents. It does not say whether to approve.";
const PROPOSED =
  "Decide by Jan 18, 2027. That is 45 days from Dec 4, 2026, the earliest day it can have been sent. If the request became complete later, record a later day.";
const NO_LONGER_NEEDED = "This proposed day is no longer needed.";
const ASK_TEXT =
  "Please send your request again and name the colors and the materials you want to use. The association's rules ask for them. They also ask for plans. If you have not given these to Alder Management, please do.";
const DAY_STILL_WAITS =
  "The day was recorded. The proposed day still waits: dismiss it.";
const DECISION_STILL_WAITS =
  "The decision was recorded. The proposed day still waits: dismiss it.";

/** A request that waits with every part found, or with what a test gives. */
function waiting(given: Partial<ArchitecturalReading> = {}): Detail {
  return detail(row(1), { reading: reading(given) });
}

/** The same once a day stands, its proposal as given. */
function withDay(day: string, status: Proposal["status"]): Detail {
  return detail(row(1, "waiting", { decide_by: day }), {
    reading: reading({ proposal: proposal({ status }) }),
  });
}

/** The same once it was decided. */
function decided(outcome: Detail["status"], status: Proposal["status"]) {
  return detail(row(1, outcome), {
    reading: reading({ proposal: proposal({ status }) }),
  });
}

function card(): HTMLElement {
  return pane().querySelector(".architectural-found") as HTMLElement;
}

function cardButtons(): (string | null)[] {
  return Array.from(card().querySelectorAll("button")).map(
    (one) => one.textContent,
  );
}

/** What each part of the card says, without its quotation, its link and its
 * buttons. */
function sentences(): string[][] {
  return Array.from(card().querySelectorAll(".architectural-finding")).map(
    (part) =>
      Array.from(part.querySelectorAll(".architectural-line, .pill")).map(
        (line) => line.textContent ?? "",
      ),
  );
}

function dayForm(): Element | null {
  return pane().querySelector(".architectural-day-form");
}

function again() {
  cleanup();
  queryClient.clear();
}

async function show(shown: Detail, role: (typeof ROLES)[number] = "manager") {
  const stubbed = server(shown, noAnswer);
  await open(staff(role), shown);
  return stubbed;
}

/** The commands that were sent, in their order. */
function commands(calls: Request[]): string[] {
  return calls
    .filter((call) => call.method === "POST")
    .map((call) => new URL(call.url).pathname);
}

// --- What the card says ------------------------------------------------------

// protects=M4-8, "The card", criteria 11 and 16: the card stands between the owner's text and Decide by, says who read what, and gives each of the four parts its sentence, its quotation behind a line and its section as a link, a replaced one marked; whatever holds a tag is shown as text;
// fails_when=a part, a quotation or a link is missing, leads elsewhere or stands in another order, a replaced section is not marked or another is, or a tag becomes markup;
// no_claim=the answers are stubbed; what is read and checked is the server's.
test("each part stands on its sentence and its section", async () => {
  const shown = waiting({
    limit: {
      source: source("7.1", "Within <b>45</b> days.", {
        heading: "Review <i>of</i> Requests",
        replaced: true,
      }),
      days: 45,
    },
  });
  await show(shown, "read_only");
  expect(card().querySelector("h3")?.textContent).toBe(
    "Found in the documents",
  );
  const parts = Array.from(pane().querySelectorAll("section, div"));
  const at = (name: string) =>
    parts.findIndex((part) => part.classList.contains(name));
  expect(at("architectural-text")).toBeLessThan(at("architectural-found"));
  expect(at("architectural-found")).toBeLessThan(at("architectural-day"));
  expect(card().textContent).toContain(FIRST_LINE);
  expect(sentences()).toEqual([
    [
      "The association has 45 days to decide.",
      "An amendment has replaced this section since.",
      PROPOSED,
    ],
    ["If nobody answers in time, the request counts as denied."],
    [
      "The rules ask for the colors and the materials. The request does not name them.",
      "They also ask for plans. Check whether the company has them.",
    ],
    ["The owner looks after this part of the home."],
  ]);
  expect(
    Array.from(card().querySelectorAll("blockquote")).map(
      (quote) => quote.textContent,
    ),
  ).toEqual([
    "Within <b>45</b> days.",
    "A request not answered is treated as denied.",
    "Send plans, colors and materials.",
    "The owner maintains the patio.",
  ]);
  const at7 = `/associations/${ABBOTT.id}/documents/${DOCUMENT_ID}#s-7`;
  expect(
    Array.from(card().querySelectorAll("a")).map((link) => [
      link.textContent,
      link.getAttribute("href"),
    ]),
  ).toEqual([
    [
      "Declaration of Abbott, section 7.1, Review <i>of</i> Requests",
      `${at7}.1`,
    ],
    [
      "Declaration of Abbott, section 7.2, Requests Left Unanswered",
      `${at7}.2`,
    ],
    ["Rules of Abbott, section 7, Architectural Requests", at7],
    [
      "Declaration of Abbott, section 5.4, Balconies and Patios",
      `/associations/${ABBOTT.id}/documents/${DOCUMENT_ID}#s-5.4`,
    ],
  ]);
  expect(card().querySelector("b, i")).toBeNull();
});

// protects=M4-8, "The words of each part", criteria 6, 7 and 11: a part with no day or no meaning shows its sentence all the same, one that was not found says so where the spec has words for it and is left out where it has none, and a rule that asks for files alone names no colors and no materials;
// fails_when=a sentence is another state's, a part that was not found is drawn with a quotation, something is called missing of a request that was not read, or "Ask for these" stands where nothing is missing;
// no_claim=which state a reading has is the server's.
test("the other states of the four parts", async () => {
  const rule = source("7", "Send drawings and samples.");
  await show(
    waiting({
      limit: { source: source("7.1", "Within 10 business days."), days: null },
      silence: {
        source: source("7.2", "It is not deemed."),
        means: "other",
        unconfirmed: false,
      },
      asked: [{ source: rule, things: ["drawings", "samples"] }],
      missing: [],
      by_hand: ["drawings", "samples"],
      upkeep: null,
      proposal: null,
    }),
  );
  expect(sentences()).toEqual([
    [
      "The documents set a time to decide, and no day was worked out from it. Read the sentence and record the day.",
    ],
    ["The documents say what happens when nobody answers. Read the sentence."],
    [
      "The rules ask for drawings and samples. Check whether the company has them.",
    ],
  ]);
  expect(card().querySelectorAll("blockquote")).toHaveLength(3);
  expect(card().textContent).not.toMatch(/color|material/);
  expect(cardButtons()).toEqual([]);
  // With no proposed day the day's form stands open, as before.
  expect(dayForm()).not.toBeNull();
  again();

  await show(
    waiting({
      limit: null,
      silence: null,
      asked: [],
      missing: [],
      by_hand: [],
      upkeep: null,
      proposal: null,
    }),
  );
  expect(sentences()).toEqual([
    ["No time limit was found. Look for it in the documents."],
    ["Nothing was found on what happens when nobody answers."],
  ]);
  expect(card().querySelector("blockquote")).toBeNull();
  await userEvent.click(
    within(card()).getByRole("link", { name: "Look for it in the documents." }),
  );
  expect(document.activeElement?.textContent).toBe("What the documents say");
  expect(address()).toContain("#documents-say");
  again();

  for (const [given, says] of [
    [
      { given_read: false, missing: [] },
      "The rules ask for the colors and the materials. The request was not read for them.",
    ],
    [
      { missing: [] },
      "The rules ask for the colors and the materials. The request names what applies to it.",
    ],
  ] as [Partial<ArchitecturalReading>, string][]) {
    await show(
      waiting({
        ...given,
        silence: {
          source: source("7.2", "It is deemed approved."),
          means: "approved",
          unconfirmed: false,
        },
      }),
    );
    expect(sentences()[1]).toEqual([
      "If nobody answers in time, the request counts as approved.",
    ]);
    expect(sentences()[2]).toEqual([
      says,
      "They also ask for plans. Check whether the company has them.",
    ]);
    expect(cardButtons()).not.toContain("Ask for these");
    again();
  }
});

// protects=M4-8, "The words of each part", the founder's approval of 2026-12-22: a meaning of silence the strict rule cannot tell stands with the mark "Unconfirmed: read the sentence" right after it and its sentence right after the mark, for either meaning, and a confirmed one has no mark;
// fails_when=the mark is missing, reworded, of another colour or away from the sentence, stands on a confirmed meaning or on another part, or the sentence is left out;
// no_claim=which meaning is unconfirmed is the server's to say.
test("a meaning the rule could not tell is marked beside its sentence", async () => {
  const quotation = "An application the panel sits on carries by default.";
  for (const means of ["approved", "denied"] as const) {
    for (const unconfirmed of [true, false]) {
      await show(
        waiting({
          silence: { source: source("7.2", quotation), means, unconfirmed },
        }),
        "read_only",
      );
      const part = card().querySelectorAll(".architectural-finding")[1];
      const drawn = Array.from(part?.children ?? []).slice(0, -1);
      expect(drawn.map((one) => [one.className, one.textContent])).toEqual([
        [
          "architectural-line",
          `If nobody answers in time, the request counts as ${means}.`,
        ],
        ...(unconfirmed
          ? [["pill amber", "Unconfirmed: read the sentence"]]
          : []),
        ["architectural-quote", quotation],
      ]);
      expect(card().textContent?.match(/Unconfirmed/g) ?? []).toHaveLength(
        unconfirmed ? 1 : 0,
      );
      again();
    }
  }
});

// protects=M4-8, "The card as a whole, by state", criterion 11: a request with no reading, and one that needs a person, say so and lead to the documents, and hold no part and no button; the day's form stands open;
// fails_when=either claims to have been read, a part is drawn for it, its reason is shown here, or no day can be recorded;
// no_claim=why a request was not read is on the run's own page.
test("a request that was not read says so", async () => {
  for (const [given, says] of [
    [null, "Nothing has been read for this request. Look in the documents."],
    [
      NEEDS_PERSON,
      "The documents were not read for this request. Look for the limit yourself.",
    ],
  ] as [ArchitecturalReading | null, string][]) {
    await show(detail(row(1), { reading: given }));
    expect(card().textContent).toBe(`Found in the documents${says}`);
    expect(card().querySelectorAll("a")).toHaveLength(1);
    expect(cardButtons()).toEqual([]);
    expect(dayForm()).not.toBeNull();
    again();
  }
});

// protects=M4-8, "The proposed day, by state", and criteria 11 and 12: each state has its sentence and its buttons, which an admin and a manager alone are offered; a day before the reader's own is marked; and while a day waits for a request with none the day's form is closed;
// fails_when=a state has other words or buttons, a reader or an accountant is offered one, a day of today is marked, the page shows two forms for a day, or an approved day stands in the card too;
// no_claim=that the server refuses a role is the server's test.
test("the proposed day in each state, for each role", async () => {
  const three = ["Record this day", "Record another day", "Dismiss"];
  const day = (given: Partial<Proposal>) =>
    waiting({ proposal: proposal(given) });
  const states: [Detail, string[], string[], boolean][] = [
    [day({}), [PROPOSED], three, false],
    [
      day({ day: "2026-12-15", counted_from: "2026-12-04" }),
      [PROPOSED.replace("Jan 18, 2027", "Dec 15, 2026").replace("45", "11")],
      three,
      false,
    ],
    [
      day({ day: "2026-12-14", counted_from: "2026-12-04" }),
      [
        PROPOSED.replace("Jan 18, 2027", "Dec 14, 2026").replace("45", "10"),
        "Overdue",
      ],
      three,
      false,
    ],
    [withDay("2027-01-10", "pending"), [NO_LONGER_NEEDED], ["Dismiss"], false],
    [decided("denied", "pending"), [NO_LONGER_NEEDED], ["Dismiss"], false],
    [withDay("2027-01-18", "approved"), [], [], false],
    [
      day({ status: "rejected" }),
      ["The proposed day was dismissed."],
      [],
      true,
    ],
    [waiting({ proposal: null }), [], [], true],
  ];
  for (const role of ROLES) {
    const acts = role === "admin" || role === "manager";
    for (const [shown, says, offered, hasForm] of states) {
      await show(shown, role);
      expect(sentences()[0]?.slice(1), role).toEqual(says);
      const asks = shown.status === "waiting" ? ["Ask for these"] : [];
      expect(cardButtons(), role).toEqual(acts ? [...offered, ...asks] : []);
      expect(dayForm() !== null, role).toBe(acts && hasForm);
      if (!acts) {
        expect(paneButtons(), role).toEqual(["Search"]);
      }
      again();
    }
  }
});

// --- The day it proposes -----------------------------------------------------

// protects=M4-8, "The proposed day", and criterion 8: "Record this day" sends `approve_proposal` once under a key of the person, the command and the request; the day then stands under Decide by and not in the card, and the count of what waits is asked again, once;
// fails_when=a second press sends again, another command or proposal is sent, the day stands in both places or in none, or the count is left as it was;
// no_claim=requests are stubbed.
test("Record this day approves the proposal, once", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let release: (response: Response) => void = () => {};
  const { calls, state } = server(
    waiting(),
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  const user = staff("manager");
  await open(user, state.current);
  holdWaiting();
  const press = button("Record this day");
  await userEvent.click(press);
  await userEvent.click(press);
  await userEvent.click(button("Dismiss"));
  expect(press.disabled).toBe(true);
  const payload = { proposal_id: PROPOSAL_ID };
  expect(commands(calls)).toEqual([APPROVE_PATH]);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        {
          userId: user.id,
          command: "approve_proposal",
          rowId: state.current.id,
        },
        payload,
      ),
      payload,
    },
  ]);
  state.current = withDay("2027-01-18", "approved");
  release(executed({ status: "approved" }));
  await waitFor(() =>
    expect(pane().querySelector(".architectural-day-stands")?.textContent).toBe(
      "Jan 18, 2027",
    ),
  );
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { level: 2 }),
    ),
  );
  expect(card().textContent).not.toContain("Decide by");
  expect(within(pane()).queryByRole("alert")).toBeNull();
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-8, "One day form" and "No proposal is left behind", criterion 8: "Record another day" opens the one form and Cancel gives the keyboard back; the day is then sent, and after it the rejection of the proposed day with its reason, each once, and the count is asked again, once;
// fails_when=the form stands open at once, Cancel sends or loses the keyboard, the rejection is left out, goes first or has another reason, or a double press sends either twice;
// no_claim=requests are stubbed.
test("another day is recorded, and the proposed one is then rejected", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { calls, state } = server(waiting(), (path) => {
    state.current = withDay(
      "2027-02-01",
      path === DAY_PATH ? "pending" : "rejected",
    );
    return executed({});
  });
  await open(staff("admin"), state.current);
  expect(dayForm()).toBeNull();
  await userEvent.click(button("Record another day"));
  expect(document.activeElement).toBe(field("Day to decide by"));
  await userEvent.click(
    within(dayForm() as HTMLElement).getByRole("button", { name: "Cancel" }),
  );
  expect(dayForm()).toBeNull();
  expect(document.activeElement).toBe(button("Record another day"));
  expect(commands(calls)).toEqual([]);

  await userEvent.click(button("Record another day"));
  fill(field("Day to decide by"), "2027-02-01");
  await userEvent.dblClick(button("Record the day"));
  await waitFor(() =>
    expect(pane().querySelector(".architectural-day-stands")?.textContent).toBe(
      "Feb 1, 2027",
    ),
  );
  expect(commands(calls)).toEqual([DAY_PATH, REJECT_PATH]);
  expect((await sentTo(calls, REJECT_PATH))[0]?.payload).toEqual({
    proposal_id: PROPOSAL_ID,
    reason: "A person recorded another day.",
  });
  expect(sentences()[0]).toContain("The proposed day was dismissed.");
  expect(within(pane()).queryByRole("alert")).toBeNull();
  await waitFor(() => expect(saidWaitingChanged(said)).toBe(1));
});

// protects=M4-8 criterion 8: after each of the five outcomes the proposed day is rejected with its reason, once the decision was carried out; a decision that was refused rejects nothing;
// fails_when=an outcome leaves the proposed day waiting, the rejection goes first or after a refusal, its reason is another, or the count is said to have changed twice;
// no_claim=requests are stubbed.
test.each([
  "approved",
  "approved_with_conditions",
  "denied",
  "more_information",
  "closed",
] as const)(
  "a request that is %s rejects its proposed day",
  async (outcome) => {
    const said = vi.spyOn(queryClient, "invalidateQueries");
    said.mockClear();
    let refuses = true;
    const { calls, state } = server(waiting(), (path) => {
      if (refuses) {
        return refusal(500, "internal_error");
      }
      state.current = decided(
        outcome,
        path === DECIDE_PATH ? "pending" : "rejected",
      );
      return executed({});
    });
    await open(staff("manager"), state.current);
    await userEvent.click(button("Record what was decided"));
    if (outcome === "more_information" || outcome === "closed") {
      fill(whatWasDecided(), outcome);
      fill(
        words(outcome === "closed" ? "Reason" : "What is needed"),
        "A text.",
      );
    } else {
      await fillDecision(
        outcome,
        outcome === "approved" ? undefined : "A text.",
      );
    }
    await goOn();
    await userEvent.click(button("Record it"));
    await within(pane()).findByRole("alert");
    expect(commands(calls)).toEqual([DECIDE_PATH]);

    refuses = false;
    await userEvent.click(button("Record it"));
    await waitFor(() =>
      expect(pane().querySelector(".architectural-records")).not.toBeNull(),
    );
    expect(commands(calls)).toEqual([DECIDE_PATH, DECIDE_PATH, REJECT_PATH]);
    expect((await sentTo(calls, REJECT_PATH))[0]?.payload).toEqual({
      proposal_id: PROPOSAL_ID,
      reason: "The request was decided.",
    });
    expect(sentences()[0]).toContain("The proposed day was dismissed.");
    expect(within(pane()).queryByRole("alert")).toBeNull();
    expect(saidWaitingChanged(said)).toBe(1);
  },
);

// protects=M4-8, "The card as a whole": a correction to "Nothing was decided" puts the request back with its proposed day, and rejects nothing;
// fails_when=the proposed day is rejected with it, or its buttons do not come back;
// no_claim=requests are stubbed.
test("a request that is put back keeps its proposed day", async () => {
  const { calls, state } = server(decided("closed", "pending"), () => {
    const back = record(2, {
      outcome: "not_decided" as Outcome,
      replaces_id: record(1).id,
    });
    state.current = {
      ...waiting(),
      records: [back],
      standing_id: back.id,
    };
    return executed({});
  });
  await open(staff("manager"), state.current);
  await userEvent.click(button("Correct this"));
  fill(whatWasDecided(), "not_decided");
  await goOn();
  await userEvent.click(button("Record it"));
  await waitFor(() => expect(button("Record this day")).toBeTruthy());
  expect(commands(calls)).toEqual([DECIDE_PATH]);
  expect(sentences()[0]).toContain(PROPOSED);
});

// protects=M4-8 criterion 8, "Where the second call fails": the first call stands, the pane says that the proposed day still waits, and "Dismiss" ends it with its own reason and takes the words away, after a refusal and after no answer; the count beside Work is asked again though the rejection failed, since it may have been carried out;
// fails_when=the failure reads as if nothing was recorded, the pane says nothing, "Dismiss" is not there, sends another reason or leaves the words, or the count is left as it was;
// no_claim=requests are stubbed.
test("a second call that fails is said, and Dismiss ends it", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  for (const [first, fails, says] of [
    [DAY_PATH, () => refusal(500, "internal_error"), DAY_STILL_WAITS],
    [DAY_PATH, noAnswer, DAY_STILL_WAITS],
    [DECIDE_PATH, noAnswer, DECISION_STILL_WAITS],
  ] as [string, () => Response, string][]) {
    said.mockClear();
    let failing = true;
    const after = (status: Proposal["status"]) =>
      first === DAY_PATH
        ? withDay("2027-02-01", status)
        : decided("closed", status);
    const { calls, state } = server(waiting(), (path) => {
      if (path === REJECT_PATH && failing) {
        return fails();
      }
      state.current = after(path === first ? "pending" : "rejected");
      return executed({});
    });
    await open(staff("manager"), state.current);
    if (first === DAY_PATH) {
      await userEvent.click(button("Record another day"));
      fill(field("Day to decide by"), "2027-02-01");
      await userEvent.click(button("Record the day"));
    } else {
      await userEvent.click(button("Record what was decided"));
      fill(whatWasDecided(), "closed");
      fill(words("Reason"), "A text.");
      await goOn();
      await userEvent.click(button("Record it"));
    }
    await waitFor(() =>
      expect(within(card()).getByRole("alert").textContent).toBe(says),
    );
    expect(sentences()[0]).toContain(NO_LONGER_NEEDED);
    expect(pane().textContent).toContain(
      first === DAY_PATH ? "Feb 1, 2027" : "What was recorded",
    );
    expect(saidWaitingChanged(said)).toBe(1);
    failing = false;
    await waitFor(() => expect(button("Dismiss").disabled).toBe(false));
    await userEvent.click(button("Dismiss"));
    await waitFor(() =>
      expect(sentences()[0]).toContain("The proposed day was dismissed."),
    );
    expect(within(pane()).queryByRole("alert")).toBeNull();
    expect(commands(calls)).toEqual([first, REJECT_PATH, REJECT_PATH]);
    expect((await sentTo(calls, REJECT_PATH))[1]?.payload).toEqual({
      proposal_id: PROPOSAL_ID,
      reason: "A person dismissed the proposed day.",
    });
    again();
  }
});

// protects=M4-8, "No proposal is left behind", and criterion 9: each refusal of the proposed day has its own words, after which the request is read again; what was typed in the decision's form stays where the request still waits, and the count beside Work is asked again, once;
// fails_when=a code reads as a failure to save, the card stays as it was, a day recorded meanwhile is not shown, a typed text is lost, or the count is left as it was;
// no_claim=requests are stubbed: that the day is not replaced is the server's test.
test("a refused press on the proposed day says why", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  for (const [code, after, says, stays] of [
    [
      "day_recorded_meanwhile",
      withDay("2027-02-01", "pending"),
      "Somebody recorded a day in the meantime. That day stands.",
      true,
    ],
    [
      "proposal_not_pending",
      waiting({ proposal: proposal({ status: "rejected" }) }),
      "Somebody has already dealt with this proposed day.",
      true,
    ],
    [
      "already_decided",
      decided("closed", "pending"),
      "Somebody has already recorded something on this request.",
      false,
    ],
  ] as [string, Detail, string, boolean][]) {
    said.mockClear();
    const { state } = server(waiting(), () => {
      state.current = after;
      return refusal(409, code);
    });
    await open(staff("manager"), state.current);
    await userEvent.click(button("Record what was decided"));
    fill(whatWasDecided(), "closed");
    fill(words("Reason"), "A typed text.");
    await userEvent.click(button("Record this day"));
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent).toBe(says),
    );
    expect(
      within(pane()).queryByRole("button", { name: "Record this day" }),
      code,
    ).toBeNull();
    expect(saidWaitingChanged(said), code).toBe(1);
    if (stays) {
      expect(words("Reason").value).toBe("A typed text.");
    } else {
      expect(pane().querySelector(".architectural-typed")?.textContent).toBe(
        "A typed text.",
      );
    }
    again();
  }
  for (const [status, says] of [
    [403, "Your role cannot do this."],
    [500, "Could not save. Try again."],
  ] as const) {
    server(waiting(), () => refusal(status, "other"));
    await open(staff("manager"), waiting());
    await userEvent.click(button("Dismiss"));
    await waitFor(() =>
      expect(within(card()).getByRole("alert").textContent).toBe(says),
    );
    expect(button("Record this day").disabled).toBe(false);
    again();
  }
});

// protects=M4-8 and M2-3, "What each refusal says", no answer: nothing more is sent before the request was read; the day was then recorded after all, or it was not and can be pressed again under its first key; and a day by hand that turns out recorded says that the proposed one still waits;
// fails_when=a press goes out before the request was read, a day that stands is offered again, a new key is made, or the rejection that was never sent is not spoken of;
// no_claim=requests are stubbed.
test("a press with no answer is looked for before anything else is sent", async () => {
  const { calls, state } = server(waiting(), noAnswer);
  await open(staff("manager"), state.current);
  state.readFails = true;
  await userEvent.click(button("Record this day"));
  await waitFor(() =>
    expect(within(card()).getByRole("alert").textContent).toContain(
      "The result is not known. The request could not be fetched again.",
    ),
  );
  for (const name of [
    "Record this day",
    "Record another day",
    "Dismiss",
    "Ask for these",
  ]) {
    expect(button(name).disabled, name).toBe(true);
  }
  state.readFails = false;
  await userEvent.click(button("Fetch the request again"));
  await waitFor(() =>
    expect(within(card()).getByRole("alert").textContent).toBe(
      "The result is not known. The request has been fetched again.",
    ),
  );
  state.current = withDay("2027-01-18", "approved");
  await userEvent.click(button("Record this day"));
  await waitFor(() =>
    expect(pane().querySelector(".architectural-day-stands")?.textContent).toBe(
      "Jan 18, 2027",
    ),
  );
  await waitFor(() => expect(within(pane()).queryByRole("alert")).toBeNull());
  const keys = (await sentTo(calls, APPROVE_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(keys).toHaveLength(2);
  expect(keys[0]).toBe(keys[1]);
  again();

  const hand = server(waiting(), () => {
    hand.state.current = withDay("2027-02-01", "pending");
    return noAnswer();
  });
  await open(staff("manager"), waiting());
  await userEvent.click(button("Record another day"));
  fill(field("Day to decide by"), "2027-02-01");
  await userEvent.click(button("Record the day"));
  await waitFor(() =>
    expect(within(card()).getByRole("alert").textContent).toBe(DAY_STILL_WAITS),
  );
  expect(commands(hand.calls)).toEqual([DAY_PATH]);
  expect(cardButtons()).toContain("Dismiss");
});

// --- Ask for these -----------------------------------------------------------

// protects=M4-8, "More information", and criterion 14: "Ask for these" opens the decision's form on "Ask for more information" with the spec's text and the keyboard in it, and sends nothing; the text a person changed is the one that is recorded;
// fails_when=anything is sent before "Record it", another answer is chosen, the text differs by a letter, or the filled text is recorded and not the changed one;
// no_claim=requests are stubbed.
test("Ask for these fills in the form, and the changed text is recorded", async () => {
  const { calls, state } = server(waiting(), (path) => {
    state.current = decided(
      "more_information",
      path === DECIDE_PATH ? "pending" : "rejected",
    );
    return executed({});
  });
  await open(staff("manager"), state.current);
  await userEvent.click(button("Ask for these"));
  expect(whatWasDecided().selectedOptions[0]?.text).toBe(
    "Ask for more information",
  );
  const text = words("What is needed");
  expect(text.value).toBe(ASK_TEXT);
  expect(document.activeElement).toBe(text);
  const changed = ASK_TEXT.replace("Please send", "Kindly send");
  fill(text, changed);
  await goOn();
  expect(commands(calls)).toEqual([]);
  await userEvent.click(button("Record it"));
  await waitFor(() =>
    expect(pane().querySelector(".architectural-records")).not.toBeNull(),
  );
  const [sent] = await sentTo(calls, DECIDE_PATH);
  expect(sent?.payload).toMatchObject({
    outcome: "more_information",
    text: changed,
  });
  expect(cardButtons()).not.toContain("Ask for these");
});

// protects=M4-8, "More information": where the form already holds a text the button asks before it replaces it, "Keep it" leaves the form as it was, and a text that is already the one is not asked about;
// fails_when=a typed text is replaced unasked, "Keep it" changes something, or the question comes back by itself;
// no_claim=nothing is sent.
test("a typed text is not replaced unasked", async () => {
  const { calls } = await show(waiting());
  await userEvent.click(button("Record what was decided"));
  fill(whatWasDecided(), "closed");
  fill(words("Reason"), "A typed text.");
  await userEvent.click(button("Ask for these"));
  const question = "The form already holds a text. Put this one in its place?";
  expect(document.activeElement?.textContent).toBe(question);
  expect(words("Reason").value).toBe("A typed text.");
  await userEvent.click(button("Keep it"));
  expect(card().textContent).not.toContain(question);
  expect(document.activeElement).toBe(button("Ask for these"));
  expect(whatWasDecided().value).toBe("closed");
  expect(words("Reason").value).toBe("A typed text.");

  await userEvent.click(button("Ask for these"));
  await userEvent.click(button("Replace the text"));
  expect(words("What is needed").value).toBe(ASK_TEXT);
  expect(document.activeElement).toBe(words("What is needed"));
  await userEvent.click(button("Ask for these"));
  expect(card().textContent).not.toContain(question);
  fill(words("What is needed"), "Another text.");
  expect(card().textContent).not.toContain(question);
  expect(commands(calls)).toEqual([]);
});
