// An owner's email the Owner reply agent made something of, open beside
// the list (docs/specs/m4-2-2-owner-reply-agent.md, "The page", and
// criterion 16): what a drafted email shows and the form it opens holding,
// an email that needs a person, a new email the agent drafts no reply to,
// a finished email whose draft's proposal still waits, what the read-only
// role is offered, setting a drafted email aside, and that nothing of a
// draft is ever set as HTML. What stands under the letter a person then
// reviews is held by `ReplyFormDraft.test.tsx`.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { OWNER_EMAIL, pillClass } from "../../states";
import { json } from "../../test/helpers";
import type { Detail, Draft, Sender, UnusablePart } from "./reading";
import {
  ABBOTT,
  ACTING,
  APPROVE,
  APPROVE_PATH,
  ASSOCIATIONS_ROUTE,
  answerField,
  associationField,
  choices,
  DOCUMENT_ID,
  DRAFT_ANSWER,
  detail,
  detailOf,
  draft,
  draftForAPerson,
  draftNotes,
  executed,
  figurePart,
  finalizeButton,
  HOME_101,
  HOME_204,
  holdWaiting,
  homeField,
  LIST,
  LIST_PATH,
  letterAnswer,
  letterOf,
  noAnswer,
  OWNER_OF_ONE,
  OWNER_OF_SEVERAL,
  OWNER_OF_TWO_HERE,
  OWNS_NO_HOME,
  open,
  PETS_WORDS,
  PROPOSAL_ID,
  page,
  pane,
  paneButtons,
  partCount,
  pointField,
  postsOf,
  proposal,
  REJECT,
  REJECT_PATH,
  ROLES,
  refusal,
  renderPage,
  reply,
  replyForm,
  reviewedLetter,
  reviewTheLetter,
  row,
  SET_ASIDE,
  SET_ASIDE_PATH,
  type Sent,
  saidWaitingChanged,
  sectionPart,
  sentTo,
  setAside,
  sourcesOf,
  staff,
  stub,
  UNKNOWN,
  waitingIsStale,
} from "./support";

const DRAFTED = row(5, "drafted");
const NEEDS = row(6, "needs_person", { subject: "A broken light" });
const NEW = row(1, "new");
const REPLIED = row(2, "replied", { subject: "Late fees" });

const DRAFTED_AT =
  "Drafted by the Owner reply agent · Nov 26, 2026, 5:30 PM PST";
const RECORDED_SINCE =
  "A document of this association was recorded after this draft. Check that the answers still stand.";
const HOME_GONE =
  "The sender no longer owns the home this draft was made for. Its figures were taken out of the sources. Bring the answers to that.";
const ALREADY_DECIDED = "This draft was already decided.";
const STILL_WAITS =
  "A draft of the agent still waits and can no longer be used.";

/** A drafted email as its reading gives it. */
function drafted(
  given: Partial<Draft> = {},
  more: Partial<Detail> = {},
): Detail {
  return detail(DRAFTED, { draft: draft(given), ...more });
}

/** The routes a drafted email's pane asks, with the email as `current`
 * gives it. */
function routesOf(current: () => Detail) {
  return {
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current().status }])),
    [detailOf(DRAFTED)]: () => json(200, current()),
  };
}

/** The parts of the pane, in order, each as its tag and its class. */
function parts(): string[] {
  return Array.from(pane().children).map((part) =>
    part.className === ""
      ? part.tagName.toLowerCase()
      : `${part.tagName.toLowerCase()}.${part.className.split(" ").join(".")}`,
  );
}

/** What the draft's element holds, in order: each child's tag, class and
 * text. */
function notes(): [string, string, string | null][] {
  return Array.from((draftNotes() as HTMLElement).children).map((child) => [
    child.tagName,
    child.className,
    child.textContent,
  ]);
}

/** How often the open email was read. */
function emailReads(seen: () => string[], of = DRAFTED): number {
  return seen().filter((request) => request === `GET ${LIST_PATH}/${of.id}`)
    .length;
}

// protects=M4-2-2 criterion 16 and "The page", "An open email that is drafted", items 1 and 4: a drafted email shows, under its text, the line "Drafted by the Owner reply agent" with the time by `web/src/times.tsx` and under it the draft's model as text, in the one element of the class `owner-reply-draft`; and for a person who may act the reply's form, open, holding the draft: the association of the draft's row, and the parts of the proposal's stored payload, each with its point, its answer and its sources; under it "Review the letter" and "Set aside", and no "Cancel" and no "Write a reply"; where a document of the association was recorded after the draft the line that says so stands under the model, and not otherwise; an email that waits shows no pill in the pane; and the form that stands open with its email takes no keyboard's place;
// fails_when=the line, the time or the model is missing, the time is cut or not in a `time` element, the model is reworded, the line on a recorded document is shown where none was recorded or is missing where one was, the form is closed behind a button, opens empty, holds another association, loses a point, an answer or a source, offers "Cancel" or "Write a reply", a pill is drawn, the draft's element stands after the form or is drawn twice, or the keyboard's place is put into the form when the email opens;
// no_claim=the answers are stubbed. What the form then sends is held by `ReplyFormDraft.test.tsx`; how the pane looks is the photographs'.
test("a drafted email shows who drafted it, when and by which model, and opens its form holding the draft", async () => {
  const { seen } = stub(routesOf(() => drafted()));
  const view = await open(staff("manager"), DRAFTED);

  expect(parts()).toEqual([
    "p.owner-email-close",
    "h2",
    "p.owner-email-record",
    "dl.owner-email-head",
    "div.owner-email-text",
    "div.owner-reply-draft",
    // The form's place: it holds the reply's form, and no class.
    "div",
  ]);
  expect(document.querySelectorAll(".owner-reply-draft")).toHaveLength(1);
  // 1. Who drafted it and when, and under it the model, as text.
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", "owner-email-draft-model", "stand-in"],
  ]);
  const time = (draftNotes() as HTMLElement).querySelector("time");
  expect(time?.getAttribute("datetime")).toBe("2026-11-27T01:30:00.000000Z");
  expect(time?.getAttribute("title")).toBe("2026-11-27 01:30:00 UTC");
  // No pill: an email that waits shows none in the pane.
  expect(pane().querySelector(".pill")).toBeNull();

  // 4. The form, open, holding the draft.
  expect(pane().lastElementChild?.firstElementChild).toBe(replyForm());
  expect(pane().lastElementChild?.hasAttribute("hidden")).toBe(false);
  expect(associationField().value).toBe(ABBOTT.id);
  expect(partCount()).toBe(1);
  expect(pointField(1).value).toBe("A question on the documents");
  expect(answerField(1).value).toBe(DRAFT_ANSWER);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  // Under it "Review the letter" and "Set aside".
  expect(paneButtons()).toEqual([
    "Remove",
    "Add a section",
    "Add another answer",
    "Review the letter",
    "Set aside",
  ]);
  // The email is read first: the form took no keyboard's place.
  expect(replyForm().contains(document.activeElement)).toBe(false);
  // The list, the email and the form's associations, and nothing else.
  await waitFor(() =>
    expect(seen().sort()).toEqual(
      [
        `GET ${LIST_PATH}?status=waiting&limit=50`,
        `GET ${LIST_PATH}/${DRAFTED.id}`,
        `${ASSOCIATIONS_ROUTE}?limit=200`,
      ].sort(),
    ),
  );
  view.unmount();
  queryClient.clear();

  // A document recorded after the draft: the line, under the model.
  stub(routesOf(() => drafted({ documents_recorded_since: true })));
  await open(staff("manager"), DRAFTED);
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", "owner-email-draft-model", "stand-in"],
    ["P", "owner-email-draft-recorded", RECORDED_SINCE],
  ]);
});

