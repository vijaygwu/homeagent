import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";

type AuditEntry = components["schemas"]["AuditEntryOut"];
type Outcome = AuditEntry["outcome"];

const PAGE_SIZE = 50;

const OUTCOMES: Outcome[] = [
  "executed",
  "proposed",
  "held_over_cap",
  "blocked_off",
  "denied_permission",
  "rejected_invalid",
  "failed",
];

// The 14 commands, and the two bootstrap commands that write their own
// audit entries.
const COMMANDS = [
  "create_association",
  "create_unit",
  "create_person",
  "set_ownership",
  "set_residency",
  "set_board_seat",
  "create_vendor",
  "update_vendor",
  "assign_staff",
  "create_agent",
  "set_autonomy_level",
  "set_spend_cap",
  "approve_proposal",
  "reject_proposal",
  "bootstrap_company",
  "create_staff",
];

/** "2026-12-01T17:03:11.482913Z" as "2026-12-01 17:03:11 UTC". */
function formatTime(occurredAt: string): string {
  return `${occurredAt.slice(0, 10)} ${occurredAt.slice(11, 19)} UTC`;
}

export function AuditLog() {
  // The empty string is the "All" option: no filter is sent.
  const [outcome, setOutcome] = useState<Outcome | "">("");
  const [command, setCommand] = useState("");

  const entries = useInfiniteQuery({
    // The filters are part of the key, so changing one fetches afresh.
    queryKey: ["audit", outcome, command],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET("/api/audit", {
        params: {
          query: {
            limit: PAGE_SIZE,
            outcome: outcome || undefined,
            command_name: command || undefined,
            cursor: pageParam,
          },
        },
      });
      if (!data) {
        throw new Error(`GET /api/audit answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  return (
    <section>
      <h1>Audit log</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
      </p>
      <div className="filters">
        <label>
          Outcome
          <select
            value={outcome}
            onChange={(event) => setOutcome(event.target.value as Outcome | "")}
          >
            <option value="">All</option>
            {OUTCOMES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label>
          Command
          <select
            value={command}
            onChange={(event) => setCommand(event.target.value)}
          >
            <option value="">All</option>
            {COMMANDS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      </div>
      {content()}
    </section>
  );

  function content() {
    if (entries.isPending) {
      return <p className="status">Loading activity…</p>;
    }
    if (entries.isError) {
      return (
        <p className="error" role="alert">
          Could not load the audit log.{" "}
          <button type="button" onClick={() => entries.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = entries.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">No activity yet</p>;
    }
    return (
      <>
        <div className="table-card">
          <table className="audit">
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Actor</th>
                <th scope="col">Command</th>
                <th scope="col">Outcome</th>
                <th scope="col">Association</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((entry) => (
                <tr key={entry.id}>
                  <td>{formatTime(entry.occurred_at)}</td>
                  <td>{entry.actor_label}</td>
                  <td>{entry.command_name}</td>
                  <td>
                    <span className="pill grey">{entry.outcome}</span>
                  </td>
                  <td>{entry.association_name ?? "Company"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {entries.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={entries.isFetchingNextPage}
            onClick={() => entries.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
