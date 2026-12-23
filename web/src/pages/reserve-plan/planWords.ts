// Every sentence of the Reserve plan page
// (docs/specs/f1-reserve-fund-planner.md, "What a year says", "The answer"
// and "The screens"). The files that draw the page write none of their own.
//
// An amount here is one the server sent, written with a dollar sign. An
// amount that is said to be below zero loses its sign, since the words say
// it. Nothing is added, divided or rounded.
//
// No sentence says that an association has the means for a thing, or sets
// one option above another. The options stand in the order of the form.
import { dayInFull, dayInWords, monthInWords, yearInWords } from "../../dates";
import { figureCents } from "../../money";
import type { Refusal } from "./calls";
import type {
  Answer,
  Charge,
  Component,
  Plan,
  PlanYearRef,
  Projection,
  Since,
  Source,
  Start,
  Waiting,
} from "./types";

// --- Amounts, percents, names and years ---------------------------------------

/** An amount in a sentence: "$9,451.85". */
export function dollars(cents: number): string {
  return cents < 0 ? `($${figureCents(-cents)})` : `$${figureCents(cents)}`;
}

/** Hundredths of a percent as a percent, from the digits alone: 150 is
 * "1.5 percent" and 225 "2.25 percent". */
export function percentWords(bps: number): string {
  return `${percentText(bps)} percent`;
}

/** The same as a person types it into a box: "1.5". */
export function percentText(bps: number): string {
  const digits = String(bps).padStart(3, "0");
  const part = digits.slice(-2).replace(/0+$/, "");
  const whole = digits.slice(0, -2);
  return part === "" ? whole : `${whole}.${part}`;
}

/** Names in a sentence: "A", "A and B", "A, B and C". */
export function listed(names: readonly string[]): string {
  const last = names.at(-1) ?? "";
  return names.length < 2
    ? last
    : `${names.slice(0, -1).join(", ")} and ${last}`;
}

/** The fiscal year a part of a year belongs to, from the part's last month:
 * the year's first month is the month after it, a year before. */
function wholeYear(row: PlanYearRef): string {
  const last = Number(row.last_month.slice(5));
  const first = last === 12 ? 1 : last + 1;
  return yearInWords({
    first_month: `${row.year}-${String(first).padStart(2, "0")}`,
    last_month: row.last_month,
  });
}

/** A year as a table heads its row: "2029", or "Rest of 2025". */
export function rowName(row: PlanYearRef): string {
  return row.months === 12 ? yearInWords(row) : `Rest of ${wholeYear(row)}`;
}

/** A year inside a sentence: "2029", or "the rest of 2025". */
function rowInSentence(row: PlanYearRef): string {
  return row.months === 12 ? yearInWords(row) : `the rest of ${wholeYear(row)}`;
}

type HasYears = { as_it_is: { years: readonly PlanYearRef[] } };

function rowOf(plan: HasYears, year: number): PlanYearRef | undefined {
  return plan.as_it_is.years.find((row) => row.year === year);
}

/** A year of a plan by itself. One the plan does not show is its number. */
export function yearName(plan: HasYears, year: number): string {
  const row = rowOf(plan, year);
  return row === undefined ? String(year) : rowName(row);
}

/** A year of a plan inside a sentence. */
export function yearSaid(plan: HasYears, year: number): string {
  const row = rowOf(plan, year);
  return row === undefined ? String(year) : rowInSentence(row);
}

function capital(text: string): string {
  return `${text.slice(0, 1).toUpperCase()}${text.slice(1)}`;
}

export function nameOf(plan: Plan, place: number): string {
  return plan.inputs.components[place]?.name ?? "";
}

function namesOf(plan: Plan, places: readonly number[]): string {
  return listed(places.map((place) => nameOf(plan, place)));
}

// --- The page and the list ----------------------------------------------------

export const TITLE = "Reserve plan";
export const PLANS = "Reserve plans";
export const LIST_HEADINGS = ["Plan", "From", "Made by", "Made"] as const;
export const LOADING_PLANS = "Loading the reserve plans…";
export const NO_PLANS = "No reserve plan is saved.";
export const PLANS_FAILED = "Could not load the reserve plans.";
export const NO_MONTH =
  "No month is closed yet. A plan starts from a closed month.";
