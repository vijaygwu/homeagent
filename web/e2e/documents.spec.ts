import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_documents.sh has written the governing documents of every
// association beside the world and recorded them. What the test expects of
// a section is read from the answer key, document-facts.jsonl, which the
// `e2e` service sees at /repo.
const MANAGER_EMAIL = "manager1@example.com";
const WORLD_DIR = "/repo/var/world/seed-1-full";

type Source = { document: string; section: string; text: string };
type Superseded = { document: string; section: string; text: string | null };
type Fact = { sources: Source[]; superseded: Superseded[] };
type KeyLine = {
  association: string;
  amendment: { fact: string; document: string } | null;
  facts: Record<string, Fact>;
};

/** One association's line of the answer key. */
function keyLine(association: string): KeyLine {
  const lines = readFileSync(`${WORLD_DIR}/document-facts.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line !== "");
  const found = lines
    .map((line): KeyLine => JSON.parse(line))
    .find((line) => line.association === association);
  expect(found, `${association} is in the answer key`).toBeTruthy();
  return found as KeyLine;
}

function associationName(key: string): string {
  const world: { associations: { key: string; name: string }[] } = JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  );
  const name = world.associations.find((entry) => entry.key === key)?.name;
  expect(name, `${key} is in world.json`).toBeTruthy();
  return name ?? "";
}

/** The one source of a fact, or the one section superseded for it. */
function only<T>(items: T[] | undefined, what: string): T {
  expect(items, what).toHaveLength(1);
  return (items as T[])[0] as T;
}

/** The left side: the list, or the hits of a search. */
function list(page: Page): Locator {
  return page.getByRole("navigation", { name: "Documents" });
}

/** The section of the shown document with that number. */
function section(page: Page, number: string): Locator {
  return page.locator(`article [id="s-${number}"]`);
}

/** Follow the name of an association of the list, and then the tab
 * "Documents". */
async function openDocuments(page: Page, name: string) {
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  // The name is the row's link into the association.
  await row.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Documents", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/documents$/);
  await expect(
    page.getByRole("heading", { name: "Documents", level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name, exact: true, level: 2 }),
  ).toBeVisible();
}

async function search(page: Page, text: string) {
  const box = page.getByLabel("Search the documents");
  await box.fill(text);
  await box.press("Enter");
}

// protects=a manager can open and search an association's documents in a real browser;
// fails_when=any step of D1-21 fails;
// no_claim=Chromium only; one association.
test("a manager opens and searches an association's documents", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const first = keyLine("assoc-001");
  const second = keyLine("assoc-002");
  const firstName = associationName("assoc-001");
  const secondName = associationName("assoc-002");
  // For seed 1 the first association has no amendment, and the second's
  // bylaws are amended in their quorum.
  expect(first.amendment).toBeNull();
  expect(second.amendment?.fact).toBe("quorum_percent");
  const grace = only(
    first.facts.late_fee_grace_days?.sources,
    "the one source of late_fee_grace_days",
  );
  expect(grace.document).toBe("assoc-001:declaration");
  const lateFee = only(
    first.facts.late_fee?.sources,
    "the one source of late_fee",
  );
  const quorum = only(
    second.facts.quorum_percent?.sources,
    "the one source of quorum_percent",
  );
  const oldQuorum = only(
    second.facts.quorum_percent?.superseded,
    "the one section superseded for quorum_percent",
  );
  expect(quorum.document).toBe("assoc-002:amendment");
  expect(oldQuorum.document).toBe("assoc-002:bylaws");
  expect(oldQuorum.section).toBe(quorum.section);

  // Sign in as a manager.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // The first association: a heading for each of its five kinds.
  await openDocuments(page, firstName);
  await expect(list(page).getByRole("heading", { level: 3 })).toHaveText([
    "Declaration",
    "Bylaws",
    "Rules and regulations",
    "Insurance summary",
    "Reserve study",
  ]);

  // Open the declaration: its title starts with "Declaration of" and names
  // the association.
  await list(page)
    .getByRole("link", { name: /^Declaration of / })
    .click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/documents\/[0-9a-f-]{36}$/,
  );
  const title = page.locator("article h3");
  await expect(title).toHaveText(/^Declaration of /);
  await expect(title).toContainText(firstName);
  const declarationTitle = (await title.textContent()) ?? "";
  // A line break in a body shows: the style sheet keeps white space.
  const body = page.locator("article .document-body").first();
  await expect(body).toBeVisible();
  expect(
    await body.evaluate((element) => getComputedStyle(element).whiteSpace),
  ).toBe("pre-wrap");
  // The section the answer key gives as the source of the grace period
  // shows that source's words.
  await expect(section(page, grace.section)).toContainText(grace.text);

  // Search for `late fee`: the first hit is in the declaration, and
  // following it shows that section in view.
  await search(page, "late fee");
  await expect(page).toHaveURL(/\?q=late\+fee$/);
  const hits = list(page).getByRole("listitem");
  await expect(hits.first()).toContainText(declarationTitle);
  await expect(hits.first().locator("mark").first()).toBeVisible();
  const link = hits.first().getByRole("link");
  const address = (await link.getAttribute("href")) ?? "";
  const number = address.split("#s-")[1] ?? "";
  expect(number).not.toBe("");
  await link.click();
  await expect(page).toHaveURL(new RegExp(`#s-${number.replace(".", "\\.")}$`));
  expect(page.url()).not.toContain("q=");
  await expect(section(page, number)).toBeInViewport();
  await expect(title).toHaveText(declarationTitle);
  // It is the section that states the late fee.
  expect(number).toBe(lateFee.section);
  await expect(section(page, number)).toContainText(lateFee.text);
  // The list is back.
  await expect(
    list(page).getByRole("heading", { name: "Bylaws", level: 3 }),
  ).toBeVisible();

  // A word that is in no document.
  await search(page, "zeppelin");
  await expect(list(page).getByText("Nothing found.")).toBeVisible();
  await expect(list(page).getByRole("listitem")).toHaveCount(0);

  // The second association, whose bylaws are amended: by the side
  // navigation, since the page has no line of links.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Associations", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations$/);
  await openDocuments(page, secondName);
  await expect(
    list(page).getByRole("heading", { name: "Amendments", level: 3 }),
  ).toBeVisible();
  await list(page)
    .getByRole("link", { name: `Bylaws of ${secondName}`, exact: true })
    .first()
    .click();
  await expect(title).toHaveText(`Bylaws of ${secondName}`);
  // The section superseded for the quorum says what replaced it, and still
  // shows the old words.
  const replaced = section(page, oldQuorum.section);
  await expect(replaced).toContainText("Replaced by");
  await expect(replaced).toContainText(oldQuorum.text ?? "");
  await expect(replaced).not.toContainText(quorum.text);
  // Following it shows the amendment's section, which holds the words of
  // the fact's source.
  await replaced
    .getByRole("link", { name: `First Amendment to Bylaws of ${secondName}` })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`#s-${quorum.section.replace(".", "\\.")}$`),
  );
  await expect(title).toHaveText(`First Amendment to Bylaws of ${secondName}`);
  const amended = section(page, quorum.section);
  await expect(amended).toBeInViewport();
  await expect(amended).toContainText(quorum.text);
  await expect(amended).not.toContainText("Replaced by");
});

