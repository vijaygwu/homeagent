// The rule sheet's words and what it makes of its reading
// (docs/specs/m5-1-association-onboarding.md, "The rules").
import { expect, test } from "vitest";
import type { RuleName, RuleValue } from "../../api/onboarding";
import { sameValue, sentencesOf } from "./reading";
import { FIRST_FINE, OTHER_FINE, row, value } from "./support";
import {
  choiceWords,
  disagreeWords,
  groupWords,
  labelOf,
  refusalWords,
  valueWords,
} from "./words";

// protects=M5-1, "The rules": a value reads by its rule, an amount of nothing as no fee and no interest and not as no rule, one of a thing in the singular, and a person's own words as they were typed;
// fails_when="no interest" reads as no rule, a unit is missing or plural for one, or a person's text is changed;
// no_claim=which kinds a rule may have is the server's.
test("a value reads by its rule", () => {
  const table: [RuleName, RuleValue, string][] = [
    ["assessment_frequency", value("choice", "annual"), "Once a year"],
    ["late_fee", value("cents", 0), "No late fee"],
    ["late_fee", value("cents", 2500), "$25.00"],
    ["late_fee", value("percent", 5), "5 percent"],
    ["late_fee_grace_days", value("days", 1), "1 day"],
    ["overdue_interest_percent", value("percent", 0), "No interest"],
    ["annual_meeting_month", value("month", 3), "March"],
    ["board_size", value("count", 5), "5 directors"],
    ["board_term_years", value("years", 2), "2 years"],
    ["pet_limit", value("count", 1), "1 pet"],
    ["pet_weight_limit_lbs", value("pounds", 40), "40 pounds"],
    ["pet_weight_limit_lbs", value("no_rule"), "No rule is set"],
    ["minimum_lease_months", value("months", 12), "12 months"],
    ["short_term_rentals", value("choice", "prohibited"), "Prohibited"],
    ["fine_first_cents", value("cents", 0), "$0.00"],
    ["maintenance_roofs", value("choice", "owner"), "The owner"],
    [
      "late_fee",
      value("text", "the greater of the two"),
      "the greater of the two",
    ],
  ];
  for (const [rule, given, words] of table) {
    expect(valueWords(rule, given), rule).toBe(words);
  }
  expect(choiceWords("shared")).toBe("The association and the owner");
  expect(groupWords("toString")).toBe("toString");
  expect(labelOf("toString")).toBeNull();
});

// protects=M5-1, "What code checks": two answers stand in one line that names both sections and marks neither;
// fails_when=a section is not named, or the line says which is right;
// no_claim=the two are written by the test.
test("two answers read in one line", () => {
  expect(
    disagreeWords("fine_first_cents", [
      { value: value("cents", 5000), sources: [FIRST_FINE] },
      { value: value("cents", 2500), sources: [OTHER_FINE] },
    ]),
  ).toBe("Rules 8 says a first fine of $50.00. Declaration 9.1 says $25.00.");
  expect(
    disagreeWords("maintenance_roofs", [
      { value: value("choice", "owner"), sources: [FIRST_FINE] },
      { value: value("choice", "association"), sources: [OTHER_FINE] },
    ]),
  ).toBe(
    "Rules 8 says the owner looks after roofs. Declaration 9.1 says the association.",
  );
});

// protects=M5-1, "The rule sheet": a sentence offered to rest a value on is offered once and is one in force, and two values are the same only where every part is;
// fails_when=a replaced sentence can be chosen, or no rule equals nothing;
// no_claim=the server checks the sentence again.
test("the sentences offered are in force and each stands once", () => {
  const given = row("fine_first_cents", {
    answers: [{ value: value("cents", 5000), sources: [FIRST_FINE] }],
    open: [FIRST_FINE, { ...OTHER_FINE, replaced: true }],
  });
  expect(sentencesOf(given)).toEqual([FIRST_FINE]);
  expect(sameValue(value("no_rule"), value("cents", 0))).toBe(false);
  expect(sameValue(value("cents", 5), value("cents", 5))).toBe(true);
});

// protects=a refusal is always in words: one this page does not know, and one whose detail names no rule, among them;
// fails_when=a code or a key is printed;
// no_claim=the codes the page knows are RuleSheet.test.tsx's.
test("a refusal of any kind is in words", () => {
  for (const refused of [
    { status: 403, code: "forbidden" },
    { status: 409, code: "something_new" },
    { status: 409, code: "wrong_kind", detail: "wrong_kind: another_rule" },
    { status: 422, code: undefined },
  ]) {
    expect(
      refusalWords(refused as Parameters<typeof refusalWords>[0]),
    ).not.toMatch(/_|undefined/);
  }
});
