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
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { entryPhrase } from "../commands";
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import {
  ANSWER_LABEL,
  EMAIL,
  OUTCOME,
  pillClass,
  RUN_STEP,
  type RunStepState,
  runState,
} from "../states";
import { Time } from "../times";
import { KIND_TEXT } from "./BoardReports";
import { accountLine } from "./InvoiceInbox";

type RunPage = components["schemas"]["AgentRunPage"];
type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type Step = components["schemas"]["RunStepOut"];
type TrailEntry = components["schemas"]["RunTrailEntryOut"];
type Kind = Run["kind"];
type Trigger = Run["trigger"];
type Task = Step["task"];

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
 * month. The month is written in words, for a report's run and no other:
 * a lender may be named as a month is written. */
function subjectText(kind: Kind, subject: RunItem["subject"]): string {
  if (subject === null) {
    return NO_SUBJECT;
  }
  if (!Array.isArray(subject)) {
    return subject;
  }
  const values =
    kind === "board_report_draft"
      ? subject.map((value, place) =>
          place === subject.length - 1 ? monthInWords(value) : value,
        )
      : subject;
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

/** What a step established, in words. A result is null, one value, or
 * values in the order fixed for the step's task. */
function resultText(step: Step): string {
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
    case "propose_packet": {
      if (step.state === "waiting") {
        return RUN_STEP.waiting.text;
      }
      const decided = step.state === "done" ? "Approved" : "Rejected";
      // The staff member who decided, and the day: the UTC day the server
      // sends, written as it is sent.
      const [email, day] = values;
      return email === undefined
        ? decided
        : `${decided} by ${email} on ${dayInWords(String(day))}`;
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
      // Who finalized, and the day: a staff member's email, or the kind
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
  }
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
            {steps.map((step) => {
              // The step's state names its row, its sign and its word, and
              // the style sheet gives the row's result the state's tint.
              const state = stateOf(step);
              return (
                // A task is in a run once.
                <tr key={step.task} className={`step ${state}`}>
                  <th scope="row" className="row-heading step-task">
                    <StateSign state={state} />
                    <span className="visually-hidden">
                      {RUN_STEP[state].text}
                    </span>{" "}
                    {TASKS[step.task].text}
                  </th>
                  <td className="step-result">{resultText(step)}</td>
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
                  <td>{run.detail === null ? "" : resultText(run.detail)}</td>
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
      <h1>Agents</h1>
      {runId === undefined ? (
        <RunList />
      ) : (
        <RunView key={runId} runId={runId} />
      )}
    </section>
  );
}
