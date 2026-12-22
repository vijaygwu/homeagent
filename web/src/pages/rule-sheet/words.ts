// The words of the rule sheet
// (docs/specs/m5-1-association-onboarding.md, "The rule sheet"): the 32
// rules, their five groups, how a value is written, and the page's
// sentences. No other file of the page writes one. The sheet says what the
// documents say: it gives no legal reading and marks no answer as the
// likely one.
import type {
  GroupName,
  ProductLine,
  Reader,
  RuleName,
  RuleValue,
  SheetSource,
  ValueKind,
} from "../../api/onboarding";
import { dayInWords } from "../../dates";
import { figureCents } from "../../money";
import { timeInWords } from "../../times";
import { monthName } from "../calendarMonths";
import type { DocumentKind } from "../documentKinds";
import { NOT_ALLOWED, NOT_SAVED, type Refused } from "../owner-emails/words";
import { stateName } from "../usStates";

export const GROUP_LABEL: Record<GroupName, string> = {
  money: "Money owed",
  meetings: "Meetings and the board",
  pets_and_leasing: "Pets and leasing",
  fines_and_approvals: "Fines and approvals",
  upkeep: "Who looks after what",
};

/** A group's words by its key as stored, or the key where it is none. */
export function groupWords(key: string): string {
  return Object.hasOwn(GROUP_LABEL, key) ? GROUP_LABEL[key as GroupName] : key;
}

/** Each rule: what its row is called, and what a value of it is in a
 * sentence, before the value. A thing somebody looks after has none. */
const RULES: Record<RuleName, { label: string; before: string | null }> = {
  assessment_frequency: {
    label: "How often assessments are due",
    before: "assessments due",
  },
  late_fee: { label: "Late fee", before: "a late fee of" },
  late_fee_grace_days: { label: "Grace period", before: "a grace period of" },
  overdue_interest_percent: {
    label: "Interest on what is overdue",
    before: "interest of",
  },
  special_assessment_board_limit_percent: {
    label: "The board's limit on special assessments",
    before: "a limit on special assessments of",
  },
  annual_meeting_month: {
    label: "Annual meeting",
    before: "an annual meeting in",
  },
  fiscal_year_start_month: {
    label: "First month of the fiscal year",
    before: "a fiscal year from",
  },
  meeting_notice_days: {
    label: "Notice of a meeting",
    before: "a notice of a meeting of",
  },
  quorum_percent: { label: "Quorum", before: "a quorum of" },
  amendment_vote_percent: {
    label: "Vote to amend the declaration",
    before: "a vote to amend of",
  },
  board_size: { label: "Number of directors", before: "a board of" },
  board_term_years: { label: "Length of a term", before: "a term of" },
  pet_limit: { label: "Number of pets", before: "a limit of" },
  pet_weight_limit_lbs: {
    label: "Weight of a pet",
    before: "a limit on a pet's weight of",
  },
  rental_cap_percent: {
    label: "Share of homes leased",
    before: "a limit on homes leased of",
  },
  minimum_lease_months: {
    label: "Shortest lease",
    before: "a shortest lease of",
  },
  short_term_rentals: {
    label: "Short-term rentals",
    before: "short-term rentals are",
  },
  fine_first_cents: { label: "First fine", before: "a first fine of" },
  fine_second_cents: { label: "Second fine", before: "a second fine of" },
  fine_later_cents: { label: "Later fine", before: "a later fine of" },
  hearing_notice_days: {
    label: "Notice of a hearing",
    before: "a notice of a hearing of",
  },
  architectural_response_days: {
    label: "Days to decide an architectural request",
    before: "a time to decide an architectural request of",
  },
  architectural_no_response: {
    label: "What silence on a request means",
    before: "a request left unanswered is",
  },
  maintenance_roofs: { label: "Roofs", before: null },
  maintenance_exterior_walls: { label: "Outside walls", before: null },
  maintenance_windows_and_doors: { label: "Windows and doors", before: null },
  maintenance_balconies_and_patios: {
    label: "Balconies and patios",
    before: null,
  },
  maintenance_plumbing_within_a_home: {
    label: "Plumbing in a home",
    before: null,
  },
  maintenance_plumbing_serving_several_homes: {
    label: "Plumbing that serves several homes",
    before: null,
  },
  maintenance_heating_and_cooling: {
    label: "Heating and cooling",
    before: null,
  },
  maintenance_lot_landscaping: { label: "A lot's landscaping", before: null },
  maintenance_common_areas: { label: "Common areas", before: null },
};

