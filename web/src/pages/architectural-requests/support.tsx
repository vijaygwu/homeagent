// What the tests of the Architectural requests page share: made-up
// requests, the page drawn at its two routes with the address beside it, a
// server that changes as a test says, and its routes. What is no page's own
// comes from the Owner emails page's support. It is no test and no part of
// the page. Every name and text here is made up.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
import { ArchitecturalRequests } from "./ArchitecturalRequests";
import type {
  ArchitecturalReading,
  Decision,
  Detail,
  Hit,
  Proposal,
  ReadSource,
  Row,
  Section,
  Status,
} from "./reading";

export {
  ABBOTT,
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

export const LIST_PATH = "/api/architectural-requests";
export const LIST = `GET ${LIST_PATH}`;
export const DAY_PATH = "/api/commands/record_architectural_decide_by_day";
export const DECIDE_PATH = "/api/commands/decide_architectural_request";
export const APPROVE_PATH = "/api/commands/approve_proposal";
export const REJECT_PATH = "/api/commands/reject_proposal";
export const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000c1";
export const DOCUMENT = `GET /api/documents/${DOCUMENT_ID}`;
export const SEARCH_PATH = `/api/associations/${ABBOTT.id}/document-search`;

export const TEXT = "A fence at the back.\n\nIt is <b>cedar</b>.";

export function row(
  number: number,
  status: Status = "waiting",
  given: Partial<Row> = {},
): Row {
  return {
    id: `01960000-0000-7000-8000-0000000000d${number}`,
    person: {
      id: "01960000-0000-7000-8000-000000000091",
      full_name: "Imogen Vale",
    },
    unit: {
      id: "01960000-0000-7000-8000-0000000000b1",
      label: "0101",
      street: "0101 Alder Way",
    },
    association: ABBOTT,
    kind: "fence",
    text_start: TEXT,
    sent_on: "2026-12-05",
    sent_at: "2026-12-05T17:03:11.000000Z",
    status,
    decide_by: null,
    silence_approves: false,
    silence_may_approve: false,
    ...given,
  };
}

export const SECTION: Section = {
  title: "Declaration of Abbott",
  section_number: "7.1",
  heading: "Review of Requests",
  section_text: "No change without <i>consent</i>.\nThe committee answers.",
  replaced: false,
};

/** A record of a decision, of the committee's unless a test says else. */
export function record(
  number: number,
  given: Partial<Decision> = {},
): Decision {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    replaces_id: null,
    outcome: "denied",
    decided_by: "committee",
    decided_on: "2026-12-10",
    text: "Too <u>high</u>.\nSix feet at most.",
    section: SECTION,
    by: "Dana Whitcombe",
    at: "2026-12-11T18:30:00.000000Z",
    ...given,
  };
}

/** The whole of a request. One that was decided holds one record. */
export function detail(of: Row, given: Partial<Detail> = {}): Detail {
  const records =
    of.status === "waiting" ? [] : [record(1, { outcome: of.status })];
  return {
    ...of,
    text: TEXT,
    company_name: "Alder Management",
    owner_still_owns: true,
    follows: null,
    followed_by: null,
    others: [],
    decide_by_record:
      of.decide_by === null
        ? null
        : {
            day: of.decide_by,
            by: "Dana Whitcombe",
            at: "2026-12-06T18:30:00.000000Z",
          },
    standing_id: records[0]?.id ?? null,
    records,
    may_correct: of.status !== "waiting",
    reading: null,
    ...given,
  };
}

/** Where a part of a reading stands. */
export function source(
  number: string,
  quotation: string,
  given: Partial<ReadSource> = {},
): ReadSource {
  return {
    document_id: DOCUMENT_ID,
    title: SECTION.title,
    section_number: number,
    heading: "Review of Requests",
    quotation,
    replaced: false,
    ...given,
  };
}

export const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000f1";

/** A proposed day that waits: 45 days from the day before `row` was sent. */
export function proposal(given: Partial<Proposal> = {}): Proposal {
  return {
    id: PROPOSAL_ID,
    status: "pending",
    day: "2027-01-18",
    counted_from: "2026-12-04",
    ...given,
  };
}

/** A reading in which every part was found, of a request that names neither
 * its colors nor its materials. */
export function reading(
  given: Partial<ArchitecturalReading> = {},
): ArchitecturalReading {
  return {
    outcome: "read",
    limit: {
      source: source("7.1", "It gives a written decision within 45 days."),
      days: 45,
    },
    silence: {
      source: source("7.2", "A request not answered is treated as denied.", {
        heading: "Requests Left Unanswered",
      }),
      means: "denied",
      unconfirmed: false,
    },
    asked: [
      {
        source: source("7", "Send plans, colors and materials.", {
          title: "Rules of Abbott",
          heading: "Architectural Requests",
        }),
        things: ["plans", "colors", "materials"],
      },
    ],
    given_read: true,
    missing: ["colors", "materials"],
    by_hand: ["plans"],
    upkeep: {
      source: source("5.4", "The owner maintains the patio.", {
        heading: "Balconies and Patios",
      }),
      who: "owner",
    },
    proposal: proposal(),
    ...given,
  };
}

