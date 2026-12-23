// What a violation followed gave its pane, and Work's row
// (docs/specs/s3-a-violation-followed.md, "What a person sees", criteria
// 16 and 17): a proposal of the violation's next notice that waits, with
// the sentence that says who proposed which notice for which two days,
// the letter as it would be made under "The letter" and the picture it is
// made with under "Last seen"; its two buttons, who is offered them, what
// they send and what follows; what the block says where the command
// would refuse the approval; and the row on Work that leads to the pane.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../../test/helpers";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  ASSOCIATION_NAME,
  frameProps,
  HEADER,
  HEADER_ROUTE,
  MANAGER,
  PAGE,
  READ_ONLY,
  READING_ROUTE,
  reading,
  signedInAs,
} from "../../test/inspections";
import {
  CLOSING_CURED,
  carriedOut,
  LIST_ROUTE,
  later,
  listed,
  listRequest,
  NOTICE_ONE,
  NOTICE_TWO,
  PICTURE_APRIL,
  PICTURE_MARCH,
  refused,
  row,
  SIGHTING_FEBRUARY,
  SIGHTING_MARCH,
  sentBodies,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
} from "../../test/inspectionViolations";
import { Inspections } from "../Inspections";
import type {
  FrameProps,
  ProposedClosing,
  ProposedNotice,
  Violation,
} from "./reading";
import { ViolationPane } from "./ViolationPane";
import paneSource from "./ViolationPane.tsx?raw";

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
type Queue = components["schemas"]["QueueOut"];
type Kind = components["schemas"]["WorkKindOut"]["kind"];

const APPROVE_ROUTE = "POST /api/commands/approve_proposal";
const REJECT_ROUTE = "POST /api/commands/reject_proposal";
const PROPOSAL_ID = "01960000-0000-7000-8000-000000000f71";
const SECOND_PROPOSAL_ID = "01960000-0000-7000-8000-000000000f72";
const CLOSING_PROPOSAL_ID = "01960000-0000-7000-8000-000000000f73";
const AGENT = "Inspection agent";

const SENTENCE =
  "Proposed by Inspection agent: notice 2, dated Dec 3, 2026, to put right by Dec 17, 2026.";
const NO_LONGER = "This proposal can no longer be carried out. Reject it.";

/** The second notice of the home as it would be made for December 3 and
 * 17, 2026: the paragraphs of the fixture's second letter, with those two
 * days in the place of its own. */
const PARAGRAPHS = [
  "Example Management\nOn behalf of Taylor Homeowners Association",
  "December 3, 2026",
  "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
  "Notice 2 about the lawn",
  "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill.",
  "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
  "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
  "Please put this right by December 17, 2026.",
  "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
];
const LETTER = PARAGRAPHS.join("\n\n");

/** A proposal of the second notice, dated December 3, 2026, to put right
 * by December 17, which waits and which the command would carry out, but
 * for what a test gives it. */
function proposedNotice(given: Partial<ProposedNotice> = {}): ProposedNotice {
  return {
    proposal_id: PROPOSAL_ID,
    notice_date: "2026-12-03",
    cure_by: "2026-12-17",
    proposed_by: AGENT,
    proposed_at: "2026-12-03T15:00:04.000000Z",
    number: 2,
    letter: LETTER,
    photograph: PICTURE_MARCH,
    refusal: null,
    ...given,
  };
}

/** What the reading holds of a proposal for whose two days the command
 * would make no notice at all: the code, and no number, no letter and no
 * picture. */
function stopped(code: string): ProposedNotice {
  return proposedNotice({
    number: null,
    letter: null,
    photograph: null,
    refusal: code,
  });
}

/** A violation seen in February and in March, with one notice and one
 * proposal of its next notice that waits, but for what a test gives it. */
function followed(given: Partial<Violation> = {}): Violation {
  return violation({
    status: "noticed",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE],
    notice_proposals: [proposedNotice()],
    ...given,
  });
}

/** The list beside the pane: the one row of the violation that is open. */
const LISTED = listed([
  row({
    status: "noticed",
    last_seen: "2025-03-12",
    sightings: 2,
    notice: { number: 1, notice_date: "2025-02-14", cure_by: "2025-02-28" },
  }),
]);

/** A proposal to close the violation by the photograph of April, which
 * rests on the agent's readings and waits. */
const PROPOSED_CLOSING: ProposedClosing = {
  proposal_id: CLOSING_PROPOSAL_ID,
  from_readings: true,
  reason: "cured",
  note: "",
  photograph: PICTURE_APRIL,
  proposed_by: AGENT,
  proposed_at: "2026-12-03T09:00:00.000000Z",
};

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

/** The page at the violation's own address, drawn by its frame as a
 * person of a role: the frame says who may act. */
