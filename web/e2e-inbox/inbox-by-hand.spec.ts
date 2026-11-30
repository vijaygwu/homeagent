import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { actorCell, labelOf } from "../e2e/zz-names-file";
import { needingAttention } from "../e2e/zz-vendor-records-file";

// The inbox's next step, in a real browser, against the real server
// (docs/specs/i2-a-next-step-in-the-inbox.md, I2-34): a manager sets one
// email aside and records the bill of another by hand, on the form that
// stands beside the email's own text.
//
// It runs alone, by `playwright.inbox.config.ts`, after every file under
// `e2e/` and after the close desk's own: when it starts, the inbox holds
// the three emails `scripts/check_invoice_inbox.sh` took in, one whose
// proposal `e2e/invoice-inbox.spec.ts` approved and two that need a person.
// The test finishes those two, and an email is finished once: like the
// other browser tests that issue commands it passes once for each database
// `make check` builds.
//
// What the page must show is read from the world's own files, apart from
// the product: the association and the world's first vendor from
// world.json, and the vendor that has no tax form from vendor-records.jsonl.
// Nothing here depends on the day it runs on: a vendor with no tax form
// stands so on any day.
const MANAGER_EMAIL = "manager1@example.com";
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const AMOUNT = "1,250.00";
const DAY = "2025-03-10";
const DAY_IN_WORDS = "Mar 10, 2025";
const MARK = "Same sender and same invoice number as";
// The form's eight fields, in the order they stand.
const FIELDS = [
  "Association",
  "Vendor",
  "Invoice number",
  "Invoice date",
  "Amount",
  "Fund",
  "Account",
  "Description",
];

test.use({ viewport: { width: 1440, height: 960 } });

type World = {
  associations: { key: string; name: string }[];
  vendors: { key: string; name: string }[];
};

/** The name of `assoc-001`, and of the world's first vendor in key order. */
function names(): { association: string; vendor: string } {
  const world: World = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const association = world.associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  const [vendor] = [...world.vendors].sort((left, right) =>
    left.key < right.key ? -1 : 1,
  );
  expect(association, "assoc-001 is in world.json").toBeTruthy();
  expect(vendor, "the world has a vendor").toBeTruthy();
  return { association: association?.name ?? "", vendor: vendor?.name ?? "" };
}

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