export const NO_BOOKS = "This association has no books yet.";
export const START_FAILED = "Could not read where the fund stands.";
export const LOADING_START = "Reading where the fund stands…";
export const LOADING_PLAN = "Loading the plan…";
export const NO_SUCH_PLAN = "There is no such reserve plan.";
export const PLAN_FAILED = "Could not load the plan.";
export const TRY_AGAIN = "Try again";
export const MAKE = "Make a plan";
export const START_FROM_THIS = "Start a new plan from this one";
export const PRINT = "Print";
export const CLOSE = "Close";
export const CANCEL = "Cancel";

/** Under a saved plan's name: which version it is and what it starts from. */
export function versionLine(version: number, period: string): string {
  return `Version ${version}. From the end of ${monthInWords(period)}.`;
}

export function savedBy(label: string, day: string): string {
  return `Saved by ${label} on ${dayInWords(day)}.`;
}

// --- The form -----------------------------------------------------------------

export const FORM = {
  heading: "A new reserve plan",
  stands: "Where the fund stands",
  replaced: "What will be replaced",
  assumed: "What is assumed",
  compare: "What to compare",
  month: "The closed month it starts from",
  lastYear: "The last year to show",
  choose: "Choose one",
  what: "What",
  cost: "Cost",
  costYear: "In dollars of",
  dueYear: "Year",
  again: "Comes again every … years",
  source: "Source of the cost",
  noSource: "None",
  whichYear: "Which year's dollars the cost is in",
  saysSo: "The source says so",
  doesNotSay: "The source does not say",
  add: "Add another",
  remove: "Remove",
  contribution: "Billed for reserves in a whole year",
  useThis: "Use this",
  contributionChange: "Yearly change in it, percent",
  interest: "Interest the bank pays in a year, percent",
  costChange: "Yearly rise in costs, percent",
  noRates:
    "The product suggests no rates. The board decides them, with whoever advises it.",
  floor: "The floor (optional)",
  floorHelp: "The least the board wants the fund to hold at the end of a year.",
  question: "The thing the question is about",
  raise: "Raise dues",
  raiseFrom: "The first year of the raise",
  raiseAmount: "The raise in a whole year",
  special: "A special assessment",
  specialYear: "The year of the special assessment",
  specialAmount: "The amount of the special assessment",
  specialSection: "The section that speaks of it",
  lookFor:
    "The association's documents may limit a special assessment or ask for a vote.",
  look: "Look in the documents.",
  wait: "Wait",
  waitUntil: "The year to wait until",
  waitAdded: "What waiting adds to the cost",
  waitHelp:
    "In dollars of that year, on top of the yearly rise in costs. Enter 0 for nothing.",
  howMuch: "How much",
  least: "The least that does it",
  amount: "An amount",
  onFile: "What the study on file says",
  noStudy: "No reserve study is on file.",
  onFileFailed: "Could not load the association's documents.",
  onFileLoading: "Loading the association's documents…",
  workOut: "Work it out",
  working: "Working it out…",
  changed: "The form has changed. Work it out again.",
  old: "Worked out before the form changed. It is not the plan the form holds now.",
  workedOut: "Worked out. The plan is below.",
  name: "Name of the plan",
  save: "Save this plan",
  saving: "Saving…",
} as const;

/** A thing's row in the form: "Thing 2". */
export function thingLegend(place: number): string {
  return `Thing ${place + 1}`;
}

export function removeLabel(place: number, name: string): string {
  return `${FORM.remove} ${name.trim() === "" ? thingLegend(place).toLowerCase() : name.trim()}`;
}

/** A section as a choice names it. */
export function sectionWords(section: {
  section_number: string;
  title: string;
  heading: string;
  replaced: boolean;
}): string {
  const words = `Section ${section.section_number}, ${section.heading} (${section.title})`;
  return section.replaced ? `${words}, replaced by an amendment` : words;
}

/** What the fund held on the last day of the month, and of what. */
export function standsLine(start: Start): string {
  return `On ${dayInFull(start.as_of)} the reserve fund held ${dollars(start.balance_cents)}: ${dollars(start.cash_cents)} in cash, plus ${dollars(start.owed_by_operating_cents)} the operating fund owes it, less ${dollars(start.owed_to_vendors_cents)} of unpaid bills.`;
}

