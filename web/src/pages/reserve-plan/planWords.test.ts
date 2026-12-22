// Every sentence of the Reserve plan page for its case
// (docs/specs/f1-reserve-fund-planner.md, "What a year says" and "The
// answer", criterion 27).
import { expect, test } from "vitest";
import * as words from "./planWords";
import { example, examplePlan } from "./support";
import type { Answer, Plan } from "./types";

/** The whole answer as one text. */
function said(plan: Plan, answer: Answer | null): string {
  if (answer === null) {
    throw new Error("there is no answer");
  }
  const { first, then } = words.answerWords(plan, answer);
  return [first, ...then].join(" ");
}

/** An answer for the example's roof with what a case changes of it. */
function answer(given: Partial<Answer> = {}): Answer {
  return {
    component: 0,
    year: 2029,
    state: "covered",
    opening_cents: 1_000_000,
    work_cents: 200_000,
    closing_cents: 900_000,
    dues_cents: 100_000,
    interest_cents: 0,
    special_cents: 0,
    below_floor_cents: null,
    earlier_below_zero: null,
    earlier_below_floor: null,
    later_below_zero: null,
    later_below_floor: null,
    also: [],
    ...given,
  };
}

const FLAT =
  "The fund opens 2029 with $10,000.00, the work of that year comes to $2,000.00, and the year ends with $9,000.00.";

// protects=the founder's first page: the question and the answer of the worked example read as the spec writes them, word for word;
// fails_when=a sentence of it is reworded, left out or put in another order, or an amount is written another way;
// no_claim=the figures are the example's file: that they are right is the server's tests'.
test("the example's question and answer are the spec's first page", () => {
  const plan = examplePlan();
  const as = plan.as_it_is.answer;
  expect(as && words.questionLine(plan, as)).toBe(
    "Can the fund pay for Roofing in 2029?",
  );
  expect(said(plan, as)).toBe(
    "On these assumptions, only with money that comes in during that year. That year brings in $14,436.00 of dues and $1,884.75 of interest. The fund opens 2029 with $125,650.00, the work of that year comes to $132,518.90, and the year ends with $9,451.85. The work of 2029 also holds Paving. In 2030 the fund then ends the year $4,503.56 below zero.",
  );
});

// protects=criterion 27: each of the five states of an answer has its own first line, and what stands after it stands only where it applies;
// fails_when=a state has another state's line, the not covered year says twice how it ends, or an earlier shortfall is left unsaid;
// no_claim=answers made for the test, which no server need send.
test.each<[string, Partial<Answer>, string]>([
  [
    "covered",
    {},
    `On these assumptions, yes, from what the fund holds when 2029 opens. ${FLAT}`,
  ],
  [
    "not covered",
    { state: "not_covered", closing_cents: -123_456 },
    "On these assumptions, no. The year ends $1,234.56 below zero. The fund opens 2029 with $10,000.00, and the work of that year comes to $2,000.00.",
  ],
  [
    "not covered before",
    {
      state: "not_covered_before",
      earlier_below_zero: { year: 2027, cents: -450_356 },
      earlier_below_floor: { year: 2027, cents: -450_356 },
    },
    `Not on these assumptions: in 2027, before that, the fund already ends $4,503.56 below zero. ${FLAT}`,
  ],
  [
    "not covered before, and the year ends below zero too",
    {
      state: "not_covered_before",
      opening_cents: -100,
      closing_cents: -200,
      earlier_below_zero: { year: 2027, cents: -100 },
    },
    "Not on these assumptions: in 2027, before that, the fund already ends $1.00 below zero. The fund opens 2029 $1.00 below zero, the work of that year comes to $2,000.00, and the year ends $2.00 below zero.",
  ],
  [
    "with dues",
    { state: "covered_with_dues" },
    `On these assumptions, only with money that comes in during that year. That year brings in $1,000.00 of dues. ${FLAT}`,
  ],
  [
    "with a special assessment",
    { state: "covered_with_special", special_cents: 300, interest_cents: 200 },
    `On these assumptions, only with money that comes in during that year. That year brings in $1,000.00 of dues, $2.00 of interest and $3.00 from the special assessment. ${FLAT}`,
  ],
])("the answer: %s", (_, given, expected) => {
  expect(said(examplePlan(), answer(given))).toBe(expected);
});