// protects=M4-2-2 criterion 16 and "The page", item 4: the form holds the home of the proposal's stored payload and never the row's: the form of a draft that cites sections alone holds "No home", whatever home the draft's row names and though the sender owns exactly one home, which the first piece's form would choose; and the form of a draft whose proposal names the sender's home holds that home, with the draft's figures among its sources;
// fails_when=the form of a draft whose proposal names no home chooses the row's home or the sender's one home, so that a letter of sections alone would name a home, or the form of a draft that cites a figure opens with "No home" or without the figure;
// no_claim=the answers are stubbed. That a proposal names no home it does not need is the runner's, and the server's test.
test("the form of a draft that cites sections alone holds No home, whatever home the draft's row names", async () => {
  // The row names home 101, whose sheet was sent; the proposal names none.
  stub(
    routesOf(() =>
      drafted({ unit_id: HOME_101.unit_id, unit_label: "101" }, {}),
    ),
  );
  const first = await open(staff("manager"), DRAFTED);
  expect(DRAFTED.sender).toBe(OWNER_OF_ONE);
  expect(choices(homeField() as HTMLSelectElement)).toEqual([
    [HOME_101.unit_id, "101"],
    ["", "No home"],
  ]);
  expect(homeField()?.value).toBe("");
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  // No figure is offered without a home.
  expect(paneButtons()).not.toContain("Add a figure of the account");
  first.unmount();
  queryClient.clear();

  // A proposal that names the sender's home: the home, and its figure.
  stub(
    routesOf(() =>
      drafted({
        unit_id: HOME_101.unit_id,
        unit_label: "101",
        proposal: proposal({
          unit_id: HOME_101.unit_id,
          parts: [sectionPart(), figurePart()],
        }),
      }),
    ),
  );
  await open(staff("manager"), DRAFTED);
  expect(homeField()?.value).toBe(HOME_101.unit_id);
  expect(partCount()).toBe(2);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(pointField(2).value).toBe("What is owed");
  expect(answerField(2).value).toBe("Amount owed: $125.00.");
  expect(sourcesOf(2)).toEqual(["Amount owed: $125.00"]);
});

// The ten rules a part of a reply can break, in their order, each with
// the words the page has for it.
const RULES: [UnusablePart["rule"], string][] = [
  [
    "unusable_text",
    "Its point or its answer was empty, too long or not plain text.",
  ],
  ["no_source", "It named no section and no figure to rest on."],
  ["malformed_source", "One of its sources was incomplete or was named twice."],
  [
    "unknown_source",
    "It cited a section or a figure that the agent was not sent.",
  ],
  ["unpaired_quotation", "A quotation in it was opened and not closed."],
  [
    "false_quotation",
    "It quoted words that are not whole sentences of a section it cited.",
  ],
  ["unquoted_section", "It cited a section and quoted nothing from it."],
  [
    "figure_not_stated",
    "It cited a figure of the account and did not state it under its own name.",
  ],
  ["uncited_figure", "It stated a figure of the account that it did not cite."],
  [
    "stray_digit",
    "It held a number that is neither quoted from a section nor a figure of the account.",
  ],
];

