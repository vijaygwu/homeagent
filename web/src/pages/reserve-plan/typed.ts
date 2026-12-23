// What a person has typed into the form of a reserve plan, and what is sent
// of it (docs/specs/f1-reserve-fund-planner.md, "The form"). Everything
// typed is kept as the text it was typed as, so that nothing of it is lost
// when something is refused.
//
// An amount and a percent are read from their text, digit by digit, and
// never through a fraction. The boxes start empty: nothing here fills one,
// or suggests what to put in it.
import { centsOf } from "../../amounts";
import { figureCents } from "../../money";
import type { SectionChoice } from "./calls";
import { NEEDED, percentText, tooLong } from "./planWords";
import type { Component, Inputs, PlanYearRef, WorkOutBody } from "./types";

/** The most characters the server takes, and the most things. */
export const MAX_NAME = 100;
export const MAX_THING = 80;
export const MAX_THINGS = 40;

export type HowMuch = "" | "least" | "amount";

/** One thing to be replaced. `key` tells the rows apart and is not sent. */
export type TypedThing = {
  key: number;
  name: string;
  cost: string;
  costYear: string;
  dueYear: string;
  again: string;
  /** The section the cost is from, by `sectionValue`; empty for none. */
  source: string;
  saysYear: "" | "yes" | "no";
};

export type Typed = {
  lastYear: string;
  things: TypedThing[];
  contribution: string;
  contributionChange: string;
  interest: string;
  costChange: string;
  floor: string;
  /** The key of the thing the question is about, or null where that thing
   * was taken away and none is chosen in its place. */
  question: number | null;
  raise: { on: boolean; from: string; how: HowMuch; amount: string };
  special: {
    on: boolean;
    year: string;
    how: HowMuch;
    amount: string;
    section: string;
  };
  wait: { on: boolean; until: string; added: string };
};

export function emptyThing(key: number): TypedThing {
  return {
    key,
    name: "",
    cost: "",
    costYear: "",
    dueYear: "",
    again: "",
    source: "",
    saysYear: "",
  };
}

/** The form as it opens: every box empty and no option asked for. */
export function emptyForm(): Typed {
  return {
    lastYear: "",
    things: [emptyThing(0)],
    contribution: "",
    contributionChange: "",
    interest: "",
    costChange: "",
    floor: "",
    question: 0,
    raise: { on: false, from: "", how: "", amount: "" },
    special: { on: false, year: "", how: "", amount: "", section: "" },
    wait: { on: false, until: "", added: "" },
  };
}

/** A section as the value of a choice. No number holds a space. */
export function sectionValue(
  documentId: string | null,
  number: string | null,
): string {
  return documentId === null || number === null
    ? ""
    : `${documentId} ${number}`;
}

function sectionOf(value: string): {
  document_id: string | null;
  section_number: string | null;
} {
  const space = value.indexOf(" ");
  return space < 0
    ? { document_id: null, section_number: null }
    : {
        document_id: value.slice(0, space),
        section_number: value.slice(space + 1),
      };
}

/** The form with what a saved plan was made from. */
export function typedFrom(inputs: Inputs): Typed {
  const { raise_dues: raise, special_assessment: special, wait } = inputs;
  const how = (cents: number | null): HowMuch =>
    cents === null ? "least" : "amount";
  const amount = (cents: number | null) =>
    cents === null ? "" : figureCents(cents);
  return {
    lastYear: String(inputs.last_year),
    things: inputs.components.map((one, key) => ({
      key,
      name: one.name,
      cost: figureCents(one.cost_cents),
      costYear: String(one.cost_year),
      dueYear: String(one.due_year),
      again: one.every_years === null ? "" : String(one.every_years),
      source: sectionValue(one.document_id, one.section_number),
      saysYear:
        one.source_gives_cost_year === null
          ? ""
          : one.source_gives_cost_year
            ? "yes"
            : "no",
    })),
    contribution: figureCents(inputs.contribution_yearly_cents),
    contributionChange: percentText(inputs.contribution_change_bps),
    interest: percentText(inputs.interest_bps),
    costChange: percentText(inputs.cost_change_bps),
    floor: amount(inputs.floor_cents),
    question: inputs.question,
    raise:
      raise === null
        ? emptyForm().raise
        : {
            on: true,
            from: String(raise.from_year),
            how: how(raise.yearly_cents),
            amount: amount(raise.yearly_cents),
          },
    special:
      special === null
        ? emptyForm().special
        : {
            on: true,
            year: String(special.year),
            how: how(special.amount_cents),
            amount: amount(special.amount_cents),
            section: sectionValue(special.document_id, special.section_number),
          },
    wait:
      wait === null
        ? emptyForm().wait
        : {
            on: true,
            until: String(wait.until_year),
            added: figureCents(wait.added_cents),
          },
  };
}

// --- Reading a text ------------------------------------------------------------

const NOTHING = /^[$]?0+(?:[.]00)?$/;

