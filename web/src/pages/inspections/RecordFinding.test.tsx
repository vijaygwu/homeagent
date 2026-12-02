// The form that records a finding on a photograph
// (docs/specs/m4-7-1-inspections.md, "A photograph", criterion 21): the
// kinds it offers, the rule's own text under the chosen kind, the line of
// the weekdays for trash containers, what it says of an open violation,
// what it sends and under which key, its refusals, and what it does after
// a call with no answer.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { json, stubFetch } from "../../test/helpers";
import {
  carriedOut,
  drawRound,
  FINDING_ROUTE,
  finding,
  LIST_ROUTE,
  lost,
  PHOTOGRAPH_0043,
  photograph,
  photographRoute,
  photographs,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0043,
  refused,
  sentBodies,
  waitForBodies,
} from "../../test/inspectionRound";
import {
  AMENDMENT_ID,
  AMENDMENT_TITLE,
  ASSOCIATION_ID,
  DECLARATION_ID,
  DECLARATION_TITLE,
  LAWN_RULE,
  MANAGER,
  RULES_ID,
  RULES_TITLE,
  reading,
  TRASH_RULE,
  VEHICLES_RULE,
} from "../../test/inspections";
import type { Photograph, RoundPhotograph, Rule } from "./reading";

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

type Body = components["schemas"]["Command_record_inspection_finding_Body"];

