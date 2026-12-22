// What the tests of the inbox's tab From vendors share: made-up invoices a
// vendor sent, the page drawn at its two routes with the address beside it,
// and a stubbed server. What is no page's own comes from the Owner emails
// page's support. It is no test and no part of the page. Every name and
// text here is made up.
import { screen } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { queryClient, type StaffUser } from "../../api/client";
import { SESSION_KEY } from "../../session";
import { json, renderAt, stubFetch } from "../../test/helpers";
import { ABBOTT, BIRCH, type Stubs } from "../owner-emails/support";
import type { Bill, Detail, Options, Row, Status } from "./reading";
import { VendorSubmissions } from "./VendorSubmissions";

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

/** The day every test of the page hands in as the reader's. */
export const TODAY = "2026-12-15";

export const LIST_PATH = "/api/vendor-submissions";
export const LIST = `GET ${LIST_PATH}`;
export const OPTIONS = "GET /api/bill-options";
export const RECORD_PATH = "/api/commands/record_vendor_invoice";
export const RECORD = `POST ${RECORD_PATH}`;
export const RETURN_PATH = "/api/commands/return_vendor_submission";
export const RETURN = `POST ${RETURN_PATH}`;

export const VENDOR_ID = "01960000-0000-7000-8000-0000000000f1";
export const BILL_KEY =
  "vendor-submission:bill:01960000-0000-7000-8000-0000000000d1";
export const account = (number: number) =>
  `01960000-0000-7000-8000-00000000090${number}`;

export function idOf(number: number): string {
  return `01960000-0000-7000-8000-0000000000d${number}`;
}

export function row(
  number: number,
  status: Status = "waiting",
  given: Partial<Row> = {},
): Row {
  return {
    id: idOf(number),
    sent_on: "2026-12-05",
    status,
    vendor: { id: VENDOR_ID, name: "Greenway Lawn Care", standing: null },
    association: { id: ABBOTT.id, name: ABBOTT.name },
    invoice_number: `GW-100${number}`,
    invoice_date: "2026-12-01",
    amount_cents: 125_000,
    ...given,
  };
}

/** The bill that finished an invoice, with the values the vendor sent. */
export function bill(of: Row, given: Partial<Bill> = {}): Bill {
  return {
    id: "01960000-0000-7000-8000-0000000000b9",
    association_id: of.association.id ?? ABBOTT.id,
    association_name: of.association.name,
    invoice_number: of.invoice_number,
    invoice_date: of.invoice_date,
    amount_cents: of.amount_cents,
    ...given,
  };
}

export function detail(of: Row, given: Partial<Detail> = {}): Detail {
  const returned = of.status === "returned";
  return {
    ...of,
    description: "Mowing of the common areas",
    reason: returned ? "It names <b>another</b> association." : null,
    returned_by: returned ? "Dana Whitcombe" : null,
    returned_on: returned ? "2026-12-07" : null,
    sent_again_as: null,
    bill: of.status === "recorded" ? bill(of) : null,
    proposed_email_id: null,
    bill_key: BILL_KEY,
    suggested_account_code: "6100",
    ...given,
  };
}

/** Two associations: the first has the trade's account in its second fund,
 * the second has it in its only one, under another id. */
export const CHOICES: Options = {
  associations: [
    {
      id: ABBOTT.id,
      name: ABBOTT.name,
      funds: [
        {
          code: "reserve",
          name: "Reserve fund",
          accounts: [{ id: account(1), code: "7100", name: "Roofs" }],
        },
        {
          code: "operating",
          name: "Operating fund",
          accounts: [
            { id: account(2), code: "6000", name: "Insurance" },
            { id: account(3), code: "6100", name: "Landscaping" },
          ],
        },
      ],
    },
    {
      id: BIRCH.id,
      name: BIRCH.name,
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [{ id: account(4), code: "6100", name: "Landscaping" }],
        },
      ],
    },
    {
      id: "01960000-0000-7000-8000-0000000000a3",
      name: "Cedar Ridge Homes",
      funds: [
        {
          code: "operating",
          name: "Operating fund",
          accounts: [{ id: account(5), code: "6000", name: "Insurance" }],
        },
      ],
    },
  ],
  vendors: [],
  default_terms_days: 30,
};

export function page(items: Row[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

export function detailOf(of: Row): string {
  return `${LIST}/${of.id}`;
}

/** A stubbed fetch that also answers an empty list and the form's choices
 * where a test names no route for them. */
export function stub(routes: Stubs) {
  return stubFetch({
    [LIST]: () => json(200, page([])),
    [OPTIONS]: () => json(200, CHOICES),
    ...routes,
  });
}

/** A server that holds one invoice, which a test changes as it goes. */
export function server(
  start: Detail,
  answer: () => Response | Promise<Response>,
) {
  const state = { current: start, readFails: false };
  const stubbed = stub({
    [detailOf(start)]: () =>
      state.readFails ? json(500, {}) : json(200, state.current),
    [RECORD]: answer,
    [RETURN]: answer,
  });
  return { ...stubbed, state };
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
export function renderPage(
  user: StaffUser | null,
  path = "/invoices/from-vendors",
) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/invoices/from-vendors" element={<VendorSubmissions />} />
        <Route
          path="/invoices/from-vendors/:submissionId"
          element={<VendorSubmissions />}
        />
        <Route path="*" element={null} />
      </Routes>
      <Address />
    </>,
  );
}

/** The page with one invoice open, once it is read. */
export async function open(user: StaffUser | null, of: Row) {
  const view = renderPage(user, `/invoices/from-vendors/${of.id}`);
  await screen.findByRole("heading", { level: 2 });
  return view;
}

function part(name: string): HTMLElement {
  const element = document.querySelector<HTMLElement>(name);
  if (!element) {
    throw new Error(`the page holds no ${name}`);
  }
  return element;
}

export const pane = () => part(".inbox-detail");
export const card = () => part(".inbox-record");

/** The text of every button of the pane, in order. */
export function paneButtons(): string[] {
  return Array.from(pane().querySelectorAll("button")).map(
    (button) => button.textContent ?? "",
  );
}