// protects=M4-2-2 criterion 16 and "The page", items 2 and 3: where the draft left points open the pane shows the heading "Left for you to answer" and each entry as text, in the draft's order; where parts were unusable, the heading "Drafted and not used" and, for each, its point as text, or "An answer" where it has none, with the rule in words, each of the ten; both stand in the draft's element, after the line and the model and before the form; and a draft that left nothing out shows neither heading;
// fails_when=a heading is missing, reworded, shown with nothing under it or shown for a draft that left nothing out, an open point is left out, put in another order or joined to another, a part with no point reads empty or as "null", a rule is shown as stored, in another rule's words or not at all, or the two lists stand under the form;
// no_claim=the answers are stubbed with a part of each rule. The words of the ten rules are the builder's; that code gives a part the first rule it breaks is the server's test.
test("the points a draft left open and the parts that were not used read in their words", async () => {
  const unusable: UnusablePart[] = RULES.map(([rule], index) => ({
    part: index + 2,
    rule,
    // Every second part has no point that could be shown.
    point: index % 2 === 0 ? `Point of part ${index + 2}` : null,
  }));
  stub(
    routesOf(() =>
      drafted({
        left_open: ["What is owed on the account", "A broken light"],
        unusable,
      }),
    ),
  );
  const view = await open(staff("manager"), DRAFTED);

  const held = draftNotes() as HTMLElement;
  expect(
    Array.from(held.children).map((child) => [child.tagName, child.className]),
  ).toEqual([
    ["P", "owner-email-draft-by"],
    ["P", "owner-email-draft-model"],
    ["H3", ""],
    ["UL", "owner-email-draft-open"],
    ["H3", ""],
    ["UL", "owner-email-draft-unused"],
  ]);
  expect(
    Array.from(held.querySelectorAll("h3")).map((one) => one.textContent),
  ).toEqual(["Left for you to answer", "Drafted and not used"]);
  expect(
    Array.from(held.querySelectorAll(".owner-email-draft-open > li")).map(
      (line) => line.textContent,
    ),
  ).toEqual(["What is owed on the account", "A broken light"]);
  expect(
    Array.from(held.querySelectorAll(".owner-email-draft-unused > li")).map(
      (line) => [
        line.querySelector(".owner-email-draft-point")?.textContent,
        line.querySelector(".owner-email-draft-rule")?.textContent,
      ],
    ),
  ).toEqual(
    RULES.map(([, words], index) => [
      index % 2 === 0 ? `Point of part ${index + 2}` : "An answer",
      words,
    ]),
  );
  // Each rule in words of its own, and none as stored.
  expect(new Set(RULES.map(([, words]) => words)).size).toBe(10);
  for (const [rule] of RULES) {
    expect(held.textContent, rule).not.toContain(rule);
  }
  // Before the form.
  expect(held.nextElementSibling?.contains(replyForm())).toBe(true);
  view.unmount();
  queryClient.clear();

  // A draft that left nothing out shows neither heading.
  stub(routesOf(() => drafted()));
  await open(staff("manager"), DRAFTED);
  expect((draftNotes() as HTMLElement).querySelector("h3")).toBeNull();
  expect(pane().textContent).not.toContain("Left for you to answer");
  expect(pane().textContent).not.toContain("Drafted and not used");
});

// protects=M4-2-2 criterion 16 and "The page", item 4: where the proposal names a home that is not among the homes the sender owns today, the form cannot hold it: it opens with no home and without the draft's figure sources, keeps the sections and what the answers say, and a line above its fields says "The sender no longer owns the home this draft was made for. Its figures were taken out of the sources. Bring the answers to that."; a draft whose home the sender still owns shows no such line; and the draft's association is offered and chosen though the sender owns no home of it any more, also before the company's associations are read;
// fails_when=the form keeps the home the sender sold, so that every review is refused, keeps a figure of that home among the sources, drops a section or an answer with the figures, the line is missing, stands under the fields or outside the form, is shown for a draft whose home is still the sender's, or the association field stands empty until the associations are read;
// no_claim=the answers are stubbed with a sender who owns another home, one who owns none and one on no record. That such a form counts as changed, so that the draft is never finalized as drafted, is held by `ReplyFormDraft.test.tsx`.
test("a draft whose home the sender no longer owns opens with no home and no figure, with its line", async () => {
  const withAHome = () =>
    draft({
      unit_id: HOME_101.unit_id,
      unit_label: "101",
      proposal: proposal({
        unit_id: HOME_101.unit_id,
        parts: [
          sectionPart({
            sources: [...sectionPart().sources, ...figurePart().sources],
          }),
          figurePart(),
        ],
      }),
    });
  const senders: [string, Sender, string | null][] = [
    // The sender owns another home of the association today.
    ["another home", { ...OWNER_OF_ONE, homes: [HOME_204] }, ""],
    // The sender owns no home today: the form draws no field Home.
    ["no home", OWNS_NO_HOME, null],
    ["no record", UNKNOWN, null],
  ];
  for (const [name, sender, home] of senders) {
    const mail = { ...DRAFTED, sender };
    stub({
      [LIST]: () => json(200, page([mail])),
      [detailOf(mail)]: () => json(200, detail(mail, { draft: withAHome() })),
      // The company's associations are never answered: the draft's own
      // is offered all the same.
      [ASSOCIATIONS_ROUTE]: () => new Promise<Response>(() => {}),
    });
    const view = await open(staff("manager"), mail);
    const line = replyForm().querySelector(".owner-email-draft-note");
    expect(line?.textContent, name).toBe(HOME_GONE);
    // Above the fields: the first thing in the form.
    expect(replyForm().firstElementChild, name).toBe(line);
    expect(associationField().value, name).toBe(ABBOTT.id);
    expect(
      choices(associationField()).find(([id]) => id === ABBOTT.id)?.[1],
      name,
    ).toBe(ABBOTT.name);
    expect(homeField()?.value ?? null, name).toBe(home);
    // The sections and the answers stay, and every figure is gone.
    expect(partCount(), name).toBe(2);
    expect(sourcesOf(1), name).toEqual([PETS_WORDS]);
    expect(sourcesOf(2), name).toEqual([]);
    expect(answerField(2).value, name).toBe("Amount owed: $125.00.");
    view.unmount();
    queryClient.clear();
  }

  // The sender still owns the home: no line, and the figures stay.
  stub(routesOf(() => detail(DRAFTED, { draft: withAHome() })));
  await open(staff("manager"), DRAFTED);
  expect(replyForm().querySelector(".owner-email-draft-note")).toBeNull();
  expect(pane().textContent).not.toContain(HOME_GONE);
  expect(homeField()?.value).toBe(HOME_101.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS, "Amount owed: $125.00"]);
  expect(sourcesOf(2)).toEqual(["Amount owed: $125.00"]);
});

