// The audit log: every call of a command, newest first. A command is named
// by its phrase, with its name as stored small under it: the one place a
// screen shows a name as stored, so that a person who knows it can read it,
// find it with the browser's search and copy it. How a call ended is worded
// and coloured by `web/src/states.ts`, and a time is written by
// `web/src/times.tsx` (docs/specs/u3-one-set-of-words.md).
//
// An entry names what its command touched, in the column What: the words
// of its thing, by `web/src/things.tsx`, as a link where the thing has a
// page of its own. And the filter Action holds the commands the log holds,
// which the page asks once when it is drawn
// (docs/specs/u5-rows-that-name-the-thing.md).
//
// The log is read by actor and by day as well, says that an entry is never
// changed or deleted, shows a staff member's email address under the name,
// and can be taken away as a file (docs/specs/n1-names-and-records.md).
// The filter Actor holds the actors the log holds, asked once beside its
// commands. A day is a day of UTC. The file holds every entry the filters
// select and not only those the page has loaded: a press asks the list's
// own reading again, page after page, and `web/src/pages/reportCsv.ts`
// makes its rows. No reading makes a file, and taking one writes nothing.
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { commandPhrase, entryPhrase } from "../commands";
import { csvBytes } from "../csv";
import { saveFile } from "../download";
import { OUTCOME, pillClass } from "../states";
import { ThingWords, thingAddress } from "../things";
import { Time } from "../times";
import { isDay } from "../today";
import {
  auditLogCsv,
  auditLogCsvName,
  MAX_LOG_FILE_ENTRIES,
} from "./reportCsv";
import { FIRST_DAY, LAST_DAY } from "./Vendors";

type AuditEntry = components["schemas"]["AuditEntryOut"];
type Outcome = AuditEntry["outcome"];
type Actor = components["schemas"]["AuditActorOut"];

const PAGE_SIZE = 50;

/** What stands in the place of what an entry touched while a person is still
 * to check that bill: the server sends none of it, and the page guesses
 * nothing. */
export const WITHHELD = "Shown after the check";

// How many entries one request of a file asks for: the most the reading
// gives. A file is at most `MAX_LOG_FILE_ENTRIES`, a whole number of such
// requests.
const FILE_PAGE_SIZE = 200;

// The seven ways a call ends, in the table's order. A choice's value is
// the stored one.
const OUTCOMES = Object.keys(OUTCOME) as Outcome[];

/** The filters as they stand, by the names the list's reading takes them
 * under. A filter that is not set is sent as nothing. */
type Filters = {
  outcome: Outcome | undefined;
  command_name: string | undefined;
  actor_type: Actor["type"] | undefined;
  actor_id: string | undefined;
  from_day: string | undefined;
  to_day: string | undefined;
};

/**
 * What the list is asked with: the parameters in one order, for the page
 * and for a file alike, so that a request with none of the filters for an
 * actor or a day is the request the page always sent.
 */
function listQuery(
  filters: Filters,
  limit: number,
  cursor: string | undefined,
) {
  return {
    limit,
    outcome: filters.outcome,
    command_name: filters.command_name,
    actor_type: filters.actor_type,
    actor_id: filters.actor_id,
    from_day: filters.from_day,
    to_day: filters.to_day,
    cursor,
  };
}

/**
 * The choices of the filter Action after "All": the commands the log
 * holds, each by its proposed phrase, A to Z. A choice's value is the name
 * as stored, so the request is the one it always was. The order is that of
 * the letters themselves, whatever the browser's language. A name the
 * table of phrases lacks is written by `commandPhrase`'s own rule for one.
 */
function actionChoices(names: string[]): { name: string; phrase: string }[] {
  return names
    .map((name) => ({ name, phrase: commandPhrase(name, "proposed") }))
    .sort((one, other) =>
      one.phrase < other.phrase ? -1 : one.phrase > other.phrase ? 1 : 0,
    );
}

/** The value of an actor's choice in the filter Actor: the type and the
 * id, so that a staff member and an agent of one label are two choices.
 * The system has no id. */
function actorChoice(actor: Actor): string {
  return actor.id === null ? actor.type : `${actor.type}:${actor.id}`;
}

/** The page's word for the association of an entry: its name, or
 * "Company" for an entry of none, which is the company's own. An entry of a
 * bill that a person is still to check is sent with no association
 * (docs/specs/a1-agent-track-record.md): it is not the company's, and the
 * page says that it is shown later. */
export function associationText(entry: AuditEntry): string {
  return entry.withheld ? WITHHELD : (entry.association_name ?? "Company");
}