function drawPage(user: StaffUser) {
  signedInAs(user);
  return renderAt(
    violationPage(),
    <Routes>
      <Route
        path="/associations/:associationId/inspections/*"
        element={<Inspections />}
      />
    </Routes>,
  );
}

/** The pane's own element. */
function pane(): HTMLElement {
  return document.querySelector(".inspection-violation") as HTMLElement;
}

/** The proposed notices, as the pane draws them. */
function blocks(): HTMLElement[] {
  return Array.from(pane().querySelectorAll(".inspection-proposed-notice"));
}

/** The words of the pane's buttons, in the pane's order. */
function buttons(): (string | null)[] {
  return within(pane())
    .queryAllByRole("button")
    .map((button) => button.textContent);
}

/** The words of the buttons of one block. */
function buttonsOf(block: HTMLElement): (string | null)[] {
  return within(block)
    .queryAllByRole("button")
    .map((button) => button.textContent);
}

/** The headings of the pane's parts, in the pane's order. */
function parts(): (string | null)[] {
  return within(pane())
    .getAllByRole("heading", { level: 3 })
    .map((part) => part.textContent);
}

/** The children of an element, each as its tag, its class and, for a
 * paragraph, its text. */
function partsOf(element: Element | null): [string, string, string | null][] {
  return Array.from(element?.children ?? []).map((child) => [
    child.tagName,
    child.className,
    child.tagName === "P" ? child.textContent : null,
  ]);
}

/** How often a text stands in the pane. */
function timesInPane(text: string): number {
  return (pane().textContent ?? "").split(text).length - 1;
}