/** What the books show of the year the month is in, so far. */
export function booksLine(start: Start): string {
  // The year the month is in runs on for as many months as are left of it:
  // its last month is the one before its first, a year later.
  const [year = "", month = ""] = start.year_first_month.split("-");
  const last =
    month === "01"
      ? `${year}-12`
      : `${Number(year) + 1}-${String(Number(month) - 1).padStart(2, "0")}`;
  const name = yearInWords({
    first_month: start.year_first_month,
    last_month: last,
  });
  return `In ${name} the books show ${dollars(start.year_billed_cents)} billed for reserves, ${dollars(start.year_interest_cents)} of interest and ${dollars(start.year_spent_cents)} spent. The plan counts only the work listed below.`;
}

/** The budget of the plan's first fiscal year, beside the contribution. */
export function budgetLine(first: PlanYearRef, cents: number): string {
  return `The ${wholeYear(first)} budget gives ${dollars(cents)}.`;
}

/** Beside a field that holds nothing a plan can be made of. */
export const NEEDED = {
  year: "Choose a year.",
  yearTyped: "Enter a year, such as 2029.",
  amount: "Enter an amount in dollars, such as 1,250.00.",
  amountAboveZero: "Enter an amount above zero, such as 1,250.00.",
  percent: "Enter a percent from 0 to 20, with at most two decimals.",
  what: "Enter what is to be replaced.",
  alike: "Another thing in the list has this name.",
  again: "Enter a whole number of years from 1 to 50, or leave it empty.",
  sourceYear: "Choose one: the source says so, or it does not say.",
  howMuch: "Choose one: the least that does it, or an amount.",
  question: "Choose the thing the question is about.",
} as const;

/** Beside a name that is too long: nothing of it is cut. */
export function tooLong(length: number, most: number): string {
  return `Use at most ${most} characters. This has ${length}.`;
}

// --- What is refused -----------------------------------------------------------

export const NOT_WORKED_OUT =
  "The plan could not be worked out. What you typed is kept.";
export const NO_ANSWER = "No answer came. What you typed is kept. Try again.";
export const NOT_TAKEN =
  "The server did not take what the form holds. What you typed is kept.";
export const NOT_SAVED = "The plan could not be saved. What you typed is kept.";
export const SAVE_UNKNOWN =
  "No answer came, so it is not known whether the plan was saved. Press the button again: the same plan is not saved twice.";
/** The same once the name or the form is another: the button would then save
 * a second plan. */
export const SAVE_UNKNOWN_CHANGED =
  "No answer came to the last save, so it is not known whether that plan was saved. The form has changed since, so the button would save another plan, and a plan cannot be deleted.";
export const LOOK_IN_LIST = "Look in the list of plans first.";
export const NOT_ALLOWED = "Your role cannot do this.";

/** A refusal or a failure that came after the form was changed. */
export function ofEarlierForm(text: string): string {
  return `The form changed while it was worked out. Of what was sent: ${text}`;
}

/** What a refusal's words need of the form: the thing it is about and what
 * the books hold as billed. */
export type RefusalFacts = { name: string; billedCents: number | null };

/** A refusal in words, or null for one that names no rule of the table. */
export function refusalWords(
  code: string | null,
  { name, billedCents }: RefusalFacts,
): string | null {
  switch (code) {
    case "not_set_up":
      return NO_BOOKS;
    case "no_period":
      return "The books hold no such month.";
    case "period_open":
      return "That month is not closed. A plan starts from a closed month.";
    case "year_out_of_range":
      return "Show at least 5 years and at most 30.";
    case "contribution_below_billed":
      return billedCents === null
        ? "More than that is billed for reserves this year already."
        : `More than that is billed for reserves this year already: ${dollars(billedCents)}.`;
    case "component_before_start":
      return `${name} is due before the plan starts. Enter the year it will be done.`;
    case "cost_year_out_of_range":
      return `Enter the year the cost of ${name} is in dollars of.`;
    case "question_out_of_range":
      return `${name} is due after the last year shown.`;
    case "option_year_out_of_range":
      return "Choose a whole year of the plan.";
    case "wait_out_of_range":
      return "Choose a later year of the plan.";
    case "unknown_source":
      return "That section is not in this association's documents.";
    case "replaced_source":
      return "An amendment has replaced that section.";
    case "figure_too_large":
      return "A figure is too large.";
    default:
      return null;
  }
}