// protects=M4-2-2 criterion 16 and "The page", "An open email that needs a person": such an email shows the pill "Needs a person" on amber, the stored reason as text, the open points and the unusable parts as a drafted email shows them, and "Write a reply" and "Set aside" as a new email; its form opens empty, as the first piece's; where the draft's proposal was rejected the pane says "The draft was not used." in the reason's place, and "Write a reply" opens the form holding the association and the parts of the rejected proposal, with "Cancel" under it;
// fails_when=the pill is missing, another colour or other words, the reason is reworded, left out or shown for a rejected draft, "The draft was not used." is missing for a rejected proposal or shown for a draft that never proposed, the two lists are left out, the form stands open before "Write a reply" is pressed, the form of a draft with no proposal opens holding anything, the form of a rejected draft opens empty, or "Set aside" stands in the place of "Cancel" in a form a button opened;
// no_claim=the answers are stubbed. The stored reasons are code's own words and are shown as stored; that a reason holds no character of an email or of a reply is the server's test.
test("an email that needs a person shows the pill, its reason and its two buttons, and a rejected draft's form holds its parts", async () => {
  // A draft that needs a person: nothing was proposed.
  stub({
    [LIST]: () => json(200, page([NEEDS])),
    [detailOf(NEEDS)]: () =>
      json(
        200,
        detail(NEEDS, {
          draft: draftForAPerson({
            left_open: ["A broken light"],
            unusable: [{ part: 1, rule: "no_source", point: null }],
          }),
        }),
      ),
  });
  const first = await open(staff("manager"), NEEDS);
  expect(parts()).toEqual([
    "p.owner-email-close",
    "h2",
    "p.owner-email-record",
    "dl.owner-email-head",
    "div.owner-email-text",
    "div.owner-reply-draft",
    "div.form-buttons.owner-email-next",
  ]);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "the reply held no answer"],
    ["H3", "", "Left for you to answer"],
    ["UL", "owner-email-draft-open", "A broken light"],
    ["H3", "", "Drafted and not used"],
    [
      "UL",
      "owner-email-draft-unused",
      "An answerIt named no section and no figure to rest on.",
    ],
  ]);
  expect(draftNotes()?.firstElementChild?.className).toBe(
    pillClass(OWNER_EMAIL.needs_person),
  );
  expect(pane().textContent).not.toContain("The draft was not used.");
  expect(pane().textContent).not.toContain("Drafted by the Owner reply agent");
  // The two buttons of a new email, and no form until one is pressed.
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
  expect(pane().querySelector("form")).toBeNull();
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Write a reply" }),
  );
  // The form opens empty, as the first piece's: the sender's association
  // and home, one answer and nothing in it.
  expect(associationField().value).toBe(ABBOTT.id);
  expect(homeField()?.value).toBe(HOME_101.unit_id);
  expect(partCount()).toBe(1);
  expect(pointField(1).value).toBe("");
  expect(answerField(1).value).toBe("");
  expect(sourcesOf(1)).toEqual([]);
  expect(document.activeElement).toBe(associationField());
  first.unmount();
  queryClient.clear();

  // A draft whose proposal a person rejected.
  const rejected = draft({
    proposal: proposal({ status: "rejected" }),
    left_open: ["What is owed on the account"],
  });
  stub({
    [LIST]: () => json(200, page([NEEDS])),
    [detailOf(NEEDS)]: () => json(200, detail(NEEDS, { draft: rejected })),
  });
  await open(staff("manager"), NEEDS);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "The draft was not used."],
    ["H3", "", "Left for you to answer"],
    ["UL", "owner-email-draft-open", "What is owed on the account"],
  ]);
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Write a reply" }),
  );
  // The form holds the rejected proposal's parts, by the rule of a
  // drafted email's: no home, since the proposal names none.
  expect(associationField().value).toBe(ABBOTT.id);
  expect(homeField()?.value).toBe("");
  expect(pointField(1).value).toBe("A question on the documents");
  expect(answerField(1).value).toBe(DRAFT_ANSWER);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  // A form a button opened is closed by "Cancel".
  expect(paneButtons().slice(-2)).toEqual(["Review the letter", "Cancel"]);
  await userEvent.click(within(pane()).getByRole("button", { name: "Cancel" }));
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
});

// protects=M4-2-2 criterion 16 and "The page", "An open email that is new": where the reading says what stands in the way of a draft, the pane says so in one line under the sentence on whose record the address is on, in the spec's three sentences; and says nothing where nothing stands in the way;
// fails_when=a line differs from the spec's by a letter, two reasons share a line, the line is shown for an email the runner would take up, stands under the email's text or before the record's sentence, or takes the place of the sentence on what a reply to the address can hold;
// no_claim=the answers are stubbed with each of the three reasons. That the reading says a reason only for an email whose status is `new`, by the runner's own rule, is the server's test.
test("a new email says in one line why the agent drafts no reply to it", async () => {
  const lines: [NonNullable<Detail["agent_drafts"]>, Sender, string][] = [
    [
      "no_association",
      UNKNOWN,
      "The agent drafts no reply to this address: a person chooses the association.",
    ],
    [
      "several_associations",
      OWNER_OF_SEVERAL,
      "The agent drafts no reply to this address: its homes are of more than one association.",
    ],
    [
      "level_off",
      OWNER_OF_ONE,
      "Drafting is switched off for this association.",
    ],
  ];
  for (const [reason, sender, words] of lines) {
    const mail = { ...NEW, sender };
    stub({
      [LIST]: () => json(200, page([mail])),
      [detailOf(mail)]: () => json(200, detail(mail, { agent_drafts: reason })),
    });
    const view = await open(staff("manager"), mail);
    const line = pane().querySelector(".owner-email-agent-drafts");
    expect(line?.textContent, reason).toBe(words);
    expect(line?.tagName, reason).toBe("P");
    expect(pane().querySelectorAll(".owner-email-agent-drafts")).toHaveLength(
      1,
    );
    // Under the record's sentence and what follows from it for a figure,
    // and above the day received.
    const before = line?.previousElementSibling;
    expect(["owner-email-record", "owner-email-record-more"], reason).toContain(
      before?.className,
    );
    expect(line?.nextElementSibling?.className, reason).toBe(
      "owner-email-head",
    );
    expect(pane().querySelector(".owner-email-record"), reason).not.toBeNull();
    // A new email keeps its two buttons, and shows no draft.
    expect(paneButtons(), reason).toEqual(["Write a reply", "Set aside"]);
    expect(draftNotes(), reason).toBeNull();
    view.unmount();
    queryClient.clear();
  }
  expect(new Set(lines.map(([, , words]) => words)).size).toBe(3);

  // An email the runner would take up says nothing.
  stub({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
  });
  await open(staff("manager"), NEW);
  expect(pane().querySelector(".owner-email-agent-drafts")).toBeNull();
  expect(pane().textContent).not.toContain("The agent drafts no reply");
  expect(pane().textContent).not.toContain("Drafting is switched off");
});

