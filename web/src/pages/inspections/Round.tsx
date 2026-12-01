// One round, and one photograph open beside its list
// (docs/specs/m4-7-1-inspections.md, "A round" and "A photograph"). The
// frame draws this view at `/associations/:id/inspections/rounds/:roundId`
// and hands it what `RoundProps` holds; the filter and the open photograph
// are the view's own to read from the address.
//
// The list opens on the photographs nobody has recorded a finding on, and
// keeps the choice of its filter in the address as `?state=`. A home's
// label is the link that opens its photograph beside the list, at
// `?photograph=`: the row is marked, and the browser's Back returns to
// the list as it stood. A person who may act adds a photograph through
// the form the button opens in place, where this copy takes one in.
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { PHOTOGRAPH, pillClass, RULE_KIND, VIOLATION } from "../../states";
import { AddPhotograph } from "./AddPhotograph";
import { useKeyboardPlace } from "./forms";
import { PhotographPane } from "./PhotographPane";
import {
  type FrameProps,
  type RoundFilter,
  type RoundPhotograph,
  type RoundPhotographs,
  roundAddress,
} from "./reading";
import { refusalWords } from "./refusals";

/** What the frame hands the view of a round: what every view is handed,
 * and the round the address names. */
export type RoundProps = FrameProps & { roundId: string };

// The choices of the filter **Show**, in their order. The first is what
// the list opens on: what nobody has decided yet.
const FILTERS: RoundFilter[] = ["no_finding", "finding_recorded", "all"];
const OPENS_ON: RoundFilter = "no_finding";

// How many photographs the list is asked for at a time.
const PAGE_SIZE = 50;

// The heading of the round, which names the table of its photographs.
const HEADING_ID = "inspection-round-heading";

/** The choice an address holds in `?state=`; none where it holds no
 * choice of the filter. */
function choiceOf(text: string | null): RoundFilter | null {
  return FILTERS.find((one) => one === text) ?? null;
}

/** The words of a choice: a state's own, or that every photograph is
 * shown. */
function choiceWords(filter: RoundFilter): string {
  return filter === "all" ? "All" : PHOTOGRAPH[filter].text;
}

/**
 * What a row says of its photograph's findings: each finding's kind and
 * what was seen, with the word of a violation that was withdrawn beside
 * the kind of a finding that was taken back; or, for a photograph that
 * holds none, the words of its state.
 */
function FindingsOf({ photograph }: { photograph: RoundPhotograph }) {
  if (photograph.findings.length === 0) {
    return (
      <span className={pillClass(PHOTOGRAPH[photograph.state])}>
        {PHOTOGRAPH[photograph.state].text}
      </span>
    );
  }
  return (
    <>
      {photograph.findings.map((finding) => (
        <div key={finding.id} className="inspection-finding">
          <p className="inspection-finding-kind">
            {RULE_KIND[finding.kind].name}
            {finding.taken_back && (
              <>
                {" "}
                <span className={pillClass(VIOLATION.withdrawn)}>
                  {VIOLATION.withdrawn.text}
                </span>
              </>
            )}
          </p>
          <p className="inspection-finding-seen">{finding.observation}</p>
        </div>
      ))}
    </>
  );
}

