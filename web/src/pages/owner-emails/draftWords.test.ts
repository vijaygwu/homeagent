// The words of a draft of the Owner reply agent
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page"): the spec's own
// sentences, held letter for letter; the table of the ten rules a part of a
// reply can break and of the ten things a draft comes to, held to the
// lists the server's own file writes; and what a refusal on a draft reads
// as.
//
// This is a test of the screens and not of the server: the `web` service
// has the whole repository at `/repo`, so the server's file is read from
// the disk, as text, as this folder's `words.test.ts` reads its own.
import { expect, test } from "vitest";
import {
  ALREADY_DECIDED,
  AN_ANSWER,
  askedAgainWords,
  DISPOSITION,
  DRAFT_FIGURE_CHANGED,
  DRAFT_NOT_USED,
  DRAFT_STILL_WAITS,
  DRAFTED_BY,
  draftRefusalWords,
  HOME_GONE,
  LEFT_OPEN,
  NO_DRAFT,
  NOT_SAVED,
  NOT_USED,
  READ_AGAIN_TODAY,
  RECORDED_SINCE,
  REJECTED_FOR_CHANGES,
  REJECTED_FOR_FINISHED,
  REJECTED_FOR_SET_ASIDE,
  refusalWords,
  UNUSABLE_RULE,
  WITHOUT_LEFT_OUT,
} from "./words";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

/** A list of names the server's models write under `name`, in its order. */
function serversList(name: string): string[] {
  const models = node.process
    .getBuiltinModule("node:fs")
    .readFileSync(
      `${node.process.cwd()}/../server/correspondence/models.py`,
      "utf8",
    );
  const written = new RegExp(`^${name} = \\[([^\\]]*)\\]`, "m").exec(models);
  return [...(written?.[1] ?? "").matchAll(/"([a-z_]+)"/g)].map(
    (found) => found[1] ?? "",
  );
}

// protects=M4-2-2, "The page": every sentence the spec gives the page for a draft stands in the page's own file of words, letter for letter: who drafted it, that a document was recorded since, the two headings, "An answer", that the draft was not used, the line of a home the sender no longer owns, the box's words, the line of a letter of another day, that a draft was already decided, `figure_changed` on a draft, what a finished email says of a draft that still waits, the three lines of a new email the agent drafts no reply to, and the three reasons a draft's proposal is rejected with;
// fails_when=a sentence differs from the spec's by a letter, two of the three lines of a new email are swapped or one is missing, or a reason that is sent with a rejection is reworded;
// no_claim=the words alone, written out here from the spec; that the page draws each where the spec puts it is the page tests'.
test("the sentences of a draft are the spec's, letter for letter", () => {
  expect(DRAFTED_BY).toBe("Drafted by the Owner reply agent");
  expect(RECORDED_SINCE).toBe(
    "A document of this association was recorded after this draft. Check that the answers still stand.",
  );
  expect(LEFT_OPEN).toBe("Left for you to answer");
  expect(NOT_USED).toBe("Drafted and not used");
  expect(AN_ANSWER).toBe("An answer");
  expect(DRAFT_NOT_USED).toBe("The draft was not used.");
  expect(HOME_GONE).toBe(
    "The sender no longer owns the home this draft was made for. Its figures were taken out of the sources. Bring the answers to that.",
  );
  expect(WITHOUT_LEFT_OUT).toBe("Finalize without what the draft left out");
  expect(READ_AGAIN_TODAY).toBe(
    "The figures were read again today, so this letter is not the one that was drafted.",
  );
  expect(ALREADY_DECIDED).toBe("This draft was already decided.");
  expect(DRAFT_FIGURE_CHANGED).toBe(
    "A figure of the account has changed since this reply was drafted. Remove the figure, add it again, and change the answer, which still states the earlier value.",
  );
  expect(DRAFT_STILL_WAITS).toBe(
    "A draft of the agent still waits and can no longer be used.",
  );
  expect(Object.entries(NO_DRAFT)).toEqual([
    [
      "no_association",
      "The agent drafts no reply to this address: a person chooses the association.",
    ],
    [
      "several_associations",
      "The agent drafts no reply to this address: its homes are of more than one association.",
    ],
    ["level_off", "Drafting is switched off for this association."],
  ]);
  // The reasons a rejection is sent with.
  expect([
    REJECTED_FOR_CHANGES,
    REJECTED_FOR_SET_ASIDE,
    REJECTED_FOR_FINISHED,
  ]).toEqual([
    "finalized with changes",
    "email set aside",
    "email already finished",
  ]);
});

// protects=M4-2-3 criterion 13, "The reading and the page": the line of a draft for which the agent asked again stands in the page's own file of words and holds the spec's two sentences, letter for letter, in each of their forms: "Asked again for 1 answer that broke a rule." for one answer and "Asked again for 2 answers that broke a rule." for several, then "None then passed the checks.", "1 then passed the checks." or "2 then passed the checks.", with one space between the two;
// fails_when=a sentence differs from the spec's by a letter, one answer reads "answers" or several "answer", none that passed reads as a number, a count is not the one handed in, the two are swapped, or the sentences are joined by anything but one space;
// no_claim=the words alone, for every pair of counts a draft's row can hold, written out here from the spec; that the page draws the line only where an answer was asked again, and where the spec puts it, is `EmailPaneRepair.test.tsx`'s.
test("the line of an answer that was asked again is the spec's, in each of its forms", () => {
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
    expect(askedAgainWords(asked, passed), `${asked}, ${passed}`).toBe(words);
  }
  // Each of the nine is a line of its own.
  expect(new Set(forms.map(([, , words]) => words)).size).toBe(9);
});