// protects=M4-2-2 criterion 16 and "The page", "A finished email whose draft's proposal still waits": such an email shows, for a person who may act, "A draft of the agent still waits and can no longer be used." and the button "Reject the draft", which sends one `reject_proposal` with the proposal's id and the reason "email already finished", under the key `keyFor` gives the person, the command and the email; the page then reads the email again and says once that what waits has changed; a finished email whose proposal was decided, or that has no draft, offers nothing; and where another person decided the draft first the pane says "This draft was already decided.", reads the email again and says nothing of what waits;
// fails_when=the sentence or the button is missing on a finished email whose proposal waits, is shown where the proposal was approved or rejected or where there is no draft, the call names another proposal, another reason or another command, its key is not `keyFor`'s, the email is not read again, the count's key is not invalidated exactly once after the rejection or is invalidated after a refusal, or `proposal_not_pending` reads as a failure to save;
// no_claim=the answers are stubbed. That a proposal can wait beside a finished email, in the moment between the runner's second look and its commit, is the server's; the page only offers its rejection.
test("a finished email whose draft's proposal still waits offers Reject the draft, which sends one call", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = detail(REPLIED, { draft: draft() });
  const { calls, seen } = stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () => json(200, current),
    [REJECT]: () => {
      current = detail(REPLIED, {
        draft: draft({ proposal: proposal({ status: "rejected" }) }),
      });
      return executed({ proposal_id: PROPOSAL_ID, status: "rejected" });
    },
  });
  const user = staff("accountant");
  const first = await open(user, REPLIED);
  holdWaiting();
  const outcome = pane().querySelector(".owner-email-outcome") as HTMLElement;
  // After what a replied email shows: the sentence and the button.
  expect(outcome.lastElementChild?.className).toBe("owner-email-draft-waits");
  expect(outcome.lastElementChild?.firstElementChild?.textContent).toBe(
    STILL_WAITS,
  );
  expect(paneButtons()).toEqual(["Reject the draft"]);
  // A finished email shows no draft's element and no form.
  expect(draftNotes()).toBeNull();
  expect(pane().querySelector("form")).toBeNull();

  await userEvent.click(
    within(pane()).getByRole("button", { name: "Reject the draft" }),
  );
  await waitFor(() => expect(paneButtons()).toEqual([]));
  const sent = await sentTo(calls, REJECT_PATH);
  expect(sent).toHaveLength(1);
  const [{ idempotency_key: key, payload }] = sent as [Sent];
  expect(payload).toEqual({
    proposal_id: PROPOSAL_ID,
    reason: "email already finished",
  });
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "reject_proposal", rowId: REPLIED.id },
      payload,
    ),
  );
  expect(postsOf(calls)).toEqual([REJECT_PATH]);
  // The email was read again, and the sentence is gone with the button.
  expect(emailReads(seen, REPLIED)).toBe(2);
  expect(pane().textContent).not.toContain(STILL_WAITS);
  // What waits has changed: said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
  first.unmount();
  queryClient.clear();

  // A finished email whose proposal was decided, and one with no draft,
  // offer nothing.
  for (const held of [
    draft({ proposal: proposal({ status: "approved" }) }),
    draft({ proposal: proposal({ status: "rejected" }) }),
    draftForAPerson(),
    null,
  ]) {
    stub({
      [LIST]: () => json(200, page([REPLIED])),
      [detailOf(REPLIED)]: () => json(200, detail(REPLIED, { draft: held })),
    });
    const view = await open(staff("manager"), REPLIED);
    expect(paneButtons()).toEqual([]);
    expect(pane().textContent).not.toContain(STILL_WAITS);
    view.unmount();
    queryClient.clear();
  }

  // An email that was set aside, whose proposal another person decided
  // first: the pane says so, and reads the email again.
  said.mockClear();
  const aside = row(3, "set_aside", { subject: "Thank you" });
  let decided = false;
  const again = stub({
    [LIST]: () => json(200, page([aside])),
    [detailOf(aside)]: () =>
      json(
        200,
        detail(aside, {
          handling: setAside(),
          draft: draft({
            proposal: proposal({ status: decided ? "rejected" : "pending" }),
          }),
        }),
      ),
    [REJECT]: () => {
      decided = true;
      return refusal(409, "proposal_not_pending");
    },
  });
  await open(staff("manager"), aside);
  holdWaiting();
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Reject the draft" }),
  );
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe(ALREADY_DECIDED);
  await waitFor(() => expect(paneButtons()).toEqual([]));
  expect(emailReads(again.seen, aside)).toBe(2);
  expect(await sentTo(again.calls, REJECT_PATH)).toHaveLength(1);
  // This person's call changed nothing: nothing is said of what waits.
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M4-2-2 criterion 16 and "The page": the read-only role, and a page drawn with nobody signed in, see a draft as text and are offered no button: a drafted email shows them who drafted it, the open points and the parts that were not used, and the draft's answers, each with its point, its answer and what it rests on, as text; an email that needs a person its pill and its reason; and a finished email whose proposal still waits neither the sentence nor "Reject the draft"; the three roles that may act are offered the form and the button;
// fails_when=the read-only role or a page with no session is drawn a form, a field, "Review the letter", "Set aside", "Write a reply" or "Reject the draft", the draft's answers are hidden from a reader who may not act, an answer is drawn without its sources, the answers are drawn as text beside the form for a person who may act, or one of the three roles is not offered the form;
// no_claim=the answers are stubbed; that the server refuses the read-only role's call of each command is the server's test.
test("the read-only role sees a draft as text and is offered no button", async () => {
  const whole = () =>
    drafted({
      unit_id: HOME_101.unit_id,
      unit_label: "101",
      left_open: ["A broken light"],
      unusable: [{ part: 3, rule: "stray_digit", point: "The late fee" }],
      proposal: proposal({
        unit_id: HOME_101.unit_id,
        parts: [sectionPart(), figurePart({ point: null })],
      }),
    });
  for (const user of [...ROLES.map((role) => staff(role)), null]) {
    const who = user?.role ?? "nobody";
    const acts = user !== null && ACTING.includes(user.role);
    stub(routesOf(whole));
    const view = await open(user, DRAFTED);
    // Whoever reads it reads who drafted it and what was left out.
    expect(
      Array.from((draftNotes() as HTMLElement).children).map(
        (child) => child.className,
      ),
      who,
    ).toEqual([
      "owner-email-draft-by",
      "owner-email-draft-model",
      "",
      "owner-email-draft-open",
      "",
      "owner-email-draft-unused",
      // The answers as text, for a reader who is offered no form.
      ...(acts ? [] : ["owner-email-draft-parts"]),
    ]);
    if (acts) {
      expect(replyForm(), who).not.toBeNull();
      expect(paneButtons(), who).toContain("Review the letter");
      expect(paneButtons(), who).toContain("Set aside");
    } else {
      expect(paneButtons(), who).toEqual([]);
      expect(pane().querySelector("form, input, textarea, select"), who).toBe(
        null,
      );
      expect(
        Array.from(
          pane().querySelectorAll(".owner-email-draft-parts > li"),
        ).map((part) =>
          Array.from(part.children).map((line) => [
            line.className,
            line.textContent,
          ]),
        ),
        who,
      ).toEqual([
        [
          ["owner-email-draft-point", "A question on the documents"],
          ["owner-email-draft-answer", DRAFT_ANSWER],
          ["owner-email-draft-source", PETS_WORDS],
        ],
        // A part with no point shows none.
        [
          ["owner-email-draft-answer", "Amount owed: $125.00."],
          ["owner-email-draft-source", "Amount owed: $125.00"],
        ],
      ]);
    }
    view.unmount();
    queryClient.clear();
  }

  // An email that needs a person, and a finished email whose proposal
  // still waits: read, with no button.
  const reader = staff("read_only");
  stub({
    [LIST]: () => json(200, page([NEEDS])),
    [detailOf(NEEDS)]: () =>
      json(200, detail(NEEDS, { draft: draftForAPerson() })),
  });
  const second = await open(reader, NEEDS);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "the reply held no answer"],
  ]);
  expect(paneButtons()).toEqual([]);
  second.unmount();
  queryClient.clear();

  stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () => json(200, detail(REPLIED, { draft: draft() })),
  });
  await open(reader, REPLIED);
  expect(paneButtons()).toEqual([]);
  expect(pane().textContent).not.toContain(STILL_WAITS);
  expect(pane().querySelector(".owner-email-draft-waits")).toBeNull();
});