/** What stands above the button after a save that did nothing. */
export function saveRefusalWords(
  refusal: Refusal,
  facts: RefusalFacts,
): string {
  if (refusal.status === 403) {
    return NOT_ALLOWED;
  }
  return refusalWords(refusal.code, facts) ?? NOT_SAVED;
}

// --- The answer ---------------------------------------------------------------

export function questionLine(plan: Plan, answer: Answer): string {
  return `Can the fund pay for ${nameOf(plan, answer.component)} in ${yearSaid(plan, answer.year)}?`;
}

function firstLine(plan: Plan, answer: Answer): string {
  const year = yearSaid(plan, answer.year);
  switch (answer.state) {
    case "not_covered_before": {
      const before = answer.earlier_below_zero;
      return before === null
        ? "Not on these assumptions: before that, the fund already ends a year below zero."
        : `Not on these assumptions: in ${yearSaid(plan, before.year)}, before that, the fund already ends ${dollars(-before.cents)} below zero.`;
    }
    case "not_covered":
      return `On these assumptions, no. The year ends ${dollars(-answer.closing_cents)} below zero.`;
    case "covered":
      return `On these assumptions, yes, from what the fund holds when ${year} opens.`;
    case "covered_with_special":
    case "covered_with_dues":
      return "On these assumptions, only with money that comes in during that year.";
  }
}

/** The money of the year an answer leans on: only what is above zero. */
function broughtIn(answer: Answer): string {
  const parts = [
    [answer.dues_cents, "of dues"],
    [answer.interest_cents, "of interest"],
    [answer.special_cents, "from the special assessment"],
  ] as const;
  return listed(
    parts
      .filter(([cents]) => cents > 0)
      .map(([cents, words]) => `${dollars(cents)} ${words}`),
  );
}

function yearLine(plan: Plan, answer: Answer): string {
  const year = yearSaid(plan, answer.year);
  const opens =
    answer.opening_cents < 0
      ? `The fund opens ${year} ${dollars(-answer.opening_cents)} below zero`
      : `The fund opens ${year} with ${dollars(answer.opening_cents)}`;
  const work = `the work of that year comes to ${dollars(answer.work_cents)}`;
  if (answer.state === "not_covered") {
    // The first line has said how the year ends.
    return `${opens}, and ${work}.`;
  }
  return answer.closing_cents < 0
    ? `${opens}, ${work}, and the year ends ${dollars(-answer.closing_cents)} below zero.`
    : `${opens}, ${work}, and the year ends with ${dollars(answer.closing_cents)}.`;
}

/** The answer for a plan as it is or for one option: its first line, and
 * the sentences after it, in the spec's order. */
export function answerWords(
  plan: Plan,
  answer: Answer,
): { first: string; then: string[] } {
  const year = yearSaid(plan, answer.year);
  const then: string[] = [];
  if (
    answer.state === "covered_with_special" ||
    answer.state === "covered_with_dues"
  ) {
    then.push(`That year brings in ${broughtIn(answer)}.`);
  }
  then.push(yearLine(plan, answer));
  if (answer.also.length > 0) {
    then.push(`The work of ${year} also holds ${namesOf(plan, answer.also)}.`);
  }
  if (
    answer.earlier_below_zero === null &&
    answer.earlier_below_floor !== null
  ) {
    then.push(
      `In ${yearSaid(plan, answer.earlier_below_floor.year)}, before that, the fund already ends the year below the floor.`,
    );
  }
  const floor = plan.inputs.floor_cents;
  if (answer.below_floor_cents !== null && floor !== null) {
    then.push(
      `${capital(year)} ends ${dollars(answer.below_floor_cents)} below the floor of ${dollars(floor)}.`,
    );
  }
  if (answer.later_below_zero !== null) {
    const { year: later, cents } = answer.later_below_zero;
    then.push(
      `In ${yearSaid(plan, later)} the fund then ends the year ${dollars(-cents)} below zero.`,
    );
  } else if (answer.later_below_floor !== null) {
    then.push(
      `In ${yearSaid(plan, answer.later_below_floor.year)} the fund then falls below the floor.`,
    );
  }
  return { first: firstLine(plan, answer), then };
}

