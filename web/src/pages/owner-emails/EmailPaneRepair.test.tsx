// The one line an open email's pane gained for the answers the Owner reply
// agent asked for again (docs/specs/m4-2-3-owner-reply-repair.md, "The
// reading and the page", and criterion 13): where `repair_calls` is over 0
// the draft's element says for how many answers that broke a rule the agent
// asked again and how many then passed the checks, directly above what the
// draft left out, in both of its forms, as text; and where no answer was
// asked again the pane is as it was, which is every draft of the stand-in.
//
// What else a draft shows is held by `EmailPaneDraft.test.tsx`, and the
// line's words alone by `draftWords.test.ts`.
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import { json } from "../../test/helpers";
import type { Detail, Draft, UnusablePart } from "./reading";
import {
  detail,
  detailOf,
  draft,
  draftForAPerson,
  draftNotes,
  LIST,
  open,
  page,
  pane,
  proposal,
  replyForm,
  row,
  staff,
  stub,
} from "./support";

const DRAFTED = row(5, "drafted");
const NEEDS = row(6, "needs_person", { subject: "A broken light" });

const DRAFTED_AT =
  "Drafted by the Owner reply agent · Nov 26, 2026, 5:30 PM PST";
const RECORDED_SINCE =
  "A document of this association was recorded after this draft. Check that the answers still stand.";
// The class of the model's line, which the new line takes: the style sheet
// gained no rule for it.
const MODEL_CLASS = "owner-email-draft-model";

// The parts of a reply that code left out, and what the pane says of each.
const LEFT_OUT: UnusablePart[] = [
  { part: 2, rule: "stray_digit", point: "The late fee" },
  { part: 3, rule: "no_source", point: null },
];
const LEFT_OUT_WORDS =
  "The late feeIt held a number that is neither quoted from a section nor a figure of the account." +
  "An answerIt named no section and no figure to rest on.";

/** The routes the pane of an email asks, with that draft. */
function routesOf(mail: typeof DRAFTED, given: Draft) {
  const read: Detail = detail(mail, { draft: given });
  return {
    [LIST]: () => json(200, page([mail])),
    [detailOf(mail)]: () => json(200, read),
  };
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

/** The lines of the draft's element that say an answer was asked again:
 * those of the model's class that begin with the line's first words. */
function askedAgainLines(): Element[] {
  return Array.from(pane().querySelectorAll(`p.${MODEL_CLASS}`)).filter(
    (line) => (line.textContent ?? "").startsWith("Asked again"),
  );
}

// protects=M4-2-3 criterion 13 and "The reading and the page": a drafted email for which the agent asked again shows one line, in the class of the model's line, directly above what the draft left out: after who drafted it, the model and the line on a document recorded since, and before the heading of the open points; where the draft left nothing out the line is the last thing of the draft's element, before the form; and a reader who is offered no form reads it above what was left out and above the draft's answers; the line is text: one text and no element inside it;
// fails_when=the line is missing for a draft whose `repair_calls` is over 0, stands under "Left for you to answer" or "Drafted and not used", above the model or the line on a recorded document, inside the form or after the answers, is drawn twice, takes a class of its own, which the style sheet has no rule for, or holds an element;
// no_claim=the answers are stubbed with a draft of two answers asked again of which one passed. Which answer of the proposal was a second attempt is not stored and not shown; no browser file and no photograph shows the line, since no draft of the gate was asked again.
test("a drafted email says for how many answers the agent asked again, directly above what the draft left out", async () => {
  const LINE =
    "Asked again for 2 answers that broke a rule. 1 then passed the checks.";
  stub(
    routesOf(
      DRAFTED,
      draft({
        documents_recorded_since: true,
        left_open: ["A broken light"],
        unusable: LEFT_OUT,
        repair_calls: 2,
        repaired: 1,
      }),
    ),
  );
  const first = await open(staff("manager"), DRAFTED);
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", MODEL_CLASS, "stand-in"],
    ["P", "owner-email-draft-recorded", RECORDED_SINCE],
    ["P", MODEL_CLASS, LINE],
    ["H3", "", "Left for you to answer"],
    ["UL", "owner-email-draft-open", "A broken light"],
    ["H3", "", "Drafted and not used"],
    ["UL", "owner-email-draft-unused", LEFT_OUT_WORDS],
  ]);
  // Once, as text: one text node and no element.
  const [line, ...more] = askedAgainLines();
  expect(more).toEqual([]);
  expect(line?.children).toHaveLength(0);
  expect(line?.childNodes).toHaveLength(1);
  expect(line?.firstChild?.nodeType).toBe(Node.TEXT_NODE);
  // In the draft's element, and not in the form under it.
  expect(draftNotes()?.contains(line ?? null)).toBe(true);
  expect(replyForm().contains(line ?? null)).toBe(false);
  first.unmount();
  queryClient.clear();

  // A draft that left nothing out: the line is the element's last, under
  // the model, and the form follows.
  stub(routesOf(DRAFTED, draft({ repair_calls: 1, repaired: 1 })));
  const second = await open(staff("manager"), DRAFTED);
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", MODEL_CLASS, "stand-in"],
    [
      "P",
      MODEL_CLASS,
      "Asked again for 1 answer that broke a rule. 1 then passed the checks.",
    ],
  ]);
  expect(draftNotes()?.nextElementSibling?.contains(replyForm())).toBe(true);
  second.unmount();
  queryClient.clear();

  // A reader who is offered no form: above what was left out, and above
  // the draft's answers.
  stub(
    routesOf(
      DRAFTED,
      draft({ unusable: LEFT_OUT, repair_calls: 2, repaired: 1 }),
    ),
  );
  await open(staff("read_only"), DRAFTED);
  expect(notes().map(([tag, name]) => [tag, name])).toEqual([
    ["P", "owner-email-draft-by"],
    ["P", MODEL_CLASS],
    ["P", MODEL_CLASS],
    ["H3", ""],
    ["UL", "owner-email-draft-unused"],
    ["OL", "owner-email-draft-parts"],
  ]);
  expect(notes()[2]?.[2]).toBe(LINE);
});