// protects=M4-2-2 criterion 16 and "The page", "Set aside on a drafted email": "Set aside" under a drafted email's form opens the first piece's form for it in the place of the reply's form; "Cancel" brings the reply's form back, holding what was typed, with the keyboard's place on "Set aside"; the form sends `set_owner_email_aside` and then, once that was carried out, `reject_proposal` with the proposal's id and the reason "email set aside", in that order and each once, the second under the key `keyFor` gives the person, the command and the email; the pane then shows the email as set aside, and the page says once that what waits has changed; and where the first call was refused or got no answer, the second is not sent;
// fails_when=the form that sets aside stands beside the reply's form, "Cancel" brings back the draft as it was and loses a typed text, the rejection is sent before the setting aside or without it, twice, with another reason or for another proposal, the rejection is sent after a refusal of the setting aside, the pane still shows the form, or the count's key is invalidated twice or not at all;
// no_claim=requests are stubbed. The second call's answer is not read: where it is refused the email is finished all the same, and the finished email then offers the proposal's rejection, which the test before this one holds.
test("Set aside on a drafted email sends its two calls in order, and Cancel brings the reply's form back as it was typed", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = drafted();
  let aside: () => Response = () => refusal(409, "already_finished");
  const { calls, seen } = stub({
    ...routesOf(() => current),
    [SET_ASIDE]: () => aside(),
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID, status: "rejected" }),
  });
  const user = staff("manager");
  await open(user, DRAFTED);
  holdWaiting();
  const wrapper = pane().lastElementChild as HTMLElement;

  // Something is typed into the draft.
  fireEvent.change(answerField(1), {
    target: { value: `${DRAFT_ANSWER} Thank you.` },
  });
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Set aside" }),
  );
  // In the place of the reply's form: that form is not shown, and the
  // form that sets aside stands after it.
  expect(wrapper.hasAttribute("hidden")).toBe(true);
  expect(wrapper.contains(replyForm())).toBe(true);
  const asideForm = pane().querySelector(".owner-email-aside-form");
  expect(asideForm).not.toBeNull();
  expect(pane().lastElementChild).toBe(asideForm);
  expect(
    within(pane()).queryByRole("button", { name: "Review the letter" }),
  ).toBeNull();
  expect(document.activeElement).toBe(within(pane()).getByLabelText("Reason"));

  // Cancel: the reply's form again, holding what was typed, with the
  // keyboard's place on its "Set aside".
  await userEvent.click(within(pane()).getByRole("button", { name: "Cancel" }));
  expect(pane().querySelector(".owner-email-aside-form")).toBeNull();
  expect(wrapper.hasAttribute("hidden")).toBe(false);
  expect(answerField(1).value).toBe(`${DRAFT_ANSWER} Thank you.`);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(document.activeElement).toBe(
    within(replyForm()).getByRole("button", { name: "Set aside" }),
  );
  expect(postsOf(calls)).toEqual([]);

  // The setting aside is refused: its words, and no rejection is sent.
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Set aside" }),
  );
  const send = () =>
    pane().querySelector(
      '.owner-email-aside-form button[type="submit"]',
    ) as HTMLButtonElement;
  await userEvent.click(send());
  expect((await within(pane()).findByRole("alert")).textContent).toBe(
    "This email is already finished.",
  );
  expect(postsOf(calls)).toEqual([SET_ASIDE_PATH]);
  // And after no answer, while the email still reads as drafted.
  aside = noAnswer;
  await waitFor(() => expect(send().disabled).toBe(false));
  await userEvent.click(send());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "The result is not known. The list has been refreshed.",
    ),
  );
  expect(postsOf(calls)).toEqual([SET_ASIDE_PATH, SET_ASIDE_PATH]);
  expect(saidWaitingChanged(said)).toBe(0);

  // Carried out: the setting aside, and then the rejection.
  aside = () => {
    current = detail(
      { ...DRAFTED, status: "set_aside" },
      {
        handling: setAside(),
        draft: draft({ proposal: proposal({ status: "rejected" }) }),
      },
    );
    return executed({ handling_id: "01960000-0000-7000-8000-0000000000d7" });
  };
  await waitFor(() => expect(send().disabled).toBe(false));
  await userEvent.click(send());
  await waitFor(() =>
    expect(
      pane().querySelector(".owner-email-outcome .pill")?.textContent,
    ).toBe("Set aside"),
  );
  expect(postsOf(calls)).toEqual([
    SET_ASIDE_PATH,
    SET_ASIDE_PATH,
    SET_ASIDE_PATH,
    REJECT_PATH,
  ]);
  const [{ idempotency_key: key, payload }] = (await sentTo(
    calls,
    REJECT_PATH,
  )) as [Sent];
  expect(payload).toEqual({
    proposal_id: PROPOSAL_ID,
    reason: "email set aside",
  });
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "reject_proposal", rowId: DRAFTED.id },
      payload,
    ),
  );
  expect((await sentTo(calls, SET_ASIDE_PATH))[2]?.payload).toEqual({
    email_id: DRAFTED.id,
    reason: "no_reply_needed",
    note: null,
  });
  // The pane shows the email as it now is, with no form and no button.
  expect(pane().querySelector("form")).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(emailReads(seen)).toBeGreaterThanOrEqual(2);
  // What waits has changed: said once, for the run of the two commands.
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-2-2 criterion 16 and "The page", "Reject the draft": a rejection of a finished email's draft that got no answer says so in the page's words and sends nothing more until the email and the list were asked again; where the proposal then still waits the same call can be sent again, under the key it had, and nothing is said of what waits; where it reads as decided the call was carried out after all: the sentence and the button are gone, and what waits is said to have changed, once; and a role that may not reject reads in the page's words;
// fails_when=a rejection with no answer is shown as a refusal or as nothing, the button can be pressed while the result is not known, a second press goes out under another key, a rejection that was carried out after all leaves the button or says nothing of what waits, or says it twice, or a 403 reads otherwise than every form of the page has it;
// no_claim=requests are stubbed with a rejection that never answers.
test("a rejection of a finished email's draft with no answer is asked about again, and carried out after all changes what waits once", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let status: "pending" | "rejected" = "pending";
  let carriedOut = false;
  const { calls } = stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () =>
      json(
        200,
        detail(REPLIED, { draft: draft({ proposal: proposal({ status }) }) }),
      ),
    [REJECT]: () => {
      if (carriedOut) {
        status = "rejected";
      }
      return noAnswer();
    },
  });
  const first = await open(staff("manager"), REPLIED);
  holdWaiting();
  const button = () =>
    within(pane()).getByRole("button", {
      name: "Reject the draft",
    }) as HTMLButtonElement;

  // No answer, and the proposal still waits.
  await userEvent.click(button());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "The result is not known. The list has been refreshed.",
    ),
  );
  expect(pane().textContent).toContain(STILL_WAITS);
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);

  // No answer again, and this time the rejection was carried out.
  carriedOut = true;
  await waitFor(() => expect(button().disabled).toBe(false));
  await userEvent.click(button());
  await waitFor(() => expect(paneButtons()).toEqual([]));
  expect(pane().textContent).not.toContain(STILL_WAITS);
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
  // The two presses were one call.
  const sent = await sentTo(calls, REJECT_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]).toEqual(sent[0]);
  first.unmount();
  queryClient.clear();

  // A role that may not: the page's words, and the button stays.
  stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () => json(200, detail(REPLIED, { draft: draft() })),
    [REJECT]: () => refusal(403, "forbidden"),
  });
  await open(staff("manager"), REPLIED);
  await userEvent.click(button());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "Your role cannot do this.",
    ),
  );
  expect(paneButtons()).toEqual(["Reject the draft"]);
});