export function ruleLabel(rule: RuleName): string {
  return RULES[rule].label;
}

/** A rule's label by its key as stored, or nothing where it is none. */
export function labelOf(key: string): string | null {
  return Object.hasOwn(RULES, key) ? RULES[key as RuleName].label : null;
}

// --- A value ---------------------------------------------------------------------

export const NO_RULE_IS_SET = "No rule is set";

const CHOICE_WORDS: Record<string, string> = {
  monthly: "monthly",
  quarterly: "quarterly",
  annual: "once a year",
  allowed: "allowed",
  prohibited: "prohibited",
  approved: "approved",
  denied: "denied",
  association: "the association",
  owner: "the owner",
  shared: "the association and the owner",
};

export function choiceWords(choice: string): string {
  const words = CHOICE_WORDS[choice] ?? choice;
  return `${words.slice(0, 1).toUpperCase()}${words.slice(1)}`;
}

const NOTHING: Partial<Record<RuleName, string>> = {
  late_fee: "no late fee",
  overdue_interest_percent: "no interest",
};

function counted(number: number, one: string, more: string): string {
  return `${number} ${number === 1 ? one : more}`;
}

const COUNTED: Partial<Record<RuleName, [string, string]>> = {
  pet_limit: ["pet", "pets"],
  board_size: ["director", "directors"],
};

/** A value inside a sentence. */
function inSentence(rule: RuleName, value: RuleValue): string {
  const number = value.number ?? 0;
  switch (value.kind) {
    case "cents":
      return number === 0
        ? (NOTHING[rule] ?? "$0.00")
        : `$${figureCents(number)}`;
    case "percent":
      return number === 0
        ? (NOTHING[rule] ?? "0 percent")
        : `${number} percent`;
    case "days":
      return counted(number, "day", "days");
    case "months":
      return counted(number, "month", "months");
    case "years":
      return counted(number, "year", "years");
    case "pounds":
      return counted(number, "pound", "pounds");
    case "month":
      return monthName(number);
    case "count": {
      const [one, more] = COUNTED[rule] ?? ["", ""];
      return counted(number, one, more).trim();
    }
    case "choice":
      return CHOICE_WORDS[value.choice ?? ""] ?? value.choice ?? "";
    case "no_rule":
      return "no rule is set";
    case "text":
      return value.text ?? "";
  }
}

/** A value by itself, as a row shows it. A text is shown as it was typed. */
export function valueWords(rule: RuleName, value: RuleValue): string {
  const words = inSentence(rule, value);
  return value.kind === "text"
    ? words
    : `${words.slice(0, 1).toUpperCase()}${words.slice(1)}`;
}

/** A value with what it is of, as "a first fine of $50.00". */
function named(rule: RuleName, value: RuleValue): string {
  const words = inSentence(rule, value);
  const { label, before } = RULES[rule];
  const nothing =
    value.kind === "no_rule" ||
    ((value.kind === "cents" || value.kind === "percent") &&
      value.number === 0);
  if (nothing) {
    return words;
  }
  if (before !== null) {
    return `${before} ${words}`;
  }
  const verb = value.choice === "shared" ? "look" : "looks";
  return `${words} ${verb} after ${label.slice(0, 1).toLowerCase()}${label.slice(1)}`;
}

/** What a document is called beside a section's number: "Rules 8". */
const SHORT: Record<DocumentKind, string> = {
  declaration: "Declaration",
  bylaws: "Bylaws",
  rules: "Rules",
  insurance_summary: "Insurance summary",
  reserve_study: "Reserve study",
  amendment: "Amendment",
};

export function sectionName(source: SheetSource): string {
  return `${SHORT[source.document_kind]} ${source.section_number}`;
}

/** Two answers in one line: "Rules 8 says a first fine of $50.00.
 * Declaration 9.1 says $25.00." Neither is marked as the likely one. */
