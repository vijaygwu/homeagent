// What the reply's form holds of a draft
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page", and criterion 16):
// the association of the draft's row, the home and the parts of the
// proposal's stored payload, what becomes of a home the sender no longer
// owns, and when two bodies of the letter's reading are one reply.
import { expect, test } from "vitest";
import { basisOf, citesAFigure, sameBody } from "./basis";
import type { LetterBody, Sender } from "./reading";
import {
  ABBOTT,
  BIRCH,
  DOCUMENT_ID,
  DRAFT_ANSWER,
  DRAFT_SHA256,
  detail,
  draft,
  draftForAPerson,
  figurePart,
  HOME_12B,
  HOME_101,
  HOME_204,
  OWNER_OF_ONE,
  OWNER_OF_SEVERAL,
  OWNS_NO_HOME,
  PROPOSAL_ID,
  proposal,
  row,
  sectionPart,
  UNKNOWN,
} from "./support";

const DRAFTED = row(5, "drafted");
const SECTION_SENT = {
  kind: "section",
  document_id: DOCUMENT_ID,
  section: "7.2",
};
const FIGURE_SENT = { kind: "figure", figure: "owed", value: "$125.00" };

// protects=M4-2-2 criterion 16 and "The page", item 4: the form holds the association of the draft's row, and the home and the parts of the proposal's stored payload: no home where the proposal names none, whatever home the row names; the proposal's id and digest while it is pending, and neither once it was decided; the body the proposal's payload is, with a section by its document and its number and a figure by its name and its value alone; and whether the draft left something out; an email with no draft, and a draft that names no proposal, give the form nothing to hold;
// fails_when=the form is given the row's home, the sender's one home or another association, a part loses its point, its answer or a source, a decided proposal is given as one that can be approved, the body that stands for "nothing changed" holds a title, a heading or a figure's text, which no reading is sent, or a draft that left a point open or did not use a part is not said to have;
// no_claim=the function alone, on readings written out in this folder's fixtures; that the form opens with what it gives is the page tests'.
test("the form is given the row's association and the proposal's home and parts, and nothing for an email with no proposal", () => {
  expect(basisOf(detail(row(1, "new")))).toBeNull();
  expect(
    basisOf(detail(row(6, "needs_person"), { draft: draftForAPerson() })),
  ).toBeNull();

  // The row names a home and the proposal none: no home.
  const sections = basisOf(
    detail(DRAFTED, {
      draft: draft({
        unit_id: HOME_101.unit_id,
        unit_label: "101",
        association_id: ABBOTT.id,
        left_open: [],
        unusable: [],
      }),
    }),
  );
  expect(sections).toEqual({
    associationId: ABBOTT.id,
    associationName: ABBOTT.name,
    unitId: "",
    parts: [
      {
        point: "A question on the documents",
        answer: DRAFT_ANSWER,
        sources: [
          {
            ...SECTION_SENT,
            title: "Rules of Abbott Townhomes",
            heading: "Pets: Number",
          },
        ],
      },
    ],
    homeGone: false,
    pending: { proposalId: PROPOSAL_ID, letterSha256: DRAFT_SHA256 },
    drafted: {
      association_id: ABBOTT.id,
      unit_id: null,
      parts: [
        {
          point: "A question on the documents",
          answer: DRAFT_ANSWER,
          sources: [SECTION_SENT],
        },
      ],
    },
    leftOut: false,
  });

  // A proposal that names the sender's home, with a figure and a part
  // that has no point.
  const figures = basisOf(
    detail(DRAFTED, {
      draft: draft({
        proposal: proposal({
          unit_id: HOME_101.unit_id,
          parts: [sectionPart({ point: null }), figurePart()],
        }),
      }),
    }),
  );
  expect(figures?.unitId).toBe(HOME_101.unit_id);
  expect(figures?.homeGone).toBe(false);
  expect(figures?.parts.map((part) => part.point)).toEqual([
    "",
    "What is owed",
  ]);
  expect(figures?.parts[1]?.sources).toEqual([
    { ...FIGURE_SENT, text: "Amount owed" },
  ]);
  expect(figures?.drafted).toEqual({
    association_id: ABBOTT.id,
    unit_id: HOME_101.unit_id,
    parts: [
      { point: null, answer: DRAFT_ANSWER, sources: [SECTION_SENT] },
      {
        point: "What is owed",
        answer: "Amount owed: $125.00.",
        sources: [FIGURE_SENT],
      },
    ],
  });

  // A proposal that was decided is none that can be approved.
  for (const status of ["approved", "rejected"] as const) {
    const decided = basisOf(
      detail(DRAFTED, { draft: draft({ proposal: proposal({ status }) }) }),
    );
    expect(decided?.pending, status).toBeNull();
    expect(decided?.parts, status).toHaveLength(1);
  }

  // What a draft left out: an open point, a part that was not used.
  for (const given of [
    { left_open: ["What is owed on the account"] },
    {
      unusable: [{ part: 2, rule: "no_source" as const, point: null }],
    },
  ]) {
    expect(basisOf(detail(DRAFTED, { draft: draft(given) }))?.leftOut).toBe(
      true,
    );
  }
});