/** An amount as typed, 0 among them, or null. `centsOf` reads the rest: an
 * amount of a bill is never nothing, and here it can be. */
export function centsOrNothing(text: string): number | null {
  return NOTHING.test(text.trim()) ? 0 : centsOf(text);
}

const PERCENT = /^([0-9]{1,2})(?:[.]([0-9]{1,2}))?$/;
const MOST_BPS = 2_000;

/** A percent as typed, in hundredths of a percent: "2.25" is 225 and "6" is
 * 600. Null for a text that is none, for more than two decimals and for
 * more than 20 percent. */
export function bpsOf(text: string): number | null {
  const found = PERCENT.exec(text.trim());
  if (found === null) {
    return null;
  }
  const bps = Number(`${found[1]}${(found[2] ?? "").padEnd(2, "0")}`);
  return bps <= MOST_BPS ? bps : null;
}

function yearOf(text: string): number | null {
  return /^[12][0-9]{3}$/.test(text.trim()) ? Number(text.trim()) : null;
}

/** A text as it is sent: without a character the server cannot record, and
 * without the white space around it. */
export function clean(text: string): string {
  return text.split("\u0000").join("").trim();
}

// --- What is sent ---------------------------------------------------------------

/** What is wrong with a field, by the field's id. */
export type Problem = { field: string; text: string };

/** The id of a field of a thing's row, by the row's place. */
export function thingField(
  place: number,
  field: "name" | "cost" | "costYear" | "dueYear" | "again" | "source" | "says",
): string {
  return `plan-thing-${place}-${field}`;
}

export const FIELD = {
  period: "plan-period",
  lastYear: "plan-last-year",
  contribution: "plan-contribution",
  contributionChange: "plan-contribution-change",
  interest: "plan-interest",
  costChange: "plan-cost-change",
  floor: "plan-floor",
  question: "plan-question",
  raiseFrom: "plan-raise-from",
  raiseHow: "plan-raise-how",
  raiseAmount: "plan-raise-amount",
  specialYear: "plan-special-year",
  specialHow: "plan-special-how",
  specialAmount: "plan-special-amount",
  specialSection: "plan-special-section",
  waitUntil: "plan-wait-until",
  waitAdded: "plan-wait-added",
} as const;

/** The place of the thing the question is about, or null where none is. */
export function questionPlace(typed: Typed): number | null {
  const place = typed.things.findIndex((thing) => thing.key === typed.question);
  return place < 0 ? null : place;
}

/** What is said beside a name that is longer than the server takes, or null.
 * It is said at once: nothing that was typed or pasted is cut. */
export function lengthProblem(text: string, most: number): string | null {
  const length = Array.from(clean(text)).length;
  return length > most ? tooLong(length, most) : null;
}

/**
 * What is sent of the form, or what is wrong with it, in the form's order.
 * `period` is the month the form starts from.
 */