// protects=criterion 11: the money of the year names each of the dues, the interest and the special assessment that is above 0 and no other;
// fails_when=one that is 0 is named, one above 0 is not, or two are joined by a comma;
// no_claim=which of them the server counts is its tests'.
test.each<[number, number, number, string]>([
  [1, 0, 0, "$0.01 of dues"],
  [0, 1, 0, "$0.01 of interest"],
  [0, 0, 1, "$0.01 from the special assessment"],
  [1, 1, 0, "$0.01 of dues and $0.01 of interest"],
  [1, 0, 1, "$0.01 of dues and $0.01 from the special assessment"],
  [0, 1, 1, "$0.01 of interest and $0.01 from the special assessment"],
  [
    1,
    1,
    1,
    "$0.01 of dues, $0.01 of interest and $0.01 from the special assessment",
  ],
])("the money of a year: %i, %i, %i", (dues, interest, special, expected) => {
  const text = said(
    examplePlan(),
    answer({
      state: "covered_with_dues",
      dues_cents: dues,
      interest_cents: interest,
      special_cents: special,
    }),
  );
  expect(text).toContain(`That year brings in ${expected}. The fund opens`);
});

// protects=what the answer says of a floor: an earlier year, the year itself and a later year below it, each only where none of its kind is below zero;
// fails_when=the floor is named where none is set, or a year below zero is said to be below the floor as well;
// no_claim=answers made for the test.
test("the answer names the floor only where one is set and a year is below it", () => {
  const plan = examplePlan();
  const below = answer({
    below_floor_cents: 100_000,
    earlier_below_floor: { year: 2028, cents: 400_000 },
    later_below_floor: { year: 2031, cents: 400_000 },
  });
  expect(said(plan, below)).toBe(
    `On these assumptions, yes, from what the fund holds when 2029 opens. ${FLAT} In 2028, before that, the fund already ends the year below the floor. 2029 ends $1,000.00 below the floor of $5,000.00. In 2031 the fund then falls below the floor.`,
  );
  const zero = said(plan, {
    ...below,
    later_below_zero: { year: 2032, cents: -100 },
  });
  expect(zero).toContain(
    "In 2032 the fund then ends the year $1.00 below zero.",
  );
  expect(zero).not.toContain("falls below the floor");
  const without = examplePlan((one) => {
    one.inputs.floor_cents = null;
  });
  expect(said(without, answer())).not.toContain("floor");
  expect(words.leastLine(without)).toBe(
    "The least that keeps every year at or above zero, worked out and not advised.",
  );
  expect(words.leastLine(plan)).toBe(
    "The least that keeps every year at or above $5,000.00, worked out and not advised.",
  );
  expect(words.nothingMore(without)).toBe(
    "Nothing more is needed to stay at or above zero.",
  );
  expect(words.nothingMore(plan)).toBe(
    "Nothing more is needed to stay at or above the floor.",
  );
});

// protects=why no amount was found: the two reasons, for a raise and for a special assessment, with a floor and with none;
// fails_when=one is worded for the other or the floor is named where none is set;
// no_claim=when each is given is the server's.
test("why no amount was found is said for each option and each reason", () => {
  const plan = examplePlan();
  const without = examplePlan((one) => {
    one.inputs.floor_cents = null;
  });
  expect(words.noneWords(plan, "raise_dues", "too_late")).toBe(
    "No raise from 2027 does it: the fund is below the floor before that.",
  );
  expect(words.noneWords(without, "special_assessment", "too_late")).toBe(
    "No special assessment in 2029 does it: the fund is below zero before that.",
  );
  expect(words.noneWords(plan, "raise_dues", "out_of_reach")).toBe(
    "No amount up to $10,000,000,000.00 does it.",
  );
});

