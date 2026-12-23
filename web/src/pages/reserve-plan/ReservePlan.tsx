// The Reserve plan page of an association
// (docs/specs/f1-reserve-fund-planner.md, "The screens"): the plans that are
// saved, the newest first, one of them open where the address names it, and
// the form that makes one, which opens in place behind a button.
//
// The page works out no figure of its own: the server sends each.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import { dayInWords, monthInWords } from "../../dates";
import { useSession } from "../../session";
import { makerText, utcDay } from "../packetText";
import { readPlan, readPlans, readStart } from "./calls";
import { PlanForm } from "./PlanForm";
import { PlanSheet } from "./PlanSheet";
import * as words from "./planWords";
import {
  planKey,
  plansKey,
  reservePlanAddress,
  savingUser,
  startKey,
} from "./reading";
import type { PlanReading, PlanRow } from "./types";

/** The form that is open: an empty one, or one made from a saved plan. */
type Open = { from: PlanReading | null };

/** What a link of this page, or a save, says of where the keyboard goes: to
 * the page's title or to the plan's name. What was pressed is gone by then. */
type Arrival = { focus: "title" | "plan" };
const TO_TITLE: Arrival = { focus: "title" };
const TO_PLAN: Arrival = { focus: "plan" };

export function ReservePlan() {
  const { associationId = "", planId } = useParams();
  // Another association or another plan is another page: nothing typed on
  // one is carried to the next.
  return (
    <Page
      key={`${associationId} ${planId ?? ""}`}
      associationId={associationId}
      planId={planId}
    />
  );
}

