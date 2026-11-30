// The lender questionnaires: the list, and beside it the questionnaire the
// address names, with its draft or its answer sheet. The list opens on the
// questionnaires that are not finished, and stands alone, at the full
// width, until the address names one. The form that takes a questionnaire
// in waits behind a button (docs/specs/u4-what-waits-first.md).
//
// A finalized answer sheet ends in a block that names who prepared it, and
// under the sheet stands the record that it was sent to the lender
// (docs/specs/r1-who-checked-and-what-was-sent.md). The product sends
// nothing: a person sends the sheet, and records here that they did.
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { type Association, api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import {
  ANSWER_LABEL,
  ANSWER_SOURCE,
  dueState,
  NOT_FINISHED,
  pillClass,
  QUESTIONNAIRE,
  SENT_HOW,
  SIGNOFF_WORDS,
} from "../states";
import { BETWEEN } from "../things";
import { today } from "../today";
import { makerText, utcDay } from "./packetText";

type Item = components["schemas"]["QuestionnaireItemOut"];
type ItemPage = components["schemas"]["QuestionnairePage"];
type Detail = components["schemas"]["QuestionnaireDetailOut"];
type Draft = components["schemas"]["QuestionnaireDraftOut"];
type DraftAnswer = components["schemas"]["DraftAnswerOut"];
type SheetAnswer = components["schemas"]["SheetAnswerOut"];
type Options = components["schemas"]["QuestionnaireOptionsOut"];
type Month = components["schemas"]["QuestionnaireMonthOut"];
type ReceivePayload =
  components["schemas"]["ReceiveLenderQuestionnairePayload"];
type FinalizePayload =
  components["schemas"]["FinalizeLenderQuestionnairePayload"];
type AnswerPayload = components["schemas"]["FinalizeAnswerPayload"];
type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];
type Sheet = components["schemas"]["QuestionnaireSheetOut"];
type Delivery = components["schemas"]["AnswerSheetDeliveryOut"];
type SentPayload = components["schemas"]["RecordAnswerSheetSentPayload"];
type SentMethod = Delivery["method"];
type Status = Item["status"];
type Label = DraftAnswer["label"];
type Role = StaffUser["role"];
type DraftSource = DraftAnswer["sources"][number];
type Source = DraftSource | SheetAnswer["sources"][number];

const PAGE_SIZE = 50;
// The most associations GET /api/associations gives on one page.
const ASSOCIATIONS_PAGE_SIZE = 200;
// The server's limits, so that a text that cannot be stored is not sent.
const MAX_QUESTIONS = 20;
const MAX_QUESTION_LENGTH = 1000;
const MAX_LENDER_LENGTH = 200;
// The lengths of a lender's contact, as the command holds them.
const MAX_CONTACT_NAME_LENGTH = 200;
const MAX_CONTACT_EMAIL_LENGTH = 320;
const MAX_CONTACT_PHONE_LENGTH = 40;
const MAX_ANSWER_LENGTH = 600;
const MAX_VALUE_LENGTH = 200;

// A questionnaire's state, an answer's label and the mark on a source a
// person must change have their words and their colours in
// `web/src/states.ts`, as the Agents page has
// (docs/specs/u3-one-set-of-words.md). The choices of Status and of Label
// stand in the table's order, and each sends the stored value.
const STATUSES = Object.keys(QUESTIONNAIRE) as Status[];
const LABELS = Object.keys(ANSWER_LABEL) as Label[];

// What the list is filtered by. With no `?status=` the page shows the
// questionnaires that are not finished: those that are new, to decide or in
// need of a person. `all` shows every questionnaire.
type Filter = "waiting" | Status | "all";
// The choices of the Status field, in order. A choice's value is what the
// address holds for it: none for the questionnaires that are not finished.
const FILTERS: readonly Filter[] = ["waiting", ...STATUSES, "all"];

function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : QUESTIONNAIRE[filter].text;
}

// The roles the server lets take a questionnaire in, and finalize one. The
// server decides; these only choose what a person is shown.
const MAY_RECEIVE: readonly Role[] = ["admin", "manager", "accountant"];
const MAY_FINALIZE: readonly Role[] = ["admin", "manager"];
// And record that an answer sheet was sent: the roles that may finalize.
const MAY_RECORD_SENT: readonly Role[] = ["admin", "manager"];

// The sentence a draft holds where an answer was set aside. No finalized
// sheet may hold it.
const PLACEHOLDER = "No usable answer was drafted for this question.";
// How the value `none` reads, so that under a question such as how many
// pets may be kept it is not read as "no pets". What is stored and sent
// stays `none`.
const NO_RULE = "No rule in the documents";
// The reason the draft's proposal is rejected with once a person has
// finalized other answers than the draft's.
const SET_ASIDE_REASON = "finalized with changes";

const NOT_DRAFTED = "Not drafted yet.";
const SET_ASIDE = "The draft was set aside.";
const NO_CLOSED_MONTH =
  "This association has no closed month yet, so nothing can be finalized.";
const RECORDED_SINCE =
  "A document was recorded after this draft was made. Check the answers against it.";
const CHECKED = "I have checked the answers against it";

const UNKNOWN =
  "The result is not known. The questionnaire has been fetched again.";
const UNKNOWN_NOT_FETCHED =
  "The result is not known. The questionnaire could not be fetched again.";
const UNKNOWN_LIST = "The result is not known. The list has been refreshed.";
const UNKNOWN_LIST_NOT_REFRESHED =
  "The result is not known. The list could not be refreshed.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const NOT_FILLED =
  "Choose an association and a home, and give the lender and the date.";
// What a row of the list says of a questionnaire that came with no
// return-by day (docs/specs/w1-when-it-is-due.md).
const NO_DAY_GIVEN = "No day given";
const NO_QUESTIONS = "Give at least one question.";
const TOO_MANY_QUESTIONS = "A questionnaire holds at most 20 questions.";
const QUESTION_TOO_LONG = "A question holds at most 1,000 characters.";

// The record that an answer sheet was sent to the lender
// (docs/specs/r1-who-checked-and-what-was-sent.md). A record is a person's
// word: the sentence says so wherever the record stands, for every reader.
// It is a sentence of this page and no state: plain words, no pill and no
// alert.
const SENT_NOTE =
  "What stands here is what the person named recorded. The product sent nothing to the lender.";
const SENT_BEFORE_FINALIZED = "That day is before the sheet was finalized.";
const RECORDED = "Recorded.";
// The server's limit of the text that says whom a sheet was sent to.
const MAX_SENT_TO_LENGTH = 200;
// The four ways a sheet is sent, in the order of the one table of their
// words (`web/src/states.ts`): each choice sends the stored value.
const SENT_METHODS = Object.keys(SENT_HOW) as SentMethod[];

// What a 409 says, by the command's error code.
const REFUSALS: Record<string, string> = {
  already_finalized: "This questionnaire is already finalized.",
  period_open: "That month is not closed.",
  placeholder_left: "Answer every question the draft could not.",
  replaced_source: "A cited section has been replaced. Change that answer.",
  figure_changed: "A figure has changed since the draft. Change that answer.",
};