/**
 * The email address that stands under an actor's label: the address of a
 * staff member who has a name. Nothing for a person with no name, whose
 * label is the address itself and is shown once, for an agent, for the
 * system, and for an entry that holds no address.
 */
export function addressUnder(entry: AuditEntry): string | null {
  const address = entry.actor_email;
  return address === null ||
    address === undefined ||
    address === entry.actor_label
    ? null
    : address;
}

/** What an entry's command touched: the words of its thing, as a link to
 * the thing where it has a page of its own, and nothing for an entry that
 * names nothing. */
function What({ entry }: { entry: AuditEntry }) {
  const { thing } = entry;
  if (entry.withheld) {
    return <>{WITHHELD}</>;
  }
  if (thing === null) {
    return null;
  }
  if (thing.target === null) {
    // One row among many on its page: a bill, a home, a person, a journal
    // entry. Its words are text.
    return <ThingWords thing={thing} />;
  }
  return (
    <Link className="row-link" to={thingAddress(thing.target)}>
      <ThingWords thing={thing} />
    </Link>
  );
}

/**
 * The row of the button that takes the log away as a file: the row, the
 * class and the words of `DownloadCsv`, which makes a file at once from
 * the answer its page holds. A page of the log holds fifty entries and a
 * file every entry the filters select, so this button asks for them first:
 * the list's own reading, with the filters as they stand and the most a
 * request gives, page after page by the cursor, each request sent when
 * the one before is answered, until a page comes with no cursor.
 *
 * A file holds at most `MAX_LOG_FILE_ENTRIES` entries. Where the last
 * request of that many still has a cursor, no file is made and the row
 * says so: a part of the log is never handed over as if it were whole.
 * Where a request fails, the writer refuses a cell or an entry holds a
 * time that is no time, the row says that the file could not be made.
 * Nothing is sent, and nothing handed over, after the row is taken away,
 * as when the page is left.
 */
function DownloadLog({ filters }: { filters: Filters }) {
  const [state, setState] = useState<"idle" | "making" | "over" | "failed">(
    "idle",
  );
  // Whether the row still stands in the page.
  const drawn = useRef(true);
  useEffect(() => {
    drawn.current = true;
    return () => {
      drawn.current = false;
    };
  }, []);

  async function press() {
    setState("making");
    try {
      const entries: AuditEntry[] = [];
      let cursor: string | undefined;
      const requests = MAX_LOG_FILE_ENTRIES / FILE_PAGE_SIZE;
      for (let sent = 0; sent < requests; sent += 1) {
        const { data, response } = await api.GET("/api/audit", {
          params: { query: listQuery(filters, FILE_PAGE_SIZE, cursor) },
        });
        if (!drawn.current) {
          return;
        }
        if (!data) {
          throw new Error(`GET /api/audit answered ${response.status}`);
        }
        entries.push(...data.items);
        cursor = data.next_cursor ?? undefined;
        if (cursor === undefined) {
          break;
        }
      }
      if (cursor !== undefined) {
        setState("over");
        return;
      }
      const { columns, rows } = auditLogCsv(entries);
      saveFile(
        auditLogCsvName(filters.from_day, filters.to_day),
        csvBytes(columns, rows),
      );
      setState("idle");
    } catch {
      if (drawn.current) {
        setState("failed");
      }
    }
  }

  return (
    <div className="table-tools">
      <button type="button" disabled={state === "making"} onClick={press}>
        Download CSV
      </button>
      {state === "making" && (
        <p className="file-note" role="status">
          Making the file…
        </p>
      )}
      {state === "over" && (
        <p className="error" role="alert">
          These filters select more than{" "}
          {MAX_LOG_FILE_ENTRIES.toLocaleString("en-US")} entries, and a file
          holds no more. Choose an actor or days, and download again.
        </p>
      )}
      {state === "failed" && (
        <p className="error" role="alert">
          Could not make the file.
        </p>
      )}
    </div>
  );
}