// protects=C2-2: an address that names a section shows that section in view in a real browser where the document's answer arrives before the list's, as it can for a person who follows a cited section with neither reading cached;
// fails_when=the page stays at its top with the section drawn below the window's foot, as it did while the scroll was tried once, when the document arrived, and never again;
// no_claim=Chromium only; one document of one association; the order of the two answers is made by the test, which holds the list's answer back until the document's was received and the page has painted twice since: a page that had not taken the document's answer in by then would pass with the old code as well.
test("a section's address shows the section in view when the document answers before the list", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const firstName = associationName("assoc-001");

  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // The declaration's last section, which stands below the window's foot
  // while the page is at its top.
  await openDocuments(page, firstName);
  await list(page)
    .getByRole("link", { name: /^Declaration of / })
    .click();
  await expect(page).toHaveURL(
    /\/associations\/[0-9a-f-]{36}\/documents\/[0-9a-f-]{36}$/,
  );
  const sections = page.locator("article section.document-section");
  await expect(sections.first()).toBeVisible();
  const anchor = (await sections.last().getAttribute("id")) ?? "";
  expect(anchor).toMatch(/^s-\d/);
  await expect(sections.last()).not.toBeInViewport();
  const path = new URL(page.url()).pathname;
  const documentId = path.split("/").at(-1) ?? "";

  // From here the list's answer waits for the test, and the document's does
  // not.
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let held = 0;
  const listAddress = /\/api\/associations\/[0-9a-f-]{36}\/documents$/;
  await page.route(listAddress, async (route) => {
    held += 1;
    await released;
    await route.continue();
  });
  const documentAnswer = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === `/api/documents/${documentId}`,
  );
  // The address is opened as a new page is: a blank page first, so that
  // nothing read before is still held.
  await page.goto("about:blank");
  await page.goto(`${path}#${anchor}`);
  const answered = await documentAnswer;
  expect(answered.status()).toBe(200);
  await answered.finished();
  await page.evaluate(
    () =>
      new Promise<void>((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
      }),
  );
  // The document is there and the list is not: no section is drawn.
  await expect(page.getByText("Loading documents…")).toBeVisible();
  await expect(page.locator("article")).toHaveCount(0);
  expect(held).toBe(1);

  release();
  const target = section(page, anchor.slice(2));
  await expect(target).toBeInViewport();
  await expect(target).toBeFocused();
  expect(held).toBe(1);
  await page.unroute(listAddress);
});