export function bodyOf(
  typed: Typed,
  period: string,
): { body: WorkOutBody; problems: null } | { body: null; problems: Problem[] } {
  const problems: Problem[] = [];
  /** A value that was read, or 0 with a problem noted for its field: a form
   * with a problem is not sent. */
  const need = (value: number | null, field: string, text: string): number => {
    if (value === null) {
      problems.push({ field, text });
    }
    return value ?? 0;
  };

  const lastYear = need(yearOf(typed.lastYear), FIELD.lastYear, NEEDED.year);

  const taken = new Set<string>();
  const components = typed.things.map((thing, place): Component => {
    const name = clean(thing.name);
    const folded = name.toLowerCase();
    const long = lengthProblem(name, MAX_THING);
    if (name === "") {
      problems.push({ field: thingField(place, "name"), text: NEEDED.what });
    } else if (long !== null) {
      problems.push({ field: thingField(place, "name"), text: long });
    } else if (taken.has(folded)) {
      problems.push({ field: thingField(place, "name"), text: NEEDED.alike });
    }
    taken.add(folded);
    const cost = need(
      centsOf(thing.cost),
      thingField(place, "cost"),
      NEEDED.amountAboveZero,
    );
    const costYear = need(
      yearOf(thing.costYear),
      thingField(place, "costYear"),
      NEEDED.yearTyped,
    );
    const dueYear = need(
      yearOf(thing.dueYear),
      thingField(place, "dueYear"),
      NEEDED.yearTyped,
    );
    const again = thing.again.trim();
    const every = /^[0-9]{1,2}$/.test(again) ? Number(again) : 0;
    if (again !== "" && (every < 1 || every > 50)) {
      problems.push({ field: thingField(place, "again"), text: NEEDED.again });
    }
    if (thing.source !== "" && thing.saysYear === "") {
      problems.push({
        field: thingField(place, "says"),
        text: NEEDED.sourceYear,
      });
    }
    return {
      name,
      cost_cents: cost,
      cost_year: costYear,
      due_year: dueYear,
      every_years: again === "" ? null : every,
      ...sectionOf(thing.source),
      source_gives_cost_year:
        thing.source === "" ? null : thing.saysYear === "yes",
    };
  });

  const contribution = need(
    centsOrNothing(typed.contribution),
    FIELD.contribution,
    NEEDED.amount,
  );
  const contributionChange = need(
    bpsOf(typed.contributionChange),
    FIELD.contributionChange,
    NEEDED.percent,
  );
  const interest = need(bpsOf(typed.interest), FIELD.interest, NEEDED.percent);
  const costChange = need(
    bpsOf(typed.costChange),
    FIELD.costChange,
    NEEDED.percent,
  );
  const floor =
    typed.floor.trim() === ""
      ? null
      : need(centsOrNothing(typed.floor), FIELD.floor, NEEDED.amount);

  const question = need(questionPlace(typed), FIELD.question, NEEDED.question);

  /** The amount of an option: null for the least that does it. */
  const howMuch = (
    { how, amount }: { how: HowMuch; amount: string },
    howField: string,
    amountField: string,
  ): number | null => {
    if (how === "") {
      problems.push({ field: howField, text: NEEDED.howMuch });
    }
    return how === "amount"
      ? need(centsOrNothing(amount), amountField, NEEDED.amount)
      : null;
  };

  let raise: Inputs["raise_dues"] = null;
  if (typed.raise.on) {
    raise = {
      from_year: need(yearOf(typed.raise.from), FIELD.raiseFrom, NEEDED.year),
      yearly_cents: howMuch(typed.raise, FIELD.raiseHow, FIELD.raiseAmount),
    };
  }
  let special: Inputs["special_assessment"] = null;
  if (typed.special.on) {
    special = {
      year: need(yearOf(typed.special.year), FIELD.specialYear, NEEDED.year),
      amount_cents: howMuch(
        typed.special,
        FIELD.specialHow,
        FIELD.specialAmount,
      ),
      ...sectionOf(typed.special.section),
    };
  }
  let wait: Inputs["wait"] = null;
  if (typed.wait.on) {
    wait = {
      until_year: need(yearOf(typed.wait.until), FIELD.waitUntil, NEEDED.year),
      added_cents: need(
        centsOrNothing(typed.wait.added),
        FIELD.waitAdded,
        NEEDED.amount,
      ),
    };
  }

  if (problems.length > 0) {
    return { body: null, problems };
  }
  return {
    body: {
      period,
      last_year: lastYear,
      floor_cents: floor,
      contribution_yearly_cents: contribution,
      contribution_change_bps: contributionChange,
      interest_bps: interest,
      cost_change_bps: costChange,
      components,
      question,
      raise_dues: raise,
      special_assessment: special,
      wait,
    },
    problems: null,
  };
}

/** The place of a thing a refusal names, or null: "components.2" is 2. */
export function placeOf(about: string | null): number | null {
  const found = /^components[.]([0-9]+)$/.exec(about ?? "");
  return found === null ? null : Number(found[1]);
}

/** The field a refusal is about, or null where it is about none. */
export function fieldOf(
  code: string | null,
  about: string | null,
): string | null {
  const place = placeOf(about);
  switch (code) {
    case "no_period":
    case "period_open":
      return FIELD.period;
    case "year_out_of_range":
      return FIELD.lastYear;
    case "contribution_below_billed":
      return FIELD.contribution;
    case "component_before_start":
      return place === null ? null : thingField(place, "dueYear");
    case "cost_year_out_of_range":
      return place === null ? null : thingField(place, "costYear");
    case "question_out_of_range":
      return FIELD.question;
    case "option_year_out_of_range":
      return about === "raise_dues"
        ? FIELD.raiseFrom
        : about === "special_assessment"
          ? FIELD.specialYear
          : null;
    case "wait_out_of_range":
      return FIELD.waitUntil;
    case "unknown_source":
    case "replaced_source":
      return place !== null
        ? thingField(place, "source")
        : about === "special_assessment"
          ? FIELD.specialSection
          : null;
    case "figure_too_large":
      return place === null ? null : thingField(place, "cost");
    default:
      return null;
  }
}

/** The last years a plan can show: at least 5 rows and at most 30. */
export function lastYears(years: readonly PlanYearRef[]): PlanYearRef[] {
  return years.slice(4, 30);
}

/** The whole years a raise or a special assessment can begin in, through
 * the last year shown. */
export function wholeYears(
  years: readonly PlanYearRef[],
  lastYear: string,
): PlanYearRef[] {
  const last = yearOf(lastYear);
  return years.filter(
    (year) => year.months === 12 && (last === null || year.year <= last),
  );
}

/** The choices with the one a saved plan named among them, though the
 * document's sections no longer offer it. */
export function withChosen(
  offered: readonly SectionChoice[],
  named: readonly SectionChoice[],
  value: string,
): SectionChoice[] {
  const has = (list: readonly SectionChoice[]) =>
    list.find(
      (one) => sectionValue(one.document_id, one.section_number) === value,
    );
  const missing = value === "" || has(offered) ? undefined : has(named);
  return missing === undefined ? [...offered] : [...offered, missing];
}