// protects=M4-2-2 criterion 16 and "The page", item 4: where the proposal names a home that is not among the homes the sender owns today, in the draft's association, the form cannot hold it: it is given no home, the draft's parts without their figure sources, and is told so; while the body that stands for the draft still names that home and those figures, so that such a form never reads as unchanged;
// fails_when=a home the sender sold, a home of another association or a home of an address on no record is given to the form, a figure of that home stays among the sources, a section is dropped with the figures, the form is not told that the home is gone, or the body that stands for the draft is cut down with the form, so that the cut-down form reads as the draft;
// no_claim=the function alone, with senders written out; that the page then says the spec's line is the page tests'.
test("a home the sender no longer owns is not given to the form, and its figures are taken out of the sources", () => {
  const drafted = draft({
    unit_id: HOME_101.unit_id,
    proposal: proposal({
      unit_id: HOME_101.unit_id,
      parts: [
        sectionPart({
          sources: [...figurePart().sources, ...sectionPart().sources],
        }),
        figurePart(),
      ],
    }),
  });
  const senders: [string, Sender][] = [
    ["another home of the association", { ...OWNER_OF_ONE, homes: [HOME_204] }],
    ["homes of two associations", OWNER_OF_SEVERAL],
    ["no home", OWNS_NO_HOME],
    ["no record", UNKNOWN],
    // The same unit under another association's name is no home of the
    // draft's association.
    [
      "the home under another association",
      {
        ...OWNER_OF_ONE,
        homes: [{ ...HOME_101, association_id: BIRCH.id }],
      },
    ],
  ];
  for (const [name, sender] of senders) {
    const basis = basisOf(detail({ ...DRAFTED, sender }, { draft: drafted }));
    expect(basis?.homeGone, name).toBe(true);
    expect(basis?.unitId, name).toBe("");
    expect(
      basis?.parts.map((part) => part.sources.map((source) => source.kind)),
      name,
    ).toEqual([["section"], []]);
    expect(
      basis?.parts.map((part) => part.answer),
      name,
    ).toEqual([DRAFT_ANSWER, "Amount owed: $125.00."]);
    // The draft itself is as it was proposed.
    expect(basis?.drafted.unit_id, name).toBe(HOME_101.unit_id);
    expect(
      basis?.drafted.parts.map((part) => part.sources),
      name,
    ).toEqual([[FIGURE_SENT, SECTION_SENT], [FIGURE_SENT]]);
  }
  expect(HOME_12B.association_id).toBe(BIRCH.id);

  // The sender still owns it: the home, and every source.
  const kept = basisOf(detail(DRAFTED, { draft: drafted }));
  expect(kept?.homeGone).toBe(false);
  expect(kept?.unitId).toBe(HOME_101.unit_id);
  expect(kept?.parts.map((part) => part.sources.length)).toEqual([2, 1]);
});

