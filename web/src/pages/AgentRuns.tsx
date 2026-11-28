// The runs of the agents (docs/specs/m2-2-work-in-view.md, and
// docs/specs/c1-agents-in-view-and-small-repairs.md for the lender
// questionnaire agent's and the board report agent's): the list of them at
// /agents, and one run at /agents/:runId, with what the record shows the
// agent established and the commands that were part of it. Both read, and
// write nothing. A run's steps are worked out from the record: they are not
// a log of what a model did, which is not stored.
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import {
  KIND_TEXT,
  STATE_PILL as REPORT_PILL,
  STATE_TEXT as REPORT_TEXT,
} from "./BoardReports";
import { accountLine, STATUS_PILL, STATUS_TEXT } from "./InvoiceInbox";
import {
  LABEL_TEXT,
  STATUS_PILL as QUESTIONNAIRE_PILL,
  STATUS_TEXT as QUESTIONNAIRE_TEXT,
} from "./Questionnaires";

type RunPage = components["schemas"]["AgentRunPage"];
type RunItem = components["schemas"]["AgentRunOut"];
type Run = components["schemas"]["AgentRunDetailOut"];
type Step = components["schemas"]["RunStepOut"];
type TrailEntry = components["schemas"]["RunTrailEntryOut"];
type Kind = Run["kind"];
type Outcome = Run["outcome"];
type Trigger = Run["trigger"];
type Task = Step["task"];
type StepState = Step["state"];

const PAGE_SIZE = 50;

const NO_SUBJECT = "(no subject)";

// What came of a run, in words, and the pill it stands in. Each kind's are
// those of its agent's own page, taken from that page: the invoice inbox,
// the lender questionnaires and the drafted reports.
const OUTCOME: Record<
  Kind,
  { text: Record<string, string>; pill: Record<string, string> }
> = {
  invoice_coding: { text: STATUS_TEXT, pill: STATUS_PILL },
  questionnaire_draft: { text: QUESTIONNAIRE_TEXT, pill: QUESTIONNAIRE_PILL },
  board_report_draft: { text: REPORT_TEXT, pill: REPORT_PILL },
};

/** A run's outcome as its agent's own page words it. A state that page
 * does not have is shown as it came, in the quiet pill. */
function outcomeOf(
  kind: Kind,
  outcome: Outcome,
): { text: string; pill: string } {
  const { text, pill } = OUTCOME[kind];
  return { text: text[outcome] ?? outcome, pill: pill[outcome] ?? "pill grey" };
}

// What each task is called.
const TASK_TEXT: Record<Task, string> = {
  read_email: "Read the email",
  find_association: "Find the association",
  find_vendor: "Find the vendor",
  choose_account: "Choose the account",
  read_invoice: "Read the invoice",
  propose_bill: "Propose the bill",
  code_invoice: "Code the invoice",
  read_questions: "Read the questions",
  read_figures: "Read the month's figures",
  draft_answers: "Draft the answers",
  propose_answers: "Propose the answers",
  draft_questionnaire: "Draft the questionnaire",
  finalize_answers: "Finalize the answers",
  write_report: "Write the report",
  propose_packet: "Propose the packet",
  draft_report: "Draft the report",
};

// What a step's state is called, for a person who does not see its sign.
const STATE_TEXT: Record<StepState, string> = {
  done: "Done",
  waiting: "Waiting",
  flagged: "Needs a person",
};

/** "2026-12-01T17:03:11.482913Z" as "2026-12-01 17:03:11 UTC", as the
 * audit log writes a time. */
function formatTime(moment: string): string {
  return `${moment.slice(0, 10)} ${moment.slice(11, 19)} UTC`;
}

/** What a run worked on, as the list shows it: an email's subject, or a
 * questionnaire's lender and association, or a report's association and
 * month. */
function subjectText(subject: RunItem["subject"]): string {
  if (subject === null) {
    return NO_SUBJECT;
  }
  return Array.isArray(subject) ? subject.join(" · ") : subject;
}

