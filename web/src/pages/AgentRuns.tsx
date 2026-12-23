// The runs of the agents (docs/specs/m2-2-work-in-view.md, and
// docs/specs/c1-agents-in-view-and-small-repairs.md for the lender
// questionnaire agent's and the board report agent's): the list of them at
// /agents, and one run at /agents/:runId, with what the record shows the
// agent established and the commands that were part of it. Both read, and
// write nothing. A run's steps are worked out from the record: they are not
// a log of what a model did, which is not stored.
//
// A run of the list says what waits in it, or what it came to
// (docs/specs/u5-rows-that-name-the-thing.md): under Detail, the last of
// its steps that holds a result, in the words the run's own page writes
// for that step, by the one function.
//
// A run's state, a step's state and how a call ended are worded and
// coloured by `web/src/states.ts`, a command by `web/src/commands.ts`, a
// day and a month by `web/src/dates.ts` and a time by `web/src/times.tsx`
// (docs/specs/u3-one-set-of-words.md).
//
// Above the runs, on the list and not on a run's page, a card for each of
// the nine agents says what became of its proposals in this company
// (docs/specs/n1-names-and-records.md): counts of what people decided, as
// `GET /api/agent-records` sends them, under the words `web/src/states.ts`
// has for them. A card holds no rate, no percentage and no score, and says
// nothing of what a model did. A count the record cannot establish is
// null, and has no row.
//
// The fifth agent reads the photographs of a round
// (docs/specs/m4-7-2-photograph-reading.md). A run of it is one
// photograph's reading: what it has come to is its photograph's state, its
// trigger is the photograph, as a link to the photograph open in its round,
// and it has a step for the reading and one for each finding it proposed.
// Its card stands fifth and counts photographs, findings and closings, each
// under words of its own.
//
// The sixth agent drafts replies to owners' emails
// (docs/specs/m4-2-2-owner-reply-agent.md). A run of it is one email's
// draft: what it has come to is its email's status, its trigger is the
// email, as a link to the email on its own page, and its steps say what
// the draft's row and its proposal show: the sections and the figures that
// were sent, the answers that were drafted, what became of the proposal
// and what a person then did. Its card stands sixth and counts by the seven
// names every card has, one of them under a word of its own.
//
// The seventh agent reads the questions owners ask in the portal
// (docs/specs/m4-3-homeowner-assistant.md). A run of it is one question's
// reading: what it has come to is its question's status, its trigger is the
// question, named by its home and its day and never by its text, as a link
// to the question on its own page, and its steps say what the reading's row
// shows: how it ended, what was left to a person, and what became of the
// answer. Its card stands seventh and has six rows, two of them its own.
//
// The eighth agent reads the requests owners send to change the outside of
// their homes (docs/specs/m4-8-architectural-request-agent.md). A run of it
// is one request's reading: its trigger is the request, named by its home
// and its day and never by its text, as a link to the request on its own
// page, and its steps say what was sent, which parts were found and which
// were left out, the day that was worked out or why none was, and what
// became of the proposed day. Its card stands eighth.
//
// The ninth agent reads an association's documents for its rule sheet
// (docs/specs/m5-1-association-onboarding.md). A run of it is one request to
// read them: its trigger is that request, as a link to the rule sheet, and
// its steps say how many documents there were, how the reading ended and what
// became of each group of rules, with no value and no sentence. Its card
// stands last.
import {
  type InfiniteData,
  type UseInfiniteQueryResult,
  useInfiniteQuery,
  useQuery,
} from "@tanstack/react-query";
import { type ReactNode, useId } from "react";
import { Link, useParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { entryPhrase } from "../commands";
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import {
  AGENT_RECORD,
  ANSWER_LABEL,
  ARCHITECTURAL_RECORD,
  ARCHITECTURAL_TASK,
  ASSISTANT_RECORD,
  ASSISTANT_TASK,
  EMAIL,
  INSPECTION_RECORD,
  NUMBER_READ,
  OUTCOME,
  OWNER_EMAIL,
  OWNER_REPLY_RECORD,
  pillClass,
  READING_TASK,
  REPLY_TASK,
  RULE_KIND,
  RUN_STEP,
  type RunStepState,
  runState,
  SHEET_RECORD,
  SHEET_TASK,
} from "../states";
import { Time } from "../times";
import { architecturalRequestAddress } from "./architectural-requests/reading";
import {
  leftOutWords,
  readingWords,
  workedOutWords,
} from "./architectural-requests/words";
import { KIND_TEXT } from "./BoardReports";
import { accountLine } from "./InvoiceInbox";
import { roundAddress } from "./inspections/reading";
import { DISPOSITION } from "./owner-emails/words";
import { ownerQuestionAddress } from "./owner-questions/reading";
import { whyWords } from "./owner-questions/words";
import { ruleSheetAddress } from "./rule-sheet/reading";
import { groupWords, readingEnded } from "./rule-sheet/words";
import { TRACK_RECORD_ADDRESS } from "./trackRecordAddress";

type RunPage = components["schemas"]["AgentRunPage"];
type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type Step = components["schemas"]["RunStepOut"];
type TrailEntry = components["schemas"]["RunTrailEntryOut"];
type Kind = Run["kind"];
type Trigger = Run["trigger"];
type Task = Step["task"];
type RunsQuery = UseInfiniteQueryResult<InfiniteData<RunPage>, Error>;
type AgentRecord = components["schemas"]["AgentRecordOut"];
type RecordKind = AgentRecord["kind"];
type CountName = keyof typeof AGENT_RECORD;

const PAGE_SIZE = 50;

const NO_SUBJECT = "(no subject)";

// What each task is called, and whether it proposes: a step that proposes
// and comes back `flagged` is one whose proposal a person rejected, and not
// one an agent could not finish. The record is keyed by the schema's tasks,
// so that a task with nothing said of it does not compile.
export const TASKS: Record<Task, { text: string; proposes: boolean }> = {
  read_email: { text: "Read the email", proposes: false },
  find_association: { text: "Find the association", proposes: false },
  find_vendor: { text: "Find the vendor", proposes: false },
  choose_account: { text: "Choose the account", proposes: false },
  read_invoice: { text: "Read the invoice", proposes: false },
  propose_bill: { text: "Propose the bill", proposes: true },
  code_invoice: { text: "Code the invoice", proposes: false },
  // What a person did with a coding's email, as the run's last step
  // (docs/specs/i2-a-next-step-in-the-inbox.md). Neither proposes.
  record_by_hand: { text: "Record the bill by hand", proposes: false },
  set_email_aside: { text: "Set the email aside", proposes: false },
  read_questions: { text: "Read the questions", proposes: false },
  read_figures: { text: "Read the month's figures", proposes: false },
  draft_answers: { text: "Draft the answers", proposes: false },
  propose_answers: { text: "Propose the answers", proposes: true },
  draft_questionnaire: { text: "Draft the questionnaire", proposes: false },
  finalize_answers: { text: "Finalize the answers", proposes: false },
  write_report: { text: "Write the report", proposes: false },
  propose_packet: { text: "Propose the packet", proposes: true },
  draft_report: { text: "Draft the report", proposes: false },
  // A photograph's reading (docs/specs/m4-7-2-photograph-reading.md): the
  // reading itself, and each finding it proposed. Their words are the one
  // table's.
  read_photograph: { text: READING_TASK.read_photograph, proposes: false },
  propose_finding: { text: READING_TASK.propose_finding, proposes: true },
  // A drafted reply to an owner's email
  // (docs/specs/m4-2-2-owner-reply-agent.md): what was sent, what was
  // drafted, the proposal, and what a person then did with the email. The
  // fourth is the one that proposes. Their words are the one table's.
  read_documents: { text: REPLY_TASK.read_documents, proposes: false },
  read_account: { text: REPLY_TASK.read_account, proposes: false },
  draft_reply: { text: REPLY_TASK.draft_reply, proposes: false },
  propose_reply: { text: REPLY_TASK.propose_reply, proposes: true },
  finalize_reply: { text: REPLY_TASK.finalize_reply, proposes: false },
  // A question the Homeowner assistant read
  // (docs/specs/m4-3-homeowner-assistant.md), after its own
  // `read_documents`: what it found, what it left, its proposal and the
  // answer that was posted.
  find_answer: { text: ASSISTANT_TASK.find_answer, proposes: false },
  leave_to_person: { text: ASSISTANT_TASK.leave_to_person, proposes: false },
  propose_answer: { text: ASSISTANT_TASK.propose_answer, proposes: true },
  post_answer: { text: ASSISTANT_TASK.post_answer, proposes: false },
  // A request to change a home the Architectural request agent read
  // (docs/specs/m4-8-architectural-request-agent.md), after its own
  // `read_documents`: the parts that stood, those code left out, the day and
  // its proposal.
  read_request: { text: ARCHITECTURAL_TASK.read_request, proposes: false },
  leave_out: { text: ARCHITECTURAL_TASK.leave_out, proposes: false },
  work_out_day: { text: ARCHITECTURAL_TASK.work_out_day, proposes: false },
  propose_day: { text: ARCHITECTURAL_TASK.propose_day, proposes: true },
  // An association's documents the Onboarding agent read
  // (docs/specs/m5-1-association-onboarding.md), after its own
  // `read_documents`: how the reading ended, what code left out, and each
  // group of rules it proposed.
  find_rules: { text: SHEET_TASK.find_rules, proposes: false },
  drop_entries: { text: SHEET_TASK.drop_entries, proposes: false },
  propose_rules: { text: SHEET_TASK.propose_rules, proposes: true },
};

/** The state a step reads and looks as: the one the server sent, but for a
 * step that proposes and was sent as `flagged`, which is `rejected`. */
function stateOf(step: Step): RunStepState {
  return step.state === "flagged" && TASKS[step.task].proposes
    ? "rejected"
    : step.state;
}

/** What a run worked on, as the list shows it: an email's subject, or a
 * questionnaire's lender and association, or a report's association and
 * month, or a photograph's association, home and round's day, or an
 * owner's email's subject and the day it was received, or the association,
 * the home and the day of an owner's question or of a request to change a
 * home, or an association and the day its documents were asked for. The month
 * is written in words, for a report's run, and the day for a photograph's
 * reading, for a drafted reply, for a question, for a request and for the
 * documents, and for no other: a lender may be named as a month is written.
 * An owner's email with no subject is sent with an empty one, and reads as
 * every email with none. */
function subjectText(kind: Kind, subject: RunItem["subject"]): string {
  if (subject === null) {
    return NO_SUBJECT;
  }
  if (!Array.isArray(subject)) {
    return subject;
  }
  const inWords =
    kind === "board_report_draft"
      ? monthInWords
      : kind === "photograph_reading" ||
          kind === "owner_reply_draft" ||
          kind === "assistant_reading" ||
          kind === "architectural_reading" ||
          kind === "sheet_reading"
        ? dayInWords
        : null;
  const values =
    inWords === null
      ? subject
      : subject.map((value, place) =>
          place === subject.length - 1 ? inWords(value) : value,
        );
  if (kind === "owner_reply_draft" && values[0] === "") {
    values[0] = NO_SUBJECT;
  }
  return values.join(" · ");
}

/**
 * The sign of a step's state: a tick, a clock, a warning sign or a cross.
 * Drawn here, hidden from assistive technology and with no text in it; the
 * state's words stand beside it for a screen reader.
 */
function StateSign({ state }: { state: RunStepState }) {
  const drawing: Record<RunStepState, ReactNode> = {
    done: <path d="m5 12.5 4.5 4.5L19 7.5" />,
    waiting: (
      <>
        <circle cx="12" cy="12" r="8" />
        <path d="M12 7.5V12l3 2" />
      </>
    ),
    flagged: (
      <>
        <path d="M12 4.5 20.5 19h-17z" />
        <path d="M12 10v4.2M12 16.6v.2" />
      </>
    ),
    rejected: <path d="m6.5 6.5 11 11M17.5 6.5l-11 11" />,
  };
  return (
    <svg
      className={`step-sign ${state}`}
      width="18"
      height="18"
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
    >
      {drawing[state]}
    </svg>
  );
}

/** What became of a step's proposal: that it waits, or how it was decided,
 * with the label of the staff member who decided, the name where one is
 * set, written as it came, and the day: the UTC day the server sends,
 * written as it is sent. */
function decisionText(step: Step, label: unknown, day: unknown): string {
  if (step.state === "waiting") {
    return RUN_STEP.waiting.text;
  }
  const decided = step.state === "done" ? "Approved" : "Rejected";
  return label === undefined
    ? decided
    : `${decided} by ${label} on ${dayInWords(String(day))}`;
}

/** A kind of rule by the name every page has for it, and a kind this page
 * does not know as it came. */
function kindName(kind: unknown): string {
  const name = String(kind);
  return Object.hasOwn(RULE_KIND, name)
    ? RULE_KIND[name as keyof typeof RULE_KIND].name
    : name;
}

/** A count with its noun: the first where the count is one, the second for
 * every other count, a zero among them. */
function counted(count: unknown, one: string, many: string): string {
  return Number(count) === 1 ? `1 ${one}` : `${count} ${many}`;
}

/** What a step established, in words. A result is null, one value, or
 * values in the order fixed for the step's task. `kind` is the run's: one
 * task is of three agents, and one of them reads whole documents. */
function resultText(step: Step, kind: Kind): string {
  const result = step.result;
  const values = Array.isArray(result) ? result : [];
  switch (step.task) {
    case "read_email":
      return typeof result === "string" ? result : NO_SUBJECT;
    case "choose_account": {
      // The account's code, its name and its fund's name.
      const [code, name, fund] = values;
      return accountLine({ code: String(code), name: String(name) }, `${fund}`);
    }
    case "read_invoice": {
      // The invoice's number, its date and its amount in cents.
      const [number, date, cents] = values;
      return `${number} · ${dayInWords(String(date))} · ${formatCents(Number(cents))}`;
    }
    case "propose_bill":
    case "propose_answers":
    case "propose_packet":
    case "propose_reply":
    case "propose_answer":
    case "propose_day": {
      // Who decided, and the day.
      const [label, day] = values;
      return decisionText(step, label, day);
    }
    case "read_documents": {
      // How many sections in force the request held, and the name of the
      // association they are of.
      // The Onboarding agent's request holds whole documents, and is
      // counted by them.
      const [count, association] = values;
      const read =
        kind === "sheet_reading"
          ? counted(count, "document", "documents")
          : counted(count, "section", "sections");
      return `${read} · ${association}`;
    }
    case "find_rules": {
      // How the reading ended, by a name, and for documents that were read
      // how many rules were found and how many a person is needed for.
      const [disposition, found, toPerson] = values;
      return disposition === "usable"
        ? [
            counted(found, "rule found", "rules found"),
            `${toPerson} for a person`,
          ].join(" · ")
        : readingEnded(String(disposition));
    }
    case "drop_entries":
      // How many of the sentences it gave did not pass a check.
      return counted(result, "sentence", "sentences");
    case "propose_rules": {
      // The group's key, alone while its proposal waits, and after it who
      // decided and the day once a person has.
      const [group, label, day] = Array.isArray(result) ? result : [result];
      return `${groupWords(String(group))} · ${decisionText(step, label, day)}`;
    }
    case "find_answer": {
      // How the reading ended, by a name; how many sources were picked; and
      // how many picks code left out. A reading that led to no answer says
      // why, in the words the question's own page has for it.
      const [disposition, picked, leftOut] = values;
      const notUsable = counted(leftOut, "not usable", "not usable");
      if (disposition === "usable") {
        return [
          counted(picked, "source picked", "sources picked"),
          notUsable,
        ].join(" · ");
      }
      return whyWords(String(disposition));
    }
    case "read_request": {
      // How the reading ended, by a name, and the parts that stood.
      const [disposition, ...parts] = values;
      return readingWords(String(disposition), parts.map(String));
    }
    case "leave_out":
      // Each part that was left out, with the rule it broke after it.
      return leftOutWords(values.map(String));
    case "work_out_day":
      // The day, or the name of why there is none.
      return typeof result === "string" ? workedOutWords(result) : "";
    case "leave_to_person":
      // Why a person has the rest, in the same words, one after another.
      return values.map((code) => whyWords(String(code))).join(" ");
    case "post_answer": {
      // Who posted the answer the owner reads, and the UTC day.
      const [by, day] = values;
      return `Posted by ${by} on ${dayInWords(String(day))}`;
    }
    case "read_account":
      // The label of the home whose six figures were sent, or nothing
      // where no figure was.
      return typeof result === "string"
        ? `The six figures of home ${result}`
        : "No figures were sent";
    case "draft_reply": {
      // A draft that needs a person holds how it ended, by a name the
      // owners' emails' own table words; a name that table does not hold
      // is shown as it came. One that was proposed holds three counts: the
      // answers of the proposal, the parts of the reply that code left
      // out, and the points the reply left for a person.
      if (!Array.isArray(result)) {
        const name = typeof result === "string" ? result : "";
        return Object.hasOwn(DISPOSITION, name)
          ? DISPOSITION[name as keyof typeof DISPOSITION]
          : name;
      }
      const [answers, leftOut, open] = values;
      return [
        counted(answers, "answer drafted", "answers drafted"),
        counted(leftOut, "answer not usable", "answers not usable"),
        counted(open, "point left open", "points left open"),
      ].join(" · ");
    }
    case "finalize_reply": {
      // What a person did with the email, replied to it or set it aside,
      // who did it and the day: the UTC day the server sends. The first
      // words are the email's state's own, from the one table: this page
      // writes no state's words. A way to finish an email that the table
      // does not hold is shown as it came.
      const [how, by, day] = values;
      const name = String(how);
      const done = Object.hasOwn(OWNER_EMAIL, name)
        ? OWNER_EMAIL[name as keyof typeof OWNER_EMAIL].text
        : name;
      return `${done} by ${by} on ${dayInWords(String(day))}`;
    }
    case "read_photograph": {
      // A reading that handed its photograph to a person holds the stored
      // reason, as text, and for a number that is not the home's the
      // digits it read, after the reason. One that proposed holds the
      // kinds it found, in the order of the kinds.
      if (step.state !== "flagged") {
        return values.map(kindName).join(" · ");
      }
      if (!Array.isArray(result)) {
        return typeof result === "string" ? result : "";
      }
      const [reason, digits] = values;
      const number = `${NUMBER_READ} ${digits}`;
      return reason === "" ? number : `${reason} · ${number}`;
    }
    case "propose_finding": {
      // The finding's kind, alone while its proposal waits, and after it
      // who decided and the day once a person has.
      const [kind, label, day] = Array.isArray(result) ? result : [result];
      const became = decisionText(step, label, day);
      return kind === null || kind === undefined
        ? became
        : `${kindName(kind)} · ${became}`;
    }
    case "record_by_hand":
    case "set_email_aside": {
      // The person who finished the email, and the day: the UTC day the
      // server sends. The first words are the state's own, from the one
      // table: this page writes no state's words.
      const [by, day] = values;
      const done =
        EMAIL[step.task === "record_by_hand" ? "recorded_by_hand" : "set_aside"]
          .text;
      return `${done} by ${by} on ${dayInWords(String(day))}`;
    }
    case "read_questions":
      // How many questions the questionnaire holds.
      return result === 1 ? "1 question" : `${result} questions`;
    case "draft_answers": {
      // How many answers stand under each label, in the words a label
      // has everywhere, and how many were set aside.
      const [supported, toConfirm, notFound, setAside] = values;
      const standing = [
        `${supported} ${ANSWER_LABEL.supported.text}`,
        `${toConfirm} ${ANSWER_LABEL.needs_confirmation.text}`,
        `${notFound} ${ANSWER_LABEL.not_found.text}`,
      ];
      if (Number(setAside) > 0) {
        standing.push(`${setAside} with no usable answer`);
      }
      return standing.join(" · ");
    }
    case "finalize_answers": {
      // Who finalized, and the day: a staff member's label, or the kind
      // of actor where no staff member did, as the questionnaire's page
      // says them.
      const [by, day] = values;
      const who =
        by === "system" ? "the system" : by === "agent" ? "an agent" : by;
      return `Finalized by ${who} on ${dayInWords(String(day))}`;
    }
    case "write_report":
      // The kinds of the report's statements, in the report's order, in
      // the words the drafted reports have for them.
      return values
        .map((kind) => (KIND_TEXT as Record<string, string>)[kind] ?? kind)
        .join(" · ");
    case "read_figures":
      // The month whose figures were read, in words.
      return typeof result === "string" ? monthInWords(result) : "";
    default:
      // A name, or the reason a person is needed: text, shown as it came.
      return typeof result === "string" ? result : "";
  }
}

/** The tinted box of what set a run off, by the trigger's kind. */
function TriggerBox({ trigger }: { trigger: Trigger }) {
  switch (trigger.kind) {
    case "invoice_email":
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">An invoice came by email</p>
          <p>
            From {trigger.from_address}
            {" · "}
            {dayInWords(trigger.received_date)}
          </p>
          <p className="run-trigger-subject">{trigger.subject ?? NO_SUBJECT}</p>
        </div>
      );
    case "lender_questionnaire":
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">
            A lender's questionnaire was added
          </p>
          <p>
            From {trigger.lender_name}
            {" · "}
            {dayInWords(trigger.received_date)}
          </p>
          <p className="run-trigger-subject">
            {trigger.association.name}
            {" · "}
            {trigger.unit.label}
          </p>
        </div>
      );
    case "closed_month":
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">A month was closed</p>
          <p className="run-trigger-subject">
            {trigger.association.name}
            {" · "}
            {monthInWords(trigger.period)}
          </p>
        </div>
      );
    case "inspection_photograph":
      // The photograph is the link, named by its home and its round's day,
      // and opens in its round, at the address Work gives a proposed
      // finding. The association is text.
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">A photograph was added to a round</p>
          <p className="run-trigger-subject">
            {trigger.association.name}
            {" · "}
            <Link
              to={roundAddress(trigger.association.id, trigger.round_id, {
                photograph: trigger.photograph_id,
              })}
            >
              {trigger.unit.label}
              {" · "}
              {dayInWords(trigger.walked_on)}
            </Link>
          </p>
        </div>
      );
    case "owner_email":
      // The email is the link, named by its subject, and opens on its own
      // page, at the address Work gives its proposal. The association,
      // whose sections were sent or would have been, and the day the email
      // was received are text. Nothing of the email's text or of its
      // sender's line is sent for a run.
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">An owner's email was added</p>
          <p>
            {trigger.association.name}
            {" · "}
            {dayInWords(trigger.received_date)}
          </p>
          <p className="run-trigger-subject">
            <Link to={`/owner-emails/${trigger.email_id}`}>
              {trigger.subject ?? NO_SUBJECT}
            </Link>
          </p>
        </div>
      );
    case "owner_question":
      // The question is the link, named by its home and its day, and opens
      // on its own page. Its text is not sent for a run.
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">
            An owner asked a question in the portal
          </p>
          <p className="run-trigger-subject">
            {trigger.association.name}
            {" · "}
            <Link to={ownerQuestionAddress(trigger.question_id)}>
              {trigger.unit.label}
              {" · "}
              {dayInWords(trigger.asked_on)}
            </Link>
          </p>
        </div>
      );
    case "architectural_request":
      // The request is the link, named by its home and its day, and opens on
      // its own page. Its text is not sent for a run.
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">
            An owner asked to change their home
          </p>
          <p className="run-trigger-subject">
            {trigger.association.name}
            {" · "}
            <Link to={architecturalRequestAddress(trigger.request_id)}>
              {trigger.unit.label}
              {" · "}
              {dayInWords(trigger.sent_on)}
            </Link>
          </p>
        </div>
      );
    case "rule_sheet":
      // The association is the link, and opens its rule sheet.
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">
            A person asked for an association's documents to be read
          </p>
          <p className="run-trigger-subject">
            <Link to={ruleSheetAddress(trigger.association.id)}>
              {trigger.association.name}
            </Link>
            {" · "}
            {dayInWords(trigger.asked_on)}
          </p>
        </div>
      );
  }
}

