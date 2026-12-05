// Owner emails: the owners' emails that were taken in, and beside them the
// one the address names (docs/specs/m4-2-1-owner-emails.md, "The page").
// The list opens on the emails that are not finished, and stands alone, at
// the full width, until the address names an email. The form that adds an
// email waits behind a button.
//
// A row says whose record the sender's address is on today, by the
// server's one rule, under the sender's line as the email wrote it. A
// person answers an email in parts, each with the section or the figure it
// rests on, and finalizes the letter code writes from them, or sets the
// email aside. The product sends nothing: a reply here is a letter for a
// person to send.
//
// The page reads who is signed in from the session the app holds and asks
// nothing for it: drawn without one, and for the read-only role, it offers
// no button.
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { SESSION_KEY } from "../../session";
import { WAITING_KEY } from "../../shell/waiting";
import { NOT_FINISHED, OWNER_EMAIL, pillClass } from "../../states";
import { AddEmail } from "./AddEmail";
import { EmailPane } from "./EmailPane";
import {
  actingUser,
  FILTERS,
  type Filter,
  filterOf,
  LIST_KEY,
  ownerEmailAddress,
  PAGE_SIZE,
  type RowPage,
  statusAsked,
} from "./reading";
import { senderLine } from "./sender";
import { recordWords, SENDS_NOTHING, subjectText } from "./words";

/** A choice of the list in words: the word the lists of what is decided
 * one by one open on, a finished email's state by the one table, and
 * "All". */
function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : OWNER_EMAIL[filter].text;
}

export function OwnerEmails() {
  // The open email is the one the address names: the page keeps none in
  // its memory, and opens none unasked.
  const { emailId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Who is signed in, as the app's one session holds it. It is read and
  // never asked for: a page drawn without one offers no button.
  const user = actingUser(
    queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null,
  );
  const filter = filterOf(searchParams.get("status"));
  // Whether the form that adds an email is open. It opens by its button,
  // which is not drawn while it is open, and when it closes the keyboard's
  // place is put on that button.
  const [adding, setAdding] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const wasAdding = useRef(false);
  useEffect(() => {
    if (wasAdding.current && !adding) {
      opener.current?.focus();
    }
    wasAdding.current = adding;
  }, [adding]);

  const emails = useInfiniteQuery({
    queryKey: [...LIST_KEY, filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RowPage> => {
      const { data, response } = await api.GET("/api/owner-emails", {
        params: {
          query: {
            status: statusAsked(filter),
            limit: PAGE_SIZE,
            cursor: pageParam,
          },
        },
      });
      if (!data) {
        throw new Error(`GET owner emails answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address of the list, or of one email beside it, with the choice
   * of the address kept unless another is given. */
  function pathOf(
    id: string | undefined,
    search: string = searchParams.toString(),
  ): string {
    return ownerEmailAddress(id, search);
  }

  /** What waits has changed: the count beside the side link is asked
   * again (look rule 4). A page says so once for a command that was
   * carried out, and at no other time. */
  function waitingChanged() {
    void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  }

  /** The list has changed: every choice of it. */
  function listChanged() {
    return queryClient.invalidateQueries({ queryKey: LIST_KEY });
  }

  /** The shown list, asked again; resolves to whether it was answered. */
  async function listAgain(): Promise<boolean> {
    return !(await emails.refetch()).isError;
  }

  return (
    <section className="owner-emails-page">
      <h1>Owner emails</h1>
      <p className="owner-email-note">{SENDS_NOTHING}</p>
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open email stays.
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
        {user !== null && !adding && (
          <button type="button" ref={opener} onClick={() => setAdding(true)}>
            Add an owner's email
          </button>
        )}
      </div>
      {/* The form opens under the row of the choice and above the list, as
          a card of its own. */}
      {user !== null && adding && (
        <AddEmail
          user={user}
          onAdded={async (id) => {
            // An email was added: what waits has changed, once.
            waitingChanged();
            await listChanged();
            setAdding(false);
            navigate(pathOf(id));
          }}
          onRefresh={listAgain}
          onCancel={() => setAdding(false)}
        />
      )}
      <div className="owner-email-columns">
        <div className="owner-email-list">{list()}</div>
        {/* The pane stands only while the address names an email. In the
            page it follows the list; where the two stand one under the
            other, the style sheet puts it before the list. An email keeps
            its own state: another's is not carried over. */}
        {emailId !== undefined && (
          <EmailPane
            key={emailId}
            emailId={emailId}
            user={user}
            listAddress={pathOf(undefined)}
            waitingChanged={waitingChanged}
            listChanged={listChanged}
            listAgain={listAgain}
          />
        )}
      </div>
    </section>
  );

  function list() {
    if (emails.isPending) {
      return <p className="status">Loading the emails…</p>;
    }
    if (emails.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the emails.{" "}
          <button type="button" onClick={() => emails.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    // The rows stand in the server's order, newest first: the page sorts
    // nothing.
    const rows = emails.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      if (filter !== "waiting") {
        return <p className="status">No emails to show.</p>;
      }
      // Nothing waits: the finished emails are behind the choice. The link
      // leads to the same address with every email asked for.
      return (
        <p className="status">
          No email waits.{" "}
          <Link to={pathOf(emailId, "status=all")}>Show all emails</Link>
        </p>
      );
    }
    return (
      <>
        <div className="table-card">
          <table className="owner-email-table">
            <thead>
              <tr>
                <th scope="col">Received</th>
                <th scope="col">From</th>
                <th scope="col">Subject</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.id}
                  className={row.id === emailId ? "chosen" : undefined}
                >
                  <td className="owner-email-day">
                    {dayInWords(row.received_date)}
                  </td>
                  {/* The sender's line as the email wrote it, as text, with
                      places to break at its address, and under it whose
                      record the address is on today: a block of its own,
                      so that the list gains no column. */}
                  <td>
                    <span className="owner-email-from">
                      {senderLine(row.from_address)}
                    </span>
                    <span className="owner-email-record">
                      {recordWords(row.sender)}
                    </span>
                  </td>
                  <td>
                    {/* Opening an email is a step of the browser's history:
                        its address, with the list's choice kept. A subject
                        is text and is shown as text. */}
                    <Link
                      className="row-link"
                      to={pathOf(row.id)}
                      aria-current={row.id === emailId ? "page" : undefined}
                    >
                      {subjectText(row.subject)}
                    </Link>
                  </td>
                  <td>
                    <span className={pillClass(OWNER_EMAIL[row.status])}>
                      {OWNER_EMAIL[row.status].text}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {emails.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={emails.isFetchingNextPage}
            onClick={() => emails.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