const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs?state=unfinished&limit=50`;
const PHOTOGRAPH = `GET /api/inspection-photographs/${PHOTOGRAPH_0043}`;
const RECORD = "POST /api/commands/record_inspection_finding";
const UNDER = `/associations/${ASSOCIATION_ID}`;
const OPEN_ADDRESS = `${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`;
const NEW_FINDING = "01960000-0000-7000-8000-000000000350";
const NEW_VIOLATION = "01960000-0000-7000-8000-000000000450";
const SEEN = "Two bins stand at the curb, and it is not a pickup day.";

// The rule lines of the three kinds of
// docs/specs/m4-7-3-three-more-kinds.md: each a section of a made-up
// document of standards, in force, with no pickup day.
const STANDARDS_ID = "01960000-0000-7000-8000-0000000000d4";
const STANDARDS_TITLE =
  "Standards for the Upkeep of Homes of Taylor Homeowners Association";
function standardsRule(
  kind: Rule["kind"],
  ruleId: string,
  number: string,
  heading: string,
  body: string,
): Rule {
  return {
    kind,
    rule_id: ruleId,
    in_force: true,
    pickup_weekday: null,
    document: { id: STANDARDS_ID, title: STANDARDS_TITLE },
    section: { number, heading, body, replaced_by: null },
    recorded_by: "Dana Whitcombe",
    recorded_at: "2026-12-02T17:30:00.000000Z",
  };
}
const WEEDS_RULE = standardsRule(
  "weeds",
  "01960000-0000-7000-8000-0000000000e4",
  "1",
  "Walks and Driveways",
  "Each owner keeps the walk and the driveway of the home free of weeds and of grass growing through the paving.",
);
const MILDEW_RULE = standardsRule(
  "mildew",
  "01960000-0000-7000-8000-0000000000e5",
  "2",
  "Outside Walls",
  "Siding and other outside walls are washed as often as needed, so that no mildew or staining shows from the street.",
);
const MAILBOX_RULE = standardsRule(
  "mailbox",
  "01960000-0000-7000-8000-0000000000e6",
  "3",
  "Mailboxes",
  "A mailbox that leans, has fallen or is broken is set right or replaced by the owner of the home without delay.",
);

/** What the command answers for a finding that was recorded. */
function recorded(opened = true) {
  return carriedOut({
    finding_id: NEW_FINDING,
    violation_id: NEW_VIOLATION,
    opened,
  });
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Record a finding" });
}

function kindField(): HTMLSelectElement {
  return screen.getByLabelText("Kind") as HTMLSelectElement;
}

function seenField(): HTMLTextAreaElement {
  return screen.getByLabelText("What is seen") as HTMLTextAreaElement;
}

function theForm(): HTMLFormElement {
  return document.querySelector("form") as HTMLFormElement;
}

/** The paragraphs of the form that stand outside a field: the rule's
 * text and the sentences under it. */
function sentences(): (string | null)[] {
  return Array.from(theForm().querySelectorAll("p")).map(
    (line) => line.textContent,
  );
}

function press() {
  return userEvent.click(screen.getByRole("button", { name: "Record" }));
}

/** The view with the photograph of home 0043 open, and its pane drawn. */
async function drawOpen(
  routes: Record<string, (request: Request) => Response | Promise<Response>>,
  given: Parameters<typeof drawRound>[1] = {},
  path: string = OPEN_ADDRESS,
) {
  const fetched = stubFetch(routes);
  const props = drawRound(path, given);
  await screen.findByRole("img");
  return { fetched, props };
}

/** Routes for a round with one photograph, which is open. */
function routes(
  shown: () => Photograph,
  record: (request: Request) => Response | Promise<Response>,
  rows: () => RoundPhotograph[] = () => [ROW_0043],
) {
  return {
    [LIST_ROUTE]: () => json(200, photographs(rows())),
    [photographRoute(PHOTOGRAPH_0043)]: () => json(200, shown()),
    [FINDING_ROUTE]: record,
  };
}

// protects=M4-7-1 criterion 21 and look rule 14, and the rule proposed as inspection rule 6: the form that records a finding stands behind its button in the pane; Kind offers the kinds in force that hold no finding on this photograph that was not taken back, and no other; under the chosen kind stands the text of its rule as the reading gives it, the document's title as a link, the section's number, its heading, the amendment where one replaced the section, and its body, so that the person holds the picture to the rule's own words; What is seen takes 1 to 300 characters; the keyboard's place goes to the first field when the form opens and back to the button when it closes; and Cancel closes it and sends nothing;
// fails_when=the form is open when the pane opens, the button stays while it is open, Kind offers a kind that holds a finding that stands or leaves out one that holds none or only one that was taken back, a rule's text stands before a kind is chosen, is another kind's, lacks its document, its section, its heading or its body, or its title is no link to the document, What is seen is no field of a sentence, is not required or takes more than 300 characters, the buttons are worded otherwise, the keyboard's place is not on Kind on opening or not on the button on closing, Cancel sends something or keeps what was typed, or a press with no kind or nothing seen sends a command;
// no_claim=the photograph is stubbed with the three rule lines in force and a finding of the lawn that stands, so that two kinds are offered; the rule's words are the test fixture's, and that the reading sends what `rule_text` gives is the server's tests'.
test("Record a finding opens a form with the kinds that hold no finding, the chosen kind's rule under it, and closes on Cancel", async () => {
  const { fetched } = await drawOpen(
    routes(
      () => photograph({ findings: [finding()], may_withdraw: false }),
      () => recorded(),
    ),
  );
  // No form is open when the pane opens.
  expect(document.querySelector("form")).toBeNull();

  await userEvent.click(opener());
  const form = theForm();
  expect(form.className).toBe("inspection-form");
  expect(form.closest(".inspection-pane")).not.toBeNull();
  expect(screen.queryByRole("button", { name: "Record a finding" })).toBeNull();
  expect(document.activeElement).toBe(kindField());

  // Two fields and two buttons.
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(["Kind", "What is seen"]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Record", "Cancel"]);
  // The lawn holds a finding that stands: it is not offered.
  expect(Array.from(kindField().options).map((option) => option.text)).toEqual([
    "Choose a kind",
    "Trash containers",
    "Vehicles",
  ]);
  expect(kindField().value).toBe("");
  expect(kindField().required).toBe(true);
  expect([
    seenField().tagName,
    seenField().required,
    seenField().maxLength,
    seenField().value,
  ]).toEqual(["TEXTAREA", true, 300, ""]);
  // Nothing of a rule stands before a kind is chosen.
  expect(sentences()).toEqual([]);

  // Vehicles: the rule's own text, with the amendment that replaced the
  // section, and nothing of trash.
  await userEvent.selectOptions(kindField(), "Vehicles");
  expect(sentences()).toEqual([
    `${RULES_TITLE}, section 4.1, Parking`,
    `Replaced by ${AMENDMENT_TITLE}`,
    VEHICLES_RULE.section.body,
  ]);
  expect(VEHICLES_RULE.section.body).toBe(
    "Each home uses its own garage, driveway or assigned space before any guest space. No vehicle may be parked on grass or across a walkway, and inoperable vehicles, trailers and boats are not to be stored in the community.",
  );
  expect(
    within(form)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    [RULES_TITLE, `${UNDER}/documents/${RULES_ID}`],
    [AMENDMENT_TITLE, `${UNDER}/documents/${AMENDMENT_ID}`],
  ]);
  // The rule stands between Kind and What is seen.
  const text = form.querySelector(".inspection-rule-text") as HTMLElement;
  expect(text.previousElementSibling?.contains(kindField())).toBe(true);
  expect(
    text.compareDocumentPosition(seenField()) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  await userEvent.type(seenField(), SEEN);
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  await userEvent.click(opener());
  expect([kindField().value, seenField().value]).toEqual(["", ""]);
  expect(document.activeElement).toBe(kindField());

  // A press with no kind, and one with a kind and nothing seen, send
  // nothing.
  fireEvent.submit(theForm());
  await userEvent.selectOptions(kindField(), "Vehicles");
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();
  expect(fetched.seen().sort()).toEqual([PHOTOGRAPH, LIST].sort());
});

// protects=the spec's line for trash containers: under the rule of trash containers the form says on which weekday they are collected and on which weekday this round was walked, "Collected on Tuesday. This round was walked on a Wednesday.", so that a person does not record containers a rule lets stand out on the pickup day or the day before it; the line stands for trash containers alone, since no other kind has a day;
// fails_when=the line is missing for trash containers, names another weekday for the pickup or for the round, is worded otherwise, or stands under the lawn or under vehicles;
// no_claim=the rule line of the fixture is collected on weekday 1, a Tuesday, and the round was walked on 2025-02-12, a Wednesday; the weekday of a day is `weekday.test.ts`'s, and the names of the weekdays are the one table's.
test("the line of the weekdays stands under trash containers, and under no other kind", async () => {
  await drawOpen(
    routes(
      () => photograph(),
      () => recorded(),
    ),
  );
  await userEvent.click(opener());
  expect(Array.from(kindField().options).map((option) => option.text)).toEqual([
    "Choose a kind",
    "Lawn",
    "Trash containers",
    "Vehicles",
  ]);
  const LINE = "Collected on Tuesday. This round was walked on a Wednesday.";

  await userEvent.selectOptions(kindField(), "Trash containers");
  expect(sentences()).toEqual([
    `${RULES_TITLE}, section 3.2, Trash`,
    TRASH_RULE.section.body,
    LINE,
  ]);
  expect(theForm().querySelector(".inspection-finding-pickup")?.tagName).toBe(
    "P",
  );

  await userEvent.selectOptions(kindField(), "Lawn");
  expect(sentences()).toEqual([
    `${DECLARATION_TITLE}, section 5.8, Maintenance: Landscaping of a Lot`,
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
  ]);
  expect(
    within(theForm())
      .getAllByRole("link")
      .map((link) => link.getAttribute("href")),
  ).toEqual([`${UNDER}/documents/${DECLARATION_ID}`]);
  expect(screen.queryByText(/Collected on/)).toBeNull();

  await userEvent.selectOptions(kindField(), "Vehicles");
  expect(screen.queryByText(/Collected on/)).toBeNull();
  expect(screen.queryByText(/This round was walked on/)).toBeNull();

  // Back to trash containers: the line is there again.
  await userEvent.selectOptions(kindField(), "Trash containers");
  expect(screen.getByText(LINE)).toBeTruthy();
});

// protects=the same line, held to the kind and not to what a rule line happens to hold: the line stands for trash containers alone, so a rule line of the lawn or of vehicles that came with a weekday, which the server never sends, still shows none, and a rule line of trash containers whose weekday is no day of a week shows none rather than half a sentence;
// fails_when=the line is drawn for whichever kind's rule line holds a weekday, or a line of trash containers with a weekday that is none of the seven reads "Collected on ." or names a day;
// no_claim=the rule lines of this test are ones the server does not send: the database holds a weekday exactly for trash containers, from 0 to 6. No test caught the line under the lawn where the form asked only whether a weekday was there; this one was added for that.
test("the line of the weekdays goes by the kind, whatever weekday a rule line holds", async () => {
  await drawOpen(
    routes(
      () =>
        photograph({
          rules: [
            { ...LAWN_RULE, pickup_weekday: 3 },
            { ...TRASH_RULE, pickup_weekday: 9 },
            { ...VEHICLES_RULE, pickup_weekday: 0 },
          ],
        }),
      () => recorded(),
    ),
  );
  await userEvent.click(opener());
  for (const kind of ["Lawn", "Vehicles", "Trash containers"]) {
    await userEvent.selectOptions(kindField(), kind);
    expect(screen.queryByText(/Collected on/), kind).toBeNull();
    expect(screen.queryByText(/This round was walked on/), kind).toBeNull();
    expect(
      theForm().querySelector(".inspection-finding-pickup"),
      kind,
    ).toBeNull();
  }
});

// protects=M4-7-3 criterion 22: the form that records a finding offers the kinds in force, as it did with three: where a rule line of each of the six kinds is in force it offers the six, in their order, each under its stored value; under a new kind stands the text of that kind's own rule, the section of the standards, and no line of the weekdays, since none of the three has a pickup day, while trash containers keep theirs; and a finding of a new kind is sent with its kind as stored;
// fails_when=a new kind in force is not offered, the six stand in another order than the kinds, a new kind is offered under its name on a page in the place of its stored value, the rule under a new kind is another kind's or lacks its section's text, "Collected on" stands under weeds, mildew or the mailbox or is gone under trash containers, or the payload of a finding of the mailbox holds another kind;
// no_claim=the photograph's reading is stubbed with six rule lines in force, in the order the server sends them, which is the order of the kinds: the form draws them as they come, and that the reading sends them so is the server's tests'.
test("with a rule of each of the six kinds in force the form offers the six in their order, each new kind with its own rule and no weekday", async () => {
  const { fetched } = await drawOpen(
    routes(
      () =>
        photograph({
          rules: [
            LAWN_RULE,
            TRASH_RULE,
            VEHICLES_RULE,
            WEEDS_RULE,
            MILDEW_RULE,
            MAILBOX_RULE,
          ],
        }),
      () => recorded(),
    ),
  );
  await userEvent.click(opener());
  expect(Array.from(kindField().options).map((option) => option.text)).toEqual([
    "Choose a kind",
    "Lawn",
    "Trash containers",
    "Vehicles",
    "Weeds",
    "Mildew",
    "Mailbox",
  ]);
  expect(Array.from(kindField().options).map((option) => option.value)).toEqual(
    ["", "lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"],
  );

  // Each new kind: its own section of the standards, and no weekday.
  for (const [name, rule] of [
    ["Weeds", WEEDS_RULE],
    ["Mildew", MILDEW_RULE],
    ["Mailbox", MAILBOX_RULE],
  ] as const) {
    await userEvent.selectOptions(kindField(), name);
    expect(kindField().value, name).toBe(rule.kind);
    expect(sentences(), name).toEqual([
      `${STANDARDS_TITLE}, section ${rule.section.number}, ${rule.section.heading}`,
      rule.section.body,
    ]);
    expect(
      within(theForm())
        .getAllByRole("link")
        .map((link) => link.getAttribute("href")),
      name,
    ).toEqual([`${UNDER}/documents/${STANDARDS_ID}`]);
    expect(screen.queryByText(/Collected on/), name).toBeNull();
    expect(
      theForm().querySelector(".inspection-finding-pickup"),
      name,
    ).toBeNull();
  }
  expect(sentences()).toEqual([
    `${STANDARDS_TITLE}, section 3, Mailboxes`,
    "A mailbox that leans, has fallen or is broken is set right or replaced by the owner of the home without delay.",
  ]);
  // Trash containers keep their line.
  await userEvent.selectOptions(kindField(), "Trash containers");
  expect(
    screen.getByText(
      "Collected on Tuesday. This round was walked on a Wednesday.",
    ),
  ).toBeTruthy();

  // A finding of the mailbox is sent with its kind as stored.
  const LEANS = "The mailbox leans toward the street.";
  await userEvent.selectOptions(kindField(), "Mailbox");
  await userEvent.type(seenField(), LEANS);
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    photograph_id: PHOTOGRAPH_0043,
    kind: "mailbox",
    observation: LEANS,
  });
});

// protects=the line of the weekdays, held to the kind for the three new kinds as the test above holds it for the three earlier ones: the line stands for trash containers alone, so a rule line of weeds, of mildew or of the mailbox that came with a weekday, which the server never sends, still shows none;
// fails_when=the line is drawn for every kind that is neither the lawn nor vehicles, or for whichever kind's rule line holds a weekday, so that a new kind reads "Collected on" as trash containers do;
// no_claim=the rule lines of this test are ones the server does not send: the database holds a weekday exactly for trash containers.
test("the line of the weekdays stands under no new kind, whatever weekday its rule line holds", async () => {
  await drawOpen(
    routes(
      () =>
        photograph({
          rules: [
            TRASH_RULE,
            { ...WEEDS_RULE, pickup_weekday: 1 },
            { ...MILDEW_RULE, pickup_weekday: 2 },
            { ...MAILBOX_RULE, pickup_weekday: 0 },
          ],
        }),
      () => recorded(),
    ),
  );
  await userEvent.click(opener());
  for (const kind of ["Weeds", "Mildew", "Mailbox"]) {
    await userEvent.selectOptions(kindField(), kind);
    expect(screen.queryByText(/Collected on/), kind).toBeNull();
    expect(screen.queryByText(/This round was walked on/), kind).toBeNull();
    expect(
      theForm().querySelector(".inspection-finding-pickup"),
      kind,
    ).toBeNull();
  }
  // Trash containers, beside them, keep the line.
  await userEvent.selectOptions(kindField(), "Trash containers");
  expect(
    screen.getByText(
      "Collected on Tuesday. This round was walked on a Wednesday.",
    ),
  ).toBeTruthy();
});

// protects=M4-7-3 criterion 22, "a form that offers a kind in force": the form offers the kinds whose rule the photograph's reading sends as in force, and no other: where mildew alone is in force it offers that one kind, though the table of the kinds holds six and the page's own reading holds a line of every kind, five of them withdrawn; and its finding is sent as mildew;
// fails_when=the form offers a kind that is not in force, as when it lists every kind of the table or the lines of the page's reading, in force or not, offers no kind at all, shows another kind's rule under mildew, or sends another kind;
// no_claim=which lines are in force is the server's to say: the photograph's reading is stubbed with the one line, and the page's reading with six lines of which five are not in force. That the server sends a photograph the lines in force and no other is its tests'.
test("with only the rule for mildew in force the form offers that kind and no other", async () => {
  const notInForce = (rule: Rule): Rule => ({ ...rule, in_force: false });
  const { fetched } = await drawOpen(
    routes(
      () => photograph({ rules: [MILDEW_RULE] }),
      () => recorded(),
    ),
    {
      reading: reading({
        rules: [
          notInForce(LAWN_RULE),
          notInForce(TRASH_RULE),
          notInForce(VEHICLES_RULE),
          notInForce(WEEDS_RULE),
          MILDEW_RULE,
          notInForce(MAILBOX_RULE),
        ],
      }),
    },
  );
  await userEvent.click(opener());
  expect(Array.from(kindField().options).map((option) => option.text)).toEqual([
    "Choose a kind",
    "Mildew",
  ]);
  expect(Array.from(kindField().options).map((option) => option.value)).toEqual(
    ["", "mildew"],
  );

  await userEvent.selectOptions(kindField(), "Mildew");
  expect(sentences()).toEqual([
    `${STANDARDS_TITLE}, section 2, Outside Walls`,
    "Siding and other outside walls are washed as often as needed, so that no mildew or staining shows from the street.",
  ]);
  const STAINS = "Dark streaks run down the wall beside the door.";
  await userEvent.type(seenField(), STAINS);
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    photograph_id: PHOTOGRAPH_0043,
    kind: "mildew",
    observation: STAINS,
  });
});

// protects=the spec's sentence for a home that has an open violation of the chosen kind: the form says that the home has one, the day it was first seen, in words, and that the finding is added to it, so that the person knows the finding opens no second violation; for a kind with no open violation it says nothing of the kind;
// fails_when=the sentence is missing for the kind that has an open violation, is worded otherwise, prints the day as stored, names another violation's day, or stands under a kind that has none;
// no_claim=the photograph's reading is stubbed with one open violation, of vehicles; that it sends the home's violations that are not closed, and that the command adds the finding to one, is the server's tests'.
test("where the home has an open violation of the chosen kind, the form says the finding is added to it", async () => {
  await drawOpen(
    routes(
      () =>
        photograph({
          open_violations: [
            {
              id: "01960000-0000-7000-8000-000000000444",
              kind: "vehicles",
              status: "noticed",
              first_seen: "2025-01-15",
            },
          ],
        }),
      () => recorded(false),
    ),
  );
  await userEvent.click(opener());
  const SENTENCE =
    "This home has an open violation for this kind, first seen on Jan 15, 2025. The finding is added to it.";

  await userEvent.selectOptions(kindField(), "Vehicles");
  expect(sentences().at(-1)).toBe(SENTENCE);
  expect(theForm().querySelector(".inspection-finding-open")?.tagName).toBe(
    "P",
  );
  for (const kind of ["Lawn", "Trash containers"]) {
    await userEvent.selectOptions(kindField(), kind);
    expect(screen.queryByText(/open violation/), kind).toBeNull();
  }
});

// protects=the spec's command and what follows it: Record sends `record_inspection_finding` with the photograph, the kind and what is seen, and nothing else, under the key `keyFor` gives the person signed in, the command and the photograph with the number of findings it holds; after it the form closes, the keyboard's place returns to the button, the page's reading, the list and the pane are read again, so that the finding stands in the pane and in the row, and what waits is said to have changed, once; and what a person typed is shown as text, never set as HTML;
// fails_when=the payload holds another name, another photograph, the kind's name in the place of its stored value or the text cut, changed or trimmed, the key is asked for another person, another command or a row without the number of findings, the form stays open after the finding was recorded, the keyboard's place is not on the button, one of the three readings is not asked again or the pane is asked before the list, what waits is not said to have changed or is said twice, or a `<b>` a person typed becomes an element of the page;
// no_claim=the command and the readings are stubbed, and the readings answer with the finding once the command was sent; `waitingChanged` is the function the frame hands a view, and that it invalidates the count beside the side links is `pages/Inspections.test.tsx`'s.
test("Record sends the photograph, the kind and what is seen under the key of the photograph and its number of findings, and then everything is read again", async () => {
  // With a space before it and two after it: what is sent is what was
  // typed, to the character.
  const TYPED =
    ' A trailer <b>and</b> a boat stand on the driveway & "more".  ';
  let done = false;
  const added = finding({
    id: NEW_FINDING,
    kind: "vehicles",
    observation: TYPED,
    violation_id: NEW_VIOLATION,
    recorded_by: MANAGER.label,
  });
  const { fetched, props } = await drawOpen(
    routes(
      () => photograph(done ? { findings: [added], may_withdraw: false } : {}),
      () => {
        done = true;
        return recorded();
      },
      () =>
        done
          ? [
              {
                ...ROW_0043,
                state: "finding_recorded",
                findings: [
                  {
                    id: NEW_FINDING,
                    kind: "vehicles",
                    observation: TYPED,
                    violation_id: NEW_VIOLATION,
                    taken_back: false,
                  },
                ],
              },
            ]
          : [ROW_0043],
    ),
    {},
    // Under All, so that the row stays in the list once it holds a
    // finding.
    `${ROUND_PAGE}?state=all&photograph=${PHOTOGRAPH_0043}`,
  );
  const LIST_ALL = `GET /api/inspection-rounds/${ROUND_ID}/photographs?limit=50`;
  await userEvent.click(opener());
  await userEvent.selectOptions(kindField(), "Vehicles");
  // Typed as one text: the keyboard of the test reads `[` and `{` as
  // keys of its own, and this text holds neither.
  await userEvent.type(seenField(), TYPED);
  expect(seenField().value).toBe(TYPED);
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());

  // The one command, with the three names and nothing else.
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    photograph_id: PHOTOGRAPH_0043,
    kind: "vehicles",
    observation: TYPED,
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  // The key is the one `keyFor` gave for this person, this command and
  // the photograph with the number of findings it held: none.
  expect(keys.asked).toEqual([
    {
      scope: {
        userId: MANAGER.id,
        command: "record_inspection_finding",
        rowId: `${PHOTOGRAPH_0043}:0`,
      },
      payload: bodies[0]?.payload,
      key: bodies[0]?.idempotency_key,
    },
  ]);
  expect(bodies[0]?.idempotency_key).toBeTruthy();

  // The finding stands in the pane, as text.
  const pane = document.querySelector(".inspection-pane") as HTMLElement;
  await waitFor(() =>
    expect(
      Array.from(pane.querySelectorAll("ul > li p")).map(
        (line) => line.textContent,
      ),
    ).toEqual(["Vehicles", TYPED, `Recorded by ${MANAGER.label}`, "Violation"]),
  );
  // And in its row of the list, as text too.
  const table = screen.getByRole("table", { name: "Round of Feb 12, 2025" });
  await waitFor(() =>
    expect(
      Array.from(table.querySelectorAll(".inspection-finding-seen")).map(
        (line) => line.textContent,
      ),
    ).toEqual([TYPED]),
  );
  expect(document.querySelector("b")).toBeNull();

  // The page's reading, then the list, then the pane; and what waits,
  // once.
  await waitFor(() => expect(props.waitingChanged).toHaveBeenCalledTimes(1));
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  const asked = fetched.seen();
  expect(asked.slice(0, 2).sort()).toEqual([PHOTOGRAPH, LIST_ALL].sort());
  expect(asked.slice(2)).toEqual([RECORD, LIST_ALL, PHOTOGRAPH]);
  // Closed, with the place on the button: two kinds are still offered.
  expect(document.activeElement).toBe(opener());
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=the spec's rule of the finding's key: a press sent twice is one call, which the server answers with what the first did; another sentence or another kind is another call; and the row of the key is the photograph with the number of findings it holds, so that the same sentence typed again after a finding was taken back is a new call, where the old key would have the server answer with the finding that was taken back and record nothing;
// fails_when=an unchanged form pressed again goes out under a new key, a changed sentence or a changed kind goes out under the key of the one before, the key is asked for a row without the number of findings, or the same kind and sentence, typed again once the photograph holds one finding more, goes out under the key it had;
// no_claim=the command is stubbed: it refuses the first presses, so that the form stays, and then records one; the photograph's reading then holds that finding as one that was taken back, as it would once its violation was closed as withdrawn. That a key is a UUID is `idempotency.test.ts`'s.
test("the same finding pressed again keeps its key, another gets another, and the same sentence after one more finding is a new call", async () => {
  let refuses = true;
  let held = 0;
  const { fetched, props } = await drawOpen(
    routes(
      () =>
        photograph(
          held === 0
            ? {}
            : {
                findings: [
                  finding({ kind: "trash_containers", taken_back: true }),
                ],
                may_withdraw: false,
              },
        ),
      () => {
        if (refuses) {
          return refused(409, "no_rule");
        }
        held = 1;
        return recorded();
      },
    ),
  );
  await userEvent.click(opener());
  await userEvent.selectOptions(kindField(), "Trash containers");
  await userEvent.type(seenField(), SEEN);
  await press();
  await screen.findByRole("alert");
  // The same press again.
  await press();
  await waitForBodies(fetched.calls, 2);
  // Another sentence.
  await userEvent.type(seenField(), " Again.");
  await press();
  await waitForBodies(fetched.calls, 3);
  // Another kind, with the sentence of the first press.
  await userEvent.clear(seenField());
  await userEvent.type(seenField(), SEEN);
  await userEvent.selectOptions(kindField(), "Vehicles");
  await press();
  await waitForBodies(fetched.calls, 4);
  // The first press once more, and this time it is recorded.
  await userEvent.selectOptions(kindField(), "Trash containers");
  refuses = false;
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  // The finding was taken back since: the photograph holds one finding,
  // and the same kind and sentence are typed again.
  await waitFor(() =>
    expect(document.querySelectorAll(".inspection-pane ul > li")).toHaveLength(
      1,
    ),
  );
  await userEvent.click(opener());
  await userEvent.selectOptions(kindField(), "Trash containers");
  await userEvent.type(seenField(), SEEN);
  await press();
  await waitForBodies(fetched.calls, 6);
  // Both findings that were recorded said that what waits has changed.
  await waitFor(() => expect(props.waitingChanged).toHaveBeenCalledTimes(2));

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(
    bodies.map((body) => [body.payload.kind, body.payload.observation]),
  ).toEqual([
    ["trash_containers", SEEN],
    ["trash_containers", SEEN],
    ["trash_containers", `${SEEN} Again.`],
    ["vehicles", SEEN],
    ["trash_containers", SEEN],
    ["trash_containers", SEEN],
  ]);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  // Five keys among the six presses: the second press alone repeats one.
  // A row remembers its last payload and no earlier one, so the fifth
  // press, which holds what the first held, has a key of its own.
  expect(new Set(sentKeys).size).toBe(5);
  // The same kind and sentence as the fifth, one finding later: a new
  // call.
  expect(bodies[5]?.payload).toEqual(bodies[4]?.payload);
  expect(sentKeys[5]).not.toBe(sentKeys[4]);

  // Each key was the one `keyFor` gave, for this person, this command,
  // and the photograph with the number of findings it then held.
  const row = (count: number) => ({
    userId: MANAGER.id,
    command: "record_inspection_finding",
    rowId: `${PHOTOGRAPH_0043}:${count}`,
  });
  expect(keys.asked.map((one) => one.scope)).toEqual([
    row(0),
    row(0),
    row(0),
    row(0),
    row(0),
    row(1),
  ]);
  expect(keys.asked.map((one) => one.key)).toEqual(sentKeys);
});

// protects=M4-7-1 criterion 21: every refusal this form can meet is an alert in the form, in the spec's words: that the photograph was withdrawn, that no rule of the kind is in force, that the photograph already holds a finding of the kind, that it was used to close a violation of the kind as put right, that a violation of the kind was put right at this home in the same round or a later one, that the role cannot do this for a 403, and that it could not be saved for anything else; the form stays as it was, so that the person can change the kind or the sentence;
// fails_when=a refusal closes the form, empties a field, shows a code, shows another code's sentence, is no alert, stands outside the form, leaves a button disabled, a reading is asked again after a refusal, or what waits is said to have changed though nothing was recorded;
// no_claim=the command is stubbed with one refusal at a time; the table of every code's words is `refusals.test.ts`'s, and that the server refuses with these codes is the server's tests'.
test.each([
  [409, "withdrawn", "This photograph was withdrawn."],
  [409, "no_rule", "No rule of this kind is in force for this association."],
  [
    409,
    "already_recorded",
    "This photograph already holds a finding of this kind.",
  ],
  [
    409,
    "shows_it_put_right",
    "This photograph was used to close a violation of this kind as put right.",
  ],
  [
    409,
    "not_after_cure",
    "A violation of this kind was put right at this home in the same round or a later one.",
  ],
  [403, "role_not_allowed", "Your role cannot do this."],
  [409, "something_new", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const { fetched, props } = await drawOpen(
    routes(
      () => photograph(),
      () => refused(status, code),
    ),
  );
  await userEvent.click(opener());
  await userEvent.selectOptions(kindField(), "Lawn");
  await userEvent.type(seenField(), SEEN);
  await press();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  expect(theForm().contains(alert)).toBe(true);
  // The form is as it was, and its buttons can be pressed again.
  expect([kindField().value, seenField().value]).toEqual(["lawn", SEEN]);
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  // Nothing was read again, and nothing that waits has changed.
  expect(fetched.seen().slice(2)).toEqual([RECORD]);
  expect(props.readAgain).not.toHaveBeenCalled();
  expect(props.waitingChanged).not.toHaveBeenCalled();
  // Cancel closes it, and the next opening says nothing of the last.
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await userEvent.click(opener());
  expect(screen.queryByRole("alert")).toBeNull();
});

/** A promise a test settles when it chooses to. */
function gate() {
  let open: (answered: boolean) => void = () => {};
  const promise = new Promise<boolean>((resolve) => {
    open = resolve;
  });
  return { promise, open };
}

// protects=Bills page rule 5, as this page keeps it: after a call with no answer nothing more is sent until the page's reading has been asked again; while that reading is on its way neither button of the form can be pressed and a second press sends nothing; the list and the pane are then read again too, the form says that the result is not known, and the same press goes out under the same key, so that a finding the server did record is not recorded twice;
// fails_when=after a call with no answer the form closes as if the finding were recorded, says that it was refused, says that what waits has changed, lets a second command out before the reading was answered, asks no reading, does not read the list or the pane again, or sends the next press under a new key;
// no_claim=the lost answer is a fetch that rejects; the page's reading is a function of the test that answers when the test lets it; the photograph is read again with no finding, as it stands where the command was not carried out.
test("after a call with no answer nothing more is sent until the reading has been asked again, and the same press keeps its key", async () => {
  let answers = false;
  const asked = gate();
  const { fetched, props } = await drawOpen(
    routes(
      () => photograph(),
      () => (answers ? recorded() : lost()),
    ),
    { readAgain: vi.fn(() => asked.promise) },
  );
  await userEvent.click(opener());
  await userEvent.selectOptions(kindField(), "Lawn");
  await userEvent.type(seenField(), SEEN);
  await press();
  await waitFor(() => expect(props.readAgain).toHaveBeenCalledTimes(1));

  // The reading is on its way: nothing can be pressed, and a press that
  // reaches the form all the same sends nothing.
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(true);
  }
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen().slice(2)).toEqual([RECORD]);
  expect(screen.queryByRole("alert")).toBeNull();

  // The reading was answered: the list and the pane are read again, and
  // the form says what is known.
  asked.open(true);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(fetched.seen().slice(2)).toEqual([RECORD, LIST, PHOTOGRAPH]);
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect([kindField().value, seenField().value]).toEqual(["lawn", SEEN]);

  // The same press, under the same key: the server answers what it did.
  answers = true;
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(2);
  expect(bodies[1]).toEqual(bodies[0]);
  await waitFor(() => expect(props.waitingChanged).toHaveBeenCalledTimes(1));
});
