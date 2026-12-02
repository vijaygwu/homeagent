// The rule lines of an association (docs/specs/m4-7-1-inspections.md,
// "Rules", criteria 21 and 22, and docs/specs/m4-7-3-three-more-kinds.md,
// criterion 22): a card for each of the six kinds, the form that records
// a line behind its button, its key, its refusals, and who is offered the
// button.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  AMENDMENT_ID,
  AMENDMENT_TITLE,
  ASSOCIATION_ID,
  DECLARATION_ID,
  DECLARATION_TITLE,
  DOCUMENTS,
  LAWN_RULE,
  MANAGER,
  PAGE,
  READ_ONLY,
  READING_ROUTE,
  RULES_ID,
  RULES_TITLE,
  reading,
  signedInAs,
  TRASH_RULE,
  VEHICLES_RULE,
} from "../../test/inspections";
import { Inspections } from "../Inspections";
import type { Rule, RuleDocument } from "./reading";

// What `keyFor` was asked with, in order: the function is the real one,
// and each call of it is kept here beside it.
const keys = vi.hoisted(() => ({ scopes: [] as unknown[] }));
vi.mock("../../idempotency", async (original) => {
  const real = await original<typeof import("../../idempotency")>();
  return {
    ...real,
    keyFor: (scope: KeyScope, payload: unknown) => {
      keys.scopes.push(scope);
      return real.keyFor(scope, payload);
    },
  };
});
beforeEach(() => {
  keys.scopes.length = 0;
});

type Body = components["schemas"]["Command_record_inspection_rule_Body"];