// protects=I2-34: in the world `make check` leaves, a manager finds the two emails of one sender and one invoice number marked, each naming the other; sets the one that needs a person aside; records the bill of the third by hand, on a form that starts empty beside the email's text and shows the chosen vendor's standing; and finds the email finished, the bill in the books once, and the three commands in the Audit log;
// fails_when=any of the eight steps of the spec's part 10 fails: the count beside Invoice inbox is not 2, then 1, then gone; a mark is missing, names another email or stands on the third; the opened email does not name the other's bill; a field of the form holds something when it opens; the mark beside the vendor is missing or the button is disabled for it; a bill of a number the vendor has is not refused in words; another command is sent than the four, or in another order; an email still waits; the bill is not in the books once, as "To approve", with its entry posted by the manager; or the Audit log does not hold the three entries with their emails as links;
// no_claim=Chromium only; one size of window; the world of seed 1 at full scale as the gate's earlier files leave it. Printing the inbox is not designed, and no form is opened under print media.
test("a manager sets one email aside and records another's bill by hand", async ({
  page,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const { association, vendor } = names();
  const [noTaxForm] = needingAttention("2026-12-15").filter(
    (entry) => entry.state === "no_tax_form",
  );
  expect(noTaxForm, "a vendor of the file has no tax form").toBeTruthy();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });
  const main = page.getByRole("main");
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const link = (words: string) =>
    side(page).getByRole("link", { name: words, exact: true });
  const count = (words: string) => link(words).locator(".place-count");
  const pane = main.locator(".inbox-detail");
  const form = main.locator(".inbox-record");
  const rows = main.locator("table.emails tbody tr");
  /** The rows of the list whose subject, the row's own link, reads so. */
  const rowsOf = (subject: string) =>
    rows.filter({
      has: page.locator("a.row-link", {
        hasText: new RegExp(`^${subject}$`),
      }),
    });
  const status = (row: Locator) => row.locator("td:nth-child(7) .pill");
  /** The value beside a name, in a list of names and values. */
  const value = (list: Locator, term: string) =>
    list.locator("dt", { hasText: new RegExp(`^${term}$`) }).locator("+ dd");

  /** A field of the form, by its name: a list of choices or a text. A
   * label's own text holds the choices of its list as well, so a field is
   * found by its role and its name, which is the label's words alone. */
  const field = (label: string) =>
    form
      .getByRole("combobox", { name: label, exact: true })
      .or(form.getByRole("textbox", { name: label, exact: true }));

  /** Fills the form's eight fields, as a person types them from the
   * email beside it. */
  async function fill(number: string, description: string) {
    await field("Association").selectOption({ label: association });
    await field("Vendor").selectOption({ label: vendor });
    await field("Invoice number").fill(number);
    await field("Invoice date").fill(DAY);
    await field("Amount").fill(AMOUNT);
    await field("Fund").selectOption({ label: "Operating fund" });
    await field("Account").selectOption({ label: "6100 Landscaping" });
    await field("Description").fill(description);
  }

  // As the manager.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // 1. Two emails wait, and under "All" the inbox holds three rows. The
  // two of one sender and one invoice number are marked, each naming the
  // other; the third has no mark.
  // The count is followed by words for assistive technology alone.
  await expect(count("Invoice inbox")).toHaveText(/^2(?![0-9])/);
  await link("Invoice inbox").click();
  await expect(heading("Invoice inbox")).toBeVisible();
  await expect(rows).toHaveCount(2);
  await page.getByLabel("Status").selectOption({ label: "All" });
  await expect(rows).toHaveCount(3);
  const pair = rowsOf("Invoice DEMO-0001");
  await expect(pair).toHaveCount(2);
  const waiting = pair.filter({
    has: page.getByRole("cell", { name: "Needs a person", exact: true }),
  });
  const approved = pair.filter({
    has: page.getByRole("cell", { name: "Approved", exact: true }),
  });
  await expect(waiting).toHaveCount(1);
  await expect(approved).toHaveCount(1);
  for (const [row, other, state] of [
    [waiting, approved, "Approved"],
    [approved, waiting, "Needs a person"],
  ] as const) {
    const mark = row.locator("p.row-duplicate");
    await expect(mark).toHaveCount(1);
    await expect(mark).toHaveText(
      `Possible duplicate. ${MARK} Invoice DEMO-0001, received ${DAY_IN_WORDS}, ${state}.`,
    );
    await expect(mark.locator("strong")).toHaveText("Possible duplicate.");
    // Its link leads to the other email, with the list's choice kept.
    expect(await mark.getByRole("link").getAttribute("href")).toBe(
      await other.locator("a.row-link").getAttribute("href"),
    );
  }
  // The one that waits stands on its own ground, and the finished one is
  // quiet.
  await expect(waiting.locator("p.row-duplicate")).not.toHaveClass(/quiet/);
  await expect(approved.locator("p.row-duplicate")).toHaveClass(/quiet/);
  const third = rowsOf("Invoice DEMO-0003");
  await expect(third).toHaveCount(1);
  await expect(third.locator("p.row-duplicate")).toHaveCount(0);
  await expect(status(third)).toHaveText("Needs a person");

  // 2. The one of the two that needs a person, opened: the pane names the
  // other, which is approved, and the bill it led to.
  await waiting.locator("a.row-link").click();
  await expect(page).toHaveURL(/\/invoices\/[0-9a-f-]{36}\?status=all$/);
  const setAsideAddress = new URL(page.url()).pathname;
  const marked = `Possible duplicate. ${MARK} Invoice DEMO-0001, received ${DAY_IN_WORDS}, Approved. It led to a bill: ${vendor} · DEMO-0001 · ${AMOUNT}, ${association}.`;
  await expect(
    pane.locator(".possible-duplicates p.duplicate-note"),
  ).toHaveText([marked]);
  await expect(value(pane.locator("dl.email-head"), "Status")).toHaveText(
    "Needs a person",
  );
  await expect(
    pane.getByRole("button", { name: "Record the bill by hand", exact: true }),
  ).toBeVisible();
  await expect(
    pane.getByRole("button", { name: "Set aside", exact: true }),
  ).toBeVisible();

  // 3. The form stands beside the email's text, with the same mark, and
  // every field is empty.
  const body = (await pane.locator("pre.email-body").textContent()) ?? "";
  await pane
    .getByRole("button", { name: "Record the bill by hand", exact: true })
    .click();
  await expect(heading("Record the bill by hand", 2)).toBeVisible();
  await field("Association").waitFor();
  await expect(main.locator(".inbox-list")).toHaveCount(0);
  await expect(pane.locator("pre.email-body")).toHaveText(body);
  const [email, card] = [await pane.boundingBox(), await form.boundingBox()];
  expect((email?.x ?? 0) + (email?.width ?? 0)).toBeLessThanOrEqual(
    card?.x ?? 0,
  );
  await expect(
    form.locator(".possible-duplicates p.duplicate-note"),
  ).toHaveText([marked]);
  for (const label of FIELDS) {
    await expect(field(label)).toHaveValue("");
  }
  // The vendor that has no tax form: the mark stands beside the field, on
  // the amber pill, and the form's button can still be pressed.
  await field("Vendor").selectOption({
    label: noTaxForm?.name ?? "",
  });
  await expect(form.locator("p.vendor-mark")).toHaveText("No tax form on file");
  await expect(form.locator("p.vendor-mark .pill")).toHaveClass(/\bamber\b/);
  const record = form.getByRole("button", { name: "Record bill", exact: true });
  await expect(record).toBeEnabled();
  // The world's first vendor instead, with a number that vendor has: the
  // ledger refuses, the form says so, and the email still needs a person.
  const description = body.split("\n")[4] ?? "";
  expect(description.length).toBeGreaterThan(5);
  await fill("DEMO-0001", description);
  await expect(form.locator("p.vendor-mark")).toHaveCount(0);
  await record.click();
  await expect(form.getByRole("alert")).toHaveText(
    "This vendor already has an invoice with that number.",
  );
  await expect(value(pane.locator("dl.email-head"), "Status")).toHaveText(
    "Needs a person",
  );
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(rows).toHaveCount(3);

  // 4. Set aside, as a duplicate: the pane and the row read "Set aside",
  // on the grey pill, and one email waits.
  await pane.getByRole("button", { name: "Set aside", exact: true }).click();
  await pane.getByLabel("Reason").selectOption({ label: "A duplicate" });
  await pane
    .getByRole("button", { name: "Set this email aside", exact: true })
    .click();
  const paneStatus = value(pane.locator("dl.email-head"), "Status");
  await expect(paneStatus).toHaveText("Set aside");
  await expect(paneStatus).toHaveClass(/\bpill\b.*\bgrey\b/);
  await expect(pane.locator(".handled p").first()).toContainText(
    `Set aside by ${labelOf(MANAGER_EMAIL)}`,
  );
  await expect(pane.locator(".handled")).toContainText("Reason: A duplicate");
  const aside = rows.filter({
    has: page.getByRole("cell", { name: "Set aside", exact: true }),
  });
  await expect(aside).toHaveCount(1);
  await expect(status(aside)).toHaveClass(/\bgrey\b/);
  await expect(count("Invoice inbox")).toHaveText(/^1(?![0-9])/);

  // 5. The third email, which has no mark: its bill, recorded by hand.
  await third.locator("a.row-link").click();
  await expect(
    pane.getByRole("heading", { name: "Invoice DEMO-0003", level: 2 }),
  ).toBeVisible();
  const recordedAddress = new URL(page.url()).pathname;
  expect(recordedAddress).not.toBe(setAsideAddress);
  await expect(pane.locator(".possible-duplicates")).toHaveCount(0);
  const thirdBody = (await pane.locator("pre.email-body").textContent()) ?? "";
  const thirdDescription = thirdBody.split("\n")[4] ?? "";
  expect(thirdBody).toContain("Invoice number: DEMO-0003");
  await pane
    .getByRole("button", { name: "Record the bill by hand", exact: true })
    .click();
  await field("Association").waitFor();
  for (const label of FIELDS) {
    await expect(field(label)).toHaveValue("");
  }
  await fill("DEMO-0003", thirdDescription);
  // The day the bill is due, fifteen days after its invoice day: the
  // bill's own, sent as a third command once the email names its bill
  // (docs/specs/w1-when-it-is-due.md, W1-40).
  await field("Due").fill("2025-03-25");
  await form.getByRole("button", { name: "Record bill", exact: true }).click();
  await expect(paneStatus).toHaveText("Recorded by hand");
  await expect(paneStatus).toHaveClass(/\bpill\b.*\bgreen\b/);
  await expect(form).toHaveCount(0);
  await expect(pane.getByRole("alert")).toHaveCount(0);
  await expect(pane.locator(".handled p").first()).toContainText(
    `Recorded by hand by ${labelOf(MANAGER_EMAIL)}`,
  );
  const bill = pane.locator("dl.recorded-bill");
  for (const [term, text] of [
    ["Association", association],
    ["Vendor", vendor],
    ["Account", "6100 Landscaping (Operating fund)"],
    ["Invoice number", "DEMO-0003"],
    ["Invoice date", DAY_IN_WORDS],
    ["Amount", AMOUNT],
    ["Description", thirdDescription],
  ] as const) {
    await expect(value(bill, term)).toHaveText(text);
  }
  await expect(
    pane.getByRole("link", { name: `Bills of ${association}`, exact: true }),
  ).toBeVisible();
  // No email waits: no count stands beside the link.
  await expect(link("Invoice inbox")).toBeVisible();
  await expect(count("Invoice inbox")).toHaveCount(0);
  // The row holds what the bill holds.
  const recorded = rows.filter({
    has: page.getByRole("cell", { name: "Recorded by hand", exact: true }),
  });
  await expect(recorded).toHaveCount(1);
  await expect(recorded.locator("td:nth-child(4)")).toHaveText(association);
  await expect(recorded.locator("td:nth-child(5)")).toHaveText(vendor);
  await expect(recorded.locator("td:nth-child(6)")).toHaveText(AMOUNT);

  // 6. The commands that were sent, in order, and no other: the due day
  // is the last, after the command that has the email name its bill.
  expect(posted).toEqual([
    "record_vendor_invoice",
    "mark_email_set_aside",
    "record_vendor_invoice",
    "mark_email_recorded",
    "record_vendor_bill_due_day",
  ]);

  // 7. As the inbox opens, no email waits, and Work holds no card of
  // invoice emails.
  await page.goto("/invoices");
  await expect(heading("Invoice inbox")).toBeVisible();
  await expect(main.getByText("No email waits.")).toBeVisible();
  await page.goto("/work?scope=all");
  await expect(heading("Work")).toBeVisible();
  await main.locator(".table-card caption").first().waitFor();
  await expect(
    main
      .locator(".table-card caption")
      .filter({ hasText: /Invoice emails for a person/ }),
  ).toHaveCount(0);

  // 8. The books. The Bills page of the association lists the bill as
  // "To approve", and the bill of the approved email once.
  await link("Associations").click();
  await expect(page).toHaveURL(/\/associations$/);
  const row = page.locator("tbody tr").filter({
    has: page.getByRole("cell", { name: association, exact: true }),
  });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name: association, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Bills", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/bills$/);
  const under = new URL(page.url()).pathname.replace(/\/bills$/, "");
  await expect(heading("Bills")).toBeVisible();
  const bills = main.locator("table.bills tbody tr");
  await expect(bills.first()).toBeVisible();
  // Every page of the list, so that a bill is counted once at most.
  const more = main.getByRole("button", { name: "Load more" });
  while ((await more.count()) > 0) {
    const shown = await bills.count();
    await more.click();
    await expect(bills).not.toHaveCount(shown);
  }
  const billOf = (number: string) =>
    bills.filter({
      has: page.getByRole("cell", { name: number, exact: true }),
    });
  await expect(billOf("DEMO-0003")).toHaveCount(1);
  await expect(billOf("DEMO-0001")).toHaveCount(1);
  // A manager's row begins with a tick, so the status is the ninth cell.
  await expect(billOf("DEMO-0003").locator("td").nth(8)).toHaveText(
    "To approve",
  );
  await expect(
    billOf("DEMO-0003").getByRole("cell", { name: AMOUNT, exact: true }),
  ).toBeVisible();
  await expect(billOf("DEMO-0003").locator("td").nth(2)).toContainText(vendor);
  // Its due day is the one that was typed, fifteen days after its invoice
  // day, and its terms say that the day is stored: the row holds no "the
  // default".
  const days = billOf("DEMO-0003").locator("td").nth(1);
  await expect(days.locator(".day-line")).toHaveText([
    DAY_IN_WORDS,
    "Mar 25, 2025",
  ]);
  await expect(days.locator(".terms")).toHaveText("Net 15");
  await expect(billOf("DEMO-0003")).not.toContainText("the default");

  // The trial balance of March 2025: Landscaping opens to its entries, one
  // of which is the bill's, posted by the manager.
  await page.goto(`${under}/trial-balance?period=2025-03`);
  await expect(heading("Trial balance")).toBeVisible();
  await page
    .getByRole("table", { name: "Operating fund" })
    .getByRole("button", { name: "Landscaping", exact: true })
    .click();
  const entries = page.getByRole("table", {
    name: "Entries of 6100 Landscaping",
  });
  // An entry reads its memo, and after it the vendor where its line names
  // one.
  const memo = new RegExp(
    `^Invoice DEMO-0003( · ${vendor.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})?$`,
  );
  const entry = entries.locator("tbody tr").filter({
    has: page.locator("td.entry-text", { hasText: memo }),
  });
  await expect(entry).toHaveCount(1);
  // The day, the entry, the debit, no credit, and who posted it.
  await expect(entry.locator("td")).toHaveText([
    DAY_IN_WORDS,
    memo,
    AMOUNT,
    "",
    labelOf(MANAGER_EMAIL),
  ]);

  // The Audit log: the bill, and what the manager did with the two
  // emails, each naming its email as a link to it.
  await link("Audit log").click();
  await expect(heading("Audit log")).toBeVisible();
  const log = main.locator("table.audit tbody tr");
  await log.first().waitFor();
  for (const [action, phrase, subject, address] of [
    [
      "Mark an invoice email as recorded by hand",
      "Marked an invoice email as recorded by hand",
      "Invoice DEMO-0003",
      recordedAddress,
    ],
    [
      "Mark an invoice email as set aside",
      "Marked an invoice email as set aside",
      "Invoice DEMO-0001",
      setAsideAddress,
    ],
  ] as const) {
    await page.getByLabel("Action").selectOption({ label: action });
    await expect(log).toHaveCount(1);
    await expect(log.locator("td").nth(1)).toHaveText(actorCell(MANAGER_EMAIL));
    await expect(
      log.locator("td").nth(1).locator("span.actor-email"),
    ).toHaveText(MANAGER_EMAIL);
    await expect(log.locator("span.command-phrase")).toHaveText(phrase);
    const what = log.locator("td").nth(3).getByRole("link");
    await expect(what).toHaveText(subject);
    await expect(what).toHaveAttribute("href", address);
    await expect(log.locator("td").nth(4)).toHaveText("Done");
  }
  // The bill itself: the manager's entry that was carried out names the
  // vendor, the number and the amount.
  await page.getByLabel("Action").selectOption({ label: "Record a bill" });
  const billed = log.filter({
    has: page.locator("span.command-phrase", {
      hasText: /^Recorded a bill$/,
    }),
    hasText: "DEMO-0003",
  });
  await expect(billed).toHaveCount(1);
  await expect(billed.locator("td").nth(1)).toHaveText(
    actorCell(MANAGER_EMAIL),
  );
  await expect(
    billed.locator("td").nth(1).locator("span.actor-email"),
  ).toHaveText(MANAGER_EMAIL);
  await expect(billed.locator("td").nth(3)).toContainText(vendor);
  await expect(billed.locator("td").nth(3)).toContainText(AMOUNT);
  await expect(billed.locator("td").nth(4)).toHaveText("Done");
});