export function AuditLog() {
  // The empty string is the "All" option: no filter is sent.
  const [outcome, setOutcome] = useState<Outcome | "">("");
  const [command, setCommand] = useState("");
  // The actor chosen, by the value of its choice, and what the two fields
  // of a day hold. An empty field is no filter.
  const [actor, setActor] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");

  // The commands the log holds, for the filter Action: asked once when the
  // page is drawn, beside the list, and not again when a filter changes or
  // more is loaded. The log works without it: while it is on its way, and
  // when it fails, the filter holds "All" alone and nothing is said.
  const held = useQuery({
    queryKey: ["audit-commands"],
    queryFn: async (): Promise<string[]> => {
      const { data, response } = await api.GET("/api/audit/commands");
      if (!data) {
        throw new Error(`GET /api/audit/commands answered ${response.status}`);
      }
      return data.items;
    },
  });
  const actions = useMemo(() => actionChoices(held.data ?? []), [held.data]);

  // The actors the log holds, for the filter Actor, in the reading's order:
  // asked once beside the log's commands, and the log works without it in
  // the same way.
  const logged = useQuery({
    queryKey: ["audit-actors"],
    queryFn: async (): Promise<Actor[]> => {
      const { data, response } = await api.GET("/api/audit/actors");
      if (!data) {
        throw new Error(`GET /api/audit/actors answered ${response.status}`);
      }
      return data.items;
    },
  });
  const actors = logged.data ?? [];
  const chosen = actors.find((one) => actorChoice(one) === actor);

  // What a field of a day holds is sent only when it is a day.
  const filters: Filters = {
    outcome: outcome || undefined,
    command_name: command || undefined,
    actor_type: chosen?.type,
    actor_id: chosen?.id ?? undefined,
    from_day: isDay(from) ? from : undefined,
    to_day: isDay(to) ? to : undefined,
  };

  const entries = useInfiniteQuery({
    // The filters are part of the key, so changing one fetches afresh.
    queryKey: [
      "audit",
      outcome,
      command,
      filters.actor_type ?? "",
      filters.actor_id ?? "",
      filters.from_day ?? "",
      filters.to_day ?? "",
    ],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET("/api/audit", {
        params: { query: listQuery(filters, PAGE_SIZE, pageParam) },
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
      <div className="filters">
        <label>
          Outcome
          <select
            className="log-field"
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
            className="log-field"
            value={command}
            onChange={(event) => setCommand(event.target.value)}
          >
            <option value="">All</option>
            {actions.map(({ name, phrase }) => (
              <option key={name} value={name}>
                {phrase}
              </option>
            ))}
          </select>
        </label>
        <label>
          Actor
          <select
            className="log-field"
            value={actor}
            onChange={(event) => setActor(event.target.value)}
          >
            <option value="">All</option>
            {actors.map((one) => (
              <option key={actorChoice(one)} value={actorChoice(one)}>
                {one.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          From
          <input
            className="log-field"
            type="date"
            value={from}
            min={FIRST_DAY}
            max={LAST_DAY}
            onChange={(event) => setFrom(event.target.value)}
          />
        </label>
        <label>
          To
          <input
            className="log-field"
            type="date"
            value={to}
            min={FIRST_DAY}
            max={LAST_DAY}
            onChange={(event) => setTo(event.target.value)}
          />
        </label>
      </div>
      {/* Two lines under the filters, drawn with the page whatever the
          list holds: what the log is, and what a day and a time mean. */}
      <p className="log-note">
        Every call of a command is kept here. An entry is never changed or
        deleted.
      </p>
      <p className="log-note">
        From and To are days in UTC. A time in the table is in your own time
        zone, and a file holds it in UTC.
      </p>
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
        {/* The log as a file, of the filters as they stand: drawn anew
            when a filter changes, so that a file that was being made for
            the filters before is given up. */}
        <DownloadLog key={JSON.stringify(filters)} filters={filters} />
        <div className="table-card">
          <table className="audit">
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Actor</th>
                <th scope="col">Action</th>
                <th scope="col">What</th>
                <th scope="col">Outcome</th>
                <th scope="col">Association</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((entry) => (
                <EntryRow key={entry.id} entry={entry} />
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

/** One entry of the log, as a row of the table. */
function EntryRow({ entry }: { entry: AuditEntry }) {
  const address = addressUnder(entry);
  return (
    <tr>
      {/* Many entries share a minute, and their order matters. */}
      <td>
        <Time value={entry.occurred_at} seconds />
      </td>
      {/* The actor's label, and under it, for a staff member who has a
          name, the email address: the log never rests on a name. */}
      <td>
        {entry.actor_label}
        {address !== null && (
          <>
            {" "}
            <span className="actor-email">{address}</span>
          </>
        )}
      </td>
      {/* Two lines: the phrase, done where the call was carried out and
          proposed for every other outcome, and under it the command's name
          as stored. */}
      <td>
        <span className="command-phrase">
          {entryPhrase(entry.command_name, entry.outcome)}
        </span>{" "}
        <span className="command-name">{entry.command_name}</span>
      </td>
      {/* What the entry's command touched: two entries of one command that
          touched two things read apart here. */}
      <td>
        <What entry={entry} />
      </td>
      <td>
        <span className={pillClass(OUTCOME[entry.outcome])}>
          {OUTCOME[entry.outcome].text}
        </span>
      </td>
      <td>{associationText(entry)}</td>
    </tr>
  );
}
