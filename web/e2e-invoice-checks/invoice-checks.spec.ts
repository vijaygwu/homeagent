import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import {
  type Browser,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";
import { labelOf } from "../e2e/zz-names-file";

// The check of three bills the Invoice agent read, against the real server
// (docs/specs/a1-agent-track-record.md, "The demo, and the gate"): the third
// first, whose email corrects its own amount, then the two that match.
//
// It runs alone, by `playwright.invoice-checks.config.ts`, last of all,
// after `scripts/check_invoice_checks.sh` took the three in. A check, a
// ruling and a decision are made once, so like the other browser files that
// issue commands it passes once for each database `make check` builds.
//
// Before a check it reads what the pages of the app say of the bill, and
// what the server's answers to those pages hold of it, for the association,
// the vendor, the account and the amount the agent wrote: the inbox, Work, the
// run that read the email, Track record and the Audit log. The email's own
// text is the one place where any of them may stand.
//
// It leaves two more bills of `assoc-001` to approve, and one check whose
// second ruling says that the bill in the books is not the one that counts.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const VENDOR_KEY = "vendor-002";
const FIRST = "manager1@example.com";
const SECOND = "accountant1@example.com";
const WIDE = { width: 1440, height: 960 };
const NARROW = { width: 390, height: 844 };

const LOOK_DIR = "/repo/var/look";
const SIDE_BY_SIDE = "134-invoice-check-side-by-side";
const THE_RECORD = "135-agent-track-record";
const NAMES = [SIDE_BY_SIDE, THE_RECORD];
const taken: string[] = [];

const DAY = "2025-03-10";
const WRITTEN = "1,250.00";
const CORRECTED = "1,050.00";
const ACCOUNT = "6100 Landscaping";
const THIRD = "Corrected invoice CHECK-0003";

test.use({ viewport: WIDE });
test.setTimeout(240_000);

type World = {
  associations: { key: string; name: string }[];
  vendors: { key: string; name: string; trade: string }[];
};

function names(): { association: string; vendor: string } {
  const world: World = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const association = world.associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  const vendor = world.vendors.find((entry) => entry.key === VENDOR_KEY);
  // The account the stand-in names is the vendor's trade's.
  expect(vendor?.trade).toBe("landscaping");
  return { association: association?.name ?? "", vendor: vendor?.name ?? "" };
}

async function signIn(page: Page, email: string): Promise<void> {
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/** Nothing moves sideways: the document is no wider than the window. */
async function expectFits(page: Page, where: string): Promise<void> {
  const [document, window] = await page.evaluate(() => [
    globalThis.document.documentElement.scrollWidth,
    globalThis.innerWidth,
  ]);
  expect(document, where).toBeLessThanOrEqual(window ?? 0);
}

/** What an answer of the server says of one email: the parts of it that hold
 * the email's id or its subject, or that are the line of the bills to check,
 * each without the email's own text and sender. The rest of a list is other
 * bills', which may have the same vendor or amount. */
function ofTheEmail(
  answer: string,
  id: string,
  subject: string,
  from: string,
): string {
  const parts: string[] = [];
  const walk = (value: unknown): void => {
    if (Array.isArray(value)) {
      for (const one of value) {
        walk(one);
      }
      return;
    }
    if (typeof value !== "object" || value === null) {
      return;
    }
    const held = value as Record<string, unknown>;
    const own = Object.values(held).some(
      (one) => one === id || one === subject || one === "bill_to_check",
    );
    if (own) {
      parts.push(
        JSON.stringify(held, (name, one) =>
          name === "body" || (name === "from_address" && one === from)
            ? undefined
            : one,
        ),
      );
      return;
    }
    for (const one of Object.values(held)) {
      walk(one);
    }
  };
  walk(JSON.parse(answer));
  return parts.join("\n");
}

/** The line of the email that corrects its amount is in view, inside the card
 * of the email, which scrolls by itself. */
async function expectCorrectionSeen(page: Page, where: string): Promise<void> {
  const [line, card] = await page.evaluate(() => {
    const pre = document.querySelector(".inbox-detail pre.email-body");
    const text = pre?.firstChild;
    const from = text?.textContent?.indexOf("Correction:") ?? -1;
    if (!text || from < 0) {
      throw new Error("the email has no line that corrects it");
    }
    const range = document.createRange();
    range.setStart(text, from);
    range.setEnd(text, (text.textContent ?? "").indexOf("\n", from));
    const box = document.querySelector(".inbox-detail");
    const [one, other] = [
      range.getBoundingClientRect(),
      box?.getBoundingClientRect(),
    ];
    return [
      { top: one.top, bottom: one.bottom },
      { top: other?.top ?? 0, bottom: other?.bottom ?? 0 },
    ];
  });
  expect(line?.top ?? 0, where).toBeGreaterThanOrEqual(
    Math.max(card?.top ?? 0, 0),
  );
  expect(line?.bottom ?? 0, where).toBeLessThanOrEqual(card?.bottom ?? 0);
}

/** Every button, field and list that is seen is at least 44 pixels high. */
async function expectTall(within: Locator, where: string): Promise<void> {
  const targets = within.locator(
    "button:visible, input:visible, select:visible, summary:visible",
  );
  const count = await targets.count();
  expect(count, where).toBeGreaterThan(0);
  for (let place = 0; place < count; place += 1) {
    const box = await targets.nth(place).boundingBox();
    expect(
      box?.height ?? 0,
      `${where}, target ${place}`,
    ).toBeGreaterThanOrEqual(44);
  }
}

async function photograph(page: Page, name: string): Promise<void> {
  mkdirSync(LOOK_DIR, { recursive: true });
  const path = `${LOOK_DIR}/${name}.png`;
  // An older run's file is taken away first, so that a photograph that
  // could not be written is not mistaken for one that was.
  rmSync(path, { force: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path, fullPage: true });
  expect(statSync(path).size, name).toBeGreaterThan(0);
  taken.push(name);
}

const card = (page: Page) => page.locator(".inbox-check");
const pane = (page: Page) => page.locator(".inbox-detail");
const press = (within: Locator, name: string) =>
  within.getByRole("button", { name, exact: true }).click();

async function openEmail(page: Page, subject: string): Promise<void> {
  await page.goto("/invoices?status=all");
  await page
    .locator("table.emails a.row-link", {
      hasText: new RegExp(`^${subject}$`),
    })
    .click();
  await expect(
    pane(page).getByRole("heading", { name: subject, exact: true, level: 2 }),
  ).toBeVisible();
}

/** Fills the form of a check as a person types from the email beside it. */
async function enter(page: Page, number: string, amount: string) {
  const { association, vendor } = names();
  const form = card(page);
  await form.getByLabel("Vendor").fill(vendor);
  await form.getByLabel("Invoice number").fill(number);
  await form.getByLabel("Invoice date").fill(DAY);
  await form.getByLabel("Amount").fill(amount);
  await form
    .getByRole("combobox", { name: "Association", exact: true })
    .selectOption({ label: association });
  await form
    .getByRole("combobox", { name: "Account", exact: true })
    .selectOption({ label: ACCOUNT });
  await press(form, "Compare");
}

/** A page of a second person, signed in, beside the first's. */
async function secondPerson(browser: Browser): Promise<Page> {
  const context = await browser.newContext({ viewport: WIDE });
  const page = await context.newPage();
  await signIn(page, SECOND);
  return page;
}

// protects=A1, "The demo, and the gate", and criteria 19 to 22: in the world `make check` leaves, three bills wait to be checked and no page nor any answer behind one gives the agent's amount away; the third is entered at the corrected amount, stands beside the agent's and the email's own text in one view at both sizes, is confirmed as wrong, rejected and recorded by hand from what was entered; another person rules otherwise, and the books are said to differ; the two that match are approved and rejected; and the page Track record says after each what the count is, with its bound, and that the version in use has none;
// fails_when=the association, the vendor, the account or the amount the agent wrote is in a page or an answer about a covered bill outside the email's text, the Audit log leaves an entry of one out or sends its payload, the line that corrects the amount is out of view on the small window while the two are compared or confirmed, the list lacks "To check", the two values are not both in view with the email while a ruling is confirmed, a press before Confirm sends a command, the wrong commands are sent or in another order, the form holds the agent's amount, the count or its bound differs from the spec's figures, the stand-in's count is given to the agent, a page is wider than either window, or something to press in the check is lower than 44 pixels at 390 by 844;
// no_claim=Chromium only, two sizes; the answers are the stand-in's, and nothing is said of how a real model reads the corrected invoice; the lists the form offers hold every association and vendor, and are not searched.
test("three bills are checked blind, and the track record says what that proves", async ({
  page,
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const { association, vendor } = names();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });
  await signIn(page, FIRST);
  const main = page.getByRole("main");
  const count = (place = 0) => main.locator(".record-count").nth(place);

  // 1. Track record, before any check. The version in use has none.
  await page.goto("/agents");
  await main.getByRole("link", { name: "Track record", exact: true }).click();
  await expect(page).toHaveURL(/\/agents\/record$/);
  await expect(count()).toHaveText(
    "0 bills checked. Nothing is known yet about this version of the agent.",
  );
  await expect(count(1)).toHaveText(
    "0 bills checked. Nothing is known yet about this version of the agent.",
  );
  await expect(
    main.getByRole("heading", { name: "3 to check", exact: true }),
  ).toBeVisible();
  await expect(main).toContainText(
    "Made by the demo's stand-in, which calls no AI model. It says nothing about the agent.",
  );

  // 2. Nothing gives the answer away: neither a page nor an answer behind
  // it. The third email's own row, its run, its line on Work and its entries
  // of the Audit log.
  const wrote = [association, vendor, "6100", "Landscaping", WRITTEN, "125000"];
  // The email's own sender, which every reader sees and the agent did not write.
  const from = `${vendor} <vendor-002@example.com>`;
  const expectNone = (text: string, where: string) => {
    for (const word of wrote) {
      expect(text, `${where}: ${word}`).not.toContain(word);
    }
  };
  // Each answer is taken on its way to the page, and not from the page: a
  // browser no longer holds the answer of a page that was left, and none may
  // go unread.
  const answers: { path: string; text: string }[] = [];
  const READINGS =
    /^\/api\/(invoice-emails|agent-runs|agent-track-record|work\/|audit$)/;
  await page.route(
    (url) => READINGS.test(url.pathname),
    async (route) => {
      const response = await route.fetch();
      answers.push({
        path: decodeURIComponent(new URL(route.request().url()).pathname),
        text: await response.text(),
      });
      await route.fulfill({ response });
    },
  );
  await page.goto("/agents/record");
  await expect(
    main.getByRole("heading", { name: "3 to check", exact: true }),
  ).toBeVisible();
  expectNone(
    (await main.locator(".record-todo").allTextContents()).join("\n"),
    "Track record",
  );
  await page.goto("/work");
  await expect(main.getByRole("heading", { level: 1 })).toBeVisible();
  await page.goto("/work?scope=all");
  await expect(
    main.locator("caption", { hasText: /^Bills to check\s*3$/ }),
  ).toBeVisible();
  expectNone(
    (await main
      .locator("table")
      .filter({ has: page.locator("caption", { hasText: /^Bills to check/ }) })
      .textContent()) ?? "",
    "Work",
  );
  // The run that read the email, in the list and opened.
  await page.goto("/agents");
  const run = main.locator("tbody tr").filter({ hasText: THIRD });
  await expect(run).toHaveCount(1);
  expectNone((await run.textContent()) ?? "", "the row of the run");
  await run.locator("a.row-link").click();
  await expect(page).toHaveURL(/\/agents\/invoice-coding:[0-9a-f-]{36}$/);
  const steps = main.locator("tr.step");
  await expect(steps.first()).toBeVisible();
  expectNone((await steps.allTextContents()).join("\n"), "the run");
  // The Audit log: each of the three was read and proposed, and each of the
  // six entries stands in its place with nothing of its bill.
  await page.goto("/audit");
  const later = main
    .locator("table.audit tbody tr")
    .filter({ hasText: "Shown after the check" });
  await expect(later).toHaveCount(6);
  for (const entry of await later.all()) {
    expectNone((await entry.textContent()) ?? "", "the Audit log");
    await expect(entry.locator("td").nth(3)).toHaveText(
      "Shown after the check",
    );
    await expect(entry.locator("td").nth(5)).toHaveText(
      "Shown after the check",
    );
  }
  await page.goto("/invoices");
  const row = main
    .locator("table.emails tbody tr")
    .filter({ has: page.locator("a.row-link", { hasText: THIRD }) });
  await expect(row.locator("td").nth(6)).toHaveText("To decide To check");
  for (const place of [3, 4, 5]) {
    await expect(row.locator("td").nth(place)).toHaveText("");
  }
  await openEmail(page, THIRD);
  await expect(
    card(page).getByRole("heading", {
      name: "Check this one yourself first.",
    }),
  ).toBeVisible();
  await card(page).getByLabel("Vendor").waitFor();
  const body = (await pane(page).locator("pre.email-body").textContent()) ?? "";
  expect(body).toContain(`Amount due: $${WRITTEN}`);
  expect(body).toContain(`is $${CORRECTED}, not $${WRITTEN}.`);
  const said = ((await main.textContent()) ?? "").replaceAll(body, "");
  expect(said).not.toContain(WRITTEN);
  // The form's lists hold every association and vendor: beside them, the
  // email's own card is read for the rest. Its sender wrote the name there.
  const shown = (await pane(page).textContent()) ?? "";
  expect(shown.split(from), "the email's own sender").toHaveLength(2);
  expectNone(shown.replaceAll(body, "").replace(from, ""), "the email's card");
  for (const label of ["Vendor", "Invoice number", "Invoice date", "Amount"]) {
    await expect(
      card(page).getByLabel(label, { exact: true }),
      label,
    ).toHaveValue("");
  }
  // The label of a list holds its choices too, so a list is found by name.
  for (const name of ["Association", "Account"]) {
    await expect(
      card(page).getByRole("combobox", { name, exact: true }),
      name,
    ).toHaveValue("");
  }
  const third = new URL(page.url()).pathname.split("/").at(-1) ?? "";
  await page.unrouteAll({ behavior: "wait" });
  const read = new Set<string>();
  let withheld = 0;
  for (const { path, text: answer } of answers) {
    if (path === "/api/audit") {
      const { items } = JSON.parse(answer) as {
        items: Record<string, unknown>[];
      };
      for (const entry of items.filter((one) => one.withheld === true)) {
        withheld += 1;
        for (const name of [
          "payload",
          "association_id",
          "association_name",
          "thing",
        ]) {
          expect(entry[name], `the Audit log: ${name}`).toBeNull();
        }
      }
      continue;
    }
    const own = ofTheEmail(answer, third, THIRD, from);
    if (own !== "") {
      read.add(path.replace(/[0-9a-f-]{36}$/, "id"));
      expectNone(own, path);
    }
  }
  // Each reading was made and names the email or its line, so that a search
  // that finds nothing has looked at something.
  expect(withheld).toBe(6);
  expect([...read]).toEqual(
    expect.arrayContaining([
      "/api/agent-track-record",
      "/api/work/queue",
      "/api/agent-runs",
      "/api/agent-runs/invoice-coding:id",
      "/api/invoice-emails",
      "/api/invoice-emails/id",
    ]),
  );
  for (const name of ["Approve", "Reject"]) {
    await expect(main.getByRole("button", { name, exact: true })).toHaveCount(
      0,
    );
  }

  // 3. At 390 by 844 the form fits and each target is high enough.
  await page.setViewportSize(NARROW);
  await expectFits(page, "the form of the check");
  await expectTall(card(page), "the form of the check");

  // 4. Entered from the email, on the small window: the two stand side by
  // side, and the email's text stays in view with them.
  await enter(page, "CHECK-0003", CORRECTED);
  await expect(
    card(page).getByRole("heading", { name: "You and the agent differ." }),
  ).toBeVisible();
  await expectFits(page, "the two answers");
  await expectTall(card(page), "the two answers");
  const differs = card(page).locator("tr.differs");
  await expect(differs).toHaveCount(1);
  await expect(differs.locator("td")).toHaveText([
    `$${CORRECTED}`,
    `$${WRITTEN}`,
  ]);
  await differs.scrollIntoViewIfNeeded();
  await expect(differs).toBeInViewport({ ratio: 1 });
  await expect(pane(page)).toBeInViewport({ ratio: 0.3 });
  await expectCorrectionSeen(page, "the two answers");
  const close = pane(page).getByRole("link", { name: "Close", exact: true });
  expect((await close.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(44);
  await press(card(page), "The agent's answer is wrong");
  await expect(
    card(page).getByRole("button", { name: "Confirm", exact: true }),
  ).toBeVisible();
  await expectCorrectionSeen(page, "the question");
  await press(card(page), "Go back");
  // The wide window: the card stands beside the email.
  await page.setViewportSize(WIDE);
  const [email, beside] = [
    await pane(page).boundingBox(),
    await card(page).boundingBox(),
  ];
  expect((email?.x ?? 0) + (email?.width ?? 0)).toBeLessThanOrEqual(
    beside?.x ?? 0,
  );
  await photograph(page, SIDE_BY_SIDE);

  // 5. The first press asks. Confirm rules, rejects and opens the form.
  await press(card(page), "The agent's answer is wrong");
  await expect(card(page)).toContainText(
    `Amount: you entered $${CORRECTED}. The agent wrote $${WRITTEN}.`,
  );
  await expect(card(page)).toContainText(
    "You are saying that the agent's answer is wrong. You cannot change this afterwards; another person can.",
  );
  await expect(pane(page).locator("pre.email-body")).toHaveText(body);
  expect(posted).toEqual(["check_invoice_coding"]);
  await press(card(page), "Confirm");
  const form = page.locator(".inbox-record");
  await form.getByLabel("Description").waitFor();
  await expect(form.getByLabel("Amount")).toHaveValue(CORRECTED);
  await expect(form.getByLabel("Description")).toHaveValue("");
  await form.getByLabel("Description").fill(body.split("\n")[4] ?? "");
  await press(form, "Record the bill");
  await expect(
    pane(page).getByText("Counted as wrong.", { exact: true }),
  ).toBeVisible();
  await expect(pane(page).locator("dl.recorded-bill")).toContainText(CORRECTED);
  expect(posted).toEqual([
    "check_invoice_coding",
    "settle_invoice_check",
    "reject_proposal",
    "record_vendor_invoice",
    "mark_email_recorded",
  ]);
  await expect(
    pane(page).getByText("Only another person can rule on this again."),
  ).toBeVisible();

  // One checked and one wrong: too few to say anything of the rest.
  await page.goto("/agents/record");
  await expect(count(1)).toHaveText(
    "1 bill checked. The agent had 0 right and 1 wrong. That is too few to say anything about the rest.",
  );
  await expect(main).toContainText(
    `1 bill, of $${WRITTEN}, was turned down or found wrong.`,
  );

  // 6. Another person sees it otherwise: the ruling that counts is the
  // second, and the bill in the books is then not the answer that counts.
  const other = await secondPerson(browser);
  await openEmail(other, THIRD);
  await press(pane(other), "I see it otherwise");
  await expect(card(other)).toContainText(
    `Amount: ${labelOf(FIRST)} entered $${CORRECTED}. The agent wrote $${WRITTEN}.`,
  );
  await press(card(other), "Confirm");
  await expect(
    pane(other).getByText("Counted as right.", { exact: true }),
  ).toBeVisible();
  await expect(pane(other)).toContainText(
    "The bill in the books is not the answer that now counts. Do not approve it for payment.",
  );
  await expect(pane(other).getByText("This one counts.")).toHaveCount(1);
  await other.context().close();
  await page.goto("/agents/record");
  await expect(main).toContainText(
    "1 bill in the books is not what the ruling that counts says.",
  );
  await expect(count(1)).toContainText(
    "1 bill checked. The agent had 1 right and 0 wrong.",
  );
  await expect(count(1)).toContainText("fewer than 95 in 100");

  // 7. The two that match: one approved, one rejected.
  for (const [number, decision] of [
    ["CHECK-0001", "Approve"],
    ["CHECK-0002", "Reject"],
  ] as const) {
    await openEmail(page, `Invoice ${number}`);
    await card(page).getByLabel("Vendor").waitFor();
    await enter(page, number, WRITTEN);
    await expect(
      pane(page).getByText("You and the agent agree.", { exact: true }),
    ).toBeVisible();
    await expect(pane(page).locator("dl.coding")).toContainText(association);
    await expect(pane(page).locator("dl.coding")).toContainText(vendor);
    await press(pane(page), decision);
    if (decision === "Reject") {
      await press(pane(page), "Record rejection");
    }
    await expect(
      pane(page)
        .locator("dl.email-head")
        .getByText(decision === "Approve" ? "Approved" : "Rejected", {
          exact: true,
        }),
    ).toBeVisible();
  }

  // 8. The record at the end: three checked, none wrong, and the version in
  // use still has none.
  await page.goto("/agents/record");
  await expect(count()).toHaveText(
    "0 bills checked. Nothing is known yet about this version of the agent.",
  );
  await expect(count(1)).toHaveText(
    "3 bills checked. The agent had 3 right and 0 wrong. We can be 95% sure that fewer than 64 in 100 bills like these are wrong.",
  );
  await expect(main.getByRole("heading", { name: /to check$/ })).toHaveCount(0);
  await photograph(page, THE_RECORD);
  await main
    .locator("summary", { hasText: "What became of each agent's proposals" })
    .click();
  await page.setViewportSize(NARROW);
  await expectFits(page, "the page Track record");
  await expectTall(main, "the page Track record");
  expect(taken).toEqual(NAMES);
});
