// Architectural requests: what owners asked to change about the outside of
// their homes, and beside the list the request the address names
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"). The
// list opens on the requests that wait for a decision, the first due first,
// and stands alone until the address names one. The association decides
// outside the product, and a person records it here.
//
// The page reads who is signed in from the session the app holds and asks
// nothing for it: drawn without one, and for a role that may not act, it
// offers no button that acts.
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { type Association, api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { SESSION_KEY } from "../../session";
import { WAITING_KEY } from "../../shell/waiting";
import {
  ARCHITECTURAL_REQUEST,
  CHANGE_KIND,
  dueState,
  NOT_FINISHED,
  pillClass,
  SILENCE_APPROVES,
  type State,
} from "../../states";
import { BETWEEN } from "../../things";
import { today } from "../../today";
import { RequestPane } from "./RequestPane";
import {
  ASSOCIATIONS_KEY,
  ASSOCIATIONS_PAGE_SIZE,
  actingUser,
  architecturalRequestAddress,
  associationOf,
  FILTERS,
  type Filter,
  filterOf,
  LIST_KEY,
  PAGE_SIZE,
  type Row,
  type RowPage,
  statusAsked,
} from "./reading";
import { decideByWords, NONE, NONE_WAITS } from "./words";

/** A choice of the list in words. */
function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : ARCHITECTURAL_REQUEST[filter].text;
}

/** The day under the day a request was sent, on one that waits, and under
 * it the mark of one whose day is before the reader's own. */
function DecideByLine({ row, on }: { row: Row; on: string }) {
  if (row.status !== "waiting") {
    return null;
  }
  const mark = dueState(row.decide_by, on, true);
  return (
    <>
      <span className="day-line architectural-decide-by">
        {decideByWords(row.decide_by)}
      </span>
      {mark !== null && <span className={pillClass(mark)}>{mark.text}</span>}
    </>
  );
}

/** That the documents count a silence as an approval, or may. The sentence
 * itself is read in the pane. */
function SilencePill({ row }: { row: Row }) {
  let state: State | null = null;
  if (row.silence_approves) {
    state = SILENCE_APPROVES.approves;
  } else if (row.silence_may_approve) {
    state = SILENCE_APPROVES.may_approve;
  }
  return (
    state !== null && (
      <span className="architectural-silence">
        <span className={pillClass(state)}>{state.text}</span>
      </span>
    )
  );
}

export function ArchitecturalRequests() {
  // The open request is the one the address names.
  const { requestId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const user = actingUser(
    queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null,
  );
  const filter = filterOf(searchParams.get("status"));
  const associationId = associationOf(searchParams.get("association_id"));

  const requests = useInfiniteQuery({
    queryKey: [...LIST_KEY, filter, associationId ?? null],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RowPage> => {
      const { data, response } = await api.GET("/api/architectural-requests", {
        params: {
          query: {
            status: statusAsked(filter),
            association_id: associationId,
            limit: PAGE_SIZE,
            cursor: pageParam,
          },
        },
      });
      if (!data) {
        throw new Error(
          `GET architectural requests answered ${response.status}`,
        );
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  // Every association of the company, for the choice: each page, until
  // there is no next one.
  const associations = useQuery({
    queryKey: ASSOCIATIONS_KEY,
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
  const choices = associations.data ?? [];
  const rows = requests.data?.pages.flatMap((page) => page.items) ?? [];

  /** The address of the list, or of one request beside it, with the
   * choices of the address kept unless others are given. */
  function pathOf(
    id: string | undefined,
    search: string = searchParams.toString(),
  ): string {
    return architecturalRequestAddress(id, search);
  }

  /** The choices of the address with one of them changed; an empty value
   * takes it out. */
  function searchWith(name: string, value: string): URLSearchParams {
    const next = new URLSearchParams(searchParams);
    if (value === "") {
      next.delete(name);
    } else {
      next.set(name, value);
    }
    return next;
  }

  return (
    <section className="architectural-requests">
      <h1>Architectural requests</h1>
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open request stays.
              setSearchParams(searchWith("status", event.target.value))
            }
          >
            {FILTERS.map((option) => (
              <option key={option} value={option === "waiting" ? "" : option}>
                {filterText(option)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Association
          <select
            value={associationId ?? ""}
            onChange={(event) =>
              setSearchParams(searchWith("association_id", event.target.value))
            }
          >
            <option value="">All associations</option>
            {/* The address can name one the choice does not hold, or does
                not hold yet: it is still what the list is asked with. */}
            {associationId !== undefined &&
              !choices.some((choice) => choice.id === associationId) && (
                <option value={associationId}>
                  {rows[0]?.association.name ?? "The association chosen"}
                </option>
              )}
            {choices.map((choice) => (
              <option key={choice.id} value={choice.id}>
                {choice.name}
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
      </div>
      <div className="architectural-columns">
        <div className="architectural-list">{list()}</div>
        {/* A request keeps its own state: what was typed for another is
            not carried over. */}
        {requestId !== undefined && (
          <RequestPane
            key={requestId}
            requestId={requestId}
            user={user}
            addressOf={pathOf}
            waitingChanged={() => {
              void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
            }}
            listChanged={() =>
              queryClient.invalidateQueries({ queryKey: LIST_KEY })
            }
          />
        )}
      </div>
    </section>
  );

  function list() {
    if (requests.isPending) {
      return <p className="status">Loading the requests…</p>;
    }
    if (requests.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the requests.{" "}
          <button type="button" onClick={() => requests.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (rows.length === 0) {
      if (filter !== "waiting") {
        return <p className="status">{NONE}</p>;
      }
      return (
        <p className="status">
          {NONE_WAITS}{" "}
          <Link to={pathOf(requestId, searchWith("status", "all").toString())}>
            Show all requests
          </Link>
        </p>
      );
    }
    // The rows stand in the server's order. The day is the reader's own: a
    // mark is of it.
    const on = today();
    return (
      <>
        <div className="table-card">
          <table className="architectural-table">
            <thead>
              <tr>
                <th scope="col">Sent</th>
                <th scope="col">From</th>
                <th scope="col">Request</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.id}
                  className={row.id === requestId ? "chosen" : undefined}
                >
                  {/* The day it was sent and, under it, the day to decide it
                      by with its mark: the list gains no column. */}
                  <td>
                    <span className="day-line">{dayInWords(row.sent_on)}</span>
                    <DecideByLine row={row} on={on} />
                  </td>
                  <td>
                    <span className="architectural-owner">
                      {row.person.full_name}
                    </span>
                    <span className="architectural-home">
                      Home {row.unit.label}
                      {BETWEEN}
                      {row.association.name}
                    </span>
                  </td>
                  <td>
                    <Link
                      className="row-link"
                      to={pathOf(row.id)}
                      aria-current={row.id === requestId ? "page" : undefined}
                    >
                      <span className="architectural-kind">
                        {CHANGE_KIND[row.kind]}
                      </span>{" "}
                      {/* The server sends the text's beginning, and the style
                          sheet shows its first lines. */}
                      <span className="architectural-words">
                        {row.text_start}
                      </span>
                    </Link>
                  </td>
                  <td>
                    <span
                      className={pillClass(ARCHITECTURAL_REQUEST[row.status])}
                    >
                      {ARCHITECTURAL_REQUEST[row.status].text}
                    </span>
                    <SilencePill row={row} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {requests.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={requests.isFetchingNextPage}
            onClick={() => requests.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
