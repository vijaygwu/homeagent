// What the tests of the Owner questions page share: made-up questions, the
// page drawn at its two routes with the address beside it, and its routes.
// What is no page's own comes from the Owner emails page's support. It is
// no test and no part of the page. Every name and text here is made up.
import { screen } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { queryClient, type StaffUser } from "../../api/client";
import { SESSION_KEY } from "../../session";
import { json, renderAt, stubFetch } from "../../test/helpers";
import {
  ABBOTT,
  ASSOCIATIONS,
  ASSOCIATIONS_ROUTE,
  type Stubs,
} from "../owner-emails/support";
import { OwnerQuestions } from "./OwnerQuestions";
import type { Detail, Handling, Row, Status } from "./reading";

export {
  ABBOTT,
  ACTING,
  BIRCH,
  executed,
  holdWaiting,
  noAnswer,
  ROLES,
  refusal,
  saidWaitingChanged,
  sentTo,
  staff,
  waitingIsStale,
} from "../owner-emails/support";

export const LIST_PATH = "/api/owner-questions";
export const LIST = `GET ${LIST_PATH}`;
export const REPLY_PATH = "/api/commands/reply_to_owner_question";
export const CLOSE_PATH = "/api/commands/close_owner_question";
export const REPLY = `POST ${REPLY_PATH}`;
export const CLOSE = `POST ${CLOSE_PATH}`;

export const TEXT = "May I paint my door?\n\nIt is <b>red</b> now.";

export function row(
  number: number,
  status: Status,
  given: Partial<Row> = {},
): Row {
  return {
    id: `01960000-0000-7000-8000-0000000000d${number}`,
    asked_on: "2026-12-05",
    status,
    association_id: ABBOTT.id,
    association_name: ABBOTT.name,
    unit_id: "01960000-0000-7000-8000-0000000000b1",
    unit_label: "101",
    asked_by: "Imogen Vale",
    text: TEXT,
    ...given,
  };
}

export function handling(given: Partial<Handling> = {}): Handling {
  return {
    kind: "replied",
    reply: "Yes.\nAny colour <i>but</i> red.",
    by: "Dana Whitcombe",
    at: "2026-12-06T18:30:00.000000Z",
    ...given,
  };
}

export function detail(of: Row, given: Partial<Detail> = {}): Detail {
  return {
    ...of,
    asked_at: "2026-12-05T17:03:11.000000Z",
    asker_owns_home: true,
    handling:
      of.status === "replied"
        ? handling()
        : of.status === "closed"
          ? handling({ kind: "closed", reply: null })
          : null,
    ...given,
  };
}

export function detailOf(of: Row): string {
  return `${LIST}/${of.id}`;
}

export function page(items: Row[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** A stubbed fetch that also answers an empty list and the company's three
 * associations where a test names no route for them. */
export function stub(routes: Stubs) {
  return stubFetch({
    [LIST]: () => json(200, page([])),
    [ASSOCIATIONS_ROUTE]: () =>
      json(200, { items: ASSOCIATIONS, next_cursor: null }),
    ...routes,
  });
}

function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

export function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

/** The page at both of its routes, with `user` as the session the app
 * holds, or nobody for null. */
export function renderPage(user: StaffUser | null, path = "/owner-questions") {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/owner-questions" element={<OwnerQuestions />} />
        <Route
          path="/owner-questions/:questionId"
          element={<OwnerQuestions />}
        />
      </Routes>
      <Address />
    </>,
  );
}

/** The page with one question open, once it is read. */
export async function open(user: StaffUser | null, of: Row) {
  const view = renderPage(user, `/owner-questions/${of.id}`);
  await screen.findByRole("heading", { level: 2 });
  return view;
}

export function pane(): HTMLElement {
  const element = document.querySelector<HTMLElement>(".owner-question-pane");
  if (!element) {
    throw new Error("no question is open");
  }
  return element;
}

export function paneButtons(): string[] {
  return Array.from(pane().querySelectorAll("button")).map(
    (button) => button.textContent ?? "",
  );
}