// protects=the rest of a year and a year that does not begin in January are named for what they are, in a table and in a sentence;
// fails_when=the rest of a year is called by its number alone, or a fiscal year from July by one calendar year;
// no_claim=how the months are found is the server's.
test("a part of a year and a year from July have their names", () => {
  const rest = {
    year: 2025,
    first_month: "2025-03",
    last_month: "2025-12",
    months: 10,
  };
  const july = {
    year: 2025,
    first_month: "2025-07",
    last_month: "2026-06",
    months: 12,
  };
  const restOfJuly = { ...july, first_month: "2026-03", months: 4 };
  expect(words.rowName(rest)).toBe("Rest of 2025");
  expect(words.rowName(july)).toBe("July 2025 to June 2026");
  expect(words.rowName(restOfJuly)).toBe("Rest of July 2025 to June 2026");
  expect([rest, july, restOfJuly].map(words.yearMark)).toEqual([
    "2025",
    "2025/26",
    "2025/26",
  ]);
  const plan = examplePlan((one) => {
    const [first] = one.as_it_is.years;
    if (first) {
      Object.assign(first, rest);
    }
  });
  expect(words.yearSaid(plan, 2025)).toBe("the rest of 2025");
  expect(words.yearName(plan, 2025)).toBe("Rest of 2025");
  expect(words.budgetLine(rest, 100)).toBe("The 2025 budget gives $1.00.");
  expect(words.booksLine(example().plan.start)).toBe(
    "In 2025 the books show $14,016.00 billed for reserves, $1,224.97 of interest and $1,360.27 spent. The plan counts only the work listed below.",
  );
});

// protects=the start, the basis of a cost and the percents, as the spec writes them;
// fails_when=the three parts of the start are said another way, a basis says more than what was chosen, or a percent is written with a fraction's error;
// no_claim=the words alone.
test("the start, the basis of a cost and a percent", () => {
  const { plan } = example();
  expect(words.standsLine(plan.start)).toBe(
    "On December 31, 2025 the reserve fund held $78,120.70: $78,842.48 in cash, plus $0.00 the operating fund owes it, less $721.78 of unpaid bills.",
  );
  const [roof] = plan.inputs.components;
  if (roof === undefined) {
    throw new Error("the example has no roof");
  }
  const basis = (says: boolean | null, kind: string | null) =>
    words.basisWords({ ...roof, source_gives_cost_year: says }, kind);
  expect(basis(true, "reserve_study")).toBe(
    "In dollars of 2023; the study says so.",
  );
  expect(basis(false, "reserve_study")).toBe(
    "Taken as dollars of 2023; the study does not say.",
  );
  expect(basis(true, "bylaws")).toBe(
    "In dollars of 2023; the document says so.",
  );
  expect(basis(false, "bylaws")).toBe(
    "Taken as dollars of 2023; the document does not say.",
  );
  expect(basis(null, null)).toBe("Taken as dollars of 2023.");
  expect([0, 5, 150, 225, 600, 2_000].map(words.percentText)).toEqual([
    "0",
    "0.05",
    "1.5",
    "2.25",
    "6",
    "20",
  ]);
});

// protects=each refusal of the server is said in the words of the spec's table, and one of no rule is no sentence of its own;
// fails_when=a code has no words or another's, or names no thing or amount where the table does;
// no_claim=which code is given for which case is the server's tests'.
test("each refusal has the spec's words", () => {
  const facts = { name: "Roofing", billedCents: 1_401_600 };
  expect(
    [
      "no_period",
      "period_open",
      "year_out_of_range",
      "contribution_below_billed",
      "component_before_start",
      "cost_year_out_of_range",
      "question_out_of_range",
      "option_year_out_of_range",
      "wait_out_of_range",
      "unknown_source",
      "replaced_source",
      "figure_too_large",
    ].map((code) => words.refusalWords(code, facts)),
  ).toEqual([
    "The books hold no such month.",
    "That month is not closed. A plan starts from a closed month.",
    "Show at least 5 years and at most 30.",
    "More than that is billed for reserves this year already: $14,016.00.",
    "Roofing is due before the plan starts. Enter the year it will be done.",
    "Enter the year the cost of Roofing is in dollars of.",
    "Roofing is due after the last year shown.",
    "Choose a whole year of the plan.",
    "Choose a later year of the plan.",
    "That section is not in this association's documents.",
    "An amendment has replaced that section.",
    "A figure is too large.",
  ]);
  expect(words.refusalWords("another", facts)).toBeNull();
  expect(words.refusalWords(null, facts)).toBeNull();
});
