import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { dayInWords, firstDue, waitingBills } from "./zz-due-file";
import { labelOf } from "./zz-names-file";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md,
// U5-25 and U5-26), in a real browser and against the world as
// `make check` leaves it before this file: `assoc-001` alone has books,
// closed through February 2025, with one bill to approve, the one recorded
// from the inbox, and 24 bills to pay, three packets of February and one of
// January, and one drafted report, of January, not used; the inbox holds
// three emails, one approved and two that need a person; there are three
// questionnaires, one finalized and two new; five runs of the three
// agents; no proposal waits; and each of the four bank statements of
// January and February was matched twice. Its name puts it after every
// file that changes the world, and it issues no command: the one request
// it makes that is not a GET is the sign-in.
//
// What the two totals of the lines of bills should be is worked out here
// from the files the world was loaded and replayed from, which the `e2e`
// service sees at /repo, and from nothing the product answers, as the
// browser file of the Bills page works its figures out. The commands of
// the log's filter are read from the answer the page itself was given.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const RECORDED_FROM_THE_INBOX_CENTS = 125_000;
const MANAGER = labelOf("manager1@example.com");
const SMALL = { width: 390, height: 844 };
// Why the stand-in for the model stopped at the two emails that need a
// person, as it stores them.
const REASONS = [
  "no association has the name on the Bill to line",
  "the sender is not a vendor on file",
];

type BillEvent = {
  type: string;
  seq: number;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  amount_cents?: number;
};

/** The latest day the association's events were replayed through. */
function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  if (!latest) {
    throw new Error("assoc-001 has no run in replay-report.json");
  }
  return latest;
}

/**
 * What the bills that wait come to after the earlier browser files, in
 * cents, from the world's own events. To pay: the association's invoices
 * that an approval dated by the day the replay went through names and no
 * payment dated by then. To approve: those no approval names by then, less
 * the first by `seq`, which `bills.spec.ts` has approved and paid, plus the
 * one bill `invoice-inbox.spec.ts` recorded. Dates are written YYYY-MM-DD,
 * so they compare as text.
 */
function expectedTotals(): {
  toApprove: { count: number; cents: number };
  toPay: { count: number; cents: number };
} {
  const through = replayedThrough();
  const events: BillEvent[] = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: BillEvent) =>
        event.association === ASSOCIATION_KEY && event.date <= through,
    );
  const name = (event: BillEvent) => `${event.vendor} ${event.invoice_number}`;
  const named = (type: string) =>
    new Set(events.filter((event) => event.type === type).map(name));
  const approved = named("vendor_bill_approved");
  const paid = named("vendor_payment_issued");
  const invoices = events
    .filter((event) => event.type === "vendor_invoice_received")
    .sort((left, right) => left.seq - right.seq);
  const sum = (bills: BillEvent[]) => ({
    count: bills.length,
    cents: bills.reduce((total, bill) => total + (bill.amount_cents ?? 0), 0),
  });
  const open = invoices.filter(
    (invoice) => !approved.has(name(invoice)) && !paid.has(name(invoice)),
  );
  const stillOpen = sum(open.slice(1));
  return {
    toApprove: {
      count: stillOpen.count + 1,
      cents: stillOpen.cents + RECORDED_FROM_THE_INBOX_CENTS,
    },
    toPay: sum(
      invoices.filter(
        (invoice) => approved.has(name(invoice)) && !paid.has(name(invoice)),
      ),
    ),
  };
}

/** Whole cents as the pages write them: "1,234.56". The digits are set
 * from the integer's own decimal form. */
function moneyText(cents: number): string {
  const digits = String(cents).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

/** The name of the world's vendor with the least key. */
function firstVendorName(): string {
  const world: { vendors: { key: string; name: string }[] } = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const [vendor] = [...world.vendors].sort((left, right) =>
    left.key < right.key ? -1 : 1,
  );
  if (!vendor) {
    throw new Error("the world has no vendor");
  }
  return vendor.name;
}

function heading(page: Page, text: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level });
}

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

/** The rows of a table's body, each as the text of its cells. */
async function rows(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((found) =>
      found.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
    );
}

/** The texts of the elements a locator finds. */
async function texts(found: Locator): Promise<string[]> {
  return found.evaluateAll((elements) =>
    elements.map((element) => element.textContent ?? ""),
  );
}

