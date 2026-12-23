import { mkdirSync, readFileSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { dayInWords, rounds, untouched } from "./inspections-rows";
import { overdueOn, waitingBills } from "./zz-due-file";
import { labelOf } from "./zz-names-file";
import {
  ASSOCIATION_NAME,
  answerPortal,
  BALANCE_SENTENCE,
  DUES_SENTENCES,
  DUES_TABLE,
  HOME_HEADING,
} from "./zz-portal-mock";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";
import { chooseVendor } from "./zz-vendor-choice";
import {
  answerVendorPortal,
  VENDOR_COMPANY_NAME,
  VENDOR_NAME,
  VENDOR_ROWS,
} from "./zz-vendor-portal-mock";
import { needingAttention } from "./zz-vendor-records-file";

// Photographs of the look (docs/specs/d1-look-of-the-screens.md, D1-13,
// and docs/specs/m2-2-work-in-view.md, W-13):
// a hundred and two screens, eighteen of them in a window of 390 by 844 (`26`,
// `27`, `32`, `36`, `37`, `41`, `46`, `47`, `55`, `61`, `66`, `67`, `71`,
// `78`, `84`, `85`, `92` and `101`), four
// under print media (`45`, `64`, `91` and `100`) and the others at 1440 by 960, written
// to var/look/ at the top
// of the repository, over what is there. The numbers `28` and `29` are
// the close desk's, which its own file writes; `30` to `33` are those of
// the association in view, `34` to `37` those of the Bills page and the
// Trial balance page (docs/specs/u2-bills-and-trial-balance.md, U2-25),
// `38` to `41` those of the one set of words
// (docs/specs/u3-one-set-of-words.md, U3-25), `42` to `47` those of
// the Bank reconciliation page and the Statements page
// (docs/specs/u6-money-pages.md, U6-25), `48` to `50` those of the
// vendors' records (docs/specs/v2-vendor-records.md, V2-32), `51` to
// `55` those of what waits first (docs/specs/u4-what-waits-first.md,
// U4-36), `56` to `61` those of rows that name the thing
// (docs/specs/u5-rows-that-name-the-thing.md, U5-28), `62` to `67`
// those of the board's monthly list
// (docs/specs/b1-the-boards-monthly-list.md, B1-26), and `68` to `71`
// those of a next step in the inbox
// (docs/specs/i2-a-next-step-in-the-inbox.md, I2-35): the form that
// records a bill by hand beside its email, the form that sets an email
// aside, a finished email, and the first of them on a telephone; and
// `72` to `79` those of when a thing is due
// (docs/specs/w1-when-it-is-due.md, W1-39): the bills with their due
// days and marks, the confirmation to pay with its column Due, the
// questionnaires with a return-by day, one of them opened with its
// contact, the form with its four new fields, Work with the first due
// days of its lines of bills, the Bills page on a telephone, and the
// form that records a bill by hand with its field Due. Those eight are
// taken with the browser's clock set, so that none changes with the day
// it is taken on. And `80` to `85` are those of names and records
// (docs/specs/n1-names-and-records.md, N1-44): the Staff page, the same
// with its form open, the Audit log by one actor, the Agents page with
// its nine cards, and the cards and the Staff page on a telephone. And
// `86` to `92` are those of who checked and what was sent
// (docs/specs/r1-who-checked-and-what-was-sent.md, R1-35): the Bank page
// of a reconciliation that is reviewed, the same page of one that is not
// with its confirmation open, the Board packets page with its two columns
// and an earlier record, the same with the form of a record open, the
// finalized questionnaire with the preparer's block and the record that it
// was sent, the same under print media, and the first of them on a
// telephone. And `93` to `101` are those of the inspections
// (docs/specs/m4-7-1-inspections.md, criterion 26): the rounds, a round
// with a photograph open, the finding form with the section's text, the
// violations, a violation open with the close form and its two pictures,
// the notice form with its draft, a letter, the same letter under print
// media, and a round on a telephone. `inspections.spec.ts` changes the
// rows of four homes, which `inspections-rows.ts` names from the world's
// files: the first by label that shows a new lawn condition in March,
// the first whose condition is still there, the first whose one
// condition is gone, and the first that is clean in both rounds. The
// homes photographed here are two it does not change, the second of
// the second kind and the second of the third, whose photographs,
// violations and letters are as the world's load made them. And `109`
// is that of where the assessments go, for an owner
// (docs/specs/m3-4-where-the-assessments-go.md, criterion 12): the page
// with a year before and a change on each line, drawn whole from the
// made-up values the owner's home is drawn from; `102` to `108` are
// other browser files' own. And `110` and `111` are those of a vendor's
// own view (docs/specs/m3-5-a-vendors-own-view.md, criterion 16): the
// vendor's page under All, drawn whole from made-up values, and the
// staff's page of a vendor with its card "Portal access", for the vendor
// `vendor-portal.spec.ts` gave a login and then disabled it. Every
// photograph is
// taken in the
// zone of Los Angeles, so that it shows a time of day as a reader there
// sees it. The look is judged
// by eye from them; no test compares pictures. Of a screen this file
// checks no more than that
// it shows its heading. Its name puts it after the files that change the
// world, so that there is a packet and an approved email to photograph,
// and it issues no command.
const LOOK_DIR = "/repo/var/look";

// The sample packet of the screens' tests. Its content answers the read of
// a packet that is written in this file, where the list of what boards
// commonly review reads one (photograph `59`).
const SAMPLE_PACKET_FILE = "/repo/web/src/pages/board-packet-v1.sample.json";

// The photographs, in the order they are taken, which is the order of
// their numbers.
const NAMES = [
  "01-sign-in",
  "02-associations",
  "03-trial-balance",
  "04-bills",
  "05-bank",
  "06-statements",
  "07-packets",
  "08-packet",
  "09-owners",
  "10-documents",
  "11-document",
  "12-audit-log",
  "13-invoice-inbox",
  "14-owner-home",
  "15-today",
  "16-work",
  "17-agents",
  "18-agent-run",
  "19-questionnaires",
  "20-questionnaire",
  "21-vendors",
  "22-vendor",
  "23-drafted-reports",
  "24-agent-run-questionnaire",
  "25-agent-run-report",
  "26-links-start",
  "27-links-end",
  "30-associations-by-waiting",
  "31-change-association",
  "32-association-header-small",
  "33-tab-after-click",
  "34-bills-confirmation",
  "35-trial-balance-entries",
  "36-bills-small",
  "37-trial-balance-small",
  "38-audit-log-outcomes",
  "39-work-proposals",
  "40-inbox-states",
  "41-audit-log-small",
  "42-bank-whole",
  "43-bank-difference",
  "44-income-statement",
  "45-balance-sheet-paper",
  "46-bank-small",
  "47-statements-small",
  "48-vendors-attention",
  "49-vendor-records",
  "50-bills-standing",
  "51-today-by-work",
  "52-inbox-list-alone",
  "53-questionnaire-form",
  "54-packet-form-version",
  "55-inbox-email-small",
  "56-work-things",
  "57-inbox-rows",
  "58-agents-detail",
  "59-packets-months",
  "60-audit-log-what",
  "61-side-counts-small",
  "62-check-register",
  "63-general-ledger",
  "64-general-ledger-paper",
  "65-board-list",
  "66-check-register-small",
  "67-board-list-small",
  "68-inbox-record-form",
  "69-inbox-set-aside",
  "70-inbox-finished",
  "71-inbox-record-small",
  "72-bills-due",
  "73-bills-pay-due",
  "74-questionnaires-return-by",
  "75-questionnaire-contact",
  "76-questionnaire-form-return-by",
  "77-work-due",
  "78-bills-due-small",
  "79-inbox-form-due",
  "80-staff",
  "81-staff-name-form",
  "82-audit-log-actor",
  "83-agents-records",
  "84-agents-records-small",
  "85-staff-small",
  "86-bank-reviewed",
  "87-bank-review-confirm",
  "88-packets-given-ratified",
  "89-packet-given-form",
  "90-answer-sheet-preparer",
  "91-answer-sheet-paper",
  "92-bank-reviewed-small",
  "93-inspection-rounds",
  "94-round-photograph",
  "95-finding-form",
  "96-violations",
  "97-violation-close-form",
  "98-notice-form-draft",
  "99-violation-letter",
  "100-violation-letter-paper",
  "101-round-photograph-small",
  // Where the assessments go, for an owner
  // (docs/specs/m3-4-where-the-assessments-go.md). `102` to `108` are
  // other browser files' own, taken after this one has run. The name is
  // written here and nowhere else in this file:
  // web/src/inspectionFiles.test.ts and web/src/ownerEmailFiles.test.ts
  // hold it to this one place.
  "109-owner-assessments",
  // A vendor's own view (docs/specs/m3-5-a-vendors-own-view.md): the
  // vendor's page under All, and the staff's page of a vendor with its
  // card "Portal access". Each name is written here and nowhere else in
  // any browser file: the same two tests hold each to this one place.
  "110-vendor-invoices",
  "111-vendor-portal-access",
];

// The last three photographs of the list, each of which the test of its
// page takes: the owner's page of where the assessments go, the vendor's
// page, and the staff's page of a vendor with its card.
const OWNER_ASSESSMENTS = NAMES[NAMES.length - 3] ?? "";
const VENDOR_INVOICES = NAMES[NAMES.length - 2] ?? "";
const VENDOR_PORTAL_ACCESS = NAMES[NAMES.length - 1] ?? "";

// The photographs this run has taken, by name.
const taken: string[] = [];

test.use({
  viewport: { width: 1440, height: 960 },
  timezoneId: "America/Los_Angeles",
});

/** Photograph the window as it is, into var/look/ under `name`. */
async function photograph(page: Page, name: string) {
  mkdirSync(LOOK_DIR, { recursive: true });
  await page.screenshot({ path: `${LOOK_DIR}/${name}.png` });
  taken.push(name);
}

/** Photograph the whole page, however long, into var/look/ under `name`:
 * the board and an association's work are longer than the window. */
async function photographWhole(page: Page, name: string) {
  mkdirSync(LOOK_DIR, { recursive: true });
  await page.screenshot({ path: `${LOOK_DIR}/${name}.png`, fullPage: true });
  taken.push(name);
}

/** Wait until the header of an association shows its name, so that no
 * photograph of a page of an association shows the header still loading. */
async function headerShows(page: Page, name: string) {
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", { name, exact: true, level: 2 }),
  ).toBeVisible();
}

/** Wait until a page holds this many pictures and each has arrived and is
 * decoded, so that no photograph shows a picture still loading. */
async function picturesShow(pictures: Locator, count: number) {
  await expect(pictures).toHaveCount(count);
  await expect
    .poll(() =>
      pictures.evaluateAll((images) =>
        images.every(
          (image) =>
            image instanceof HTMLImageElement &&
            image.complete &&
            image.naturalWidth > 0,
        ),
      ),
    )
    .toBe(true);
}

// protects=the founder can look at the staff's sign-in as it is drawn;
// fails_when=the page does not show its heading, or the photograph cannot be written;
// no_claim=how the page looks is judged by eye, not here.
test("photographs the staff's sign-in", async ({ page }) => {
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await photograph(page, "01-sign-in");
});

// protects=the founder can look at every screen of the staff app as it is drawn, with the world's data in it;
// fails_when=a screen does not show its heading, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window; a page longer than the window is photographed from its top.
test("photographs the twelve screens of the staff app", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  expect(name).toBeTruthy();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });

  // Signed in as the admin: the associations.
  await signInAsAdmin(page);
  await expect(heading("Associations")).toBeVisible();
  const under = await associationPath(page);
  await photograph(page, "02-associations");

  // The pages of `assoc-001`, each at its own address, and each once the
  // header above its tabs shows the association's name.
  await page.goto(`${under}/trial-balance`);
  await expect(heading("Trial balance")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "03-trial-balance");

  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "04-bills");

  await page.goto(`${under}/bank`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "05-bank");

  await page.goto(`${under}/statements`);
  await expect(heading("Statements")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "06-statements");

  await page.goto(`${under}/board-packets`);
  await expect(heading("Board packets")).toBeVisible();
  const packets = page.getByRole("table", { name: "Board packets" });
  await packets.waitFor();
  // The list under the table has its answers, so that the photograph
  // does not show it loading.
  await page
    .getByRole("table", { name: "What boards commonly review", exact: true })
    .waitFor();
  await headerShows(page, name);
  await photograph(page, "07-packets");

  // The packet of the list's first row: its heading is the association's
  // name, as the packet saved it.
  await packets.locator("tbody tr").first().getByRole("link").click();
  await expect(page).toHaveURL(/\/board-packets\/[0-9a-f-]{36}$/);
  await expect(heading(name)).toBeVisible();
  await headerShows(page, name);
  await photograph(page, "08-packet");

  await page.goto(`${under}/owners`);
  await expect(heading("Owners")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "09-owners");

  await page.goto(`${under}/documents`);
  await expect(heading("Documents")).toBeVisible();
  const list = page.getByRole("navigation", { name: "Documents" });
  await list.getByRole("link").first().waitFor();
  await page.locator("article h3").waitFor();
  await headerShows(page, name);
  await photograph(page, "10-documents");

  // The document of the list's first row.
  await list.getByRole("link").first().click();
  await expect(page).toHaveURL(/\/documents\/[0-9a-f-]{36}$/);
  await expect(heading("Documents")).toBeVisible();
  await page.locator("article h3").waitFor();
  await headerShows(page, name);
  await photograph(page, "11-document");

  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await photograph(page, "12-audit-log");

  // The invoice inbox, with the email whose status is Approved open, so
  // that the agent's coding shows. An approved email is finished: it is
  // found under "All", and opened by its subject, the row's link.
  await page.goto("/invoices?status=all");
  await expect(heading("Invoice inbox")).toBeVisible();
  await page
    .locator(".emails tbody tr")
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .first()
    // The subject's link, `a.row-link`: the row holds a second link, in
    // its mark of a possible duplicate.
    .locator("a.row-link")
    .click();
  await heading("Coding", 3).waitFor();
  await page.locator("dl.coding").waitFor();
  await photograph(page, "13-invoice-inbox");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at an owner's home as it is drawn;
// fails_when=the page does not show its heading, or the photograph cannot be written;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in; how the page looks is judged by eye, not here.
test("photographs an owner's home", async ({ page }) => {
  await answerPortal(page);
  await page.goto("/portal");
  await expect(
    page.getByRole("heading", { name: HOME_HEADING, exact: true }),
  ).toBeVisible();
  await page.getByText(BALANCE_SENTENCE, { exact: true }).waitFor();
  await page.getByText("Balance brought forward").waitFor();
  await photograph(page, "14-owner-home");
});

