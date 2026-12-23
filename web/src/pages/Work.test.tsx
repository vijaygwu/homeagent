// What waits for a person (docs/specs/m2-2-work-in-view.md, W-10, W-11):
// what the page shows of the answer of GET /api/work/queue, in the words
// the spec gives, and its place in the shell.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { DUE, pillClass } from "../states";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { addressOf } from "./Work";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type Queue = components["schemas"]["QueueOut"];
type KindOfWork = components["schemas"]["WorkKindOut"];
type Item = components["schemas"]["WorkItemOut"];
type Target = components["schemas"]["TargetOut"];
type Kind = KindOfWork["kind"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const OTHER_ID = "01960000-0000-7000-8000-0000000000a2";
const ACCOUNT_ID = "01960000-0000-7000-8000-0000000000b1";
const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
const ABBOTT = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };
const BAKER = { id: OTHER_ID, name: "Baker Condominiums" };
const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};

// The nine kinds, in the order the server gives them: the seven, the one
// inspections by hand gave the work (docs/specs/m4-7-1-inspections.md),
// and the one the reading of the photographs gave it
// (docs/specs/m4-7-2-photograph-reading.md).
const KINDS: Kind[] = [
  "proposal",
  "invoice_email",
  "bill_to_approve",
  "bill_to_pay",
  "bank_to_reconcile",
  "month_to_close",
  "packet_to_make",
  "violation_to_notice",
  "photograph_to_look_at",
  "architectural_request",
];

// Two emails, by the ids their addresses hold.
const EMAIL_ID = "01960000-0000-7000-8000-0000000000c1";
const OTHER_EMAIL_ID = "01960000-0000-7000-8000-0000000000c2";
const QUESTION_ID = "01960000-0000-7000-8000-0000000000c3";
const SUBMISSION_ID = "01960000-0000-7000-8000-0000000000c4";
const REQUEST_ID = "01960000-0000-7000-8000-0000000000c5";

function target(page: Target["page"], fields: Partial<Target> = {}): Target {
  return {
    page,
    association_id: null,
    period: null,
    bank_account_id: null,
    status: null,
    questionnaire_id: null,
    email_id: null,
    round_id: null,
    photograph_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    ...fields,
  };
}

function item(fields: Partial<Item> & Pick<Item, "target">): Item {
  return {
    association: null,
    date: "2025-03-10",
    title: null,
    agent: null,
    reason: null,
    period: null,
    reconciliation: null,
    count: 1,
    thing: null,
    total_cents: null,
    due: null,
    ...fields,
  };
}

/** The seven kinds, each with the items and the count given, or none. */
function queue(
  kinds: Partial<Record<Kind, { count?: number; items: Item[] }>>,
  answer: Partial<Queue> = {},
): Queue {
  return {
    scope: "all",
    association: null,
    kinds: KINDS.map((kind) => ({
      kind,
      count: kinds[kind]?.count ?? kinds[kind]?.items.length ?? 0,
      items: kinds[kind]?.items ?? [],
    })),
    ...answer,
  };
}

function stubQueue(answer: Queue) {
  return stubFetch({
    ...SESSION,
    "GET /api/work/queue": () => json(200, answer),
  });
}

/** Each card of the page: its heading, and the text and the link of each
 * of its rows. */
function cards(main: HTMLElement) {
  return Array.from(main.querySelectorAll(".table-card")).map((card) => ({
    heading: card.querySelector("caption")?.textContent,
    rows: Array.from(card.querySelectorAll("tbody tr")).map((row) => ({
      cells: Array.from(row.children).map((cell) => cell.textContent),
      link: row.querySelector("a")?.getAttribute("href") ?? null,
    })),
  }));
}

// One item of each kind, and of the proposals and the emails two: one
// with an association or a subject, and one without. The proposals are
// more than the card shows. The bills are lines: one for each association
// that has bills of that state, with how many and what they come to.
const EVERY_KIND = queue({
  proposal: {
    // More than the card shows.
    count: 24,
    items: [
      item({
        association: ABBOTT,
        date: "2025-03-11",
        title: "record_vendor_invoice",
        agent: "Invoice agent",
        target: target("invoices", { email_id: EMAIL_ID }),
      }),
      item({
        date: "2025-03-12",
        title: "create_vendor",
        agent: "Onboarding agent",
        target: target("audit"),
      }),
    ],
  },
  invoice_email: {
    items: [
      item({
        date: "2025-03-01",
        title: "Invoice DEMO-0002",
        reason: "no association is named",
        target: target("invoices", { email_id: EMAIL_ID }),
      }),
      item({
        date: "2025-03-02",
        target: target("invoices", { email_id: OTHER_EMAIL_ID }),
      }),
    ],
  },
  bill_to_approve: {
    items: [
      item({
        association: ABBOTT,
        date: null,
        count: 1,
        total_cents: 125_000,
        target: target("bills", {
          association_id: ASSOCIATION_ID,
          status: "open",
        }),
      }),
    ],
  },
  bill_to_pay: {
    // The kind's count is the number of bills: the sum of its lines.
    count: 31,
    items: [
      item({
        association: ABBOTT,
        date: null,
        count: 24,
        total_cents: 3_786_486,
        target: target("bills", {
          association_id: ASSOCIATION_ID,
          status: "approved",
        }),
      }),
      item({
        association: BAKER,
        date: null,
        count: 7,
        total_cents: 912_340,
        target: target("bills", {
          association_id: OTHER_ID,
          status: "approved",
        }),
      }),
    ],
  },
  bank_to_reconcile: {
    items: [
      item({
        association: ABBOTT,
        date: "2025-03-01",
        title: "Operating account",
        period: "2025-03",
        reconciliation: "none",
        target: target("bank", {
          association_id: ASSOCIATION_ID,
          period: "2025-03",
          bank_account_id: ACCOUNT_ID,
        }),
      }),
      item({
        association: BAKER,
        date: "2025-04-01",
        title: "Reserve account",
        period: "2025-04",
        reconciliation: "stale",
        target: target("bank", {
          association_id: OTHER_ID,
          period: "2025-04",
          bank_account_id: ACCOUNT_ID,
        }),
      }),
    ],
  },
  month_to_close: {
    items: [
      item({
        association: BAKER,
        date: "2025-05-01",
        period: "2025-05",
        target: target("trial-balance", {
          association_id: OTHER_ID,
          period: "2025-05",
        }),
      }),
    ],
  },
  packet_to_make: {
    items: [
      item({
        association: ABBOTT,
        date: "2025-02-01",
        period: "2025-02",
        target: target("board-packets", {
          association_id: ASSOCIATION_ID,
          period: "2025-02",
        }),
      }),
    ],
  },
});

// protects=W-10: a person reads their work by kind: a card for each kind that has items, headed by the kind's name and its count, and under it each item as what it is, which is the link to where it is worked, its detail, its date and its association, with how many more there are when a kind has more than it shows;
// fails_when=a kind's card is missing, out of order or named otherwise, a count is the number of rows shown, a row's words are not the spec's for its kind, an email with no subject or no coding is shown empty, a row's link leads otherwise than its target says, a line of bills shows a day or another detail than what its bills come to, or "and N more" is missing or miscounted;
// no_claim=the answer is stubbed; the pages the links lead to are not opened here.
test("each kind that has items is a card, and each item a row of four", async () => {
  const fetched = stubQueue(EVERY_KIND);
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Operating account")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
  expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
    "Work",
  );
  const under = `/associations/${ASSOCIATION_ID}`;
  const underOther = `/associations/${OTHER_ID}`;
  // The link of a row is its first cell's: the name of the thing. The
  // last cell is the association's name, or empty for an item of none.
  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 24",
      rows: [
        {
          cells: [
            "Record a bill",
            "Proposed by Invoice agent",
            "Mar 11, 2025",
            "Abbott Townhomes",
          ],
          link: `/invoices/${EMAIL_ID}`,
        },
        {
          // A proposal no page decides: its phrase, and no link.
          cells: [
            "Add a vendor",
            "Proposed by Onboarding agent",
            "Mar 12, 2025",
            "",
          ],
          link: null,
        },
        { cells: ["and 22 more"], link: null },
      ],
    },
    {
      heading: "Invoice emails for a person 2",
      rows: [
        {
          cells: [
            "Invoice DEMO-0002",
            "Needs a person: no association is named",
            "Mar 1, 2025",
            "",
          ],
          link: `/invoices/${EMAIL_ID}`,
        },
        {
          cells: ["(no subject)", "Not coded yet", "Mar 2, 2025", ""],
          link: `/invoices/${OTHER_EMAIL_ID}`,
        },
      ],
    },
    {
      heading: "Bills to approve 1",
      rows: [
        {
          cells: ["1 bill to approve", "1,250.00", "", "Abbott Townhomes"],
          link: `${under}/bills?status=open`,
        },
      ],
    },
    {
      // The kind's count, and one row for each line: no "and N more".
      heading: "Bills to pay 31",
      rows: [
        {
          cells: ["24 bills to pay", "37,864.86", "", "Abbott Townhomes"],
          link: `${under}/bills?status=approved`,
        },
        {
          cells: ["7 bills to pay", "9,123.40", "", "Baker Condominiums"],
          link: `${underOther}/bills?status=approved`,
        },
      ],
    },
    {
      heading: "Bank accounts to reconcile 2",
      rows: [
        {
          cells: [
            "Operating account",
            "March 2025 Not reconciled",
            "Mar 1, 2025",
            "Abbott Townhomes",
          ],
          link: `${under}/bank?account=${ACCOUNT_ID}&period=2025-03`,
        },
        {
          cells: [
            "Reserve account",
            "April 2025 Needs reconciling again",
            "Apr 1, 2025",
            "Baker Condominiums",
          ],
          link: `${underOther}/bank?account=${ACCOUNT_ID}&period=2025-04`,
        },
      ],
    },
    {
      heading: "Months ready to close 1",
      rows: [
        {
          cells: [
            "May 2025",
            "Every bank account is reconciled",
            "May 1, 2025",
            "Baker Condominiums",
          ],
          link: `${underOther}/trial-balance?period=2025-05`,
        },
      ],
    },
    {
      heading: "Packets to make 1",
      rows: [
        {
          cells: [
            "February 2025",
            "Closed, with no packet",
            "Feb 1, 2025",
            "Abbott Townhomes",
          ],
          link: `${under}/board-packets?make=2025-02`,
        },
      ],
    },
  ]);
  // A reconciliation's state is the bank page's own pill.
  expect(
    Array.from(main.querySelectorAll("td .pill")).map((pill) => [
      pill.textContent,
      pill.className,
    ]),
  ).toEqual([
    ["Not reconciled", "pill amber"],
    ["Needs reconciling again", "pill amber"],
  ]);
  // Each table stands in a card that scrolls sideways.
  for (const table of main.querySelectorAll("table")) {
    expect(table.parentElement?.className).toBe("table-card");
  }
  expect(within(main).queryByText("Nothing waits.")).toBeNull();
});