// protects=M4-2-3 criterion 13 and "The reading and the page": the line's two sentences in each of their forms, letter for letter: "Asked again for 1 answer that broke a rule." for one and "Asked again for 2 answers that broke a rule." for several, and "None then passed the checks.", "1 then passed the checks." or "2 then passed the checks.", with one space between the two;
// fails_when=one answer reads "1 answers" or several read "answer", none that passed reads "0 then passed the checks.", a count is another than the reading's, the two counts are swapped, or the two sentences are joined with no space or stand in two elements;
// no_claim=the answers are stubbed with each pair of counts a draft's row can hold; that a row holds no more passed than asked, and at most three, is the server's test.
test("the line reads in each of its forms: none, one and several", async () => {
  const forms: [number, number, string][] = [
    [
      1,
      0,
      "Asked again for 1 answer that broke a rule. None then passed the checks.",
    ],
    [
      1,
      1,
      "Asked again for 1 answer that broke a rule. 1 then passed the checks.",
    ],
    [
      2,
      0,
      "Asked again for 2 answers that broke a rule. None then passed the checks.",
    ],
    [
      2,
      1,
      "Asked again for 2 answers that broke a rule. 1 then passed the checks.",
    ],
    [
      2,
      2,
      "Asked again for 2 answers that broke a rule. 2 then passed the checks.",
    ],
    [
      3,
      0,
      "Asked again for 3 answers that broke a rule. None then passed the checks.",
    ],
    [
      3,
      1,
      "Asked again for 3 answers that broke a rule. 1 then passed the checks.",
    ],
    [
      3,
      2,
      "Asked again for 3 answers that broke a rule. 2 then passed the checks.",
    ],
    [
      3,
      3,
      "Asked again for 3 answers that broke a rule. 3 then passed the checks.",
    ],
  ];
  for (const [asked, passed, words] of forms) {
    stub(
      routesOf(
        DRAFTED,
        draft({ unusable: LEFT_OUT, repair_calls: asked, repaired: passed }),
      ),
    );
    const view = await open(staff("manager"), DRAFTED);
    expect(
      askedAgainLines().map((line) => line.textContent),
      `${asked}, ${passed}`,
    ).toEqual([words]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M4-2-3 criterion 13 and "The reading and the page": the line stands in the other form of the draft's element too, directly above what the draft left out: for a draft that needs a person with a stored reason, under the pill and the reason; and for one whose proposal a person rejected, under "The draft was not used.";
// fails_when=the line is missing for a draft that needs a person or for one whose proposal was rejected, as when one branch of the element alone draws it, stands above the reason or the pill, or under a heading of what was left out;
// no_claim=the answers are stubbed: a draft no answer of which could be used, of three asked again and none passed, and a rejected draft of two asked again and both passed.
test("an email that needs a person, and one whose draft was rejected, show the line under the reason", async () => {
  const three: UnusablePart[] = [1, 2, 3].map((part) => ({
    part,
    rule: "no_source",
    point: null,
  }));
  stub(
    routesOf(
      NEEDS,
      draftForAPerson({
        disposition: "nothing_usable",
        reason: "no answer of the reply could be used",
        unusable: three,
        repair_calls: 3,
        repaired: 0,
      }),
    ),
  );
  const first = await open(staff("manager"), NEEDS);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "no answer of the reply could be used"],
    [
      "P",
      MODEL_CLASS,
      "Asked again for 3 answers that broke a rule. None then passed the checks.",
    ],
    ["H3", "", "Drafted and not used"],
    [
      "UL",
      "owner-email-draft-unused",
      "An answerIt named no section and no figure to rest on.".repeat(3),
    ],
  ]);
  expect(askedAgainLines()).toHaveLength(1);
  first.unmount();
  queryClient.clear();

  // A draft whose proposal a person rejected: it has no stored reason.
  stub(
    routesOf(
      NEEDS,
      draft({
        proposal: proposal({ status: "rejected" }),
        left_open: ["What is owed on the account"],
        repair_calls: 2,
        repaired: 2,
      }),
    ),
  );
  await open(staff("manager"), NEEDS);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "The draft was not used."],
    [
      "P",
      MODEL_CLASS,
      "Asked again for 2 answers that broke a rule. 2 then passed the checks.",
    ],
    ["H3", "", "Left for you to answer"],
    ["UL", "owner-email-draft-open", "What is owed on the account"],
  ]);
  expect(askedAgainLines()).toHaveLength(1);
});

