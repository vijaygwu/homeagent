// What the reading of the photographs gave a violation's pane
// (docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages",
// criterion 15): a proposal to close the violation that waits, with the
// agent's sentence and the two pictures side by side where it rests on
// the agent's readings, and with its reason, its note and its photograph
// where it does not; its two buttons, what they send and what follows;
// the sentence of a proposed finding that waits on a later photograph,
// which leaves a cure to be rejected and not approved; a refused
// approval; and what the closing form then offers.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { KeyScope } from "../../idempotency";
import { json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  frameProps,
  MANAGER,
  PAGE,
  READ_ONLY,
} from "../../test/inspections";
import {
  CLOSING_CURED,
  carriedOut,
  later,
  lost,
  NOTICE_ONE,
  PICTURE_APRIL,
  PICTURE_MARCH,
  ROUND_APRIL_ID,
  refused,
  SIGHTING_FEBRUARY,
  SIGHTING_MARCH,
  sentBodies,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
} from "../../test/inspectionViolations";
import decideSource from "./Decide.tsx?raw";
import type { FrameProps, ProposedClosing, Violation } from "./reading";
import { ViolationPane } from "./ViolationPane";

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

const APPROVE_ROUTE = "POST /api/commands/approve_proposal";
const REJECT_ROUTE = "POST /api/commands/reject_proposal";
const PROPOSAL_ID = "01960000-0000-7000-8000-000000000f61";
const SECOND_PROPOSAL_ID = "01960000-0000-7000-8000-000000000f62";
const AGENT = "Inspection agent";

const FROM_READINGS =
  "The Inspection agent read the later photograph and found nothing of this kind. It proposes closing this as put right.";
const NO_LONGER = "This proposal can no longer be carried out. Reject it.";

/** A proposal to close the violation as put right by the photograph of
 * April, which rests on the agent's readings and waits. */
function fromReadings(given: Partial<ProposedClosing> = {}): ProposedClosing {
  return {
    proposal_id: PROPOSAL_ID,
    from_readings: true,
    reason: "cured",
    note: "",
    photograph: PICTURE_APRIL,
    proposed_by: AGENT,
    proposed_at: "2026-12-03T09:00:00.000000Z",
    ...given,
  };
}

/** A violation seen in February and in March, with one notice, a later
 * photograph of April and one proposal to close it that waits, but for
 * what a test gives it. */
function proposedClosed(given: Partial<Violation> = {}): Violation {
  return violation({
    status: "noticed",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE],
    later_photographs: [later(PICTURE_APRIL)],
    closing_proposals: [fromReadings()],
    ...given,
  });
}

/** The pane alone, for a manager unless a test says otherwise. */
function drawPane(given: Partial<FrameProps> = {}) {
  const props = frameProps(given);
  const listAgain = vi.fn(async () => {});
  const drawn = renderAt(
    violationPage(),
    <ViolationPane
      {...props}
      violationId={VIOLATION_ID}
      listAgain={listAgain}
    />,
  );
  return { ...drawn, props, listAgain };
}

/** The pane's own element. */
function pane(): HTMLElement {
  return document.querySelector(".inspection-violation") as HTMLElement;
}

/** The proposals to close the violation, as the pane draws them. */
function proposals(): HTMLElement[] {
  return Array.from(pane().querySelectorAll(".inspection-proposed-closing"));
}

/** The words of the pane's buttons, in the pane's order. */
function buttons(): (string | null)[] {
  return screen.queryAllByRole("button").map((button) => button.textContent);
}

/** The children of an element, each as its tag, its class and its text. */
function partsOf(element: Element | null): [string, string, string | null][] {
  return Array.from(element?.children ?? []).map((child) => [
    child.tagName,
    child.className,
    child.textContent,
  ]);
}

/** The pictures a proposal sets side by side: each as the words above it,
 * what its picture is of, and its stored size. */
function compared(element: HTMLElement): (string | null)[][] {
  return Array.from(
    element.querySelectorAll(".inspection-compare-proposed > figure"),
  ).map((figure) => [
    figure.querySelector("figcaption")?.textContent ?? null,
    figure.querySelector("img")?.getAttribute("src") ?? null,
    figure.querySelector("img")?.getAttribute("alt") ?? null,
    figure.querySelector("img")?.getAttribute("width") ?? null,
    figure.querySelector("img")?.getAttribute("height") ?? null,
  ]);
}