// protects=M4-2-2, "The page", with the first piece's "An open email": a drafted email a command of this pane finished is never shown again as one that waits: where its reading still gives it as drafted after an approval that was carried out, the pane says that the email could not be loaded, with a way to try again, and shows neither the form nor the letter with its button; once it reads as replied it is shown so; and what waits was said to have changed, once; and an email that is not finished says, for a sender who owns several homes, the first piece's sentence on choosing the home, also where it is drafted;
// fails_when=after an approval that was carried out and a reading that still says `drafted` the pane shows the form or "Finalize as drafted" again, so that a second approval is tried, the email is not shown as replied once it reads so, the count's key is invalidated twice, or a drafted email of an owner of several homes loses the sentence on choosing the home;
// no_claim=requests are stubbed with a reading that lags one answer behind the command.
test("a drafted email that was finalized is not shown again as one that waits, and keeps the sentence on choosing a home", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const mail = { ...DRAFTED, sender: OWNER_OF_TWO_HERE };
  let current = detail(mail, { draft: draft() });
  const { calls } = stub({
    [LIST]: () => json(200, page([mail])),
    [detailOf(mail)]: () => json(200, current),
    [letterOf(mail)]: () => json(200, letterAnswer()),
    // The approval is carried out, and the email's reading does not show
    // it yet.
    [APPROVE]: () =>
      executed({ proposal_id: PROPOSAL_ID, status: "approved", result: {} }),
  });
  await open(staff("manager"), mail);
  holdWaiting();
  // An owner of several homes: the first piece's sentence, on a drafted
  // email too, and a form that holds no home.
  expect(pane().querySelector(".owner-email-record-more")?.textContent).toBe(
    "Choose the home this is about before you add a figure.",
  );
  expect(choices(homeField() as HTMLSelectElement)).toEqual([
    [HOME_101.unit_id, "101"],
    [HOME_204.unit_id, "204"],
    ["", "No home"],
  ]);
  expect(homeField()?.value).toBe("");

  await reviewTheLetter();
  await userEvent.click(finalizeButton("Finalize as drafted"));
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the email. Try again");
  // Nothing of an email that waits.
  expect(pane().querySelector("form")).toBeNull();
  expect(reviewedLetter()).toBeNull();
  expect(draftNotes()).toBeNull();
  expect(paneButtons()).toEqual(["Try again"]);
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);

  // Read again, it is shown as replied.
  current = detail(
    { ...mail, status: "replied" },
    {
      reply: reply(),
      draft: draft({ proposal: proposal({ status: "approved" }) }),
    },
  );
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await waitFor(() =>
    expect(
      pane().querySelector(".owner-email-outcome .pill")?.textContent,
    ).toBe("Replied"),
  );
  expect(paneButtons()).toEqual([]);
  expect(postsOf(calls).filter((path) => path === APPROVE_PATH)).toHaveLength(
    1,
  );
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-2-2, "The page": the list shows an email whose draft waits as "To decide" and one that needs a person as "Needs a person", each by the one table and on amber, as a lender questionnaire's row reads; and the list's choice stays the four, "Not finished", "Replied", "Set aside" and "All": the two new states are under "Not finished" and are no choices of their own;
// fails_when=a drafted row or one that needs a person has no pill, another colour, the stored name or the words of a new email, or the choice of the list gains "To decide" or "Needs a person";
// no_claim=the list is stubbed with a row of each of the five states under "All". That `status=waiting` holds the three that are not finished is the server's test.
test("the list shows a drafted email as To decide and one that needs a person as Needs a person, and its choice stays the four", async () => {
  const rows = [
    row(1, "new"),
    DRAFTED,
    NEEDS,
    REPLIED,
    row(3, "set_aside", { subject: "Thank you" }),
  ];
  stub({ [LIST]: () => json(200, page(rows)) });
  renderPage(staff("manager"), "/owner-emails?status=all");
  await screen.findByRole("link", { name: "A broken light" });
  expect(
    Array.from(document.querySelectorAll(".owner-email-table tbody tr")).map(
      (line) => {
        const pill = line.querySelector(".pill");
        return [pill?.textContent, pill?.className];
      },
    ),
  ).toEqual([
    ["To answer", "pill amber"],
    ["To decide", "pill amber"],
    ["Needs a person", "pill amber"],
    ["Replied", "pill green"],
    ["Set aside", "pill grey"],
  ]);
  expect(pillClass(OWNER_EMAIL.drafted)).toBe("pill amber");
  expect(OWNER_EMAIL.drafted.text).toBe("To decide");
  expect(OWNER_EMAIL.needs_person.text).toBe("Needs a person");
  // The choice: the four, and no other.
  expect(
    Array.from(
      (screen.getByLabelText("Status") as HTMLSelectElement).options,
    ).map((option) => [option.value, option.text]),
  ).toEqual([
    ["", "Not finished"],
    ["replied", "Replied"],
    ["set_aside", "Set aside"],
    ["all", "All"],
  ]);
});