export const NOT_A_FORECAST =
  "Worked out from the figures below. It is not a forecast, a reserve study or advice.";

// --- Year by year -------------------------------------------------------------

export const YEAR_BY_YEAR = "Year by year";
export const YEAR = "Year";
export const AS_IT_IS = "The plan as it is";
export const YEARS_NOTE = "What the fund holds at the end of each year.";
export const TIMING =
  "Holds only if the work is paid after enough of the year's money is in.";
export const BELOW_ZERO_NOTE =
  "A fund cannot be below zero. A year shown so means that some of the work could not be paid for.";
export const ZERO_LINE = "Zero";

/** A year under the drawing, where a name in words has no room: "2029", and
 * "2025/26" for a year that begins in another month than January. */
export function yearMark(row: PlanYearRef): string {
  return row.last_month.endsWith("-12")
    ? String(row.year)
    : `${row.year}/${String(row.year + 1).slice(2)}`;
}

export function floorLine(cents: number): string {
  return `The floor, ${dollars(cents)}`;
}

/** The name of each option, with its year. */
export function raiseName(plan: Plan): string {
  const year = plan.inputs.raise_dues?.from_year ?? 0;
  return `Raise dues from ${yearSaid(plan, year)}`;
}
export function specialName(plan: Plan): string {
  const year = plan.inputs.special_assessment?.year ?? 0;
  return `A special assessment in ${yearSaid(plan, year)}`;
}
export function waitName(plan: Plan): string {
  const year = plan.inputs.wait?.until_year ?? 0;
  return `Wait until ${yearSaid(plan, year)}`;
}

// --- What each asks -----------------------------------------------------------

export const ASKS = "What each asks";
export const ONE_HOME = "One home pays";
export const COUNTED = "The plan counts";
export const LOWEST = "The lowest year ends with";
export const NO_CHARGE = "No added charge";
export const NOTHING_ADDED = "Nothing";
export const NONE_FOUND = "None was found";
export const NOT_BY_HOME = "Not worked out";
export const NOT_WEIGHED =
  "None of these is recommended. The product does not weigh them.";
export const PARTS = "What the homes would pay";

export function byTheEnd(plan: Plan): string {
  return `By the end of ${yearSaid(plan, plan.inputs.last_year)}, one home has paid`;
}
export function lastYearEnds(plan: Plan): string {
  return `${yearName(plan, plan.inputs.last_year)} ends with`;
}
export function thingCosts(plan: Plan): string {
  return `${nameOf(plan, plan.inputs.question)} costs`;
}

function aBill(billsAYear: Start["bills_a_year"]): string {
  return billsAYear === 12
    ? "a month"
    : billsAYear === 4
      ? "a quarter"
      : "a year";
}

/** The least and the most of the homes' lines, which the server sends in
 * the order of what they are billed; one amount where they are alike. */
function span(
  charge: Charge,
  of: "part_cents" | "through_last_year_cents",
): string | null {
  const least = charge.parts?.at(0);
  const most = charge.parts?.at(-1);
  if (least === undefined || most === undefined) {
    return null;
  }
  return least[of] === most[of]
    ? dollars(least[of])
    : `${dollars(least[of])} to ${dollars(most[of])}`;
}

/** What one home pays of a raise, one bill of its first year. */
export function raiseForAHome(plan: Plan, charge: Charge): string {
  const amount = span(charge, "part_cents");
  if (amount === null) {
    return NOT_BY_HOME;
  }
  const words = `${amount} more ${aBill(plan.start.bills_a_year)}`;
  // With a yearly change the later years' bills are others.
  return plan.inputs.contribution_change_bps === 0
    ? words
    : `${words} in ${yearSaid(plan, plan.inputs.raise_dues?.from_year ?? 0)}`;
}

export function specialForAHome(charge: Charge): string {
  const amount = span(charge, "part_cents");
  return amount === null ? NOT_BY_HOME : `${amount} once`;
}

export function throughLastYear(charge: Charge): string {
  const amount = span(charge, "through_last_year_cents");
  return amount === null ? NOT_BY_HOME : `${amount} more`;
}