// Why an answer of a draft was set aside, by the rule it broke.
const RULE_TEXT: Record<string, string> = {
  missing_answer: "The draft gave no answer.",
  text_length: "Its sentence or its value was empty or too long.",
  malformed_source: "One of its sources was incomplete.",
  unknown_document: "It cited a document that was not given.",
  unknown_section: "It cited a section its document does not have.",
  unknown_figure: "It cited a figure that is not on the data sheet.",
  replaced_section: "It cited a section that has been replaced.",
  uncited_value: "It gave a value and no source.",
  source_without_value: "It gave a source and no value.",
};

/** How a command request ended. */
type Answer =
  | { kind: "executed" }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed or timed out, so the command may
  // or may not have been carried out.
  | { kind: "unknown" };

type Received =
  | { kind: "executed"; questionnaireId: string }
  | Exclude<Answer, { kind: "executed" }>;

function refusalText(status: number, errorCode: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 409 && errorCode !== undefined) {
    return REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

async function postReceipt(
  key: string,
  payload: ReceivePayload,
): Promise<Received> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/receive_lender_questionnaire",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed", questionnaireId: data.result.questionnaire_id }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postFinalize(
  key: string,
  payload: FinalizePayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/finalize_lender_questionnaire",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postApproval(
  key: string,
  payload: ApprovePayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/approve_proposal",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postRejection(
  key: string,
  payload: RejectPayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/reject_proposal",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postSent(key: string, payload: SentPayload): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/record_answer_sheet_sent",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

/** What a refusal of the record that a sheet was sent says: the page's
 * own words for a role that may not, the one sentence of a day before the
 * sheet was finalized, and the page's words for any other refusal. */
function sentRefusalText(
  status: number,
  errorCode: string | undefined,
): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  return errorCode === "sent_before_finalized"
    ? SENT_BEFORE_FINALIZED
    : NOT_SAVED;
}

/**
 * The mark of a questionnaire that is not finished past its return-by day
 * (docs/specs/w1-when-it-is-due.md): the amber pill `web/src/states.ts`
 * gives, where the reader's own day `on` is after the day. Nothing is
 * drawn on the day itself, for a questionnaire with no day and for a
 * finalized one.
 */
function OverdueMark({
  day,
  on,
  waits,
}: {
  day: string | null;
  on: string;
  waits: boolean;
}) {
  const mark = dueState(day, on, waits);
  if (mark === null) {
    return null;
  }
  return <span className={pillClass(mark)}>{mark.text}</span>;
}

/**
 * A text as it is sent: without a NUL character, which a command that is
 * sent one fails on, and without the white space around it.
 */
function clean(text: string): string {
  return text.split("\u0000").join("").trim();
}

/** The questions of a pasted text: its lines, without the empty ones. */
function questionLines(text: string): string[] {
  return text
    .split("\n")
    .map(clean)
    .filter((line) => line !== "");
}

/** Why these questions cannot be sent, or null when they can. */
function whyNotQuestions(questions: string[]): string | null {
  if (questions.length === 0) {
    return NO_QUESTIONS;
  }
  if (questions.length > MAX_QUESTIONS) {
    return TOO_MANY_QUESTIONS;
  }
  // Counted as the server counts: by character, not by UTF-16 unit.
  if (questions.some((one) => [...one].length > MAX_QUESTION_LENGTH)) {
    return QUESTION_TOO_LONG;
  }
  return null;
}

/** A value as a person reads it. */
function shownValue(value: string): string {
  return value === "none" ? NO_RULE : value;
}

/** The choice an address holds. Any value that is no choice is ignored:
 * `waiting` is what the page shows with no status, and is no value of the
 * address. */
function filterOf(value: string | null): Filter {
  if (value === "all") {
    return "all";
  }
  return STATUSES.find((status) => status === value) ?? "waiting";
}

/** Whether a source of a draft can no longer be cited: a section that has
 * been replaced since, or a figure the data sheet now gives another value
 * for. */
function noLongerHolds(source: DraftSource): boolean {
  return source.kind === "section" ? source.replaced : source.changed;
}

function sourceKey(source: Source): string {
  return source.kind === "section"
    ? `section ${source.document_id} ${source.number}`
    : `figure ${source.figure}`;
}

type SourcesProps = { associationId: string; sources: Source[] };

/** What an answer rests on: a section as a link to it on the documents
 * page, a figure as its text and its value. Each is listed once. */
function Sources({ associationId, sources }: SourcesProps) {
  const listed = new Map<string, Source>();
  for (const source of sources) {
    if (!listed.has(sourceKey(source))) {
      listed.set(sourceKey(source), source);
    }
  }
  if (listed.size === 0) {
    return null;
  }
  return (
    <ul className="answer-sources">
      {[...listed].map(([key, source]) =>
        source.kind === "section" ? (
          <li key={key}>
            {"replaced" in source && source.replaced && (
              <>
                <span
                  className={`replaced ${pillClass(ANSWER_SOURCE.replaced)}`}
                >
                  {ANSWER_SOURCE.replaced.text}
                </span>{" "}
              </>
            )}
            <Link
              to={`/associations/${associationId}/documents/${source.document_id}#s-${source.number}`}
            >
              {source.title}, {source.number} {source.heading}
            </Link>
          </li>
        ) : (
          <li key={key}>
            <span className="figure-text">{source.text}</span>:{" "}
            <span className="figure-value">{source.value}</span>
            {"changed" in source && source.changed && (
              <>
                {" "}
                <span className={`changed ${pillClass(ANSWER_SOURCE.changed)}`}>
                  {ANSWER_SOURCE.changed.text}
                </span>
              </>
            )}
          </li>
        ),
      )}
    </ul>
  );
}

type AnswerTextProps = { label: Label; answer: string; value: string | null };

/** An answer as it reads: its label in words, its sentence and its value.
 * Each is text and is shown as text: nothing here ever sets HTML. */
function AnswerText({ label, answer, value }: AnswerTextProps) {
  return (
    <>
      <p className={`answer-label ${pillClass(ANSWER_LABEL[label])}`}>
        {ANSWER_LABEL[label].text}
      </p>
      <p className="answer-sentence">{answer}</p>
      {value !== null && (
        <p className="answer-value">
          Value: <span className="value">{shownValue(value)}</span>
        </p>
      )}
    </>
  );
}

/** What stands in place of a label where the draft's answer was set aside:
 * the placeholder's sentence and the rule the answer broke. */
function Unusable({ rule }: { rule: string }) {
  return (
    <p className="unusable">
      {PLACEHOLDER}{" "}
      <span className="unusable-rule">{RULE_TEXT[rule] ?? rule}</span>
    </p>
  );
}

function Question({ number, text }: { number: number; text: string }) {
  return (
    <p className="question">
      <span className="question-number">{number}.</span> {text}
    </p>
  );
}

type AnswerListProps = {
  questionnaire: Detail;
  /** The answers to show under the questions, or none. */
  answers: (DraftAnswer | SheetAnswer)[];
  /** The questions a draft could not answer, with the rule each broke. */
  unusable: Draft["unusable"];
};

/** The questions, each with its number, and under each its answer: for a
 * person who can change nothing, and for a finalized sheet. */