// A text that would be markup if it were ever set as HTML: a bold tag, a
// script and a picture whose failure would run code.
function markup(what: string): string {
  return `<b>${what}</b><script>window.planted = "${what}"</script><img src=x onerror="window.planted = 1">`;
}

// protects=M4-2-2 criterion 16 and owner reply rule 6, with owner email rule 7: nothing of a draft is ever set as HTML: a point, an answer, a source's title and heading, an open point, the point of a part that was not used, a stored reason and the model's name, each of which holds a tag, are in the document as those characters, in the form's fields for a person who may act and as text for a reader who may not, and no such element exists and nothing ran;
// fails_when=a text of a draft is set as HTML anywhere in the pane, so that a `b`, a `script` or an `img` element stands in the document or the planted code ran, or a text is cut at its first tag;
// no_claim=the answers are stubbed with a draft whose every text holds a tag. The letter the form then reviews is held to the same by `ReplyFormDraft.test.tsx`.
test("a draft whose answer, points, reason and model hold a tag is shown as text", async () => {
  const planted = () => (window as unknown as { planted?: unknown }).planted;
  const elements = () =>
    document.body.querySelectorAll("b, script, img").length;
  const marked = () =>
    drafted({
      model: markup("model"),
      left_open: [markup("open")],
      unusable: [{ part: 2, rule: "no_source", point: markup("unused") }],
      proposal: proposal({
        parts: [
          {
            point: markup("point"),
            answer: markup("answer"),
            sources: [
              {
                kind: "section",
                document_id: DOCUMENT_ID,
                section: "7.2",
                title: markup("title"),
                heading: markup("heading"),
              },
            ],
          },
        ],
      }),
    });

  // A person who may act: the draft's element, and the form's fields.
  stub(routesOf(marked));
  const first = await open(staff("manager"), DRAFTED);
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  const held = draftNotes() as HTMLElement;
  expect(held.querySelector(".owner-email-draft-model")?.textContent).toBe(
    markup("model"),
  );
  expect(held.querySelector(".owner-email-draft-open li")?.textContent).toBe(
    markup("open"),
  );
  expect(held.querySelector(".owner-email-draft-point")?.textContent).toBe(
    markup("unused"),
  );
  expect(pointField(1).value).toBe(markup("point"));
  expect(answerField(1).value).toBe(markup("answer"));
  expect(sourcesOf(1)).toEqual([
    `${markup("title")}, section 7.2, ${markup("heading")}`,
  ]);
  first.unmount();
  queryClient.clear();

  // A reader who may not: the answers as text.
  stub(routesOf(marked));
  const second = await open(staff("read_only"), DRAFTED);
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  const answers = pane().querySelector(".owner-email-draft-parts li");
  expect(
    Array.from(answers?.children ?? []).map((line) => line.textContent),
  ).toEqual([
    markup("point"),
    markup("answer"),
    `${markup("title")}, section 7.2, ${markup("heading")}`,
  ]);
  for (const line of Array.from(answers?.children ?? [])) {
    expect(line.children).toHaveLength(0);
  }
  second.unmount();
  queryClient.clear();

  // An email that needs a person: the stored reason.
  stub({
    [LIST]: () => json(200, page([NEEDS])),
    [detailOf(NEEDS)]: () =>
      json(
        200,
        detail(NEEDS, {
          draft: draftForAPerson({
            reason: markup("reason"),
            left_open: [markup("open")],
          }),
        }),
      ),
  });
  await open(staff("manager"), NEEDS);
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  expect(pane().querySelector(".owner-email-draft-reason")?.textContent).toBe(
    markup("reason"),
  );
  expect(pane().querySelector(".owner-email-draft-open li")?.textContent).toBe(
    markup("open"),
  );
});
