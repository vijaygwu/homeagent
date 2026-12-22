// Owner questions: what owners asked in the portal, and beside the list the
// question the address names (docs/specs/m4-3-homeowner-assistant.md, "What
// the staff see"). The list opens on the questions that are not finished,
// and stands alone until the address names one. A person replies to a
// question, which the owner reads in the portal, or closes it.
//
// The page reads who is signed in from the session the app holds and asks
// nothing for it: drawn without one, and for the read-only role, it offers
// no form and no button that acts.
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
import { NOT_FINISHED, OWNER_QUESTION, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { QuestionPane } from "./QuestionPane";
import {
  ASSOCIATIONS_KEY,
  ASSOCIATIONS_PAGE_SIZE,
  actingUser,
  associationOf,
  FILTERS,
  type Filter,
  filterOf,
  LIST_KEY,
  ownerQuestionAddress,
  PAGE_SIZE,
  type RowPage,
  statusAsked,
} from "./reading";

/** A choice of the list in words. */
function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : OWNER_QUESTION[filter].text;
}

export function OwnerQuestions() {
  // The open question is the one the address names.
  const { questionId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const user = actingUser(
    queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null,
  );
  const filter = filterOf(searchParams.get("status"));
  const associationId = associationOf(searchParams.get("association_id"));

  const questions = useInfiniteQuery({
    queryKey: [...LIST_KEY, filter, associationId ?? null],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RowPage> => {
      const { data, response } = await api.GET("/api/owner-questions", {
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
        throw new Error(`GET owner questions answered ${response.status}`);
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
  const rows = questions.data?.pages.flatMap((page) => page.items) ?? [];

  /** The address of the list, or of one question beside it, with the
   * choices of the address kept unless others are given. */
  function pathOf(
    id: string | undefined,
    search: string = searchParams.toString(),
  ): string {
    return ownerQuestionAddress(id, search);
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
    <section className="owner-questions">
      <h1>Owner questions</h1>
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open question stays.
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
                  {rows[0]?.association_name ?? "The association chosen"}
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
      <div className="owner-question-columns">
        <div className="owner-question-list">{list()}</div>
        {/* A question keeps its own state: another's typed reply is not
            carried over. */}
        {questionId !== undefined && (
          <QuestionPane
            key={questionId}
            questionId={questionId}
            user={user}
            listAddress={pathOf(undefined)}
            waitingChanged={() => {
              void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
            }}
            listChanged={() =>
              queryClient.invalidateQueries({ queryKey: LIST_KEY })
            }
            listAgain={async () => !(await questions.refetch()).isError}
          />
        )}
      </div>
    </section>
  );

  function list() {
    if (questions.isPending) {
      return <p className="status">Loading the questions…</p>;
    }
    if (questions.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the questions.{" "}
          <button type="button" onClick={() => questions.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (rows.length === 0) {
      if (filter !== "waiting") {
        return <p className="status">No questions to show.</p>;
      }
      return (
        <p className="status">
          No question waits.{" "}
          <Link to={pathOf(questionId, searchWith("status", "all").toString())}>
            Show all questions
          </Link>
        </p>
      );
    }
    // The rows stand in the server's order, newest first.
    return (
      <>
        <div className="table-card">
          <table className="owner-question-table">
            <thead>
              <tr>
                <th scope="col">Asked</th>
                <th scope="col">From</th>
                <th scope="col">Question</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.id}
                  className={row.id === questionId ? "chosen" : undefined}
                >
                  <td className="owner-question-day">
                    {dayInWords(row.asked_on)}
                  </td>
                  {/* Who asked, and under it the home and its association,
                      a block of its own, so that the list gains no
                      column. */}
                  <td>
                    <span className="owner-question-asker">{row.asked_by}</span>
                    <span className="owner-question-home">
                      Home {row.unit_label}
                      {BETWEEN}
                      {row.association_name}
                    </span>
                  </td>
                  <td>
                    {/* The whole text is here, and the style sheet shows
                        its first lines. */}
                    <Link
                      className="row-link"
                      to={pathOf(row.id)}
                      aria-current={row.id === questionId ? "page" : undefined}
                    >
                      <span className="owner-question-words">{row.text}</span>
                    </Link>
                  </td>
                  <td>
                    <span className={pillClass(OWNER_QUESTION[row.status])}>
                      {OWNER_QUESTION[row.status].text}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {questions.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={questions.isFetchingNextPage}
            onClick={() => questions.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
