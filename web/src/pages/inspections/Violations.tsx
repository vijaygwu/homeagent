// The violations of an association, and one violation open beside the list
// (docs/specs/m4-7-1-inspections.md, "Violations" and "A violation"). The
// frame draws this view at `/associations/:id/inspections/violations` and
// at `/associations/:id/inspections/violations/:violationId`, and hands it
// what `ViolationsProps` holds; the filter is the view's own to read from
// the address.
//
// The list opens on the violations that are not closed, with the choice
// of its filter in the address, and stands in the order the server gives
// it: the page sorts nothing. A row holds what a person needs to weigh the
// violation without opening it. The home's label is the link, and opens
// the violation beside the list; the view stays drawn while the open
// violation changes, so the browser's Back returns to the list as it
// stood, under its filter and with the rows it had loaded.
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import {
  dueState,
  pillClass,
  RULE_KIND,
  VIOLATION,
  VIOLATIONS_CLOSED,
  VIOLATIONS_OPEN,
} from "../../states";
import { today } from "../../today";
import {
  type FrameProps,
  type ViolationFilter,
  type ViolationRow,
  violationAddress,
  violationsAddress,
} from "./reading";
import { ViolationPane } from "./ViolationPane";

/** What the frame hands the view of the violations: what every view is
 * handed, and the violation the address names, where it names one. */
export type ViolationsProps = FrameProps & { violationId: string | undefined };

// How many violations one request asks for.
const PAGE_SIZE = 50;

// The choices of the filter Status, in their order, each with its words.
// The first is what the list opens on, and the address holds nothing for
// it. The words of the two that are one state each are that state's, and
// the two that stand for two states each are the one table's as well.
const FILTERS: readonly [ViolationFilter, string][] = [
  ["open", VIOLATIONS_OPEN],
  ["to_notice", VIOLATION.to_notice.text],
  ["noticed", VIOLATION.noticed.text],
  ["closed", VIOLATIONS_CLOSED],
  ["all", "All"],
];

/** The filter an address names: one of the five, and the first for
 * anything else and for none. */
function filterOf(value: string | null): ViolationFilter {
  return FILTERS.find(([filter]) => filter === value)?.[0] ?? "open";
}

/**
 * What a row shows of its latest notice: the number, under it the day to
 * put it right by, and under that, for a violation that is not closed
 * whose day is before the reader's own day `on`, the mark the one table
 * of states gives. A violation whose day is that day is not marked, a
 * closed one never is, and no count of days is written.
 */
function NoticeCell({ row, on }: { row: ViolationRow; on: string }) {
  if (row.notice === null) {
    return null;
  }
  const mark = dueState(row.notice.cure_by, on, row.closed === null);
  return (
    <>
      <span className="day-line">{row.notice.number}</span>
      <span className="day-line">{dayInWords(row.notice.cure_by)}</span>
      {mark !== null && <span className={pillClass(mark)}>{mark.text}</span>}
    </>
  );
}

export function Violations(props: ViolationsProps) {
  const { associationId, violationId } = props;
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const filter = filterOf(searchParams.get("status"));
  // What the address holds for the filter: nothing for the first choice.
  const status = filter === "open" ? null : filter;

  const violations = useInfiniteQuery({
    // The filter is part of the key, so changing it asks afresh.
    queryKey: ["violations", associationId, filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/violations",
        {
          params: {
            path: { association_id: associationId },
            query: { status: filter, limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (!data) {
        throw new Error(`GET violations answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address of the list, or of one violation beside it, under a
   * choice of the filter. */
  function addressOf(id: string | undefined, under: string | null): string {
    return id === undefined
      ? violationsAddress(associationId, { status: under })
      : violationAddress(associationId, id, { status: under });
  }

  /** The list is asked again when a command of the pane was carried out,
   * or may have been: under every choice of the filter it was read by. */
  async function listAgain() {
    await queryClient.invalidateQueries({
      queryKey: ["violations", associationId],
    });
  }

  return (
    <>
      <div className="inspection-tools">
        <label>
          Status
          <select
            value={filter}
            onChange={(event) => {
              // The address changes and the open violation stays.
              const chosen = filterOf(event.target.value);
              navigate(
                addressOf(violationId, chosen === "open" ? null : chosen),
              );
            }}
          >
            {FILTERS.map(([value, words]) => (
              <option key={value} value={value}>
                {words}
              </option>
            ))}
          </select>
        </label>
      </div>
      {/* The table has six columns: its list is given more of the row
          beside an open violation than a round's is. */}
      <div className="inspection-columns inspection-columns-wide">
        <div className="inspection-list">{list()}</div>
        {/* The pane stands only while the address names a violation. In
            the page it follows the list; where the two stand one under the
            other, the style sheet puts it before the list. */}
        {violationId !== undefined && (
          <div className="inspection-pane">
            <p className="inspection-pane-close">
              <Link to={addressOf(undefined, status)}>Close</Link>
            </p>
            {/* A violation keeps its own state: another's is not carried
                over. */}
            <ViolationPane
              key={violationId}
              {...props}
              violationId={violationId}
              listAgain={listAgain}
            />
          </div>
        )}
      </div>
    </>
  );

  function list() {
    if (violations.isPending) {
      return <p className="status">Loading the violations…</p>;
    }
    // A reading that failed is shown as that, also where an earlier one
    // was answered: the list is asked again after a command, and what it
    // then shows must not be what stood before.
    if (violations.isError) {
      return (
        <p className="error" role="alert">
          Could not load the violations.{" "}
          <button type="button" onClick={() => violations.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    // The rows stand in the server's order: those that are not closed
    // first, by the day each is due an act, and the closed after them.
    const rows = violations.data.pages.flatMap((page) => page.items);
    // The reader's own day, as the list is drawn: what a mark is of.
    const on = today();
    return (
      <>
        <div className="table-card">
          {rows.length === 0 ? (
            <p className="status">No violation to show.</p>
          ) : (
            <table className="inspection-violations">
              <caption>Violations</caption>
              <thead>
                <tr>
                  <th scope="col">Home</th>
                  <th scope="col">Kind</th>
                  <th scope="col">First seen</th>
                  <th scope="col">Last seen</th>
                  <th scope="col">Notice</th>
                  <th scope="col">State</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.id}
                    className={row.id === violationId ? "chosen" : undefined}
                  >
                    {/* The home's label opens the violation beside the
                        list; its street stands under it. */}
                    <td>
                      <Link
                        className="row-link"
                        to={addressOf(row.id, status)}
                        aria-current={
                          row.id === violationId ? "page" : undefined
                        }
                      >
                        {row.unit.label}
                      </Link>
                      <span className="inspection-violation-street">
                        {row.unit.street}
                      </span>
                    </td>
                    <td>{RULE_KIND[row.kind].name}</td>
                    {/* A day stays on one line. */}
                    <td>
                      <span className="nowrap">
                        {dayInWords(row.first_seen)}
                      </span>
                    </td>
                    <td>
                      <span className="nowrap">
                        {dayInWords(row.last_seen)}
                      </span>
                    </td>
                    {/* The latest notice's number and, under it, the day
                        to put it right by and the mark of a violation
                        past that day: the list gains no column. A
                        violation with no notice has an empty cell. */}
                    <td>
                      <NoticeCell row={row} on={on} />
                    </td>
                    <td>
                      <span className={pillClass(VIOLATION[row.status])}>
                        {VIOLATION[row.status].text}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        {violations.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={violations.isFetchingNextPage}
            onClick={() => violations.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