/** The reading of a request that needs a person: nothing was read. */
export const NEEDS_PERSON: ArchitecturalReading = {
  outcome: "needs_person",
  limit: null,
  silence: null,
  asked: [],
  given_read: false,
  missing: [],
  by_hand: [],
  upkeep: null,
  proposal: null,
};

export function hit(number: string, given: Partial<Hit> = {}): Hit {
  return {
    document_id: DOCUMENT_ID,
    kind: "declaration",
    number,
    heading: SECTION.heading,
    title: SECTION.title,
    snippet: "the [[architectural]] committee <b>answers</b>",
    replaced: false,
    ...given,
  };
}

/** The document the chosen section stands in. */
export const DOCUMENT_BODY = {
  id: DOCUMENT_ID,
  title: SECTION.title,
  kind: "declaration",
  association_id: ABBOTT.id,
  effective_date: "2001-01-01",
  amends_document_id: null,
  amended_by: [],
  sections: [
    {
      number: SECTION.section_number,
      heading: SECTION.heading,
      body: SECTION.section_text,
      replaced_by: null,
    },
  ],
};

export function detailOf(of: { id: string }): string {
  return `${LIST}/${of.id}`;
}

export function page(items: Row[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** A stubbed fetch that also answers an empty list, the company's three
 * associations, two sections found and their document. */
export function stub(routes: Stubs) {
  return stubFetch({
    [LIST]: () => json(200, page([])),
    [ASSOCIATIONS_ROUTE]: () =>
      json(200, { items: ASSOCIATIONS, next_cursor: null }),
    [`GET ${SEARCH_PATH}`]: () =>
      json(200, { items: [hit("7.1"), hit("7.2", { replaced: true })] }),
    [DOCUMENT]: () => json(200, DOCUMENT_BODY),
    ...routes,
  });
}

/** A server whose request changes as a test says, and whose four commands
 * answer as it says, each by its path. */
export function server(
  start: Detail,
  answer: (path: string) => Response | Promise<Response>,
) {
  const state = { current: start, readFails: false };
  const stubbed = stub({
    [detailOf(start)]: () =>
      state.readFails ? json(500, {}) : json(200, state.current),
    [`POST ${DAY_PATH}`]: () => answer(DAY_PATH),
    [`POST ${DECIDE_PATH}`]: () => answer(DECIDE_PATH),
    [`POST ${APPROVE_PATH}`]: () => answer(APPROVE_PATH),
    [`POST ${REJECT_PATH}`]: () => answer(REJECT_PATH),
  });
  return { ...stubbed, state };
}

function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
      {location.hash}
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
  path = "/architectural-requests",
) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route
          path="/architectural-requests"
          element={<ArchitecturalRequests />}
        />
        <Route
          path="/architectural-requests/:requestId"
          element={<ArchitecturalRequests />}
        />
      </Routes>
      <Address />
    </>,
  );
}

/** The page with one request open, once it and its sections are read. */
export async function open(user: StaffUser | null, of: { id: string }) {
  const view = renderPage(user, `/architectural-requests/${of.id}`);
  await screen.findByRole("heading", { level: 2 });
  await waitFor(() => {
    if (document.querySelector(".architectural-hit") === null) {
      throw new Error("the sections are not read");
    }
  });
  return view;
}

export function pane(): HTMLElement {
  const element = document.querySelector<HTMLElement>(".architectural-pane");
  if (!element) {
    throw new Error("no request is open");
  }
  return element;
}

export function button(name: string): HTMLButtonElement {
  return within(pane()).getByRole("button", { name }) as HTMLButtonElement;
}

export function paneButtons(): string[] {
  return Array.from(pane().querySelectorAll("button")).map(
    (one) => one.textContent ?? "",
  );
}

export function field(name: string): HTMLInputElement {
  return within(pane()).getByLabelText(name, {
    selector: "input, textarea, select",
  }) as HTMLInputElement;
}

/** The field of the text, which a label's choices could be taken for. */
export function words(name: string): HTMLTextAreaElement {
  return within(pane()).getByRole("textbox", { name }) as HTMLTextAreaElement;
}

export function fill(element: HTMLElement, value: string) {
  fireEvent.change(element, { target: { value } });
}

export function whatWasDecided(): HTMLSelectElement {
  return within(pane()).getByRole("combobox", {
    name: /^What was decided\?/,
  }) as HTMLSelectElement;
}

/** Fills in the form of a decision of the committee, with its section. */
export async function fillDecision(
  outcome: "approved" | "approved_with_conditions" | "denied",
  text?: string,
) {
  fill(whatWasDecided(), outcome);
  fill(
    within(pane()).getByRole("combobox", { name: /^Decided by/ }),
    "committee",
  );
  fill(field("Decided on"), "2026-12-12");
  await userEvent.click(button("Choose this section"));
  if (text !== undefined) {
    fill(words(outcome === "denied" ? "Reason" : "Conditions"), text);
  }
}

/** Goes on to what the owner will read, once it can be recorded. */
export async function goOn() {
  await userEvent.click(button("Continue"));
  await waitFor(() => {
    if (button("Record it").disabled) {
      throw new Error("nothing can be recorded yet");
    }
  });
}
