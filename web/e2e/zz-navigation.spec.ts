import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelOf } from "./zz-names-file";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// The shell of the staff's screens, through the whole app and against the
// real server (docs/specs/d1-look-of-the-screens.md, D1-1 to D1-3): a
// person moves between the places by the side navigation and between an
// association's pages by its tabs. It runs after the files that change the
// world, so that a packet exists to be opened, and issues no command.

// The eleven tabs, in order: the words of each, the end of its address and
// the heading of the page it leads to.
const TABS: [string, string, string][] = [
  ["Trial balance", "trial-balance", "Trial balance"],
  ["Bills", "bills", "Bills"],
  ["Bank", "bank", "Bank reconciliation"],
  ["Close", "close", "Close desk"],
  ["Statements", "statements", "Statements"],
  ["Board packets", "board-packets", "Board packets"],
  ["Reserve plan", "reserve-plan", "Reserve plan"],
  ["Owners", "owners", "Owners"],
  ["Documents", "documents", "Documents"],
  ["Rule sheet", "rule-sheet", "Rule sheet"],
  ["Inspections", "inspections", "Inspections"],
];

// The twelve links of the side navigation, in order: the words of each, its
// address and the heading of the page it leads to.
const PLACES: [string, string, string][] = [
  ["Today", "/today", "Today"],
  ["Work", "/work", "Work"],
  ["Associations", "/associations", "Associations"],
  ["Vendors", "/vendors", "Vendors"],
  ["Invoice inbox", "/invoices", "Invoice inbox"],
  ["Lender questionnaires", "/questionnaires", "Lender questionnaires"],
  ["Owner emails", "/owner-emails", "Owner emails"],
  ["Owner questions", "/owner-questions", "Owner questions"],
  [
    "Architectural requests",
    "/architectural-requests",
    "Architectural requests",
  ],
  ["Agents", "/agents", "Agents"],
  ["Audit log", "/audit", "Audit log"],
  ["Staff", "/staff", "Staff"],
];

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

function tabs(page: Page): Locator {
  return page.getByRole("navigation", { name: "Association", exact: true });
}

/** The words of the links of a navigation that are marked as the place a
 * person is in: a side link's label, which stands in an element of its
 * own since a count may stand beside it, and a tab's text. */
async function marked(navigation: Locator): Promise<string[]> {
  return navigation
    .locator('a[aria-current="page"]')
    .evaluateAll((links) =>
      links.map(
        (link) =>
          (link.querySelector(".place-label") ?? link).textContent ?? "",
      ),
    );
}

/** The one <h1> of the page. */
function heading(page: Page, text: string): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level: 1 });
}