// protects=M4-7-2, "Reading and the pages", and criterion 15 as far as a page test reaches: while a proposal to close a violation that rests on the agent's readings waits, the pane says "The Inspection agent read the later photograph and found nothing of this kind. It proposes closing this as put right.", sets the picture of the last sighting and the proposed photograph side by side under "Last seen" and "Later", each drawn by the one component that writes a picture, and offers **Approve** and **Reject** to a person who may record, above the pane's own two buttons; a role that may not record reads the proposal and is offered nothing;
// fails_when=the sentence is missing or worded otherwise by a letter, the heading of the part is missing, the picture under "Last seen" is not the latest sighting's or the one under "Later" not the proposal's, a picture lacks its alternative text or its stored size, the two stand in an element the style sheet does not lay out side by side and one under the other, the buttons are missing for a manager, worded otherwise or in another order, a role that may not record is offered one, or the proposal stands after the pane's own buttons;
// no_claim=the reading is stubbed. jsdom lays nothing out and decodes no picture: that the two stand side by side at 1440 pixels and one under the other at 390 is the piece's browser file's, and `styles.test.ts` holds the two rules as text. The heading "Proposed closing" is this part's.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "%s reads a closing proposed from the agent's readings, with the two pictures side by side, and the buttons only where the role may record",
  async (_who, user, mayAct) => {
    const fetched = stubFetch({
      [violationRoute()]: () => json(200, proposedClosed()),
    });
    drawPane({ user, mayAct });
    await screen.findByRole("heading", { level: 2 });

    expect(
      screen
        .getAllByRole("heading", { level: 3 })
        .map((part) => [part.textContent, part.className]),
    ).toEqual([
      ["Sightings", "inspection-violation-part"],
      ["Notices", "inspection-violation-part"],
      ["Proposed closing", "inspection-violation-part"],
    ]);
    expect(proposals()).toHaveLength(1);
    const [proposal] = proposals() as [HTMLElement];
    expect(partsOf(proposal).map(([tag, name]) => [tag, name])).toEqual([
      ["P", "inspection-proposed-words"],
      ["DIV", "inspection-compare inspection-compare-proposed"],
      ...(mayAct ? [["DIV", "inspection-decide"]] : []),
    ]);
    expect(proposal.firstElementChild?.textContent).toBe(FROM_READINGS);
    expect(compared(proposal)).toEqual([
      [
        "Last seen",
        `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
        "Photograph of 0042, 961 Ashlee Grove, taken on Mar 12, 2025",
        "800",
        "600",
      ],
      [
        "Later",
        `/api/inspection-photographs/${PICTURE_APRIL.id}/image`,
        "Photograph of 0042, 961 Ashlee Grove, taken on Apr 7, 2025",
        "640",
        "480",
      ],
    ]);
    expect(
      Array.from(proposal.querySelectorAll("img")).map(
        (picture) => picture.className,
      ),
    ).toEqual(["inspection-picture", "inspection-picture"]);
    expect(
      Array.from(proposal.querySelectorAll("figure")).map((figure) => [
        figure.className,
        figure.querySelector("figcaption")?.className,
      ]),
    ).toEqual([
      ["inspection-compared", "inspection-compared-words"],
      ["inspection-compared", "inspection-compared-words"],
    ]);
    // A proposal that rests on the readings says so in the sentence, and
    // shows no reason and no note of its own.
    expect(proposal.querySelector(".inspection-closing-reason")).toBeNull();
    expect(proposal.querySelector(".inspection-closing-by")).toBeNull();

    // Its two buttons, and after them the pane's own.
    expect(buttons()).toEqual(
      mayAct ? ["Approve", "Reject", "Make a notice", "Record a closing"] : [],
    );
    if (mayAct) {
      const acts = pane().querySelector(".inspection-violation-acts");
      expect(
        proposal.compareDocumentPosition(acts as Node) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
    // No proposed finding waits: nothing is said of one.
    expect(pane().querySelector(".inspection-violation-waits")).toBeNull();
    expect(fetched.seen()).toEqual([violationRoute()]);
  },
);

// protects=M4-7-2 criterion 15: **Approve** sends `approve_proposal` with the proposal and nothing else, under the key of the user, the command and the proposal; once it is carried out what waits is said to have changed, once, and the page's reading, the pane and the list are asked again, so that the violation is shown closed, with its closing, and offers no button;
// fails_when=the press sends another command, the violation's id in the proposal's place or a name more, the key is asked for another user, command or row, what waits is not said to have changed or is said twice, the page's reading, the pane or the list is not asked again, or the proposal or a button stays once the violation is closed;
// no_claim=the command and the reading are stubbed: the pane's reading answers with the proposal until the command was sent and with the closed violation after it. That the server closes the violation as the approver, and holds the approval to what the proposal rested on, is the server's tests'.
test("Approve sends the proposed closing under its own key, and the violation is then shown closed", async () => {
  let approved = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        approved
          ? proposedClosed({
              status: "cured",
              closing: CLOSING_CURED,
              later_photographs: [],
              closing_proposals: [],
            })
          : proposedClosed(),
      ),
    [APPROVE_ROUTE]: () => {
      approved = true;
      return carriedOut({
        proposal_id: PROPOSAL_ID,
        status: "approved",
        result: {},
      });
    },
  });
  const { props, listAgain } = drawPane();
  await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
  await waitFor(() => expect(proposals()).toHaveLength(0));

  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { proposal_id: PROPOSAL_ID },
  ]);
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(fetched.seen()).toEqual([
    violationRoute(),
    "POST /api/commands/approve_proposal",
    violationRoute(),
  ]);
  expect(keys.asked).toEqual([
    {
      scope: {
        userId: "01960000-0000-7000-8000-000000000002",
        command: "approve_proposal",
        rowId: PROPOSAL_ID,
      },
      payload: { proposal_id: PROPOSAL_ID },
      key: bodies[0]?.idempotency_key,
    },
  ]);
  expect(MANAGER.id).toBe("01960000-0000-7000-8000-000000000002");
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);

  // Closed: the closing, and no button.
  expect(pane().querySelector(".inspection-violation-state")?.textContent).toBe(
    "Put right",
  );
  expect(pane().querySelector(".inspection-closing-reason")?.textContent).toBe(
    "Put right",
  );
  expect(buttons()).toEqual([]);
});

// protects=M4-7-2, "Reading and the pages": **Reject** sends `reject_proposal` with the proposal, under the key of the user, the command and the proposal; once it is carried out what waits is said to have changed and the readings are asked again, and the violation stays open, with its own two buttons and "Put right" offered again in the closing form;
// fails_when=the press sends `approve_proposal`, another proposal or a name more, the key is asked for the approval's command or another row, what waits is not said to have changed, the readings are not asked again, the proposal stays, or the violation is shown closed;
// no_claim=the command and the reading are stubbed.
test("Reject sends the proposed closing under its own key, and the violation stays open without the proposal", async () => {
  let rejected = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        rejected ? proposedClosed({ closing_proposals: [] }) : proposedClosed(),
      ),
    [REJECT_ROUTE]: () => {
      rejected = true;
      return carriedOut({ proposal_id: PROPOSAL_ID, status: "rejected" });
    },
  });
  const { props, listAgain } = drawPane();
  await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
  await waitFor(() => expect(proposals()).toHaveLength(0));

  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { proposal_id: PROPOSAL_ID },
  ]);
  expect(fetched.seen()).toEqual([
    violationRoute(),
    "POST /api/commands/reject_proposal",
    violationRoute(),
  ]);
  expect(
    keys.asked.map(({ scope, payload, key }) => [scope, payload, key]),
  ).toEqual([
    [
      {
        userId: MANAGER.id,
        command: "reject_proposal",
        rowId: PROPOSAL_ID,
      },
      { proposal_id: PROPOSAL_ID },
      bodies[0]?.idempotency_key,
    ],
  ]);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);

  // Open as before, and a closing by hand as put right is offered again.
  expect(pane().querySelector(".inspection-violation-state")?.textContent).toBe(
    "Notice made",
  );
  expect(buttons()).toEqual(["Make a notice", "Record a closing"]);
  await userEvent.click(
    screen.getByRole("button", { name: "Record a closing" }),
  );
  expect(
    screen
      .getAllByRole("radio")
      .map((choice) => choice.parentElement?.textContent),
  ).toEqual(["Put right", "Withdrawn"]);
});

// protects=M4-7-2, "Reading and the pages": while a proposal to close the violation that rests on the agent's readings waits, the closing form does not offer "Put right": that closing is decided by the proposal's own two buttons, and a closing by hand as withdrawn stays; a waiting proposal that does not rest on the readings takes nothing from the form;
// fails_when=the closing form offers "Put right" while such a proposal waits, takes "Withdrawn" away with it, says that no later photograph can show it though one can, or leaves "Put right" out for a proposal that holds no `from_readings`;
// no_claim=two stubbed violations, each with a later photograph that could show it put right.
test.each([
  ["rests on the agent's readings", true, ["Withdrawn"]],
  ["does not rest on them", false, ["Put right", "Withdrawn"]],
] as const)(
  "while a proposed closing that %s waits, the closing form offers %j",
  async (_what, rests, offered) => {
    stubFetch({
      [violationRoute()]: () =>
        json(
          200,
          proposedClosed({
            closing_proposals: [fromReadings({ from_readings: rests })],
          }),
        ),
    });
    drawPane();
    await userEvent.click(
      await screen.findByRole("button", { name: "Record a closing" }),
    );
    const form = pane().querySelector("form") as HTMLFormElement;
    expect(
      within(form)
        .getAllByRole("radio")
        .map((choice) => choice.parentElement?.textContent),
    ).toEqual(offered);
    expect(form.textContent).not.toContain("No later photograph");
    expect(
      within(form)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["Close violation", "Cancel"]);
  },
);

// protects=M4-7-2 criterion 15, "a closing is not offered for approval while a proposed finding of its kind waits on a later photograph": where the violation's reading names such a photograph the pane says "A proposed finding of this kind waits on the photograph of", the day in words, ". Decide it first.", the day being a link to that photograph open in its round, and the proposed closing offers **Reject** and no **Approve**;
// fails_when=the sentence is missing or worded otherwise, the day is printed as stored or is no link, the link leads to another round, another photograph or the violation itself, Approve is offered for the closing, Reject is not, or the sentence is drawn for a violation that is closed;
// no_claim=the reading is stubbed with the photograph of April named as the one a proposed finding waits on. That the server refuses the approval as `finding_waits` through any door is the server's tests'.
test("where a proposed finding of the kind waits on a later photograph the pane says which, with a link to it, and the closing can only be rejected", async () => {
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        proposedClosed({
          later_photographs: [],
          finding_waits_on: PICTURE_APRIL,
        }),
      ),
  });
  drawPane();
  await screen.findByRole("heading", { level: 2 });
  const sentence = pane().querySelector(
    ".inspection-violation-waits",
  ) as HTMLElement;
  expect([sentence.tagName, sentence.textContent]).toEqual([
    "P",
    "A proposed finding of this kind waits on the photograph of Apr 7, 2025. Decide it first.",
  ]);
  expect(
    within(sentence)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    [
      "Apr 7, 2025",
      `${PAGE}/rounds/${ROUND_APRIL_ID}?photograph=${PICTURE_APRIL.id}`,
    ],
  ]);
  // The sentence stands above the proposal, whose one button is Reject.
  const [proposal] = proposals() as [HTMLElement];
  expect(
    sentence.compareDocumentPosition(proposal) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(
    within(proposal)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Reject"]);
  expect(buttons()).toEqual(["Reject", "Make a notice", "Record a closing"]);
});

// protects=the same sentence where nothing waits and where the violation is closed: it is drawn only for a violation that is not closed and whose reading names a photograph, and a cure is offered for approval where none is named;
// fails_when=the sentence is drawn with no photograph named or for a closed violation, or Approve is missing where no proposed finding waits;
// no_claim=two stubbed violations.
test.each([
  ["names no photograph", proposedClosed(), ["Approve", "Reject"]],
  [
    "is closed",
    proposedClosed({
      status: "cured",
      closing: CLOSING_CURED,
      closing_proposals: [],
      later_photographs: [],
      finding_waits_on: PICTURE_APRIL,
    }),
    [],
  ],
] as const)(
  "a violation whose reading %s says nothing of a proposed finding that waits",
  async (_what, held, decided) => {
    stubFetch({ [violationRoute()]: () => json(200, held) });
    drawPane();
    await screen.findByRole("heading", { level: 2 });
    expect(pane().querySelector(".inspection-violation-waits")).toBeNull();
    expect(pane().textContent).not.toContain("Decide it first");
    expect(
      buttons().filter((words) => words === "Approve" || words === "Reject"),
    ).toEqual(decided);
  },
);

// protects=M4-7-2, "Reading and the pages": a waiting proposal to close the violation that holds no `from_readings`, which no runner of this piece makes, is shown with its reason, its note as text, who proposed it, its photograph beside the last sighting's where it names one, and **Approve** and **Reject**, and without the sentence about the agent's reading; a proposal of a withdrawal is offered for approval also while a proposed finding waits, since that waits for a cure alone;
// fails_when=such a proposal is shown with the agent's sentence, lacks its reason, its note or who proposed it, prints the reason as stored, sets a note as markup, shows pictures for a proposal that names no photograph or none for one that does, lacks a button, or a withdrawal is not offered for approval while a proposed finding waits;
// no_claim=one stubbed violation with two such proposals, in the reading's order: a cure with a photograph, and a withdrawal with a note. The line "Proposed by" is this part's.
test("a proposed closing that does not rest on the readings shows its reason, its note and its photograph, without the agent's sentence", async () => {
  const note = "The picture shows <b>the neighbour's</b> lawn.";
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        proposedClosed({
          finding_waits_on: PICTURE_APRIL,
          closing_proposals: [
            fromReadings({ from_readings: false }),
            fromReadings({
              proposal_id: SECOND_PROPOSAL_ID,
              from_readings: false,
              reason: "withdrawn",
              note,
              photograph: null,
              proposed_by: "Close agent",
            }),
          ],
        }),
      ),
  });
  drawPane();
  await screen.findByRole("heading", { level: 2 });
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((part) => part.textContent),
  ).toEqual(["Sightings", "Notices", "Proposed closing", "Proposed closing"]);
  const [cure, withdrawal] = proposals() as [HTMLElement, HTMLElement];
  expect(
    partsOf(cure).map(([tag, name, text]) => [
      tag,
      name,
      tag === "P" ? text : null,
    ]),
  ).toEqual([
    ["P", "inspection-closing-reason", "Put right"],
    ["P", "inspection-closing-by", `Proposed by ${AGENT}`],
    ["DIV", "inspection-compare inspection-compare-proposed", null],
    ["DIV", "inspection-decide", null],
  ]);
  expect(compared(cure).map(([words, source]) => [words, source])).toEqual([
    ["Last seen", `/api/inspection-photographs/${PICTURE_MARCH.id}/image`],
    ["Later", `/api/inspection-photographs/${PICTURE_APRIL.id}/image`],
  ]);
  expect(partsOf(withdrawal)).toEqual([
    ["P", "inspection-closing-reason", "Withdrawn"],
    ["P", "inspection-closing-note", note],
    ["P", "inspection-closing-by", "Proposed by Close agent"],
    ["DIV", "inspection-decide", "ApproveReject"],
  ]);
  expect(withdrawal.querySelector("b, img")).toBeNull();
  // Neither says anything of the agent's reading.
  expect(pane().textContent).not.toContain("read the later photograph");
  expect(pane().querySelector(".inspection-proposed-words")).toBeNull();
  // A proposed finding waits: the cure can only be rejected, and the
  // withdrawal, which waits for nothing, can be approved.
  expect(
    within(cure)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Reject"]);
  expect(
    within(withdrawal)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Approve", "Reject"]);
});

// protects=M4-7-2 criterion 15 and "A refused approval", for a closing: a proposal whose command the handler refuses stays pending; the pane shows the page's words for the code, the two the spec gives this piece among them, and under them "This proposal can no longer be carried out. Reject it." with **Reject** and no **Approve**; nothing was decided, so what waits has not changed;
// fails_when=a refused approval shows a code, other words than the table's or none, `finding_waits` or `premise_changed` reads otherwise than the spec's sentence, the sentence that the proposal can only be rejected is missing or stands above the refusal's words, Approve is still offered, Reject is not, or what waits is said to have changed;
// no_claim=the command is stubbed to refuse; the reading answers as it did, since a refused approval leaves the proposal pending, which is the server's tests'.
test.each([
  [
    "finding_waits",
    "A proposed finding of this kind waits on a later photograph. Decide it first.",
  ],
  ["premise_changed", "What this proposal rested on has changed. Reject it."],
  ["still_seen", "That photograph holds a finding of this kind."],
  ["already_closed", "This violation is closed."],
  ["withdrawn", "This photograph was withdrawn."],
  [
    "pickup_day",
    "That photograph was taken on the pickup day or the day before it, when containers may stand out.",
  ],
] as const)(
  "an approval of a closing refused with %s shows its words, that the proposal can only be rejected, and Reject alone",
  async (code, words) => {
    const fetched = stubFetch({
      [violationRoute()]: () => json(200, proposedClosed()),
      [APPROVE_ROUTE]: () => refused(409, code),
    });
    const { props, listAgain } = drawPane();
    await userEvent.click(
      await screen.findByRole("button", { name: "Approve" }),
    );
    const alert = await screen.findByRole("alert");
    const [proposal] = proposals() as [HTMLElement];
    expect(partsOf(proposal.querySelector(".inspection-decide"))).toEqual([
      ["P", "error", words],
      ["P", "inspection-decide-stuck", NO_LONGER],
      ["DIV", "form-buttons", "Reject"],
    ]);
    expect(proposal.contains(alert)).toBe(true);
    expect(buttons()).toEqual(["Reject", "Make a notice", "Record a closing"]);
    expect(pane().textContent).not.toMatch(/[a-z]_[a-z]/);
    expect(props.waitingChanged).not.toHaveBeenCalled();
    expect(listAgain).not.toHaveBeenCalled();
    expect(fetched.seen()).toEqual([
      violationRoute(),
      "POST /api/commands/approve_proposal",
    ]);
  },
);

// protects=an approval of a closing that was refused for another reason than the proposal's own command, or had no answer, keeps both buttons and says what happened in the page's own words: a role that may not act; a proposal somebody decided meanwhile, after which the readings are asked again; and a call with no answer, after which the readings are asked again before the page says that the result is not known (Bills page rule 5);
// fails_when=one of the three is followed by the sentence that the proposal can only be rejected, Approve is taken away, the words are not the page's own for the case, a proposal that was decided meanwhile or a call with no answer is not followed by the readings, or what waits is said to have changed;
// no_claim=the command is stubbed; the pane's reading answers as it did.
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
    "a call with no answer",
    () => lost(),
    "The result is not known. The page has been read again.",
    1,
  ],
] as const)(
  "after %s the approval of a closing says so and both buttons stay",
  async (_what, answer, words, readings) => {
    stubFetch({
      [violationRoute()]: () => json(200, proposedClosed()),
      [APPROVE_ROUTE]: answer,
    });
    const { props, listAgain } = drawPane();
    await userEvent.click(
      await screen.findByRole("button", { name: "Approve" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(pane().textContent).not.toContain(NO_LONGER);
    expect(buttons()).toEqual([
      "Approve",
      "Reject",
      "Make a notice",
      "Record a closing",
    ]);
    expect(props.readAgain).toHaveBeenCalledTimes(readings);
    expect(listAgain).toHaveBeenCalledTimes(readings);
    expect(props.waitingChanged).not.toHaveBeenCalled();
  },
);

// protects=what must hold whatever else, and look rule 12: the file of the two buttons, which a photograph's pane and a violation's pane both draw, sets nothing as HTML and reads no clock;
// fails_when=the file names a way to set HTML, in code or in a comment, or builds a calendar object;
// no_claim=the source is read as text. That a proposal's own words are text is held where they are drawn, above and in `PhotographReading.test.tsx`.
test("the file of a proposal's two buttons sets no HTML and reads no clock", () => {
  expect(decideSource.length).toBeGreaterThan(500);
  expect(decideSource).not.toMatch(
    /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML/,
  );
  expect(decideSource).not.toMatch(/\bDate\b|Intl|toLocale|performance\.now/);
  expect(decideSource).toMatch(/\bkeyFor\(/);
});