// protects=W-10: with no association in the address the page offers Mine and All, asks for the scope the address holds or for none, and marks the scope the answer names; a kind with nothing has no card, and with nothing at all the page says so;
// fails_when=the two links are missing or lead elsewhere, the page sends a scope the address did not hold, the mark is not the answer's, an empty kind is drawn, or "Nothing waits." is not shown for an empty queue or is shown beside a card;
// no_claim=the answers are stubbed.
test("with no association the page offers Mine and All, and says when nothing waits", async () => {
  const fetched = stubQueue(queue({}, { scope: "mine" }));
  const first = renderAt("/work", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Nothing waits.")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue",
  ]);
  expect(main.textContent).toBe(["Work", "MineAll", "Nothing waits."].join(""));
  const mine = within(main).getByRole("link", { name: "Mine" });
  const all = within(main).getByRole("link", { name: "All" });
  expect(mine.getAttribute("href")).toBe("/work?scope=mine");
  expect(all.getAttribute("href")).toBe("/work?scope=all");
  expect(mine.getAttribute("aria-current")).toBe("page");
  expect(all.hasAttribute("aria-current")).toBe(false);
  expect(main.querySelectorAll(".table-card")).toHaveLength(0);
  expect(within(main).queryByRole("link", { name: "All work" })).toBeNull();
  first.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // One kind with an item: its card alone, and no "Nothing waits."
  const second = stubQueue(
    queue({
      month_to_close: {
        items: [
          item({
            association: BAKER,
            date: "2025-05-01",
            period: "2025-05",
            target: target("trial-balance", {
              association_id: OTHER_ID,
              period: "2025-05",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const shown = await screen.findByRole("main");
  expect(await within(shown).findByText("May 2025")).toBeTruthy();
  expect(second.seen()[2]).toBe("GET /api/work/queue?scope=all");
  expect(cards(shown).map((card) => card.heading)).toEqual([
    "Months ready to close 1",
  ]);
  expect(within(shown).queryByText("Nothing waits.")).toBeNull();
  expect(
    within(shown)
      .getByRole("link", { name: "All" })
      .getAttribute("aria-current"),
  ).toBe("page");
});

// protects=W-10: with an association in the address the page shows that association's work alone: it asks for it by id and for no scope, names it from the answer, offers no scope and leads back to all the work;
// fails_when=the request holds a scope or lacks the id, the scope links are drawn, the association's name or the link "All work" is missing, or the link leads elsewhere than /work;
// no_claim=the answer is stubbed; that the server gives that association's items alone is held by the server's tests.
test("with an association the page shows its work alone, and leads back to all work", async () => {
  const fetched = stubQueue(
    queue(
      {
        bill_to_approve: {
          items: [
            // The association's one bill to approve, as one line.
            item({
              association: ABBOTT,
              date: null,
              count: 1,
              total_cents: 125_000,
              target: target("bills", {
                association_id: ASSOCIATION_ID,
                status: "open",
              }),
            }),
          ],
        },
      },
      { association: ABBOTT },
    ),
  );
  // A scope in the address beside the association is not passed on.
  renderAt(`/work?association_id=${ASSOCIATION_ID}&scope=mine`, <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("1 bill to approve")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET /api/work/queue?association_id=${ASSOCIATION_ID}`,
  ]);
  expect(main.textContent).toBe(
    [
      "Work",
      "All work",
      "Abbott Townhomes",
      "Bills to approve 1",
      // The line: its count's words, what its bills come to, no day, and
      // its association.
      "1 bill to approve",
      "1,250.00",
      "Abbott Townhomes",
    ].join(""),
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Abbott Townhomes" }),
  ).toBeTruthy();
  const back = within(main).getByRole("link", { name: "All work" });
  expect(back.getAttribute("href")).toBe("/work");
  expect(back.parentElement?.className).toBe("page-links");
  expect(within(main).queryByRole("link", { name: "Mine" })).toBeNull();
  expect(within(main).queryByRole("link", { name: "All" })).toBeNull();

  // All work: the page asks again, with no association and no scope.
  await userEvent.click(back);
  expect(await within(main).findByRole("link", { name: "Mine" })).toBeTruthy();
  expect(fetched.seen()[3]).toBe("GET /api/work/queue");
});

// protects=work that cannot be read says so and can be asked for again, and what the server sends is shown as text;
// fails_when=a failed request leaves the page empty or shows a card, Try again does not ask again, or markup in a title or a reason is drawn as markup;
// no_claim=one failure, a 500.
test("work that could not be loaded says so, and an item is shown as text", async () => {
  let failing = true;
  stubFetch({
    ...SESSION,
    "GET /api/work/queue": () =>
      failing
        ? json(500, { detail: "Server error" })
        : json(
            200,
            queue({
              invoice_email: {
                items: [
                  item({
                    title: "<b>Pay now</b>",
                    reason: "<script>alert(1)</script>",
                    target: target("invoices", { email_id: EMAIL_ID }),
                  }),
                ],
              },
            }),
          ),
  });
  renderAt("/work", <App />);
  const main = await screen.findByRole("main");
  const alert = await within(main).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the work. Try again");
  expect(main.querySelectorAll(".table-card")).toHaveLength(0);

  failing = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await within(main).findByText("<b>Pay now</b>")).toBeTruthy();
  expect(within(main).getByText("<script>alert(1)</script>")).toBeTruthy();
  expect(main.querySelector("b, script")).toBeNull();
});

// protects=U4-17: a target is turned into the one address of the fifteen that its page has, with what that page reads from its address and nothing more, and a proposal no page decides has none;
// fails_when=an address lacks the association, the status, the month, the bank account, the questionnaire or the email its page reads, holds one it does not, or ends in `null`; an email's row leads to the list of the inbox, a drafted report's to every draft of its association or a packet's to the list of packets where the target names the thing; a step of a close leads elsewhere than to the close desk of its association; or a target `audit` is given an address;
// no_claim=the function alone; the browser test follows an email's link and a line of bills against the real pages, and no browser test meets a proposal that waits.
test("a target is one of fifteen pages, fourteen of them with an address", () => {
  const all: Partial<Target> = {
    association_id: ASSOCIATION_ID,
    period: "2025-03",
    bank_account_id: ACCOUNT_ID,
    status: "approved",
    questionnaire_id: QUESTIONNAIRE_ID,
    question_id: QUESTION_ID,
    submission_id: SUBMISSION_ID,
    architectural_request_id: REQUEST_ID,
    email_id: EMAIL_ID,
  };
  const under = `/associations/${ASSOCIATION_ID}`;
  expect(addressOf(target("invoices", all))).toBe(`/invoices/${EMAIL_ID}`);
  // A target with no email: the page's own address, with no parameter.
  expect(addressOf(target("invoices", { ...all, email_id: null }))).toBe(
    "/invoices",
  );
  // A proposal no page decides has no address: the audit log is not where
  // it is decided.
  expect(addressOf(target("audit", all))).toBeNull();
  expect(addressOf(target("audit"))).toBeNull();
  expect(addressOf(target("bills", all))).toBe(
    `${under}/bills?status=approved`,
  );
  expect(addressOf(target("bills", { ...all, status: "open" }))).toBe(
    `${under}/bills?status=open`,
  );
  expect(addressOf(target("bank", all))).toBe(
    `${under}/bank?account=${ACCOUNT_ID}&period=2025-03`,
  );
  expect(addressOf(target("trial-balance", all))).toBe(
    `${under}/trial-balance?period=2025-03`,
  );
  // The form that makes a packet, open on the month.
  expect(addressOf(target("board-packets", all))).toBe(
    `${under}/board-packets?make=2025-03`,
  );
  expect(addressOf(target("board-packets", { ...all, period: null }))).toBe(
    `${under}/board-packets`,
  );
  // A questionnaire's page is a page of the company: its address holds the
  // questionnaire and no association.
  expect(addressOf(target("questionnaire", all))).toBe(
    `/questionnaires/${QUESTIONNAIRE_ID}`,
  );
  expect(
    addressOf(target("questionnaire", { questionnaire_id: QUESTIONNAIRE_ID })),
  ).toBe(`/questionnaires/${QUESTIONNAIRE_ID}`);
  // The drafted report of a month.
  expect(addressOf(target("board-reports", all))).toBe(
    `${under}/board-packets/reports?period=2025-03`,
  );
  expect(addressOf(target("board-reports", { association_id: OTHER_ID }))).toBe(
    `/associations/${OTHER_ID}/board-packets/reports`,
  );
  // The close desk of an association, and nothing else of the target.
  expect(addressOf(target("close", all))).toBe(`${under}/close`);
  expect(addressOf(target("close", { association_id: OTHER_ID }))).toBe(
    `/associations/${OTHER_ID}/close`,
  );
  // An invoice a vendor sent: the inbox's second tab, and no association.
  expect(addressOf(target("vendor_submission", all))).toBe(
    `/invoices/from-vendors/${SUBMISSION_ID}`,
  );
  // A request to change the outside of a home, and no association.
  expect(addressOf(target("architectural_request", all))).toBe(
    `/architectural-requests/${REQUEST_ID}`,
  );
  // A group of rules that waits: its association's rule sheet
  // (docs/specs/m5-1-association-onboarding.md).
  expect(addressOf(target("rule_sheet", all))).toBe(`${under}/rule-sheet`);
  // The page Track record, which holds the bills to check: nothing of the
  // target is in its address.
  expect(addressOf(target("track_record", all))).toBe("/agents/record");
  // Each address holds what its page reads and nothing more, and none
  // holds `null`.
  const pages: Target["page"][] = [
    "invoices",
    "audit",
    "bills",
    "bank",
    "trial-balance",
    "board-packets",
    "questionnaire",
    "board-reports",
    "close",
    "inspections",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "rule_sheet",
    "track_record",
  ];
  const reads: Record<Target["page"], string[]> = {
    invoices: [EMAIL_ID],
    audit: [],
    bills: [ASSOCIATION_ID, "approved"],
    bank: [ASSOCIATION_ID, ACCOUNT_ID, "2025-03"],
    "trial-balance": [ASSOCIATION_ID, "2025-03"],
    "board-packets": [ASSOCIATION_ID, "2025-03"],
    questionnaire: [QUESTIONNAIRE_ID],
    "board-reports": [ASSOCIATION_ID, "2025-03"],
    close: [ASSOCIATION_ID],
    inspections: [ASSOCIATION_ID, "approved"],
    owner_email: [EMAIL_ID],
    owner_question: [QUESTION_ID],
    vendor_submission: [SUBMISSION_ID],
    architectural_request: [REQUEST_ID],
    rule_sheet: [ASSOCIATION_ID],
    track_record: [],
  };
  const values = [
    ASSOCIATION_ID,
    ACCOUNT_ID,
    QUESTIONNAIRE_ID,
    EMAIL_ID,
    QUESTION_ID,
    SUBMISSION_ID,
    REQUEST_ID,
    "2025-03",
    "approved",
  ];
  for (const page of pages) {
    const address = addressOf(target(page, all)) ?? "";
    expect(address, page).not.toContain("null");
    expect(
      values.filter((value) => address.includes(value)).sort(),
      page,
    ).toEqual([...reads[page]].sort());
  }
});

// protects=C1-12: a draft that waits is a row of the proposals to decide whose name is the link, which leads to the page where it is decided, a questionnaire's to that questionnaire and a drafted report's to the drafted report of its month, and its association stands beside it as text;
// fails_when=the link of a questionnaire's draft or of a drafted report leads to the audit log, to another questionnaire or association or to every draft of the association, is named otherwise than by the item's own name, the association is a link, or the page gains a word for them;
// no_claim=the answer is stubbed; no browser test follows these two links, since after `make check` both drafts are decided.
test("a waiting draft's row leads to the page where it is decided", async () => {
  stubQueue(
    queue({
      proposal: {
        items: [
          item({
            association: ABBOTT,
            date: "2025-03-11",
            title: "finalize_lender_questionnaire",
            agent: "Lender questionnaire agent",
            target: target("questionnaire", {
              questionnaire_id: QUESTIONNAIRE_ID,
            }),
          }),
          item({
            association: BAKER,
            date: "2025-03-12",
            title: "make_board_packet",
            agent: "Board report agent",
            target: target("board-reports", {
              association_id: OTHER_ID,
              period: "2025-01",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(
    await within(main).findByText("Finalize a lender questionnaire"),
  ).toBeTruthy();

  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 2",
      rows: [
        {
          cells: [
            "Finalize a lender questionnaire",
            "Proposed by Lender questionnaire agent",
            "Mar 11, 2025",
            "Abbott Townhomes",
          ],
          link: `/questionnaires/${QUESTIONNAIRE_ID}`,
        },
        {
          cells: [
            "Make a board packet",
            "Proposed by Board report agent",
            "Mar 12, 2025",
            "Baker Condominiums",
          ],
          link: `/associations/${OTHER_ID}/board-packets/reports?period=2025-01`,
        },
      ],
    },
  ]);
  // The page's own words are what they were: its title, the two links of
  // the scope, and the card.
  expect(main.textContent).toBe(
    [
      "Work",
      "MineAll",
      "Proposals to decide 2",
      "Finalize a lender questionnaire",
      "Proposed by Lender questionnaire agent",
      "Mar 11, 2025",
      "Abbott Townhomes",
      "Make a board packet",
      "Proposed by Board report agent",
      "Mar 12, 2025",
      "Baker Condominiums",
    ].join(""),
  );
  // Each link is one link of the app, found by the item's own name, and
  // the association beside it is text.
  expect(
    within(main)
      .getByRole("link", { name: "Finalize a lender questionnaire" })
      .getAttribute("href"),
  ).toBe(`/questionnaires/${QUESTIONNAIRE_ID}`);
  expect(
    within(main)
      .getByRole("link", { name: "Make a board packet" })
      .getAttribute("href"),
  ).toBe(`/associations/${OTHER_ID}/board-packets/reports?period=2025-01`);
  for (const name of ["Abbott Townhomes", "Baker Condominiums"]) {
    expect(within(main).queryByRole("link", { name })).toBeNull();
    expect(within(main).getByText(name).tagName).toBe("TD");
  }
});

// protects=W-11: on the work page the side navigation marks Work, with an association in the address or without, and there are no tabs of an association;
// fails_when=Work is not the one link marked, Associations is marked because the address names an association, or the tabs are drawn;
// no_claim=the ten links, their order and their icons are held by the shell's own test.
test.each([
  "/work",
  "/work?scope=all",
  `/work?association_id=${ASSOCIATION_ID}`,
])("%s is drawn in the shell with Work marked", async (path) => {
  stubQueue(queue({}));
  renderAt(path, <App />);
  await screen.findByText("Nothing waits.");
  const side = screen.getByRole("navigation", { name: "Main" });
  expect(
    within(side)
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.textContent),
  ).toEqual(["Work"]);
  expect(within(side).getAllByRole("link")).toHaveLength(12);
  expect(screen.queryByRole("navigation", { name: "Association" })).toBeNull();
  expect(screen.getAllByRole("main")).toHaveLength(1);
});

// --- One set of words (docs/specs/u3-one-set-of-words.md) ----------------

// protects=U3-21: on Work the reason an agent stopped is framed as the inbox frames it, "Needs a person: " and then the stored text, which stands in an element of its own and is shown character for character, as text;
// fails_when=a reason stands alone in its cell, the frame is missing or reworded, the stored text is given a capital letter, a full stop or other words by the page, it shares its element with the frame so that it cannot be found by its own characters, or markup in it is drawn as markup; or an email that was not coded yet gains the frame;
// no_claim=the answer is stubbed. Whole sentences for the stand-in's reasons are the server's, and a later piece's.
test("a reason follows Needs a person, in an element of its own, as it was stored", async () => {
  const reasons = [
    "no association is named",
    "<script>alert(1)</script>",
    "The model's reply did not have the fields a coding needs.",
    "  two  spaces, and an end with no stop ",
  ];
  stubQueue(
    queue({
      invoice_email: {
        items: [
          ...reasons.map((reason, place) =>
            item({
              title: `Invoice R-${place}`,
              reason,
              target: target("invoices", { email_id: EMAIL_ID }),
            }),
          ),
          item({
            title: "Invoice R-9",
            target: target("invoices", { email_id: OTHER_EMAIL_ID }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Invoice R-0");

  const rows = Array.from(main.querySelectorAll("tbody tr"));
  expect(rows).toHaveLength(5);
  for (const [place, reason] of reasons.entries()) {
    const detail = rows[place]?.children[1];
    // The stored text, in an element that holds it and nothing else.
    const own = detail?.querySelectorAll("span.work-reason");
    expect(own).toHaveLength(1);
    expect(own?.[0]?.textContent, reason).toBe(reason);
    expect(own?.[0]?.children, reason).toHaveLength(0);
    // The frame before it, and nothing after it.
    expect(detail?.textContent, reason).toBe(`Needs a person: ${reason}`);
    // A state inside a sentence is no pill.
    expect(detail?.querySelector(".pill"), reason).toBeNull();
  }
  // Found by its own characters, each of them as stored.
  expect(within(main).getByText("no association is named").tagName).toBe(
    "SPAN",
  );
  expect(within(main).queryByText("No association is named")).toBeNull();
  expect(within(main).getByText("<script>alert(1)</script>")).toBeTruthy();
  expect(main.querySelector("script")).toBeNull();
  // An email that was not coded yet has no reason and no frame.
  expect(rows[4]?.children[1]?.textContent).toBe("Not coded yet");
  expect(rows[4]?.querySelector(".work-reason")).toBeNull();
});

// protects=U3-4 and U3-18: on Work a proposal begins its row with the plain phrase of its command, as a thing proposed, and every day and every month of a row is written in words;
// fails_when=a proposal's title is printed as it came, the done phrase is shown for a thing that waits, a command the table lacks is printed with its underscores, or a row's day or month is shown as stored;
// no_claim=the answer is stubbed; the hosted demo is where proposals wait in the world.
test("a proposal reads its command's phrase, and a row's day and month are in words", async () => {
  const proposals: [string, string][] = [
    ["record_vendor_invoice", "Record a bill"],
    ["create_vendor", "Add a vendor"],
    ["finalize_lender_questionnaire", "Finalize a lender questionnaire"],
    ["make_board_packet", "Make a board packet"],
    ["close_period", "Close a month"],
    // A name the table does not hold is never printed as stored.
    ["some_new_thing", "Some new thing"],
  ];
  stubQueue(
    queue({
      proposal: {
        items: proposals.map(([title], place) =>
          item({
            association: ABBOTT,
            date: `2025-0${place + 1}-0${place + 1}`,
            title,
            agent: "Invoice agent",
            target: target("audit"),
          }),
        ),
      },
      month_to_close: {
        items: [
          item({
            association: BAKER,
            date: "2025-12-31",
            period: "2025-12",
            target: target("trial-balance", {
              association_id: OTHER_ID,
              period: "2025-12",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Record a bill");

  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 6",
      rows: proposals.map(([, phrase], place) => ({
        cells: [
          phrase,
          "Proposed by Invoice agent",
          [
            "Jan 1, 2025",
            "Feb 2, 2025",
            "Mar 3, 2025",
            "Apr 4, 2025",
            "May 5, 2025",
            "Jun 6, 2025",
          ][place],
          "Abbott Townhomes",
        ],
        // A proposal whose target is the audit log is decided on no page:
        // its phrase is text, and its row has no link.
        link: null,
      })),
    },
    {
      heading: "Months ready to close 1",
      rows: [
        {
          cells: [
            "December 2025",
            "Every bank account is reconciled",
            "Dec 31, 2025",
            "Baker Condominiums",
          ],
          // The address keeps the month as stored.
          link: `/associations/${OTHER_ID}/trial-balance?period=2025-12`,
        },
      ],
    },
  ]);
  // The row's first cell is its heading, and holds the phrase alone.
  expect(
    Array.from(main.querySelectorAll("th.work-what")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual([...proposals.map(([, phrase]) => phrase), "December 2025"]);
  expect(main.textContent).not.toContain("_");
  expect(main.textContent).not.toMatch(/[0-9]{4}-[0-9]{2}/);
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

/** Each row of the page that is an item: its cells, and where its links
 * stand. */
function rowsOf(main: HTMLElement) {
  return Array.from(main.querySelectorAll("tbody tr:not(.more)")).map((row) => {
    const cells = Array.from(row.children);
    const first = cells[0] as HTMLElement;
    const link = first.querySelector("a");
    return {
      first: [first.tagName, first.className, first.textContent],
      // The link is the whole of the first cell, and has the class of a
      // row's link.
      link:
        link === null
          ? null
          : [
              link.getAttribute("href"),
              link.className,
              link.textContent,
              link.parentElement === first,
            ],
      linksElsewhere: cells
        .slice(1)
        .reduce((sum, cell) => sum + cell.querySelectorAll("a").length, 0),
      last: [cells[3]?.tagName, cells[3]?.textContent],
      cells: cells.length,
    };
  });
}

// protects=U4-16: on Work the name of the thing that waits is the link and opens the thing itself, and its association stands at the row's end as text: no link is named by a page or by an association;
// fails_when=the first cell of an item's row is not its name as a link to the address of its target, the association is the link of a row again, the last cell holds a link or is not empty for an item of no association, a link of the page is named "Invoice inbox" or "Audit log", a proposal whose target is the audit log has a link, or markup in a subject is drawn as markup and not as its characters, inside its link;
// no_claim=the answer is stubbed: an item of every kind, a proposal of each of the five pages a proposal leads to, and an email whose subject holds markup.
test("the name of the thing that waits is the link, and the association is text", async () => {
  stubQueue(
    queue({
      proposal: {
        items: [
          item({
            association: ABBOTT,
            title: "record_vendor_invoice",
            agent: "Invoice agent",
            target: target("invoices", { email_id: EMAIL_ID }),
          }),
          item({
            association: ABBOTT,
            title: "finalize_lender_questionnaire",
            agent: "Lender questionnaire agent",
            target: target("questionnaire", {
              questionnaire_id: QUESTIONNAIRE_ID,
            }),
          }),
          item({
            association: BAKER,
            title: "make_board_packet",
            agent: "Board report agent",
            target: target("board-reports", {
              association_id: OTHER_ID,
              period: "2025-12",
            }),
          }),
          item({
            association: BAKER,
            title: "close_period",
            agent: "Close agent",
            target: target("close", { association_id: OTHER_ID }),
          }),
          // A proposal no page decides, of an association and of none.
          item({
            association: ABBOTT,
            title: "create_unit",
            agent: "Onboarding agent",
            target: target("audit"),
          }),
          item({
            title: "create_vendor",
            agent: "Onboarding agent",
            target: target("audit"),
          }),
        ],
      },
      invoice_email: {
        items: [
          item({
            title: "<b>Pay now</b> & more",
            reason: "no association is named",
            target: target("invoices", { email_id: OTHER_EMAIL_ID }),
          }),
          item({ target: target("invoices", { email_id: EMAIL_ID }) }),
        ],
      },
      bill_to_approve: {
        items: [
          item({
            association: ABBOTT,
            date: null,
            count: 1,
            total_cents: 125_000,
            target: target("bills", {
              association_id: ASSOCIATION_ID,
              status: "open",
            }),
          }),
        ],
      },
      bill_to_pay: {
        items: [
          item({
            association: BAKER,
            date: null,
            count: 24,
            total_cents: 3_786_486,
            target: target("bills", {
              association_id: OTHER_ID,
              status: "approved",
            }),
          }),
        ],
        count: 24,
      },
      bank_to_reconcile: {
        items: [
          item({
            association: ABBOTT,
            title: "Operating account",
            period: "2025-03",
            reconciliation: "none",
            target: target("bank", {
              association_id: ASSOCIATION_ID,
              period: "2025-03",
              bank_account_id: ACCOUNT_ID,
            }),
          }),
        ],
      },
      month_to_close: {
        items: [
          item({
            association: BAKER,
            period: "2025-05",
            target: target("trial-balance", {
              association_id: OTHER_ID,
              period: "2025-05",
            }),
          }),
        ],
      },
      packet_to_make: {
        items: [
          item({
            association: ABBOTT,
            period: "2025-02",
            target: target("board-packets", {
              association_id: ASSOCIATION_ID,
              period: "2025-02",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Operating account");

  const under = `/associations/${ASSOCIATION_ID}`;
  const underOther = `/associations/${OTHER_ID}`;
  // The name of part 3 of the spec, where it leads, and the association.
  const expected: [string, string | null, string][] = [
    ["Record a bill", `/invoices/${EMAIL_ID}`, "Abbott Townhomes"],
    [
      "Finalize a lender questionnaire",
      `/questionnaires/${QUESTIONNAIRE_ID}`,
      "Abbott Townhomes",
    ],
    [
      "Make a board packet",
      `${underOther}/board-packets/reports?period=2025-12`,
      "Baker Condominiums",
    ],
    ["Close a month", `${underOther}/close`, "Baker Condominiums"],
    ["Add a unit", null, "Abbott Townhomes"],
    ["Add a vendor", null, ""],
    ["<b>Pay now</b> & more", `/invoices/${OTHER_EMAIL_ID}`, ""],
    ["(no subject)", `/invoices/${EMAIL_ID}`, ""],
    ["1 bill to approve", `${under}/bills?status=open`, "Abbott Townhomes"],
    [
      "24 bills to pay",
      `${underOther}/bills?status=approved`,
      "Baker Condominiums",
    ],
    [
      "Operating account",
      `${under}/bank?account=${ACCOUNT_ID}&period=2025-03`,
      "Abbott Townhomes",
    ],
    [
      "May 2025",
      `${underOther}/trial-balance?period=2025-05`,
      "Baker Condominiums",
    ],
    [
      "February 2025",
      `${under}/board-packets?make=2025-02`,
      "Abbott Townhomes",
    ],
  ];
  expect(rowsOf(main)).toEqual(
    expected.map(([name, address, association]) => ({
      first: ["TH", "row-heading work-what", name],
      link: address === null ? null : [address, "row-link", name, true],
      linksElsewhere: 0,
      last: ["TD", association],
      cells: 4,
    })),
  );
  // No link of the page is named by a page or by an association.
  const names = within(main)
    .getAllByRole("link")
    .map((link) => link.textContent);
  expect(names).toEqual([
    "Mine",
    "All",
    ...expected.filter(([, address]) => address !== null).map(([name]) => name),
  ]);
  for (const name of [
    "Invoice inbox",
    "Audit log",
    "Abbott Townhomes",
    "Baker Condominiums",
  ]) {
    expect(within(main).queryByRole("link", { name })).toBeNull();
  }
  expect(main.textContent).not.toContain("Invoice inbox");
  expect(main.textContent).not.toContain("Audit log");
  // No address ends in `null`, and none leads to the audit log.
  for (const link of within(main).getAllByRole("link")) {
    expect(link.getAttribute("href")).not.toMatch(/null|\/audit/);
  }
  // A subject that holds markup is shown as its characters, in its link.
  const subject = within(main).getByRole("link", {
    name: "<b>Pay now</b> & more",
  });
  expect(subject.children).toHaveLength(0);
  expect(main.querySelector("b")).toBeNull();
});

// protects=U4-18: the bills of an association are one line on Work: how many they are, as the link to that association's bills of that state, and the association; and a card says "and N more" from what its rows stand for;
// fails_when=a card of bills holds another number of rows than its lines, a line's link is not its count's words or leads elsewhere than to the association's bills of that state, a line shows a day or another detail than what its bills come to, the card's heading is not the kind's count, a card of bills says "and N more", as when it is worked out from the number of rows, or a card of 24 proposals that shows twenty does not end "and 4 more";
// no_claim=the answer is stubbed: three lines of bills to pay, of 24, 6 and 1, one line to approve, and 24 proposals of which twenty are sent.
test("a card of bills holds one row for each line, and no and N more", async () => {
  const line = (
    association: typeof ABBOTT,
    count: number,
    status: "open" | "approved",
    total_cents: number,
  ) =>
    item({
      association,
      date: null,
      count,
      total_cents,
      target: target("bills", { association_id: association.id, status }),
    });
  const CARTER = {
    id: "01960000-0000-7000-8000-0000000000a3",
    name: "Carter Villas",
  };
  stubQueue(
    queue({
      proposal: {
        count: 24,
        items: Array.from({ length: 20 }, (_, place) =>
          item({
            association: ABBOTT,
            date: `2025-03-${String(place + 1).padStart(2, "0")}`,
            title: "create_unit",
            agent: "Onboarding agent",
            target: target("audit"),
          }),
        ),
      },
      bill_to_approve: { count: 1, items: [line(BAKER, 1, "open", 125_000)] },
      bill_to_pay: {
        count: 31,
        items: [
          line(ABBOTT, 24, "approved", 3_786_486),
          line(BAKER, 6, "approved", 640_000),
          line(CARTER, 1, "approved", 5_005),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("24 bills to pay");

  const [proposals, toApprove, toPay] = cards(main);
  expect(cards(main)).toHaveLength(3);
  // The lines: the count's words as the link, what the bills come to, an
  // empty cell where a day would stand, and the association.
  expect(toApprove).toEqual({
    heading: "Bills to approve 1",
    rows: [
      {
        cells: ["1 bill to approve", "1,250.00", "", "Baker Condominiums"],
        link: `/associations/${OTHER_ID}/bills?status=open`,
      },
    ],
  });
  expect(toPay).toEqual({
    // The kind's count, which is the number of bills.
    heading: "Bills to pay 31",
    rows: [
      {
        cells: ["24 bills to pay", "37,864.86", "", "Abbott Townhomes"],
        link: `/associations/${ASSOCIATION_ID}/bills?status=approved`,
      },
      {
        cells: ["6 bills to pay", "6,400.00", "", "Baker Condominiums"],
        link: `/associations/${OTHER_ID}/bills?status=approved`,
      },
      {
        cells: ["1 bill to pay", "50.05", "", "Carter Villas"],
        link: `/associations/${CARTER.id}/bills?status=approved`,
      },
    ],
  });
  // A line's link is its first cell's, named by its count.
  expect(
    within(main).getByRole("link", { name: "24 bills to pay" }).className,
  ).toBe("row-link");
  // A card of 24 proposals that shows twenty ends "and 4 more"; no card of
  // bills has such a row.
  expect(proposals?.heading).toBe("Proposals to decide 24");
  expect(proposals?.rows).toHaveLength(21);
  expect(proposals?.rows[20]).toEqual({ cells: ["and 4 more"], link: null });
  expect(main.querySelectorAll("tr.more")).toHaveLength(1);
  expect(
    Array.from(main.querySelectorAll("tr.more")).map((row) => row.textContent),
  ).toEqual(["and 4 more"]);
});

// protects=U4-19: a total of Today leads to Work on one kind: with a kind in the address the page draws that kind's card alone, asks what it asks without it, and leads back to the whole of the list it shows a part of;
// fails_when=the kind is sent to the server, another card is drawn beside the kind's, "All work" is missing or leads elsewhere than to the same address without the kind, a link of the scope drops the kind, a kind with no item leaves the page empty, a value that names no kind hides a card or draws the link, or with an association and a kind the page asks with a scope, draws the links of the scope or leads back elsewhere than to /work;
// no_claim=the answers are stubbed; that Today's totals lead here is held by Today's own test and by the browser test.
test("with a kind in the address the page draws that kind's card alone", async () => {
  const { queryClient } = await import("../api/client");
  const fetched = stubQueue(EVERY_KIND);
  const first = renderAt("/work?scope=all&kind=bill_to_pay", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("24 bills to pay");

  // The kind is not sent: the page asks what it asks without it.
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
  expect(cards(main).map((card) => card.heading)).toEqual(["Bills to pay 31"]);
  expect(main.textContent).toBe(
    [
      "Work",
      "MineAll",
      "All work",
      "Bills to pay 31",
      "24 bills to pay",
      "37,864.86",
      "Abbott Townhomes",
      "7 bills to pay",
      "9,123.40",
      "Baker Condominiums",
    ].join(""),
  );
  // "All work": the same address without the kind, under the two links of
  // the scope, which keep the kind.
  const back = within(main).getByRole("link", { name: "All work" });
  expect(back.getAttribute("href")).toBe("/work?scope=all");
  expect(back.parentElement?.className).toBe("page-links");
  expect(back.parentElement?.previousElementSibling?.className).toBe(
    "scope-links",
  );
  expect(main.querySelectorAll("p.page-links")).toHaveLength(1);
  const mine = within(main).getByRole("link", { name: "Mine" });
  const all = within(main).getByRole("link", { name: "All" });
  expect(mine.getAttribute("href")).toBe("/work?scope=mine&kind=bill_to_pay");
  expect(all.getAttribute("href")).toBe("/work?scope=all&kind=bill_to_pay");
  expect(all.getAttribute("aria-current")).toBe("page");

  // All work: every card again, and no such link.
  await userEvent.click(back);
  await within(main).findByText("Operating account");
  expect(cards(main)).toHaveLength(7);
  expect(within(main).queryByRole("link", { name: "All work" })).toBeNull();
  expect(
    within(main).getByRole("link", { name: "Mine" }).getAttribute("href"),
  ).toBe("/work?scope=mine");
  first.unmount();
  queryClient.clear();

  // With no scope in the address the link leads to /work.
  stubQueue(EVERY_KIND);
  const second = renderAt("/work?kind=proposal", <App />);
  const bare = await screen.findByRole("main");
  await within(bare).findByText("Record a bill");
  expect(cards(bare).map((card) => card.heading)).toEqual([
    "Proposals to decide 24",
  ]);
  expect(
    within(bare).getByRole("link", { name: "All work" }).getAttribute("href"),
  ).toBe("/work");
  second.unmount();
  queryClient.clear();

  // A kind with no item says so.
  const none = stubQueue(
    queue({ bill_to_pay: EVERY_KIND.kinds[3] as KindOfWork }),
  );
  const third = renderAt("/work?scope=all&kind=month_to_close", <App />);
  const empty = await screen.findByRole("main");
  expect(await within(empty).findByText("Nothing waits.")).toBeTruthy();
  expect(cards(empty)).toHaveLength(0);
  expect(empty.textContent).toBe(
    ["Work", "MineAll", "All work", "Nothing waits."].join(""),
  );
  expect(none.seen()[2]).toBe("GET /api/work/queue?scope=all");
  third.unmount();
  queryClient.clear();

  // A value that names no kind is ignored: every card, and no link.
  const ignored = stubQueue(EVERY_KIND);
  const fourth = renderAt("/work?scope=all&kind=bills", <App />);
  const whole = await screen.findByRole("main");
  await within(whole).findByText("Operating account");
  expect(cards(whole)).toHaveLength(7);
  expect(within(whole).queryByRole("link", { name: "All work" })).toBeNull();
  expect(
    within(whole).getByRole("link", { name: "Mine" }).getAttribute("href"),
  ).toBe("/work?scope=mine");
  expect(ignored.seen()[2]).toBe("GET /api/work/queue?scope=all");
  fourth.unmount();
  queryClient.clear();

  // With an association and a kind: that kind's card of that association
  // alone, the one link of today to /work, and neither link of the scope.
  const ofOne = stubQueue({ ...EVERY_KIND, association: ABBOTT });
  renderAt(`/work?association_id=${ASSOCIATION_ID}&kind=bill_to_pay`, <App />);
  const one = await screen.findByRole("main");
  await within(one).findByText("24 bills to pay");
  expect(ofOne.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET /api/work/queue?association_id=${ASSOCIATION_ID}`,
  ]);
  expect(cards(one).map((card) => card.heading)).toEqual(["Bills to pay 31"]);
  const links = within(one).getAllByRole("link", { name: "All work" });
  expect(links.map((link) => link.getAttribute("href"))).toEqual(["/work"]);
  expect(one.querySelectorAll("p.page-links")).toHaveLength(1);
  expect(one.querySelector(".scope-links")).toBeNull();
  expect(within(one).queryByRole("link", { name: "Mine" })).toBeNull();
  expect(within(one).queryByRole("link", { name: "All" })).toBeNull();
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

type Thing = components["schemas"]["ThingOut"];
type ThingTarget = components["schemas"]["ThingTargetOut"];

/** A thing as the server sends one: null for what it has not. */
function thing(kind: Thing["kind"], fields: Partial<Thing> = {}): Thing {
  return {
    kind,
    command_name: null,
    name: null,
    home: null,
    invoice_number: null,
    amount_cents: null,
    day: null,
    period: null,
    version: null,
    target: null,
    ...fields,
  };
}

/** A thing's own target, where the thing is shown: null for what it has
 * not. */
function shownAt(
  page: ThingTarget["page"],
  fields: Partial<ThingTarget> = {},
): ThingTarget {
  return {
    page,
    association_id: null,
    period: null,
    bank_account_id: null,
    packet_id: null,
    questionnaire_id: null,
    email_id: null,
    vendor_id: null,
    document_id: null,
    round_id: null,
    photograph_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    reserve_plan_id: null,
    ...fields,
  };
}

// protects=U5-14: on Work a proposal says what it is about: its link holds its command's phrase and, after " · ", the words of its thing, and leads to where the proposal is decided, so that two proposals of one command read apart; a proposal no page decides holds the same words as text;
// fails_when=a proposal's link holds its phrase alone though the item has a thing, the words of the thing are not those `web/src/things.tsx` writes or stand in another order, two proposals to make a packet for two months read alike, the link leads to the thing's own target and not to the item's, a proposal with no thing gains words, a proposal no page decides is a link or loses its thing's words, an invoice's number or an amount can break over two lines, or the page asks another request than it asked;
// no_claim=the answer is stubbed: a proposal of each of the five kinds of thing an agent proposes today, two of them packets, one with no thing and one no page decides. That the server sends these things is held by the server's tests, and no proposal waits in the world the browser files meet.
test("a proposal's link holds its phrase and the words of its thing", async () => {
  const fetched = stubQueue(
    queue({
      proposal: {
        items: [
          item({
            association: ABBOTT,
            date: "2025-03-11",
            title: "record_vendor_invoice",
            agent: "Invoice agent",
            target: target("invoices", { email_id: EMAIL_ID }),
            thing: thing("bill", {
              name: "Gonzalez, King and Dodson",
              invoice_number: "DEMO-0001",
              amount_cents: 125_000,
            }),
          }),
          item({
            association: ABBOTT,
            date: "2025-03-11",
            title: "finalize_lender_questionnaire",
            agent: "Lender questionnaire agent",
            target: target("questionnaire", {
              questionnaire_id: QUESTIONNAIRE_ID,
            }),
            thing: thing("questionnaire", {
              name: "Larkmoor Home Loans",
              home: "0001",
              target: shownAt("questionnaire", {
                questionnaire_id: QUESTIONNAIRE_ID,
              }),
            }),
          }),
          // Two proposals of one command, for two months.
          item({
            association: ABBOTT,
            date: "2025-03-12",
            title: "make_board_packet",
            agent: "Board report agent",
            target: target("board-reports", {
              association_id: ASSOCIATION_ID,
              period: "2025-01",
            }),
            thing: thing("packet", { period: "2025-01" }),
          }),
          item({
            association: BAKER,
            date: "2025-03-12",
            title: "make_board_packet",
            agent: "Board report agent",
            target: target("board-reports", {
              association_id: OTHER_ID,
              period: "2025-12",
            }),
            thing: thing("packet", { period: "2025-12" }),
          }),
          // Two steps of a prepared close: each is decided at the close
          // desk, and its thing's own target is another page.
          item({
            association: BAKER,
            date: "2025-03-13",
            title: "reconcile_bank_account",
            agent: "Close agent",
            target: target("close", { association_id: OTHER_ID }),
            thing: thing("bank_month", {
              name: "Operating account",
              period: "2025-01",
              target: shownAt("bank", {
                association_id: OTHER_ID,
                bank_account_id: ACCOUNT_ID,
                period: "2025-01",
              }),
            }),
          }),
          item({
            association: BAKER,
            date: "2025-03-13",
            title: "close_period",
            agent: "Close agent",
            target: target("close", { association_id: OTHER_ID }),
            thing: thing("month", {
              period: "2025-01",
              target: shownAt("trial-balance", {
                association_id: OTHER_ID,
                period: "2025-01",
              }),
            }),
          }),
          // A proposal whose command names nothing: its phrase alone.
          item({
            association: ABBOTT,
            date: "2025-03-14",
            title: "record_vendor_invoice",
            agent: "Invoice agent",
            target: target("invoices", { email_id: OTHER_EMAIL_ID }),
          }),
          // A proposal no page decides: its phrase and its thing's words,
          // as text.
          item({
            date: "2025-03-15",
            title: "create_vendor",
            agent: "Onboarding agent",
            target: target("audit"),
            thing: thing("named", { name: "Summit Roofing" }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Proposed by Onboarding agent");

  const underOther = `/associations/${OTHER_ID}`;
  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 8",
      rows: [
        {
          cells: [
            "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00",
            "Proposed by Invoice agent",
            "Mar 11, 2025",
            "Abbott Townhomes",
          ],
          link: `/invoices/${EMAIL_ID}`,
        },
        {
          cells: [
            "Finalize a lender questionnaire · Larkmoor Home Loans · Home 0001",
            "Proposed by Lender questionnaire agent",
            "Mar 11, 2025",
            "Abbott Townhomes",
          ],
          link: `/questionnaires/${QUESTIONNAIRE_ID}`,
        },
        {
          cells: [
            "Make a board packet · January 2025",
            "Proposed by Board report agent",
            "Mar 12, 2025",
            "Abbott Townhomes",
          ],
          link: `/associations/${ASSOCIATION_ID}/board-packets/reports?period=2025-01`,
        },
        {
          cells: [
            "Make a board packet · December 2025",
            "Proposed by Board report agent",
            "Mar 12, 2025",
            "Baker Condominiums",
          ],
          link: `${underOther}/board-packets/reports?period=2025-12`,
        },
        {
          cells: [
            "Reconcile a bank account · Operating account · January 2025",
            "Proposed by Close agent",
            "Mar 13, 2025",
            "Baker Condominiums",
          ],
          // Where the proposal is decided, and not where its thing is
          // shown: the thing's own target is not used on this page.
          link: `${underOther}/close`,
        },
        {
          cells: [
            "Close a month · January 2025",
            "Proposed by Close agent",
            "Mar 13, 2025",
            "Baker Condominiums",
          ],
          link: `${underOther}/close`,
        },
        {
          cells: [
            "Record a bill",
            "Proposed by Invoice agent",
            "Mar 14, 2025",
            "Abbott Townhomes",
          ],
          link: `/invoices/${OTHER_EMAIL_ID}`,
        },
        {
          cells: [
            "Add a vendor · Summit Roofing",
            "Proposed by Onboarding agent",
            "Mar 15, 2025",
            "",
          ],
          link: null,
        },
      ],
    },
  ]);

  // Each link is the whole of its row's first cell, of the class of a
  // row's link, and is found by its whole name: the phrase alone finds the
  // one proposal that has no thing.
  for (const [name, address] of [
    [
      "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00",
      `/invoices/${EMAIL_ID}`,
    ],
    ["Record a bill", `/invoices/${OTHER_EMAIL_ID}`],
    [
      "Make a board packet · January 2025",
      `/associations/${ASSOCIATION_ID}/board-packets/reports?period=2025-01`,
    ],
    [
      "Make a board packet · December 2025",
      `${underOther}/board-packets/reports?period=2025-12`,
    ],
  ] as const) {
    const link = within(main).getByRole("link", { name });
    expect(link.getAttribute("href"), name).toBe(address);
    expect(link.className, name).toBe("row-link");
    expect(link.parentElement?.className, name).toBe("row-heading work-what");
  }
  expect(
    within(main).queryByRole("link", { name: "Make a board packet" }),
  ).toBeNull();
  // The proposal no page decides is text: no link holds its words.
  expect(within(main).queryByRole("link", { name: /Add a vendor/ })).toBeNull();
  // A number and an amount each stand in an element that does not break.
  const bill = within(main).getByRole("link", {
    name: "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00",
  });
  expect(
    Array.from(bill.querySelectorAll("span.nowrap")).map(
      (span) => span.textContent,
    ),
  ).toEqual(["DEMO-0001", "1,250.00"]);
  // No name as stored, and no month as stored.
  expect(main.textContent).not.toContain("_");
  expect(main.textContent).not.toMatch(/[0-9]{4}-[0-9]{2}/);

  // The page asks what it asked.
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// protects=U5-14: a line of bills says how much: its second cell, which was empty, holds what the association's bills of that state come to, as the server summed them, in an element that does not break;
// fails_when=a line's second cell is empty or holds another figure than the item's `total_cents`, the total of one line stands on another, a line of one bill of no cents shows an empty cell and not "0.00", the total is no `span.nowrap`, the page adds two totals, the line's link gains the total in its name, or an item that is no line of bills shows a total;
// no_claim=the answer is stubbed: three lines to pay, one of them of a single bill of no cents, and one line to approve; the figures of the world are the browser file's, and the sum itself the server's.
test("a line of bills holds its total in its second cell", async () => {
  const CARTER = {
    id: "01960000-0000-7000-8000-0000000000a3",
    name: "Carter Villas",
  };
  const line = (
    association: typeof ABBOTT,
    count: number,
    status: "open" | "approved",
    total_cents: number,
  ) =>
    item({
      association,
      date: null,
      count,
      total_cents,
      target: target("bills", { association_id: association.id, status }),
    });
  const fetched = stubQueue(
    queue({
      bill_to_approve: {
        count: 1,
        items: [line(ABBOTT, 1, "open", 125_000)],
      },
      bill_to_pay: {
        count: 32,
        items: [
          line(ABBOTT, 24, "approved", 3_786_486),
          line(BAKER, 7, "approved", 912_340),
          // One bill of no cents: still a bill, and its line says "0.00".
          line(CARTER, 1, "approved", 0),
        ],
      },
      month_to_close: {
        items: [
          item({
            association: BAKER,
            date: "2025-05-01",
            period: "2025-05",
            target: target("trial-balance", {
              association_id: OTHER_ID,
              period: "2025-05",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("24 bills to pay");

  const [toApprove, toPay, months] = cards(main);
  expect(cards(main)).toHaveLength(3);
  expect(toApprove?.rows.map((row) => row.cells)).toEqual([
    ["1 bill to approve", "1,250.00", "", "Abbott Townhomes"],
  ]);
  expect(toPay?.heading).toBe("Bills to pay 32");
  expect(toPay?.rows.map((row) => row.cells)).toEqual([
    ["24 bills to pay", "37,864.86", "", "Abbott Townhomes"],
    ["7 bills to pay", "9,123.40", "", "Baker Condominiums"],
    ["1 bill to pay", "0.00", "", "Carter Villas"],
  ]);
  // Each total is the whole of its row's second cell, in an element that
  // does not break; the line's link is named by its count alone.
  const totals = Array.from(
    main.querySelectorAll("tbody tr td:nth-child(2) > span.nowrap"),
  );
  expect(totals.map((total) => total.textContent)).toEqual([
    "1,250.00",
    "37,864.86",
    "9,123.40",
    "0.00",
  ]);
  for (const total of totals) {
    expect(total.parentElement?.childNodes).toHaveLength(1);
  }
  expect(
    within(main)
      .getByRole("link", { name: "24 bills to pay" })
      .getAttribute("href"),
  ).toBe(`/associations/${ASSOCIATION_ID}/bills?status=approved`);
  // A row that is no line of bills holds no total: its second cell is its
  // detail, as it was.
  expect(months?.rows.map((row) => row.cells)).toEqual([
    [
      "May 2025",
      "Every bank account is reconciled",
      "May 1, 2025",
      "Baker Condominiums",
    ],
  ]);
  expect(main.querySelectorAll("span.nowrap")).toHaveLength(4);
  // The card's heading holds the count, and no total over the lines.
  expect(main.textContent).not.toContain("46,988.26");

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-35) ----------------

/** What the day's cell of each row of a card holds: each element of the
 * cell with its class and its text, in order, and the cell's text where
 * it holds no element at all. */
function dayCells(card: Element | undefined) {
  return Array.from(card?.querySelectorAll("tbody tr") ?? []).map((row) => {
    const cell = row.children[2];
    return {
      parts: Array.from(cell?.children ?? []).map((part) => [
        part.className,
        part.textContent,
      ]),
      text: cell?.textContent,
    };
  });
}

// protects=W1-35: on Work a line of bills says the day its first bill is due, "First due" and the day in words, in the cell of the day, with the amber pill under it where the reader's own day is after that day; the first, the second and the fourth cell of the row are as they were, and the rows stand in the order the server sent;
// fails_when=a line with a `due` shows no day or another one, writes the day as stored, carries the pill on the day itself or after it or lacks it the day after, the pill's class is written by the page and is not the table's, a count of days or a bill's terms stand in the row, the row gains a cell, its link, its total or its association change, the page sorts the lines again, or a line with no `due` is drawn otherwise than before;
// no_claim=the answer is stubbed and the day is fixed at 2026-12-15: that the server sends the earliest of a line's due days, and puts the lines by them, is the server's test, `server/work/tests/test_due_first.py`. What two zones do to the mark is `web/src/dueDay.test.tsx`'s.
test("a line of bills says when its first bill is due, and is marked once that day is past", async () => {
  const CARTER = {
    id: "01960000-0000-7000-8000-0000000000a3",
    name: "Carter Villas",
  };
  const DOVER = {
    id: "01960000-0000-7000-8000-0000000000a4",
    name: "Dover Lofts",
  };
  const bills = (
    association: typeof ABBOTT,
    status: "open" | "approved",
    count: number,
    total_cents: number,
    due: string | null,
  ) =>
    item({
      association,
      date: null,
      count,
      total_cents,
      due,
      target: target("bills", { association_id: association.id, status }),
    });
  const fetched = stubQueue(
    queue({
      bill_to_approve: {
        items: [bills(ABBOTT, "open", 1, 125_000, "2025-04-09")],
      },
      bill_to_pay: {
        count: 34,
        // In the server's order, which here is not the order of the
        // names: the line due first stands first, and a line with no day
        // last.
        items: [
          bills(CARTER, "approved", 2, 30_000, "2026-12-14"),
          bills(BAKER, "approved", 7, 912_340, "2026-12-15"),
          bills(ABBOTT, "approved", 24, 3_786_486, "2026-12-16"),
          bills(DOVER, "approved", 1, 5_000, null),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("24 bills to pay");

  // Every row has its four cells, in the answer's order: the count, which
  // is the link, what the bills come to, the day's cell and the
  // association.
  const [toApprove, toPay] = cards(main);
  expect(cards(main)).toHaveLength(2);
  expect(toApprove?.rows).toEqual([
    {
      cells: [
        "1 bill to approve",
        "1,250.00",
        "First due Apr 9, 2025Overdue",
        "Abbott Townhomes",
      ],
      link: `/associations/${ASSOCIATION_ID}/bills?status=open`,
    },
  ]);
  expect(toPay?.heading).toBe("Bills to pay 34");
  expect(toPay?.rows).toEqual([
    {
      cells: [
        "2 bills to pay",
        "300.00",
        "First due Dec 14, 2026Overdue",
        "Carter Villas",
      ],
      link: `/associations/${CARTER.id}/bills?status=approved`,
    },
    {
      cells: [
        "7 bills to pay",
        "9,123.40",
        "First due Dec 15, 2026",
        "Baker Condominiums",
      ],
      link: `/associations/${OTHER_ID}/bills?status=approved`,
    },
    {
      cells: [
        "24 bills to pay",
        "37,864.86",
        "First due Dec 16, 2026",
        "Abbott Townhomes",
      ],
      link: `/associations/${ASSOCIATION_ID}/bills?status=approved`,
    },
    // A line with no day is drawn as it was: its third cell is empty.
    {
      cells: ["1 bill to pay", "50.00", "", "Dover Lofts"],
      link: `/associations/${DOVER.id}/bills?status=approved`,
    },
  ]);

  // The day's cell, part by part: the words and the day on one line of
  // its own, and under it the pill, where the fixed day is after the day.
  // A line due on the day, and one due after it, carry none.
  const tables = Array.from(main.querySelectorAll(".table-card"));
  const overdue = pillClass(DUE.overdue);
  expect(overdue).toBe("pill amber");
  expect(dayCells(tables[0])).toEqual([
    {
      parts: [
        ["day-line", "First due Apr 9, 2025"],
        [overdue, "Overdue"],
      ],
      text: "First due Apr 9, 2025Overdue",
    },
  ]);
  expect(dayCells(tables[1])).toEqual([
    {
      parts: [
        ["day-line", "First due Dec 14, 2026"],
        [overdue, "Overdue"],
      ],
      text: "First due Dec 14, 2026Overdue",
    },
    {
      parts: [["day-line", "First due Dec 15, 2026"]],
      text: "First due Dec 15, 2026",
    },
    {
      parts: [["day-line", "First due Dec 16, 2026"]],
      text: "First due Dec 16, 2026",
    },
    { parts: [], text: "" },
  ]);
  // The words and the day each stay whole, with a space between them.
  const line = tables[1]?.querySelector("tbody tr td:nth-child(3) .day-line");
  expect(
    Array.from(line?.children ?? []).map((part) => [
      part.className,
      part.textContent,
    ]),
  ).toEqual([
    ["nowrap", "First due"],
    ["nowrap", "Dec 14, 2026"],
  ]);
  // A pill is an element that holds the state and nothing else, and the
  // page holds two: the two lines whose first bill is overdue.
  const pills = Array.from(main.querySelectorAll(".pill"));
  expect(pills.map((pill) => [pill.tagName, pill.textContent])).toEqual([
    ["SPAN", "Overdue"],
    ["SPAN", "Overdue"],
  ]);
  for (const pill of pills) {
    expect(pill.children).toHaveLength(0);
    expect(pill.closest("td")).toBe(pill.parentElement);
  }
  // No day is left as stored, no count of days stands in a row, and the
  // line does not say whether its day is stored or the default.
  expect(main.textContent).not.toMatch(/\d{4}-\d{2}-\d{2}/);
  expect(main.textContent).not.toMatch(/\bdays?\b/i);
  expect(main.textContent).not.toMatch(/Net \d|default|receipt/);
  expect(main.querySelector(".terms")).toBeNull();
  // The link is named by the line's count alone.
  expect(
    within(main)
      .getByRole("link", { name: "2 bills to pay" })
      .getAttribute("href"),
  ).toBe(`/associations/${CARTER.id}/bills?status=approved`);

  // The page asks what it asked, and hands no day in.
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// protects=M2-3, "Work, the count and the log", and criterion 13: a request to change a home that waits is a row of its own card, named by its home as the link, with the day it was sent, "Decide by" and its day with the amber "Overdue" where the reader's own day is after it, and its association, in the server's order; one with no day says nothing of it;
// fails_when=the row is named otherwise or leads elsewhere, the day reads "Return by" or "First due", a request due today is marked, or the page orders the rows itself;
// no_claim=the answer is stubbed: what waits and its order are the server's tests.
test("an architectural request is named by its home, with its day to decide by", async () => {
  const request = (title: string, due: string | null) =>
    item({
      association: ABBOTT,
      date: "2026-12-05",
      title,
      due,
      target: target("architectural_request", {
        architectural_request_id: REQUEST_ID,
      }),
    });
  stubQueue(
    queue({
      architectural_request: {
        items: [
          request("0107", "2026-12-14"),
          request("0101", "2026-12-15"),
          request("0104", null),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Home 0107");
  const link = `/architectural-requests/${REQUEST_ID}`;
  expect(cards(main)).toEqual([
    {
      heading: "Architectural requests to decide 3",
      rows: [
        [
          "Home 0107",
          "",
          "Dec 5, 2026Decide by Dec 14, 2026Overdue",
          "Abbott Townhomes",
        ],
        [
          "Home 0101",
          "",
          "Dec 5, 2026Decide by Dec 15, 2026",
          "Abbott Townhomes",
        ],
        ["Home 0104", "", "Dec 5, 2026", "Abbott Townhomes"],
      ].map((cells) => ({ cells, link })),
    },
  ]);
  expect(main.querySelector(".pill")?.className).toBe(pillClass(DUE.overdue));
});

// protects=W1-35: on Work the proposal of a questionnaire's draft says, under the day it was proposed, the day the lender asks for the answers by, "Return by" and the day in words, with the amber pill under it where the reader's own day is after that day; its link holds its phrase and the words of its thing as before, and a proposal with no `due` is drawn as it was;
// fails_when=a proposal with a `due` loses the day it was proposed or shows it after the return-by day, writes "First due" for it, writes the day as stored, carries the pill on the day itself or lacks it the day after, the link gains the day or the contact or leads elsewhere, the page puts the proposals in another order than the answer's, or a proposal with no `due` gains a line or a pill;
// no_claim=the answer is stubbed and the day is fixed at 2026-12-15: that the server sends a `due` only for the proposal of a questionnaire that is not finished, and puts those first, is the server's test, `server/work/tests/test_due_first.py`.
test("a proposal of a questionnaire's draft says when its answers are to go back", async () => {
  const OTHER_QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e2";
  const THIRD_QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e3";
  const draft = (
    id: string,
    date: string,
    due: string | null,
    lender: string,
  ) =>
    item({
      association: ABBOTT,
      date,
      title: "finalize_lender_questionnaire",
      agent: "Lender questionnaire agent",
      due,
      target: target("questionnaire", { questionnaire_id: id }),
      thing: thing("questionnaire", {
        name: lender,
        home: "0001",
        target: shownAt("questionnaire", { questionnaire_id: id }),
      }),
    });
  const fetched = stubQueue(
    queue({
      proposal: {
        // In the server's order: those with a day first, the earliest
        // first, though it was proposed last; then those with none.
        items: [
          draft(
            QUESTIONNAIRE_ID,
            "2026-12-09",
            "2026-12-14",
            "Tessway Mortgage",
          ),
          draft(
            OTHER_QUESTIONNAIRE_ID,
            "2026-12-02",
            "2026-12-15",
            "Larkmoor Home Loans",
          ),
          draft(
            THIRD_QUESTIONNAIRE_ID,
            "2026-12-03",
            null,
            "Quillhaven Lending",
          ),
          item({
            association: BAKER,
            date: "2026-12-01",
            title: "record_vendor_invoice",
            agent: "Invoice agent",
            target: target("invoices", { email_id: EMAIL_ID }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Proposed by Invoice agent");

  // Four cells to a row, in the answer's order. The first is the link,
  // with the phrase and the thing, and names neither the day nor a
  // contact; the second and the fourth are as they were.
  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 4",
      rows: [
        {
          cells: [
            "Finalize a lender questionnaire · Tessway Mortgage · Home 0001",
            "Proposed by Lender questionnaire agent",
            "Dec 9, 2026Return by Dec 14, 2026Overdue",
            "Abbott Townhomes",
          ],
          link: `/questionnaires/${QUESTIONNAIRE_ID}`,
        },
        {
          cells: [
            "Finalize a lender questionnaire · Larkmoor Home Loans · Home 0001",
            "Proposed by Lender questionnaire agent",
            "Dec 2, 2026Return by Dec 15, 2026",
            "Abbott Townhomes",
          ],
          link: `/questionnaires/${OTHER_QUESTIONNAIRE_ID}`,
        },
        {
          // No `due`: the day it was proposed, as before.
          cells: [
            "Finalize a lender questionnaire · Quillhaven Lending · Home 0001",
            "Proposed by Lender questionnaire agent",
            "Dec 3, 2026",
            "Abbott Townhomes",
          ],
          link: `/questionnaires/${THIRD_QUESTIONNAIRE_ID}`,
        },
        {
          cells: [
            "Record a bill",
            "Proposed by Invoice agent",
            "Dec 1, 2026",
            "Baker Condominiums",
          ],
          link: `/invoices/${EMAIL_ID}`,
        },
      ],
    },
  ]);

  // The day's cell, part by part: the day it was proposed, under it
  // "Return by" and the day, and under that the pill, where the fixed day
  // is after the day. A proposal to return on the day carries none.
  const overdue = pillClass(DUE.overdue);
  expect(dayCells(main.querySelector(".table-card") ?? undefined)).toEqual([
    {
      parts: [
        ["day-line", "Dec 9, 2026"],
        ["day-line", "Return by Dec 14, 2026"],
        [overdue, "Overdue"],
      ],
      text: "Dec 9, 2026Return by Dec 14, 2026Overdue",
    },
    {
      parts: [
        ["day-line", "Dec 2, 2026"],
        ["day-line", "Return by Dec 15, 2026"],
      ],
      text: "Dec 2, 2026Return by Dec 15, 2026",
    },
    // A proposal with no `due` holds its day as text, in no element.
    { parts: [], text: "Dec 3, 2026" },
    { parts: [], text: "Dec 1, 2026" },
  ]);
  expect(main.textContent).not.toContain("First due");
  // One pill, in the day's cell of the first row, and none in a link.
  const pills = Array.from(main.querySelectorAll(".pill"));
  expect(pills.map((pill) => pill.textContent)).toEqual(["Overdue"]);
  expect(pills[0]?.closest("a")).toBeNull();
  expect(pills[0]?.closest("td")).toBe(
    main.querySelector("tbody tr:first-child td:nth-child(3)"),
  );
  // The link holds the phrase and the thing, and nothing of the day.
  const link = within(main).getByRole("link", {
    name: "Finalize a lender questionnaire · Tessway Mortgage · Home 0001",
  });
  expect(link.getAttribute("href")).toBe(`/questionnaires/${QUESTIONNAIRE_ID}`);
  expect(link.textContent).not.toMatch(/Dec|Return|Overdue/);
  // No day is left as stored, and no count of days stands in a row.
  expect(main.textContent).not.toMatch(/\d{4}-\d{2}-\d{2}/);
  expect(main.textContent).not.toMatch(/\bdays?\b/i);

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// --- Inspections by hand (docs/specs/m4-7-1-inspections.md) ----------------

// protects=the violations of an association that wait for a notice are one line on Work, as the bills of a state are: headed "Violations that need a notice" with the kind's count, named by its own count with its noun, in the singular for one, with no total and no day, its association beside it as text, and its name the link to the violations of that association under the filter of those that need a notice;
// fails_when=the kind has no card or another heading, the card stands before a kind of the seven, a line is named otherwise than by its count, one violation reads with the plural, a line shows a total, a day, "First due" or a mark, the association is a link, the link leads to another page, another association or another filter, the heading's count is the number of lines and not of violations, or `addressOf` gives the page another address;
// no_claim=the answer is stubbed with two lines; that the server counts the line by the one rule of a violation's status is `server/work/tests/`'s, and that the address opens the violations under that filter is the part of the page that draws them.
test("the violations that need a notice are one line for each association, with its count and no total and no day", async () => {
  const under = `/associations/${ASSOCIATION_ID}`;
  // The address alone.
  expect(
    addressOf(
      target("inspections", {
        association_id: ASSOCIATION_ID,
        status: "to_notice",
      }),
    ),
  ).toBe(`${under}/inspections/violations?status=to_notice`);
  // A target that names no filter leads to the violations as they open.
  expect(addressOf(target("inspections", { association_id: OTHER_ID }))).toBe(
    `/associations/${OTHER_ID}/inspections/violations`,
  );

  const fetched = stubQueue(
    queue({
      packet_to_make: {
        items: [
          item({
            association: ABBOTT,
            date: "2025-02-01",
            period: "2025-02",
            target: target("board-packets", {
              association_id: ASSOCIATION_ID,
              period: "2025-02",
            }),
          }),
        ],
      },
      violation_to_notice: {
        // The kind's count is the number of violations: the sum of its
        // lines.
        count: 4,
        items: [
          item({
            association: ABBOTT,
            date: null,
            count: 3,
            target: target("inspections", {
              association_id: ASSOCIATION_ID,
              status: "to_notice",
            }),
          }),
          item({
            association: BAKER,
            date: null,
            count: 1,
            target: target("inspections", {
              association_id: OTHER_ID,
              status: "to_notice",
            }),
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(
    await within(main).findByText("3 violations need a notice"),
  ).toBeTruthy();

  // The kind is the last card, after the seven.
  expect(cards(main)).toEqual([
    {
      heading: "Packets to make 1",
      rows: [
        {
          cells: [
            "February 2025",
            "Closed, with no packet",
            "Feb 1, 2025",
            "Abbott Townhomes",
          ],
          link: `${under}/board-packets?make=2025-02`,
        },
      ],
    },
    {
      // The kind's count, and one row for each line: no "and N more".
      heading: "Violations that need a notice 4",
      rows: [
        {
          cells: ["3 violations need a notice", "", "", "Abbott Townhomes"],
          link: `${under}/inspections/violations?status=to_notice`,
        },
        {
          cells: ["1 violation needs a notice", "", "", "Baker Condominiums"],
          link: `/associations/${OTHER_ID}/inspections/violations?status=to_notice`,
        },
      ],
    },
  ]);
  // The name is the link, and the association is text.
  const card = main.querySelectorAll(".table-card")[1] as HTMLElement;
  const links = within(card).getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual([
    "3 violations need a notice",
    "1 violation needs a notice",
  ]);
  // Nothing of a day, a total or a mark stands in a line.
  expect(card.querySelector(".day-line, .pill, .nowrap")).toBeNull();
  expect(card.textContent).not.toMatch(/First due|Return by|Overdue/);

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// --- The reading of the photographs (docs/specs/m4-7-2-photograph-reading.md)

const ROUND_FEBRUARY = "01960000-0000-7000-8000-0000000000f1";
const ROUND_MARCH = "01960000-0000-7000-8000-0000000000f2";
const PHOTOGRAPH_ID = "01960000-0000-7000-8000-000000000243";
const VIOLATION_ID = "01960000-0000-7000-8000-000000000c01";

// protects=M4-7-2, "Reading and the pages": `addressOf` gives, for the page `inspections`: with a photograph, the round with that photograph open, where a proposed finding is decided; with a violation, that violation open beside the list, where a proposed closing is; with a round alone, the round under the filter the status names; and with none of the three, the violations under their filter, as before;
// fails_when=a target that names a photograph leads to the round without it, to the violations or to the round under a filter that could hide the photograph, one that names a violation leads to the list, one that names a round alone leads to the rounds, to the round with no filter though the status names one, or writes a status that is no choice of a round's filter into the round's address, or one that names none of the three leads anywhere but the violations under the status it names;
// no_claim=the function alone, on targets written by the test; that the server sends a proposed finding's photograph in its round, a proposed closing's violation and a line's round with the status `needs_person` is `server/work/tests/`'s, and that each address opens what it names is the views' own tests'.
test("a target of the inspections leads to its photograph in its round, to its violation, to its round under the filter, or to the violations", () => {
  const under = `/associations/${ASSOCIATION_ID}/inspections`;
  const named = { association_id: ASSOCIATION_ID };

  // A photograph: open in its round, under no choice of the filter, so
  // that the round opens on what is not finished, which holds it.
  expect(
    addressOf(
      target("inspections", {
        ...named,
        round_id: ROUND_MARCH,
        photograph_id: PHOTOGRAPH_ID,
      }),
    ),
  ).toBe(`${under}/rounds/${ROUND_MARCH}?photograph=${PHOTOGRAPH_ID}`);
  expect(
    addressOf(
      target("inspections", {
        ...named,
        round_id: ROUND_MARCH,
        photograph_id: PHOTOGRAPH_ID,
        status: "needs_person",
      }),
    ),
  ).toBe(`${under}/rounds/${ROUND_MARCH}?photograph=${PHOTOGRAPH_ID}`);

  // A violation: open beside the list.
  expect(
    addressOf(target("inspections", { ...named, violation_id: VIOLATION_ID })),
  ).toBe(`${under}/violations/${VIOLATION_ID}`);

  // A round alone: under the filter the status names, and under none
  // where it names none or one that is no choice of a round's filter.
  expect(
    addressOf(
      target("inspections", {
        ...named,
        round_id: ROUND_MARCH,
        status: "needs_person",
      }),
    ),
  ).toBe(`${under}/rounds/${ROUND_MARCH}?state=needs_person`);
  expect(
    addressOf(target("inspections", { ...named, round_id: ROUND_FEBRUARY })),
  ).toBe(`${under}/rounds/${ROUND_FEBRUARY}`);
  expect(
    addressOf(
      target("inspections", {
        ...named,
        round_id: ROUND_FEBRUARY,
        status: "to_notice",
      }),
    ),
  ).toBe(`${under}/rounds/${ROUND_FEBRUARY}`);

  // None of the three: the violations, under their filter.
  expect(
    addressOf(target("inspections", { ...named, status: "to_notice" })),
  ).toBe(`${under}/violations?status=to_notice`);
  expect(addressOf(target("inspections", named))).toBe(`${under}/violations`);
});

// protects=M4-7-2 criterion 22, its second half, and "Reading and the pages": the photographs of one round that need a person are one line on Work, the ninth kind and the last card, headed "Photographs that need a person" with the kind's count, which is of photographs and not of lines; a line is named by its count with its noun, in the singular for one, and after a comma by "round of" and the day its round was walked, in words, so that two rounds of one association read apart; the day stands in no other cell of the row; and the line's name is the link to its round under the filter of the photographs that need a person;
// fails_when=the kind has no card, another heading or stands before the violations' card, the heading's count is the number of lines, a line is named without its round's day, with the day as stored, without the comma or with other words than "round of", one photograph reads with the plural, the day is written in the day's cell as well, a line shows a total, "First due" or a mark, the association is a link, or the link leads to the round with no filter, under another filter, to another round or to the violations;
// no_claim=the answer is stubbed with three lines, two of one association; that the server sends every line, by its association and then by its round's day, the earliest first, and counts photographs, is `server/work/tests/`'s.
test("the photographs that need a person are one line for each round, named by its count and its round's day, which leads to the round under that filter", async () => {
  const under = `/associations/${ASSOCIATION_ID}/inspections`;
  const line = (
    association: typeof ABBOTT,
    round: string,
    walkedOn: string,
    count: number,
  ) =>
    item({
      association,
      date: walkedOn,
      count,
      target: target("inspections", {
        association_id: association.id,
        round_id: round,
        status: "needs_person",
      }),
    });
  const fetched = stubQueue(
    queue({
      violation_to_notice: {
        count: 2,
        items: [
          item({
            association: ABBOTT,
            date: null,
            count: 2,
            target: target("inspections", {
              association_id: ASSOCIATION_ID,
              status: "to_notice",
            }),
          }),
        ],
      },
      photograph_to_look_at: {
        // The kind's count is the number of photographs: the sum of its
        // lines.
        count: 5,
        items: [
          line(ABBOTT, ROUND_FEBRUARY, "2025-02-12", 1),
          line(ABBOTT, ROUND_MARCH, "2025-03-10", 3),
          line(BAKER, ROUND_MARCH, "2025-03-10", 1),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(
    await within(main).findByText(
      "3 photographs need a person, round of Mar 10, 2025",
    ),
  ).toBeTruthy();

  // The kind is the last card, after the violations'.
  expect(cards(main)).toEqual([
    {
      heading: "Violations that need a notice 2",
      rows: [
        {
          cells: ["2 violations need a notice", "", "", "Abbott Townhomes"],
          link: `${under}/violations?status=to_notice`,
        },
      ],
    },
    {
      // The kind's count, and one row for each line: no "and N more".
      heading: "Photographs that need a person 5",
      rows: [
        {
          cells: [
            "1 photograph needs a person, round of Feb 12, 2025",
            "",
            "",
            "Abbott Townhomes",
          ],
          link: `${under}/rounds/${ROUND_FEBRUARY}?state=needs_person`,
        },
        {
          cells: [
            "3 photographs need a person, round of Mar 10, 2025",
            "",
            "",
            "Abbott Townhomes",
          ],
          link: `${under}/rounds/${ROUND_MARCH}?state=needs_person`,
        },
        {
          cells: [
            "1 photograph needs a person, round of Mar 10, 2025",
            "",
            "",
            "Baker Condominiums",
          ],
          link: `/associations/${OTHER_ID}/inspections/rounds/${ROUND_MARCH}?state=needs_person`,
        },
      ],
    },
  ]);
  // The name is the link, and the association is text.
  const card = main.querySelectorAll(".table-card")[1] as HTMLElement;
  expect(
    within(card)
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual([
    "1 photograph needs a person, round of Feb 12, 2025",
    "3 photographs need a person, round of Mar 10, 2025",
    "1 photograph needs a person, round of Mar 10, 2025",
  ]);
  // The day stands in the name and in no other cell; nothing of a total,
  // of what is due or of a mark stands in a line, and no day as stored.
  for (const row of Array.from(card.querySelectorAll("tbody tr"))) {
    expect(row.children[2]?.textContent).toBe("");
    expect(row.children[1]?.textContent).toBe("");
  }
  expect(card.querySelector(".day-line, .pill, .nowrap")).toBeNull();
  expect(card.textContent).not.toMatch(/First due|Return by|Overdue/);
  expect(card.textContent).not.toMatch(/\d{4}-\d{2}-\d{2}/);

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/queue?scope=all",
  ]);
});

// protects=M4-7-2 criterion 22, its first half: on Work a proposed finding leads to its photograph open in its round and a proposed closing to its violation, each by the item's own link, which holds the command's phrase and the words of its thing; and the item's address is the one its thing's own target has, so that Work and the Audit log lead to one place;
// fails_when=a proposal of `record_inspection_finding` is no link, leads to the round without its photograph, to the violations or to the Audit log, a proposal of `close_violation` leads to the list and not to its violation, a link lacks the phrase or the thing's words, or the item's address differs from the address of its thing;
// no_claim=the answer is stubbed with one proposal of each command; that the server gives such an item the page `inspections` and its thing's ids, whoever proposed it, is `server/work/tests/`'s, by `page_of`.
test("a proposed finding leads to its photograph open in its round, and a proposed closing to its violation", async () => {
  const { thingAddress } = await import("../things");
  const under = `/associations/${ASSOCIATION_ID}/inspections`;
  const ofThePhotograph = {
    association_id: ASSOCIATION_ID,
    round_id: ROUND_MARCH,
    photograph_id: PHOTOGRAPH_ID,
  };
  const ofTheViolation = {
    association_id: ASSOCIATION_ID,
    violation_id: VIOLATION_ID,
  };
  const proposedFinding = thing("inspection_photograph", {
    home: "0043",
    day: "2025-03-10",
    rule_kind: "vehicles",
    target: shownAt("inspections", ofThePhotograph),
  });
  const proposedClosing = thing("violation", {
    home: "0042",
    rule_kind: "lawn",
    target: shownAt("inspections", ofTheViolation),
  });
  stubQueue(
    queue({
      proposal: {
        items: [
          item({
            association: ABBOTT,
            date: "2026-12-02",
            title: "record_inspection_finding",
            agent: "Inspection agent",
            target: target("inspections", ofThePhotograph),
            thing: proposedFinding,
          }),
          item({
            association: ABBOTT,
            date: "2026-12-03",
            title: "close_violation",
            agent: "Inspection agent",
            target: target("inspections", ofTheViolation),
            thing: proposedClosing,
          }),
        ],
      },
    }),
  );
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  const finding = await within(main).findByRole("link", {
    name: "Record a finding · Vehicles · Home 0043 · Mar 10, 2025",
  });
  expect(finding.getAttribute("href")).toBe(
    `${under}/rounds/${ROUND_MARCH}?photograph=${PHOTOGRAPH_ID}`,
  );
  const closing = within(main).getByRole("link", {
    name: "Close a violation · Lawn · Home 0042",
  });
  expect(closing.getAttribute("href")).toBe(
    `${under}/violations/${VIOLATION_ID}`,
  );
  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 2",
      rows: [
        {
          cells: [
            "Record a finding · Vehicles · Home 0043 · Mar 10, 2025",
            "Proposed by Inspection agent",
            "Dec 2, 2026",
            "Abbott Townhomes",
          ],
          link: `${under}/rounds/${ROUND_MARCH}?photograph=${PHOTOGRAPH_ID}`,
        },
        {
          cells: [
            "Close a violation · Lawn · Home 0042",
            "Proposed by Inspection agent",
            "Dec 3, 2026",
            "Abbott Townhomes",
          ],
          link: `${under}/violations/${VIOLATION_ID}`,
        },
      ],
    },
  ]);

  // The item's address is its thing's own.
  expect(addressOf(target("inspections", ofThePhotograph))).toBe(
    thingAddress(shownAt("inspections", ofThePhotograph)),
  );
  expect(addressOf(target("inspections", ofTheViolation))).toBe(
    thingAddress(shownAt("inspections", ofTheViolation)),
  );
});