export function disagreeWords(
  rule: RuleName,
  answers: readonly { value: RuleValue; sources: readonly SheetSource[] }[],
): string {
  return answers
    .flatMap(({ value, sources: [source] }, at) =>
      source === undefined
        ? []
        : [
            `${sectionName(source)} says ${at === 0 ? named(rule, value) : inSentence(rule, value)}.`,
          ],
    )
    .join(" ");
}

// --- The form that opens a value ------------------------------------------------------

export const KIND_WORDS: Record<ValueKind, string> = {
  cents: "An amount in dollars",
  percent: "A percent",
  days: "Days",
  months: "Months",
  years: "Years",
  month: "A month",
  count: "A number",
  pounds: "Pounds",
  choice: "One of these",
  no_rule: NO_RULE_IS_SET,
  text: "In words",
};
export const TEXT_AS = 'In words, as "the greater of $25 and 5 percent"';
export const AMOUNT_NEEDED = "Write an amount, as 50.00.";
export const NUMBER_NEEDED = "Write a whole number.";
export const VALUE_NEEDED = "Give a value.";
export const SENTENCE_NEEDED =
  "Choose the document, and give the section's number and a whole sentence of it.";

// --- What stands on a row ------------------------------------------------------------

export const CHANGE = "Change";
export const RECORD_A_VALUE = "Record a value";
export const THIS_ONE_STANDS = "This one stands";
export const NOT_CONFIRMED = "Not confirmed yet.";
export const NOTHING_RECORDED = "Nothing is recorded.";
export const NOTHING_FOUND = "Nothing was found.";
export const NOT_CHECKED =
  "The documents speak of this in a way that could not be checked.";
export const ANOTHER_SENTENCE =
  "Another sentence may speak of this and could not be checked.";
/** Where the open sentence is the very one the value rests on. */
export const READ_TWO_WAYS =
  "This same sentence was also read another way, which could not be checked.";
export const CHANGED_BY_AMENDMENT = "Changed by an amendment";
export const SECTION_REPLACED = "The section it rests on was replaced";
export const HISTORY = "History";
export const NOT_SENT_YET =
  "You changed this. It is recorded when you confirm the group.";
export const TAKE_BACK = "Take the change back";
/** A change a person kept whose group can no longer be confirmed with it. */
export function notRecordedWords(rule: RuleName, value: RuleValue): string {
  return `You changed this to ${inSentence(rule, value)}. It is not recorded.`;
}
/** Beside a group's press that waits for a change nobody kept. */
export function keepFirst(rule: RuleName): string {
  return `Keep or cancel your change to ${RULES[rule].label} first.`;
}

/** The reader's day of a time the server sent. */
export function dayOf(at: string): string {
  // A day and a time are parted by the second comma: "Dec 22, 2026, 4:30 PM".
  return timeInWords(at, false).split(", ").slice(0, 2).join(", ");
}

export function andMore(sources: readonly unknown[]): string {
  return `and in ${sources.length - 1} more`;
}

export function confirmedWords(recorded: {
  by: string;
  at: string;
  from_reading: boolean;
}): string {
  const did = recorded.from_reading ? "Confirmed" : "Recorded";
  return `${did} by ${recorded.by} on ${dayOf(recorded.at)}.`;
}

export function settledWords(settled: { by: string; at: string }): string {
  return `Settled by ${settled.by} on ${dayOf(settled.at)}`;
}

/** "{name} recorded $60.00 on {day}. The documents were read as $50.00." */
export function otherwiseWords(
  rule: RuleName,
  recorded: { by: string; at: string; value: RuleValue },
  read: RuleValue,
): string {
  return `${recorded.by} recorded ${inSentence(rule, recorded.value)} on ${dayOf(recorded.at)}. The documents were read as ${inSentence(rule, read)}.`;
}

export function standsBeside(
  rule: RuleName,
  recorded: { value: RuleValue; by: string; at: string },
): string {
  return `Recorded now: ${valueWords(rule, recorded.value)}, by ${recorded.by} on ${dayOf(recorded.at)}.`;
}

// --- The states of the sheet -----------------------------------------------------------