export function Round(props: RoundProps) {
  const {
    associationId,
    roundId,
    reading,
    user,
    mayAct,
    readAgain,
    waitingChanged,
  } = props;
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // The choice the address holds, which every address of this view keeps;
  // and the filter the list is under.
  const kept = choiceOf(searchParams.get("state"));
  const filter = kept ?? OPENS_ON;
  // The photograph open beside the list, where the address names one.
  const openId = searchParams.get("photograph") || null;
  // Whether the form that adds a photograph is open. It opens by its
  // button, which is not drawn while it is open.
  const [adding, setAdding] = useState(false);
  const { form, opener } = useKeyboardPlace(adding);

  const listKey = ["inspection-round", roundId];
  const photographs = useInfiniteQuery({
    // The filter is part of the key, so changing it fetches afresh.
    queryKey: [...listKey, filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<RoundPhotographs | null> => {
      const { data, response } = await api.GET(
        "/api/inspection-rounds/{round_id}/photographs",
        {
          params: {
            path: { round_id: roundId },
            query: {
              // Every photograph is asked for with no state at all.
              state: filter === "all" ? undefined : filter,
              cursor: pageParam,
              limit: PAGE_SIZE,
            },
          },
        },
      );
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: no round of the company has that id, or the
        // address holds no id at all.
        return null;
      }
      throw new Error(`GET round photographs answered ${response.status}`);
    },
    getNextPageParam: (lastPage) => lastPage?.next_cursor ?? undefined,
  });

  /** The page's reading and then the round's list, under every choice of
   * its filter: after a command of this view. It gives whether the page's
   * reading was answered. */
  async function readRoundAgain(): Promise<boolean> {
    const answered = await readAgain();
    await queryClient.invalidateQueries({ queryKey: listKey });
    return answered;
  }

  /** An address of this round that keeps the choice of the filter. */
  function addressOf(photograph: string | null): string {
    return roundAddress(associationId, roundId, { state: kept, photograph });
  }

  const first = photographs.data?.pages[0];
  // A round of another association is no round of this page.
  if (
    photographs.data !== undefined &&
    (first === undefined ||
      first === null ||
      first.round.association_id !== associationId)
  ) {
    return <p className="status">No such round.</p>;
  }
  // The day the round was walked: the list's own, and until that arrives
  // the one the page's reading holds for the round.
  const walkedOn =
    first?.round.walked_on ??
    reading.rounds.find((round) => round.id === roundId)?.walked_on;

  return (
    <>
      {walkedOn !== undefined && (
        <h2 id={HEADING_ID} className="inspection-round-heading">
          Round of {dayInWords(walkedOn)}
        </h2>
      )}
      <div className="inspection-tools">
        <label>
          Show
          <select
            value={filter}
            onChange={(event) =>
              // The address changes and the open photograph stays.
              navigate(
                roundAddress(associationId, roundId, {
                  state: choiceOf(event.target.value),
                  photograph: openId,
                }),
              )
            }
          >
            {FILTERS.map((option) => (
              <option key={option} value={option}>
                {choiceWords(option)}
              </option>
            ))}
          </select>
        </label>
        {/* Where this copy takes no photograph in, the sentence that says
            so stands where the button would. */}
        {!reading.uploads && (
          <p className="inspection-note">
            {refusalWords({ status: 409, code: "uploads_off" })}
          </p>
        )}
        {reading.uploads && mayAct && !adding && (
          <button type="button" ref={opener} onClick={() => setAdding(true)}>
            Add a photograph
          </button>
        )}
      </div>
      {/* The form opens under the row of the filter and above the list. */}
      {reading.uploads && mayAct && adding && (
        <AddPhotograph
          associationId={associationId}
          roundId={roundId}
          form={form}
          readAgain={readRoundAgain}
          onClose={() => setAdding(false)}
        />
      )}
      <div className="inspection-columns">
        <div className="inspection-list">{list()}</div>
        {/* The pane stands only while the address names a photograph. In
            the page it follows the list; where the two stand one under
            the other, the style sheet puts it before the list. */}
        {openId !== null && (
          <div className="inspection-pane">
            <p className="inspection-pane-close">
              <Link to={addressOf(null)}>Close</Link>
            </p>
            {/* A photograph keeps its own state: another's is not carried
                over. */}
            <PhotographPane
              key={openId}
              associationId={associationId}
              reading={reading}
              user={user}
              mayAct={mayAct}
              waitingChanged={waitingChanged}
              roundId={roundId}
              photographId={openId}
              readAgain={readRoundAgain}
              // The address with the photograph is not kept: Back does
              // not lead to a photograph that was withdrawn.
              onClose={() => navigate(addressOf(null), { replace: true })}
            />
          </div>
        )}
      </div>
    </>
  );

  function list() {
    if (photographs.isPending) {
      return <p className="status">Loading the photographs…</p>;
    }
    if (photographs.isError) {
      return (
        <p className="error" role="alert">
          Could not load the photographs.{" "}
          <button type="button" onClick={() => photographs.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    // In the server's order: by the home's label. The page sorts nothing.
    const rows = photographs.data.pages.flatMap((page) => page?.items ?? []);
    return (
      <>
        <div className="table-card">
          {rows.length === 0 ? (
            <p className="status">
              {first?.counts.all === 0
                ? "No photograph yet."
                : "No photograph to show."}
            </p>
          ) : (
            <table
              className="inspection-photographs"
              aria-labelledby={HEADING_ID}
            >
              <thead>
                <tr>
                  <th scope="col">Home</th>
                  <th scope="col">Findings</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((photograph) => (
                  <tr
                    key={photograph.id}
                    className={photograph.id === openId ? "chosen" : undefined}
                  >
                    {/* The label, which opens the photograph, and under
                        it the street. */}
                    <td className="inspection-top">
                      <Link
                        className="row-link nowrap"
                        to={addressOf(photograph.id)}
                        aria-current={
                          photograph.id === openId ? "page" : undefined
                        }
                      >
                        {photograph.unit.label}
                      </Link>
                      <span className="inspection-street">
                        {photograph.unit.street}
                      </span>
                    </td>
                    <td className="inspection-top">
                      <FindingsOf photograph={photograph} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="inspection-note">
            A photograph with no finding says only that nobody recorded one
            here.
          </p>
        </div>
        {photographs.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={photographs.isFetchingNextPage}
            onClick={() => photographs.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