// protects=S3 criterion 16 and "What a person sees": while a proposal of a violation's next notice waits, the pane shows it under the heading "Proposed notice": the sentence "Proposed by", who, the notice's number and its two days in words; the letter as it would be made, paragraph by paragraph, under "The letter"; the picture that letter is made with under "Last seen", drawn by the one component that writes a picture; and **Approve** and **Reject** for an admin and a manager, above the pane's own two buttons. An accountant and a read-only member read all of it and are offered nothing;
// fails_when=the heading is missing or worded otherwise, the sentence differs by a letter or prints a day as stored, the letter is missing, is not under "The letter", loses a paragraph or stands in another order, the picture is another photograph's, lacks its alternative text or its stored size or is not under "Last seen", the buttons are missing for an admin or a manager, worded otherwise or in another order, an accountant or a read-only member is offered one, the block stands after the pane's own buttons, or it says that the proposal can no longer be carried out though the reading holds no refusal;
// no_claim=the three readings are stubbed, and the page is drawn by its frame, without the shell, so that the role decides who may act: the server decides who may carry a command out. jsdom lays nothing out and decodes no picture: how the block looks is judged from the piece's photograph, which a browser file takes. The roles are the four the product has.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "%s reads a proposed notice with its sentence, its letter and its picture, and the buttons only where the role may act",
  async (_who, user, mayAct) => {
    const fetched = stubFetch({
      [READING_ROUTE]: () => json(200, reading()),
      [LIST_ROUTE]: () => json(200, LISTED),
      [violationRoute()]: () => json(200, followed()),
    });
    drawPage(user);
    await screen.findByRole("heading", {
      level: 2,
      name: "Lawn, 0042, 961 Ashlee Grove",
    });

    expect(
      within(pane())
        .getAllByRole("heading", { level: 3 })
        .map((part) => [part.textContent, part.className]),
    ).toEqual([
      ["Sightings", "inspection-violation-part"],
      ["Notices", "inspection-violation-part"],
      ["Proposed notice", "inspection-violation-part"],
    ]);
    expect(blocks()).toHaveLength(1);
    const [block] = blocks() as [HTMLElement];
    expect(partsOf(block)).toEqual([
      ["P", "inspection-proposed-words", SENTENCE],
      ["FIGURE", "inspection-compared", null],
      ["FIGURE", "inspection-compared", null],
      ...(mayAct ? [["DIV", "inspection-decide", null]] : []),
    ]);

    // The letter, as the one component of a letter draws it, under its
    // words.
    const [letter, picture] = Array.from(block.querySelectorAll("figure")) as [
      HTMLElement,
      HTMLElement,
    ];
    expect(partsOf(letter).map(([tag, name]) => [tag, name])).toEqual([
      ["FIGCAPTION", "inspection-compared-words"],
      ["DIV", "inspection-letter-text"],
    ]);
    expect(letter.querySelector("figcaption")?.textContent).toBe("The letter");
    expect(
      Array.from(letter.querySelectorAll(".inspection-letter-text > *")).map(
        (paragraph) => [
          paragraph.tagName,
          paragraph.className,
          paragraph.textContent,
        ],
      ),
    ).toEqual(
      PARAGRAPHS.map((paragraph) => [
        "P",
        "inspection-letter-paragraph",
        paragraph,
      ]),
    );
    expect(PARAGRAPHS).toHaveLength(9);

    // The picture the letter is made with, under its words.
    expect(partsOf(picture).map(([tag, name]) => [tag, name])).toEqual([
      ["FIGCAPTION", "inspection-compared-words"],
      ["IMG", "inspection-picture"],
    ]);
    expect(picture.querySelector("figcaption")?.textContent).toBe("Last seen");
    const drawn = picture.querySelector("img");
    expect([
      drawn?.getAttribute("src"),
      drawn?.getAttribute("alt"),
      drawn?.getAttribute("width"),
      drawn?.getAttribute("height"),
    ]).toEqual([
      `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
      "Photograph of 0042, 961 Ashlee Grove, taken on Mar 12, 2025",
      "800",
      "600",
    ]);

    // Its two buttons, and after them the pane's own.
    expect(buttons()).toEqual(
      mayAct ? ["Approve", "Reject", "Make a notice", "Record a closing"] : [],
    );
    expect(buttonsOf(block)).toEqual(mayAct ? ["Approve", "Reject"] : []);
    if (mayAct) {
      const acts = pane().querySelector(".inspection-violation-acts");
      expect(
        block.compareDocumentPosition(acts as Node) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
    // The reading holds no refusal: nothing is said of one.
    expect(timesInPane(NO_LONGER)).toBe(0);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(fetched.seen().sort()).toEqual(
      [READING_ROUTE, listRequest("open"), violationRoute()].sort(),
    );
  },
);

// protects=S3, "What a person sees": a proposed notice stands after the proposed closings and above the pane's own buttons, each under its own heading and with its own two buttons;
// fails_when=the proposed notice stands before a proposed closing or after the pane's own buttons, takes the closing's heading or its class, or the two blocks share their buttons;
// no_claim=one stubbed violation with one proposal of each; jsdom lays nothing out.
test("a proposed notice stands after the proposed closings and above the pane's own buttons", async () => {
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        followed({
          later_photographs: [later(PICTURE_APRIL)],
          closing_proposals: [PROPOSED_CLOSING],
        }),
      ),
  });
  drawPane();
  await screen.findByRole("heading", { level: 2 });
  expect(parts()).toEqual([
    "Sightings",
    "Notices",
    "Proposed closing",
    "Proposed notice",
  ]);
  const closing = pane().querySelector(
    ".inspection-proposed-closing",
  ) as HTMLElement;
  const [notice] = blocks() as [HTMLElement];
  const acts = pane().querySelector(".inspection-violation-acts") as Node;
  expect(
    closing.compareDocumentPosition(notice) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(
    notice.compareDocumentPosition(acts) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(closing.contains(notice) || notice.contains(closing)).toBe(false);
  expect(buttonsOf(closing)).toEqual(["Approve", "Reject"]);
  expect(buttonsOf(notice)).toEqual(["Approve", "Reject"]);
  expect(buttons()).toEqual([
    "Approve",
    "Reject",
    "Approve",
    "Reject",
    "Make a notice",
    "Record a closing",
  ]);
});

// protects=S3 criterion 16, "with a `refusal` its words, `NO_LONGER` and **Reject** alone", and decision 9: where the reading says that the command would refuse the approval, the block says why in the page's own words, under them "This proposal can no longer be carried out. Reject it.", once, and offers **Reject** and no **Approve**, so that a person approves only the letter that was proposed. Where the command would make no notice at all the sentence says "a notice" and no letter and no picture is drawn; where the letter would be another than the one proposed, the letter as it would be made and its picture are still shown;
// fails_when=Approve is offered with a refusal, Reject is not, the refusal's words are not the table's for the code or a code is printed, the sentence that the proposal can only be rejected is missing, stands above the refusal's words or stands twice, a null number is printed as "notice null" or as nothing, a letter or a picture is drawn where the reading holds none, or the changed letter is hidden;
// no_claim=the reading is stubbed with each of five codes; that the server gives these codes, and that the command refuses the approval with the same code, are the server's tests'. `closed` is the next test's, on a closed violation.
test.each([
  [
    "draft_changed",
    "Something was recorded since this draft was made. Read it again.",
    true,
  ],
  ["no_rule", "No rule of this kind is in force for this association.", false],
  [
    "before_last_seen",
    "The notice cannot be dated before the day this was last seen.",
    false,
  ],
  [
    "before_last_notice",
    "The notice cannot be dated before the notice before it.",
    false,
  ],
  ["letter_too_long", "The letter would be too long to store.", false],
] as const)(
  "a proposed notice the command would refuse with %s shows its words, that it can only be rejected, and Reject alone",
  async (code, words, drafted) => {
    const fetched = stubFetch({
      [violationRoute()]: () =>
        json(
          200,
          followed({
            notice_proposals: [
              drafted ? proposedNotice({ refusal: code }) : stopped(code),
            ],
          }),
        ),
    });
    drawPane();
    await screen.findByRole("heading", { level: 2 });
    const [block] = blocks() as [HTMLElement];
    expect(partsOf(block)).toEqual([
      [
        "P",
        "inspection-proposed-words",
        drafted
          ? SENTENCE
          : "Proposed by Inspection agent: a notice, dated Dec 3, 2026, to put right by Dec 17, 2026.",
      ],
      ...(drafted
        ? [
            ["FIGURE", "inspection-compared", null],
            ["FIGURE", "inspection-compared", null],
          ]
        : []),
      ["P", "inspection-proposed-words", words],
      ["P", "inspection-proposed-words", NO_LONGER],
      ["DIV", "inspection-decide", null],
    ]);
    expect(block.querySelectorAll("img")).toHaveLength(drafted ? 1 : 0);
    expect(block.querySelectorAll(".inspection-letter-text")).toHaveLength(
      drafted ? 1 : 0,
    );
    expect(buttonsOf(block)).toEqual(["Reject"]);
    expect(buttons()).toEqual(["Reject", "Make a notice", "Record a closing"]);
    expect(timesInPane(NO_LONGER)).toBe(1);
    expect(block.textContent).not.toMatch(/[a-z]_[a-z]/);
    expect(block.textContent).not.toContain("null");
    // Nothing was pressed and nothing failed: the words are no alert.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(fetched.seen()).toEqual([violationRoute()]);
  },
);

// protects=S3, "What a person sees": a proposed notice is shown also where the violation is closed, since a proposal that waits must be decided somewhere: it says that the violation is closed and that the proposal can only be rejected, and offers **Reject** alone to a person who may act, while the pane's own two buttons are gone; a role that may not act reads it and is offered nothing;
// fails_when=a closed violation's pane leaves the proposed notice out, offers Approve for it, offers no Reject to a manager, offers a button to a read-only member, brings the pane's own buttons back, or says something else than that the violation is closed;
// no_claim=one stubbed violation, closed as put right, whose reading holds the code `closed` for its proposed notice, as the server's tests hold that it does.
test.each([
  ["a manager", MANAGER, true],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "%s reads a proposed notice on a closed violation, which can only be rejected",
  async (_who, user, mayAct) => {
    stubFetch({
      [violationRoute()]: () =>
        json(
          200,
          followed({
            status: "cured",
            closing: CLOSING_CURED,
            notice_proposals: [stopped("closed")],
          }),
        ),
    });
    drawPane({ user, mayAct });
    await screen.findByRole("heading", { level: 2 });
    expect(parts()).toEqual([
      "Sightings",
      "Notices",
      "Closing",
      "Proposed notice",
    ]);
    const [block] = blocks() as [HTMLElement];
    expect(partsOf(block)).toEqual([
      [
        "P",
        "inspection-proposed-words",
        "Proposed by Inspection agent: a notice, dated Dec 3, 2026, to put right by Dec 17, 2026.",
      ],
      ["P", "inspection-proposed-words", "This violation is closed."],
      ["P", "inspection-proposed-words", NO_LONGER],
      ...(mayAct ? [["DIV", "inspection-decide", null]] : []),
    ]);
    expect(buttons()).toEqual(mayAct ? ["Reject"] : []);
    expect(pane().querySelector(".inspection-violation-acts")).toBeNull();
  },
);

// protects=S3 criterion 16: **Approve** sends `approve_proposal` with the proposal and nothing else, under the key of the user, the command and the proposal; once it is carried out what waits is said to have changed, once, and the page's reading, the pane and the list are asked again, so that the notice stands among the notices with the proposal's two days and no proposed notice is left;
// fails_when=the press sends another command, the violation's id in the proposal's place or a name more, the key is asked for another user, command or row, what waits is not said to have changed or is said twice, the page's reading, the pane or the list is not asked again, or the proposed notice stays once the notice was made;
// no_claim=the command and the reading are stubbed: the pane's reading answers with the proposal until the command was sent and with the notice after it. That the server makes the notice as the approver, with the letter that was proposed, is the server's tests'.
test("Approve sends the proposed notice under its own key, and the pane is read again and shows the notice", async () => {
  let approved = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        approved
          ? followed({
              notices: [
                NOTICE_ONE,
                {
                  ...NOTICE_TWO,
                  notice_date: "2026-12-03",
                  cure_by: "2026-12-17",
                  letter: LETTER,
                },
              ],
              notice_proposals: [],
            })
          : followed(),
      ),
    [APPROVE_ROUTE]: () => {
      approved = true;
      return carriedOut({
        proposal_id: PROPOSAL_ID,
        status: "approved",
        result: { notice_id: NOTICE_TWO.id, number: 2 },
      });
    },
  });
  const { props, listAgain } = drawPane();
  await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
  await waitFor(() => expect(blocks()).toHaveLength(0));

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

  // The notice, among the notices, with the proposal's two days.
  expect(parts()).toEqual(["Sightings", "Notices"]);
  expect(
    Array.from(pane().querySelectorAll(".inspection-notice-line")).map(
      (line) => line.textContent,
    ),
  ).toEqual([
    "Notice 1, dated Feb 14, 2025, to put right by Feb 28, 2025",
    "Notice 2, dated Dec 3, 2026, to put right by Dec 17, 2026",
  ]);
  expect(buttons()).toEqual(["Make a notice", "Record a closing"]);
});

// protects=S3, "What a person sees": **Reject** sends `reject_proposal` with the proposal, under the key of the user, the command and the proposal; once it is carried out what waits is said to have changed and the readings are asked again, and the violation stays as it was, without the proposed notice;
// fails_when=the press sends `approve_proposal`, another proposal or a name more, the key is asked for the approval's command or another row, what waits is not said to have changed, the readings are not asked again, or the proposed notice stays;
// no_claim=the command and the reading are stubbed.
test("Reject sends the proposed notice under its own key, and the violation stays without the proposal", async () => {
  let rejected = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(200, rejected ? followed({ notice_proposals: [] }) : followed()),
    [REJECT_ROUTE]: () => {
      rejected = true;
      return carriedOut({ proposal_id: PROPOSAL_ID, status: "rejected" });
    },
  });
  const { props, listAgain } = drawPane();
  await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
  await waitFor(() => expect(blocks()).toHaveLength(0));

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
      { userId: MANAGER.id, command: "reject_proposal", rowId: PROPOSAL_ID },
      { proposal_id: PROPOSAL_ID },
      bodies[0]?.idempotency_key,
    ],
  ]);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);
  expect(parts()).toEqual(["Sightings", "Notices"]);
  expect(
    Array.from(pane().querySelectorAll(".inspection-notice-line")),
  ).toHaveLength(1);
  expect(buttons()).toEqual(["Make a notice", "Record a closing"]);
});

// protects=S3, "What a person sees", "a component draws each": two proposals of a notice that wait are two blocks, each under its own heading, in the reading's order, each with its own sentence, its own letter and its own two buttons, and a press decides the proposal of its own block;
// fails_when=one block is drawn for two proposals, the two stand in another order than the reading's, a block shows the other's days, proposer or letter, or a press in the second block sends the first proposal;
// no_claim=one stubbed violation with two proposals, the second by another agent and for other days, which no runner of this piece leaves: a look gives `notice_waits` while one waits.
test("two proposed notices are two blocks in the reading's order, and a press decides its own", async () => {
  const second = proposedNotice({
    proposal_id: SECOND_PROPOSAL_ID,
    notice_date: "2026-12-05",
    cure_by: "2026-12-26",
    proposed_by: "Another agent",
    letter: "A second letter.\n\nIts second paragraph.",
  });
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(200, followed({ notice_proposals: [proposedNotice(), second] })),
    [REJECT_ROUTE]: () =>
      carriedOut({ proposal_id: SECOND_PROPOSAL_ID, status: "rejected" }),
  });
  drawPane();
  await screen.findByRole("heading", { level: 2 });
  expect(parts()).toEqual([
    "Sightings",
    "Notices",
    "Proposed notice",
    "Proposed notice",
  ]);
  expect(blocks()).toHaveLength(2);
  const [first, other] = blocks() as [HTMLElement, HTMLElement];
  expect(first.firstElementChild?.textContent).toBe(SENTENCE);
  expect(other.firstElementChild?.textContent).toBe(
    "Proposed by Another agent: notice 2, dated Dec 5, 2026, to put right by Dec 26, 2026.",
  );
  expect(
    Array.from(other.querySelectorAll(".inspection-letter-paragraph")).map(
      (paragraph) => paragraph.textContent,
    ),
  ).toEqual(["A second letter.", "Its second paragraph."]);
  expect(first.querySelectorAll(".inspection-letter-paragraph")).toHaveLength(
    9,
  );
  expect(buttonsOf(first)).toEqual(["Approve", "Reject"]);
  expect(buttonsOf(other)).toEqual(["Approve", "Reject"]);

  await userEvent.click(within(other).getByRole("button", { name: "Reject" }));
  await waitFor(() =>
    expect(fetched.seen()).toContain("POST /api/commands/reject_proposal"),
  );
  const bodies = await sentBodies<Sent>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    { proposal_id: SECOND_PROPOSAL_ID },
  ]);
});

// protects=S3 criterion 16 and "A refused approval" of M4-7-2, for a notice: an approval the proposal's own command refuses leaves the proposal pending; the block then shows the refusal's words, under them that the proposal can no longer be carried out, and **Reject** alone, and nothing was decided. Once the pane is read again and the reading itself says that the command would refuse, the block says so once: the sentence that the proposal can only be rejected never stands twice;
// fails_when=a refused approval shows a code or other words than the table's, Approve is still offered after it, what waits is said to have changed, or, after the pane was read again with the refusal in its reading, the sentence that the proposal can only be rejected stands twice, the words of the press stay beside the reading's, Approve comes back or Reject is gone;
// no_claim=the commands and the reading are stubbed: an approval of the first of two proposed notices is refused as `draft_changed`, and the rejection of the second has the pane read again, which then holds that code for the first. Any other way the pane comes to be read again is not drawn here; the pane's one reading is the same for each.
test("after a refused approval the block says once that the proposal can only be rejected, also when the reading comes to say why", async () => {
  const words =
    "Something was recorded since this draft was made. Read it again.";
  const second = proposedNotice({ proposal_id: SECOND_PROPOSAL_ID });
  let readAgain = false;
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        readAgain
          ? followed({
              notice_proposals: [proposedNotice({ refusal: "draft_changed" })],
            })
          : followed({ notice_proposals: [proposedNotice(), second] }),
      ),
    [APPROVE_ROUTE]: () => refused(409, "draft_changed"),
    [REJECT_ROUTE]: () => {
      readAgain = true;
      return carriedOut({
        proposal_id: SECOND_PROPOSAL_ID,
        status: "rejected",
      });
    },
  });
  const { props, listAgain } = drawPane();
  await screen.findByRole("heading", { level: 2 });
  const [first, other] = blocks() as [HTMLElement, HTMLElement];

  // The approval is refused by the proposal's own command: its words, as
  // an alert, that the proposal can only be rejected, and Reject alone.
  await userEvent.click(within(first).getByRole("button", { name: "Approve" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(first.contains(alert)).toBe(true);
  expect(
    Array.from(first.querySelector(".inspection-decide")?.children ?? []).map(
      (child) => [child.tagName, child.className, child.textContent],
    ),
  ).toEqual([
    ["P", "error", words],
    ["P", "inspection-decide-stuck", NO_LONGER],
    ["DIV", "form-buttons", "Reject"],
  ]);
  expect(timesInPane(NO_LONGER)).toBe(1);
  expect(buttonsOf(first)).toEqual(["Reject"]);
  expect(first.textContent).not.toMatch(/[a-z]_[a-z]/);
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(listAgain).not.toHaveBeenCalled();

  // The second is rejected, and the pane is read again: its reading now
  // says that the command would refuse the first.
  await userEvent.click(within(other).getByRole("button", { name: "Reject" }));
  await waitFor(() => expect(blocks()).toHaveLength(1));
  const [left] = blocks() as [HTMLElement];
  expect(partsOf(left)).toEqual([
    ["P", "inspection-proposed-words", SENTENCE],
    ["FIGURE", "inspection-compared", null],
    ["FIGURE", "inspection-compared", null],
    ["P", "inspection-proposed-words", words],
    ["P", "inspection-proposed-words", NO_LONGER],
    ["DIV", "inspection-decide", null],
  ]);
  expect(timesInPane(NO_LONGER)).toBe(1);
  expect(timesInPane(words)).toBe(1);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(left.querySelector(".inspection-decide-stuck")).toBeNull();
  expect(buttonsOf(left)).toEqual(["Reject"]);
});

// protects=what must hold whatever else, inspection rule 8 and look rule 12, for the proposed notice: a letter is shown as text and never set as HTML, and the component reads no clock: the two days it writes are the reading's, in words, by the page's one function for a day;
// fails_when=a letter that holds markup is drawn as elements, the file names a way to set HTML, in code or in a comment, builds a calendar object or asks for today, the component is gone from the file, writes a day by another function, or draws the letter by another component than the one of a letter;
// no_claim=one stubbed letter that holds markup, and the source read as text: a clock read through a name put together at run time would not be seen. `Decide.tsx`, `LetterText.tsx` and `Picture.tsx` are held by their own tests.
test("a proposed notice's letter is text, and the pane's file sets no HTML and reads no clock", async () => {
  const marked =
    'Dear owner,\n\n<b>Put it right</b> <img src="/x" alt="x"> <script>window.x = 1</script>';
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        followed({ notice_proposals: [proposedNotice({ letter: marked })] }),
      ),
  });
  drawPane({ user: READ_ONLY, mayAct: false });
  await screen.findByRole("heading", { level: 2 });
  const [block] = blocks() as [HTMLElement];
  expect(
    Array.from(block.querySelectorAll(".inspection-letter-paragraph")).map(
      (paragraph) => paragraph.textContent,
    ),
  ).toEqual(marked.split("\n\n"));
  expect(block.querySelector("b, script")).toBeNull();
  // One picture: the photograph's, and none a letter's text named.
  expect(
    Array.from(block.querySelectorAll("img")).map((picture) =>
      picture.getAttribute("src"),
    ),
  ).toEqual([`/api/inspection-photographs/${PICTURE_MARCH.id}/image`]);

  expect(paneSource.length).toBeGreaterThan(500);
  expect(paneSource).not.toMatch(
    /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML/,
  );
  expect(paneSource).not.toMatch(/\bDate\b|Intl|toLocale|performance\.now/);
  expect(paneSource).not.toMatch(/\btoday\(|\breadersDay\b/);
  expect(paneSource).toMatch(/\bfunction ProposedNoticeOf\(/);
  expect(paneSource).toMatch(/dayInWords\(proposal\.notice_date\)/);
  expect(paneSource).toMatch(/dayInWords\(proposal\.cure_by\)/);
  expect(paneSource).toMatch(/<LetterText text=\{proposal\.letter\} \/>/);
  // The scans see what they look for.
  expect("element.innerHTML = letter;").toMatch(/innerHTML/);
  expect("const now = new Date();").toMatch(/\bDate\b/);
});

// The style sheet, read as text, as `roundStyles.test.ts` reads it. The
// tests run in Node, whose types the screens do not have, so what is used
// of `process` is described here.
type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: { cwd(): string; getBuiltinModule(name: "node:fs"): FileSystem };
};
// Vitest runs in `web/`, the folder that holds `src/`.
const styleSheet = node.process
  .getBuiltinModule("node:fs")
  .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8");

/** What the one rule of the style sheet that begins a line with a
 * selector declares, a property to its value, and where it stands. */
function ruleOf(selector: string): {
  at: number;
  declared: Map<string, string>;
} {
  const opening = `\n${selector} {`;
  expect(styleSheet.split(opening), selector).toHaveLength(2);
  const at = styleSheet.indexOf(opening);
  const body = styleSheet.slice(
    at + opening.length,
    styleSheet.indexOf("}", at),
  );
  const declared = new Map<string, string>();
  for (const line of body.split(";")) {
    const colon = line.indexOf(":");
    if (colon > -1) {
      declared.set(line.slice(0, colon).trim(), line.slice(colon + 1).trim());
    }
  }
  return { at, declared };
}

// protects=S3, "The class names follow the proposed closing's", and look rule 6 as far as the style sheet's text reaches: the parts of a proposed notice stand one under the other with a gap between them, in one column that is no wider than the pane, so that a long word of a letter or a wide picture widens nothing; and its letter stands off by the rule at its side that the draft has in the form that makes a notice;
// fails_when=the block has no rule of its own or two, is no grid, its one column may grow past the pane, its parts have no gap, the letter has no rule at its side or another than the form's draft has, or one of the two rules stands outside the place of the violations' rules, and so in a block for a small window or for paper;
// no_claim=the style sheet is read as text: jsdom lays nothing out, and no browser was opened. How the block looks is judged from the piece's photograph, which a browser file takes. `styles.test.ts` holds that each rule of that place names the page's class, writes no colour and makes nothing scroll, and that the place stands outside every block.
test("the style sheet lays a proposed notice out in one column with a gap, and sets its letter off as the form's draft is", () => {
  const from = styleSheet.indexOf(
    "/* inspections: violations and a letter (w2) */",
  );
  const to = styleSheet.indexOf("/* end of w2 */");
  expect(from).toBeGreaterThan(-1);
  expect(to).toBeGreaterThan(from);

  const block = ruleOf(".inspections-page .inspection-proposed-notice");
  expect(Object.fromEntries(block.declared)).toEqual({
    display: "grid",
    "grid-template-columns": "minmax(0, 1fr)",
    gap: "10px",
  });
  // As a proposed closing's parts stand: a grid with the same gap.
  const closing = ruleOf(".inspections-page .inspection-proposed-closing");
  expect(closing.declared.get("display")).toBe("grid");
  expect(closing.declared.get("gap")).toBe(block.declared.get("gap"));

  const letter = ruleOf(
    ".inspections-page .inspection-proposed-notice .inspection-letter-text",
  );
  const draft = ruleOf(
    ".inspections-page .inspection-form .inspection-letter-text",
  );
  expect(Object.fromEntries(letter.declared)).toEqual({
    "padding-left": "14px",
    "border-left": "3px solid var(--line)",
  });
  for (const property of ["padding-left", "border-left"]) {
    expect(letter.declared.get(property), property).toBe(
      draft.declared.get(property),
    );
  }
  for (const rule of [block, letter]) {
    expect(rule.at).toBeGreaterThan(from);
    expect(rule.at).toBeLessThan(to);
  }
});

// The ten kinds of work, in the order the server gives them.
const KINDS: Kind[] = [
  "proposal",
  "invoice_email",
  "bill_to_approve",
  "bill_to_pay",
  "bank_to_reconcile",
  "month_to_close",
  "packet_to_make",
  "violation_to_notice",
  "photograph_to_look_at",
  "owner_email",
  "owner_question",
  "architectural_request",
];

/** The queue with one proposal that waits, of `make_violation_notice`,
 * as the server sends its item: the page `inspections` with the
 * violation, and the thing of the call with the same target. */
function queueWithAProposedNotice(): Queue {
  const violationOf = {
    association_id: ASSOCIATION_ID,
    violation_id: VIOLATION_ID,
  };
  return {
    scope: "all",
    association: null,
    kinds: KINDS.map((kind) => ({
      kind,
      count: kind === "proposal" ? 1 : 0,
      items:
        kind === "proposal"
          ? [
              {
                association: { id: ASSOCIATION_ID, name: ASSOCIATION_NAME },
                date: "2026-12-03",
                title: "make_violation_notice",
                agent: AGENT,
                reason: null,
                period: null,
                reconciliation: null,
                count: 1,
                total_cents: null,
                due: null,
                target: {
                  page: "inspections",
                  period: null,
                  bank_account_id: null,
                  status: null,
                  questionnaire_id: null,
                  email_id: null,
                  round_id: null,
                  photograph_id: null,
                  question_id: null,
                  submission_id: null,
                  architectural_request_id: null,
                  reserve_plan_id: null,
                  ...violationOf,
                },
                thing: {
                  kind: "violation",
                  command_name: null,
                  name: null,
                  name_set: null,
                  home: "0042",
                  invoice_number: null,
                  amount_cents: null,
                  day: "2026-12-03",
                  period: null,
                  version: null,
                  rule_kind: "lawn",
                  target: {
                    page: "inspections",
                    period: null,
                    bank_account_id: null,
                    packet_id: null,
                    questionnaire_id: null,
                    email_id: null,
                    vendor_id: null,
                    document_id: null,
                    round_id: null,
                    photograph_id: null,
                    question_id: null,
                    submission_id: null,
                    architectural_request_id: null,
                    reserve_plan_id: null,
                    ...violationOf,
                  },
                },
              },
            ]
          : [],
    })),
  };
}

// protects=S3 criterion 17, its second half: on Work a proposed notice is a row whose link holds the command's phrase and the words of its thing, the kind, the home and the notice's day, and leads to the violation's pane, where the proposal is shown with its buttons;
// fails_when=the row of a proposed notice is no link, holds the command's name as stored, lacks the words of its thing, leads to the Audit log, to the list alone or to another violation, or the page it leads to does not show the proposed notice;
// no_claim=the queue and the page's readings are stubbed: the item is written as the server sends one for the page `inspections`, which `server/work/tests/` holds, and the whole app is drawn, with its shell. No browser is used: that the link opens the pane in a browser is the piece's browser file's.
test("on Work the row of a proposed notice leads to the violation's pane, which shows it", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, MANAGER),
    "GET /api/work/queue": () => json(200, queueWithAProposedNotice()),
    [HEADER_ROUTE]: () => json(200, HEADER),
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: () => json(200, LISTED),
    [violationRoute()]: () => json(200, followed()),
  });
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  const link = await within(main).findByRole("link", {
    name: "Make a violation notice · Lawn · Home 0042 · Dec 3, 2026",
  });
  expect(link.getAttribute("href")).toBe(`${PAGE}/violations/${VIOLATION_ID}`);
  expect(
    Array.from(link.closest("tr")?.children ?? []).map(
      (cell) => cell.textContent,
    ),
  ).toEqual([
    "Make a violation notice · Lawn · Home 0042 · Dec 3, 2026",
    "Proposed by Inspection agent",
    "Dec 3, 2026",
    ASSOCIATION_NAME,
  ]);

  // The link is followed: the violation's pane, with the proposed notice.
  await userEvent.click(link);
  await screen.findByRole("heading", {
    level: 2,
    name: "Lawn, 0042, 961 Ashlee Grove",
  });
  expect(parts()).toEqual(["Sightings", "Notices", "Proposed notice"]);
  const [block] = blocks() as [HTMLElement];
  expect(block.firstElementChild?.textContent).toBe(SENTENCE);
  expect(buttonsOf(block)).toEqual(["Approve", "Reject"]);
});