// protects=the founder can look at the board of every association, the work of one, the agents' runs and one run as they are drawn, with the world's data in them;
// fails_when=a screen does not show its heading or what it is photographed for, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one width of window; each of the four is photographed whole, however long it is.
test("photographs the four screens of the work in view", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  await signInAsAdmin(page);

  // The board of every association.
  await page.goto("/today?scope=all");
  await expect(heading("Today")).toBeVisible();
  const square = page.locator("a.square").filter({ hasText: name });
  await square.waitFor();
  await photographWhole(page, "15-today");

  // The work of `assoc-001`, by its square.
  await square.click();
  await expect(page).toHaveURL(/\/work\?association_id=[0-9a-f-]{36}$/);
  await expect(heading("Work")).toBeVisible();
  await expect(heading(name, 2)).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await photographWhole(page, "16-work");

  // The agents' runs.
  await page.goto("/agents");
  await expect(heading("Agents")).toBeVisible();
  const approved = page.locator("tbody tr").filter({
    has: page.getByRole("cell", { name: "Approved", exact: true }),
  });
  await approved.first().waitFor();
  await photographWhole(page, "17-agents");

  // The run whose outcome is Approved, with its steps and its trail.
  await approved.first().getByRole("link").click();
  await expect(page).toHaveURL(/\/agents\/invoice-coding:[0-9a-f-]{36}$/);
  await expect(heading("Trail", 3)).toBeVisible();
  await page.locator("table.run-steps tbody tr").first().waitFor();
  await photographWhole(page, "18-agent-run");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the lender questionnaires as they are drawn: the list as it opens, alone, with the button that opens the form, and a questionnaire that is open beside the list;
// fails_when=a screen does not show its heading, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window; the questionnaire that is open is the one lender-questionnaire.spec.ts finalized, so a draft that waits is not photographed.
test("photographs the lender questionnaires", async ({ page }) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);

  await page.goto("/questionnaires");
  await expect(
    page.getByRole("heading", {
      name: "Lender questionnaires",
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  const rows = page.locator(".questionnaire-table tbody tr");
  await rows.first().waitFor();
  // The page as it opens: the form waits behind its button.
  await page
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .waitFor();
  await photograph(page, "19-questionnaires");

  // The questionnaire whose status is Finalized, open beside the list. A
  // finalized one is finished: it is found under "All", and the address
  // it opens at keeps that choice.
  await page.goto("/questionnaires?status=all");
  await rows
    .filter({ has: page.getByRole("cell", { name: "Finalized", exact: true }) })
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/questionnaires\/[0-9a-f-]{36}\?status=all$/);
  await page.locator(".answer-sheet .answer").first().waitFor();
  await photograph(page, "20-questionnaire");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the list of the vendors and at one vendor's page as they are drawn, with the world's data in them;
// fails_when=a screen does not show its heading or its table, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only, at one size of window; the vendor is the one zz-vendor-choice.ts chooses from the world's files, and a page longer than the window is photographed from its top.
test("photographs the vendors and one vendor's page", async ({ page }) => {
  const made = watchRequests(page);
  const chosen = chooseVendor();
  expect(chosen.name).toBeTruthy();
  const heading = (text: string) =>
    page.getByRole("heading", { name: text, exact: true, level: 1 });

  await signInAsAdmin(page);
  await page.goto("/vendors");
  await expect(heading("Vendors")).toBeVisible();
  await page.locator("table.vendors tbody tr").first().waitFor();
  await page.getByText("No insurance requirement is set.").waitFor();
  await photograph(page, "21-vendors");

  // The vendor the helper chooses, found by its name and opened by its
  // link, with its three tables shown.
  await page.getByLabel("Search vendors").fill(chosen.name);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .locator("table.vendors")
    .getByRole("link", { name: chosen.name, exact: true })
    .click();
  await expect(page).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  await expect(heading(chosen.name)).toBeVisible();
  await page.getByRole("table", { name: "By association" }).waitFor();
  await page.getByRole("table", { name: "By month" }).waitFor();
  await page
    .getByRole("table", { name: "Bills", exact: true })
    .locator("tbody tr")
    .first()
    .waitFor();
  await photograph(page, "22-vendor");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the drafted reports of an association as they are drawn: a card for the month, with its pill, its statements and what each rests on;
// fails_when=the screen does not show its heading or a statement, the photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how the screen looks is judged by eye, not here; Chromium only, at one size of window; the draft is the one board-report.spec.ts made a packet from with a changed report, so a draft that waits, with its three ways on, is not photographed.
test("photographs the drafted reports", async ({ page }) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);

  await page.goto(`${under}/board-packets/reports`);
  await expect(
    page.getByRole("heading", {
      name: "Drafted reports",
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  await page.locator(".report-draft .report-statement").first().waitFor();
  await headerShows(page, associationName());
  await photograph(page, "23-drafted-reports");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the runs of the two newer agents as they are drawn, with the world's data in them, and at the row of links on a telephone, where it starts and where it ends (docs/specs/c1-agents-in-view-and-small-repairs.md, C1-21);
// fails_when=a run does not show its trail's heading or its steps, the board or the audit log does not show its heading at 390 by 844, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here: whether the shade at an edge of the row reads as a shade, and whether the marked link stands whole, are seen in the last two photographs alone; Chromium only; each run is photographed whole at 1440 wide, and the row of links as the window shows it; both drafts are decided by the time this runs, so a run whose proposal waits is not photographed.
test("photographs the runs of the two newer agents and the row of links", async ({
  page,
}) => {
  const made = watchRequests(page);
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  await signInAsAdmin(page);
  const runs = page.locator("table.runs tbody tr");

  // The run of the lender questionnaire agent, with its steps and its
  // trail.
  await page.goto("/agents");
  await expect(heading("Agents")).toBeVisible();
  await runs
    .filter({ hasText: "Lender questionnaire agent" })
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/agents\/questionnaire-draft:[0-9a-f-]{36}$/);
  await expect(heading("Trail", 3)).toBeVisible();
  await page.locator("table.run-steps tbody tr").first().waitFor();
  await page.locator("table.audit tbody tr").first().waitFor();
  await photographWhole(page, "24-agent-run-questionnaire");

  // The run of the board report agent.
  await page.goto("/agents");
  await runs
    .filter({ hasText: "Board report agent" })
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/agents\/board-report-draft:[0-9a-f-]{36}$/);
  await expect(heading("Trail", 3)).toBeVisible();
  await page.locator("table.run-steps tbody tr").first().waitFor();
  await page.locator("table.audit tbody tr").first().waitFor();
  await photographWhole(page, "25-agent-run-report");

  // The row of links on a telephone. On the board the row stands at its
  // start, where it goes on to the right; on the audit log one link short
  // of its end, where it goes on both ways. The row at its end, with
  // nothing more to the right, is in `85-staff-small`.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/today");
  await expect(heading("Today")).toBeVisible();
  await page.locator("a.square").first().waitFor();
  await photograph(page, "26-links-start");

  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await page.locator("tbody tr").first().waitFor();
  await photograph(page, "27-links-end");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=the founder can look at the association in view as it is drawn, with the world's data in it: the list sorted by what waits, the list reached from an association's page with a search in it, the header on a telephone, and a tab after a click and a key (docs/specs/u1-the-association-in-view.md, U1-21);
// fails_when=the list does not put `assoc-001` first after a press on Waiting, Change association does not lead from the Bank page to the list with its sentence, "boone" does not leave one row, the header does not show the association's name before a photograph, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here: whether the header reads well at 390 by 844 and whether a box stands around the clicked tab are seen in the photographs alone; Chromium only; the window is photographed as it is, from the page's top.
test("photographs the association in view", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string) =>
    page.getByRole("heading", { name: text, exact: true, level: 1 });
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const rows = page.locator("table.associations tbody tr");

  // The list after a press on Waiting: the association that has work
  // stands first.
  await page.getByRole("button", { name: "Waiting", exact: true }).click();
  await expect(page).toHaveURL(/\/associations\?sort=waiting&dir=desc$/);
  await expect(rows.first()).toContainText(name);
  await photograph(page, "30-associations-by-waiting");

  // The list reached by Change association from the Bank page of
  // `assoc-001`, with "boone" in the search.
  await page.goto(`${under}/bank`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await headerShows(page, name);
  await page
    .getByRole("link", { name: "Change association", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\?tab=bank$/);
  await expect(
    page.getByText("Choose an association to open its Bank page."),
  ).toBeVisible();
  await page.getByLabel("Search associations").fill("boone");
  await expect(rows).toHaveCount(1);
  await photograph(page, "31-change-association");

  // The header on a telephone, on that Bank page.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${under}/bank`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, name);
  await photograph(page, "32-association-header-small");

  // The Statements page after a click on its tab and a press of Shift,
  // which is a modifier key as a screenshot's keys are.
  await page.setViewportSize({ width: 1440, height: 960 });
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Statements", exact: true })
    .click();
  await expect(heading("Statements")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, name);
  await page.keyboard.press("Shift");
  await photograph(page, "33-tab-after-click");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U2-25: the founder can look at the confirmation before bills are paid, with what the cash account holds, at an account of the trial balance opened to its entries, and at both pages on a telephone, as they are drawn with the world's data in them;
// fails_when=the confirmation does not show its heading, its two bills or the card of the cash account, the entries of Operating cash are not fifty or the account's name is not marked as open, a page does not show its heading at 390 by 844, the header does not show the association's name before a photograph, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only; the first two are photographed whole at 1440 wide and the last two as the window shows them; nothing is paid: the confirmation is cancelled.
test("photographs the confirmation, an account's entries and the two pages on a telephone", async ({
  page,
}) => {
  const made = watchRequests(page);
  const association = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The confirmation to pay the two approved bills due first, with a day
  // of March 2025 chosen and the balance shown.
  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  const approved = page.locator("table.bills tbody tr").filter({
    has: page.locator(".pill", { hasText: /^To pay$/ }),
  });
  await approved.first().waitFor();
  await approved.nth(0).getByRole("checkbox").check();
  await approved.nth(1).getByRole("checkbox").check();
  await page.getByRole("button", { name: "Pay 2 bills", exact: true }).click();
  const paying = page.locator("section.confirmation");
  await expect(
    paying.getByRole("heading", { name: "Pay 2 bills", exact: true }),
  ).toBeVisible();
  await expect(paying.locator("table.confirmation-bills tbody tr")).toHaveCount(
    2,
  );
  await paying.getByLabel("Paid on").fill("2025-03-14");
  await paying.getByLabel("First check number").fill("3001");
  await expect(
    paying
      .locator(".cash-card")
      .getByRole("heading", { name: "Operating cash" }),
  ).toBeVisible();
  await expect(
    paying.getByText("Balance in the books on Mar 14, 2025", { exact: true }),
  ).toBeVisible();
  await headerShows(page, association);
  await photographWhole(page, "34-bills-confirmation");
  // Nothing is paid: Cancel brings the list back.
  await paying.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(paying).toHaveCount(0);
  await expect(page.locator("table.bills")).toBeVisible();

  // February 2025 with Operating cash open on its first fifty entries.
  await page.goto(`${under}/trial-balance?period=2025-02`);
  await expect(heading("Trial balance")).toBeVisible();
  const operatingCash = page.getByRole("button", {
    name: "Operating cash",
    exact: true,
  });
  await operatingCash.click();
  await expect(operatingCash).toHaveAttribute("aria-expanded", "true");
  const entries = page.getByRole("table", {
    name: "Entries of 1000 Operating cash",
  });
  await expect(entries.locator("tbody tr")).toHaveCount(50);
  await headerShows(page, association);
  await photographWhole(page, "35-trial-balance-entries");

  // Both pages on a telephone, as the window shows them.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  await page.locator("table.bills tbody tr").first().waitFor();
  await headerShows(page, association);
  await photograph(page, "36-bills-small");

  await page.goto(`${under}/trial-balance?period=2025-02`);
  await expect(heading("Trial balance")).toBeVisible();
  await page.getByRole("table").first().waitFor();
  await headerShows(page, association);
  await photograph(page, "37-trial-balance-small");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// What the three stubbed pages of the one set of words are answered with:
// made-up values, written here. No name, address or number is a real one.
const STUB_ASSOCIATION = "01960000-0000-7000-8000-0000000000a1";
const STUB_ID = (number: number) =>
  `01960000-0000-7000-8000-${String(number).padStart(12, "0")}`;

// A thing and its target, in the shape the queue and the log send one:
// null for what it has not.
const stubThingTarget = (
  page: string,
  fields: Record<string, string> = {},
) => ({
  page,
  association_id: null,
  period: null,
  bank_account_id: null,
  packet_id: null,
  questionnaire_id: null,
  email_id: null,
  vendor_id: null,
  document_id: null,
  ...fields,
});
const stubThing = (kind: string, fields: Record<string, unknown> = {}) => ({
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
});
// What each of the seven entries below touched, in their order: three
// with a target, a packet, a questionnaire and a bank account's month,
// three bills, which have no page of their own, and nothing for the call
// that was refused as not valid.
const STUB_ENTRY_THINGS = [
  stubThing("packet", {
    period: "2025-02",
    version: 3,
    target: stubThingTarget("board-packet", {
      association_id: STUB_ASSOCIATION,
      packet_id: STUB_ID(501),
    }),
  }),
  stubThing("bill", {
    name: "Greenway Landscaping",
    invoice_number: "GW-1002",
    amount_cents: 125000,
  }),
  stubThing("bill", {
    name: "Harbor Plumbing",
    invoice_number: "HP-0417",
    amount_cents: 486000,
  }),
  stubThing("questionnaire", {
    name: "Fernhill Home Loans",
    home: "0204",
    target: stubThingTarget("questionnaire", {
      questionnaire_id: STUB_ID(301),
    }),
  }),
  stubThing("bill", {
    name: "Greenway Landscaping",
    invoice_number: "GW-1003",
    amount_cents: 31250,
  }),
  null,
  stubThing("bank_month", {
    name: "Operating account",
    period: "2025-03",
    target: stubThingTarget("bank", {
      association_id: STUB_ASSOCIATION,
      bank_account_id: STUB_ID(302),
      period: "2025-03",
    }),
  }),
];

// One entry of the log for each of the seven ways a call ends, newest
// first, a minute apart on the evening of one day in Los Angeles.
const STUB_ENTRIES = [
  ["executed", "make_board_packet", "manager@example.com", "staff"],
  ["proposed", "record_vendor_invoice", "Invoice agent", "agent"],
  ["held_over_cap", "pay_vendor_bill", "Payments agent", "agent"],
  [
    "blocked_off",
    "finalize_lender_questionnaire",
    "Lender questionnaire agent",
    "agent",
  ],
  ["denied_permission", "approve_vendor_bill", "viewer@example.com", "staff"],
  [
    "rejected_invalid",
    "record_owner_payment",
    "accountant@example.com",
    "staff",
  ],
  ["failed", "reconcile_bank_account", "system", "system"],
].map(([outcome, command, actor, type], place) => ({
  id: STUB_ID(100 + place),
  occurred_at: `2026-12-02T02:${String(40 - place).padStart(2, "0")}:07.000000Z`,
  association_id: place === 6 ? null : STUB_ASSOCIATION,
  association_name: place === 6 ? null : "Alder Homeowners Association",
  actor_type: type,
  actor_id: type === "system" ? null : STUB_ID(200 + place),
  actor_label: actor,
  command_name: command,
  payload: {},
  outcome,
  proposal_id: null,
  error_code: null,
  error_detail: null,
  thing: STUB_ENTRY_THINGS[place],
  withheld: false,
}));

const stubTarget = (page: string, fields: Record<string, string> = {}) => ({
  page,
  association_id: null,
  period: null,
  bank_account_id: null,
  status: null,
  questionnaire_id: null,
  email_id: null,
  ...fields,
});
const stubItem = (fields: Record<string, unknown>) => ({
  association: {
    id: STUB_ASSOCIATION,
    name: "Alder Homeowners Association",
  },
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
});
// A second made-up association, for a second line of bills.
const STUB_SECOND = {
  id: STUB_ID(303),
  name: "Birch Hollow Condominiums",
};
// Items of all seven kinds, three proposals among them, in the shape the
// queue sends: a target holds what its address needs, and the bills of a
// state are one line for each association, with how many and what they
// come to. The three proposals hold no thing: `56` shows proposals with
// theirs.
const STUB_WORK: Record<string, Record<string, unknown>[]> = {
  proposal: [
    stubItem({
      date: "2025-03-12",
      title: "record_vendor_invoice",
      agent: "Invoice agent",
      target: stubTarget("invoices", { email_id: STUB_ID(401) }),
    }),
    stubItem({
      date: "2025-03-11",
      title: "finalize_lender_questionnaire",
      agent: "Lender questionnaire agent",
      target: stubTarget("questionnaire", { questionnaire_id: STUB_ID(301) }),
    }),
    stubItem({
      date: "2025-03-10",
      title: "make_board_packet",
      agent: "Board report agent",
      target: stubTarget("board-reports", {
        association_id: STUB_ASSOCIATION,
        period: "2025-02",
      }),
    }),
  ],
  invoice_email: [
    stubItem({
      association: null,
      title: "Invoice for the pool service",
      reason: "no association has the name on the Bill to line",
      target: stubTarget("invoices", { email_id: STUB_ID(400) }),
    }),
    stubItem({
      association: null,
      title: "Statement of account",
      target: stubTarget("invoices", { email_id: STUB_ID(402) }),
    }),
  ],
  bill_to_approve: [
    stubItem({
      date: null,
      count: 1,
      total_cents: 125000,
      due: "2025-04-09",
      target: stubTarget("bills", {
        association_id: STUB_ASSOCIATION,
        status: "open",
      }),
    }),
  ],
  bill_to_pay: [
    stubItem({
      date: null,
      count: 24,
      total_cents: 3786486,
      due: "2025-03-04",
      target: stubTarget("bills", {
        association_id: STUB_ASSOCIATION,
        status: "approved",
      }),
    }),
    stubItem({
      association: STUB_SECOND,
      date: null,
      count: 7,
      total_cents: 912050,
      due: "2025-03-11",
      target: stubTarget("bills", {
        association_id: STUB_SECOND.id,
        status: "approved",
      }),
    }),
  ],
  bank_to_reconcile: [
    stubItem({
      date: "2025-03-01",
      title: "Operating account",
      period: "2025-03",
      reconciliation: "stale",
      target: stubTarget("bank", {
        association_id: STUB_ASSOCIATION,
        period: "2025-03",
        bank_account_id: STUB_ID(302),
      }),
    }),
  ],
  month_to_close: [
    stubItem({
      date: "2025-03-01",
      period: "2025-03",
      target: stubTarget("trial-balance", {
        association_id: STUB_ASSOCIATION,
        period: "2025-03",
      }),
    }),
  ],
  packet_to_make: [
    stubItem({
      date: "2025-02-01",
      period: "2025-02",
      target: stubTarget("board-packets", {
        association_id: STUB_ASSOCIATION,
        period: "2025-02",
      }),
    }),
  ],
};

// What the agent found in an email whose coding named a proposal, and
// nothing for an email with none.
const stubFound = (vendor: string, amount_cents: number) => ({
  association: { id: STUB_ASSOCIATION, name: "Alder Homeowners Association" },
  vendor: { id: STUB_ID(601), name: vendor },
  amount_cents,
  reason: null,
});
const STUB_NOT_FOUND = {
  association: null,
  vendor: null,
  amount_cents: null,
  reason: null,
};
// One email of each of the seven states: a new one with nothing, the
// proposed, the approved and the rejected one with what the agent found,
// the one that needs a person with its reason, one a person recorded by
// hand with what its bill holds, and one a person set aside with nothing.
// The proposed one and the rejected one name each other as a possible
// duplicate: the first waits, and its mark stands on the amber ground;
// the second is finished, and its mark is quiet.
const STUB_EMAILS = [
  ["new", "Invoice for the pool service", STUB_NOT_FOUND],
  ["proposed", "Invoice GW-1002", stubFound("Greenway Landscaping", 125000)],
  [
    "needs_person",
    "Statement of account",
    { ...STUB_NOT_FOUND, reason: "the sender is not a vendor on file" },
  ],
  ["approved", "Invoice HP-0417", stubFound("Harbor Plumbing", 486000)],
  [
    "rejected",
    "A second copy of an invoice",
    stubFound("Greenway Landscaping", 125000),
  ],
  [
    "recorded_by_hand",
    "Invoice LK-2210",
    stubFound("Lakeside Electric", 98000),
  ],
  ["set_aside", "Your newsletter for March", STUB_NOT_FOUND],
].map(([status, subject, found], place, all) => {
  // The other email of the pair, for the second and the fifth.
  const other = place === 1 ? 4 : place === 4 ? 1 : undefined;
  const [otherStatus, otherSubject] =
    other === undefined ? [] : (all[other] ?? []);
  return {
    id: STUB_ID(400 + place),
    from_address: "billing@example.com",
    subject,
    received_date: `2025-03-1${place}`,
    status,
    ...(found as Record<string, unknown>),
    to_check: false,
    possible_duplicates:
      other === undefined
        ? []
        : [
            {
              id: STUB_ID(400 + other),
              received_date: `2025-03-1${other}`,
              subject: otherSubject,
              status: otherStatus,
            },
          ],
  };
});

/**
 * Answer one reading of a page from a body written here. Any other request
 * the page makes goes to the server as it is. The answer is given to a GET
 * of exactly that path, whatever it asks for after the path.
 */
async function answer(page: Page, path: string, body: unknown) {
  await page.route(
    (url) => url.pathname === path,
    async (route) => {
      if (route.request().method() !== "GET") {
        await route.fulfill({ status: 500, body: "not answered" });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    },
  );
}

// protects=U3-25: the founder can look at every way a call ends, the red ones among them, at a card of proposals in words, at the five states of an email, and at the Audit log on a telephone, as they are drawn for a reader in Los Angeles;
// fails_when=one of the four does not show its heading or what it is photographed for, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. The first three are drawn from answers written in this file, made-up values that no world holds: the world after `make check` has no refused call and no proposal that waits. The fourth is the world's own log.
test("photographs the outcomes, the proposals, the states of an email and the Audit log on a telephone", async ({
  page,
}) => {
  const made = watchRequests(page);
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  await signInAsAdmin(page);

  // The Audit log, with its one reading answered here: seven entries, one
  // of each outcome, four of them red.
  await answer(page, "/api/audit", { items: STUB_ENTRIES, next_cursor: null });
  await answer(page, "/api/audit/actors", { items: [] });
  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(7);
  await expect(main.locator("table.audit .pill")).toHaveText([
    "Done",
    "Proposed",
    "Held: over the spend cap",
    "Refused: turned off for agents",
    "Refused: not allowed",
    "Refused: not valid",
    "Failed",
  ]);
  await expect(main.locator("table.audit .pill.red")).toHaveCount(4);
  await expect(main.locator("table.audit tbody time").first()).toHaveText(
    "Dec 1, 2026, 6:40:07 PM PST",
  );
  await photograph(page, "38-audit-log-outcomes");

  // Work, with its one reading answered here: items of all seven kinds,
  // three proposals among them.
  await answer(page, "/api/work/queue", {
    scope: "all",
    association: null,
    kinds: Object.entries(STUB_WORK).map(([kind, items]) => ({
      kind,
      // What the items stand for: a line of bills is several.
      count: items.reduce((sum, one) => sum + Number(one.count), 0),
      items,
    })),
  });
  await page.goto("/work?scope=all");
  await expect(heading("Work")).toBeVisible();
  await expect(main.locator(".table-card caption")).toHaveCount(7);
  await expect(main.locator(".table-card").first().locator("th")).toHaveText([
    "Record a bill",
    "Finalize a lender questionnaire",
    "Make a board packet",
  ]);
  await photographWhole(page, "39-work-proposals");

  // The invoice inbox, with its list answered here: one email of each of
  // the seven states.
  await answer(page, "/api/invoice-emails", {
    items: STUB_EMAILS,
    next_cursor: null,
  });
  // Every email is asked for: four of the seven are finished, the
  // approved one, the rejected one, and the two a person finished.
  await page.goto("/invoices?status=all");
  await expect(heading("Invoice inbox")).toBeVisible();
  await expect(main.locator("table.emails tbody .pill")).toHaveText([
    "New",
    "To decide",
    "Needs a person",
    "Approved",
    "Rejected",
    "Recorded by hand",
    "Set aside",
  ]);
  // The pair names each other: the mark of the one that waits, and the
  // quiet mark of the one that is finished.
  await expect(main.locator("table.emails p.row-duplicate")).toHaveCount(2);
  await expect(main.locator("table.emails p.row-duplicate.quiet")).toHaveCount(
    1,
  );
  await photograph(page, "40-inbox-states");

  // The Audit log of the world, on a telephone: its own reading, from the
  // server, now that nothing is answered here any more.
  await page.unrouteAll({ behavior: "wait" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await main.locator("table.audit tbody tr").first().waitFor();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(50);
  await photograph(page, "41-audit-log-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// A month of one bank account that nobody has reconciled, made up for
// photograph `43`: the bank has paid a check and taken a fee that the
// books do not hold, so two of its six lines are not matched and the bank
// stands 1,309.50 below the books; one deposit is in transit and two
// payments are outstanding. The statement adds up, each total is the sum
// of its items, and the difference is the closing balance, plus the
// deposits in transit, less the outstanding payments, less the balance in
// the books, as the server's own answer holds it.
const UNRECONCILED_MONTH = {
  bank_account: {
    id: "01960000-0000-7000-8000-0000000000b1",
    name: "Operating account",
  },
  association: {
    id: "01960000-0000-7000-8000-0000000000a1",
    name: "Alder Homeowners Association",
  },
  period: {
    label: "2025-03",
    first_day: "2025-03-01",
    last_day: "2025-03-31",
    status: "open",
    closed_at: null,
  },
  statement: {
    opening_balance_cents: 25_000_000,
    closing_balance_cents: 22_507_305,
    lines: [
      {
        line_no: 1,
        posted_date: "2025-03-03",
        kind: "deposit",
        direction: "in",
        amount_cents: 416_400,
        reference: "DEP-ach-2025-03-02",
        description: "Deposit of ach payments received 2025-03-02",
        matched: true,
      },
      {
        line_no: 2,
        posted_date: "2025-03-07",
        kind: "check",
        direction: "out",
        amount_cents: 231_045,
        reference: "1031",
        description: "Check 1031",
        matched: true,
      },
      {
        line_no: 3,
        posted_date: "2025-03-12",
        kind: "ach",
        direction: "out",
        amount_cents: 187_500,
        reference: "ACH-000041",
        description: "ACH payment ACH-000041",
        matched: true,
      },
      {
        line_no: 4,
        posted_date: "2025-03-18",
        kind: "check",
        direction: "out",
        amount_cents: 128_450,
        reference: "1034",
        description: "Check 1034",
        matched: false,
      },
      {
        line_no: 5,
        posted_date: "2025-03-25",
        kind: "transfer",
        direction: "out",
        amount_cents: 2_359_600,
        reference: "TRF-2025-03",
        description: "Transfer to reserve account",
        matched: true,
      },
      {
        line_no: 6,
        posted_date: "2025-03-31",
        kind: "fee",
        direction: "out",
        amount_cents: 2_500,
        reference: "FEE-2025-03",
        description: "Monthly service fee",
        matched: false,
      },
    ],
  },
  ledger_balance_cents: 22_518_961,
  deposits_in_transit: {
    total_cents: 69_400,
    items: [
      {
        entry_date: "2025-03-29",
        memo: "Payment received",
        amount_cents: 69_400,
      },
    ],
  },
  outstanding_payments: {
    total_cents: 188_694,
    items: [
      {
        entry_date: "2025-03-14",
        memo: "Payment of invoice INV-vendor-042-00004",
        amount_cents: 106_991,
      },
      {
        entry_date: "2025-03-28",
        memo: "Payment of invoice INV-vendor-055-00003",
        amount_cents: 81_703,
      },
    ],
  },
  difference_cents: -130_950,
  reconciliation: null,
  // No reconciliation, so nobody to name and no review
  // (docs/specs/r1-who-checked-and-what-was-sent.md).
  review: null,
};

// protects=U6-25: the founder can look at the two money pages as they are drawn, with the world's data in them: the Bank page whole, with its sum, its lists and its statement; the same page for a month that does not reconcile, with every list filled and a difference below zero; the income statement whole; the balance sheet as it prints; and both pages on a telephone;
// fails_when=a page does not show its heading, its sum, its statement's proof or its table, the made-up month does not show its two unmatched lines and its difference in parentheses, the answer made up for it does not hold the server's identity or its statement does not add up, the balance sheet's title is shown under print media, the header does not show the association's name before a photograph, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here: whether the single and the double rule show, and whether a figure in parentheses stands in line, are seen in the photographs; Chromium only; `42` to `45` are photographed whole at 1440 wide and `46` and `47` as the window shows them; for `43` the reconciliation's request is answered by the test itself with made-up values, and no month of the world is touched.
test("photographs the two money pages", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const sum = page.getByRole("table", { name: "Reconciliation", exact: true });
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The whole Bank page of the operating account for February 2025.
  await page.goto(`${under}/bank?period=2025-02`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(sum).toBeVisible();
  await expect(page.locator(".proof")).toBeVisible();
  await headerShows(page, name);
  await photographWhole(page, "42-bank-whole");

  // The same page for a month that does not reconcile, with the
  // reconciliation's request answered here. The answer holds the server's
  // identity, and its statement adds up.
  const month = UNRECONCILED_MONTH;
  const lines = month.statement.lines;
  const moved = (direction: string) =>
    lines
      .filter((line) => line.direction === direction)
      .reduce((total, line) => total + line.amount_cents, 0);
  expect(
    month.statement.opening_balance_cents + moved("in") - moved("out"),
  ).toBe(month.statement.closing_balance_cents);
  expect(
    month.statement.closing_balance_cents +
      month.deposits_in_transit.total_cents -
      month.outstanding_payments.total_cents -
      month.ledger_balance_cents,
  ).toBe(month.difference_cents);
  for (const list of [month.deposits_in_transit, month.outstanding_payments]) {
    expect(
      list.items.reduce((total, item) => total + item.amount_cents, 0),
    ).toBe(list.total_cents);
  }
  const answered =
    /\/api\/bank-accounts\/[0-9a-f-]{36}\/reconciliation\?period=2025-03$/;
  await page.route(answered, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(month),
    }),
  );
  await page.goto(`${under}/bank?period=2025-03`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(page.getByText("Not reconciled", { exact: true })).toBeVisible();
  await expect(sum.locator("tr td.number").last()).toHaveText("(1,309.50)");
  await expect(
    page
      .getByRole("table", { name: "Bank lines not matched", exact: true })
      .locator("tbody tr"),
  ).toHaveCount(2);
  await expect(page.locator(".proof")).toBeVisible();
  await headerShows(page, name);
  await photographWhole(page, "43-bank-difference");
  await page.unroute(answered);

  // The whole Statements page on the tab of the income statement.
  await page.goto(`${under}/statements?period=2025-02&view=income-statement`);
  await expect(heading("Income statement", 2)).toBeVisible();
  await page
    .getByRole("table", { name: "Reserve fund", exact: true })
    .waitFor();
  await headerShows(page, name);
  await photographWhole(page, "44-income-statement");

  // The balance sheet under print media: the association's name, the
  // statement's heading with its lines, and its table.
  await page.goto(`${under}/statements?period=2025-02&view=balance-sheet`);
  await page
    .getByRole("table", { name: "Balance sheet", exact: true })
    .waitFor();
  await headerShows(page, name);
  await page.emulateMedia({ media: "print" });
  await expect(heading("Balance sheet", 2)).toBeVisible();
  await expect(page.getByRole("main").locator("h1")).toBeHidden();
  await photographWhole(page, "45-balance-sheet-paper");
  await page.emulateMedia({ media: "screen" });

  // Both pages on a telephone, as the window shows them.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${under}/bank?period=2025-02`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(sum).toBeVisible();
  await headerShows(page, name);
  await photograph(page, "46-bank-small");

  await page.goto(`${under}/statements?period=2025-02`);
  await expect(heading("Statements")).toBeVisible();
  await page
    .getByRole("table", { name: "Balance sheet", exact: true })
    .waitFor();
  await headerShows(page, name);
  await photograph(page, "47-statements-small");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=V2-32 of docs/specs/v2-vendor-records.md: the founder can look at the vendors' records as they are drawn, with the world's data in them: the list under "Needs attention" as of a stated day, the page of the vendor whose insurance has expired, with its standing, its three cards of what is on file and its year's payments, and the bills of `assoc-001` with the row that carries a mark;
// fails_when=a page does not show its heading, the list does not show its five rows, the vendor's page does not show its standing or its year's table, no row of the bills carries a mark, the header does not show the association's name before the photograph of its bills, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only; `48` is photographed as the window shows it and `49` and `50` whole, at 1440 wide. The first two ask for their day in the address, and the mark of the third is the same on any day, so none depends on the day or the zone the file runs in.
test("photographs the vendors' records", async ({ page }) => {
  const made = watchRequests(page);
  const day = "2026-12-15";
  const expired = needingAttention(day).find(
    (vendor) => vendor.state === "insurance_expired",
  );
  expect(expired, "a vendor with expired insurance").toBeDefined();
  const heading = (text: string) =>
    page.getByRole("heading", { name: text, exact: true, level: 1 });
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The list under "Needs attention" as of the stated day.
  await page.goto(`/vendors?on=${day}&show=attention`);
  await expect(heading("Vendors")).toBeVisible();
  await expect(page.locator("table.vendors tbody tr")).toHaveCount(5);
  await page.getByText("No insurance requirement is set.").waitFor();
  await photograph(page, "48-vendors-attention");

  // The page of the vendor with expired insurance, as of that day.
  await page
    .locator("table.vendors tbody tr")
    .getByRole("link", { name: expired?.name ?? "", exact: true })
    .click();
  await expect(heading(expired?.name ?? "")).toBeVisible();
  await expect(page.locator("p.vendor-status .pill")).toHaveText([
    "Insurance expired",
  ]);
  await page
    .getByRole("table", { name: "Payments by year", exact: true })
    .waitFor();
  await page.getByRole("table", { name: "Bills", exact: true }).waitFor();
  await photographWhole(page, "49-vendor-records");

  // The bills of `assoc-001`, with the row that carries a mark.
  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  await expect(
    page.locator("table.bills td .row-link + .pill").first(),
  ).toHaveText("No tax form on file");
  await headerShows(page, associationName());
  await photographWhole(page, "50-bills-standing");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// The board of a made-up company, for photograph `51`: totals of all seven
// kinds, three associations with work, two with nothing waiting and six
// with no books. Each total is the sum of that kind over the squares and
// the three items of no association, a proposal and two invoice emails.
const stubSquare = (
  number: number,
  name: string,
  state: "waiting" | "clear" | "no_books",
  fields: Record<string, unknown> = {},
) => ({
  association_id: STUB_ID(500 + number),
  name,
  mine: false,
  state,
  waiting: 0,
  kinds: {},
  closed_through: state === "no_books" ? null : "2025-02",
  ...fields,
});
const STUB_BOARD = {
  scope: "all",
  unplaced: 3,
  totals: {
    proposal: 4,
    invoice_email: 2,
    bill_to_approve: 3,
    bill_to_pay: 31,
    bank_to_reconcile: 2,
    month_to_close: 1,
    packet_to_make: 1,
  },
  // By name, as the server sends them: the page puts the most work first.
  items: [
    stubSquare(1, "Alder Homeowners Association", "waiting", {
      mine: true,
      waiting: 28,
      kinds: {
        proposal: 2,
        bill_to_approve: 1,
        bill_to_pay: 24,
        bank_to_reconcile: 1,
      },
    }),
    stubSquare(2, "Birch Hollow Condominiums", "waiting", {
      waiting: 2,
      kinds: { bank_to_reconcile: 1, packet_to_make: 1 },
      closed_through: "2025-03",
    }),
    stubSquare(3, "Cedar Court Townhomes", "waiting", {
      waiting: 11,
      kinds: {
        proposal: 1,
        bill_to_approve: 2,
        bill_to_pay: 7,
        month_to_close: 1,
      },
      closed_through: "2025-01",
    }),
    stubSquare(4, "Dogwood Park Association", "clear"),
    stubSquare(5, "Elm Grove Condominiums", "clear", { mine: true }),
    stubSquare(6, "Fern Hill Homeowners Association", "no_books"),
    stubSquare(7, "Garnet Ridge Townhomes", "no_books"),
    stubSquare(8, "Hazel Run Condominiums", "no_books"),
    stubSquare(9, "Iris Meadow Association", "no_books"),
    stubSquare(10, "Juniper Flats Homeowners Association", "no_books"),
    stubSquare(11, "Kestrel Point Condominiums", "no_books"),
  ],
};

// protects=U4-36: the founder can look at what waits first as it is drawn: Today led by its work, with its three groups and the one with no books opened; the inbox as it opens, the list alone at the full width; the questionnaires with their form open; the Board packets page with its form open and the sentence of the version; and an email open at its own address on a telephone, before its list;
// fails_when=a page does not show its heading or what it is photographed for, Today does not hold its seven totals or its eleven squares once the last group is opened, the inbox draws a pane with no email open, a form does not open by its button, the packets' form does not say which version it would make, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. `51` is drawn from an answer written in this file, made-up values that no world holds: the world after `make check` has one association with work and none with nothing waiting. The other four are the world's own, and neither form is sent.
test("photographs what waits first: Today by its work, the inbox alone, the two forms and an email on a telephone", async ({
  page,
}) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // Today, with its one reading answered here: what waits by kind, the
  // three groups, and the associations with no books shown.
  await answer(page, "/api/work/board", STUB_BOARD);
  await page.goto("/today?scope=all");
  await expect(heading("Today")).toBeVisible();
  await expect(
    main
      .getByRole("list", { name: "What waits", exact: true })
      .getByRole("link"),
  ).toHaveCount(7);
  await expect(main.locator(".board-group")).toHaveCount(3);
  await main.getByRole("button", { name: "Show them", exact: true }).click();
  await expect(main.locator(".board .square")).toHaveCount(11);
  await expect(main.locator(".board a.square")).toHaveCount(3);
  await photographWhole(page, "51-today-by-work");
  await page.unrouteAll({ behavior: "wait" });

  // The inbox of the world as it opens: the list alone, at the full width.
  await page.goto("/invoices");
  await expect(heading("Invoice inbox")).toBeVisible();
  const emails = main.locator("table.emails tbody tr");
  await emails.first().waitFor();
  await expect(main.locator(".inbox-detail")).toHaveCount(0);
  await photograph(page, "52-inbox-list-alone");
  const email =
    (await emails.first().getByRole("link").getAttribute("href")) ?? "";
  expect(email).toMatch(/^\/invoices\/[0-9a-f-]{36}$/);

  // The questionnaires of the world as they open, with the form open.
  await page.goto("/questionnaires");
  await expect(heading("Lender questionnaires")).toBeVisible();
  await main.locator(".questionnaire-table tbody tr").first().waitFor();
  await main
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .click();
  await expect(heading("New questionnaire", 2)).toBeVisible();
  // The associations have come: the first field offers more than its
  // one line of words.
  await expect(
    main.locator(".questionnaire-form select").first().locator("option"),
  ).not.toHaveCount(1);
  await photograph(page, "53-questionnaire-form");
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(main.locator(".questionnaire-form")).toHaveCount(0);

  // The Board packets page of `assoc-001`, with the form open on February
  // 2025, which says which version it would make.
  await page.goto(`${under}/board-packets`);
  await expect(heading("Board packets")).toBeVisible();
  await headerShows(page, name);
  await main
    .getByRole("button", { name: "Make a packet", exact: true })
    .click();
  await expect(main.getByLabel("Month")).toHaveValue("2025-02");
  await expect(main.locator(".packet-version")).toHaveText(
    "February 2025 already has version 3. This makes version 4.",
  );
  await photograph(page, "54-packet-form-version");
  await main.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(main.locator(".packet-form")).toHaveCount(0);

  // An email open at its own address, on a telephone: it stands before
  // its list.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(email);
  await expect(heading("Invoice inbox")).toBeVisible();
  await main
    .locator(".inbox-detail")
    .getByRole("heading", { level: 2 })
    .waitFor();
  await main.locator(".inbox-detail .email-body").waitFor();
  await photograph(page, "55-inbox-email-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// What Work is answered with for `56`: made-up values, written here. A
// proposal of each kind of thing an agent proposes today, a bill, a
// questionnaire, a packet for each of two months, a bank account's month,
// a bank statement's line and a month, each with its thing; and two lines
// of bills with their totals.
const STUB_THINGS_WORK: Record<string, Record<string, unknown>[]> = {
  proposal: [
    stubItem({
      date: "2025-03-12",
      title: "record_vendor_invoice",
      agent: "Invoice agent",
      target: stubTarget("invoices", { email_id: STUB_ID(401) }),
      thing: stubThing("bill", {
        name: "Greenway Landscaping",
        invoice_number: "GW-1002",
        amount_cents: 125000,
      }),
    }),
    stubItem({
      date: "2025-03-11",
      title: "finalize_lender_questionnaire",
      agent: "Lender questionnaire agent",
      target: stubTarget("questionnaire", { questionnaire_id: STUB_ID(301) }),
      thing: stubThing("questionnaire", {
        name: "Fernhill Home Loans",
        home: "0204",
        target: stubThingTarget("questionnaire", {
          questionnaire_id: STUB_ID(301),
        }),
      }),
    }),
    stubItem({
      date: "2025-03-10",
      title: "make_board_packet",
      agent: "Board report agent",
      target: stubTarget("board-reports", {
        association_id: STUB_ASSOCIATION,
        period: "2025-01",
      }),
      thing: stubThing("packet", { period: "2025-01" }),
    }),
    stubItem({
      association: STUB_SECOND,
      date: "2025-03-10",
      title: "make_board_packet",
      agent: "Board report agent",
      target: stubTarget("board-reports", {
        association_id: STUB_SECOND.id,
        period: "2024-12",
      }),
      thing: stubThing("packet", { period: "2024-12" }),
    }),
    stubItem({
      date: "2025-03-09",
      title: "record_bank_item",
      agent: "Close agent",
      target: stubTarget("close", { association_id: STUB_ASSOCIATION }),
      thing: stubThing("bank_line", {
        name: "Operating account",
        amount_cents: 1250,
        day: "2025-01-31",
        target: stubThingTarget("bank", {
          association_id: STUB_ASSOCIATION,
          bank_account_id: STUB_ID(302),
          period: "2025-01",
        }),
      }),
    }),
    stubItem({
      date: "2025-03-09",
      title: "reconcile_bank_account",
      agent: "Close agent",
      target: stubTarget("close", { association_id: STUB_ASSOCIATION }),
      thing: stubThing("bank_month", {
        name: "Operating account",
        period: "2025-01",
        target: stubThingTarget("bank", {
          association_id: STUB_ASSOCIATION,
          bank_account_id: STUB_ID(302),
          period: "2025-01",
        }),
      }),
    }),
    stubItem({
      date: "2025-03-09",
      title: "close_period",
      agent: "Close agent",
      target: stubTarget("close", { association_id: STUB_ASSOCIATION }),
      thing: stubThing("month", {
        period: "2025-01",
        target: stubThingTarget("trial-balance", {
          association_id: STUB_ASSOCIATION,
          period: "2025-01",
        }),
      }),
    }),
  ],
  invoice_email: [],
  bill_to_approve: [
    stubItem({
      date: null,
      count: 1,
      total_cents: 125000,
      due: "2025-04-09",
      target: stubTarget("bills", {
        association_id: STUB_ASSOCIATION,
        status: "open",
      }),
    }),
  ],
  bill_to_pay: [
    stubItem({
      date: null,
      count: 24,
      total_cents: 3786486,
      due: "2025-03-04",
      target: stubTarget("bills", {
        association_id: STUB_ASSOCIATION,
        status: "approved",
      }),
    }),
    stubItem({
      association: STUB_SECOND,
      date: null,
      count: 7,
      total_cents: 912050,
      due: "2025-03-11",
      target: stubTarget("bills", {
        association_id: STUB_SECOND.id,
        status: "approved",
      }),
    }),
  ],
  bank_to_reconcile: [],
  month_to_close: [],
  packet_to_make: [],
};

// A month as the months' reading and the packets' list write one.
const stubMonth = (label: string, last: string) => ({
  label,
  first_day: `${label}-01`,
  last_day: `${label}-${last}`,
});

// protects=U5-28: the founder can look at a proposal that says what it is about and a line of bills with its total, at the inbox's rows with what the agent found or why it stopped, at a run's detail, at the closed months of the Board packets page with the line of a draft that waits, at the Audit log's column What with like entries told apart, and at the counts beside three side links on a telephone;
// fails_when=one of the six does not show its heading or what it is photographed for, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. `56` and `59` are drawn from answers written in this file, made-up values that no world holds: the world after `make check` has no proposal that waits, and no closed month of `assoc-001` without a packet. The other four are the world's own.
test("photographs rows that name the thing: Work's proposals, the inbox's rows, a run's detail, the packets' months, the log's column What and the side counts on a telephone", async ({
  page,
}) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const side = page.getByRole("navigation", { name: "Main", exact: true });
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const associationId = under.replace("/associations/", "");

  // Work, with its one reading answered here: seven proposals that each
  // say what they are about, and three lines of bills with their totals.
  await answer(page, "/api/work/queue", {
    scope: "all",
    association: null,
    kinds: Object.entries(STUB_THINGS_WORK).map(([kind, items]) => ({
      kind,
      count: items.reduce((sum, one) => sum + Number(one.count), 0),
      items,
    })),
  });
  await page.goto("/work?scope=all");
  await expect(heading("Work")).toBeVisible();
  await expect(main.locator(".table-card caption")).toHaveCount(3);
  await expect(main.locator(".table-card").first().locator("th")).toHaveText([
    "Record a bill · Greenway Landscaping · GW-1002 · 1,250.00",
    "Finalize a lender questionnaire · Fernhill Home Loans · Home 0204",
    "Make a board packet · January 2025",
    "Make a board packet · December 2024",
    "Record a bank fee or interest · Operating account · 12.50 · Jan 31, 2025",
    "Reconcile a bank account · Operating account · January 2025",
    "Close a month · January 2025",
  ]);
  await expect(
    main.locator(".table-card").nth(2).locator("tbody tr td:nth-child(2)"),
  ).toHaveText(["37,864.86", "9,120.50"]);
  // Each photograph of this test waits for the three counts of the side
  // links, which come by a reading of their own, so that it shows them.
  await expect(side.locator(".place-count")).toHaveCount(3);
  await photographWhole(page, "56-work-things");
  await page.unrouteAll({ behavior: "wait" });

  // The inbox of the world under "All": three rows, one with what the
  // agent found and two with the reason it stopped.
  await page.goto("/invoices?status=all");
  await expect(heading("Invoice inbox")).toBeVisible();
  await expect(main.locator("table.emails tbody tr")).toHaveCount(3);
  await expect(main.locator("table.emails p.row-reason")).toHaveCount(2);
  await expect(side.locator(".place-count")).toHaveCount(3);
  await photograph(page, "57-inbox-rows");

  // The agents' runs of the world, each with its detail.
  await page.goto("/agents");
  await expect(heading("Agents")).toBeVisible();
  await expect(main.locator("table.runs tbody tr")).toHaveCount(5);
  await expect(main.locator("table.runs thead th").nth(3)).toHaveText("Detail");
  await expect(side.locator(".place-count")).toHaveCount(3);
  await photograph(page, "58-agents-detail");

  // The Board packets page of `assoc-001`, with its two readings answered
  // here: three closed months, the middle one with no packet and a draft
  // that waits, the latest with two versions.
  const madeBy = {
    type: "staff",
    id: STUB_ID(701),
    label: "manager@example.com",
  };
  const stubPacket = (
    number: number,
    month: ReturnType<typeof stubMonth>,
    version: number,
    has_note: boolean,
  ) => ({
    id: STUB_ID(800 + number),
    period: month,
    version,
    has_note,
    made_at: `2025-03-${10 + number}T17:05:00.000000Z`,
    made_by: madeBy,
    // Nothing is recorded of a made-up packet: the page reads both lists
    // of every item
    // (docs/specs/r1-who-checked-and-what-was-sent.md).
    deliveries: [],
    ratifications: [],
  });
  const december = stubMonth("2024-12", "31");
  const january = stubMonth("2025-01", "31");
  const february = stubMonth("2025-02", "28");
  await answer(page, `/api/associations/${associationId}/board-packets`, {
    association: { id: associationId, name },
    items: [
      stubPacket(3, february, 2, true),
      stubPacket(2, february, 1, false),
      stubPacket(1, december, 1, false),
    ],
    drafts_to_decide: [january],
  });
  await answer(page, `/api/associations/${associationId}/periods`, {
    items: [
      {
        ...december,
        status: "closed",
        closed_at: "2025-01-12T18:00:00.000000Z",
      },
      {
        ...january,
        status: "closed",
        closed_at: "2025-02-11T18:00:00.000000Z",
      },
      {
        ...february,
        status: "closed",
        closed_at: "2025-03-10T18:00:00.000000Z",
      },
      { ...stubMonth("2025-03", "31"), status: "open", closed_at: null },
    ],
  });
  // The list of what boards commonly review stands last on that page
  // (docs/specs/b1-the-boards-monthly-list.md) and reads two things more:
  // the bank accounts, which the server answers for `assoc-001`, and the
  // latest packet of the month it shows, February's version 2. That packet
  // is written here and no world holds it, so its read is answered here,
  // with the content of the sample packet.
  await answer(page, `/api/board-packets/${STUB_ID(803)}`, {
    ...JSON.parse(readFileSync(SAMPLE_PACKET_FILE, "utf8")),
    id: STUB_ID(803),
    version: 2,
    period: february,
  });
  await page.goto(`${under}/board-packets`);
  await expect(heading("Board packets")).toBeVisible();
  await headerShows(page, name);
  await expect(main.locator("p.waiting-note")).toHaveText(
    "A drafted report waits for a decision. Read the draft of January 2025",
  );
  await expect(
    main.getByRole("table", { name: "Board packets" }).locator("tbody tr"),
  ).toHaveCount(4);
  await expect(main.locator("td.no-packet")).toHaveText("No packet yet");
  await expect(side.locator(".place-count")).toHaveCount(3);
  // The list under the table is drawn whole, and not loading.
  await main
    .getByRole("table", { name: "What boards commonly review", exact: true })
    .waitFor();
  await photograph(page, "59-packets-months");
  await page.unrouteAll({ behavior: "wait" });

  // The Audit log of the world, on the matchings of a bank statement:
  // eight rows, two accounts and two months told apart by what they
  // touched, and each statement's two matchings alike.
  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  await main.locator("table.audit tbody tr").first().waitFor();
  await page
    .getByLabel("Action")
    .selectOption({ label: "Match a bank statement by rule" });
  await expect(main.locator("table.audit tbody tr")).toHaveCount(8);
  await expect(main.locator("table.audit tbody a.row-link")).toHaveCount(8);
  await expect(side.locator(".place-count")).toHaveCount(3);
  await photograph(page, "60-audit-log-what");

  // Work of the world on a telephone, with the row of links and its
  // counts.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/work");
  await expect(heading("Work")).toBeVisible();
  await main.locator(".table-card").first().waitFor();
  await expect(side.locator(".place-count")).toHaveCount(3);
  await photograph(page, "61-side-counts-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=B1-26: the founder can look at the board's monthly list as it is drawn, with the world's data in it: the check register whole; the general ledger from the top of the window, on a screen and as it prints; the Board packets page whole, with the list of what boards commonly review for February 2025; and the check register and that list on a telephone;
// fails_when=a page does not show its heading or its tables, the list does not name the month's latest packet, the general ledger's title or the row of its button is shown under print media, the header does not show the association's name before a photograph, a photograph cannot be written, or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only; `62` and `65` are photographed whole at 1440 wide, and `63`, `64`, `66` and `67` as the window shows them: the general ledger is some thousands of rows long, and `67` is taken with the list brought to the top of the window, since it stands last on its page.
test("photographs the board's monthly list", async ({ page }) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const table = (text: string) =>
    page.getByRole("table", { name: text, exact: true });
  const list = page.getByRole("region", {
    name: "What boards commonly review",
    exact: true,
  });
  await signInAsAdmin(page);
  const under = await associationPath(page);
  const register = `${under}/statements?period=2025-02&view=check-register`;

  // The whole Statements page on the tab of the check register.
  await page.goto(register);
  await expect(heading("Check register", 2)).toBeVisible();
  await table("Operating cash").waitFor();
  await table("Reserve cash").waitFor();
  await headerShows(page, name);
  await photographWhole(page, "62-check-register");

  // The general ledger, from the top of the window: the page is some
  // thousands of rows long.
  await page.goto(`${under}/statements?period=2025-02&view=general-ledger`);
  await expect(heading("General ledger", 2)).toBeVisible();
  await table("Operating fund").waitFor();
  await table("Reserve fund").waitFor();
  await headerShows(page, name);
  await photograph(page, "63-general-ledger");

  // The same under print media: the association's name, the report's
  // heading with its lines, and its tables.
  await page.emulateMedia({ media: "print" });
  await expect(heading("General ledger", 2)).toBeVisible();
  await expect(page.getByRole("main").locator("h1")).toBeHidden();
  await expect(page.locator(".table-tools")).toBeHidden();
  await photograph(page, "64-general-ledger-paper");
  await page.emulateMedia({ media: "screen" });

  // The whole Board packets page, with the list for February 2025.
  await page.goto(`${under}/board-packets?period=2025-02`);
  await expect(heading("Board packets")).toBeVisible();
  await table("Board packets").waitFor();
  await table("What boards commonly review").waitFor();
  await expect(list.locator(".board-list-packet")).toHaveText(
    /^Latest packet: February 2025, version [0-9]+$/,
  );
  await headerShows(page, name);
  await photographWhole(page, "65-board-list");

  // On a telephone: the check register as the window shows it, and the
  // list brought to the top of the window.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(register);
  await expect(heading("Check register", 2)).toBeVisible();
  await table("Operating cash").waitFor();
  await headerShows(page, name);
  await photograph(page, "66-check-register-small");

  await page.goto(`${under}/board-packets?period=2025-02`);
  await expect(heading("Board packets")).toBeVisible();
  await table("What boards commonly review").waitFor();
  await headerShows(page, name);
  await list.evaluate((section) => section.scrollIntoView({ block: "start" }));
  await expect(heading("What boards commonly review", 2)).toBeInViewport();
  await photograph(page, "67-board-list-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// What the inbox's two readings answer for photograph `70`, made-up
// values that no world holds: the seven emails of `40`, and the one that a
// person recorded by hand, opened, with what the person did and the bill.
const STUB_BY_HAND = STUB_EMAILS[5];
const STUB_BY_HAND_DETAIL = {
  id: STUB_BY_HAND?.id,
  from_address: "Lakeside Electric <billing@example.com>",
  subject: STUB_BY_HAND?.subject,
  received_date: STUB_BY_HAND?.received_date,
  status: "recorded_by_hand",
  body: [
    "Bill to: Alder Homeowners Association",
    "Invoice number: LK-2210",
    "Invoice date: 2025-03-12",
    "",
    "Replacement of two pole lights at the entrance",
    "",
    "Amount due: $980.00",
    "",
    "Thank you for your business.",
    "Lakeside Electric",
  ].join("\n"),
  coding: {
    outcome: "needs_person",
    reason: "the sender is not a vendor on file",
    model: "stand-in",
    coded_at: "2025-03-15T17:02:00.000000Z",
    proposal: null,
  },
  bill_key: `invoice-inbox:bill:${STUB_BY_HAND?.id}`,
  handling: {
    kind: "recorded_by_hand",
    reason: null,
    note: null,
    by: "manager1@example.com",
    at: "2025-03-16T18:20:00.000000Z",
    bill: {
      id: STUB_ID(470),
      association: {
        id: STUB_ASSOCIATION,
        name: "Alder Homeowners Association",
      },
      vendor: { id: STUB_ID(601), name: "Lakeside Electric" },
      account: { code: "6210", name: "Electrical" },
      fund: { code: "operating", name: "Operating fund" },
      invoice_number: "LK-2210",
      invoice_date: "2025-03-12",
      amount_cents: 98000,
      description: "Replacement of two pole lights at the entrance",
    },
  },
  unlinked_bill: null,
  duplicate_details: [],
  // It was not picked for a check, and the agent proposed no bill.
  to_check: false,
  check_state: null,
  check: null,
  mistake: null,
  can_report_mistake: false,
  books_differ: null,
};

// protects=I2-35: the founder can look at the inbox's next step as it is drawn: the form that records a bill by hand beside the email it is typed from, every field empty, with the sentence that names the other email's bill; the form that sets an email aside; an email a person recorded by hand, with its bill, among emails of all seven states; and the form on a telephone, under its email, with the mark of a vendor that has no tax form beside the vendor chosen;
// fails_when=a page does not show its heading or what it is photographed for; a field of the form holds a choice or a text when it opens; the form's mark does not name the bill the other email led to; the mark beside the vendor does not read "No tax form on file"; at 390 by 844 the document is wider than the window, or the email does not stand above the form; the three counts beside the side links are not there when a photograph is taken; a photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. `68`, `69` and `71` are the world's own emails, as `make check` leaves them when this file runs: one approved and two that need a person. `70` is drawn from answers written in this file, since no email of that world is finished yet. No form is sent: nothing is pressed that sends a command.
test("photographs a next step in the inbox", async ({ page }) => {
  const made = watchRequests(page);
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const pane = main.locator(".inbox-detail");
  const form = main.locator(".inbox-record");
  // The three counts beside the side links arrive after the page: each
  // photograph waits for them, so that a run's pictures are a run's.
  const counts = page
    .getByRole("navigation", { name: "Main", exact: true })
    .locator(".place-count");
  /** A field of the form, by its name: a list of choices or a text. A
   * label's own text holds the choices of its list as well, so a field is
   * found by its role and its name, which is the label's words alone. */
  const field = (label: string) =>
    form
      .getByRole("combobox", { name: label, exact: true })
      .or(form.getByRole("textbox", { name: label, exact: true }));
  await signInAsAdmin(page);

  /** Opens the email of the world that needs a person and names
   * `DEMO-0001`, by its subject's link, and then the form that records
   * its bill. */
  async function openTheForm() {
    await page.goto("/invoices");
    await expect(heading("Invoice inbox")).toBeVisible();
    const row = main
      .locator("table.emails tbody tr")
      .filter({ has: page.locator("p.row-duplicate") });
    await expect(row).toHaveCount(1);
    await row.locator("a.row-link").click();
    await expect(pane.locator(".needs-person")).toBeVisible();
    await pane.getByRole("button", { name: "Record the bill by hand" }).click();
    await field("Association").waitFor();
  }

  // The form beside the email it is typed from: every field empty, and
  // under its heading the mark that names the other email's bill.
  await openTheForm();
  await expect(heading("Record the bill by hand", 2)).toBeVisible();
  await expect(main.locator(".inbox-list")).toHaveCount(0);
  await expect(form.locator(".possible-duplicates")).toContainText(
    "It led to a bill:",
  );
  await expect(form.locator(".possible-duplicates")).toContainText(
    associationName(),
  );
  for (const label of [
    "Association",
    "Vendor",
    "Invoice number",
    "Invoice date",
    "Amount",
    "Fund",
    "Account",
    "Description",
  ]) {
    await expect(field(label)).toHaveValue("");
  }
  // Side by side: the email to the left of the form.
  const [email, card] = [await pane.boundingBox(), await form.boundingBox()];
  expect((email?.x ?? 0) + (email?.width ?? 0)).toBeLessThanOrEqual(
    card?.x ?? 0,
  );
  await expect(counts).toHaveCount(3);
  await photograph(page, "68-inbox-record-form");

  // The world's third email, which has no mark, with the form that sets
  // an email aside open in the place of its two buttons.
  await page.goto("/invoices");
  await expect(heading("Invoice inbox")).toBeVisible();
  const third = main
    .locator("table.emails tbody tr")
    .filter({ hasNot: page.locator("p.row-duplicate") });
  await expect(third).toHaveCount(1);
  await third.locator("a.row-link").click();
  await expect(pane.locator(".needs-person")).toBeVisible();
  await expect(pane.locator(".possible-duplicates")).toHaveCount(0);
  await pane.getByRole("button", { name: "Set aside", exact: true }).click();
  await expect(pane.getByLabel("Reason")).toBeVisible();
  await expect(counts).toHaveCount(3);
  await photograph(page, "69-inbox-set-aside");

  // A finished email, with the inbox's two readings answered here: one
  // email of each of the seven states, and the one a person recorded by
  // hand open, with what the person did and its bill.
  await answer(page, "/api/invoice-emails", {
    items: STUB_EMAILS,
    next_cursor: null,
  });
  await answer(
    page,
    `/api/invoice-emails/${STUB_BY_HAND?.id}`,
    STUB_BY_HAND_DETAIL,
  );
  await page.goto(`/invoices/${STUB_BY_HAND?.id}?status=all`);
  await expect(heading("Invoice inbox")).toBeVisible();
  await expect(heading("What a person did", 3)).toBeVisible();
  await expect(pane.locator("dl.recorded-bill dt")).toHaveCount(7);
  await expect(pane.locator(".handled time")).toHaveText(
    "Mar 16, 2025, 11:20 AM PDT",
  );
  await expect(main.locator("table.emails tbody .pill")).toHaveCount(7);
  await expect(counts).toHaveCount(3);
  await photograph(page, "70-inbox-finished");
  await page.unrouteAll({ behavior: "wait" });

  // The form on a telephone: the email above it, the document no wider
  // than the window, and beside the vendor chosen the mark of a vendor
  // that has no tax form on file, whose standing is the same on any day.
  const [noTaxForm] = needingAttention("2026-12-15").filter(
    (vendor) => vendor.state === "no_tax_form",
  );
  expect(noTaxForm, "a vendor of the file has no tax form").toBeTruthy();
  await page.setViewportSize({ width: 390, height: 844 });
  await openTheForm();
  await field("Vendor").selectOption({ label: noTaxForm?.name ?? "" });
  await expect(form.locator("p.vendor-mark")).toHaveText("No tax form on file");
  await expect(form.locator("p.vendor-mark .pill.amber")).toHaveCount(1);
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(390);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  // One under the other: the email above the form.
  const [above, below] = [await pane.boundingBox(), await form.boundingBox()];
  expect((above?.y ?? 0) + (above?.height ?? 0)).toBeLessThanOrEqual(
    below?.y ?? 0,
  );
  // The form is brought to the top of the window, so that the mark shows.
  await form.evaluate((element) => element.scrollIntoView({ block: "start" }));
  await expect(form.locator("p.vendor-mark")).toBeInViewport();
  await expect(counts).toHaveCount(3);
  await photograph(page, "71-inbox-record-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// The moments the browser's clock is set to for the photographs of when a
// thing is due: noon in Los Angeles, the zone this file sets, which in
// March 2025, from the 9th on, is seven hours behind UTC.
const NOON_OF_MARCH_15 = new Date("2025-03-15T12:00:00-07:00");
const NOON_OF_MARCH_30 = new Date("2025-03-30T12:00:00-07:00");

// protects=W1-39: the founder can look at when a thing is due as it is drawn, with the world's data in it and the browser's clock set, so that no photograph changes with the day it is taken on: the bills with their two days, their terms and the mark on those that are overdue on Mar 15, 2025, and four figures; the confirmation to pay the two bills due first, with its column Due; the questionnaires on Mar 30, 2025, the one with a return-by day first, with the mark; that questionnaire opened, with its return-by day and its contact under its head; the form with its four new fields; Work with the first due days of its two lines of bills; the Bills page on a telephone; and the form that records a bill by hand, with its field Due and its line;
// fails_when=a page does not show its heading or what it is photographed for; the rows that carry the mark are not those the world's files give for that day; the confirmation has no column Due; the first questionnaire is not the one with a return-by day, or carries no mark; the opened one shows no contact; the form lacks one of its four fields; a line of bills on Work shows no first due day; at 390 by 844 the document is wider than the window; the by-hand form lacks its field Due or its line; a photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only; one zone. All eight are the world's own, as `make check` leaves it when this file runs: 25 bills of `assoc-001` wait, none with a due day stored, and the questionnaire with a return-by day is the one `lender-questionnaire.spec.ts` took in. Nothing is paid and no form is sent: the confirmation and the two forms are cancelled or left.
test("photographs when a thing is due", async ({ page }) => {
  const made = watchRequests(page);
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const association = associationName();
  // The three counts beside the side links arrive after the page: each
  // photograph waits for them, so that a run's pictures are a run's.
  const counts = page
    .getByRole("navigation", { name: "Main", exact: true })
    .locator(".place-count");
  // What waits, and what of it is overdue on the first day, by the
  // world's own files.
  const waiting = waitingBills();
  const overdue = overdueOn(waiting, "2025-03-15");
  expect(overdue.length).toBeGreaterThan(0);
  expect(overdue.length).toBeLessThan(waiting.length);

  await page.clock.setFixedTime(NOON_OF_MARCH_15);
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The bills as the page opens, on Mar 15, 2025: four figures, each
  // row's two days and its terms, and the mark on the bills that are
  // overdue on that day and on no other.
  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  const bills = main.locator("table.bills tbody tr");
  await expect(bills).toHaveCount(waiting.length);
  await expect(main.locator(".bill-figures dt")).toHaveText([
    "Unpaid",
    "To approve",
    "To pay",
    "Overdue",
  ]);
  await expect(bills.locator("span.terms")).toHaveCount(waiting.length);
  await expect(bills.locator(".pill", { hasText: /^Overdue$/ })).toHaveCount(
    overdue.length,
  );
  await headerShows(page, association);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "72-bills-due");

  // The confirmation to pay the two bills due first, on that day: each
  // with its due day, its terms and its mark under Due.
  const approved = bills.filter({
    has: page.locator(".pill", { hasText: /^To pay$/ }),
  });
  await approved.nth(0).getByRole("checkbox").check();
  await approved.nth(1).getByRole("checkbox").check();
  await page.getByRole("button", { name: "Pay 2 bills", exact: true }).click();
  const paying = page.locator("section.confirmation");
  await expect(
    paying.getByRole("heading", { name: "Pay 2 bills", exact: true }),
  ).toBeVisible();
  const confirmed = paying.locator("table.confirmation-bills");
  await expect(confirmed.locator("thead th").nth(2)).toHaveText("Due");
  await expect(confirmed.locator("tbody tr")).toHaveCount(2);
  await expect(confirmed.locator("tbody span.terms")).toHaveCount(2);
  await paying.getByLabel("Paid on").fill("2025-03-14");
  await expect(
    paying.getByText("Balance in the books on Mar 14, 2025", { exact: true }),
  ).toBeVisible();
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "73-bills-pay-due");
  // Nothing is paid: Cancel brings the list back.
  await paying.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(paying).toHaveCount(0);

  // The questionnaires as the page opens, on Mar 30, 2025: the one with a
  // return-by day first, with the mark, and after it one with none.
  await page.clock.setFixedTime(NOON_OF_MARCH_30);
  await page.goto("/questionnaires");
  await expect(heading("Lender questionnaires")).toBeVisible();
  const questionnaires = main.locator(".questionnaire-table tbody tr");
  await expect(questionnaires).toHaveCount(2);
  const first = questionnaires.first().locator("td").first();
  await expect(first.locator(".day-line")).toHaveText([
    "Mar 12, 2025",
    "Mar 28, 2025",
  ]);
  await expect(first.locator(".pill")).toHaveText(["Overdue"]);
  await expect(
    questionnaires.nth(1).locator("td").first().locator(".day-line").nth(1),
  ).toHaveText("No day given");
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "74-questionnaires-return-by");

  // That questionnaire opened: its return-by day and its contact in an
  // element of their own under its head.
  await questionnaires.first().locator("a.row-link").click();
  const detail = main.locator(".questionnaire-detail");
  const returned = detail.locator("dl.questionnaire-return");
  await expect(returned.locator("dt")).toHaveText([
    "Return by",
    "Lender's contact",
  ]);
  await expect(returned.locator(".contact-line")).toHaveCount(3);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "75-questionnaire-contact");

  // The form that takes a questionnaire in, open, with its four new
  // fields under their line.
  await main
    .getByRole("button", { name: "Add questionnaire", exact: true })
    .click();
  const adding = main.locator(".questionnaire-form");
  await expect(adding.locator("p.form-note")).toHaveText(
    "The next four fields are optional.",
  );
  for (const label of [
    "Return by",
    "Contact name",
    "Contact email",
    "Contact phone",
  ]) {
    await expect(adding.getByLabel(label, { exact: true })).toBeVisible();
  }
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "76-questionnaire-form-return-by");
  await adding.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(adding).toHaveCount(0);

  // The work of `assoc-001` on Mar 15, 2025: its two lines of bills, each
  // with the day its first bill is due, and the mark on the one whose
  // day is past.
  await page.clock.setFixedTime(NOON_OF_MARCH_15);
  await page.goto(`/work?association_id=${under.split("/").pop()}`);
  await expect(heading("Work")).toBeVisible();
  await expect(heading(association, 2)).toBeVisible();
  const lines = main.locator("table.work tbody tr td:nth-child(3)");
  await expect(lines.filter({ hasText: /^First due / })).toHaveCount(2);
  await expect(lines.locator(".pill")).toHaveText(["Overdue"]);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "77-work-due");

  // The Bills page on a telephone, on that day: the document is no wider
  // than the window, and the table scrolls inside its card.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${under}/bills`);
  await expect(heading("Bills")).toBeVisible();
  await expect(bills).toHaveCount(waiting.length);
  await headerShows(page, association);
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(390);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  await expect(counts).toHaveCount(3);
  await photograph(page, "78-bills-due-small");

  // The form that records a bill by hand, open on an email that needs a
  // person: the field Due after the invoice date, with the line that says
  // what an empty field means.
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/invoices");
  await expect(heading("Invoice inbox")).toBeVisible();
  const email = main
    .locator("table.emails tbody tr")
    .filter({ hasNot: page.locator("p.row-duplicate") });
  await expect(email).toHaveCount(1);
  await email.locator("a.row-link").click();
  const pane = main.locator(".inbox-detail");
  await expect(pane.locator(".needs-person")).toBeVisible();
  await pane.getByRole("button", { name: "Record the bill by hand" }).click();
  const form = main.locator(".inbox-record");
  await expect(heading("Record the bill by hand", 2)).toBeVisible();
  await expect(form.getByLabel("Due", { exact: true })).toHaveValue("");
  await expect(form.locator("p.field-note")).toHaveText(
    "Leave empty for Net 30, the default: due 30 days after the invoice date.",
  );
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "79-inbox-form-due");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=N1-44 of docs/specs/n1-names-and-records.md: the founder can look at names and records as they are drawn, with the world's data in them: the Staff page with its ten people, nine by name; the same with the form open on the member who has no name; the Audit log with the first manager chosen in the filter Actor, the address under the name on every row; the Agents page with the nine cards above the runs; and the cards and the Staff page on a telephone, the row of links at its end;
// fails_when=a page does not show its heading or what it is photographed for; the Staff page does not hold ten rows or its form does not open on the member with no name; the Audit log's rows under the manager's filter do not each hold the address under the name; the Agents page does not hold nine cards above its runs; at 390 by 844 the document is wider than the window or the cards do not stand one under another; the three counts beside the side links are not there when a photograph is taken; a photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. The six are the world's own pages, as `make check` leaves them when this file runs. No form is sent: nothing is pressed that sends a command.
test("photographs names and records: the staff, the name's form, the log by an actor, and the agents' cards", async ({
  page,
}) => {
  const made = watchRequests(page);
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const side = page.getByRole("navigation", { name: "Main", exact: true });
  // The three counts beside the side links arrive after the page: each
  // photograph waits for them, so that a run's pictures are a run's.
  const counts = side.locator(".place-count");
  const manager = labelOf("manager1@example.com");
  await signInAsAdmin(page);

  // The Staff page of the world: ten people, nine by name.
  await page.goto("/staff");
  await expect(heading("Staff")).toBeVisible();
  const staff = main.locator("table.staff tbody tr");
  await expect(staff).toHaveCount(10);
  await expect(main.locator("span.staff-no-name")).toHaveCount(1);
  await expect(
    side.getByRole("link", { name: "Staff", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(counts).toHaveCount(3);
  await photograph(page, "80-staff");

  // The same, with the form open on the row of the member with no name.
  const unnamed = staff.filter({
    has: page.getByRole("cell", { name: "readonly@example.com", exact: true }),
  });
  await expect(unnamed).toHaveCount(1);
  await unnamed
    .getByRole("button", { name: "Set a name", exact: true })
    .click();
  const form = main.locator("form.staff-form");
  await expect(
    form.getByRole("heading", {
      name: "Name for readonly@example.com",
      level: 2,
    }),
  ).toBeVisible();
  await expect(
    form.getByRole("textbox", { name: "Name", exact: true }),
  ).toBeFocused();
  await expect(counts).toHaveCount(3);
  await photograph(page, "81-staff-name-form");

  // The Audit log of the world with the first manager chosen: every row
  // holds the name and, under it, the address.
  await page.goto("/audit");
  await expect(heading("Audit log")).toBeVisible();
  const entries = main.locator("table.audit tbody tr");
  await entries.first().waitFor();
  const answered = page.waitForResponse((response) => {
    const address = new URL(response.url());
    return (
      address.pathname === "/api/audit" &&
      address.searchParams.get("actor_type") === "staff"
    );
  });
  await main
    .getByRole("combobox", { name: "Actor", exact: true })
    .selectOption({ label: manager });
  const held: number = (await (await answered).json()).items.length;
  expect(held).toBeGreaterThan(0);
  await expect(entries).toHaveCount(held);
  await expect(entries.locator("span.actor-email")).toHaveCount(held);
  await expect(entries.first().locator("span.actor-email")).toHaveText(
    "manager1@example.com",
  );
  await expect(main.locator("p.log-note")).toHaveCount(2);
  await expect(counts).toHaveCount(3);
  await photograph(page, "82-audit-log-actor");

  // The Agents page of the world: the nine cards above the runs. The
  // fifth is the Inspection agent's, which has read nothing yet, the
  // sixth the Owner reply agent's, which has drafted nothing yet, the
  // seventh the Homeowner assistant's, which was asked nothing yet,
  // the eighth the Architectural request agent's, which has read nothing,
  // and the ninth the Onboarding agent's, which has read nothing.
  await page.goto("/agents");
  await expect(heading("Agents")).toBeVisible();
  await expect(
    heading("What became of each agent's proposals", 2),
  ).toBeVisible();
  const cards = main.locator("section.agent-card");
  await expect(cards).toHaveCount(9);
  await expect(heading("Runs", 2)).toBeVisible();
  await main.locator("table.runs tbody tr").first().waitFor();
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "83-agents-records");

  // The same on a telephone: the cards one under another, and the
  // document no wider than the window.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/agents");
  await expect(heading("Agents")).toBeVisible();
  await expect(cards).toHaveCount(9);
  await main.locator("table.runs tbody tr").first().waitFor();
  const [first, second] = [
    await cards.nth(0).boundingBox(),
    await cards.nth(1).boundingBox(),
  ];
  expect(second?.x).toBe(first?.x);
  expect(second?.y ?? 0).toBeGreaterThanOrEqual(
    (first?.y ?? 0) + (first?.height ?? 0),
  );
  const agentsWidths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(agentsWidths.window).toBe(390);
  expect(agentsWidths.document).toBeLessThanOrEqual(agentsWidths.window);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "84-agents-records-small");

  // The Staff page on a telephone: the row of links at its end, with
  // nothing more to the right.
  await page.goto("/staff");
  await expect(heading("Staff")).toBeVisible();
  await expect(staff).toHaveCount(10);
  const row = await side.evaluate((element) => ({
    scrollLeft: element.scrollLeft,
    clientWidth: element.clientWidth,
    scrollWidth: element.scrollWidth,
  }));
  expect(row.scrollLeft).toBe(row.scrollWidth - row.clientWidth);
  const staffWidths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(staffWidths.document).toBeLessThanOrEqual(staffWidths.window);
  await expect(counts).toHaveCount(3);
  await photograph(page, "85-staff-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=R1-35 of docs/specs/r1-who-checked-and-what-was-sent.md: the founder can look at who checked and what was sent as it is drawn, with the world's data in it: the Bank page of the operating account for January 2025, with who reconciled, the review and the reviewer's payments; the same page for February, which nobody reviewed, with the confirmation open; the Board packets page with its two columns, a record that stands and an earlier one under it; the same with the form "Given to the board" open on version 2; the finalized questionnaire with the preparer's block and the record that it was sent, on a screen and under print media; and the first of them on a telephone;
// fails_when=a page does not show its heading or what it is photographed for; January's page of the operating account does not read "by The system", "Reviewed by" the first accountant's label and the sentence of the payments; February's page does not read "Not reviewed", which holds that the browser file before this one recorded its review for January, or does not open the confirmation with the keyboard's place on "Record review"; the table of the packets does not hold its seven columns, two records that stand and one earlier record; the form "Given to the board" does not open with the keyboard's place in its first field; the finalized questionnaire does not show the block inside its sheet and the record after it; under print media the block is hidden or the record is shown; at 390 by 844 the document is wider than the window; a photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. The seven are the world's own pages, as `who-checked.spec.ts` left them. Nothing is sent: the confirmation and the form are cancelled. `86`, `87` and `92` are photographed as the window shows them, with the review brought into it, and `88` to `91` whole.
test("photographs who checked and what was sent: a review and its confirmation, a packet's records and their form, and the answer sheet's block", async ({
  page,
}) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const side = page.getByRole("navigation", { name: "Main", exact: true });
  // The three counts beside the side links arrive after the page: each
  // photograph waits for them, so that a run's pictures are a run's.
  const counts = side.locator(".place-count");
  const sumCard = main.locator(".bank-page .sum-card");
  const review = sumCard.locator(".review");
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The Bank page of the operating account for January 2025: who
  // reconciled, who reviewed, and the reviewer's payments. The admin did
  // not review it and is offered nothing.
  await page.goto(`${under}/bank?period=2025-01`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(sumCard.locator(".reconciled-by")).toHaveText("by The system");
  await expect(review.locator(".review-line")).toContainText(
    `Reviewed by ${labelOf("accountant1@example.com")} on `,
  );
  await expect(review.locator(".review-payments")).toHaveText(
    /^The reviewer made \d+ payments of this association dated in January 2025\.$/,
  );
  await expect(review.locator(".review-action")).toHaveCount(0);
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await review.scrollIntoViewIfNeeded();
  await photograph(page, "86-bank-reviewed");

  // The same page for February 2025, which nobody reviewed, with the
  // confirmation open. It is cancelled: nothing is sent, and February
  // stays not reviewed.
  await page.goto(`${under}/bank?period=2025-02`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(sumCard.locator(".reconciled-by")).toHaveText("by The system");
  await expect(review.locator(".review-line")).toHaveText("Not reviewed");
  await review
    .getByRole("button", { name: "Record my review", exact: true })
    .click();
  await expect(
    review.getByRole("button", { name: "Record review", exact: true }),
  ).toBeFocused();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await review.scrollIntoViewIfNeeded();
  await photograph(page, "87-bank-review-confirm");
  await review.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(review.locator(".review-confirm")).toHaveCount(0);
  await expect(review.locator(".review-line")).toHaveText("Not reviewed");

  // The Board packets page: the two columns, the record that stands of
  // the latest packet with an earlier one under it, and its ratification.
  await page.goto(`${under}/board-packets`);
  await expect(heading("Board packets")).toBeVisible();
  const packets = main.getByRole("table", {
    name: "Board packets",
    exact: true,
  });
  await expect(packets.getByRole("columnheader")).toHaveText([
    "Month",
    "Version",
    "Made",
    "By",
    "Note",
    "Given to the board",
    "Ratified",
  ]);
  await expect(packets.locator(".signoff-record")).toHaveCount(2);
  await expect(packets.locator(".signoff-earlier")).toHaveCount(1);
  await expect(main.locator("p.signoff-note")).toBeVisible();
  // The list under the table is drawn whole, and not loading.
  await main
    .getByRole("table", { name: "What boards commonly review", exact: true })
    .waitFor();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "88-packets-given-ratified");

  // The same page with the form "Given to the board" open on version 2,
  // in the table's card, under the table and its line. It is cancelled.
  await packets
    .getByRole("button", {
      name: "Record given, February 2025, version 2",
      exact: true,
    })
    .click();
  const form = main.locator("form.signoff-form");
  await expect(form.getByRole("heading", { level: 2 })).toHaveText(
    "Given to the board",
  );
  await expect(form.getByLabel("Given on", { exact: true })).toBeFocused();
  // The keyboard's place in the form's first field has scrolled the page:
  // it is brought to its top again, so that the side navigation stands
  // where it does in every photograph of a whole page.
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, "89-packet-given-form");
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // The finalized questionnaire, under "All": the sheet ends in the block
  // that names who prepared it, and after the button "Print" stands the
  // record that it was sent.
  await page.goto("/questionnaires?status=all");
  await page
    .locator(".questionnaire-table tbody tr")
    .filter({ has: page.getByRole("cell", { name: "Finalized", exact: true }) })
    .first()
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/questionnaires\/[0-9a-f-]{36}\?status=all$/);
  const detail = page.locator(".questionnaire-detail");
  const block = detail.locator(".answer-sheet div.preparer");
  const sent = detail.locator("div.sheet-sent");
  await expect(block).toBeVisible();
  await expect(sent.locator(".signoff-record")).toBeVisible();
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "90-answer-sheet-preparer");

  // The same under print media: the sheet with its block, and nothing of
  // the record.
  await page.emulateMedia({ media: "print" });
  await expect(block).toBeVisible();
  await expect(sent).toBeHidden();
  await photographWhole(page, "91-answer-sheet-paper");
  await page.emulateMedia({ media: "screen" });
  await expect(sent).toBeVisible();

  // January's page of the operating account on a telephone: the document
  // is no wider than the window, and the sum's card is brought to the
  // window's top, so that who reconciled and the review are in it.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${under}/bank?period=2025-01`);
  await expect(heading("Bank reconciliation")).toBeVisible();
  await expect(review.locator(".review-line")).toContainText("Reviewed by ");
  await expect(review.locator(".review-payments")).toBeVisible();
  await headerShows(page, name);
  const bankWidths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(bankWidths.window).toBe(390);
  expect(bankWidths.document).toBeLessThanOrEqual(bankWidths.window);
  await sumCard.evaluate((card) => card.scrollIntoView({ block: "start" }));
  await photograph(page, "92-bank-reviewed-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// The two days of the notice whose draft is photographed: after the day
// the world's company dated its first notice, so that the draft is not
// refused. Nothing is made with them.
const DRAFT_NOTICE_DATE = "2025-03-12";
const DRAFT_CURE_BY = "2025-03-26";

// protects=criterion 26 of docs/specs/m4-7-1-inspections.md: the founder can look at the inspections as they are drawn, with the world's data in them: the rounds; the round of February under "Finding recorded" with a photograph open beside its list; the finding form on a photograph of March, with the section's own text under the chosen kind; the open violations; a violation open with the close form and its two pictures under "Last seen" and "Later"; the notice form with its draft; a letter; the same letter under print media; and the round with its photograph on a telephone;
// fails_when=a page does not show its heading or what it is photographed for: the rounds' table; the round's twelve photographs with a finding, the home's row marked and its picture decoded with its finding under it; the form with the rule's text and the sentence of the open violation; the violations' table; the two captions and the three pictures of the pane, decoded; the draft's paragraphs and Make notice enabled; the letter's paragraphs, its picture and Print; under print media Print still shown or the letter not; at 390 by 844 the document wider than the window or the pane not before its list; the three counts beside the side links are not there when a photograph is taken; a photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how a screen looks is judged by eye, not here; Chromium only. Nothing is sent: each form is cancelled. The two homes are ones `inspections.spec.ts` does not change, which `untouched` of `inspections-rows.ts` names from the world's files; the rounds' table and the list of the violations are photographed as that file left them, and nothing of them is held here. `93` is photographed as the window shows it and the others whole; for `95` the round's list is put under "Finding recorded" once the photograph is open, so that the list is short and the pane with its form is in the photograph whole.
test("photographs the inspections: the rounds, a photograph, the finding form, the violations, the close form, the notice form, a letter on a screen and on paper, and a round on a telephone", async ({
  page,
}) => {
  const made = watchRequests(page);
  const name = associationName();
  const heading = (text: string, level = 1) =>
    page.getByRole("heading", { name: text, exact: true, level });
  const main = page.getByRole("main");
  const side = page.getByRole("navigation", { name: "Main", exact: true });
  // The three counts beside the side links arrive after the page: each
  // photograph waits for them, so that a run's pictures are a run's.
  const counts = side.locator(".place-count");
  const views = main.getByRole("navigation", {
    name: "Inspections",
    exact: true,
  });
  const pane = main.locator(".inspection-pane");
  const rows = main.locator(".inspection-list tbody tr");
  const [february, march] = rounds();
  const { stillThere, putRight } = untouched();
  // The names of the three kinds on a page.
  const kindName = {
    lawn: "Lawn",
    trash_containers: "Trash containers",
    vehicles: "Vehicles",
  };
  /** The row of a list whose link is a home's label. */
  const rowOf = (label: string) =>
    rows.filter({ has: page.getByRole("link", { name: label, exact: true }) });
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The rounds of the association.
  await page.goto(`${under}/inspections`);
  await expect(heading("Inspections")).toBeVisible();
  const table = main.getByRole("table", { name: "Rounds", exact: true });
  await table.locator("tbody tr").first().waitFor();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await photograph(page, "93-inspection-rounds");

  // The round of February under "Finding recorded", its twelve
  // photographs as the world's load made them, with the photograph of a
  // home whose lawn the world's company wrote up open beside the list.
  await table
    .getByRole("link", { name: dayInWords(february.walkedOn), exact: true })
    .click();
  await expect(
    heading(`Round of ${dayInWords(february.walkedOn)}`, 2),
  ).toBeVisible();
  await main
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "Finding recorded" });
  await expect(rows).toHaveCount(february.withFinding);
  const inFebruary = rowOf(stillThere.home.label);
  await inFebruary
    .getByRole("link", { name: stillThere.home.label, exact: true })
    .click();
  await expect(inFebruary).toHaveClass("chosen");
  await picturesShow(pane.locator("img.inspection-picture"), 1);
  await expect(pane.locator("ul.inspection-findings > li")).toHaveCount(1);
  const roundOfFebruary = page.url();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "94-round-photograph");

  // The same home's photograph of March, which shows the lawn as it
  // still is and holds no finding: the form behind Record a finding, with
  // the section's own text under the chosen kind and the sentence of the
  // home's open violation. It is cancelled.
  await views.getByRole("link", { name: "Rounds", exact: true }).click();
  await table
    .getByRole("link", { name: dayInWords(march.walkedOn), exact: true })
    .click();
  await expect(
    heading(`Round of ${dayInWords(march.walkedOn)}`, 2),
  ).toBeVisible();
  await rows.first().waitFor();
  const inMarch = rowOf(stillThere.home.label);
  const more = main.getByRole("button", { name: "Load more", exact: true });
  while ((await inMarch.count()) === 0 && (await more.count()) > 0) {
    const held = await rows.count();
    await more.click();
    await expect(rows).not.toHaveCount(held);
  }
  await inMarch
    .getByRole("link", { name: stillThere.home.label, exact: true })
    .click();
  await picturesShow(pane.locator("img.inspection-picture"), 1);
  // The photograph stays open while the list is shown under "Finding
  // recorded", which is short: the pane is then photographed whole.
  await main
    .getByRole("combobox", { name: "Show", exact: true })
    .selectOption({ label: "Finding recorded" });
  await expect(page).toHaveURL(/\?state=finding_recorded&photograph=/);
  await rows.first().waitFor();
  await picturesShow(pane.locator("img.inspection-picture"), 1);
  await pane
    .getByRole("button", { name: "Record a finding", exact: true })
    .click();
  const findingForm = pane.locator("form.inspection-form");
  await findingForm
    .getByRole("combobox", { name: "Kind", exact: true })
    .selectOption({ label: kindName[stillThere.kind] });
  await expect(findingForm.locator(".inspection-rule-body")).toBeVisible();
  await expect(findingForm.locator(".inspection-finding-open")).toBeVisible();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  // The keyboard's place in the form has scrolled the page: it is brought
  // to its top again, so that the side navigation stands where it does in
  // every photograph of a whole page.
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, "95-finding-form");
  await findingForm
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(findingForm).toHaveCount(0);

  // The violations that are not closed.
  await views.getByRole("link", { name: "Violations", exact: true }).click();
  await expect(
    main.getByRole("table", { name: "Violations", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "96-violations");

  // A violation whose condition is gone in March, open beside the list,
  // with the form behind Record a closing: as put right, the picture last
  // seen and the later one side by side. It is cancelled.
  await rowOf(putRight.home.label)
    .filter({
      has: page.getByRole("cell", {
        name: kindName[putRight.kind],
        exact: true,
      }),
    })
    .getByRole("link", { name: putRight.home.label, exact: true })
    .click();
  await expect(pane.getByRole("heading", { level: 2 })).toHaveText(
    `${kindName[putRight.kind]}, ${putRight.home.label}, ${putRight.home.street}`,
  );
  await pane
    .getByRole("button", { name: "Record a closing", exact: true })
    .click();
  const closeForm = pane.locator("form.inspection-form");
  await closeForm
    .getByRole("radio", { name: "Put right", exact: true })
    .check();
  await closeForm
    .getByRole("combobox", { name: "Photograph that shows it", exact: true })
    .selectOption({ label: dayInWords(march.walkedOn) });
  await expect(closeForm.locator(".inspection-compare figcaption")).toHaveText([
    "Last seen",
    "Later",
  ]);
  // The picture of the latest sighting, and the two of the form.
  await picturesShow(pane.locator("img.inspection-picture"), 3);
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "97-violation-close-form");
  await closeForm.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(closeForm).toHaveCount(0);

  // The same violation with the form behind Make a notice: the two days,
  // and under them the draft of the letter. It is cancelled.
  await pane
    .getByRole("button", { name: "Make a notice", exact: true })
    .click();
  const noticeForm = pane.locator("form.inspection-form");
  await noticeForm
    .getByLabel("Notice date", { exact: true })
    .fill(DRAFT_NOTICE_DATE);
  await noticeForm
    .getByLabel("Put right by", { exact: true })
    .fill(DRAFT_CURE_BY);
  await expect(
    noticeForm.locator(".inspection-letter-text p").first(),
  ).toBeVisible();
  await expect(
    noticeForm.getByRole("button", { name: "Make notice", exact: true }),
  ).toBeEnabled();
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "98-notice-form-draft");
  await noticeForm.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(noticeForm).toHaveCount(0);

  // The letter of that violation's first notice, as the world's company
  // made it, with its photograph under it.
  await pane
    .getByRole("link", { name: "Open letter", exact: true })
    .first()
    .click();
  await expect(page).toHaveURL(
    /\/inspections\/violations\/[0-9a-f-]{36}\/notices\/1$/,
  );
  const letter = main.locator(".inspection-letter");
  await expect(
    letter.locator(".inspection-letter-text p").first(),
  ).toBeVisible();
  await picturesShow(letter.locator("img.inspection-picture"), 1);
  const print = main.getByRole("button", { name: "Print", exact: true });
  await expect(print).toBeVisible();
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, "99-violation-letter");

  // The same under print media: the letter and its photograph.
  await page.emulateMedia({ media: "print" });
  await expect(print).toBeHidden();
  await expect(
    letter.locator(".inspection-letter-text p").first(),
  ).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, "100-violation-letter-paper");
  await page.emulateMedia({ media: "screen" });
  await expect(print).toBeVisible();

  // The round of February with its photograph on a telephone: the
  // photograph stands before the list, and the document is no wider than
  // the window.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(roundOfFebruary);
  await expect(
    heading(`Round of ${dayInWords(february.walkedOn)}`, 2),
  ).toBeVisible();
  await expect(rows).toHaveCount(february.withFinding);
  await picturesShow(pane.locator("img.inspection-picture"), 1);
  const [open, list] = [
    await pane.boundingBox(),
    await main.locator(".inspection-list").boundingBox(),
  ];
  expect((open?.y ?? 0) + (open?.height ?? 0)).toBeLessThanOrEqual(
    list?.y ?? 0,
  );
  const roundWidths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(roundWidths.window).toBe(390);
  expect(roundWidths.document).toBeLessThanOrEqual(roundWidths.window);
  await headerShows(page, name);
  await expect(counts).toHaveCount(3);
  await photographWhole(page, "101-round-photograph-small");

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

/** The whole cents of an amount as a cell of the page of where the
 * assessments go writes it: its digits, with a `+` or a hyphen before
 * them where it has one, read from the text and never as a fraction. */
function centsOfCell(text: string): number {
  const found = /^([+-]?)(\d{1,3}(?:,\d{3})*)\.(\d{2})$/.exec(text);
  expect(found, `"${text}" is an amount`).not.toBeNull();
  const [, sign = "", whole = "", hundredths = ""] = found ?? [];
  const cents = Number(`${whole.replaceAll(",", "")}${hundredths}`);
  expect(Number.isSafeInteger(cents), `"${text}" in whole cents`).toBe(true);
  return sign === "-" ? 0 - cents : cents;
}

// protects=criterion 12 of docs/specs/m3-4-where-the-assessments-go.md: the founder can look at the page of where the assessments go as it is drawn with a year before: the owner's home shows the link to it under the association's name, and the page shows the choice of the year, the budget of 2025 beside that of 2024 with the change on each line, what the books hold so far and what was billed to the home;
// fails_when=the home does not show the link under the association's name, or the link leads elsewhere; the page lacks its heading, the association's name, the navigation Year with 2025 marked, or one of its sentences; a table's header row is not Account, Budget 2025, Budget 2024, Change, So far; a change above zero is not written with `+`, one below zero not with a hyphen or one of zero not as 0.00; the lines of a table do not add up to its Total, column by column, in whole cents read from the page's text; at 1440 by 960 the document is wider than the window; or the photograph cannot be written;
// no_claim=every request to /api/portal/ is answered by the test with made-up values: no owner signs in, and no figure is the product's; how the page looks is judged by eye, not here; Chromium only, at one size of window; the year 2024, which has no year before it, is not opened here. The page is photographed whole.
test("photographs where the assessments go, with a year before and a change", async ({
  page,
}) => {
  await answerPortal(page);
  const main = page.getByRole("main");
  const heading = (text: string, level: number) =>
    page.getByRole("heading", { name: text, exact: true, level });

  // The owner's home: under the association's name stands the link to
  // the page of that association.
  await page.goto("/portal");
  const home = main
    .locator("section")
    .filter({ has: heading(HOME_HEADING, 1) });
  await expect(home).toHaveCount(1);
  const association = home.getByText(`Home 114 · ${ASSOCIATION_NAME}`, {
    exact: true,
  });
  const link = home.getByRole("link", {
    name: "Where the assessments go",
    exact: true,
  });
  await expect(association).toBeVisible();
  await expect(link).toBeVisible();
  const [named, linked] = [
    await association.boundingBox(),
    await link.boundingBox(),
  ];
  expect(named).not.toBeNull();
  expect(linked).not.toBeNull();
  expect(linked?.y ?? 0).toBeGreaterThanOrEqual(
    (named?.y ?? 0) + (named?.height ?? 0),
  );

  // The page, by that link: its heading, the association's name, the two
  // years with the later one marked, and what it says of the year and of
  // the home.
  await link.click();
  await expect(page).toHaveURL(
    /\/portal\/associations\/[0-9a-f-]{36}\/assessments$/,
  );
  await expect(
    main.getByRole("heading", {
      name: "Where the assessments go",
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  await expect(main.getByText(ASSOCIATION_NAME, { exact: true })).toBeVisible();
  const years = main.getByRole("navigation", { name: "Year", exact: true });
  await expect(years.getByRole("link")).toHaveText(["2024", "2025"]);
  await expect(years.locator('[aria-current="page"]')).toHaveText(["2025"]);
  await expect(main.locator(".dues-lines p")).toHaveText(DUES_SENTENCES);

  // Each fund's two tables, with the year before and the change beside
  // the budget, and what the books hold so far.
  const tables = main.getByRole("table");
  await expect(tables).toHaveCount(4);
  for (let place = 0; place < 4; place += 1) {
    await expect(
      tables.nth(place).getByRole("columnheader"),
      `table ${place + 1}`,
    ).toHaveText(["Account", "Budget 2025", "Budget 2024", "Change", "So far"]);
  }
  // The table that holds a change above zero, one below zero and one of
  // zero: `+` before the first, a hyphen before the second, and "0.00".
  const table = main
    .locator("section")
    .filter({ has: heading(DUES_TABLE.fund, 2) })
    .getByRole("table", { name: DUES_TABLE.caption, exact: true });
  for (const cells of DUES_TABLE.rows) {
    const row = table.locator("tbody tr").filter({
      has: page.getByRole("cell", { name: cells[0], exact: true }),
    });
    await expect(row.getByRole("cell"), cells[0]).toHaveText(cells);
  }
  expect(DUES_TABLE.rows.map((cells) => cells[3])).toEqual([
    expect.stringMatching(/^\+\d/),
    expect.stringMatching(/^-\d/),
    "0.00",
  ]);

  // In every table the lines add up to the row Total, column by column,
  // in whole cents read from the page's own text.
  const read = await tables.evaluateAll((elements) =>
    elements.map((element) => ({
      lines: [...element.querySelectorAll("tbody tr")].map((row) =>
        [...row.querySelectorAll("td")].map((cell) => cell.textContent ?? ""),
      ),
      total: [...element.querySelectorAll("tfoot tr td")].map(
        (cell) => cell.textContent ?? "",
      ),
    })),
  );
  expect(read).toHaveLength(4);
  for (const [place, { lines, total }] of read.entries()) {
    expect(lines.length, `table ${place + 1}`).toBeGreaterThanOrEqual(2);
    expect(total, `table ${place + 1}`).toHaveLength(5);
    expect(total[0], `table ${place + 1}`).toBe("Total");
    for (let column = 1; column < 5; column += 1) {
      const sum = lines.reduce(
        (cents, cells) => cents + centsOfCell(cells[column] ?? ""),
        0,
      );
      expect(sum, `table ${place + 1}, column ${column + 1}`).toBe(
        centsOfCell(total[column] ?? ""),
      );
    }
  }

  // The page's last line is drawn, and nothing moves the page sideways.
  await expect(
    main.getByText(/This page states figures and gives no advice\.$/),
  ).toBeVisible();
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(1440);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, OWNER_ASSESSMENTS);
});

// protects=criterion 16 of docs/specs/m3-5-a-vendors-own-view.md: the founder can look at a vendor's own page as it is drawn under All, with a received invoice, an approved one, one paid by a check with its number and one paid by a bank transfer with its reference, in two associations, and "Load more" under the first page; and the three figures the page shows are what its rows come to;
// fails_when=the page lacks its header with the company and the vendor, its heading, the line of the company, the `nav` Show with All marked, or its seven columns; the first page does not hold its rows with "Load more" under them, or the press does not bring the rest and take the button away; the rows hold no received, no approved or no paid invoice, no check with its number or no bank transfer with its reference, or one association alone; a figure's count is not the number of the rows of its state, or its amount not their sum in whole cents read from the page's own text, as when the mock's summary is not the sum of its rows; at 1440 by 960 the document is wider than the window; or the photograph cannot be written;
// no_claim=every request to /api/vendor-portal/ is answered by the test with made-up values: no vendor signs in, and no figure is the product's; how the page looks is judged by eye, not here; Chromium only, at one size of window; the days to pay are read as a sentence and not worked out from the rows. The page is photographed whole, as it opens under All, before "Load more" is pressed.
test("photographs a vendor's invoices under All, with the figures held to the rows", async ({
  page,
}) => {
  await answerVendorPortal(page);
  const main = page.getByRole("main");
  await page.goto("/vendor-portal?show=all");
  await expect(
    main.getByRole("heading", { name: "Your invoices", exact: true, level: 1 }),
  ).toBeVisible();
  const header = page.locator("header.app-header");
  await expect(header.locator(".brand")).toHaveText(VENDOR_COMPANY_NAME);
  await expect(header.locator(".who")).toHaveText(VENDOR_NAME);
  await expect(main.locator(".invoice-company")).toHaveText(
    `With ${VENDOR_COMPANY_NAME}.`,
  );
  const show = main.getByRole("navigation", { name: "Show", exact: true });
  await expect(show.getByRole("link")).toHaveText(["Not paid", "Paid", "All"]);
  await expect(show.locator('[aria-current="page"]')).toHaveText(["All"]);
  const table = main.locator("div.table-card").getByRole("table");
  await expect(table).toHaveCount(1);
  await expect(table.getByRole("columnheader")).toHaveText([
    "Invoice",
    "For",
    "Invoice day",
    "Amount",
    "Status",
    "Approved",
    "Paid",
  ]);

  // The first page with "Load more" under it, and then every invoice.
  const rows = table.locator("tbody tr");
  const more = main.getByRole("button", { name: "Load more", exact: true });
  await expect(rows).toHaveCount(VENDOR_ROWS.firstOfAll);
  await expect(more).toBeVisible();
  await more.click();
  await expect(rows).toHaveCount(VENDOR_ROWS.all);
  await expect(more).toHaveCount(0);
  expect(VENDOR_ROWS.all).toBeGreaterThan(VENDOR_ROWS.firstOfAll);

  // Every row, as the page writes it: the association, the amount, the
  // state, and for a paid invoice how it was paid.
  const read = await rows.evaluateAll((elements) =>
    elements.map((row) => {
      const cells = [...row.querySelectorAll("td")].map(
        (cell) => cell.textContent ?? "",
      );
      return {
        cells: cells.length,
        association: cells[1] ?? "",
        amount: cells[3] ?? "",
        state: cells[4] ?? "",
        how: row.querySelector(".invoice-how")?.textContent ?? null,
      };
    }),
  );
  expect(read).toHaveLength(VENDOR_ROWS.all);
  for (const row of read) {
    expect(row.cells).toBe(7);
  }
  // A received invoice, an approved one and a paid one; a check with its
  // number and a bank transfer with its reference; two associations.
  expect([...new Set(read.map((row) => row.state))].sort()).toEqual([
    "Approved",
    "Paid",
    "Received",
  ]);
  const hows = read.flatMap((row) => (row.how === null ? [] : [row.how]));
  expect(hows.some((how) => /^Check \d+$/.test(how))).toBe(true);
  expect(hows.some((how) => /^Bank transfer \S+$/.test(how))).toBe(true);
  expect(hows).toHaveLength(read.filter((row) => row.state === "Paid").length);
  expect(new Set(read.map((row) => row.association)).size).toBe(2);

  // The three figures are what the rows come to: for each state the
  // number of its rows with its noun, and their amounts added up in whole
  // cents, read from the page's own text.
  const figures = main.locator(".invoice-figures dl > div");
  await expect(figures.locator("dt")).toHaveText([
    "Received",
    "Approved",
    "Paid",
  ]);
  for (const [place, state] of ["Received", "Approved", "Paid"].entries()) {
    const own = read.filter((row) => row.state === state);
    expect(own.length, state).toBeGreaterThan(0);
    const figure = figures.nth(place).locator("dd");
    await expect(figure.nth(0), state).toHaveText(
      own.length === 1 ? "1 invoice" : `${own.length} invoices`,
    );
    const amount = (await figure.nth(1).textContent()) ?? "";
    expect(centsOfCell(amount), `what the ${state} invoices come to`).toBe(
      own.reduce((cents, row) => cents + centsOfCell(row.amount), 0),
    );
  }
  await expect(main.locator(".invoice-days")).toHaveText(
    /^Paid \d+ days? after the invoice's day, on average\.$/,
  );
  await expect(main.locator(".invoice-record")).toHaveText(
    `This is what ${VENDOR_COMPANY_NAME} holds on record. To ask about an invoice, write to them.`,
  );

  // The page as it opens under All, whole: the first page of the list,
  // with "Load more" under it. Nothing moves the page sideways.
  await page.reload();
  await expect(rows).toHaveCount(VENDOR_ROWS.firstOfAll);
  await expect(more).toBeVisible();
  await expect(show.locator('[aria-current="page"]')).toHaveText(["All"]);
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window).toBe(1440);
  expect(widths.document).toBeLessThanOrEqual(widths.window);
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, VENDOR_INVOICES);
});

// protects=criterion 16 of docs/specs/m3-5-a-vendors-own-view.md: the founder can look at the staff's page of a vendor with its card "Portal access" as it is drawn for an admin, with the world's data in it: the heading, the two lines under it, the state of the vendor's login and its button;
// fails_when=the page does not show its heading, its tables or the card; the card lacks its heading, the line that the product sends nothing or the company's sign-in address for its vendors; the card does not read "Disabled" with the one button Enable, which is what `vendor-portal.spec.ts` left; the card shows a link; the photograph cannot be written; or the page sends anything but the sign-in;
// no_claim=how the page looks is judged by eye, not here; Chromium only, at one width of window; the vendor is the one zz-vendor-choice.ts chooses from the world's files, and its login is the one `vendor-portal.spec.ts` made and disabled before this file ran: the photograph shows that one state, and the three others, a shown link among them, are the page tests' and are not photographed. The page is photographed whole.
test("photographs a vendor's page for staff with its card Portal access", async ({
  page,
}) => {
  const made = watchRequests(page);
  const chosen = chooseVendor();
  expect(chosen.name).toBeTruthy();
  const main = page.getByRole("main");

  // The vendor the helper chooses, found by its name and opened by its
  // link, with its tables shown.
  await signInAsAdmin(page);
  await page.goto("/vendors");
  await page.getByLabel("Search vendors").fill(chosen.name);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .locator("table.vendors")
    .getByRole("link", { name: chosen.name, exact: true })
    .click();
  await expect(page).toHaveURL(/\/vendors\/[0-9a-f-]{36}$/);
  await expect(
    main.getByRole("heading", { name: chosen.name, exact: true, level: 1 }),
  ).toBeVisible();
  await page.getByRole("table", { name: "By association" }).waitFor();
  await page.getByRole("table", { name: "By month" }).waitFor();
  await expect(
    page.getByRole("table", { name: "Bills", exact: true }).locator("tbody tr"),
  ).toHaveCount(chosen.billCount);

  // The card, with its reading in: the login `vendor-portal.spec.ts` made
  // for this vendor and then disabled.
  const card = main.locator("div.vendor-access");
  await expect(card).toHaveCount(1);
  await expect(
    card.getByRole("heading", { name: "Portal access", exact: true, level: 2 }),
  ).toBeVisible();
  await expect(card.locator("p.access-line")).toHaveText([
    "The product sends nothing. Copy the link and send it to the vendor yourself.",
    /^Vendors sign in at \S+\/vendor-portal\/signin\/[0-9a-f-]{36}$/,
  ]);
  await expect(card.locator("p.access-state .pill")).toHaveText(["Disabled"]);
  await expect(card.getByRole("button")).toHaveText(["Enable"]);
  await expect(card.locator("div.sign-up-link")).toHaveCount(0);
  await page.evaluate(() => window.scrollTo(0, 0));
  await photographWhole(page, VENDOR_PORTAL_ACCESS);

  // Nothing was sent that could change anything: the one request that is
  // not a GET is the sign-in.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=a run leaves every photograph of the list, so that none the founder looks at is an older run's;
// fails_when=a photograph was not taken in this run, was taken out of order or twice, or its file is missing or empty;
// no_claim=what a photograph shows is not looked at.
test("leaves every photograph of the list in var/look", () => {
  expect(taken).toEqual(NAMES);
  for (const name of NAMES) {
    expect(statSync(`${LOOK_DIR}/${name}.png`).size, name).toBeGreaterThan(0);
  }
});
