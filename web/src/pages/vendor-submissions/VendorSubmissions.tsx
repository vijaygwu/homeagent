// The invoice inbox's second tab: the invoices vendors sent from their
// portal, and beside the list the one the address names
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the staff see"). The
// list opens on those that wait, oldest first, and stands alone until the
// address names one. A person records its bill or returns it.
//
// The page reads who is signed in from the session the app holds and asks
// nothing for it: drawn without one, and for the read-only role, it offers
// no form and no button that acts. What a vendor typed is data: it is shown
// as text, and nothing here sets HTML.
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { formatCents } from "../../money";
import { SESSION_KEY } from "../../session";
import {
  NOT_FINISHED,
  pillClass,
  standingState,
  VENDOR_SUBMISSION,
} from "../../states";
import { today } from "../../today";
import { InboxTabs } from "./InboxTabs";
import {
  actingUser,
  FILTERS,
  type Filter,
  filterOf,
  LIST_KEY,
  PAGE_SIZE,
  type Row,
  type RowPage,
  submissionAddress,
} from "./reading";
import { SubmissionView } from "./SubmissionView";
import { NONE, NONE_WAITS, TYPED_BY_THE_VENDOR } from "./words";

/** A choice of the list in words. */
function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : VENDOR_SUBMISSION[filter].text;
}

export function VendorSubmissions() {
  const { submissionId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const user = actingUser(
    queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null,
  );
  const filter = filterOf(searchParams.get("status"));
  // The reader's own day, for each vendor's standing: the day the page was
  // opened on, so that no reading changes under an open form.
  const [on] = useState(() => today());
  // The one whose bill a person is recording, or none. The open form is the
  // page's and not the address's, and takes the list's place.
  const [recordingFor, setRecordingFor] = useState<string | null>(null);
  if (recordingFor !== null && recordingFor !== submissionId) {
    setRecordingFor(null);
  }
  const recording = recordingFor !== null && recordingFor === submissionId;

  const submissions = useInfiniteQuery({
    queryKey: [...LIST_KEY, filter, on],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RowPage> => {
      const { data, response } = await api.GET("/api/vendor-submissions", {
        params: {
          query: {
            status: filter === "all" ? undefined : filter,
            on,
            limit: PAGE_SIZE,
            cursor: pageParam,
          },
        },
      });
      if (!data) {
        throw new Error(`GET vendor submissions answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address of the list, or of one beside it, with the list's choice
   * kept. */
  function pathOf(id: string | undefined): string {
    return submissionAddress(id, searchParams.toString());
  }

  return (
    <section className="vendor-submissions">
      <h1>Invoice inbox</h1>
      <InboxTabs />
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open one stays.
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
      </div>
      <div className="inbox">
        {!recording && <div className="inbox-list">{list()}</div>}
        {/* Each keeps its own state: what was typed for another is not
            carried over. */}
        {submissionId !== undefined && (
          <SubmissionView
            key={submissionId}
            submissionId={submissionId}
            on={on}
            user={user}
            recording={recording}
            onRecording={(open) => setRecordingFor(open ? submissionId : null)}
            pathOf={pathOf}
          />
        )}
      </div>
    </section>
  );

  function list() {
    if (submissions.isPending) {
      return <p className="status">Loading the invoices…</p>;
    }
    if (submissions.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the invoices.{" "}
          <button type="button" onClick={() => submissions.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = submissions.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return (
        <p className="status">{filter === "waiting" ? NONE_WAITS : NONE}</p>
      );
    }
    // The rows stand in the server's order.
    return (
      <>
        <table className="submission-table">
          <thead>
            <tr>
              <th scope="col">Sent</th>
              <th scope="col">Vendor</th>
              <th scope="col">Association</th>
              <th scope="col">Invoice</th>
              <th scope="col" className="number">
                Amount
              </th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <SubmissionRow
                key={row.id}
                row={row}
                to={pathOf(row.id)}
                chosen={row.id === submissionId}
              />
            ))}
          </tbody>
        </table>
        {submissions.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={submissions.isFetchingNextPage}
            onClick={() => submissions.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}

function SubmissionRow({
  row,
  to,
  chosen,
}: {
  row: Row;
  to: string;
  chosen: boolean;
}) {
  const mark = standingState(row.vendor.standing);
  const state = VENDOR_SUBMISSION[row.status];
  return (
    <tr className={chosen ? "chosen" : undefined}>
      <td className="submission-day">{dayInWords(row.sent_on)}</td>
      <td className="submission-name">
        <Link
          className="row-link"
          to={to}
          aria-current={chosen ? "page" : undefined}
        >
          {row.vendor.name}
        </Link>
        {/* The vendor's standing where it is not good, under the name: the
            list gains no column for it. */}
        {mark !== null && (
          <span className="submission-under">
            <span className={pillClass(mark)}>{mark.text}</span>
          </span>
        )}
      </td>
      <td className="submission-name">
        {row.association.name}
        {row.association.id === null && (
          <span className="submission-under">{TYPED_BY_THE_VENDOR}</span>
        )}
      </td>
      <td className="submission-name">
        {row.invoice_number}
        <span className="submission-under submission-day">
          {dayInWords(row.invoice_date)}
        </span>
      </td>
      <td className="number">{formatCents(row.amount_cents)}</td>
      <td>
        <span className={pillClass(state)}>{state.text}</span>
      </td>
    </tr>
  );
}
