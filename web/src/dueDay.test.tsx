// The mark of what is overdue is of the reader's own day
// (docs/specs/w1-when-it-is-due.md, W1-32): the day of the person's own
// clock in the person's own zone, which `today()` of `today.ts` gives.
//
// This file replaces nothing. It sets the clock a calendar object reads,
// and nothing else of time, and for one test the zone, so that the pages
// are drawn with the day `readersDay` of `times.tsx` really works out.
import { cleanup, screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { queryClient } from "./api/client";
import type { components } from "./api/schema";
import datesSource from "./dates.ts?raw";
import { ArchitecturalRequests } from "./pages/architectural-requests/ArchitecturalRequests";
import requestsSource from "./pages/architectural-requests/ArchitecturalRequests.tsx?raw";
import decideBySource from "./pages/architectural-requests/DecideBy.tsx?raw";
import {
  detail,
  detailOf,
  LIST,
  page,
  row,
  stub,
} from "./pages/architectural-requests/support";
import { Bills } from "./pages/Bills";
import billsSource from "./pages/Bills.tsx?raw";
import inboxSource from "./pages/InvoiceInbox.tsx?raw";
import nextStepSource from "./pages/InvoiceInboxNextStep.tsx?raw";
import { Questionnaires } from "./pages/Questionnaires";
import questionnairesSource from "./pages/Questionnaires.tsx?raw";
import { Work } from "./pages/Work";
import workSource from "./pages/Work.tsx?raw";
import { SESSION_KEY } from "./session";
import statesSource from "./states.ts?raw";
import {
  ADMIN,
  json,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "./test/helpers";

type Schemas = components["schemas"];
type Bill = Schemas["BillOut"];
type Questionnaire = Schemas["QuestionnaireItemOut"];
type WorkItem = Schemas["WorkItemOut"];

// The last second of Dec 15, 2026 in Los Angeles, the zone the tests run
// in, and the second after it: eight hours behind UTC in winter. At the
// first of the two a reader in Kolkata, and one in UTC, is in Dec 16.
const LAST_SECOND = "2026-12-16T07:59:59Z";
const FIRST_SECOND = "2026-12-16T08:00:00Z";

// A day that is due on Dec 15, 2026, and one that is due the day before.
const ON_THE_DAY = "2026-12-15";
const THE_DAY_BEFORE = "2026-12-14";

const ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Abbott Townhomes",
};
const OTHER = {
  id: "01960000-0000-7000-8000-0000000000a2",
  name: "Baker Condominiums",
};
const UNDER = `/api/associations/${ASSOCIATION.id}`;

/** Sets the clock a calendar object reads, and nothing else of time. */
function clockAt(moment: string) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(moment));
}

afterEach(() => {
  vi.useRealTimers();
});

/** A bill that waits, due thirty days after its invoice day. */
function bill(number: number, invoiceDate: string, dueDate: string): Bill {
  return {
    id: `01960000-0000-7000-8000-0000000000b${number}`,
    vendor: {
      id: "01960000-0000-7000-8000-0000000000c1",
      name: "Evergreen Landscaping",
      standing: null,
    },
    invoice_number: `LS-00${number}`,
    invoice_date: invoiceDate,
    due_date: dueDate,
    due_stored: false,
    description: "November mowing",
    amount_cents: 1250000,
    account: { code: "6100", name: "Landscaping" },
    fund: "operating",
    status: "open",
    approval: null,
    payment: null,
  };
}

/** A questionnaire that is not finished, to return by a day. */
function questionnaire(number: number, returnBy: string): Questionnaire {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2026-12-01",
    return_by: returnBy,
    lender_name: `Lender number ${number}`,
    association: ASSOCIATION,
    unit: { id: "01960000-0000-7000-8000-0000000000d1", label: "Unit 2" },
    question_count: 1,
    status: "new",
  };
}

