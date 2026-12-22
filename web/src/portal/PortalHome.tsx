import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link } from "react-router";
import { formatCents } from "../money";
import {
  type ActivityPage,
  type PortalMe,
  type PortalUnit,
  type PortalUnits,
  portalApi,
} from "./client";
import { signInAddress } from "./company";
import { PortalHeader, type SignOut } from "./PortalHeader";
import { PORTAL_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

const PAGE_SIZE = 50;

/** Thrown by a query whose request answered 401: the session is gone. */
export class SignedOut extends Error {}

/** When a request of the page answered 401, tell the app, which leads to
 * the portal's own sign-in page. The page of where the assessments go
 * leaves as the home does, by this. */
export function useLeaveWhenSignedOut(
  error: Error | null,
  onSignedOut: () => void,
) {
  const signedOut = error instanceof SignedOut;
  useEffect(() => {
    if (signedOut) {
      onSignedOut();
    }
  }, [signedOut, onSignedOut]);
}

/** What a page says where the signed-in owner owns no home today. */
export const NO_HOME = "No home is linked to this login.";

/** The homes the owner owns today. The page an owner asks a question on
 * reads them as the home does, by this. */
export function usePortalUnits(onSignedOut: () => void) {
  const units = useQuery({
    queryKey: [PORTAL_DATA_KEY, "units"],
    queryFn: async (): Promise<PortalUnits> => {
      const { data, response } = await portalApi.GET("/api/portal/units");
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET /api/portal/units answered ${response.status}`);
    },
  });
  useLeaveWhenSignedOut(units.error, onSignedOut);
  return units;
}

/** The address of the page of where an association's assessments go: with
 * no year named it shows the latest budget that has begun. */
export function duesPath(associationId: string): string {
  return `/portal/associations/${associationId}/assessments`;
}

/** What the unit owes or has in credit, in one sentence. */
function balanceSentence(unit: PortalUnit, asOf: string): string {
  if (!unit.has_ledger) {
    return "No account has been opened for this home yet.";
  }
  if (unit.balance_cents > 0) {
    return `You owe $${formatCents(unit.balance_cents)} as of ${asOf}.`;
  }
  if (unit.balance_cents < 0) {
    return `You have a credit of $${formatCents(-unit.balance_cents)} as of ${asOf}.`;
  }
  return `Nothing is owed as of ${asOf}.`;
}

function Activity({
  unit,
  onSignedOut,
}: {
  unit: PortalUnit;
  onSignedOut: () => void;
}) {
  const activity = useInfiniteQuery({
    queryKey: [PORTAL_DATA_KEY, "activity", unit.unit.id],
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
          <caption>Activity</caption>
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
                <td>{item.date}</td>
                <td>{item.description}</td>
                <td className="number">
                  {item.kind === "charge" ? formatCents(item.amount_cents) : ""}
                </td>
                <td className="number">
                  {item.kind === "payment"
                    ? formatCents(item.amount_cents)
                    : ""}
                </td>
              </tr>
            ))}
            {showBroughtForward && (
              <tr className="brought-forward">
                <td>{unit.owned_since}</td>
                <td>Balance brought forward</td>
                <td className="number">
                  {broughtForward > 0 ? formatCents(broughtForward) : ""}
                </td>
                <td className="number">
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
          Load more
        </button>
      )}
    </>
  );
}

/**
 * The owner's one page: each home they own today, what it owes or has in
 * credit, and the charges and payments behind that figure.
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

  return (
    <>
      <PortalHeader owner={owner} signOut={signOut} />
      <main>{content()}</main>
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
        {/* Once, over the homes: which home a question is about is chosen
            on the page itself. */}
        {items.length > 0 && (
          <p>
            <Link to="/portal/ask">Ask a question</Link>
          </p>
        )}
        {items.map((unit) => (
          <section key={unit.unit.id} className="portal-unit">
            <h1>
              {unit.unit.label}, {unit.unit.street}
            </h1>
            <p className="portal-association">{unit.association.name}</p>
            {/* Under the association's name: what its budgets and its
                books say, on a page of its own. */}
            <p className="portal-where">
              <Link to={duesPath(unit.association.id)}>
                Where the assessments go
              </Link>
            </p>
            <p className="portal-balance">{balanceSentence(unit, asOf)}</p>
            {unit.has_ledger && (
              <Activity unit={unit} onSignedOut={onSignedOut} />
            )}
          </section>
        ))}
        {/* Under the last home: each company has a sign-in address of its
            own, and this is the one to come back to. */}
        <p className="portal-address">
          To sign in again, use this address:{" "}
          <span>{signInAddress(owner.company.id)}</span>
        </p>
      </>
    );
  }
}
