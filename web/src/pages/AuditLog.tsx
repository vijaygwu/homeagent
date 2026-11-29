// The audit log: every call of a command, newest first. A command is named
// by its phrase, with its name as stored small under it: the one place a
// screen shows a name as stored, so that a person who knows it can read it,
// find it with the browser's search and copy it. How a call ended is worded
// and coloured by `web/src/states.ts`, and a time is written by
// `web/src/times.tsx` (docs/specs/u3-one-set-of-words.md).
import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { COMMAND_NAMES, commandPhrase, entryPhrase } from "../commands";
import { OUTCOME, pillClass } from "../states";
import { Time } from "../times";

type AuditEntry = components["schemas"]["AuditEntryOut"];
type Outcome = AuditEntry["outcome"];

const PAGE_SIZE = 50;

// The seven ways a call ends, in the table's order. A choice's value is
// the stored one.
const OUTCOMES = Object.keys(OUTCOME) as Outcome[];

// Every command of the table by its proposed phrase, A to Z. A choice's
// value is the name as stored, so the request is the one it always was.
// The order is that of the letters themselves, whatever the browser's
// language.
const COMMANDS = COMMAND_NAMES.map((name) => ({
  name,
  phrase: commandPhrase(name, "proposed"),
})).sort((one, other) =>
  one.phrase < other.phrase ? -1 : one.phrase > other.phrase ? 1 : 0,
);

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
                {OUTCOME[value].text}
              </option>
            ))}
          </select>
        </label>
        <label>
          Action
          <select
            value={command}
            onChange={(event) => setCommand(event.target.value)}
          >
            <option value="">All</option>
            {COMMANDS.map(({ name, phrase }) => (
              <option key={name} value={name}>
                {phrase}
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
                <th scope="col">Action</th>
                <th scope="col">Outcome</th>
                <th scope="col">Association</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((entry) => (
                <tr key={entry.id}>
                  {/* Many entries share a minute, and their order matters. */}
                  <td>
                    <Time value={entry.occurred_at} seconds />
                  </td>
                  <td>{entry.actor_label}</td>
                  {/* Two lines: the phrase, done where the call was carried
                      out and proposed for every other outcome, and under
                      it the command's name as stored. */}
                  <td>
                    <span className="command-phrase">
                      {entryPhrase(entry.command_name, entry.outcome)}
                    </span>{" "}
                    <span className="command-name">{entry.command_name}</span>
                  </td>
                  <td>
                    <span className={pillClass(OUTCOME[entry.outcome])}>
                      {OUTCOME[entry.outcome].text}
                    </span>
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