// protects=a person moves through the whole staff app by the side navigation and the tabs, and always sees where they are;
// fails_when=a link of either navigation leads to another page than its words say, a tab holds another association's address, the mark is on the wrong link or on two, the tabs show where there is no association or stand inside `main`, or `main` is held to a width;
// no_claim=Chromium only; one admin, one association; how the navigation looks is judged from the photographs.
test("an admin moves by the side navigation and by the tabs of an association", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);

  // The associations: the side navigation, with the link of the
  // associations marked, and no tabs.
  await expect(heading(page, "Associations")).toBeVisible();
  await expect(side(page).getByRole("link").locator(".place-label")).toHaveText(
    PLACES.map(([words]) => words),
  );
  for (const [words, address] of PLACES) {
    await expect(
      side(page).getByRole("link", { name: words, exact: true }),
    ).toHaveAttribute("href", address);
  }
  expect(await marked(side(page))).toEqual(["Associations"]);
  await expect(tabs(page)).toHaveCount(0);
  // The side navigation is the app's header, and holds the brand, who is
  // signed in and Sign out.
  const header = page.locator("header.app-header");
  await expect(header).toHaveCount(1);
  await expect(header).toHaveClass("app-header side");
  await expect(header.locator(".brand")).toHaveText("homeagent");
  await expect(header.locator(".who")).toHaveText(labelOf("admin@example.com"));
  await expect(
    header.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeVisible();
  await expect(header.locator("nav")).toHaveCount(1);

  // Into the association, by its name on its row: the eleven tabs, each
  // with this association's address, and the first marked.
  await page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) })
    .getByRole("link", { name, exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`${under}/trial-balance$`));
  await expect(tabs(page).getByRole("link")).toHaveText(
    TABS.map(([words]) => words),
  );
  for (const [words, end] of TABS) {
    await expect(
      tabs(page).getByRole("link", { name: words, exact: true }),
    ).toHaveAttribute("href", `${under}/${end}`);
  }
  expect(await marked(side(page))).toEqual(["Associations"]);
  // The tabs stand above `main` and outside it, and outside the header.
  expect(
    await tabs(page).evaluate((nav) => {
      const main = document.querySelector("main");
      const header = document.querySelector("header.app-header");
      return {
        insideMain: main?.contains(nav),
        insideHeader: header?.contains(nav),
        beforeMain:
          main !== null &&
          Boolean(
            nav.compareDocumentPosition(main) &
              Node.DOCUMENT_POSITION_FOLLOWING,
          ),
        above:
          main !== null &&
          nav.getBoundingClientRect().bottom <=
            main.getBoundingClientRect().top,
      };
    }),
  ).toEqual({
    insideMain: false,
    insideHeader: false,
    beforeMain: true,
    above: true,
  });

  // Each tab leads to its page, and is then the one that is marked.
  for (const [words, end, title] of TABS) {
    await tabs(page).getByRole("link", { name: words, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${under}/${end}$`));
    await expect(heading(page, title)).toBeVisible();
    expect(await marked(tabs(page)), words).toEqual([words]);
    expect(await marked(side(page)), words).toEqual(["Associations"]);
    await expect(page.getByRole("main")).toHaveCount(1);
  }

  // `main` is held to no width: it is as wide as the window allows, which
  // at 1440 is far more than the 60rem it was held to.
  const width = await page.getByRole("main").evaluate((main) => ({
    held: getComputedStyle(main).maxWidth,
    is: main.getBoundingClientRect().width,
    beside: document.querySelector("header.app-header")?.getBoundingClientRect()
      .width,
  }));
  expect(width.held).toBe("none");
  expect(width.beside).toBe(252);
  expect(width.is).toBeGreaterThan(1050);

  // A packet has the tab of its list, and so has a document.
  await tabs(page)
    .getByRole("link", { name: "Board packets", exact: true })
    .click();
  await page
    .getByRole("table", { name: "Board packets" })
    .locator("tbody tr")
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(
    new RegExp(`${under}/board-packets/[0-9a-f-]{36}$`),
  );
  await expect(heading(page, name)).toBeVisible();
  expect(await marked(tabs(page))).toEqual(["Board packets"]);
  await tabs(page)
    .getByRole("link", { name: "Documents", exact: true })
    .click();
  await page
    .getByRole("navigation", { name: "Documents", exact: true })
    .getByRole("link")
    .first()
    .click();
  await expect(page).toHaveURL(new RegExp(`${under}/documents/[0-9a-f-]{36}$`));
  await expect(heading(page, "Documents")).toBeVisible();
  expect(await marked(tabs(page))).toEqual(["Documents"]);
  expect(await marked(side(page))).toEqual(["Associations"]);

  // Out by the side navigation: each of its links leads to its page, is
  // then the one marked, and there are no tabs.
  for (const [words, address, title] of [...PLACES].reverse()) {
    await side(page).getByRole("link", { name: words, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${address}$`));
    await expect(heading(page, title)).toBeVisible();
    expect(await marked(side(page)), words).toEqual([words]);
    await expect(tabs(page)).toHaveCount(0);
  }

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});