/** A line of bills of an association, whose first bill is due on a day. */
function lineOfBills(association: typeof ASSOCIATION, due: string): WorkItem {
  return {
    association,
    date: null,
    title: null,
    agent: null,
    reason: null,
    period: null,
    reconciliation: null,
    count: 2,
    target: {
      page: "bills",
      association_id: association.id,
      period: null,
      bank_account_id: null,
      status: "approved",
      questionnaire_id: null,
      email_id: null,
      round_id: null,
      photograph_id: null,
      violation_id: null,
      question_id: null,
      submission_id: null,
      architectural_request_id: null,
    },
    thing: null,
    total_cents: 2500000,
    due,
  };
}

/** For each row of a table: the text of one of its cells, and whether the
 * row carries the mark, an amber pill that reads "Overdue". */
function marks(table: string, named: number): [string, boolean][] {
  return Array.from(
    document.querySelectorAll(`table.${table} tbody tr`),
    (row) => [
      row.children[named]?.textContent ?? "",
      Array.from(row.querySelectorAll(".pill.amber")).some(
        (pill) => pill.textContent === "Overdue",
      ),
    ],
  );
}

/** The `on` of each request that names one, by the request's path. */
function daysAsked(seen: string[]): [string, string | null][] {
  return seen.map((request) => {
    const url = new URL(`http://localhost${request.split(" ")[1]}`);
    return [url.pathname, url.searchParams.get("on")];
  });
}

/** The four pages that mark what is overdue, each drawn alone with two
 * things that wait: one due on Dec 15, 2026 and one due the day before.
 * What comes back is, for each page, which of the two carries the mark,
 * and the day the Bills page asked its two readings with. Of an
 * architectural request both the list's mark and the open one's come back. */
async function drawn() {
  // The Bills page.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  const bills = stubFetch({
    [`GET ${UNDER}/bills`]: () =>
      json(200, {
        items: [
          bill(1, "2026-11-15", ON_THE_DAY),
          bill(2, "2026-11-14", THE_DAY_BEFORE),
        ],
        next_cursor: null,
      }),
    [`GET ${UNDER}/bills/summary`]: () =>
      json(200, {
        open: { count: 2, amount_cents: 2500000 },
        approved: { count: 0, amount_cents: 0 },
        waiting: { count: 2, amount_cents: 2500000 },
        overdue: { count: 1, amount_cents: 1250000 },
      }),
  });
  renderAt(
    `/associations/${ASSOCIATION.id}/bills`,
    <Routes>
      <Route path="/associations/:associationId/bills" element={<Bills />} />
    </Routes>,
  );
  await screen.findByText("LS-002");
  // The invoice number is the fourth cell of an admin's row.
  const ofBills = marks("bills", 3);
  const asked = daysAsked(bills.seen());
  cleanup();
  queryClient.clear();

  // The Lender questionnaires page.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  stubFetch({
    "GET /api/lender-questionnaires": () =>
      json(200, {
        items: [questionnaire(1, ON_THE_DAY), questionnaire(2, THE_DAY_BEFORE)],
        next_cursor: null,
      }),
  });
  renderAt(
    "/questionnaires",
    <Routes>
      <Route path="/questionnaires" element={<Questionnaires />} />
    </Routes>,
  );
  await screen.findByText("Lender number 2");
  // The lender is the second cell of a row.
  const ofQuestionnaires = marks("questionnaire-table", 1);
  cleanup();
  queryClient.clear();

  // Work.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  stubFetch({
    "GET /api/work/queue": () =>
      json(200, {
        scope: "all",
        association: null,
        kinds: (
          [
            "proposal",
            "invoice_email",
            "bill_to_approve",
            "bill_to_pay",
            "bank_to_reconcile",
            "month_to_close",
            "packet_to_make",
          ] as const
        ).map((kind) => {
          const items =
            kind === "bill_to_pay"
              ? [
                  lineOfBills(ASSOCIATION, ON_THE_DAY),
                  lineOfBills(OTHER, THE_DAY_BEFORE),
                ]
              : [];
          return { kind, count: items.length * 2, items };
        }),
      } satisfies Schemas["QueueOut"]),
  });
  renderAt(
    "/work?scope=all",
    <Routes>
      <Route path="/work" element={<Work />} />
    </Routes>,
  );
  await screen.findByText(OTHER.name);
  // The association is the fourth cell of a row.
  const ofWork = marks("work", 3);
  cleanup();
  queryClient.clear();

  // The Architectural requests page: its list, and each request open.
  const requests = [
    row(1, "waiting", { kind: "fence", decide_by: ON_THE_DAY }),
    row(2, "waiting", { kind: "roof", decide_by: THE_DAY_BEFORE }),
  ];
  const ofRequests: [boolean, boolean][] = [];
  for (const one of requests) {
    queryClient.setQueryData(SESSION_KEY, ADMIN);
    stub({
      [LIST]: () => json(200, page(requests)),
      [detailOf(one)]: () => json(200, detail(one)),
    });
    renderAt(
      `/architectural-requests/${one.id}`,
      <Routes>
        <Route
          path="/architectural-requests/:requestId"
          element={<ArchitecturalRequests />}
        />
      </Routes>,
    );
    await screen.findByRole("heading", { level: 3, name: "Decide by" });
    await screen.findByRole("link", { name: /^Roof/ });
    const inList = marks("architectural-table", 0)[requests.indexOf(one)];
    ofRequests.push([
      inList?.[1] ?? false,
      document.querySelector(".architectural-day .pill.amber")?.textContent ===
        "Overdue",
    ]);
    cleanup();
    queryClient.clear();
  }

  return { ofBills, asked, ofQuestionnaires, ofWork, ofRequests };
}

