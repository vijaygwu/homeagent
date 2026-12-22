import { useInfiniteQuery } from "@tanstack/react-query";
import { useId } from "react";
import { Link } from "react-router";
import { dayInWords } from "../dates";
import { formatCents } from "../money";
import {
  type ActivityItem,
  type ActivityPage,
  type PortalMe,
  type PortalUnit,
  portalApi,
} from "./client";
import { signInPath } from "./company";
import { HomeRecent, useRecent } from "./HomeRecent";
import {
  balanceParts,
  descriptionInWords,
  dollars,
  streetInWords,
} from "./homeWords";
import { PortalHeader, type SignOut } from "./PortalHeader";
import { SignedOut, useLeaveWhenSignedOut, usePortalUnits } from "./readings";
import { PORTAL_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

// How much of a home's activity is asked for at a time: a page of it stands
// beside the rest of the home, and the owner asks for what is earlier.
const PAGE_SIZE = 12;

/** What a page says where the signed-in owner owns no home today. */
export const NO_HOME = "No home is linked to this login.";

/** The address of the page of where an association's assessments go: with
 * no year named it shows the latest budget that has begun. */
export function duesPath(associationId: string): string {
  return `/portal/associations/${associationId}/assessments`;
}

/** A home's charges and payments, newest first, a page at a time. Nothing
 * is asked for a home that has no account yet. */
function useActivity(unit: PortalUnit, onSignedOut: () => void) {
  const activity = useInfiniteQuery({
    queryKey: [PORTAL_DATA_KEY, "activity", unit.unit.id],
    enabled: unit.has_ledger,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<ActivityPage> => {
      const { data, response } = await portalApi.GET(
        "/api/portal/units/{unit_id}/activity",
        {
          params: {
            path: { unit_id: unit.unit.id },
            query: { limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET activity answered ${response.status}`);
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
  useLeaveWhenSignedOut(activity.error, onSignedOut);
  return activity;
}

/** The newest item of a kind on the first page of the activity, as a fact
 * under the balance. Where the page holds none and more follows, nothing is
 * known of it, and nothing is said. */
function LatestFact({
  name,
  kind,
  first,
  ownedSince,
}: {
  name: string;
  kind: ActivityItem["kind"];
  first: ActivityPage;
  ownedSince: string;
}) {
  const item = first.items.find((one) => one.kind === kind);
  if (item === undefined && first.next_cursor !== null) {
    return null;
  }
  return (
    <div className="home-fact">
      <dt>{name}</dt>
      <dd>
        {item === undefined ? (
          `None since ${dayInWords(ownedSince)}`
        ) : (
          <>
            <strong>{dollars(item.amount_cents)}</strong>{" "}
            <span className="home-note">{dayInWords(item.date)}</span>
          </>
        )}
      </dd>
    </div>
  );
}

/** What the home owes or has in credit, in one sentence set in three
 * sizes, and under it the latest payment and the latest assessment. */
function Balance({
  unit,
  asOf,
  company,
  first,
}: {
  unit: PortalUnit;
  asOf: string;
  company: string;
  /** The first page of the activity, once it is there. */
  first: ActivityPage | undefined;
}) {
  if (!unit.has_ledger) {
    return (
      <div className="home-card home-balance">
        <p className="portal-balance">
          No account has been opened for this home yet.
        </p>
      </div>
    );
  }
  const { before, figure, after } = balanceParts(unit, asOf);
  return (
    <div className="home-card home-balance">
      <p className="portal-balance">
        {before !== null && <span className="balance-words">{before} </span>}
        <strong className="balance-figure">{figure}</strong>{" "}
        <span className="balance-words">{after}</span>
      </p>
      {unit.balance_cents > 0 && (
        <p className="home-note">
          This page takes no payments.{" "}
          <Link to="/portal/ask">Ask {company} how to pay</Link>.
        </p>
      )}
      {first && (
        <dl>
          <LatestFact
            name="Last payment"
            kind="payment"
            first={first}
            ownedSince={unit.owned_since}
          />
          <LatestFact
            name="Last assessment"
            kind="charge"
            first={first}
            ownedSince={unit.owned_since}
          />
        </dl>
      )}
    </div>
  );
}

/** The three things an owner can go on to from a home: each a row that is
 * a link from edge to edge. */
function Actions({ associationId }: { associationId: string }) {
  const id = useId();
  const actions = [
    {
      to: "/portal/ask",
      name: "Ask a question",
      line: "Your home, your account or the rules",
    },
    {
      to: "/portal/changes",
      name: "Ask to change the outside of your home",
      line: "A fence, a color, a roof, solar, planting",
    },
    {
      to: duesPath(associationId),
      name: "Where the assessments go",
      line: "Your association's budget, line by line",
    },
  ];
  return (
    <ul className="home-card home-actions">
      {actions.map(({ to, name, line }, place) => (
        <li key={to}>
          <Link
            to={to}
            aria-labelledby={`${id}-name-${place}`}
            aria-describedby={`${id}-line-${place}`}
          >
            <span id={`${id}-name-${place}`} className="home-name">
              {name}
            </span>
            <span id={`${id}-line-${place}`} className="home-note">
              {line}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Activity({
  unit,
  activity,
}: {
  unit: PortalUnit;
  activity: ReturnType<typeof useActivity>;
}) {
  if (activity.isPending) {
    return <p className="status">{LOADING}</p>;
  }
  if (activity.data === undefined) {
    return (
      <p className="error" role="alert">
        {FAILED}
      </p>
    );
  }
  // An item has no id of its own. The list is append-only and in a fixed
  // order, so an item is named by its page and its place on that page.
  const rows = activity.data.pages.flatMap((page, pageNumber) =>
    page.items.map((item, place) => ({
      item,
      name: `${pageNumber}:${place}`,
    })),
  );
  // What happened before the owner's first day is one figure, shown under
  // everything else once there is nothing more to load.
  const broughtForward = unit.brought_forward_cents;
  const showBroughtForward = broughtForward !== 0 && !activity.hasNextPage;
  return (
    <>
      <div className="table-card">
        <table className="portal-activity">
          <caption>
            Activity <span className="home-note">Amounts in US dollars</span>
          </caption>
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Description</th>
              <th scope="col" className="number">
                Charge
              </th>
              <th scope="col" className="number">
                Payment
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ item, name }) => (
              <tr key={name}>
                <td>{dayInWords(item.date)}</td>
                <td>{descriptionInWords(item)}</td>
                <td className="number">
                  {item.kind === "charge" ? formatCents(item.amount_cents) : ""}
                </td>
                <td className="number paid">
                  {item.kind === "payment"
                    ? formatCents(item.amount_cents)
                    : ""}
                </td>
              </tr>
            ))}
            {showBroughtForward && (
              <tr className="brought-forward">
                <td>{dayInWords(unit.owned_since)}</td>
                <td>
                  {broughtForward < 0 ? "Credit" : "Balance"} brought forward
                </td>
                <td className="number">
                  {broughtForward > 0 ? formatCents(broughtForward) : ""}
                </td>
                <td className="number paid">
                  {broughtForward < 0 ? formatCents(-broughtForward) : ""}
                </td>
              </tr>
            )}
            {rows.length === 0 && !showBroughtForward && (
              <tr>
                <td colSpan={4}>Nothing yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {activity.isError && (
        <p className="error" role="alert">
          {FAILED}
        </p>
      )}
      {activity.hasNextPage && (
        <button
          type="button"
          className="load-more"
          disabled={activity.isFetchingNextPage}
          onClick={() => activity.fetchNextPage()}
        >
          Show earlier activity
        </button>
      )}
    </>
  );
}

/** One home: its street, what it owes, what the owner can do and has
 * asked, and beside them the charges and payments behind the balance. */
function Home({
  unit,
  asOf,
  company,
  recent,
  onSignedOut,
}: {
  unit: PortalUnit;
  asOf: string;
  company: string;
  recent: ReturnType<typeof useRecent>;
  onSignedOut: () => void;
}) {
  const activity = useActivity(unit, onSignedOut);
  const goesOn = (
    <>
      <Actions associationId={unit.association.id} />
      <HomeRecent unitId={unit.unit.id} recent={recent} />
    </>
  );
  return (
    <section className="portal-unit">
      <h1>{streetInWords(unit.unit.street)}</h1>
      <p className="portal-association">
        Home {unit.unit.label} · {unit.association.name}
      </p>
      <div className="home-side">
        <Balance
          unit={unit}
          asOf={asOf}
          company={company}
          first={activity.data?.pages[0]}
        />
        {unit.has_ledger && goesOn}
      </div>
      {/* A home with no account has no activity: what the owner can go on to
          stands in its place, and not half a page of nothing. */}
      <div className="home-activity">
        {unit.has_ledger ? (
          <Activity unit={unit} activity={activity} />
        ) : (
          goesOn
        )}
      </div>
    </section>
  );
}

/**
 * The owner's home page: each home they own today, what it owes or has in
 * credit, what they can do about it, what they have asked, and the charges
 * and payments behind that figure. It states and gives no advice.
 */
export function PortalHome({
  owner,
  signOut,
  onSignedOut,
}: {
  owner: PortalMe;
  /** The two facts of a sign-out and the press, for the header. */
  signOut: SignOut;
  /** A request answered 401: the session ended without the owner. */
  onSignedOut: () => void;
}) {
  const units = usePortalUnits(onSignedOut);
  const recent = useRecent(onSignedOut);

  return (
    <>
      <PortalHeader owner={owner} signOut={signOut} />
      <main className="portal-home">{content()}</main>
    </>
  );

  function content() {
    if (units.isPending) {
      return <p className="status">{LOADING}</p>;
    }
    if (units.data === undefined) {
      return (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    const { as_of: asOf, items } = units.data;
    return (
      <>
        {items.length === 0 && <p className="status">{NO_HOME}</p>}
        {items.map((unit) => (
          <Home
            key={unit.unit.id}
            unit={unit}
            asOf={asOf}
            company={owner.company.name}
            recent={recent}
            onSignedOut={onSignedOut}
          />
        ))}
        {/* Under the last home: each company has a sign-in address of its
            own, and this is the one to come back to. */}
        <p className="portal-address">
          <a href={signInPath(owner.company.id)}>Bookmark your sign-in page</a>
          <span>
            You need it to sign in again: each management company has its own.
          </span>
        </p>
      </>
    );
  }
}