function AnswerList({ questionnaire, answers, unusable }: AnswerListProps) {
  return (
    <ol className="answers">
      {questionnaire.questions.map((question, index) => {
        const number = index + 1;
        const answer = answers.find((one) => one.question === number);
        const rule = unusable.find((one) => one.question === number)?.rule;
        return (
          // The questions of a questionnaire are never reordered.
          <li className="answer" key={number}>
            <Question number={number} text={question} />
            {rule !== undefined && <Unusable rule={rule} />}
            {rule === undefined && answer !== undefined && (
              <>
                <AnswerText
                  label={answer.label}
                  answer={answer.answer}
                  value={answer.value}
                />
                <Sources
                  associationId={questionnaire.association.id}
                  sources={answer.sources}
                />
              </>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/** One answer as a person is filling it in. */
type Edit = {
  label: Label;
  sentence: string;
  value: string;
  /** Whether its fields are shown. */
  open: boolean;
};

const EMPTY: Edit = {
  label: "not_found",
  sentence: "",
  value: "",
  open: true,
};

/** An answer as it would be sent: a "Not found" answer has no value. */
function asSent(edit: Edit): AnswerTextProps {
  const value = clean(edit.value);
  return {
    label: edit.label,
    answer: clean(edit.sentence),
    value: edit.label === "not_found" || value === "" ? null : value,
  };
}

/** The draft a person starts from: its answers, and the proposal they are
 * in. */
type Basis = {
  draft: Draft;
  proposalId: string;
  answers: DraftAnswer[];
  /** Whether the proposal still waits for a person. */
  pending: boolean;
};

/** The answer a person starts with for a question: the draft's, or an
 * empty one where there is no draft or the draft's was set aside. */
function startingEdit(basis: Basis | null, number: number): Edit {
  const drafted = basis?.answers.find((one) => one.question === number);
  const setAside = basis?.draft.unusable.some((one) => one.question === number);
  if (drafted === undefined || setAside || drafted.answer === PLACEHOLDER) {
    return EMPTY;
  }
  return {
    label: drafted.label,
    sentence: drafted.answer,
    value: drafted.value ?? "",
    open: false,
  };
}

type EditorProps = {
  questionnaire: Detail;
  /** The draft to start from, or null to start from empty answers. */
  basis: Basis | null;
  /** The association's closed months, newest first: offered when there is
   * no draft, whose month the answers would otherwise be of. */
  months: Month[];
  /** Nothing may be sent just now. */
  blocked: boolean;
  onApprove: (payload: ApprovePayload) => void;
  /** Finalize with these answers, and then, with a payload for it, reject
   * the draft's proposal. */
  onFinalize: (payload: FinalizePayload, reject: RejectPayload | null) => void;
};

/** The answers a person may change, and the buttons that finalize. */
function Editor({
  questionnaire,
  basis,
  months,
  blocked,
  onApprove,
  onFinalize,
}: EditorProps) {
  const [edits, setEdits] = useState<Edit[]>(() =>
    questionnaire.questions.map((_question, index) =>
      startingEdit(basis, index + 1),
    ),
  );
  // The month chosen by hand; until one is, the newest closed month.
  const [month, setMonth] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);

  function change(index: number, part: Partial<Edit>) {
    setEdits((current) =>
      current.map((edit, at) => (at === index ? { ...edit, ...part } : edit)),
    );
  }

  const rows = questionnaire.questions.map((question, index) => {
    const number = index + 1;
    const edit = edits[index] ?? EMPTY;
    const drafted = basis?.answers.find((one) => one.question === number);
    const rule = basis?.draft.unusable.find(
      (one) => one.question === number,
    )?.rule;
    const sent = asSent(edit);
    return {
      number,
      question,
      edit,
      drafted,
      rule,
      sent,
      // An answer counts as changed when its label, its sentence or its
      // value differs from the draft's.
      changed:
        drafted !== undefined &&
        (sent.label !== drafted.label ||
          sent.answer !== drafted.answer ||
          sent.value !== drafted.value),
      // It cites a section that is now replaced or a figure that has
      // changed: it must be changed, and is sent without that source.
      outdated: drafted?.sources.some(noLongerHolds) ?? false,
      unfinished:
        sent.answer === "" ||
        sent.answer === PLACEHOLDER ||
        (sent.label !== "not_found" && sent.value === null),
    };
  });

  const pending = basis?.pending ?? false;
  const recordedSince =
    pending && (basis?.draft.documents_recorded_since ?? false);
  const asDrafted =
    basis !== null &&
    pending &&
    basis.draft.unusable.length === 0 &&
    !recordedSince &&
    rows.every((row) => !row.changed && !row.outdated);
  // The month the figures are of: the draft's, or else the one chosen, as
  // long as it is still offered, or else the newest.
  const chosenMonth = months.find((option) => option.label === month);
  const asOfLabel =
    basis === null
      ? (chosenMonth ?? months[0])?.label
      : basis.draft.as_of.label;

  // What still keeps the answers from being finalized.
  const waits: string[] = [];
  if (rows.some((row) => row.unfinished)) {
    waits.push(
      "Give every answer a sentence, and a value unless it is Not found.",
    );
  }
  if (rows.some((row) => row.outdated && !row.changed)) {
    waits.push(
      "Change each answer that cites a replaced section or a changed figure.",
    );
  }
  if (recordedSince && !checked) {
    waits.push("Tick the box once the answers are checked.");
  }

  function finalize() {
    if (asOfLabel === undefined) {
      return;
    }
    const answers: AnswerPayload[] = rows.map((row) => ({
      question: row.number,
      ...row.sent,
      // An answer keeps the draft's sources, but for a replaced section
      // and a changed figure; one that is now "Not found" has none.
      sources:
        row.sent.label === "not_found" || row.drafted === undefined
          ? []
          : row.drafted.sources
              .filter((source) => !noLongerHolds(source))
              .map((source) =>
                source.kind === "section"
                  ? {
                      kind: "section" as const,
                      document_id: source.document_id,
                      section: source.number,
                    }
                  : {
                      kind: "figure" as const,
                      figure: source.figure,
                      value: source.value,
                    },
              ),
    }));
    onFinalize(
      { questionnaire_id: questionnaire.id, as_of: asOfLabel, answers },
      basis !== null && pending
        ? { proposal_id: basis.proposalId, reason: SET_ASIDE_REASON }
        : null,
    );
  }

  return (
    <>
      {basis === null ? (
        <div className="filters">
          <label>
            Figures as of
            <select
              value={asOfLabel ?? ""}
              onChange={(event) => setMonth(event.target.value)}
            >
              {months.map((option) => (
                // The month's last day in words; the value is the month.
                <option key={option.label} value={option.label}>
                  {dayInWords(option.last_day)}
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : (
        <p className="figures-as-of">
          Figures as of {dayInWords(basis.draft.as_of.last_day)}
        </p>
      )}
      <ol className="answers">
        {rows.map((row, index) => (
          // The questions of a questionnaire are never reordered.
          <li className="answer" key={row.number}>
            <Question number={row.number} text={row.question} />
            {row.rule !== undefined && <Unusable rule={row.rule} />}
            {row.edit.open ? (
              <div className="answer-fields">
                <label>
                  Label
                  <select
                    value={row.edit.label}
                    onChange={(event) =>
                      change(index, { label: event.target.value as Label })
                    }
                  >
                    {LABELS.map((label) => (
                      <option key={label} value={label}>
                        {ANSWER_LABEL[label].text}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Answer
                  <textarea
                    rows={3}
                    maxLength={MAX_ANSWER_LENGTH}
                    value={row.edit.sentence}
                    onChange={(event) =>
                      change(index, { sentence: event.target.value })
                    }
                  />
                </label>
                <label>
                  Value
                  <input
                    type="text"
                    maxLength={MAX_VALUE_LENGTH}
                    // A "Not found" answer has no value.
                    disabled={row.edit.label === "not_found"}
                    value={row.edit.label === "not_found" ? "" : row.edit.value}
                    onChange={(event) =>
                      change(index, { value: event.target.value })
                    }
                  />
                </label>
                {row.sent.value === "none" && (
                  <p className="value-reading">Reads: {NO_RULE}</p>
                )}
                {row.drafted !== undefined && row.rule === undefined && (
                  <button
                    type="button"
                    onClick={() =>
                      change(index, startingEdit(basis, row.number))
                    }
                  >
                    Undo
                  </button>
                )}
              </div>
            ) : (
              <AnswerText {...row.sent} />
            )}
            {row.drafted !== undefined && row.sent.label !== "not_found" && (
              <Sources
                associationId={questionnaire.association.id}
                sources={row.drafted.sources}
              />
            )}
            {/* Under what the answer rests on: the answer is read first. */}
            {!row.edit.open && (
              <button
                type="button"
                onClick={() => change(index, { open: true })}
              >
                Change
              </button>
            )}
          </li>
        ))}
      </ol>
      {recordedSince && (
        <div className="recorded-since">
          <p>{RECORDED_SINCE}</p>
          <label>
            <input
              type="checkbox"
              checked={checked}
              onChange={(event) => setChecked(event.target.checked)}
            />{" "}
            {CHECKED}
          </label>
        </div>
      )}
      <div className="decision">
        {asDrafted && basis !== null ? (
          <button
            type="button"
            className="primary"
            disabled={blocked}
            onClick={() => onApprove({ proposal_id: basis.proposalId })}
          >
            Finalize as drafted
          </button>
        ) : (
          <button
            type="button"
            className="primary"
            disabled={blocked || waits.length > 0 || asOfLabel === undefined}
            onClick={finalize}
          >
            {pending ? "Finalize with changes" : "Finalize"}
          </button>
        )}
        {!asDrafted && waits.length > 0 && (
          <p className="status finalize-waits">{waits.join(" ")}</p>
        )}
      </div>
    </>
  );
}

// --- The record that an answer sheet was sent ----------------------------------

/** How a sheet was sent and to whom: "By email, to Larkmoor Home Loans".
 * To whom is a text a person typed, and is shown as text. */
function howAndToWhom(delivery: Delivery): string {
  return `${SENT_HOW[delivery.method]}, to ${delivery.sent_to}`;
}

/** Who recorded an entry, by the label the answer sends, and the UTC day
 * of the time its row was stored, in words, taken as the page takes the
 * day a sheet was finalized. A record typed months after the day it names
 * does not read like one typed that day. */
function recordedBy(delivery: Delivery): string {
  return `Recorded by ${makerText(delivery.recorded_by)} on ${dayInWords(
    utcDay(delivery.recorded_at),
  )}`;
}

/** What **Sent to** starts as: the parts of the lender's contact that are
 * set, joined by a comma and a space and cut to what the command takes,
 * and nothing for a questionnaire that came with no contact. The cut is
 * made between two characters and never inside one, and leaves no more
 * than the field itself takes, which counts by UTF-16 unit: for a text of
 * the usual letters that is its first 200 characters. */
function startingSentTo(contactLines: string[]): string {
  let text = "";
  for (const character of contactLines.join(", ")) {
    if (text.length + character.length > MAX_SENT_TO_LENGTH) {
      break;
    }
    text += character;
  }
  return text;
}

type SentFormProps = {
  sheetId: string;
  user: StaffUser;
  /** What **Sent to** holds when the form opens. */
  startsAs: string;
  /** Fetches the questionnaire again, and not the list: the record leaves
   * the questionnaire's status as it was. Resolves to whether it was
   * fetched. */
  onRefresh: () => Promise<boolean>;
  /** Closes the form once the record was carried out. */
  onRecorded: () => void;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
};

/** The form that records that a sheet was sent. It is drawn only while it
 * is open, and keeps nothing once it is closed. */
function SentForm({
  sheetId,
  user,
  startsAs,
  onRefresh,
  onRecorded,
  onCancel,
}: SentFormProps) {
  // The form's first field: the keyboard's place is put there when the
  // form opens.
  const first = useRef<HTMLInputElement>(null);
  const toWhom = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  // The day starts empty. The reader's own day is not put there: the day
  // a sheet was finalized is a UTC day, and the reader's day can be the
  // day before it.
  const [sentOn, setSentOn] = useState("");
  const [method, setMethod] = useState<SentMethod>("email");
  const [sentTo, setSentTo] = useState(startsAs);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the questionnaire has not been
  // fetched again since. Until it has, nothing more is sent.
  const [stale, setStale] = useState(false);
  const blocked = busy || stale;

  /** Stays blocked until the questionnaire has really been fetched again. */
  async function refreshAfterNoAnswer() {
    const refreshed = await onRefresh();
    setMessage(refreshed ? UNKNOWN : UNKNOWN_NOT_FETCHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await refreshAfterNoAnswer();
    setBusy(false);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (blocked) {
      return;
    }
    // A required field left empty sends nothing: the keyboard's place is
    // put in it.
    const to = clean(sentTo);
    if (sentOn === "") {
      first.current?.focus();
      return;
    }
    if (to === "") {
      toWhom.current?.focus();
      return;
    }
    const payload: SentPayload = {
      answer_sheet_id: sheetId,
      sent_on: sentOn,
      method,
      sent_to: to,
    };
    setBusy(true);
    setMessage(null);
    // The scope of a key is the user, the command and the sheet, so an
    // unchanged form sent again goes out under the key it had, and a
    // changed one under a new key.
    const key = keyFor(
      { userId: user.id, command: "record_answer_sheet_sent", rowId: sheetId },
      payload,
    );
    const answer = await postSent(key, payload);
    if (answer.kind === "executed") {
      // The questionnaire alone is read again, and the form closes and
      // keeps nothing. Nothing that waits has changed.
      await onRefresh();
      onRecorded();
      return;
    }
    if (answer.kind === "unknown") {
      await refreshAfterNoAnswer();
    } else {
      // The form stays as it was typed.
      setMessage(sentRefusalText(answer.status, answer.errorCode));
    }
    setBusy(false);
  }

  return (
    <form className="signoff-form" onSubmit={submit}>
      <label>
        Sent on
        <input
          ref={first}
          type="date"
          required
          value={sentOn}
          onChange={(event) => setSentOn(event.target.value)}
        />
      </label>
      <label>
        How
        <select
          value={method}
          onChange={(event) => setMethod(event.target.value as SentMethod)}
        >
          {SENT_METHODS.map((way) => (
            <option key={way} value={way}>
              {SENT_HOW[way]}
            </option>
          ))}
        </select>
      </label>
      <label>
        Sent to
        <input
          ref={toWhom}
          type="text"
          required
          maxLength={MAX_SENT_TO_LENGTH}
          value={sentTo}
          onChange={(event) => setSentTo(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          Record
        </button>
        {/* Not while the form sends, nor while a result is not known. */}
        <button
          type="button"
          className="quiet"
          disabled={blocked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
          {stale && (
            <button type="button" disabled={busy} onClick={refreshAgain}>
              Fetch the questionnaire again
            </button>
          )}
        </p>
      )}
    </form>
  );
}

type SheetSentProps = {
  sheet: Sheet;
  /** The parts of the lender's contact that are set, in their order. */
  contactLines: string[];
  user: StaffUser | null;
  onRefresh: () => Promise<boolean>;
};

/**
 * What was recorded of a finalized sheet as sent to the lender: the
 * record that stands, which is the row recorded last and the first the
 * server sends, and each earlier row in a quiet line. It stands after the
 * button "Print", outside the sheet, and nothing of it is printed: the
 * sheet is printed to be sent.
 *
 * Every state here is plain words, and none is a pill: the product does
 * not know that a person must act, and "Not sent" says only that nobody
 * recorded it here.
 */
function SheetSent({ sheet, contactLines, user, onRefresh }: SheetSentProps) {
  // Whether the form is open. It opens by its button, in the button's
  // place, and when it closes the keyboard's place is put on that button.
  const [open, setOpen] = useState(false);
  // Whether a record was just carried out from this page.
  const [recorded, setRecorded] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open) {
      opener.current?.focus();
    }
    wasOpen.current = open;
  }, [open]);
  const [stands, ...earlier] = sheet.deliveries;

  return (
    <div className="sheet-sent">
      <h3>Sent to the lender</h3>
      <p className="signoff-note">{SENT_NOTE}</p>
      {stands === undefined ? (
        <p className="signoff-none">{SIGNOFF_WORDS.not_sent}</p>
      ) : (
        <div className="signoff-record">
          <p className="signoff-day">{dayInWords(stands.sent_on)}</p>
          <p className="signoff-how">{howAndToWhom(stands)}</p>
          <p className="signoff-by">{recordedBy(stands)}</p>
        </div>
      )}
      {earlier.map((delivery) => (
        <p key={delivery.id} className="signoff-earlier">
          {[
            `${SIGNOFF_WORDS.earlier}: ${dayInWords(delivery.sent_on)}`,
            howAndToWhom(delivery),
            recordedBy(delivery),
          ].join(BETWEEN)}
        </p>
      ))}
      {recorded && (
        <p className="signoff-done" role="status">
          {RECORDED}
        </p>
      )}
      {user !== null &&
        MAY_RECORD_SENT.includes(user.role) &&
        (open ? (
          <SentForm
            sheetId={sheet.id}
            user={user}
            startsAs={startingSentTo(contactLines)}
            onRefresh={onRefresh}
            onRecorded={() => {
              setRecorded(true);
              setOpen(false);
            }}
            onCancel={() => setOpen(false)}
          />
        ) : (
          <button
            type="button"
            ref={opener}
            onClick={() => {
              setRecorded(false);
              setOpen(true);
            }}
          >
            Record that it was sent
          </button>
        ))}
    </div>
  );
}

type ViewProps = {
  questionnaireId: string;
  user: StaffUser | null;
  /** Called when a questionnaire's status has changed. */
  onChanged: () => Promise<unknown>;
};

function QuestionnaireView({ questionnaireId, user, onChanged }: ViewProps) {
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the questionnaire has not been
  // fetched again since. Until it has, nothing more is sent for it.
  const [stale, setStale] = useState(false);
  const blocked = busy || stale;

  const questionnaire = useQuery({
    queryKey: ["lender-questionnaire", questionnaireId],
    queryFn: async (): Promise<Detail | null> => {
      const { data, response } = await api.GET(
        "/api/lender-questionnaires/{questionnaire_id}",
        { params: { path: { questionnaire_id: questionnaireId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        return null;
      }
      throw new Error(`GET lender questionnaire answered ${response.status}`);
    },
  });
  const shown = questionnaire.data ?? null;
  const draft = shown?.draft ?? null;
  const proposal = draft?.proposal ?? null;
  const mayFinalize = user !== null && MAY_FINALIZE.includes(user.role);
  // With no draft to start from, a person chooses the month themselves.
  const choosesMonth =
    shown !== null &&
    shown.status !== "finalized" &&
    proposal === null &&
    mayFinalize;
  const associationId = shown?.association.id;

  const options = useQuery({
    queryKey: ["questionnaire-options", associationId],
    enabled: choosesMonth && associationId !== undefined,
    queryFn: async (): Promise<Options> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/questionnaire-options",
        { params: { path: { association_id: associationId ?? "" } } },
      );
      if (!data) {
        throw new Error(
          `GET questionnaire options answered ${response.status}`,
        );
      }
      return data;
    },
  });

  /** Fetch the questionnaire again, and the list when its status is not
   * what it was; resolves to whether the questionnaire was fetched. */
  async function refresh(): Promise<boolean> {
    const before = questionnaire.data?.status;
    const result = await questionnaire.refetch();
    if (result.isError) {
      return false;
    }
    if (result.data?.status !== before) {
      await onChanged();
    }
    return true;
  }

  /** Stays blocked until the questionnaire has really been fetched again. */
  async function refreshAfterNoAnswer() {
    const refreshed = await refresh();
    setMessage(refreshed ? UNKNOWN : UNKNOWN_NOT_FETCHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await refreshAfterNoAnswer();
    setBusy(false);
  }

  /** Send one command, and once it is carried out, what follows it. */
  async function send(
    post: () => Promise<Answer>,
    then?: () => Promise<unknown>,
  ) {
    if (blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const answer = await post();
    if (answer.kind === "executed") {
      await then?.();
      await refresh();
    } else if (answer.kind === "unknown") {
      // Still busy, so nothing can be sent while the questionnaire is
      // fetched, and what would have followed is not sent at all.
      await refreshAfterNoAnswer();
    } else {
      setMessage(refusalText(answer.status, answer.errorCode));
      // Whatever was refused, show the questionnaire as it is now: after
      // `replaced_source` or `figure_changed` that marks the section or
      // the figure in question.
      await refresh();
    }
    setBusy(false);
  }

  if (questionnaire.isPending) {
    return <p className="status">Loading the questionnaire…</p>;
  }
  if (questionnaire.data === undefined) {
    return (
      <p className="error" role="alert">
        Could not load the questionnaire.{" "}
        <button type="button" onClick={() => questionnaire.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  if (shown === null) {
    return <p className="status">No such questionnaire.</p>;
  }
  const sheet = shown.answer_sheet;

  // The scope of a key is the user, the command and the questionnaire, so
  // the three calls never share a key, and the same call sent again goes
  // out under the key it had.
  function scope(person: StaffUser, command: string) {
    return { userId: person.id, command, rowId: questionnaireId };
  }

  function approve(person: StaffUser, payload: ApprovePayload) {
    return send(() =>
      postApproval(keyFor(scope(person, "approve_proposal"), payload), payload),
    );
  }

  function finalize(
    person: StaffUser,
    payload: FinalizePayload,
    reject: RejectPayload | null,
  ) {
    return send(
      () =>
        postFinalize(
          keyFor(scope(person, "finalize_lender_questionnaire"), payload),
          payload,
        ),
      // The questionnaire is finalized whatever comes of this second call:
      // a proposal it leaves pending can only end `already_finalized`.
      reject === null
        ? undefined
        : () =>
            postRejection(
              keyFor(scope(person, "reject_proposal"), reject),
              reject,
            ),
    );
  }

  const head = (
    <>
      {/* A lender's name is text and is shown as text. */}
      <h2>{shown.lender_name}</h2>
      <dl className="questionnaire-head">
        <dt>Association</dt>
        <dd>{shown.association.name}</dd>
        <dt>Home</dt>
        <dd>{shown.unit.label}</dd>
        <dt>Received</dt>
        <dd>{dayInWords(shown.received_date)}</dd>
        <dt>Status</dt>
        <dd className={pillClass(QUESTIONNAIRE[shown.status])}>
          {QUESTIONNAIRE[shown.status].text}
        </dd>
      </dl>
    </>
  );
  // The return-by day and the lender's contact, in an element of their
  // own (docs/specs/w1-when-it-is-due.md). They are no part of the head
  // the answer sheet shares, stand on no sheet and are not printed. A
  // contact's name, its email address and its phone number are text and
  // are shown as text, character for character: the address is no link.
  // The mark is of the reader's own day, and a finalized questionnaire
  // carries none.
  const waits = shown.status !== "finalized";
  // The lines of the contact that are there, each under the name of its
  // part: the name, the email address and the phone number, in that order.
  const contact = (
    [
      ["name", shown.contact.name],
      ["email", shown.contact.email],
      ["phone", shown.contact.phone],
    ] as const
  ).flatMap(([part, line]) => (line === null ? [] : [{ part, line }]));
  const returnBy = (
    <dl className="questionnaire-return">
      <dt>Return by</dt>
      <dd>
        {shown.return_by === null ? (
          "No return-by day was given."
        ) : (
          <>
            {dayInWords(shown.return_by)}{" "}
            <OverdueMark day={shown.return_by} on={today()} waits={waits} />
          </>
        )}
      </dd>
      <dt>Lender's contact</dt>
      <dd>
        {contact.length === 0
          ? "No contact was given."
          : contact.map(({ part, line }) => (
              <span key={part} className="contact-line">
                {line}
              </span>
            ))}
      </dd>
    </dl>
  );
  const notice = message !== null && (
    <p className="error decision-message" role="alert">
      {message}
      {stale && (
        <button type="button" disabled={busy} onClick={refreshAgain}>
          Fetch the questionnaire again
        </button>
      )}
    </p>
  );

  if (sheet !== null) {
    return (
      <>
        {/* Before the sheet and outside it: the person who is to send the
            sheet reads first whom it goes to. */}
        {returnBy}
        <div className="answer-sheet">
          {head}
          {/* The UTC day of the finalizing, in words: a sheet reads the
              same for every reader, and the page shows no time of day. */}
          <p className="finalized-line">
            Finalized {dayInWords(utcDay(sheet.finalized_at))} by{" "}
            {sheet.finalized_by.label ??
              (sheet.finalized_by.type === "system"
                ? "the system"
                : "an agent")}
          </p>
          <p className="figures-as-of">
            Figures as of {dayInWords(sheet.as_of.last_day)}
          </p>
          <AnswerList
            questionnaire={shown}
            answers={sheet.answers}
            unusable={[]}
          />
          {/* The sheet ends in the block that names who prepared it: the
              label of the person who finalized, the management company's
              name and the UTC day the sheet was finalized, each as the
              reading sent it. It holds no title, no phone number, no
              address and no statement of any kind, and is printed with
              the sheet. */}
          <div className="preparer">
            <h3>Prepared by</h3>
            <p>{makerText(sheet.finalized_by)}</p>
            <p>{sheet.company_name}</p>
            <p>Completed on {dayInWords(utcDay(sheet.finalized_at))}</p>
          </div>
        </div>
        <button
          type="button"
          className="print-button"
          onClick={() => window.print()}
        >
          Print
        </button>
        {notice}
        {/* After the button and outside the sheet: what was recorded of
            the sheet as sent. Recording it reads the questionnaire again
            and not the list, since the status stays as it was, so the
            count of what waits is not asked again either. */}
        <SheetSent
          key={sheet.id}
          sheet={sheet}
          contactLines={contact.map(({ line }) => line)}
          user={user}
          onRefresh={refresh}
        />
      </>
    );
  }

  const basis: Basis | null =
    draft !== null && proposal !== null
      ? {
          draft,
          proposalId: proposal.id,
          answers: proposal.answers,
          pending: shown.status === "drafted",
        }
      : null;

  return (
    <>
      {head}
      {returnBy}
      {draft === null && <p className="status">{NOT_DRAFTED}</p>}
      {draft !== null && proposal === null && (
        // A reason is text and is shown as text.
        <p className="needs-person">
          {QUESTIONNAIRE.needs_person.text}:{" "}
          <span className="draft-reason">
            {draft.reason ?? "no reason was recorded"}
          </span>
        </p>
      )}
      {basis !== null && !basis.pending && (
        <p className="status">{SET_ASIDE}</p>
      )}
      {answers()}
      {notice}
    </>
  );

  function answers() {
    if (shown === null) {
      return null;
    }
    if (user === null || !mayFinalize) {
      // For a person who can change nothing: the questions, and the
      // draft's answers when there are any.
      return (
        <>
          {basis !== null && (
            <p className="figures-as-of">
              Figures as of {dayInWords(basis.draft.as_of.last_day)}
            </p>
          )}
          <AnswerList
            questionnaire={shown}
            answers={basis?.answers ?? []}
            unusable={basis?.draft.unusable ?? []}
          />
          {basis?.pending && basis.draft.documents_recorded_since && (
            <p className="recorded-since">{RECORDED_SINCE}</p>
          )}
        </>
      );
    }
    if (basis === null) {
      if (options.data === undefined) {
        if (options.isFetching) {
          return <p className="status">Loading the closed months…</p>;
        }
        return (
          <p className="error" role="alert">
            Could not load the closed months.{" "}
            <button type="button" onClick={() => options.refetch()}>
              Try again
            </button>
          </p>
        );
      }
      if (options.data.closed_months.length === 0) {
        return (
          <>
            <p className="status">{NO_CLOSED_MONTH}</p>
            <AnswerList questionnaire={shown} answers={[]} unusable={[]} />
          </>
        );
      }
    }
    return (
      // The answers a person has typed stay while the questionnaire is
      // fetched again; another draft starts again from its own.
      <Editor
        key={basis?.proposalId ?? "by-hand"}
        questionnaire={shown}
        basis={basis}
        months={options.data?.closed_months ?? []}
        blocked={blocked}
        onApprove={(payload) => approve(user, payload)}
        onFinalize={(payload, reject) => finalize(user, payload, reject)}
      />
    );
  }
}

type FormProps = {
  user: StaffUser;
  /** Closes the form and shows the questionnaire that was just taken in. */
  onReceived: (questionnaireId: string) => Promise<unknown>;
  /** Fetches the list again; resolves to whether that worked. */
  onRefresh: () => Promise<boolean>;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
};

/** The form that takes a lender's questions in for one home. It is drawn
 * only while it is open: it asks the associations when it opens, and keeps
 * nothing once it is closed. */
function NewQuestionnaire({
  user,
  onReceived,
  onRefresh,
  onCancel,
}: FormProps) {
  // The form's first field: the keyboard's place is put there when the
  // form opens.
  const first = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const [associationId, setAssociationId] = useState("");
  const [unitId, setUnitId] = useState("");
  const [lender, setLender] = useState("");
  const [received, setReceived] = useState("");
  // The four that are optional (docs/specs/w1-when-it-is-due.md): the day
  // the lender asks for the answers by, and the lender's contact. Each
  // stands alone, and an empty one is not sent.
  const [returnBy, setReturnBy] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [text, setText] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the list has not been fetched again
  // since. Until it has, nothing more is sent.
  const [stale, setStale] = useState(false);
  const blocked = busy || stale;

  // Every association of the company: each page of 200, until there is no
  // next one.
  const associations = useQuery({
    queryKey: ["questionnaire-associations"],
    queryFn: async (): Promise<Association[]> => {
      const all: Association[] = [];
      let cursor: string | undefined;
      do {
        const { data, response } = await api.GET("/api/associations", {
          params: { query: { limit: ASSOCIATIONS_PAGE_SIZE, cursor } },
        });
        if (!data) {
          throw new Error(`GET /api/associations answered ${response.status}`);
        }
        all.push(...data.items);
        cursor = data.next_cursor ?? undefined;
      } while (cursor !== undefined);
      return all;
    },
  });

  const options = useQuery({
    queryKey: ["questionnaire-options", associationId],
    enabled: associationId !== "",
    queryFn: async (): Promise<Options> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/questionnaire-options",
        { params: { path: { association_id: associationId } } },
      );
      if (!data) {
        throw new Error(
          `GET questionnaire options answered ${response.status}`,
        );
      }
      return data;
    },
  });
  const units = associationId === "" ? [] : (options.data?.units ?? []);

  /** Stays blocked until the list has really been fetched again. */
  async function refreshAfterNoAnswer() {
    const refreshed = await onRefresh();
    setMessage(refreshed ? UNKNOWN_LIST : UNKNOWN_LIST_NOT_REFRESHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await refreshAfterNoAnswer();
    setBusy(false);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (blocked) {
      return;
    }
    const lenderName = clean(lender);
    const questions = questionLines(text);
    const refused =
      associationId === "" ||
      unitId === "" ||
      lenderName === "" ||
      received === ""
        ? NOT_FILLED
        : whyNotQuestions(questions);
    if (refused !== null) {
      // The page says so and sends nothing.
      setMessage(refused);
      return;
    }
    const payload: ReceivePayload = {
      association_id: associationId,
      unit_id: unitId,
      lender_name: lenderName,
      received_date: received,
      questions,
    };
    // Of the four, those that are filled: an empty box sends no field, so
    // a form whose four are empty sends the payload it always sent, under
    // the key it always had. The server decides what each may hold.
    const name = clean(contactName);
    const email = clean(contactEmail);
    const phone = clean(contactPhone);
    if (returnBy !== "") {
      payload.return_by = returnBy;
    }
    if (name !== "") {
      payload.contact_name = name;
    }
    if (email !== "") {
      payload.contact_email = email;
    }
    if (phone !== "") {
      payload.contact_phone = phone;
    }
    setBusy(true);
    setMessage(null);
    // The scope of a key is the user, the command and the association, and
    // the same questionnaire sent again goes out under the key it had.
    const key = keyFor(
      {
        userId: user.id,
        command: "receive_lender_questionnaire",
        rowId: associationId,
      },
      payload,
    );
    const answer = await postReceipt(key, payload);
    if (answer.kind === "executed") {
      // The form closes, and keeps nothing for the next questionnaire.
      await onReceived(answer.questionnaireId);
      return;
    }
    if (answer.kind === "unknown") {
      await refreshAfterNoAnswer();
    } else {
      setMessage(refusalText(answer.status, answer.errorCode));
    }
    setBusy(false);
  }

  return (
    <form className="questionnaire-form" onSubmit={submit}>
      <h2>New questionnaire</h2>
      <label>
        Association
        <select
          ref={first}
          value={associationId}
          onChange={(event) => {
            setAssociationId(event.target.value);
            // A home belongs to one association.
            setUnitId("");
          }}
        >
          <option value="">
            {associations.isPending ? "Loading…" : "Choose an association"}
          </option>
          {(associations.data ?? []).map((association) => (
            <option key={association.id} value={association.id}>
              {association.name}
            </option>
          ))}
        </select>
      </label>
      {associations.isError && (
        <p className="error" role="alert">
          Could not load the associations.{" "}
          <button type="button" onClick={() => associations.refetch()}>
            Try again
          </button>
        </p>
      )}
      <label>
        Home
        <select
          value={unitId}
          disabled={associationId === ""}
          onChange={(event) => setUnitId(event.target.value)}
        >
          <option value="">
            {associationId !== "" && options.isPending
              ? "Loading…"
              : "Choose a home"}
          </option>
          {units.map((unit) => (
            <option key={unit.id} value={unit.id}>
              {unit.label}
            </option>
          ))}
        </select>
      </label>
      {associationId !== "" && options.isError && (
        <p className="error" role="alert">
          Could not load the homes.{" "}
          <button type="button" onClick={() => options.refetch()}>
            Try again
          </button>
        </p>
      )}
      <label>
        Lender
        <input
          type="text"
          maxLength={MAX_LENDER_LENGTH}
          value={lender}
          onChange={(event) => setLender(event.target.value)}
        />
      </label>
      <label>
        Received
        <input
          type="date"
          value={received}
          onChange={(event) => setReceived(event.target.value)}
        />
      </label>
      {/* No label of the four holds "Lender" or "Received": a field found
          by either of those labels is still found alone. */}
      <p className="form-note">The next four fields are optional.</p>
      <label>
        Return by
        <input
          type="date"
          value={returnBy}
          onChange={(event) => setReturnBy(event.target.value)}
        />
      </label>
      <label>
        Contact name
        <input
          type="text"
          maxLength={MAX_CONTACT_NAME_LENGTH}
          value={contactName}
          onChange={(event) => setContactName(event.target.value)}
        />
      </label>
      <label>
        Contact email
        <input
          type="email"
          maxLength={MAX_CONTACT_EMAIL_LENGTH}
          value={contactEmail}
          onChange={(event) => setContactEmail(event.target.value)}
        />
      </label>
      <label>
        Contact phone
        <input
          type="text"
          maxLength={MAX_CONTACT_PHONE_LENGTH}
          value={contactPhone}
          onChange={(event) => setContactPhone(event.target.value)}
        />
      </label>
      <label>
        Questions, one per line
        <textarea
          rows={6}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          Add questionnaire
        </button>
        {/* Not while the form sends, nor while a result is not known. */}
        <button
          type="button"
          className="quiet"
          disabled={blocked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
          {stale && (
            <button type="button" disabled={busy} onClick={refreshAgain}>
              Refresh the list
            </button>
          )}
        </p>
      )}
    </form>
  );
}

export function Questionnaires() {
  const { questionnaireId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const session = useSession();
  const queryClient = useQueryClient();
  const filter = filterOf(searchParams.get("status"));
  // What the list is asked with: `waiting` for the questionnaires that are
  // not finished, a state's stored value, and no status for every one.
  const status = filter === "all" ? undefined : filter;
  const user = session.data ?? null;
  const mayReceive = user !== null && MAY_RECEIVE.includes(user.role);
  // Whether the form that takes a questionnaire in is open. It opens by
  // its button, which is not drawn while it is open, and when it closes
  // the keyboard's place is put on that button.
  const [adding, setAdding] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const wasAdding = useRef(false);
  useEffect(() => {
    if (wasAdding.current && !adding) {
      opener.current?.focus();
    }
    wasAdding.current = adding;
  }, [adding]);

  const questionnaires = useInfiniteQuery({
    queryKey: ["lender-questionnaires", filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<ItemPage> => {
      const { data, response } = await api.GET("/api/lender-questionnaires", {
        params: { query: { status, limit: PAGE_SIZE, cursor: pageParam } },
      });
      if (!data) {
        throw new Error(
          `GET lender questionnaires answered ${response.status}`,
        );
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address of the list, or of one questionnaire beside it, with the
   * filter of the address kept unless another is given. */
  function pathOf(
    id: string | undefined,
    search: string = searchParams.toString(),
  ): string {
    const path = id === undefined ? "/questionnaires" : `/questionnaires/${id}`;
    return `${path}${search === "" ? "" : `?${search}`}`;
  }

  /** The list is asked again when a command of the page was carried out: a
   * questionnaire was taken in, or one has another status than it had.
   * What waits has then changed too, so the count beside the side links
   * is asked again with it (docs/specs/u5-rows-that-name-the-thing.md). */
  function refreshList() {
    void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    return queryClient.invalidateQueries({
      queryKey: ["lender-questionnaires"],
    });
  }

  return (
    <section className="questionnaires">
      <h1>Lender questionnaires</h1>
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open questionnaire stays.
              setSearchParams(
                event.target.value === "" ? {} : { status: event.target.value },
              )
            }
          >
            {FILTERS.map((option) => (
              <option key={option} value={option === "waiting" ? "" : option}>
                {filterText(option)}
              </option>
            ))}
          </select>
        </label>
        {mayReceive && !adding && (
          <button type="button" ref={opener} onClick={() => setAdding(true)}>
            Add questionnaire
          </button>
        )}
      </div>
      {/* The form opens under the row of the filter and above the list, as
          a card of its own. */}
      {user !== null && mayReceive && adding && (
        <NewQuestionnaire
          user={user}
          onReceived={async (id) => {
            await refreshList();
            setAdding(false);
            navigate(pathOf(id));
          }}
          onRefresh={async () => !(await questionnaires.refetch()).isError}
          onCancel={() => setAdding(false)}
        />
      )}
      <div className="questionnaire-columns">
        <div className="questionnaire-list">{list()}</div>
        {/* The pane stands only while the address names a questionnaire.
            In the page it follows the list; where the two stand one under
            the other, the style sheet puts it before the list. */}
        {questionnaireId !== undefined && (
          <div className="questionnaire-detail">
            {/* The pane begins with the way back to the list. Its
                paragraph stands in a head of its own, so that it is none
                of the pane's own paragraphs, which say what became of the
                thing. */}
            <div className="pane-head">
              <p className="pane-close">
                <Link to={pathOf(undefined)}>Close</Link>
              </p>
            </div>
            {/* A questionnaire keeps its own state: another's is not
                carried over. */}
            <QuestionnaireView
              key={questionnaireId}
              questionnaireId={questionnaireId}
              user={user}
              onChanged={refreshList}
            />
          </div>
        )}
      </div>
    </section>
  );

  function list() {
    if (questionnaires.isPending) {
      return <p className="status">Loading the questionnaires…</p>;
    }
    if (questionnaires.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the questionnaires.{" "}
          <button type="button" onClick={() => questionnaires.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    // The rows stand in the server's order: under "Not finished" and under
    // a state that is not finished, the questionnaire to return first
    // stands first. The page sorts nothing.
    const rows = questionnaires.data.pages.flatMap((page) => page.items);
    // The reader's own day, as the list is drawn: what a mark is of.
    const on = today();
    if (rows.length === 0) {
      if (filter !== "waiting") {
        return <p className="status">No questionnaires to show.</p>;
      }
      // Nothing waits: the finalized questionnaires are behind the choice.
      // The link leads to the same address with every one asked for.
      return (
        <p className="status">
          No questionnaire waits.{" "}
          <Link to={pathOf(questionnaireId, "status=all")}>
            Show all questionnaires
          </Link>
        </p>
      );
    }
    return (
      <>
        <div className="table-card">
          <table className="questionnaire-table">
            <thead>
              <tr>
                <th scope="col">
                  Received <span className="heading-second">Return by</span>
                </th>
                <th scope="col">Lender</th>
                <th scope="col">Association</th>
                <th scope="col">Home</th>
                <th scope="col" className="number">
                  Questions
                </th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr
                  key={item.id}
                  className={item.id === questionnaireId ? "chosen" : undefined}
                >
                  {/* The day received and, under it, the day to return the
                      answers by, or that none was given, and the mark of
                      a questionnaire that is not finished past that day:
                      the list gains no column. */}
                  <td>
                    <span className="day-line">
                      {dayInWords(item.received_date)}
                    </span>
                    <span className="day-line">
                      {item.return_by === null
                        ? NO_DAY_GIVEN
                        : dayInWords(item.return_by)}
                    </span>
                    <OverdueMark
                      day={item.return_by}
                      on={on}
                      waits={item.status !== "finalized"}
                    />
                  </td>
                  <td>
                    <Link
                      className="row-link"
                      to={pathOf(item.id)}
                      aria-current={
                        item.id === questionnaireId ? "page" : undefined
                      }
                    >
                      {item.lender_name}
                    </Link>
                  </td>
                  <td>{item.association.name}</td>
                  <td>{item.unit.label}</td>
                  <td className="number">{item.question_count}</td>
                  <td>
                    <span className={pillClass(QUESTIONNAIRE[item.status])}>
                      {QUESTIONNAIRE[item.status].text}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {questionnaires.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={questionnaires.isFetchingNextPage}
            onClick={() => questionnaires.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
