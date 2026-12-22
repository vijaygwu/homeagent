// What is sent of what was typed (docs/specs/f1-reserve-fund-planner.md,
// "The form", criteria 28 and 33).
import { expect, test } from "vitest";
import { example, FILLED_IN, wholeYearsFrom } from "./support";
import {
  bodyOf,
  bpsOf,
  centsOrNothing,
  emptyForm,
  FIELD,
  fieldOf,
  lastYears,
  lengthProblem,
  questionPlace,
  sectionValue,
  type Typed,
  thingField,
  typedFrom,
  wholeYears,
  withChosen,
} from "./typed";

function filled(): Typed {
  const form = emptyForm();
  const [thing] = form.things;
  if (thing === undefined) {
    throw new Error("the form has no thing");
  }
  Object.assign(thing, {
    name: " Roofing ",
    cost: "67,354.40",
    costYear: "2023",
    dueYear: "2029",
  });
  return {
    ...form,
    lastYear: "2035",
    contribution: "$14,436",
    contributionChange: "0",
    interest: "1.5",
    costChange: "6",
  };
}

function problemsOf(form: Typed): string[] {
  return (bodyOf(form, "2025-12").problems ?? []).map(({ field }) => field);
}

// protects=criterion 28: a percent is read from its text, digit by digit;
// fails_when="2.25" is not 225, a third decimal is rounded, a sign or an exponent is taken, or more than 20 is;
// no_claim=the server's own bound is its test's.
test("a percent becomes hundredths from its text", () => {
  for (const [text, bps] of [
    ["2.25", 225],
    ["0.07", 7],
    ["1.1", 110],
    [" 6 ", 600],
    ["0", 0],
    ["20", 2_000],
    ["20.00", 2_000],
    ["20.01", null],
    ["2.255", null],
    ["-1", null],
    ["1e1", null],
    ["2.", null],
    [".5", null],
    ["2%", null],
    ["", null],
  ] as const) {
    expect(bpsOf(text), text).toBe(bps);
  }
  expect(
    ["0", "0.00", "$0", "1,250.00", "-1", "abc", ""].map(centsOrNothing),
  ).toEqual([0, 0, 0, 125_000, null, null, null]);
});

// protects=criteria 28 and 33: the form opens with every box empty and nothing chosen, and is not sent until each figure is typed;
// fails_when=a box opens with a figure, an option is on, a choice is made, or a rate left empty is sent as 0;
// no_claim=that the page draws this form is its own test's.
test("the form opens empty, and an empty rate is not sent", () => {
  const form = emptyForm();
  const [thing] = form.things;
  expect(form.things).toHaveLength(1);
  expect(
    [
      form.lastYear,
      form.contribution,
      form.contributionChange,
      form.interest,
      form.costChange,
      form.floor,
      form.raise.how,
      form.special.how,
      form.wait.added,
      thing?.cost,
      thing?.costYear,
      thing?.saysYear,
    ].join(""),
  ).toBe("");
  expect([form.raise.on, form.special.on, form.wait.on]).toEqual([
    false,
    false,
    false,
  ]);
  for (const [rate, field] of [
    ["contributionChange", "plan-contribution-change"],
    ["interest", "plan-interest"],
    ["costChange", "plan-cost-change"],
  ] as const) {
    expect(problemsOf({ ...filled(), [rate]: "" })).toEqual([field]);
  }
});

// protects=what is sent is what was typed, with every field named and what is left out as null;
// fails_when=a figure is changed, a field is missing, or a text keeps the space around it;
// no_claim=the server takes it: its schema is held by the types, and its rules by its tests.
test("a filled form is sent as it was typed", () => {
  expect(bodyOf(filled(), "2025-12")).toEqual({
    body: FILLED_IN,
    problems: null,
  });
});

// protects=criterion 33: a cost with a source is not sent until one of the two is chosen, and a cost with none says nothing of it;
// fails_when=the form is sent with neither chosen, a choice is made for the person, or it is sent without a source;
// no_claim=the server's own refusal is its test's.
test("a source asks which year's dollars, and only a source does", () => {
  const form = filled();
  const [thing] = form.things;
  if (thing === undefined) {
    throw new Error("the form has no thing");
  }
  thing.source = sectionValue("the-study", "4.5");
  expect(problemsOf(form)).toEqual([thingField(0, "says")]);
  for (const [chosen, sent] of [
    ["yes", true],
    ["no", false],
  ] as const) {
    thing.saysYear = chosen;
    expect(bodyOf(form, "2025-12").body?.components[0]).toMatchObject({
      document_id: "the-study",
      section_number: "4.5",
      source_gives_cost_year: sent,
    });
  }
  thing.source = "";
  expect(
    bodyOf(form, "2025-12").body?.components[0]?.source_gives_cost_year,
  ).toBeNull();
});