// protects=W1-32: a thing is overdue when the reader's own day is after its day: the day of the person's own clock in the person's own zone, on the Bills page, on the Lender questionnaires page, on Work and on the Architectural requests page, its list and an open request, alike; a thing due on that day carries no mark, and the Bills page asks its list and its summary with that same day;
// fails_when=a bill, a questionnaire, a line of bills or a request to decide due on the reader's day carries the mark, one due the day before does not, a page takes its day in UTC or in a fixed zone, so that a reader in Los Angeles in the evening reads tomorrow's marks or one in Kolkata yesterday's, the mark does not follow the clock past midnight, or the Bills page asks with another day than the one its marks are of;
// no_claim=answers are stubbed; one midnight, in two zones, with the clock set by the test: a browser's own zone and clock are not tried here, and the server does not check the day it is handed. That `today()` is the day `readersDay` gives is `today.test.ts`'s.
test("the mark is of the reader's own day, in the reader's own zone", async () => {
  const bothOf = (first: string, second: string, mark: [boolean, boolean]) => [
    [first, mark[0]],
    [second, mark[1]],
  ];
  const lenders = ["Lender number 1", "Lender number 2"] as const;
  const names = [ASSOCIATION.name, OTHER.name] as const;

  // The last second of Dec 15 in Los Angeles: what is due on Dec 15 is
  // not overdue, and what was due on Dec 14 is.
  clockAt(LAST_SECOND);
  const evening = await drawn();
  expect(evening.ofBills).toEqual(bothOf("LS-001", "LS-002", [false, true]));
  expect(evening.ofQuestionnaires).toEqual(bothOf(...lenders, [false, true]));
  expect(evening.ofWork).toEqual(bothOf(...names, [false, true]));
  expect(evening.ofRequests).toEqual([
    [false, false],
    [true, true],
  ]);
  // The list and the summary were asked with that day, the reader's.
  expect(evening.asked).toEqual([
    [`${UNDER}/bills`, "2026-12-15"],
    [`${UNDER}/bills/summary`, "2026-12-15"],
  ]);

  // At that same second a reader in Kolkata is in Dec 16 already: what
  // was due on Dec 15 is overdue there.
  zoneForThisTest("Asia/Kolkata");
  const morning = await drawn();
  expect(morning.ofBills).toEqual(bothOf("LS-001", "LS-002", [true, true]));
  expect(morning.ofQuestionnaires).toEqual(bothOf(...lenders, [true, true]));
  expect(morning.ofWork).toEqual(bothOf(...names, [true, true]));
  expect(morning.ofRequests).toEqual([
    [true, true],
    [true, true],
  ]);
  expect(morning.asked).toEqual([
    [`${UNDER}/bills`, "2026-12-16"],
    [`${UNDER}/bills/summary`, "2026-12-16"],
  ]);

  // Back in Los Angeles, one second later: the day has turned, and the
  // mark follows the clock.
  zoneForThisTest("America/Los_Angeles");
  expect((await drawn()).ofBills).toEqual(
    bothOf("LS-001", "LS-002", [false, true]),
  );
  clockAt(FIRST_SECOND);
  const midnight = await drawn();
  expect(midnight.ofBills).toEqual(bothOf("LS-001", "LS-002", [true, true]));
  expect(midnight.ofQuestionnaires).toEqual(bothOf(...lenders, [true, true]));
  expect(midnight.ofWork).toEqual(bothOf(...names, [true, true]));
  expect(midnight.ofRequests).toEqual([
    [true, true],
    [true, true],
  ]);
});