// protects=M4-2-2, "The page", item 3, and "What becomes of a reply": the table of the ten rules a part of a reply can break stands in the page's file of words and holds a sentence for each of the ten the server's own list writes, in its order, and for no other; and the ten things a draft comes to have a sentence each, by the server's own list; every sentence is words of its own, begins with a capital letter, ends in a full stop and holds no stored name;
// fails_when=a rule or a disposition the server writes has no words, the table holds one the server does not, the order of either differs from the server's, two share a sentence, or a sentence prints a stored name such as `stray_digit`;
// no_claim=the lists are read in `server/correspondence/models.py` as text; the words are the builder's and are held to no spec's. That the schema's two lists are the server's is the server's test.
test("the ten rules and the ten dispositions each have words of their own, by the server's own lists", () => {
  const rules = serversList("UNUSABLE_PART_RULES");
  expect(rules).toHaveLength(10);
  expect(Object.keys(UNUSABLE_RULE)).toEqual(rules);
  expect(rules).toEqual([
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
  ]);
  const dispositions = serversList("DRAFT_DISPOSITIONS");
  expect(dispositions).toHaveLength(10);
  expect(Object.keys(DISPOSITION)).toEqual(dispositions);
  expect(dispositions).toEqual([
    "drafted",
    "nothing_to_cite",
    "nothing_usable",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "tag_in_text",
    "blocked",
  ]);
  for (const table of [UNUSABLE_RULE, DISPOSITION]) {
    const sentences = Object.values(table);
    expect(new Set(sentences).size).toBe(10);
    for (const [stored, sentence] of Object.entries(table)) {
      expect(sentence, stored).toMatch(/^[A-Z].*\.$/);
      expect(sentence, stored).not.toContain("_");
      expect(sentence, stored).toBe(sentence.trim());
    }
  }
  // The words of each rule, written out: they stand in the progress file.
  expect(UNUSABLE_RULE).toEqual({
    unusable_text:
      "Its point or its answer was empty, too long or not plain text.",
    no_source: "It named no section and no figure to rest on.",
    malformed_source: "One of its sources was incomplete or was named twice.",
    unknown_source:
      "It cited a section or a figure that the agent was not sent.",
    unpaired_quotation: "A quotation in it was opened and not closed.",
    false_quotation:
      "It quoted words that are not whole sentences of a section it cited.",
    unquoted_section: "It cited a section and quoted nothing from it.",
    figure_not_stated:
      "It cited a figure of the account and did not state it under its own name.",
    uncited_figure: "It stated a figure of the account that it did not cite.",
    stray_digit:
      "It held a number that is neither quoted from a section nor a figure of the account.",
  });
  expect(DISPOSITION).toEqual({
    drafted: "A reply was drafted.",
    nothing_to_cite: "The reply held no answer.",
    nothing_usable: "No answer of the reply could be used.",
    invalid_answer: "The reply held more than a draft may.",
    refused: "The model declined to answer.",
    truncated: "The reply was cut short.",
    unparsed: "The reply could not be read.",
    too_large: "The request was too large to send.",
    tag_in_text: "The email holds a line that is never sent.",
    blocked: "The proposal was not taken.",
  });
});

// protects=M4-2-2 criterion 16, "The page": a refusal on a draft reads in the draft's own words for `figure_changed` and for `proposal_not_pending`, each under a 409 alone, and in the words every form of the page has for everything else: the table's for its codes, a role that may not act, and a call that was not saved;
// fails_when=`figure_changed` on a draft reads in the first piece's words, `proposal_not_pending` reads as a failure to save, either reads in the draft's words under another status than 409, a role's 403 is worded as one of the two, or another code of the table changes its words on a draft;
// no_claim=the function alone; that the forms ask it where a draft is held, and the first piece's function where none is, is the page tests'.
test("a refusal on a draft has its own words for a figure that changed and for a draft decided first, and the page's for the rest", () => {
  const of = (status: number, code: string | undefined, detail?: string) =>
    draftRefusalWords({ status, code, detail });
  expect(of(409, "figure_changed")).toBe(DRAFT_FIGURE_CHANGED);
  expect(of(409, "proposal_not_pending")).toBe(ALREADY_DECIDED);
  // The first piece's function has other words for the first, and none
  // for the second.
  expect(
    refusalWords({ status: 409, code: "figure_changed", detail: undefined }),
  ).toBe(
    "A figure of the account has changed since it was added. Remove it and add it again.",
  );
  expect(
    refusalWords({
      status: 409,
      code: "proposal_not_pending",
      detail: undefined,
    }),
  ).toBe(NOT_SAVED);
  // Under another status neither is the draft's.
  for (const status of [400, 404, 422, 500]) {
    expect(of(status, "figure_changed"), String(status)).toBe(NOT_SAVED);
    expect(of(status, "proposal_not_pending"), String(status)).toBe(NOT_SAVED);
  }
  expect(of(403, "figure_changed")).toBe("Your role cannot do this.");
  expect(of(403, "proposal_not_pending")).toBe("Your role cannot do this.");
  // Everything else is the page's.
  for (const [code, detail] of [
    ["already_finished", undefined],
    ["another_letter", undefined],
    ["replaced_source", "part 2, source 1"],
    ["unknown_source", "part 1, source 3"],
    ["letter_too_long", undefined],
    ["no_books", undefined],
    ["some_new_code", undefined],
    [undefined, undefined],
  ] as const) {
    expect(of(409, code, detail), String(code)).toBe(
      refusalWords({ status: 409, code, detail }),
    );
  }
});