// protects=an option asks for its year and for how much, and for nothing while it is off;
// fails_when=an option is sent without either, or one that is off keeps the form from being sent;
// no_claim=nothing.
test("an option that is on asks for its year and how much", () => {
  const form = filled();
  form.raise.on = true;
  form.special.on = true;
  form.wait.on = true;
  expect(problemsOf(form)).toEqual([
    "plan-raise-from",
    "plan-raise-how",
    "plan-special-year",
    "plan-special-how",
    "plan-wait-until",
    "plan-wait-added",
  ]);
  form.raise = { on: true, from: "2027", how: "least", amount: "9" };
  form.special = {
    on: true,
    year: "2029",
    how: "amount",
    amount: "10,000",
    section: "",
  };
  form.wait = { on: true, until: "2032", added: "0" };
  expect(bodyOf(form, "2025-12").body).toMatchObject({
    raise_dues: { from_year: 2027, yearly_cents: null },
    special_assessment: { year: 2029, amount_cents: 1_000_000 },
    wait: { until_year: 2032, added_cents: 0 },
  });
});

// protects=two things with one name, a name of white space and a number of years out of bounds are said before anything is sent;
// fails_when=one of them is sent;
// no_claim=nothing.
test("a thing needs a name of its own and whole years", () => {
  const form = filled();
  const [thing] = form.things;
  if (thing === undefined) {
    throw new Error("the form has no thing");
  }
  form.things = [
    thing,
    { ...thing, key: 1, name: "ROOFING", again: "51", costYear: "23" },
    { ...thing, key: 2, name: " \u0000 " },
  ];
  expect(problemsOf(form)).toEqual([
    thingField(1, "name"),
    thingField(1, "costYear"),
    thingField(1, "again"),
    thingField(2, "name"),
  ]);
});

// protects=a new plan made from a saved one begins with exactly what that one was made from;
// fails_when=one input is lost or changed on its way through the form's texts;
// no_claim=the month is the latest closed one, which the page gives.
test("a saved plan's inputs come back whole through the form", () => {
  const { inputs, start } = example().plan;
  expect(bodyOf(typedFrom(inputs), start.period).body).toEqual({
    period: start.period,
    ...inputs,
  });
});

// protects=a refusal finds the field it is about;
// fails_when=a code or a place leads to another field, or one with no field of its own leads anywhere;
// no_claim=nothing.
test("a refusal is about a field", () => {
  expect([
    fieldOf("component_before_start", "components.2"),
    fieldOf("cost_year_out_of_range", "components.0"),
    fieldOf("replaced_source", "special_assessment"),
    fieldOf("option_year_out_of_range", "raise_dues"),
    fieldOf("wait_out_of_range", "wait"),
    fieldOf("contribution_below_billed", null),
    fieldOf("figure_too_large", null),
    fieldOf(null, null),
  ]).toEqual([
    "plan-thing-2-dueYear",
    "plan-thing-0-costYear",
    "plan-special-section",
    "plan-raise-from",
    "plan-wait-until",
    "plan-contribution",
    null,
    null,
  ]);
});

// protects=the choices of years: a plan shows 5 to 30, and an option begins in a whole year that is shown;
// fails_when=a shorter or longer plan is offered, or the rest of a year or a year not shown is offered for an option;
// no_claim=nothing.
test("the years offered are those a plan can take", () => {
  const years = [
    { year: 2025, first_month: "2025-03", last_month: "2025-12", months: 10 },
    ...wholeYearsFrom(2026, 29),
  ];
  const offered = lastYears(years).map(({ year }) => year);
  expect([offered[0], offered.at(-1), offered.length]).toEqual([
    2029, 2054, 26,
  ]);
  expect(wholeYears(years, "2028").map(({ year }) => year)).toEqual([
    2026, 2027, 2028,
  ]);
});

// protects=a section a saved plan named stays in the choice after an amendment replaced it, with its mark;
// fails_when=it is dropped, so that the choice would show another or none, or one that is offered is there twice;
// no_claim=nothing.
test("a section that was chosen stays among the choices", () => {
  const [first, second] = example().sources;
  if (first === undefined || second === undefined) {
    throw new Error("the example has no sources");
  }
  const value = sectionValue(second.document_id, second.section_number);
  expect(withChosen([first], [second], value)).toEqual([first, second]);
  expect(withChosen([first, second], [second], value)).toHaveLength(2);
  expect(withChosen([first], [second], "")).toEqual([first]);
});

// protects=the question names a thing that is there: with its row taken away the form is not sent, and what is wrong is said of the question; and a name is held to the server's length by its characters;
// fails_when=the question moves to another thing by itself, or a name is cut, counted by its halves or sent too long;
// no_claim=nothing.
test("a question about no thing and a name that is too long are not sent", () => {
  const typed = emptyForm();
  expect(questionPlace(typed)).toBe(0);
  const gone = { ...typed, question: null };
  expect(questionPlace(gone)).toBeNull();
  expect(bodyOf(gone, "2025-12").problems).toContainEqual({
    field: FIELD.question,
    text: "Choose the thing the question is about.",
  });
  expect(lengthProblem("R".repeat(80), 80)).toBeNull();
  expect(lengthProblem(` ${"\u{1F3E0}".repeat(80)} `, 80)).toBeNull();
  const long = "Use at most 80 characters. This has 81.";
  expect(lengthProblem("R".repeat(81), 80)).toBe(long);
  const [thing] = typed.things;
  const named = {
    ...typed,
    things: thing ? [{ ...thing, name: "R".repeat(81) }] : [],
  };
  expect(bodyOf(named, "2025-12").problems).toContainEqual({
    field: thingField(0, "name"),
    text: long,
  });
});