function Page({
  associationId,
  planId,
}: {
  associationId: string;
  planId: string | undefined;
}) {
  const user = savingUser(useSession().data);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState<Open | null>(null);
  // The button that opened the form, to which the keyboard goes back.
  const button = useRef<HTMLButtonElement>(null);
  const closedNow = useRef(false);
  const title = useRef<HTMLHeadingElement>(null);
  const planName = useRef<HTMLHeadingElement>(null);
  const arrival = useRef(
    (useLocation().state as Partial<Arrival> | null)?.focus ?? null,
  );
  // Whether this page is still the one that is shown, when a save answers.
  const here = useRef(false);

  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);

  // The plan's name is drawn once the plan is read. A person who has gone
  // elsewhere by then is left there.
  useEffect(() => {
    const target =
      arrival.current === "plan"
        ? planName.current
        : arrival.current === "title"
          ? title.current
          : null;
    if (target !== null) {
      arrival.current = null;
      if (document.activeElement === document.body) {
        target.focus();
      }
    }
  });

  useEffect(() => {
    if (open === null && closedNow.current) {
      closedNow.current = false;
      button.current?.focus();
    }
  }, [open]);

  const plans = useQuery({
    queryKey: plansKey(associationId),
    queryFn: () => readPlans(associationId),
  });
  const start = useQuery({
    queryKey: startKey(associationId, null),
    queryFn: () => readStart(associationId, null),
  });
  const plan = useQuery({
    queryKey: planKey(planId ?? ""),
    enabled: planId !== undefined,
    queryFn: () => readPlan(planId ?? ""),
  });
  // A plan of another association is none of this page's.
  const shown = plan.data?.association.id === associationId ? plan.data : null;
  const months =
    start.data === undefined || start.data === "not_set_up"
      ? []
      : start.data.closed;

  function onSaved(savedId: string) {
    void queryClient.invalidateQueries({ queryKey: plansKey(associationId) });
    if (!here.current) {
      return;
    }
    setOpen(null);
    navigate(reservePlanAddress(associationId, savedId), { state: TO_PLAN });
  }

  return (
    <section className="reserve-plan">
      <h1 className="plan-page-title" ref={title} tabIndex={-1}>
        {words.TITLE}
      </h1>
      {starting()}
      {open !== null && user !== null ? (
        <PlanForm
          associationId={associationId}
          user={user}
          closed={months}
          from={open.from}
          onSaved={onSaved}
          onCancel={() => {
            closedNow.current = true;
            setOpen(null);
          }}
        />
      ) : (
        planId !== undefined && saved()
      )}
      {/* Not beside an open form: a press on a name would leave the form and
          lose what was typed into it. */}
      {open === null && list()}
    </section>
  );

  /** The button that opens the form, or why there is none. */
  function starting() {
    if (open !== null) {
      return null;
    }
    if (start.data === undefined) {
      return start.isFetching ? null : (
        <p className="error plan-screen" role="alert">
          {words.START_FAILED}{" "}
          <button type="button" onClick={() => start.refetch()}>
            {words.TRY_AGAIN}
          </button>
        </p>
      );
    }
    if (start.data === "not_set_up") {
      return <p className="status plan-screen">{words.NO_BOOKS}</p>;
    }
    if (months.length === 0) {
      return <p className="status plan-screen">{words.NO_MONTH}</p>;
    }
    if (user === null) {
      return null;
    }
    // Beside an open plan the form begins from that plan.
    if (planId !== undefined && shown === null) {
      return null;
    }
    return (
      <p className="plan-open plan-screen">
        <button
          type="button"
          className="primary"
          ref={button}
          onClick={() => setOpen({ from: shown })}
        >
          {shown === null ? words.MAKE : words.START_FROM_THIS}
        </button>
      </p>
    );
  }

  function saved() {
    // A plan never changes, so one that was read stays though a later
    // reading of it fails.
    if (plan.data === undefined) {
      return !plan.isError ? (
        <p className="status">{words.LOADING_PLAN}</p>
      ) : (
        <p className="error" role="alert">
          {words.PLAN_FAILED}{" "}
          <button type="button" onClick={() => plan.refetch()}>
            {words.TRY_AGAIN}
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">{words.NO_SUCH_PLAN}</p>;
    }
    return (
      <article className="plan-saved" aria-labelledby="plan-saved-name">
        <div className="plan-head">
          {/* Text, as it was typed: never set as HTML. */}
          <h2 id="plan-saved-name" ref={planName} tabIndex={-1}>
            {shown.name}
          </h2>
          <p className="plan-version">
            {words.versionLine(shown.version, shown.period)}
          </p>
          <p className="plan-actions plan-screen">
            <button type="button" onClick={() => window.print()}>
              {words.PRINT}
            </button>
            <Link to={reservePlanAddress(associationId)} state={TO_TITLE}>
              {words.CLOSE}
            </Link>
          </p>
        </div>
        <PlanSheet
          associationId={associationId}
          plan={shown.plan}
          sources={shown.sources}
          saved={shown}
        />
      </article>
    );
  }

  function list() {
    if (plans.data === undefined) {
      return !plans.isError ? (
        <p className="status plan-screen">{words.LOADING_PLANS}</p>
      ) : (
        <p className="error plan-screen" role="alert">
          {words.PLANS_FAILED}{" "}
          <button type="button" onClick={() => plans.refetch()}>
            {words.TRY_AGAIN}
          </button>
        </p>
      );
    }
    return (
      <div className="table-card plan-table plan-list">
        {plans.data.length === 0 ? (
          <p className="status">{words.NO_PLANS}</p>
        ) : (
          <table aria-label={words.PLANS}>
            <thead>
              <tr>
                {words.LIST_HEADINGS.map((heading) => (
                  <th scope="col" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>{plans.data.map(listed)}</tbody>
          </table>
        )}
      </div>
    );
  }

  function listed(row: PlanRow) {
    return (
      <tr key={row.id}>
        <th scope="row" className="row-heading">
          <Link
            className="row-link"
            to={reservePlanAddress(associationId, row.id)}
            state={TO_PLAN}
            aria-current={row.id === planId ? "page" : undefined}
          >
            {row.name}
          </Link>
        </th>
        <td>{monthInWords(row.period)}</td>
        <td>{makerText(row.made_by)}</td>
        <td>{dayInWords(utcDay(row.made_at))}</td>
      </tr>
    );
  }
}
