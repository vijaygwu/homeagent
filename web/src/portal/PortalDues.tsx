import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import type { components } from "../api/schema";
import { dayInWords, monthInWords } from "../dates";
import { amountText } from "../pages/packetText";
import { type PortalMe, portalApi } from "./client";
import { PortalHeader, type SignOut } from "./PortalHeader";
import { duesPath } from "./PortalHome";
import { SignedOut, useLeaveWhenSignedOut } from "./readings";
import { PORTAL_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

type Dues = components["schemas"]["PortalDuesOut"];
type DuesYear = components["schemas"]["PortalDuesYearOut"];
type DuesYearRef = components["schemas"]["PortalDuesYearRef"];
type DuesFigures = components["schemas"]["PortalDuesFiguresOut"];
type DuesLine = components["schemas"]["PortalDuesLineOut"];
type DuesHome = components["schemas"]["PortalDuesHomeOut"];

// What the reading answers, with 404, for a year the association has no
// budget of. Any other 404 is of the association itself: one the owner
// owns no home in today.
const NO_BUDGET_OF_THAT_YEAR = "No budget of that year";

const HOMES = "/portal";
const BACK = "Back to your homes";

/** What the one reading of the page came to. */
type Reading =
  | { kind: "read"; dues: Dues }
  | { kind: "no-association" }
  | { kind: "no-year" };

/**
 * A fiscal year in words: "2025" where it runs from January to December,
 * and otherwise its first and last month, "July 2025 to June 2026".
 */
export function yearInWords(year: DuesYearRef): string {
  const [number = "", month = ""] = year.first_month.split("-");
  return month === "01"
    ? number
    : `${monthInWords(year.first_month)} to ${monthInWords(year.last_month)}`;
}

/** An amount in a sentence: the digits a table's cell holds, with `$`
 * before them. */
function dollars(cents: number): string {
  return cents < 0 ? `-$${amountText(-cents)}` : `$${amountText(cents)}`;
}

/** A change in a table's cell: `+` before an amount above zero, a hyphen
 * before one below, and "0.00" where the two years hold the same. */
function changeText(cents: number): string {
  return cents > 0 ? `+${amountText(cents)}` : amountText(cents);
}

/** The year before the one in view, as the list of the years names it;
 * null where the year in view has none, and undefined where the reading
 * names one its list does not hold. */
function yearBefore(
  dues: Dues,
  year: DuesYear,
): DuesYearRef | null | undefined {
  if (year.previous === null) {
    return null;
  }
  const { first_month: firstMonth } = year.previous;
  return dues.years.find((one) => one.first_month === firstMonth);
}

/**
 * Whether the reading holds a figure for every cell of every column the
 * page will draw, and none for a column it will not: the year before's
 * budget and the change with a year before, what the books hold so far
 * with a closed month. A reading that does not is shown as a failure, so
 * that no cell of a drawn column is ever empty.
 */
function holdsItsColumns(dues: Dues): boolean {
  const { year } = dues;
  if (year === null) {
    return true;
  }
  if (yearBefore(dues, year) === undefined) {
    return false;
  }
  const before = year.previous !== null;
  const closed = year.through !== null;
  const whole = (figures: DuesFigures) =>
    (figures.previous_budget_cents !== null) === before &&
    (figures.change_cents !== null) === before &&
    (figures.so_far_cents !== null) === closed;
  return year.funds.every(
    (fund) =>
      [...fund.comes_in, ...fund.pays_for].every(whole) &&
      whole(fund.comes_in_total) &&
      whole(fund.pays_for_total),
  );
}

/**
 * What was billed to a home for the year in view, in sentences: one for
 * each group of equal charges, or one that says nothing was billed; and
 * for a home whose ownership began after the year, when it began. The
 * days are compared as the texts they arrive as.
 */
function homeSentences(
  home: DuesHome,
  year: DuesYear,
  yearText: string,
): { key: string; text: string }[] {
  const { id, label } = home.unit;
  const since = dayInWords(home.owned_since);
  // The month a day is in is its first seven characters: a day of a month
  // after the year's last month is after the year's last day.
  if (home.owned_since.slice(0, 7) > year.last_month) {
    return [
      {
        key: id,
        text: `Your ownership of home ${label} began on ${since}, after ${yearText}.`,
      },
    ];
  }
  // On or before the year's first day the whole year is the owner's;
  // inside the year the sentence says from which day.
  const whole = home.owned_since <= `${year.first_month}-01`;
  const which = whole
    ? `home ${label} for ${yearText}`
    : `home ${label} since ${since}, for ${yearText}`;
  if (home.charges.length === 0) {
    return [{ key: id, text: `Nothing has been billed to ${which}.` }];
  }
  return home.charges.map((group) => {
    const count =
      group.count === 1 ? "1 assessment" : `${group.count} assessments`;
    // A group with no reserve part says nothing of the reserve fund.
    const reserve =
      group.reserve_cents === 0
        ? ""
        : `, ${dollars(group.reserve_cents)} of each for the reserve fund`;
    return {
      key: `${id}:${group.amount_cents}:${group.reserve_cents}`,
      text: `Billed to ${which}: ${count} of ${dollars(group.amount_cents)} each${reserve}.`,
    };
  });
}

/** One table of a fund: its lines by name, and their total last. */
function Lines({
  caption,
  lines,
  total,
  budget,
  before,
  closed,
}: {
  caption: string;
  lines: DuesLine[];
  total: DuesFigures;
  /** The heading of the year's own column. */
  budget: string;
  /** The heading of the year before's column; null where there is none. */
  before: string | null;
  /** Whether a month of the year is closed. */
  closed: boolean;
}) {
  // The cells of a row after its name. A figure of a column that is drawn
  // is never null: `holdsItsColumns` has held the reading to that.
  function figures(row: DuesFigures) {
    return (
      <>
        <td className="number">{amountText(row.budget_cents)}</td>
        {before !== null && (
          <>
            <td className="number">
              {amountText(row.previous_budget_cents ?? 0)}
            </td>
            <td className="number">{changeText(row.change_cents ?? 0)}</td>
          </>
        )}
        {closed && (
          <td className="number">{amountText(row.so_far_cents ?? 0)}</td>
        )}
      </>
    );
  }
  return (
    <div className="table-card">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Account</th>
            <th scope="col" className="number">
              {budget}
            </th>
            {before !== null && (
              <>
                <th scope="col" className="number">
                  {before}
                </th>
                <th scope="col" className="number">
                  Change
                </th>
              </>
            )}
            {closed && (
              <th scope="col" className="number">
                So far
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {lines.map((line) => (
            <tr key={line.code}>
              <td>{line.name}</td>
              {figures(line)}
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td>Total</td>
            {figures(total)}
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

/** The year in view: what the page says of it, and each fund's tables. */
function Year({ dues, year }: { dues: Dues; year: DuesYear }) {
  const path = duesPath(dues.association.id);
  const yearText = yearInWords(year);
  const previous = yearBefore(dues, year);
  const before = previous ? `Budget ${yearInWords(previous)}` : null;
  const closed = year.through !== null;
  return (
    <>
      {dues.years.length > 1 && (
        <nav aria-label="Year" className="dues-years">
          {dues.years.map((one) => (
            <Link
              key={one.first_month}
              to={`${path}?first_month=${one.first_month}`}
              aria-current={
                one.first_month === year.first_month ? "page" : undefined
              }
            >
              {yearInWords(one)}
            </Link>
          ))}
        </nav>
      )}
      <div className="dues-lines">
        <p>
          Budget for {yearText}, adopted on {dayInWords(year.adopted_on)}.
          Amounts in US dollars.
        </p>
        <p>
          {year.through === null
            ? `No month of ${yearText} is closed yet, so no column So far is shown.`
            : `The column So far is what the books hold through ${monthInWords(year.through.label)}, the latest closed month of ${yearText}.`}
        </p>
        {dues.homes.flatMap((home) =>
          homeSentences(home, year, yearText).map(({ key, text }) => (
            <p key={key}>{text}</p>
          )),
        )}
      </div>
      {year.funds.map((fund) => (
        <section key={fund.code} className="dues-fund">
          <h2>{fund.name}</h2>
          <Lines
            caption="What comes in"
            lines={fund.comes_in}
            total={fund.comes_in_total}
            budget={`Budget ${yearText}`}
            before={before}
            closed={closed}
          />
          <Lines
            caption="What it pays for"
            lines={fund.pays_for}
            total={fund.pays_for_total}
            budget={`Budget ${yearText}`}
            before={before}
            closed={closed}
          />
        </section>
      ))}
      <p className="dues-note">
        These are the association's adopted budgets and its books as the
        management company keeps them. This page states figures and gives no
        advice.
      </p>
    </>
  );
}

/**
 * Where the assessments go: for an association in which the signed-in
 * owner owns a home today, the adopted budget of a fiscal year line by
 * line, the budget of the year before with the change, what the books
 * hold through the year's latest closed month, and what was billed to the
 * owner's own homes for that year. The year in view is in the address, as
 * `?first_month=`. The page asks its one reading and nothing else, works
 * no figure out, and sets nothing the server sends as HTML.
 */
export function PortalDues({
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
  const { associationId = "" } = useParams();
  const [search] = useSearchParams();
  // The year in view, as the address names it; null where it names none.
  const firstMonth = search.get("first_month");
  const reading = useQuery({
    queryKey: [PORTAL_DATA_KEY, "assessments", associationId, firstMonth],
    queryFn: async (): Promise<Reading> => {
      const { data, error, response } = await portalApi.GET(
        "/api/portal/associations/{association_id}/assessments",
        {
          params: {
            path: { association_id: associationId },
            query: firstMonth === null ? {} : { first_month: firstMonth },
          },
        },
      );
      if (data) {
        if (!holdsItsColumns(data)) {
          throw new Error("the reading lacks a figure of a column it names");
        }
        return { kind: "read", dues: data };
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      if (response.status === 404) {
        // The two are told apart by what the answer says.
        return error?.detail === NO_BUDGET_OF_THAT_YEAR
          ? { kind: "no-year" }
          : { kind: "no-association" };
      }
      throw new Error(`GET assessments answered ${response.status}`);
    },
  });
  useLeaveWhenSignedOut(reading.error, onSignedOut);

  return (
    <>
      <PortalHeader owner={owner} signOut={signOut} />
      <main className="portal-dues">{content()}</main>
    </>
  );

  function content() {
    if (reading.isPending) {
      return <p className="status">{LOADING}</p>;
    }
    if (reading.data === undefined) {
      return (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    if (reading.data.kind === "no-association") {
      return (
        <>
          <p className="status">This page is not available.</p>
          <p className="dues-back">
            <Link to={HOMES}>{BACK}</Link>
          </p>
        </>
      );
    }
    if (reading.data.kind === "no-year") {
      return (
        <>
          <p className="status">No budget is on record for that year.</p>
          <p className="dues-back">
            <Link to={duesPath(associationId)}>The latest budget</Link>
          </p>
          <p className="dues-back">
            <Link to={HOMES}>{BACK}</Link>
          </p>
        </>
      );
    }
    const { dues } = reading.data;
    return (
      <>
        <h1>Where the assessments go</h1>
        <p className="dues-association">{dues.association.name}</p>
        <p className="dues-back">
          <Link to={HOMES}>{BACK}</Link>
        </p>
        {dues.year === null ? (
          <p className="status">No budget is on record for this association.</p>
        ) : (
          <Year dues={dues} year={dues.year} />
        )}
      </>
    );
  }
}