// protects=M4-2-3 criterion 13 and "The reading and the page": where no answer was asked again the pane is as it was: a drafted email, with or without parts left out, and an email that needs a person show no such line and no word of it, which is every draft of the stand-in, so that no page of the gate and of the demo changes;
// fails_when=a draft whose `repair_calls` is 0 shows the line, as "Asked again for 0 answers" would be, or any word of it, or the draft's element gains a second element of the model's class or any other child;
// no_claim=the answers are stubbed with the two counts at 0, as the reading sends them for a draft no answer of which was asked again.
test("nothing is said where no answer was asked again", async () => {
  const none = { repair_calls: 0, repaired: 0 };
  stub(routesOf(DRAFTED, draft(none)));
  const plain = await open(staff("manager"), DRAFTED);
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", MODEL_CLASS, "stand-in"],
  ]);
  expect(pane().textContent).not.toContain("Asked again");
  expect(pane().textContent).not.toContain("passed the checks");
  plain.unmount();
  queryClient.clear();

  // With parts left out, and none asked again.
  stub(routesOf(DRAFTED, draft({ ...none, unusable: LEFT_OUT })));
  const leftOut = await open(staff("manager"), DRAFTED);
  expect(notes()).toEqual([
    ["P", "owner-email-draft-by", DRAFTED_AT],
    ["P", MODEL_CLASS, "stand-in"],
    ["H3", "", "Drafted and not used"],
    ["UL", "owner-email-draft-unused", LEFT_OUT_WORDS],
  ]);
  expect(pane().querySelectorAll(`.${MODEL_CLASS}`)).toHaveLength(1);
  expect(askedAgainLines()).toEqual([]);
  leftOut.unmount();
  queryClient.clear();

  // An email that needs a person.
  stub(routesOf(NEEDS, draftForAPerson({ ...none, unusable: LEFT_OUT })));
  await open(staff("manager"), NEEDS);
  expect(notes()).toEqual([
    ["P", "pill amber", "Needs a person"],
    ["P", "owner-email-draft-reason", "the reply held no answer"],
    ["H3", "", "Drafted and not used"],
    ["UL", "owner-email-draft-unused", LEFT_OUT_WORDS],
  ]);
  expect(pane().querySelectorAll(`.${MODEL_CLASS}`)).toHaveLength(0);
  expect(pane().textContent).not.toContain("Asked again");
  expect(pane().textContent).not.toContain("passed the checks");
});