/**
 * The sign of a step's state: a tick, a clock or a warning sign. Drawn
 * here, hidden from assistive technology and with no text in it; the
 * state's words stand beside it for a screen reader.
 */
function StateSign({ state }: { state: StepState }) {
  const drawing: Record<StepState, ReactNode> = {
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
      return `${number} · ${date} · ${formatCents(Number(cents))}`;
    }
    case "propose_bill":
    case "propose_answers":
    case "propose_packet": {
      if (step.state === "waiting") {
        return "Waiting for a person";
      }
      const decided = step.state === "done" ? "Approved" : "Rejected";
      // The staff member who decided, and the day.
      const [email, day] = values;
      return email === undefined ? decided : `${decided} by ${email} on ${day}`;
    }
    case "read_questions":
      // How many questions the questionnaire holds.
      return result === 1 ? "1 question" : `${result} questions`;
    case "draft_answers": {
      // How many answers stand under each label, in the words the
      // questionnaire's page has for a label, and how many were set aside.
      const [supported, toConfirm, notFound, setAside] = values;
      const standing = [
        `${supported} ${LABEL_TEXT.supported}`,
        `${toConfirm} ${LABEL_TEXT.needs_confirmation}`,
        `${notFound} ${LABEL_TEXT.not_found}`,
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
      return `Finalized by ${who} on ${day}`;
    }
    case "write_report":
      // The kinds of the report's statements, in the report's order, in
      // the words the drafted reports have for them.
      return values
        .map((kind) => (KIND_TEXT as Record<string, string>)[kind] ?? kind)
        .join(" · ");
    default:
      // A name, a month, or the reason a person is needed.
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
            {trigger.received_date}
          </p>
          <p className="run-trigger-subject">{trigger.subject ?? NO_SUBJECT}</p>
        </div>
      );
    case "lender_questionnaire":
      return (
        <div className="run-trigger">
          <p className="run-trigger-title">
            A lender's questionnaire was taken in
          </p>
          <p>
            From {trigger.lender_name}
            {" · "}
            {trigger.received_date}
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
            {trigger.period}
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
  const outcome = outcomeOf(kind, run.data.outcome);
  return (
    <>
      {/* A drafted report keeps no agent: where the company has none of
          the runner's name, the run has none to name. */}
      {agent !== null && <h2 className="association-name">{agent.name}</h2>}
      <TriggerBox trigger={trigger} />
      <p className={outcome.pill}>{outcome.text}</p>
      <div className="table-card">
        <table className="run-steps">
          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Result</th>
            </tr>
          </thead>
          <tbody>
            {steps.map((step) => (
              // A task is in a run once.
              <tr key={step.task} className={`step ${step.state}`}>
                <th scope="row" className="row-heading step-task">
                  <StateSign state={step.state} />
                  <span className="visually-hidden">
                    {STATE_TEXT[step.state]}
                  </span>{" "}
                  {TASK_TEXT[step.task]}
                </th>
                <td className="step-result">{resultText(step)}</td>
              </tr>
            ))}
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
              <th scope="col">Command</th>
              <th scope="col">Outcome</th>
            </tr>
          </thead>
          <tbody>
            {keyed(trail).map(({ key, entry }) => (
              <tr key={key}>
                <td>{formatTime(entry.occurred_at)}</td>
                <td>{entry.actor_label}</td>
                <td>{entry.command_name}</td>
                <td>
                  <span className="pill grey">{entry.outcome}</span>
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
              <th scope="col">Outcome</th>
              <th scope="col">When</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((run) => {
              const outcome = outcomeOf(run.kind, run.outcome);
              return (
                <tr key={run.id}>
                  {/* An empty cell for a run that names no agent. */}
                  <td>{run.agent?.name}</td>
                  <td>
                    <Link className="row-link" to={`/agents/${run.id}`}>
                      {subjectText(run.subject)}
                    </Link>
                  </td>
                  <td>
                    <span className={outcome.pill}>{outcome.text}</span>
                  </td>
                  <td>{formatTime(run.started_at)}</td>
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