export const THE_SHEET_HOLDS =
  "These are the rules this sheet holds. The documents have more.";
export const NO_DOCUMENTS = "No documents are recorded.";
export const ADD_ONE = "Add a document";
export const READ_THE_DOCUMENTS = "Read the documents";
export const ASK_AGAIN = "Ask again";
export const READ_AGAIN = "Read again";
export const BEING_READ =
  "The documents are being read. You can record rules by hand meanwhile.";
/** Of a request that nothing will answer. */
export const ASKED_FOR_NOTHING =
  "The documents were asked for and have not been read. Record the rules by hand.";
export const NOTHING_CAME =
  "Nothing has come back yet. The reader may not be running.";
export const COULD_NOT_READ = "The documents could not be read.";
export const TOO_LONG =
  "These documents are too long to read in one go. Record the rules by hand.";
export const BY_HAND = "The documents were not read. Record the rules by hand.";
export const DOCUMENT_ADDED =
  "A document was added since the documents were read.";
export const LEVEL_CHANGED =
  "The agent's level was changed while the documents were read.";

/** How a reading that gave no sheet ended, for a run of the Agents page, by
 * the name it is stored under; a name with no words here is shown as it
 * came. */
const ENDED: Record<string, string> = {
  level_off: "The documents were not read: the agent is off.",
  tag_in_text:
    "The documents were not read: a section holds a mark the agent's request is built with.",
  too_large: "These documents are too long to read in one go.",
  call_failed: COULD_NOT_READ,
  refused: COULD_NOT_READ,
  truncated: COULD_NOT_READ,
  invalid_answer: COULD_NOT_READ,
  documents_changed: "A document was added while the documents were read.",
  level_changed: LEVEL_CHANGED,
  superseded: "The documents were asked for again meanwhile.",
};
export function readingEnded(disposition: string): string {
  return Object.hasOwn(ENDED, disposition)
    ? (ENDED[disposition] as string)
    : disposition;
}

/** Who reads, said before a press, and who read, said beside a reading. The
 * server says which it is: nothing here takes it for one or the other. */
export const WILL_READ: Record<Reader | "none", string> = {
  none: "Nothing reads documents on this copy yet.",
  stand_in:
    "A stand-in reads them. It knows only the made-up documents' wording, and calls no model.",
  model: "A model reads them.",
};
export const HAS_READ: Record<Reader, string> = {
  stand_in:
    "Read by a stand-in that knows only the made-up documents' wording. No model was called.",
  model: "Read by a model.",
};

const MISSING: Record<DocumentKind, string> = {
  declaration: "No declaration is recorded.",
  bylaws: "No bylaws are recorded.",
  rules: "No rules are recorded.",
  insurance_summary: "No insurance summary is recorded.",
  reserve_study: "No reserve study is recorded.",
  amendment: "No amendment is recorded.",
};
export function missingKind(kind: DocumentKind): string {
  return MISSING[kind];
}

export const NEEDS_A_PERSON = "What needs a person";
export const WHAT_THE_PRODUCT_HAS = "What the product has";

// --- A group ---------------------------------------------------------------------------

export const CONFIRM_THIS_GROUP = "Confirm this group";
export const DISMISS = "Dismiss";
export const RECORDED_SINCE =
  "A rule here was recorded after the documents were read.";

/** Where the page itself finds that a group cannot be confirmed, and the
 * server gives no reason. */
export const CANNOT_CONFIRM =
  "This group cannot be confirmed: what it would record is not what stands here. Record each value by hand with Change.";

/** On a row whose form was closed with something typed in it. */
export const TYPED_IS_KEPT =
  "What you typed here is kept, and is not recorded. Open the form again to go on.";

export function dismissedWords(by: string, at: string): string {
  return `Dismissed by ${by} on ${dayOf(at)}.`;
}
export function readBefore(at: string): string {
  return `This was read before ${dayOf(at)}`;
}

// --- What the product has ----------------------------------------------------------------

const SAYS: Record<DocumentKind, string> = {
  declaration: "The declaration says",
  bylaws: "The bylaws say",
  rules: "The rules say",
  insurance_summary: "The insurance summary says",
  reserve_study: "The reserve study says",
  amendment: "The amendment says",
};