// protects=M4-2-2 criterion 16 and "The page", "Finalize as drafted": "the person changed nothing" has one rule: the body the letter's reading was sent is the body the proposal's payload is: the same association, the same home or none, and the same parts in their order, each with its point, its answer and its sources in their order; a point that is null and one that is left out are the same; and any one difference makes another reply;
// fails_when=two bodies that differ in the association, the home, the number or the order of the parts, a point, an answer by one character, the number or the order of the sources, a section's document or number, or a figure's name or value read as one reply, so that a changed draft would be approved as drafted; or two equal bodies read as two;
// no_claim=the function alone.
test("two bodies are one reply only when nothing of them differs", () => {
  const body: LetterBody = {
    association_id: ABBOTT.id,
    unit_id: HOME_101.unit_id,
    parts: [
      {
        point: "Pets",
        answer: DRAFT_ANSWER,
        sources: [
          { kind: "section", document_id: DOCUMENT_ID, section: "7.2" },
          { kind: "figure", figure: "owed", value: "$125.00" },
        ],
      },
      { point: null, answer: "Thank you.", sources: [] },
    ],
  };
  const copy = (): LetterBody => JSON.parse(JSON.stringify(body));
  expect(sameBody(body, copy())).toBe(true);
  expect(sameBody(body, body)).toBe(true);
  // A point that is left out is a point that is null.
  const noPoint = copy();
  delete (noPoint.parts[1] as { point?: string | null }).point;
  expect(sameBody(body, noPoint)).toBe(true);
  expect(sameBody(noPoint, body)).toBe(true);
  // No home, written as null and as nothing.
  const noHome: LetterBody = { ...copy(), unit_id: null };
  const homeless: LetterBody = {
    association_id: body.association_id,
    parts: copy().parts,
  };
  expect(sameBody(noHome, homeless)).toBe(true);
  expect(sameBody(homeless, noHome)).toBe(true);

  const changes: [string, (changed: LetterBody) => void][] = [
    [
      "the association",
      (changed) => {
        changed.association_id = BIRCH.id;
      },
    ],
    [
      "the home",
      (changed) => {
        changed.unit_id = HOME_204.unit_id;
      },
    ],
    [
      "no home",
      (changed) => {
        changed.unit_id = null;
      },
    ],
    [
      "a part more",
      (changed) => {
        changed.parts.push({ point: null, answer: "More.", sources: [] });
      },
    ],
    [
      "a part fewer",
      (changed) => {
        changed.parts.pop();
      },
    ],
    [
      "the parts' order",
      (changed) => {
        changed.parts.reverse();
      },
    ],
    [
      "a point",
      (changed) => {
        (changed.parts[0] as { point: string | null }).point = "Dogs";
      },
    ],
    [
      "a point taken out",
      (changed) => {
        (changed.parts[0] as { point: string | null }).point = null;
      },
    ],
    [
      "an answer by one character",
      (changed) => {
        (changed.parts[0] as { answer: string }).answer = `${DRAFT_ANSWER} `;
      },
    ],
    [
      "a source fewer",
      (changed) => {
        changed.parts[0]?.sources.pop();
      },
    ],
    [
      "a source more",
      (changed) => {
        changed.parts[1]?.sources.push({
          kind: "figure",
          figure: "owed",
          value: "$125.00",
        });
      },
    ],
    [
      "the sources' order",
      (changed) => {
        changed.parts[0]?.sources.reverse();
      },
    ],
    [
      "a section's number",
      (changed) => {
        changed.parts[0]?.sources.splice(0, 1, {
          kind: "section",
          document_id: DOCUMENT_ID,
          section: "7.3",
        });
      },
    ],
    [
      "a section's document",
      (changed) => {
        changed.parts[0]?.sources.splice(0, 1, {
          kind: "section",
          document_id: PROPOSAL_ID,
          section: "7.2",
        });
      },
    ],
    [
      "a figure's value",
      (changed) => {
        changed.parts[0]?.sources.splice(1, 1, {
          kind: "figure",
          figure: "owed",
          value: "$130.00",
        });
      },
    ],
    [
      "a figure's name",
      (changed) => {
        changed.parts[0]?.sources.splice(1, 1, {
          kind: "figure",
          figure: "paid_ahead",
          value: "$125.00",
        });
      },
    ],
  ];
  for (const [name, change] of changes) {
    const changed = copy();
    change(changed);
    expect(sameBody(body, changed), name).toBe(false);
    expect(sameBody(changed, body), name).toBe(false);
  }

  // Whether a body cites a figure.
  expect(citesAFigure(body)).toBe(true);
  const sectionsAlone = copy();
  sectionsAlone.parts[0]?.sources.pop();
  expect(citesAFigure(sectionsAlone)).toBe(false);
});