const RECORD = "POST /api/commands/record_inspection_rule";
const READ = `GET /api/associations/${ASSOCIATION_ID}/inspections`;
const DOCUMENTS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/inspection-documents`;
// The same request, as the list of what was asked writes it.
const DOCS = DOCUMENTS_ROUTE;
const UNDER = `/associations/${ASSOCIATION_ID}`;

const NOTE =
  "A finding can be recorded only for a kind whose rule is in force. The rule is the section's own text. The words under a kind's name say what the kind is about and are not a rule.";

// The document the three kinds of docs/specs/m4-7-3-three-more-kinds.md
// cite, with its three sections: made up for this project, as the world's
// own standards of upkeep are.
const STANDARDS_ID = "01960000-0000-7000-8000-0000000000d4";
const STANDARDS_TITLE =
  "Standards for the Upkeep of Homes of Taylor Homeowners Association";
const STANDARDS: RuleDocument = {
  id: STANDARDS_ID,
  title: STANDARDS_TITLE,
  sections: [
    { number: "1", heading: "Walks and Driveways" },
    { number: "2", heading: "Outside Walls" },
    { number: "3", heading: "Mailboxes" },
  ],
};

/** A rule line of a new kind: a section of the standards, in force, with
 * no pickup day, as recorded. */
function standardsRule(
  kind: Rule["kind"],
  ruleId: string,
  number: string,
  body: string,
  recordedAt: string,
): Rule {
  const heading = STANDARDS.sections.find(
    (section) => section.number === number,
  )?.heading;
  return {
    kind,
    rule_id: ruleId,
    in_force: true,
    pickup_weekday: null,
    document: { id: STANDARDS_ID, title: STANDARDS_TITLE },
    section: { number, heading: heading ?? "", body, replaced_by: null },
    recorded_by: "Dana Whitcombe",
    recorded_at: recordedAt,
  };
}
const WEEDS_RULE = standardsRule(
  "weeds",
  "01960000-0000-7000-8000-0000000000e4",
  "1",
  "Each owner keeps the walk and the driveway of the home free of weeds and of grass growing through the paving.",
  "2026-12-02T17:30:00.000000Z",
);
const MILDEW_RULE = standardsRule(
  "mildew",
  "01960000-0000-7000-8000-0000000000e5",
  "2",
  "Siding and other outside walls are washed as often as needed, so that no mildew or staining shows from the street.",
  "2026-12-02T17:31:00.000000Z",
);
const MAILBOX_RULE = standardsRule(
  "mailbox",
  "01960000-0000-7000-8000-0000000000e6",
  "3",
  "A mailbox that leans, has fallen or is broken is set right or replaced by the owner of the home without delay.",
  "2026-12-02T17:32:00.000000Z",
);

/** The page at the rules' address, as a person of a role or as nobody:
 * the view is drawn by the frame, which asks the reading. */
function drawAs(user: StaffUser | null) {
  signedInAs(user);
  return renderAt(`${PAGE}/rules`, <Inspections />);
}

/** The card of a kind: the region named by the kind's name. */
function cardOf(kind: string): HTMLElement {
  return screen.getByRole("region", { name: kind });
}

/** The lines of a card: the text of each of its elements that holds text
 * and no element of its own but a link or a time. */
function linesOf(card: HTMLElement): (string | null)[] {
  return Array.from(card.querySelectorAll("h2, p")).map(
    (line) => line.textContent,
  );
}

function recorded() {
  return json(200, {
    outcome: "executed",
    result: { rule_id: "01960000-0000-7000-8000-0000000000e9" },
    audit_id: "01960000-0000-7000-8000-00000000aaa1",
  });
}

function refused(status: number, code: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: "",
    audit_id: "01960000-0000-7000-8000-00000000aaa2",
  });
}

/** The bodies of the commands sent so far, in order. */
function sentBodies(calls: Request[]): Promise<Body[]> {
  return Promise.all(
    calls
      .filter((request) => request.method === "POST")
      .map((request) => request.clone().json() as Promise<Body>),
  );
}

/** Waits until so many commands were sent. */
async function waitForBodies(calls: Request[], count: number) {
  await waitFor(() =>
    expect(calls.filter((request) => request.method === "POST")).toHaveLength(
      count,
    ),
  );
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Record a rule" });
}

function field(label: string): HTMLSelectElement {
  return screen.getByLabelText(label) as HTMLSelectElement;
}

/** The choices of a list, as their words. */
function choices(label: string): (string | null)[] {
  return Array.from(field(label).options).map((option) => option.textContent);
}

/** Opens the form and waits for the documents to arrive. */
async function openForm() {
  await userEvent.click(opener());
  await waitFor(() => expect(choices("Document")).toHaveLength(3));
}

// protects=a person reads, for each of the six kinds, what the kind is about and the rule that stands for it: the document it cites, as a link to that document, the section's number, heading and own text, where an amendment stands in the section's place the amendment's title, for trash containers the day they are collected, and who recorded the line and when; a kind of docs/specs/m4-7-3-three-more-kinds.md that has no line yet has its card all the same, which says that no rule is recorded (M4-7-3 criterion 22); and under the cards the sentence that says the product's words are no rule (the rule proposed as inspection rule 6);
// fails_when=a kind has no card, as when the view draws only the kinds that have a line, the cards stand in another order, a kind's name or the product's words differ from the spec's table by a letter, the document's title is no link or leads elsewhere, the section's number, heading or text is missing or another's, "Replaced by" is missing where the section was replaced or stands where it was not, "Collected on" is missing for trash containers, names another day or stands on another kind, who recorded the line or when is missing, the time is cut or is no `time` element, "No rule recorded." stands on a kind that has a line or is missing on one that has none, or the sentence under the cards is missing or worded otherwise;
// no_claim=the reading is stubbed with the three lines of the three earlier kinds and none of the three new ones, as a company is that has not recorded its standards of upkeep; that the heading and the text are the amendment's where one replaced the section is the server's one rule, held by its tests. The tests run in the zone of Los Angeles.
test("each of the six kinds has a card with its words and the line that stands or that none is recorded, and the sentence stands under them", async () => {
  const fetched = stubFetch({ [READING_ROUTE]: () => json(200, reading()) });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });

  // Six cards, in the order of the kinds, and then the sentence.
  const cards = Array.from(
    document.querySelectorAll("section.inspection-rule"),
  );
  expect(cards.map((card) => card.querySelector("h2")?.textContent)).toEqual([
    "Lawn",
    "Trash containers",
    "Vehicles",
    "Weeds",
    "Mildew",
    "Mailbox",
  ]);
  const note = cards[5]?.nextElementSibling;
  expect([note?.tagName, note?.className, note?.textContent]).toEqual([
    "P",
    "inspection-note",
    NOTE,
  ]);

  expect(linesOf(cardOf("Lawn"))).toEqual([
    "Lawn",
    "The lawn and the planting of a home, where the owner keeps them.",
    `${DECLARATION_TITLE}, section 5.8, Maintenance: Landscaping of a Lot`,
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    "Recorded by Dana Whitcombe on Dec 1, 2026, 9:03 AM PST",
  ]);
  expect(linesOf(cardOf("Trash containers"))).toEqual([
    "Trash containers",
    "Trash and recycling containers, bags and bulky items, and when they may be out.",
    `${RULES_TITLE}, section 3.2, Trash`,
    "Trash and recycling are kept in covered bins out of sight from the street except on pickup day. Nothing may be left beside the bins, and large items must be hauled off by the resident they belong to.",
    "Collected on Tuesday",
    "Recorded by Dana Whitcombe on Dec 1, 2026, 9:04 AM PST",
  ]);
  expect(linesOf(cardOf("Vehicles"))).toEqual([
    "Vehicles",
    "Where a vehicle may stand, and what may not be kept at a home.",
    `${RULES_TITLE}, section 4.1, Parking`,
    `Replaced by ${AMENDMENT_TITLE}`,
    "Each home uses its own garage, driveway or assigned space before any guest space. No vehicle may be parked on grass or across a walkway, and inoperable vehicles, trailers and boats are not to be stored in the community.",
    "Recorded by manager@alder.example.com on Dec 2, 2026, 12:15 AM PST",
  ]);
  // The three kinds that have no line: the name, the product's words and
  // that no rule is recorded.
  expect(linesOf(cardOf("Weeds"))).toEqual([
    "Weeds",
    "Weeds in the walk and the driveway of a home, where the owner keeps them.",
    "No rule recorded.",
  ]);
  expect(linesOf(cardOf("Mildew"))).toEqual([
    "Mildew",
    "Mildew and stains on the outside walls of a home, where the owner keeps them.",
    "No rule recorded.",
  ]);
  expect(linesOf(cardOf("Mailbox"))).toEqual([
    "Mailbox",
    "A home's mailbox and its post.",
    "No rule recorded.",
  ]);

  // The document's title is the link to the document, and the amendment's
  // to the amendment.
  const links = (kind: string) =>
    within(cardOf(kind))
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]);
  expect(links("Lawn")).toEqual([
    [DECLARATION_TITLE, `${UNDER}/documents/${DECLARATION_ID}`],
  ]);
  expect(links("Trash containers")).toEqual([
    [RULES_TITLE, `${UNDER}/documents/${RULES_ID}`],
  ]);
  expect(links("Vehicles")).toEqual([
    [RULES_TITLE, `${UNDER}/documents/${RULES_ID}`],
    [AMENDMENT_TITLE, `${UNDER}/documents/${AMENDMENT_ID}`],
  ]);
  // When a line was recorded is a time, with the value the server sent.
  const time = cardOf("Lawn").querySelector("time");
  expect(time?.getAttribute("datetime")).toBe(LAWN_RULE.recorded_at);
  expect(time?.getAttribute("title")).toBe("2026-12-01 17:03:11 UTC");
  // No state stands on a line that is in force, and nothing is a pill.
  expect(document.querySelector(".pill")).toBeNull();
  expect(screen.queryByText("Withdrawn")).toBeNull();
  // "No rule recorded." stands three times, on the three cards above, and
  // so on no kind that has a line.
  expect(screen.getAllByText("No rule recorded.")).toHaveLength(3);
  // The view asks nothing of its own: the lines are the page's reading.
  expect(fetched.seen()).toEqual([READ]);
});

// protects=M4-7-3 criterion 22 and the first part of its browser file, as a page test: where an association has a rule line of each of the six kinds, no card says that no rule is recorded, and the three new kinds each show their line as every kind does: the standards of upkeep as a link to that document, the section's number and heading, the section's own text under it, and who recorded the line and when; none of the three shows a day of collection;
// fails_when=a card of a new kind shows "No rule recorded." though it has a line, shows another kind's section, lacks the section's number, heading or text, has a title that is no link or leads elsewhere than the document, gains "Collected on", or the six cards stand in another order than the kinds;
// no_claim=the reading is stubbed with six lines, the three new ones citing a made-up document of three sections in the wording of this project's own templates; that the world's files give each association such lines is the server's tests' and the browser file's.
test("with a line of each of the six kinds, each new kind's card cites its section and shows the section's own text", async () => {
  stubFetch({
    [READING_ROUTE]: () =>
      json(
        200,
        reading({
          rules: [
            LAWN_RULE,
            TRASH_RULE,
            VEHICLES_RULE,
            WEEDS_RULE,
            MILDEW_RULE,
            MAILBOX_RULE,
          ],
        }),
      ),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });

  expect(
    Array.from(document.querySelectorAll("section.inspection-rule h2")).map(
      (heading) => heading.textContent,
    ),
  ).toEqual([
    "Lawn",
    "Trash containers",
    "Vehicles",
    "Weeds",
    "Mildew",
    "Mailbox",
  ]);
  expect(screen.queryByText("No rule recorded.")).toBeNull();

  expect(linesOf(cardOf("Weeds"))).toEqual([
    "Weeds",
    "Weeds in the walk and the driveway of a home, where the owner keeps them.",
    `${STANDARDS_TITLE}, section 1, Walks and Driveways`,
    "Each owner keeps the walk and the driveway of the home free of weeds and of grass growing through the paving.",
    "Recorded by Dana Whitcombe on Dec 2, 2026, 9:30 AM PST",
  ]);
  expect(linesOf(cardOf("Mildew"))).toEqual([
    "Mildew",
    "Mildew and stains on the outside walls of a home, where the owner keeps them.",
    `${STANDARDS_TITLE}, section 2, Outside Walls`,
    "Siding and other outside walls are washed as often as needed, so that no mildew or staining shows from the street.",
    "Recorded by Dana Whitcombe on Dec 2, 2026, 9:31 AM PST",
  ]);
  expect(linesOf(cardOf("Mailbox"))).toEqual([
    "Mailbox",
    "A home's mailbox and its post.",
    `${STANDARDS_TITLE}, section 3, Mailboxes`,
    "A mailbox that leans, has fallen or is broken is set right or replaced by the owner of the home without delay.",
    "Recorded by Dana Whitcombe on Dec 2, 2026, 9:32 AM PST",
  ]);
  // The three earlier cards are as they are with three lines.
  expect(linesOf(cardOf("Trash containers"))).toContain("Collected on Tuesday");
  expect(linesOf(cardOf("Lawn"))).toHaveLength(5);
  expect(linesOf(cardOf("Vehicles"))).toHaveLength(6);

  // The section's own text stands under its source, in the elements every
  // rule is drawn with, and the title is the link to the document.
  for (const [name, rule] of [
    ["Weeds", WEEDS_RULE],
    ["Mildew", MILDEW_RULE],
    ["Mailbox", MAILBOX_RULE],
  ] as const) {
    const card = cardOf(name);
    const source = card.querySelector(".inspection-rule-source");
    const body = card.querySelector(".inspection-rule-body");
    expect(body?.textContent, name).toBe(rule.section.body);
    expect(source?.nextElementSibling, name).toBe(body);
    expect(
      within(card)
        .getAllByRole("link")
        .map((link) => [link.textContent, link.getAttribute("href")]),
      name,
    ).toEqual([[STANDARDS_TITLE, `${UNDER}/documents/${STANDARDS_ID}`]]);
    expect(card.querySelector(".inspection-rule-pickup"), name).toBeNull();
    expect(card.querySelector(".inspection-rule-withdrawn"), name).toBeNull();
  }
});

// protects=a kind with no rule line says so, and a line that was withdrawn is still shown, as the line that stands, and is said to be withdrawn in plain words; a title, a heading and a section's text are shown as text, character for character, and a number that is no weekday is shown as no day;
// fails_when=a kind with no line shows nothing or a line of another kind, "No rule recorded." stands on a kind that has a line, a withdrawn line is hidden or is not said to be withdrawn, "Withdrawn" is a pill, a text that holds markup is set as markup, or a number that is no day of the week is printed as a day or as a number;
// no_claim=the reading is stubbed with one line that is not in force and no other; the word "Withdrawn" is the one table's, which `states.test.ts` holds.
test("a kind with no line says so, a withdrawn line is shown and said to be withdrawn, and every text is text", async () => {
  const withdrawn: Rule = {
    ...TRASH_RULE,
    in_force: false,
    pickup_weekday: 9,
    document: { id: RULES_ID, title: "<b>Rules</b> & Regulations" },
    section: {
      number: "3.2",
      heading: "<i>Trash</i>",
      body: "<script>alert(1)</script> Bins are kept out of sight.",
      replaced_by: null,
    },
  };
  stubFetch({
    [READING_ROUTE]: () => json(200, reading({ rules: [withdrawn] })),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });

  expect(linesOf(cardOf("Lawn"))).toEqual([
    "Lawn",
    "The lawn and the planting of a home, where the owner keeps them.",
    "No rule recorded.",
  ]);
  expect(linesOf(cardOf("Vehicles"))).toEqual([
    "Vehicles",
    "Where a vehicle may stand, and what may not be kept at a home.",
    "No rule recorded.",
  ]);
  expect(linesOf(cardOf("Trash containers"))).toEqual([
    "Trash containers",
    "Trash and recycling containers, bags and bulky items, and when they may be out.",
    "Withdrawn",
    "<b>Rules</b> & Regulations, section 3.2, <i>Trash</i>",
    "<script>alert(1)</script> Bins are kept out of sight.",
    "Recorded by Dana Whitcombe on Dec 1, 2026, 9:04 AM PST",
  ]);
  const card = cardOf("Trash containers");
  expect(card.querySelector("b, i, script")).toBeNull();
  // Plain words, and no pill.
  const word = within(card).getByText("Withdrawn");
  expect(word.className).toBe("inspection-rule-withdrawn");
  expect(document.querySelector(".pill")).toBeNull();
});

// protects=M4-7-1 criterion 21 and look rule 14: the form that records a rule line stands behind its button and opens in place; it asks the association's documents when it opens and at no other time; it holds a kind, a document, a section of the chosen document, for trash containers alone the day they are collected, and whether the line is in force, which is ticked; the keyboard's place goes to its first field when it opens and to the button when it closes; and Cancel closes it and sends nothing;
// fails_when=the documents are asked before the form is open or not when it opens, a field is missing, named otherwise or out of order, the form starts with a kind, a document or a section chosen, "In force" is not ticked, "Pickup day" stands for a kind that is not trash containers or is missing for it, a section of another document is offered, a section stays chosen when the document changes, the keyboard's place is not in the first field or not back on the button, or Cancel sends a command or leaves the form open;
// no_claim=the readings are stubbed; jsdom lays nothing out, so that the form stands in the button's place is read from the page's elements.
test("Record a rule opens a form in place, which asks the documents, offers a pickup day for trash containers alone, and closes on Cancel", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [DOCUMENTS_ROUTE]: () => json(200, { items: DOCUMENTS }),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });
  expect(document.querySelector("form")).toBeNull();
  // Nothing is asked for the form before it is open.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen()).toEqual([READ]);

  await openForm();
  expect(fetched.seen()).toEqual([READ, DOCS]);
  const form = document.querySelector("form") as HTMLFormElement;
  expect(form.className).toBe("inspection-form");
  // In place: the button is gone while the form is open, and the form
  // stands where the button's row stood, before the first card.
  expect(screen.queryByRole("button", { name: "Record a rule" })).toBeNull();
  expect(form.nextElementSibling).toBe(cardOf("Lawn"));
  const labels = () =>
    Array.from(form.querySelectorAll("label")).map((label) =>
      Array.from(label.childNodes)
        .filter((node) => node.nodeType === Node.TEXT_NODE)
        .map((node) => node.textContent)
        .join(""),
    );
  expect(labels()).toEqual(["Kind", "Document", "Section", "In force"]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Record", "Cancel"]);
  expect(document.activeElement).toBe(field("Kind"));

  // Nothing is chosen, and the line is in force.
  expect(field("Kind").value).toBe("");
  expect(field("Document").value).toBe("");
  expect(field("Section").value).toBe("");
  expect(field("Section").disabled).toBe(true);
  const inForce = screen.getByLabelText("In force") as HTMLInputElement;
  expect([inForce.type, inForce.checked]).toEqual(["checkbox", true]);
  expect(choices("Kind")).toEqual([
    "Choose a kind",
    "Lawn",
    "Trash containers",
    "Vehicles",
    "Weeds",
    "Mildew",
    "Mailbox",
  ]);
  expect(choices("Document")).toEqual([
    "Choose a document",
    DECLARATION_TITLE,
    RULES_TITLE,
  ]);
  expect(choices("Section")).toEqual(["Choose a section"]);

  // The sections are the chosen document's, by number and heading.
  await userEvent.selectOptions(field("Document"), DECLARATION_TITLE);
  expect(field("Section").disabled).toBe(false);
  expect(choices("Section")).toEqual([
    "Choose a section",
    "5.7 Maintenance: Common Areas",
    "5.8 Maintenance: Landscaping of a Lot",
  ]);
  await userEvent.selectOptions(field("Section"), "5.8");
  expect(field("Section").value).toBe("5.8");
  // Another document: its own sections, and none chosen.
  await userEvent.selectOptions(field("Document"), RULES_TITLE);
  expect(field("Section").value).toBe("");
  expect(choices("Section")).toEqual([
    "Choose a section",
    "3.2 Trash",
    "4.1 Parking",
  ]);

  // The pickup day: for trash containers alone.
  await userEvent.selectOptions(field("Kind"), "Lawn");
  expect(screen.queryByLabelText("Pickup day")).toBeNull();
  await userEvent.selectOptions(field("Kind"), "Vehicles");
  expect(screen.queryByLabelText("Pickup day")).toBeNull();
  await userEvent.selectOptions(field("Kind"), "Trash containers");
  expect(labels()).toEqual([
    "Kind",
    "Document",
    "Section",
    "Pickup day",
    "In force",
  ]);
  expect(choices("Pickup day")).toEqual([
    "Choose a day",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ]);
  expect(
    Array.from(field("Pickup day").options).map((option) => option.value),
  ).toEqual(["", "0", "1", "2", "3", "4", "5", "6"]);

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  await openForm();
  expect(field("Kind").value).toBe("");
  expect(field("Document").value).toBe("");
  expect(screen.queryByLabelText("Pickup day")).toBeNull();
  expect(document.activeElement).toBe(field("Kind"));
  // The documents were asked again when the form opened again.
  expect(fetched.seen()).toEqual([READ, DOCS, DOCS]);
});

// protects=a rule line is recorded as the form holds it: the association, the kind, the document, the section's number, the day trash is collected for trash containers and none for any other kind, and whether the line is in force; a form that lacks a field sends nothing; and a line that was recorded closes the form, returns the keyboard's place to the button and is shown on its kind's card, since the page's reading is asked again;
// fails_when=a form with no kind, no document, no section or, for trash containers, no pickup day sends a command, the payload holds another value than the form's, a pickup day is sent for the lawn or for vehicles or is a text and no number, an unticked box is sent as in force, the command goes to another operation, the form stays open after the line was recorded, the keyboard's place is not on the button, or the card still shows the line of before;
// no_claim=the command and the readings are stubbed; that the server refuses a pickup day on another kind is its tests'.
test("a rule line is sent as the form holds it, and a recorded line closes the form and is shown", async () => {
  let rules: Rule[] = [LAWN_RULE, TRASH_RULE, VEHICLES_RULE];
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading({ rules })),
    [DOCUMENTS_ROUTE]: () => json(200, { items: DOCUMENTS }),
    [RECORD]: () => {
      // The line recorded last stands: trash is now collected on Friday.
      rules = [LAWN_RULE, { ...TRASH_RULE, pickup_weekday: 4 }, VEHICLES_RULE];
      return recorded();
    },
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });
  await openForm();
  const press = () =>
    userEvent.click(screen.getByRole("button", { name: "Record" }));
  const submit = () =>
    fireEvent.submit(document.querySelector("form") as HTMLFormElement);

  // A form that lacks a field sends nothing: no kind, then no document,
  // then no section, then no pickup day.
  submit();
  await userEvent.selectOptions(field("Kind"), "Trash containers");
  submit();
  await userEvent.selectOptions(field("Document"), RULES_TITLE);
  submit();
  await userEvent.selectOptions(field("Section"), "3.2");
  submit();
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();

  // Whole: the one command.
  await userEvent.selectOptions(field("Pickup day"), "Friday");
  await press();
  await waitFor(() =>
    expect(linesOf(cardOf("Trash containers"))).toContain(
      "Collected on Friday",
    ),
  );
  const bodies = await sentBodies(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    kind: "trash_containers",
    document_id: RULES_ID,
    section_number: "3.2",
    pickup_weekday: 4,
    in_force: true,
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(fetched.seen()).toEqual([READ, DOCS, RECORD, READ]);
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(screen.queryByRole("alert")).toBeNull();

  // Another kind holds no pickup day, also where one was chosen before
  // the kind was changed; and a box that is not ticked withdraws the line.
  await openForm();
  await userEvent.selectOptions(field("Kind"), "Trash containers");
  await userEvent.selectOptions(field("Pickup day"), "Monday");
  await userEvent.selectOptions(field("Kind"), "Lawn");
  await userEvent.selectOptions(field("Document"), DECLARATION_TITLE);
  await userEvent.selectOptions(field("Section"), "5.8");
  await userEvent.click(screen.getByLabelText("In force"));
  await press();
  await waitForBodies(fetched.calls, 2);
  expect((await sentBodies(fetched.calls))[1]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    kind: "lawn",
    document_id: DECLARATION_ID,
    section_number: "5.8",
    pickup_weekday: null,
    in_force: false,
  });
});

// protects=M4-7-3 criterion 22 and "The six kinds": the form that records a rule line offers the six kinds, in their order, and none of the three new kinds has a pickup day: for weeds, for mildew and for the mailbox no pickup day is asked for, also where one was chosen for trash containers before the kind was changed, and a line of each is sent with its kind as stored, the document, the section and no pickup day; the line that was recorded then stands on its kind's card;
// fails_when=a new kind is not offered or the six stand in another order, "Pickup day" is drawn for weeds, mildew or the mailbox, a form of a new kind sends nothing until a day is chosen, a day chosen for trash containers before the kind was changed is sent with a new kind, the payload holds the kind's name on a page in the place of its stored value or another section, or the recorded line is not shown on its card;
// no_claim=the command and the readings are stubbed, and the documents hold a made-up document of standards beside the two of the other tests; that the server refuses a pickup day on a kind that has none is its tests'.
test.each([
  ["Weeds", "weeds", "1", WEEDS_RULE],
  ["Mildew", "mildew", "2", MILDEW_RULE],
  ["Mailbox", "mailbox", "3", MAILBOX_RULE],
] as const)(
  "the form offers the six kinds, and no pickup day is asked for or sent for %s",
  async (name, kind, section, line) => {
    let rules: Rule[] = [LAWN_RULE, TRASH_RULE, VEHICLES_RULE];
    const fetched = stubFetch({
      [READING_ROUTE]: () => json(200, reading({ rules })),
      [DOCUMENTS_ROUTE]: () => json(200, { items: [...DOCUMENTS, STANDARDS] }),
      [RECORD]: () => {
        rules = [...rules, line];
        return recorded();
      },
    });
    drawAs(MANAGER);
    await screen.findByRole("region", { name: "Lawn" });
    expect(linesOf(cardOf(name))).toContain("No rule recorded.");
    await userEvent.click(opener());
    await waitFor(() => expect(choices("Document")).toHaveLength(4));

    // The six kinds, in their order, each under its stored value.
    expect(choices("Kind")).toEqual([
      "Choose a kind",
      "Lawn",
      "Trash containers",
      "Vehicles",
      "Weeds",
      "Mildew",
      "Mailbox",
    ]);
    expect(
      Array.from(field("Kind").options).map((option) => option.value),
    ).toEqual([
      "",
      "lawn",
      "trash_containers",
      "vehicles",
      "weeds",
      "mildew",
      "mailbox",
    ]);

    // A day is chosen for trash containers and the kind is then changed:
    // the field is gone, and the form holds its three lists and no fourth.
    await userEvent.selectOptions(field("Kind"), "Trash containers");
    await userEvent.selectOptions(field("Pickup day"), "Monday");
    await userEvent.selectOptions(field("Kind"), name);
    expect(field("Kind").value).toBe(kind);
    expect(screen.queryByLabelText("Pickup day")).toBeNull();
    expect(document.querySelectorAll("form select")).toHaveLength(3);

    // Whole without a day: the one command, and no pickup day in it.
    await userEvent.selectOptions(field("Document"), STANDARDS_TITLE);
    await userEvent.selectOptions(field("Section"), section);
    expect(screen.queryByLabelText("Pickup day")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Record" }));
    await waitFor(() =>
      expect(linesOf(cardOf(name))).toContain(line.section.body),
    );
    const bodies = await sentBodies(fetched.calls);
    expect(bodies).toHaveLength(1);
    expect(bodies[0]?.payload).toEqual({
      association_id: ASSOCIATION_ID,
      kind,
      document_id: STANDARDS_ID,
      section_number: section,
      pickup_weekday: null,
      in_force: true,
    });
    expect(fetched.seen()).toEqual([READ, DOCS, RECORD, READ]);
    expect(document.querySelector("form")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();

    // The line stands on its kind's card, with no day of collection.
    const card = cardOf(name);
    expect(linesOf(card)).not.toContain("No rule recorded.");
    expect(card.querySelector(".inspection-rule-pickup")).toBeNull();
    expect(screen.getAllByText(/^Collected on /)).toHaveLength(1);
  },
);

// protects=web-common's rule of a command's key and the spec's: the command is sent under the key `keyFor` gives the user, the command and the association, so that a press sent twice is one call, and a changed form is another;
// fails_when=an unchanged form pressed again goes out under a new key, so that a line could be recorded twice where the first answer was lost, or a form with another section goes out under the key of the one before;
// no_claim=the command is stubbed and refuses every call, so that the form stays; the keys are compared with each other.
test("an unchanged form pressed again goes out under the same key, and a changed one under another", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [DOCUMENTS_ROUTE]: () => json(200, { items: DOCUMENTS }),
    [RECORD]: () => refused(409, "no_such_section"),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });
  await openForm();
  const press = () =>
    userEvent.click(screen.getByRole("button", { name: "Record" }));
  await userEvent.selectOptions(field("Kind"), "Vehicles");
  await userEvent.selectOptions(field("Document"), RULES_TITLE);
  await userEvent.selectOptions(field("Section"), "4.1");
  await press();
  await screen.findByRole("alert");
  await press();
  await waitForBodies(fetched.calls, 2);
  await userEvent.selectOptions(field("Section"), "3.2");
  await press();
  await waitForBodies(fetched.calls, 3);

  const bodies = await sentBodies(fetched.calls);
  expect(bodies.map((body) => body.payload.section_number)).toEqual([
    "4.1",
    "4.1",
    "3.2",
  ]);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  expect(sentKeys[2]).toBeTruthy();
  expect(sentKeys[2]).not.toBe(sentKeys[0]);
  // Each key was asked for the person signed in, this command and the
  // association.
  const scope = {
    userId: MANAGER.id,
    command: "record_inspection_rule",
    rowId: ASSOCIATION_ID,
  };
  expect(keys.scopes).toEqual([scope, scope, scope]);
});

// protects=M4-7-1 criterion 21: a refusal of the command is an alert in its form, in the spec's words: that the document is not the association's, that the document has no such section, that the role cannot do this, and that it could not be saved for anything else; the form stays as it was;
// fails_when=a refusal closes the form, empties a field, shows a code or another sentence, is no alert, stands outside the form, or the page's reading is asked again after a refusal;
// no_claim=the command is stubbed with five refusals; the table of every code's words is `refusals.test.ts`'s.
test.each([
  [409, "wrong_association", "That does not belong to this association."],
  [409, "no_such_section", "That document has no such section."],
  [403, "role_not_allowed", "Your role cannot do this."],
  // In this form `duplicate` says what the table says of it.
  [409, "duplicate", "This home already has that file in this round."],
  [422, "validation_error", "Could not save. Try again."],
  [500, "internal_error", "Could not save. Try again."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [DOCUMENTS_ROUTE]: () => json(200, { items: DOCUMENTS }),
    [RECORD]: () => refused(status, code),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });
  await openForm();
  await userEvent.selectOptions(field("Kind"), "Vehicles");
  await userEvent.selectOptions(field("Document"), RULES_TITLE);
  await userEvent.selectOptions(field("Section"), "4.1");
  await userEvent.click(screen.getByRole("button", { name: "Record" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  const form = document.querySelector("form") as HTMLFormElement;
  expect(form.contains(alert)).toBe(true);
  expect([
    field("Kind").value,
    field("Document").value,
    field("Section").value,
  ]).toEqual(["vehicles", RULES_ID, "4.1"]);
  for (const button of within(form).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  expect(fetched.seen()).toEqual([READ, DOCS, RECORD]);
});

// protects=Bills page rule 5, as this page keeps it: after a command with no answer nothing more is sent until the page's reading has been asked again, and the form then says that the result is not known; and a form whose documents could not be loaded says so, with a way to try again;
// fails_when=after a call with no answer the form closes, says that it was refused, sends a second command before the reading was asked again or asks no reading; or a failed reading of the documents leaves the list of documents empty with nothing said, or its button does not ask again;
// no_claim=the lost answer is a fetch that rejects, and the readings are stubbed.
test("after a call with no answer the reading is asked again, and documents that could not be loaded say so", async () => {
  let documentsFail = true;
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [DOCUMENTS_ROUTE]: () =>
      documentsFail
        ? json(500, { detail: "Server error" })
        : json(200, { items: DOCUMENTS }),
    [RECORD]: () => Promise.reject(new TypeError("Failed to fetch")),
  });
  drawAs(MANAGER);
  await screen.findByRole("region", { name: "Lawn" });
  await userEvent.click(opener());

  // The documents could not be loaded: an alert in the form, with a
  // button that asks again.
  const failure = await screen.findByRole("alert");
  expect(failure.textContent).toBe("Could not load the documents. Try again");
  expect(choices("Document")).toEqual(["Choose a document"]);
  documentsFail = false;
  await userEvent.click(
    within(failure).getByRole("button", { name: "Try again" }),
  );
  await waitFor(() => expect(choices("Document")).toHaveLength(3));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(fetched.seen()).toEqual([READ, DOCS, DOCS]);

  // A call with no answer: the reading is asked again, and the form says
  // that the result is not known.
  await userEvent.selectOptions(field("Kind"), "Lawn");
  await userEvent.selectOptions(field("Document"), DECLARATION_TITLE);
  await userEvent.selectOptions(field("Section"), "5.8");
  await userEvent.click(screen.getByRole("button", { name: "Record" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(fetched.seen()).toEqual([READ, DOCS, DOCS, RECORD, READ]);
  expect(document.querySelector("form")).not.toBeNull();
  expect(field("Section").value).toBe("5.8");
});

// protects=M4-7-1 criterion 22: a read-only member and an accountant see the rule lines and are offered no button of them, and neither is a page drawn with nobody signed in; an admin and a manager are offered the one button;
// fails_when=an accountant, a read-only member or nobody is shown "Record a rule" or any other button or form, is not shown the six cards and the sentence, or an admin or a manager is not shown the button; or the documents are asked for a person who cannot open the form;
// no_claim=who is signed in is put in the session the app holds, as the app does; the server decides who may carry the command out, and its tests hold that.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
  ["nobody", null, false],
] as const)(
  "%s sees the rule lines, and the button only where the role may act",
  async (_who, user, offered) => {
    const fetched = stubFetch({ [READING_ROUTE]: () => json(200, reading()) });
    drawAs(user);
    await screen.findByRole("region", { name: "Lawn" });
    expect(screen.getAllByRole("region")).toHaveLength(6);
    expect(screen.getByText(NOTE)).toBeTruthy();
    expect(
      screen.queryAllByRole("button").map((button) => button.textContent),
    ).toEqual(offered ? ["Record a rule"] : []);
    expect(document.querySelector("form")).toBeNull();
    expect(document.querySelector(".inspection-tools") !== null).toBe(offered);
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(fetched.seen()).toEqual([READ]);
  },
);