export function raiseCounted(plan: Plan, cents: number): string {
  return plan.inputs.contribution_change_bps === 0
    ? `${dollars(cents)} a year`
    : `${dollars(cents)} in ${yearSaid(plan, plan.inputs.raise_dues?.from_year ?? 0)}`;
}

export function specialCounted(cents: number): string {
  return `${dollars(cents)} once`;
}

export function waitCosts(waiting: Waiting): string {
  return `${dollars(waiting.cost_after_cents)}, which is ${dollars(waiting.more_cents)} more`;
}

/** What waiting adds, and of what. */
export function waitSplit(plan: Plan, waiting: Waiting): string {
  return `${nameOf(plan, plan.inputs.question)} then costs ${waitCosts(waiting)}: ${dollars(waiting.by_cost_change_cents)} by the yearly rise in costs and ${dollars(waiting.by_waiting_cents)} that was entered.`;
}

export function lowestWords(plan: Plan, projection: Projection): string {
  const { lowest } = projection;
  if (lowest === null) {
    return "";
  }
  const year = yearSaid(plan, lowest.year);
  return lowest.cents < 0
    ? `${dollars(-lowest.cents)} below zero, in ${year}`
    : `${dollars(lowest.cents)}, in ${year}`;
}

export function endsWords(cents: number): string {
  return cents < 0 ? `${dollars(-cents)} below zero` : dollars(cents);
}

function floorWords(plan: Plan): string {
  return plan.inputs.floor_cents === null
    ? "zero"
    : dollars(plan.inputs.floor_cents);
}

export function leastLine(plan: Plan): string {
  return `The least that keeps every year at or above ${floorWords(plan)}, worked out and not advised.`;
}

export function nothingMore(plan: Plan): string {
  return `Nothing more is needed to stay at or above ${plan.inputs.floor_cents === null ? "zero" : "the floor"}.`;
}

export const OUT_OF_REACH = "No amount up to $10,000,000,000.00 does it.";

/** Why no amount was found for a raise or a special assessment. */
export function noneWords(
  plan: Plan,
  option: "raise_dues" | "special_assessment",
  none: "too_late" | "out_of_reach",
): string {
  if (none === "out_of_reach") {
    return OUT_OF_REACH;
  }
  const below = plan.inputs.floor_cents === null ? "zero" : "the floor";
  const asked =
    option === "raise_dues"
      ? `No raise from ${yearSaid(plan, plan.inputs.raise_dues?.from_year ?? 0)}`
      : `No special assessment in ${yearSaid(plan, plan.inputs.special_assessment?.year ?? 0)}`;
  return `${asked} does it: the fund is below ${below} before that.`;
}

/** What was asked for, or found where the least was, and what is counted,
 * where the homes' parts add up to another amount. */
export function countedLine(option: string, charge: Charge): string | null {
  if (
    charge.asked_cents === null ||
    charge.counted_cents === null ||
    charge.asked_cents === charge.counted_cents
  ) {
    return null;
  }
  const how = charge.worked_out
    ? "is the least that was found"
    : "was asked for";
  return `${option}: ${dollars(charge.asked_cents)} ${how}, and ${dollars(charge.counted_cents)} is counted, which is what the homes' parts add up to.`;
}

/** Why no home's part is shown, or null where parts are. */
export function noPartsLine(start: Start): string | null {
  if (start.latest_bill === null) {
    return `What one home would pay was not worked out: the books hold no bill to the homes by ${dayInFull(start.as_of)}.`;
  }
  return start.bills === null
    ? `What one home would pay was not worked out: not every home was billed for ${billLabel(start.latest_bill)}.`
    : null;
}

/** A bill's label: a month in words, and a quarter or a year as it is. */
export function billLabel(label: string): string {
  return monthInWords(label);
}

/** Over this many lines the least and the most alone are drawn. */
export const MOST_LINES = 50;

export function manyAmounts(lines: number): string {
  return `The homes are billed ${lines} different amounts. The least and the most are shown.`;
}