// protects=U5-25: after `make check` a line of bills on Work says what its bills come to, by figures that are the world's own; a row of the inbox says what the agent found or why it stopped; a run of the list says what it came to; and the Board packets page lists the months of the association with their packets;
// fails_when=the line to approve does not read "1 bill to approve" with 1,250.00, the line to pay not "24 bills to pay", or a total differs from the one worked out from events.jsonl and replay-report.json; the approved email's row lacks the association's name, the name of the world's first vendor by key or 1,250.00; an email that needs a person holds an association, a vendor or an amount, or its reason does not stand under its subject; a run's cell of Detail lacks its reason or who decided; the packets' table is not February 2025 three times and January 2025 once, or it shows the line of a draft or "No packet yet"; or anything but the sign-in is sent;
// no_claim=Chromium only; the admin, who is assigned no association; the world of seed 1 at full scale as the gate's earlier files leave it, in which no proposal waits: a proposal's thing is held by the server's tests and the screens' own.
test("a line of bills, an email, a run and a month each say what they are about", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const expected = expectedTotals();
  expect(expected.toApprove).toEqual({ count: 1, cents: 125_000 });
  expect(expected.toPay.count).toBe(24);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // Work under All: the two lines of bills, each with its total.
  await page.goto("/work?scope=all");
  await expect(heading(page, "Work")).toBeVisible();
  const cards = main.locator(".table-card");
  await expect(cards.locator("caption")).toHaveText([
    "Invoice emails for a person 2",
    "Bills to approve 1",
    "Bills to pay 24",
  ]);
  // A line's third cell holds the day the first of its bills is due, by
  // the world's own files as its total is, and under it the mark: the
  // cell's text is its two blocks, one after the other. No clock is set
  // here: each mark is of a day on or before Apr 9, 2025, which is past
  // on every day this file can run.
  const due = waitingBills();
  const firstToApprove = firstDue(due, "open") ?? "";
  const firstToPay = firstDue(due, "approved") ?? "";
  expect([firstToApprove, firstToPay]).toEqual(["2025-04-09", "2025-03-04"]);
  expect(await rows(cards.nth(1))).toEqual([
    [
      "1 bill to approve",
      "1,250.00",
      `First due ${dayInWords(firstToApprove)}Overdue`,
      name,
    ],
  ]);
  expect(await rows(cards.nth(2))).toEqual([
    [
      "24 bills to pay",
      moneyText(expected.toPay.cents),
      `First due ${dayInWords(firstToPay)}Overdue`,
      name,
    ],
  ]);
  // A total is one piece: it does not break over two lines.
  await expect(
    cards.nth(2).locator("tbody td:nth-child(2) .nowrap"),
  ).toHaveText(moneyText(expected.toPay.cents));

  // The inbox under All: what the agent found in the approved email, and
  // why it stopped at the other two.
  await page.goto("/invoices?status=all");
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  await expect(main.locator("table.emails thead th")).toHaveText([
    "Received",
    "From",
    "Subject",
    "Association",
    "Vendor",
    "Amount",
    "Status",
  ]);
  const emails = main.locator("table.emails tbody tr");
  await expect(emails).toHaveCount(3);
  const approved = emails.filter({
    has: page.locator("td:nth-child(7)", { hasText: /^Approved$/ }),
  });
  await expect(approved).toHaveCount(1);
  await expect(approved.locator("td:nth-child(4)")).toHaveText(name);
  await expect(approved.locator("td:nth-child(5)")).toHaveText(
    firstVendorName(),
  );
  await expect(approved.locator("td:nth-child(6)")).toHaveText("1,250.00");
  await expect(approved.locator("td:nth-child(6)")).toHaveClass(/\bnumber\b/);
  await expect(approved.locator("p.row-reason")).toHaveCount(0);
  const stopped = emails.filter({
    has: page.locator("td:nth-child(7)", { hasText: /^Needs a person$/ }),
  });
  await expect(stopped).toHaveCount(2);
  for (const cell of [4, 5, 6]) {
    await expect(stopped.locator(`td:nth-child(${cell})`)).toHaveText(["", ""]);
  }
  // Each reason stands in its row's cell of the subject, under the link.
  const reasons = stopped.locator("td:nth-child(3) p.row-reason");
  expect((await texts(reasons)).sort()).toEqual([...REASONS].sort());
  for (const place of [0, 1]) {
    const cell = stopped.nth(place).locator("td:nth-child(3)");
    // The subject's link, `a.row-link`: one of the two rows holds a
    // second link, in its mark of a possible duplicate.
    const [link, reason] = [
      await cell.locator("a.row-link").boundingBox(),
      await cell.locator("p.row-reason").boundingBox(),
    ];
    expect(reason?.y ?? 0).toBeGreaterThanOrEqual(
      (link?.y ?? 0) + (link?.height ?? 0) - 1,
    );
  }
  // The row writes no "Needs a person:" before a reason: its pill says so.
  expect(await main.locator("table.emails").textContent()).not.toContain(
    "Needs a person:",
  );

  // The agents' runs: what each came to, under Detail.
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(main.locator("table.runs thead th")).toHaveText([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(5);
  const details = await texts(runs.locator("td:nth-child(4)"));
  const detailOf = async (status: string) => {
    const found = runs.filter({
      has: page.locator("td:nth-child(3)", {
        hasText: new RegExp(`^${status}$`),
      }),
    });
    return texts(found.locator("td:nth-child(4)"));
  };
  expect((await detailOf("Needs a person")).sort()).toEqual(
    [...REASONS].sort(),
  );
  const day = "[A-Z][a-z]{2} \\d{1,2}, \\d{4}";
  for (const [status, words] of [
    ["Approved", "Approved by"],
    ["Finalized", "Finalized by"],
    ["Not used", "Rejected by"],
  ] as const) {
    const [detail, ...more] = await detailOf(status);
    expect(more, status).toEqual([]);
    expect(detail, status).toMatch(
      new RegExp(`^${words} ${MANAGER.replaceAll(".", "\\.")} on ${day}$`),
    );
  }
  expect(details.filter((detail) => detail === "")).toEqual([]);

  // The Board packets page of `assoc-001`: February's three packets and
  // January's one, no line of a draft, since January's was not used, and
  // no month without a packet.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  const packets = main.getByRole("table", { name: "Board packets" });
  await expect(packets.locator("tbody tr")).toHaveCount(4);
  expect((await rows(packets)).map((cells) => [cells[0], cells[1]])).toEqual([
    ["February 2025", "3"],
    ["February 2025", "2"],
    ["February 2025", "1"],
    ["January 2025", "1"],
  ]);
  await expect(main.locator("p.waiting-note")).toHaveCount(0);
  await expect(main.getByText("A drafted report waits")).toHaveCount(0);
  await expect(main.getByText("No packet yet")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U5-25: in the Audit log of the world an entry names what its command touched and links to it, like entries of different things read apart, and the filter Action offers the commands the log holds and no other;
// fails_when=with Action on "Match a bank statement by rule" other than eight rows show, their texts in What are not four different ones, each twice, each with one of the two bank accounts' names and January 2025 or February 2025, their links are not four different addresses, each twice, or the first link does not open the Bank page on that account and that month; the choices of Action are not "All" and one for each name the page was answered by the log's commands, or one of them, chosen, shows no row or a row of another command; a row "Made a board packet" does not link to a packet whose page shows the version its words name; or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; the first page of fifty of each command's entries; the world of seed 1 at full scale as the gate's earlier files leave it. No number of commands is written here: the choices are held to the answer the page was given.
test("an entry of the Audit log names what it touched, and the filter holds what the log holds", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  // The two bank accounts of `assoc-001`, as the Bank page reads them.
  const accounts: { id: string; name: string }[] = (
    await (await page.request.get(`/api${under}/bank-accounts`)).json()
  ).items;
  expect(accounts.map((account) => account.name).sort()).toHaveLength(2);

  // The log, and the answer its page is given for the filter.
  const answered = page.waitForResponse(
    (response) => new URL(response.url()).pathname === "/api/audit/commands",
  );
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const held: string[] = (await (await answered).json()).items;
  expect(held.length).toBeGreaterThan(0);
  await expect(main.locator("table.audit thead th")).toHaveText([
    "Time",
    "Actor",
    "Action",
    "What",
    "Outcome",
    "Association",
  ]);
  const entries = main.locator("table.audit tbody tr");
  await entries.first().waitFor();

  // The filter: "All", and one choice for each name of that answer.
  const action = page.getByLabel("Action");
  await expect(action.locator("option")).toHaveCount(held.length + 1);
  const choices = await action.locator("option").evaluateAll((found) =>
    found.map((option) => ({
      words: option.textContent ?? "",
      sends: (option as HTMLOptionElement).value,
    })),
  );
  expect(choices[0]?.words).toBe("All");
  expect(
    choices
      .slice(1)
      .map((choice) => choice.sends)
      .sort(),
  ).toEqual([...held].sort());
  // In words, A to Z, and no name as stored.
  const words = choices.slice(1).map((choice) => choice.words);
  expect(words).toEqual([...words].sort());
  for (const phrase of words) {
    expect(phrase).not.toContain("_");
  }

  // The matchings of a bank statement: eight entries of four statements.
  const asked = page.waitForRequest(
    (request) =>
      new URL(request.url()).searchParams.get("command_name") ===
      "match_bank_statement",
  );
  await action.selectOption({ label: "Match a bank statement by rule" });
  await asked;
  await expect(entries).toHaveCount(8);
  await expect(entries.locator(".command-name")).toHaveText(
    Array(8).fill("match_bank_statement"),
  );
  const what = entries.locator("td:nth-child(4)");
  const said = await texts(what);
  const links = await what
    .locator("a.row-link")
    .evaluateAll((found) =>
      found.map((link) => link.getAttribute("href") ?? ""),
    );
  expect(links).toHaveLength(8);
  const twice = (values: string[]) => {
    const counted = new Map<string, number>();
    for (const value of values) {
      counted.set(value, (counted.get(value) ?? 0) + 1);
    }
    return [...counted.values()];
  };
  expect(twice(said)).toEqual([2, 2, 2, 2]);
  expect(twice(links)).toEqual([2, 2, 2, 2]);
  expect([...new Set(said)].sort()).toEqual(
    accounts
      .flatMap((account) => [
        `${account.name} · February 2025`,
        `${account.name} · January 2025`,
      ])
      .sort(),
  );
  expect([...new Set(links)].sort()).toEqual(
    accounts
      .flatMap((account) => [
        `${under}/bank?account=${account.id}&period=2025-01`,
        `${under}/bank?account=${account.id}&period=2025-02`,
      ])
      .sort(),
  );
  // A text and its address name the same account and the same month.
  for (const [place, text] of said.entries()) {
    const account = accounts.find((one) => text.startsWith(`${one.name} · `));
    const month = text.endsWith("January 2025") ? "2025-01" : "2025-02";
    expect(links[place], text).toBe(
      `${under}/bank?account=${account?.id}&period=${month}`,
    );
  }

  // The first one's link opens the Bank page on that account and month.
  const first = said[0] ?? "";
  await what.first().getByRole("link").click();
  await expect(page).toHaveURL(new RegExp(`${links[0]?.replace("?", "\\?")}$`));
  await expect(heading(page, "Bank reconciliation")).toBeVisible();
  await expect(page.getByLabel("Account").locator("option:checked")).toHaveText(
    first.split(" · ")[0] ?? "",
  );
  await expect(main.locator(".sum-card .sheet-line").first()).toHaveText(
    first.endsWith("January 2025")
      ? "As of January 31, 2025"
      : "As of February 28, 2025",
  );

  // A packet that was made links to the packet, whose page shows the
  // version the row's words name.
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(action.locator("option")).toHaveCount(held.length + 1);
  await action.selectOption({ label: "Make a board packet" });
  await expect(entries.first().locator(".command-name")).toHaveText(
    "make_board_packet",
  );
  const packet = entries
    .filter({
      has: page.locator(".command-phrase", {
        hasText: /^Made a board packet$/,
      }),
    })
    .filter({ has: page.locator("td:nth-child(4) a.row-link") })
    .first();
  const packetWords = (
    await packet.locator("td:nth-child(4)").textContent()
  )?.split(" · ");
  expect(packetWords).toHaveLength(2);
  const [month = "", version = ""] = packetWords ?? [];
  expect(version).toMatch(/^version \d+$/);
  await packet.locator("td:nth-child(4)").getByRole("link").click();
  await expect(page).toHaveURL(/\/board-packets\/[0-9a-f-]{36}$/);
  const cover = page.locator(".board-packet .packet-cover");
  await expect(
    cover.getByText(
      new RegExp(`^Version ${version.replace("version ", "")} of \\d+$`),
    ),
  ).toBeVisible();
  await expect(cover).toContainText(month);

  // Each choice of the filter, chosen, shows at least one row, and rows
  // of that command alone: a command with no entry would show none.
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(action.locator("option")).toHaveCount(held.length + 1);
  for (const name of held) {
    const sent = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === "/api/audit" &&
        url.searchParams.get("command_name") === name
      );
    });
    await action.selectOption({ value: name });
    const shown: { command_name: string }[] = (await (await sent).json()).items;
    expect(shown.length, name).toBeGreaterThan(0);
    await expect(entries, name).toHaveCount(shown.length);
    expect(
      new Set(await texts(entries.locator(".command-name"))),
      name,
    ).toEqual(new Set([name]));
  }

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U5-26: the number beside a side link is the number its own page shows, so a person who follows the link finds as many things as it said;
// fails_when=the number beside Work is not the sum of the counts in the headings of the cards Work shows at `/work`, 27, the number beside Invoice inbox is not the number of rows the inbox opens on, 2, the number beside Lender questionnaires is not the number of rows that page opens on, 2, another link holds a count, a link is not found by its name alone, a count is not its link's description, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin, who is assigned no association, so Work opens on all; the world of seed 1 at full scale as the gate's earlier files leave it.
test("the counts beside three side links are the numbers their pages show", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  const link = (words: string) =>
    side(page).getByRole("link", { name: words, exact: true });
  const count = (words: string) => link(words).locator(".place-count");
  /** The number a link shows: what stands before the words for a reader
   * who does not see the page. */
  const shown = async (words: string) =>
    Number.parseInt((await count(words).textContent()) ?? "", 10);

  // The twelve links, by their names, and the three counts.
  const places = [
    "Today",
    "Work",
    "Associations",
    "Vendors",
    "Invoice inbox",
    "Lender questionnaires",
    "Owner emails",
    "Owner questions",
    "Architectural requests",
    "Agents",
    "Audit log",
    "Staff",
  ];
  await expect(side(page).locator(".place-count")).toHaveCount(3);
  for (const words of places) {
    await expect(link(words)).toHaveCount(1);
    await expect(link(words).locator(".place-label")).toHaveText(words);
  }
  for (const words of [
    "Today",
    "Associations",
    "Vendors",
    "Agents",
    "Audit log",
    "Staff",
  ]) {
    await expect(count(words)).toHaveCount(0);
  }
  // A count is its link's description, and no part of its name.
  await expect(link("Work")).toHaveAccessibleDescription("27 items waiting");
  await expect(link("Invoice inbox")).toHaveAccessibleDescription(
    "2 Not finished",
  );
  await expect(link("Lender questionnaires")).toHaveAccessibleDescription(
    "2 Not finished",
  );

  // Work, as it opens: the counts in the headings of its cards add up to
  // the number beside its link.
  await link("Work").click();
  await expect(heading(page, "Work")).toBeVisible();
  await expect(page).toHaveURL(/\/work$/);
  await main.locator(".table-card").first().waitFor();
  const inHeadings = (await texts(main.locator(".table-card caption .count")))
    .map((text) => Number.parseInt(text, 10))
    .reduce((sum, one) => sum + one, 0);
  expect(inHeadings).toBe(27);
  expect(await shown("Work")).toBe(inHeadings);

  // The inbox, as it opens: as many rows as the number beside its link.
  await link("Invoice inbox").click();
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  const emails = main.locator("table.emails tbody tr");
  await expect(emails).toHaveCount(2);
  expect(await shown("Invoice inbox")).toBe(2);

  // The questionnaires, as they open.
  await link("Lender questionnaires").click();
  await expect(heading(page, "Lender questionnaires")).toBeVisible();
  const questionnaires = main.locator(".questionnaire-table tbody tr");
  await expect(questionnaires).toHaveCount(2);
  expect(await shown("Lender questionnaires")).toBe(2);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U5-26 and the look's rule for small windows: on a telephone a person can read Work with its totals, the inbox with its seven columns, the Agents page with its detail, the Board packets page and the Audit log with what an entry touched: nothing is cut off sideways, a wide table scrolls inside its card, and the row of the side links shows the place a person is in, with the counts drawn;
// fails_when=at 390 by 844 the document of one of the five is wider than the window, a table's card does not scroll sideways, the table of the inbox, of the Agents page or of the Audit log is not wider than its card, the counts are not drawn, the marked link is not wholly in the row, or anything but the sign-in is sent;
// no_claim=Chromium only; one size of window; the admin; the world of seed 1 at full scale as the gate's earlier files leave it.
test("at 390 by 844 the five pages fit the window, and the marked link stands in view beside the counts", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const main = page.getByRole("main");
  const row = side(page);

  /** The document is no wider than the window. */
  async function fits(where: string) {
    const widths = await page.evaluate(() => ({
      document: document.documentElement.scrollWidth,
      window: window.innerWidth,
    }));
    expect(widths.window, where).toBe(SMALL.width);
    expect(widths.document, where).toBeLessThanOrEqual(widths.window);
  }

  /** A card scrolls sideways and is no wider than the window; `wide`
   * says that its table is wider than it is. */
  async function scrolls(card: Locator, where: string, wide: boolean) {
    const sizes = await card.evaluate((element) => ({
      overflow: getComputedStyle(element).overflowX,
      card: element.clientWidth,
      inside: element.scrollWidth,
    }));
    expect(["auto", "scroll"], where).toContain(sizes.overflow);
    expect(sizes.card, where).toBeLessThanOrEqual(SMALL.width);
    if (wide) {
      expect(sizes.inside, where).toBeGreaterThan(sizes.card);
    }
  }

  /** The marked link of the row is wholly in the row and in the window. */
  async function markedInView(words: string, where: string) {
    const marked = row.locator('a[aria-current="page"]');
    await expect(marked.locator(".place-label"), where).toHaveText([words]);
    await expect(marked, where).toBeInViewport({ ratio: 1 });
    const [box, around] = [await marked.boundingBox(), await row.boundingBox()];
    expect(box?.x ?? 0, where).toBeGreaterThanOrEqual((around?.x ?? 0) + 3);
    expect((box?.x ?? 0) + (box?.width ?? 0), where).toBeLessThanOrEqual(
      (around?.x ?? 0) + (around?.width ?? 0) - 3,
    );
  }

  // Work.
  await page.goto("/work");
  await expect(heading(page, "Work")).toBeVisible();
  await main.locator(".table-card").first().waitFor();
  await expect(row.locator(".place-count")).toHaveCount(3);
  await fits("Work");
  for (const card of await main.locator(".table-card").all()) {
    await scrolls(card, "Work", false);
  }
  await markedInView("Work", "Work");

  // The inbox, under All: seven columns.
  await page.goto("/invoices?status=all");
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  await expect(main.locator("table.emails tbody tr")).toHaveCount(3);
  await expect(row.locator(".place-count")).toHaveCount(3);
  await fits("the inbox");
  await scrolls(main.locator(".inbox-list"), "the inbox", true);
  await markedInView("Invoice inbox", "the inbox");

  // The Agents page, with its column Detail.
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(main.locator("table.runs tbody tr")).toHaveCount(5);
  await expect(row.locator(".place-count")).toHaveCount(3);
  await fits("the Agents page");
  await scrolls(
    main.locator(".table-card").filter({ has: page.locator("table.runs") }),
    "the Agents page",
    true,
  );
  await markedInView("Agents", "the Agents page");

  // The Board packets page of `assoc-001`.
  await page.goto(`${under}/board-packets`);
  await expect(heading(page, "Board packets")).toBeVisible();
  await expect(
    main.getByRole("table", { name: "Board packets" }).locator("tbody tr"),
  ).toHaveCount(4);
  await expect(row.locator(".place-count")).toHaveCount(3);
  await fits("the Board packets page");
  await scrolls(
    main.locator(".table-card").first(),
    "the Board packets page",
    false,
  );
  await markedInView("Associations", "the Board packets page");

  // The Audit log, with its column What.
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(50);
  await expect(row.locator(".place-count")).toHaveCount(3);
  await fits("the Audit log");
  await scrolls(main.locator(".table-card"), "the Audit log", true);
  await markedInView("Audit log", "the Audit log");

  expect(made).toEqual(["POST /api/auth/login"]);
});
