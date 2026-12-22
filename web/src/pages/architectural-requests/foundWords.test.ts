// The words of the card "Found in the documents"
// (docs/specs/m4-8-architectural-request-agent.md, "The card"), held to the
// spec's tables as written out here.
import { expect, test } from "vitest";
import cardSource from "./FoundInDocuments.tsx?raw";
import {
  askedWords,
  askText,
  byHandWords,
  limitWords,
  NO_LIMIT,
  NO_SILENCE,
  proposalRefusal,
  proposedWords,
  readFrom,
  SILENCE,
  UPKEEP,
} from "./foundWords";
import wordsSource from "./foundWords.ts?raw";
import { proposal } from "./support";

// protects=M4-8 criterion 13 and rule 1: no word of the card's file says what to decide, its comments among them;
// fails_when=the file comes to hold one of the five words;
// no_claim=the file is read as text: a view put in other words is for a reader to see.
test("the card's words give no view of the request", () => {
  const view = /should|recommend|suggest|approve it|deny it/i;
  expect(wordsSource).not.toMatch(view);
  expect(cardSource).not.toMatch(view);
  expect(view.test("You should approve it.")).toBe(true);
});

// protects=M4-8 criterion 11: each sentence of the four parts is the spec's, letter for letter, in the singular and the plural;
// fails_when=a sentence differs by a letter, one day reads in the plural, or a list is joined otherwise;
// no_claim=which sentence stands is the card's own test.
test("the sentences of the four parts", () => {
  expect(readFrom("Abbott Townhomes")).toBe(
    "Read by software from Abbott Townhomes's documents. It does not say whether to approve.",
  );
  expect([60, 1, null].map(limitWords)).toEqual([
    "The association has 60 days to decide.",
    "The association has 1 day to decide.",
    "The documents set a time to decide, and no day was worked out from it. Read the sentence and record the day.",
  ]);
  expect(`${NO_LIMIT.says} ${NO_LIMIT.look}`).toBe(
    "No time limit was found. Look for it in the documents.",
  );
  expect([...Object.values(SILENCE), NO_SILENCE]).toEqual([
    "If nobody answers in time, the request counts as approved.",
    "If nobody answers in time, the request counts as denied.",
    "The documents say what happens when nobody answers. Read the sentence.",
    "Nothing was found on what happens when nobody answers.",
  ]);
  expect(Object.values(UPKEEP)).toEqual([
    "The association looks after this part of the home.",
    "The owner looks after this part of the home.",
    "The association and the owner share looking after this part of the home.",
  ]);
});

// protects=M4-8 criteria 7 and 11, and decision 3: the proposed day names the day, the number of days and the day it was counted from, across a year's end and a leap day;
// fails_when=the count is not that between the two days, a day stands as stored, or one day reads in the plural;
// no_claim=that the day is the right one is the server's test.
test("the proposed day says what it was counted from", () => {
  expect(
    proposedWords(proposal({ day: "2027-02-19", counted_from: "2026-12-21" })),
  ).toBe(
    "Decide by Feb 19, 2027. That is 60 days from Dec 21, 2026, the earliest day it can have been sent. If the request became complete later, record a later day.",
  );
  expect(
    proposedWords(proposal({ day: "2028-03-01", counted_from: "2028-02-28" })),
  ).toContain("That is 2 days from Feb 28, 2028,");
  expect(
    proposedWords(proposal({ day: "2026-12-05", counted_from: "2026-12-04" })),
  ).toContain("That is 1 day from Dec 4, 2026,");
});

// protects=M4-8 criteria 6, 7 and 14: what the rules ask for reads by whether the request was read and what it does not name; plans, drawings and samples are to be looked for and never called missing; and the text "Ask for these" fills in names the missing things alone;
// fails_when=a request that was not read has something called missing, a named thing is asked for, a file is called missing, or a sentence differs from the spec's by a letter;
// no_claim=what is missing is the server's to say.
test("what the rules ask for, and the text that asks for it", () => {
  const both = ["colors", "materials"] as const;
  expect(askedWords(both, both, true)).toBe(
    "The rules ask for the colors and the materials. The request does not name them.",
  );
  expect(askedWords(both, ["materials"], true)).toBe(
    "The rules ask for the colors and the materials. The request does not name the materials.",
  );
  expect(askedWords(["colors"], ["colors"], true)).toBe(
    "The rules ask for the colors. The request does not name them.",
  );
  expect(askedWords(both, [], true)).toBe(
    "The rules ask for the colors and the materials. The request names what applies to it.",
  );
  expect(askedWords(both, [], false)).toBe(
    "The rules ask for the colors and the materials. The request was not read for them.",
  );
  expect(byHandWords(["plans"], true)).toBe(
    "They also ask for plans. Check whether the company has them.",
  );
  expect(byHandWords(["drawings", "samples"], false)).toBe(
    "The rules ask for drawings and samples. Check whether the company has them.",
  );
  expect(byHandWords(["plans", "drawings", "samples"], false)).toContain(
    "ask for plans, drawings and samples.",
  );
  expect(askText(both, [], "Alder Management")).toBe(
    "Please send your request again and name the colors and the materials you want to use. The association's rules ask for them.",
  );
  expect(
    askText(["materials"], ["drawings", "samples"], "Alder Management"),
  ).toBe(
    "Please send your request again and name the materials you want to use. The association's rules ask for them. They also ask for drawings and samples. If you have not given these to Alder Management, please do.",
  );
});

// protects=M4-8, "No proposal is left behind": the two refusals that are of the proposed day itself have words of their own, and every other is left to the page's;
// fails_when=a code reads otherwise, or a code with another status is taken for one of the two;
// no_claim=when the server refuses is its own test.
test("the refusals of a proposed day", () => {
  expect(
    [
      { status: 409, code: "day_recorded_meanwhile" },
      { status: 409, code: "proposal_not_pending" },
      { status: 409, code: "already_decided" },
      { status: 500, code: "day_recorded_meanwhile" },
    ].map((refused) => proposalRefusal({ ...refused, detail: undefined })),
  ).toEqual([
    "Somebody recorded a day in the meantime. That day stands.",
    "Somebody has already dealt with this proposed day.",
    null,
    null,
  ]);
});