/**
 * Each step of a run with a key of its own: its task, followed by how many
 * steps before it had that task. A task is in a run once, but for a
 * reading that proposed several findings, each a step of the one task.
 */
function keyedSteps(steps: Step[]): { key: string; step: Step }[] {
  const seen = new Map<string, number>();
  return steps.map((step) => {
    const before = seen.get(step.task) ?? 0;
    seen.set(step.task, before + 1);
    return { key: `${step.task}|${before}`, step };
  });
}

/**
 * Each entry of a trail with a key of its own. An entry has no id, and
 * two can say the same, so the key is what the entry says followed by how
 * many entries before it said the same.
 */
function keyed(trail: TrailEntry[]): { key: string; entry: TrailEntry }[] {
  const seen = new Map<string, number>();
  return trail.map((entry) => {
    const said = `${entry.occurred_at}|${entry.actor_label}|${entry.command_name}|${entry.outcome}`;
    const before = seen.get(said) ?? 0;
    seen.set(said, before + 1);
    return { key: `${said}|${before}`, entry };
  });
}

function RunView({ runId }: { runId: string }) {
  const run = useQuery({
    queryKey: ["agent-run", runId],
    queryFn: async (): Promise<Run> => {
      const { data, response } = await api.GET("/api/agent-runs/{run_id}", {
        params: { path: { run_id: runId } },
      });
      if (!data) {
        throw new Error(`GET agent run answered ${response.status}`);
      }
      return data;
    },
  });

  if (run.isPending) {
    return <p className="status">Loading the run…</p>;
  }
  if (run.isError) {
    return (
      <p className="error" role="alert">
        Could not load the run.{" "}
        <button type="button" onClick={() => run.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  const { kind, agent, trigger, steps, trail } = run.data;
  const state = runState(kind, run.data.outcome);
  return (
    <>
      {/* A drafted report keeps no agent: where the company has none of
          the runner's name, the run has none to name. */}
      {agent !== null && <h2 className="association-name">{agent.name}</h2>}
      <TriggerBox trigger={trigger} />
      <p className={pillClass(state)}>{state.text}</p>
      <div className="table-card">
        <table className="run-steps">
          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Result</th>
            </tr>
          </thead>
          <tbody>
            {keyedSteps(steps).map(({ key, step }) => {
              // The step's state names its row, its sign and its word, and
              // the style sheet gives the row's result the state's tint.
              const state = stateOf(step);
              return (
                <tr key={key} className={`step ${state}`}>
                  <th scope="row" className="row-heading step-task">
                    <StateSign state={state} />
                    <span className="visually-hidden">
                      {RUN_STEP[state].text}
                    </span>{" "}
                    {TASKS[step.task].text}
                  </th>
                  <td className="step-result">{resultText(step, kind)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="run-note">Worked out from what the agent recorded.</p>
      <h3 className="run-trail-heading">Trail</h3>
      <div className="table-card">
        <table className="audit">
          <thead>
            <tr>
              <th scope="col">When</th>
              <th scope="col">Who</th>
              <th scope="col">Action</th>
              <th scope="col">Outcome</th>
            </tr>
          </thead>
          <tbody>
            {keyed(trail).map(({ key, entry }) => (
              <tr key={key}>
                {/* Many entries share a minute, and their order matters. */}
                <td>
                  <Time value={entry.occurred_at} seconds />
                </td>
                <td>{entry.actor_label}</td>
                {/* The command's phrase alone: done where the call was
                    carried out, proposed for every other outcome. */}
                <td>{entryPhrase(entry.command_name, entry.outcome)}</td>
                <td>
                  <span className={pillClass(OUTCOME[entry.outcome])}>
                    {OUTCOME[entry.outcome].text}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** The counts of a card, in the order a card shows them. */
const COUNTS: readonly CountName[] = [
  "waiting",
  "as_proposed",
  "changed",
  "rejected",
  "needs_person",
  "then_by_hand",
  "then_set_aside",
];

/** The two counts that count a part of what the fifth counts, the times
 * the agent stopped: they stand under it, set in from it. */
const PART_OF_STOPPED: readonly CountName[] = [
  "then_by_hand",
  "then_set_aside",
];

/**
 * What each agent's card says under its name: one line on what the agent
 * does and that a person decides, and for four of them one line more,
 * under the counts, on what a count of theirs holds. The record is keyed by the
 * schema's kinds, so that a kind with nothing said of it does not compile.
 * A count's own word is taken from the table, so that it is written once.
 */
export const RECORD_WORDS: Record<RecordKind, { line: string; note?: string }> =
  {
    invoice_coding: {
      line: "Reads a vendor's invoice that came by email and proposes the bill. A person approves or rejects it.",
    },
    questionnaire_draft: {
      line: "Drafts answers to a lender's questionnaire and proposes them. A person finalizes them, as drafted or with changes.",
    },
    board_report_draft: {
      line: "Drafts the manager's report of a closed month and proposes the month's board packet with it. A manager makes the packet or rejects the draft.",
      note: `A draft that a manager changed before making the packet is counted under ${AGENT_RECORD.rejected}. The record does not tie a packet to a draft.`,
    },
    close_preparation: {
      line: "Works out the steps that close a month and proposes each one. It is code and calls no model. An accountant or an admin approves the steps.",
      note: "The first three rows count steps, and the close of one month is several steps. The last row counts months.",
    },
    photograph_reading: {
      line: "Reads the photographs of a round and proposes a finding where it sees one, or hands the photograph to a person. Code proposes closing a violation where its later readings found nothing of that kind. A person approves or rejects each proposal.",
    },
    owner_reply_draft: {
      line: "Drafts a reply to an owner's email from the association's documents and the home's account, and proposes it. A person finalizes it, as drafted or with changes.",
      note: `A draft that cites a figure of an account can be finalized as drafted only on the day it was drafted. Later the figures are read again, and the draft is counted under ${AGENT_RECORD.changed}. So is a reply a person wrote after the draft was rejected: the record does not compare a reply with its draft.`,
    },
    assistant_reading: {
      line: "Reads a question an owner asked in the portal, picks what answers it from the association's documents and the home's account, and proposes the answer. A person approves it, rejects it or replies.",
      note: `An answer that a person posted with the figures of now, or replied past, is counted under ${AGENT_RECORD.rejected}. The last row counts answers that are counted above as well.`,
    },
    architectural_reading: {
      line: "Reads a request to change a home and the association's documents, shows what they say of it, and proposes the day to decide by where they set a time limit. It does not say what to decide. A person records the day, records another or dismisses it.",
      note: `A proposed day that a person did not use, since they recorded another or the request was decided first, is counted under ${AGENT_RECORD.rejected}.`,
    },
    sheet_reading: {
      line: "Reads an association's documents when a person asks, finds the rules its rule sheet holds, each with the sentence it came from, and proposes them in groups. A person confirms a group, changes a rule in it or dismisses it.",
      note: `A group that a person recorded with a rule changed is counted under ${AGENT_RECORD.rejected}, and so is one that a later reading replaced. The first and the last row count requests.`,
    },
  };

/**
 * The labels a card has of its own for one of the seven counts, by the
 * record's kind: the Owner reply agent's sixth count is of the emails a
 * person then replied to, where every other card's is of bills. A count
 * with no label here reads by the words every card has.
 */
const OWN_LABELS: Partial<
  Record<RecordKind, Partial<Record<CountName, string>>>
> = {
  owner_reply_draft: OWNER_REPLY_RECORD,
};

/** One row of a card: its label, its count, and whether it counts a part
 * of what a row above it counts, and so stands set in. */
type CountRow = {
  key: string;
  label: string;
  count: number | null | undefined;
  part: boolean;
};

/** The sum of counts, or null where the record cannot establish one of
 * them: a total is then not shown, as a count is not. */
function totalOf(counts: (number | null | undefined)[]): number | null {
  let total = 0;
  for (const count of counts) {
    if (count === null || count === undefined) {
      return null;
    }
    total += count;
  }
  return total;
}

/** What became of the proposals of one sort, set in under their total:
 * what waits, what was approved and what was rejected, in the words every
 * card has for them. */
function decidedRows(
  sort: string,
  waiting: number | null | undefined,
  asProposed: number | null | undefined,
  rejected: number | null | undefined,
): CountRow[] {
  return [
    {
      key: `${sort}_waiting`,
      label: AGENT_RECORD.waiting,
      count: waiting,
      part: true,
    },
    {
      key: `${sort}_as_proposed`,
      label: AGENT_RECORD.as_proposed,
      count: asProposed,
      part: true,
    },
    {
      key: `${sort}_rejected`,
      label: AGENT_RECORD.rejected,
      count: rejected,
      part: true,
    },
  ];
}

/**
 * The rows of the Inspection agent's card
 * (docs/specs/m4-7-2-photograph-reading.md): the photographs it read, and
 * of them those on which it found nothing and those it handed to a person;
 * the findings it proposed, and the closings, each with what became of
 * them. The record has a name for each count but the two totals of what
 * was proposed, which are the three counts under them added: whole
 * numbers, and nothing is divided.
 */
function inspectionRows(record: AgentRecord): CountRow[] {
  const findings = [record.waiting, record.as_proposed, record.rejected];
  const closings = [
    record.closings_waiting,
    record.closings_as_proposed,
    record.closings_rejected,
  ];
  return [
    {
      key: "read",
      label: INSPECTION_RECORD.read,
      count: record.read,
      part: false,
    },
    {
      key: "nothing_found",
      label: INSPECTION_RECORD.nothing_found,
      count: record.nothing_found,
      part: true,
    },
    {
      key: "needs_person",
      label: INSPECTION_RECORD.needs_person,
      count: record.needs_person,
      part: true,
    },
    {
      key: "findings",
      label: INSPECTION_RECORD.findings,
      count: totalOf(findings),
      part: false,
    },
    ...decidedRows(
      "findings",
      record.waiting,
      record.as_proposed,
      record.rejected,
    ),
    {
      key: "closings",
      label: INSPECTION_RECORD.closings,
      count: totalOf(closings),
      part: false,
    },
    ...decidedRows(
      "closings",
      record.closings_waiting,
      record.closings_as_proposed,
      record.closings_rejected,
    ),
  ];
}

/** The rows of the Homeowner assistant's card
 * (docs/specs/m4-3-homeowner-assistant.md): what waits, what it posted
 * alone, what a person approved and rejected, the questions that needed a
 * person, and the answers after which the owner asked for one. */
function assistantRows(record: AgentRecord): CountRow[] {
  return [
    { key: "waiting", label: AGENT_RECORD.waiting, count: record.waiting },
    {
      key: "posted_alone",
      label: ASSISTANT_RECORD.posted_alone,
      count: record.posted_alone,
    },
    {
      key: "as_proposed",
      label: AGENT_RECORD.as_proposed,
      count: record.as_proposed,
    },
    { key: "rejected", label: AGENT_RECORD.rejected, count: record.rejected },
    {
      key: "needs_person",
      label: AGENT_RECORD.needs_person,
      count: record.needs_person,
    },
    {
      key: "person_asked",
      label: ASSISTANT_RECORD.person_asked,
      count: record.person_asked,
    },
  ].map((row) => ({ ...row, part: false }));
}

/** The rows of the Architectural request agent's card
 * (docs/specs/m4-8-architectural-request-agent.md): the requests it read,
 * the days it proposed with what became of them, and the requests that
 * needed a person. The days proposed are the three counts under them
 * added. */
function architecturalRows(record: AgentRecord): CountRow[] {
  const { waiting, as_proposed: asProposed, rejected } = record;
  return [
    {
      key: "read",
      label: ARCHITECTURAL_RECORD.read,
      count: record.read,
      part: false,
    },
    {
      key: "days",
      label: ARCHITECTURAL_RECORD.days,
      count: totalOf([waiting, asProposed, rejected]),
      part: false,
    },
    ...decidedRows("days", waiting, asProposed, rejected),
    {
      key: "needs_person",
      label: AGENT_RECORD.needs_person,
      count: record.needs_person,
      part: false,
    },
  ];
}

/** The rows of the Onboarding agent's card
 * (docs/specs/m5-1-association-onboarding.md): the requests it read, the
 * groups of rules it proposed with what became of them, and the requests
 * that needed a person. The groups proposed are the three counts under them
 * added. */
function sheetRows(record: AgentRecord): CountRow[] {
  const { waiting, as_proposed: asProposed, rejected } = record;
  return [
    {
      key: "read",
      label: SHEET_RECORD.read,
      count: record.read,
      part: false,
    },
    {
      key: "groups",
      label: SHEET_RECORD.groups,
      count: totalOf([waiting, asProposed, rejected]),
      part: false,
    },
    ...decidedRows("groups", waiting, asProposed, rejected),
    {
      key: "needs_person",
      label: AGENT_RECORD.needs_person,
      count: record.needs_person,
      part: false,
    },
  ];
}

/** The rows of a card, in the order the card shows them: the Inspection
 * agent's own, the Homeowner assistant's own, the Architectural request
 * agent's own, the Onboarding agent's own, and for every other agent the seven counts of a card, each
 * under the label every card has for it, or under the card's own where it
 * has one. */
function rowsOf(record: AgentRecord): CountRow[] {
  if (record.kind === "photograph_reading") {
    return inspectionRows(record);
  }
  if (record.kind === "assistant_reading") {
    return assistantRows(record);
  }
  if (record.kind === "architectural_reading") {
    return architecturalRows(record);
  }
  if (record.kind === "sheet_reading") {
    return sheetRows(record);
  }
  const own = OWN_LABELS[record.kind] ?? {};
  return COUNTS.map((name) => ({
    key: name,
    label: own[name] ?? AGENT_RECORD[name],
    count: record[name],
    part: PART_OF_STOPPED.includes(name),
  }));
}

/**
 * One agent's card: its name, its line, and its counts, each a label and a
 * whole number. A count that is null has no row: the record cannot tell it
 * from another. A count is no pill, and the card holds no rate and no
 * score. A kind this page does not know is drawn with its name and its
 * counts and no line. The card is named by its agent.
 */
function AgentCard({ record }: { record: AgentRecord }) {
  const heading = useId();
  const words = (
    RECORD_WORDS as Record<string, { line: string; note?: string } | undefined>
  )[record.kind];
  return (
    <section className="agent-card" aria-labelledby={heading}>
      <h3 id={heading} className="agent-name">
        {record.name}
      </h3>
      {words !== undefined && <p className="agent-card-line">{words.line}</p>}
      <dl className="agent-counts">
        {rowsOf(record).map(({ key, label, count, part }) => {
          if (count === null || count === undefined) {
            return null;
          }
          return (
            <div
              key={key}
              className={part ? "agent-count part" : "agent-count"}
            >
              <dt>{label}</dt>
              <dd>{count}</dd>
            </div>
          );
        })}
      </dl>
      {words?.note !== undefined && (
        <p className="agent-card-note">{words.note}</p>
      )}
    </section>
  );
}

function RunList() {
  const runs = useInfiniteQuery({
    queryKey: ["agent-runs"],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RunPage> => {
      const { data, response } = await api.GET("/api/agent-runs", {
        params: { query: { limit: PAGE_SIZE, cursor: pageParam } },
      });
      if (!data) {
        throw new Error(`GET /api/agent-runs answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
  // Each agent's record, asked once, after the runs: this query stands
  // under the runs' in the one component that draws the list, and in no
  // component drawn above it, so that the runs' request goes out first.
  const records = useQuery({
    queryKey: ["agent-records"],
    queryFn: async (): Promise<AgentRecord[]> => {
      const { data, response } = await api.GET("/api/agent-records");
      if (!data) {
        throw new Error(`GET /api/agent-records answered ${response.status}`);
      }
      return data.items;
    },
  });
  // While the records are on their way nothing stands in their place, and
  // with no item the page reads as it read before it had cards.
  const cards = records.data ?? [];

  return (
    <>
      {records.isError && (
        <p className="error records-error" role="alert">
          Could not load the agents' records.{" "}
          <button type="button" onClick={() => records.refetch()}>
            Try again
          </button>
        </p>
      )}
      {cards.length > 0 && (
        <>
          <h2 className="records-heading">
            What became of each agent's proposals
          </h2>
          <div className="agent-cards">
            {cards.map((record) => (
              // A kind is in the answer once.
              <AgentCard key={record.kind} record={record} />
            ))}
          </div>
          <p className="records-note">
            Counted from what this company's records hold today. A count says
            what people decided. It does not say how well an agent works.
          </p>
          <h2 className="runs-heading">Runs</h2>
        </>
      )}
      <Runs runs={runs} />
    </>
  );
}

/** The table of the runs, as it is: what the list's own reading holds. */
function Runs({ runs }: { runs: RunsQuery }) {
  if (runs.isPending) {
    return <p className="status">Loading the runs…</p>;
  }
  if (runs.isError) {
    return (
      <p className="error" role="alert">
        Could not load the runs.{" "}
        <button type="button" onClick={() => runs.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  const rows = runs.data.pages.flatMap((page) => page.items);
  if (rows.length === 0) {
    return <p className="status">No agent has run yet.</p>;
  }
  return (
    <>
      <div className="table-card runs-card">
        <table className="runs">
          <thead>
            <tr>
              <th scope="col">Agent</th>
              <th scope="col">Subject</th>
              {/* "To decide" is no outcome: the column is a run's state. */}
              <th scope="col">Status</th>
              <th scope="col">Detail</th>
              <th scope="col">When</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((run) => {
              const state = runState(run.kind, run.outcome);
              return (
                <tr key={run.id}>
                  {/* An empty cell for a run that names no agent. */}
                  <td>{run.agent?.name}</td>
                  <td>
                    <Link className="row-link" to={`/agents/${run.id}`}>
                      {subjectText(run.kind, run.subject)}
                    </Link>
                  </td>
                  <td>
                    <span className={pillClass(state)}>{state.text}</span>
                  </td>
                  {/* The step the server names, worded as the run's own
                      page words it: a reason is the stored text, as text.
                      An empty cell for a run with none. */}
                  <td>
                    {run.detail === null
                      ? ""
                      : resultText(run.detail, run.kind)}
                  </td>
                  <td>
                    <Time value={run.started_at} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {runs.hasNextPage && (
        <button
          type="button"
          className="load-more"
          disabled={runs.isFetchingNextPage}
          onClick={() => runs.fetchNextPage()}
        >
          Load more
        </button>
      )}
    </>
  );
}

export function AgentRuns() {
  const { runId } = useParams();
  return (
    <section>
      {runId === undefined ? (
        <>
          {/* The page that says how often an agent is right stands beside
              the heading (docs/specs/a1-agent-track-record.md). */}
          <div className="title-row">
            <h1>Agents</h1>
            <Link to={TRACK_RECORD_ADDRESS}>Track record</Link>
          </div>
          <RunList />
        </>
      ) : (
        <>
          <h1>Agents</h1>
          <RunView key={runId} runId={runId} />
        </>
      )}
    </section>
  );
}