export const HOMES = "Homes";
export function billedFor(start: Start): string {
  return `Each was billed for ${billLabel(start.latest_bill ?? "")}`;
}
export function partOfRaise(plan: Plan): string {
  return `Of the raise, ${aBill(plan.start.bills_a_year)}`;
}
export function raiseThrough(plan: Plan): string {
  return `Of the raise, by the end of ${yearSaid(plan, plan.inputs.last_year)}`;
}
export const PART_OF_SPECIAL = "Of the special assessment, once";
export const PARTS_NOTE =
  "In proportion to what each home was billed. The association's documents may divide a special assessment another way: look there.";

/** Before a section's own words, beside the option it was chosen for. */
export function sectionLead(source: Source): string {
  return `${source.title}, section ${source.section_number}:`;
}

// --- How the plan as it is comes about ----------------------------------------

export const COMES_ABOUT = "How the plan as it is comes about";
export const COLUMNS = {
  opens: "Opens with",
  interest: "Interest",
  comesIn: "Comes in",
  work: "Work",
  ends: "Ends with",
  before: "Opens less work",
} as const;

export function notCounted(plan: Plan): string | null {
  const places = plan.as_it_is.not_counted;
  return places.length === 0
    ? null
    : `Not counted, since they are due after ${yearSaid(plan, plan.inputs.last_year)}: ${namesOf(plan, places)}.`;
}

// --- What was assumed ---------------------------------------------------------

export const ASSUMED = "What was assumed";
export const ASSUMED_LABELS = {
  start: "The start",
  contribution: "Billed for reserves in a whole year",
  change: "Yearly change in it",
  interest: "Interest the bank pays in a year",
  costs: "Yearly rise in costs",
  floor: "The least the board wants in the fund",
  last: "The last year shown",
} as const;
export const NO_FLOOR = "None was set";
export const THINGS = "What will be replaced";
export const THING_COLUMNS = ["What", "Cost", "Year", "Comes again"] as const;
export const SOURCE_LINK = "Source of the cost";
export const ONCE = "No";
export const YEAR_ASKED =
  "The year is the one asked about. The source of the cost may give another.";

export function everyYears(years: number): string {
  return years === 1 ? "Every year" : `Every ${years} years`;
}

/** Which year's dollars a cost is in, as it was chosen, and nothing else. */
export function basisWords(component: Component, kind: string | null): string {
  const year = String(component.cost_year);
  const source = kind === "reserve_study" ? "the study" : "the document";
  switch (component.source_gives_cost_year) {
    case true:
      return `In dollars of ${year}; ${source} says so.`;
    case false:
      return `Taken as dollars of ${year}; ${source} does not say.`;
    default:
      return `Taken as dollars of ${year}.`;
  }
}

/** What was typed for each option. */
export function raiseAssumed(plan: Plan): string {
  const cents = plan.inputs.raise_dues?.yearly_cents ?? null;
  return cents === null ? FORM.least : `${dollars(cents)} a year`;
}
export function specialAssumed(plan: Plan): string {
  const cents = plan.inputs.special_assessment?.amount_cents ?? null;
  return cents === null ? FORM.least : dollars(cents);
}
export function waitAssumed(plan: Plan): string {
  return `Waiting adds ${dollars(plan.inputs.wait?.added_cents ?? 0)} to the cost`;
}

// --- What happened since ------------------------------------------------------

export const SINCE = "What happened since";
export const NO_YEAR_CLOSED = "No year of this plan is closed yet.";
export const THE_BOOKS = "The books";
export const THE_PLAN = "The plan";
export const SINCE_COLUMNS = [
  "From",
  "Came in",
  "Interest",
  "Work",
  "Ends with",
  "Books less plan",
] as const;

export function closedLine(since: Since): string {
  return `The books are closed through ${monthInWords(since.closed_through)}. The reserve fund then held ${dollars(since.balance_cents)}.`;
}

// --- How it is worked out -----------------------------------------------------

export const HOW = "How it is worked out";
export const HOW_LINES = [
  "A year opens with what the one before ended with, earns interest on that, takes in what comes in, and then pays for its work.",
  "Money that comes in during a year earns nothing until the next, and a year that opens at or below zero earns nothing.",
  "Each amount is worked out from what was typed and rounded once, to the nearest cent, a half cent going up.",
] as const;
export const WHAT_IT_IS_NOT =
  "This is not a reserve study. It says nothing of what any law asks for. Where a section of a document is shown, the words are the document's, and nothing is concluded from them.";