export function productWords(line: ProductLine): string {
  const says = SAYS[line.source.document_kind];
  const { read, recorded } = line;
  if (line.fact === "unit_count") {
    const homes = counted(read.number ?? 0, "home", "homes");
    const have = recorded.number ?? 0;
    return have === 0
      ? `${says} ${homes}. No homes are recorded yet.`
      : `${says} ${homes}. ${have} ${have === 1 ? "is" : "are"} recorded here.`;
  }
  const [then, now] =
    line.fact === "state"
      ? [stateName(read.choice ?? ""), stateName(recorded.choice ?? "")]
      : [
          `the fiscal year begins in ${monthName(read.number ?? 0)}`,
          monthName(recorded.number ?? 0),
        ];
  return `${says} ${then}. ${now} is recorded here. This cannot be changed in the product.`;
}

/** Whether a line asks a person to look: a figure that is not the
 * product's. */
export function differs(line: ProductLine): boolean {
  return (
    line.read.number !== line.recorded.number ||
    line.read.choice !== line.recorded.choice
  );
}

// --- What a press came to -----------------------------------------------------------------

export const LOOK_AGAIN = "Look again";
export const UNKNOWN =
  "The result is not known. The sheet has been read again, and nothing of this press shows on it.";
export const UNKNOWN_NOT_READ =
  "The result is not known, and the sheet could not be read again.";
export const DONE_NOT_READ =
  "This was carried out, and the sheet could not be read again.";
export const REFUSED_NOT_READ =
  "Nothing was recorded, and the sheet could not be read again.";
export const DECIDED_MEANWHILE =
  "Somebody confirmed or dismissed this group meanwhile.";
export const STILL_WAITS =
  "Recorded. What the agent proposed for this group still waits: dismiss it.";
export const EARLIER_WAIT =
  "The documents were asked for. Some of what was read before still waits: dismiss it.";

const OF_A_RULE: Record<string, (label: string) => string> = {
  changed_meanwhile: (label) =>
    `Nothing was recorded. ${label} was recorded by somebody meanwhile, and the sheet has been read again.`,
  wrong_kind: (label) =>
    `Nothing was recorded. ${label} cannot have this value.`,
  unknown_source: (label) =>
    `Nothing was recorded. The section given for ${label} is not in these documents.`,
  replaced_source: (label) =>
    `Nothing was recorded. An amendment has replaced the section given for ${label}.`,
  false_quotation: (label) =>
    `Nothing was recorded. The sentence given for ${label} is not a whole sentence of its section.`,
  value_not_quoted: (label) =>
    `Nothing was recorded. The sentence for ${label} does not hold its value.`,
  denial_not_quoted: (label) =>
    `Nothing was recorded. The sentence for ${label} does not say that no rule is set.`,
};

const WHOLE: Record<string, string> = {
  proposal_not_pending: DECIDED_MEANWHILE,
  documents_changed: DOCUMENT_ADDED,
  reading_superseded:
    "The documents were asked for again meanwhile. Nothing was recorded.",
  nothing_to_read: NO_DOCUMENTS,
  already_asked: "The documents are being read already.",
  already_read:
    "These documents were read already, and each group is confirmed or can be.",
};

/** The refusals after which the page is not what the person was shown. */
const READ_AFTER = new Set([
  ...Object.keys(WHOLE),
  "changed_meanwhile",
  "replaced_source",
]);

export function asksForReading(refused: Refused): boolean {
  return refused.code !== undefined && READ_AFTER.has(refused.code);
}

export function refusalWords(refused: Refused): string {
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  const { code, detail } = refused;
  if (code === undefined) {
    return NOT_SAVED;
  }
  if (Object.hasOwn(WHOLE, code)) {
    return WHOLE[code] as string;
  }
  // The detail of a refusal that one rule caused is "<code>: <rule key>".
  const label = labelOf(detail?.split(": ")[1] ?? "") ?? "a rule";
  return OF_A_RULE[code]?.(label) ?? NOT_SAVED;
}

/** A document's day beside its title. */
export function fromDay(day: string): string {
  return dayInWords(day);
}