// protects=W1-32: the pages that show what is due, the form that takes a due day, and the two files that word a day and a state build no calendar object and read no clock of their own: the reader's day is read in one file, `times.tsx`, and reaches a page through `today()`;
// fails_when=`Bills.tsx`, `Questionnaires.tsx`, `Work.tsx`, `ArchitecturalRequests.tsx`, `DecideBy.tsx`, `InvoiceInbox.tsx`, `InvoiceInboxNextStep.tsx`, `states.ts` or `dates.ts` names `Date`, `Intl` or a locale's formatter, as when a page writes `new Date` in the place of `today()`; a page that marks what is overdue does not ask `today.ts` for its day or `states.ts` for the mark; or `states.ts` tells what is overdue otherwise than from the two texts, by `daysBetween`;
// no_claim=the files are read as text, comments among them; a calendar object built by another spelling would not be seen. That `times.tsx` is the one file of the screens that builds one is held by `times.test.tsx`, which this piece does not change.
test("the pages of what is due, states.ts and dates.ts name no Date", () => {
  for (const [name, source] of [
    ["Bills.tsx", billsSource],
    ["Questionnaires.tsx", questionnairesSource],
    ["Work.tsx", workSource],
    ["ArchitecturalRequests.tsx", requestsSource],
    ["DecideBy.tsx", decideBySource],
    ["InvoiceInbox.tsx", inboxSource],
    ["InvoiceInboxNextStep.tsx", nextStepSource],
    ["states.ts", statesSource],
    ["dates.ts", datesSource],
  ] as const) {
    expect(source.length, name).toBeGreaterThan(1000);
    expect(source, name).not.toMatch(/\bDate\b/);
    expect(source, name).not.toMatch(/Intl|toLocale/);
  }
  // Each page that marks what is overdue asks the one file for its day,
  // and the one table for the mark.
  for (const [name, source] of [
    ["Bills.tsx", billsSource],
    ["Questionnaires.tsx", questionnairesSource],
    ["Work.tsx", workSource],
    ["ArchitecturalRequests.tsx", requestsSource],
    ["DecideBy.tsx", decideBySource],
  ] as const) {
    expect(source, name).toMatch(/import \{ today \} from "(\.\.\/)+today";/);
    expect(source, name).toMatch(/\bdueState\b/);
    expect(source, name).toMatch(/\btoday\(\)/);
  }
  // The form that takes a due day asks the same file.
  expect(nextStepSource).toMatch(/import \{ today \} from "\.\.\/today";/);
  // What is overdue is told from the two days' texts.
  expect(statesSource).toMatch(/import \{ daysBetween \} from "\.\/dates";/);
  expect(statesSource).toMatch(/daysBetween\(day, on\)/);
  // The check sees what it looks for.
  expect("const now = new Date();").toMatch(/\bDate\b/);
  expect("Date.now()").toMatch(/\bDate\b/);
  expect("day.toLocaleDateString()").toMatch(/Intl|toLocale/);
});
