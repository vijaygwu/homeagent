// What waits for a person (docs/specs/m2-2-work-in-view.md, W-10, W-11):
// what the page shows of the answer of GET /api/work/queue, in the words
// the spec gives, and its place in the shell.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { addressOf } from "./Work";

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

// The seven kinds, in the order the server gives them.
const KINDS: Kind[] = [
  "proposal",
  "invoice_email",
  "bill_to_approve",
  "bill_to_pay",
  "bank_to_reconcile",
  "month_to_close",
  "packet_to_make",
];

function target(page: Target["page"], fields: Partial<Target> = {}): Target {
  return {
    page,
    association_id: null,
    period: null,
    bank_account_id: null,
    status: null,
    questionnaire_id: null,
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
    invoice_number: null,
    amount_cents: null,
    period: null,
    reconciliation: null,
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
// with an association or a subject, and one without.
const EVERY_KIND = queue({
  proposal: {
    items: [
      item({
        association: ABBOTT,
        date: "2025-03-11",
        title: "record_vendor_invoice",
        agent: "Invoice agent",
        target: target("invoices"),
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
        target: target("invoices"),
      }),
      item({ date: "2025-03-02", target: target("invoices") }),
    ],
  },
  bill_to_approve: {
    items: [
      item({
        association: ABBOTT,
        date: "2025-03-03",
        title: "Greenway Lawn Care",
        invoice_number: "DEMO-0001",
        amount_cents: 125000,
        target: target("bills", {
          association_id: ASSOCIATION_ID,
          status: "open",
        }),
      }),
    ],
  },
  bill_to_pay: {
    // More than the card shows.
    count: 24,
    items: [
      item({
        association: BAKER,
        date: "2025-02-03",
        title: "Hart Plumbing",
        invoice_number: "INV-7",
        amount_cents: 148200,
        target: target("bills", {
          association_id: OTHER_ID,
          status: "approved",
        }),
      }),
      item({
        association: ABBOTT,
        date: "2025-02-04",
        title: "Hart Plumbing",
        invoice_number: "INV-8",
        amount_cents: 5,
        target: target("bills", {
          association_id: ASSOCIATION_ID,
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
        target: target("board-packets", { association_id: ASSOCIATION_ID }),
      }),
    ],
  },
});

// protects=W-10: a person reads their work by kind: a card for each kind that has items, headed by the kind's name and its count, and under it each item as what it is, its detail, its date and a link to where it is worked, with how many more there are when a kind has more than it shows;
// fails_when=a kind's card is missing, out of order or named otherwise, a count is the number of rows shown, a row's words are not the spec's for its kind, an email with no subject or no coding is shown empty, a link is named or leads otherwise than its target says, or "and N more" is missing or miscounted;
// no_claim=the answer is stubbed; the pages the links lead to are not opened here.
test("each kind that has items is a card, and each item a row of four", async () => {
  const fetched = stubQueue(EVERY_KIND);
  renderAt("/work?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Greenway Lawn Care")).toBeTruthy();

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
  expect(cards(main)).toEqual([
    {
      heading: "Proposals to decide 2",
      rows: [
        {
          cells: [
            "Record a bill",
            "Proposed by Invoice agent",
            "Mar 11, 2025",
            "Abbott Townhomes",
          ],
          link: "/invoices",
        },
        {
          cells: [
            "Add a vendor",
            "Proposed by Onboarding agent",
            "Mar 12, 2025",
            "Audit log",
          ],
          link: "/audit",
        },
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
            "Invoice inbox",
          ],
          link: "/invoices",
        },
        {
          cells: [
            "(no subject)",
            "Not coded yet",
            "Mar 2, 2025",
            "Invoice inbox",
          ],
          link: "/invoices",
        },
      ],
    },
    {
      heading: "Bills to approve 1",
      rows: [
        {
          cells: [
            "Greenway Lawn Care",
            "DEMO-0001 · 1,250.00",
            "Mar 3, 2025",
            "Abbott Townhomes",
          ],
          link: `${under}/bills?status=open`,
        },
      ],
    },
    {
      heading: "Bills to pay 24",
      rows: [
        {
          cells: [
            "Hart Plumbing",
            "INV-7 · 1,482.00",
            "Feb 3, 2025",
            "Baker Condominiums",
          ],
          link: `${underOther}/bills?status=approved`,
        },
        {
          cells: [
            "Hart Plumbing",
            "INV-8 · 0.05",
            "Feb 4, 2025",
            "Abbott Townhomes",
          ],
          link: `${under}/bills?status=approved`,
        },
        { cells: ["and 22 more"], link: null },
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
          link: `${under}/board-packets`,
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
            item({
              association: ABBOTT,
              title: "Greenway Lawn Care",
              invoice_number: "DEMO-0001",
              amount_cents: 125000,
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
  expect(await within(main).findByText("Greenway Lawn Care")).toBeTruthy();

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
      "Greenway Lawn Care",
      "DEMO-0001 · 1,250.00",
      "Mar 10, 2025",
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
                    target: target("invoices"),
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

// protects=a target is turned into the one address of the eight that its page has, with what that page reads from its address;
// fails_when=an address lacks the association, the status, the month, the bank account or the questionnaire its page reads, or holds one it does not;
// no_claim=the function alone; the browser test follows the links against the real pages, but for the two of a draft that waits, which no browser test meets.
test("a target is one of eight addresses", () => {
  const all: Partial<Target> = {
    association_id: ASSOCIATION_ID,
    period: "2025-03",
    bank_account_id: ACCOUNT_ID,
    status: "approved",
    questionnaire_id: QUESTIONNAIRE_ID,
  };
  const under = `/associations/${ASSOCIATION_ID}`;
  expect(addressOf(target("invoices", all))).toBe("/invoices");
  expect(addressOf(target("audit", all))).toBe("/audit");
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
  expect(addressOf(target("board-packets", all))).toBe(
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
  expect(addressOf(target("board-reports", all))).toBe(
    `${under}/board-packets/reports`,
  );
  expect(addressOf(target("board-reports", { association_id: OTHER_ID }))).toBe(
    `/associations/${OTHER_ID}/board-packets/reports`,
  );
});

// protects=C1-12: a draft that waits is a row of the proposals to decide whose link leads to the page where it is decided, a questionnaire's to that questionnaire and a drafted report's to the drafted reports of its association, and is named by the association, as every proposal's link is;
// fails_when=the link of a questionnaire's draft or of a drafted report leads to the audit log or to another questionnaire or association, is named otherwise than by its association, or the page gains a word for them;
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
            target: target("board-reports", { association_id: OTHER_ID }),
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
          link: `/associations/${OTHER_ID}/board-packets/reports`,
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
  // Each link is one link of the app, found by its association's name.
  expect(
    within(main)
      .getByRole("link", { name: "Abbott Townhomes" })
      .getAttribute("href"),
  ).toBe(`/questionnaires/${QUESTIONNAIRE_ID}`);
  expect(
    within(main)
      .getByRole("link", { name: "Baker Condominiums" })
      .getAttribute("href"),
  ).toBe(`/associations/${OTHER_ID}/board-packets/reports`);
});

// protects=W-11: on the work page the side navigation marks Work, with an association in the address or without, and there are no tabs of an association;
// fails_when=Work is not the one link marked, Associations is marked because the address names an association, or the tabs are drawn;
// no_claim=the eight links, their order and their icons are held by the shell's own test.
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
  expect(within(side).getAllByRole("link")).toHaveLength(8);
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
              target: target("invoices"),
            }),
          ),
          item({ title: "Invoice R-9", target: target("invoices") }),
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
        link: "/audit",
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
