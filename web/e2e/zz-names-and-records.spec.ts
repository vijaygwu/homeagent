import { readFileSync } from "node:fs";
import {
  expect,
  type Locator,
  type Page,
  type Request,
  test,
} from "@playwright/test";
import {
  actorCell,
  labelOf,
  nameLineCount,
  nameLines,
  staffInPageOrder,
  worldStaff,
} from "./zz-names-file";
import { signInAsAdmin, watchRequests } from "./zz-staff";

// Names, the log as a file, and each agent's record
// (docs/specs/n1-names-and-records.md, N1-43 and N1-45), in a real browser
// and against the world as `make check` leaves it before this file: the
// staff's names are set, nine of the ten, by the script that runs before
// the first browser file; `assoc-001` alone has books; the first manager
// has approved the coding of one invoice email, changed one answer of a
// lender's questionnaire and finalized it, and changed January's report
// and made its packet; two invoice emails still need a person; and no
// month has been prepared for its last step yet. Its name puts it after
// every file that changes the world, and it issues no command: the one
// request a test of it makes that is not a GET is its sign-in.
//
// What a person is called is worked out in `zz-names-file.ts`, from the two
// files beside the world and from nothing the product answers. What the
// log holds is read from the log's own two readings with the page's
// session, and no number of its entries or of its actors is written here.
const WIDE = { width: 1440, height: 960 };
const SMALL = { width: 390, height: 844 };
const ZONE = "America/Los_Angeles";

const ADMIN_EMAIL = "admin@example.com";
const MANAGER_EMAIL = "manager1@example.com";
const READ_ONLY_EMAIL = "readonly@example.com";

test.use({ viewport: WIDE, timezoneId: ZONE });

// A role in the page's words, by the role as the world's file stores it.
const ROLE_WORDS: Record<string, string> = {
  admin: "Admin",
  manager: "Manager",
  accountant: "Accountant",
  read_only: "Read only",
};

// The two lines under the Audit log's filters, word for word.
const NEVER_CHANGED =
  "Every call of a command is kept here. An entry is never changed or deleted.";
const DAYS_IN_UTC =
  "From and To are days in UTC. A time in the table is in your own time zone, and a file holds it in UTC.";

// The fourteen columns of the log's file. The last holds the kind of rule
// a thing of an inspection is of, as stored
// (docs/specs/m4-7-1-inspections.md).
const COLUMNS = [
  "Time (UTC)",
  "Actor",
  "Actor email",
  "Action",
  "Command",
  "Outcome",
  "Association",
  "What",
  "Invoice number",
  "Amount",
  "Day",
  "Month",
  "Version",
  "Rule kind",
];

// What stands between two values of a thing in the column What.
const BETWEEN = " · ";

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

function heading(page: Page, text: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level });
}

/** The texts of what a locator finds, in order. */
function texts(found: Locator): Promise<string[]> {
  return found.evaluateAll((elements) =>
    elements.map((element) => element.textContent ?? ""),
  );
}

/** How wide the document is, and how wide the window. */
function widths(page: Page): Promise<{ document: number; window: number }> {
  return page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
}

/** The document is no wider than the window: the page does not scroll
 * sideways. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const { document, window } = await widths(page);
  expect(window, where).toBe(SMALL.width);
  expect(document, where).toBeLessThanOrEqual(window);
}

/** Sign in as a staff member of the world; the page is then the
 * associations. */
async function signInAs(page: Page, email: string): Promise<void> {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/** A thing of an entry, as the log's reading sends it. */
type Thing = {
  kind: string;
  command_name: string | null;
  name: string | null;
  name_set: string | null;
  home: string | null;
  invoice_number: string | null;
  amount_cents: number | null;
  day: string | null;
  period: string | null;
  version: number | null;
  rule_kind: string | null;
};

/** An entry of the log, as its reading sends it: the names this file
 * reads. */
type Entry = {
  id: string;
  occurred_at: string;
  actor_type: string;
  actor_id: string | null;
  actor_label: string;
  actor_email: string | null;
  command_name: string;
  outcome: string;
  association_name: string | null;
  thing: Thing | null;
};

/** An actor of the log, as the reading of its actors sends one. */
type Actor = { type: string; id: string | null; label: string };

/** The log's actors, asked of their own reading with the page's
 * session. */
async function actorsOfTheLog(page: Page): Promise<Actor[]> {
  const answer = await page.request.get("/api/audit/actors");
  expect(answer.status()).toBe(200);
  return (await answer.json()).items;
}

/** The answers of the list's own reading under these parameters, asked
 * with the page's session, 200 entries at a time by the cursor, newest
 * first, until an answer comes with no cursor. */
async function pagesOfTheLog(
  page: Page,
  parameters: Record<string, string>,
): Promise<Entry[][]> {
  const pages: Entry[][] = [];
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: "200", ...parameters });
    if (cursor !== null) {
      query.set("cursor", cursor);
    }
    const answer = await page.request.get(`/api/audit?${query.toString()}`);
    expect(answer.status(), query.toString()).toBe(200);
    const body = await answer.json();
    pages.push(body.items);
    cursor = body.next_cursor;
  } while (cursor !== null);
  return pages;
}

/** Every entry the list's own reading gives under these parameters. */
async function entriesOfTheLog(
  page: Page,
  parameters: Record<string, string>,
): Promise<Entry[]> {
  return (await pagesOfTheLog(page, parameters)).flat();
}

/** The page's next answer of the list that was asked for under an actor's
 * filter. */
function underAnActor(page: Page) {
  return page.waitForResponse((response) => {
    const address = new URL(response.url());
    return (
      address.pathname === "/api/audit" &&
      address.searchParams.has("actor_type")
    );
  });
}

/** A row of the log's table, as the page draws it. */
type Shown = {
  datetime: string;
  title: string;
  actor: string;
  address: string | null;
  phrase: string;
  command: string;
  what: string;
  outcome: string;
  association: string;
};

/** The rows of the log's table, each by what its cells hold. */
function shownRows(rows: Locator): Promise<Shown[]> {
  return rows.evaluateAll((found) =>
    found.map((row) => {
      const cells = [...row.querySelectorAll("td")];
      const time = row.querySelector("time");
      return {
        datetime: time?.getAttribute("datetime") ?? "",
        title: time?.getAttribute("title") ?? "",
        actor: cells[1]?.textContent ?? "",
        address:
          cells[1]?.querySelector("span.actor-email")?.textContent ?? null,
        phrase: row.querySelector(".command-phrase")?.textContent ?? "",
        command: row.querySelector(".command-name")?.textContent ?? "",
        what: cells[3]?.textContent ?? "",
        outcome: cells[4]?.textContent ?? "",
        association: cells[5]?.textContent ?? "",
      };
    }),
  );
}

/** Presses "Load more" until the table holds this many rows, which is how
 * many the reading gives. */
async function loadEveryRow(page: Page, rows: Locator, wanted: number) {
  const more = page
    .getByRole("main")
    .getByRole("button", { name: "Load more", exact: true });
  for (
    let held = await rows.count();
    held < wanted;
    held = await rows.count()
  ) {
    await more.click();
    await expect(rows).not.toHaveCount(held);
  }
  await expect(rows).toHaveCount(wanted);
  await expect(more).toHaveCount(0);
}

/** A stored time to the second, in UTC, as the log's file holds one:
 * "2026-12-01T17:03:11.482913Z" is "2026-12-01 17:03:11 UTC". Worked out
 * from the text alone. */
function utcToTheSecond(stored: string): string {
  const found =
    /^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}:[0-9]{2}:[0-9]{2})(\.[0-9]+)?(Z|\+00:00)$/.exec(
      stored,
    );
  expect(found, stored).not.toBeNull();
  return `${found?.[1]} ${found?.[2]} UTC`;
}

/** An amount as a file holds one: a plain number with two decimals, with
 * no separator. Written by this file's own rule. */
function plainAmount(cents: number): string {
  const whole = Math.abs(cents);
  const text = `${Math.floor(whole / 100)}.${String(whole % 100).padStart(2, "0")}`;
  return cents < 0 ? `-${text}` : text;
}

/** The words of a thing's names, as the file's column What holds them:
 * what the page's cell What holds, less the values that have a column of
 * their own. The page writes five of them after the names. The sixth, the
 * kind of rule, it writes by the kind's name before what the thing is
 * called, after a command's phrase where the thing holds one
 * (docs/specs/m4-7-1-inspections.md). */
function namesOf(what: string, thing: Thing | null): string {
  if (thing === null) {
    return "";
  }
  const own = [
    thing.invoice_number,
    thing.amount_cents,
    thing.day,
    thing.period,
    thing.version,
  ].filter((value) => value !== null).length;
  const parts = what === "" ? [] : what.split(BETWEEN);
  const names = parts.slice(0, parts.length - own);
  if (thing.rule_kind !== null) {
    names.splice(thing.command_name === null ? 0 : 1, 1);
  }
  return names.join(BETWEEN);
}

/** A text as a field of the file, by this file's own writer: one
 * apostrophe before a text a sheet could read as a formula, and double
 * quotes around a field that holds a comma, a quote or a line end. */
function textField(value: string): string {
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

/** The log's file, written by this file's own writer: the header, then a
 * row for each row given, each ended by a carriage return and a line
 * feed. A row's tenth and eleventh fields, the amount and the day, are
 * written as they are; every other field is a text. */
function fileOf(rows: string[][]): Buffer {
  const lines = [COLUMNS.map(textField).join(",")];
  for (const row of rows) {
    lines.push(
      row
        .map((value, place) =>
          place === 9 || place === 10 ? value : textField(value),
        )
        .join(","),
    );
  }
  return Buffer.from(lines.map((line) => `${line}\r\n`).join(""), "utf8");
}

// protects=N1-43: every staff member of the world is shown by name, and the one who has none by the email address: the foot of the side navigation holds the signed-in person's label, the side navigation has a twelfth link, Staff, with no count, and the Staff page lists the ten people in the order of their labels, with a button on every row for an admin and a form that opens behind it and is cancelled;
// fails_when=the foot holds an email address for a person with a name, the twelfth link is missing, is not marked on /staff, carries a count or a description, the Staff page's rows are not the world's ten in the order of the helper's labels, a named person's cell does not hold the name of the world's file, the read-only member's does not hold "No name set", a row lacks its email, its role in words or its button, the form does not open under the table with the person's address and an empty field in the keyboard's place, Cancel leaves the form or sends anything, or the page sends anything but the sign-in;
// no_claim=Chromium only, at one size of window; no name is set, changed or removed here, so the form's three ways of sending and every refusal's words are the page tests'; the order is compared for the world's names, which are letters of ASCII.
test("the staff of the world are read by their names, and one by an email address", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  const nav = side(page);

  // The helper's order is the one the spec writes out: nine names and,
  // among them where its address sorts, the member who has none.
  const staff = staffInPageOrder();
  expect(staff.map((member) => member.label)).toEqual([
    "Dana Whitcombe",
    "Grace Okonkwo",
    "Mei-Ling Zhao",
    "Morgan Ellery",
    "Owen Halvorsen",
    "Priya Venkat",
    "Rafael Ibarrola",
    READ_ONLY_EMAIL,
    "Tessa Lindgren",
    "Tomas Villaseca",
  ]);
  expect(staff.filter((member) => member.name !== null)).toHaveLength(
    nameLineCount(),
  );
  expect(nameLineCount()).toBe(9);

  // The foot of the side navigation: the admin's label, a name.
  const who = page.locator("header.app-header .who");
  await expect(who).toHaveText(labelOf(ADMIN_EMAIL));
  expect(labelOf(ADMIN_EMAIL)).not.toContain("@");

  // The twelfth link, after the Audit log's, with no count.
  await expect(nav.getByRole("link")).toHaveCount(12);
  const link = nav.getByRole("link", { name: "Staff", exact: true });
  await expect(nav.getByRole("link").nth(11)).toHaveText("Staff");
  await expect(nav.getByRole("link").nth(10)).toContainText("Audit log");
  await expect(link).toHaveAttribute("href", "/staff");
  await expect(link.locator(".place-label")).toHaveText("Staff");
  // The three counts have arrived, and none is the twelfth link's.
  await expect(nav.locator(".place-count")).toHaveCount(3);
  await expect(link.locator(".place-count")).toHaveCount(0);
  expect(await link.getAttribute("aria-describedby")).toBeNull();
  await expect(link.locator("svg")).toHaveAttribute("aria-hidden", "true");

  // The Staff page, by its link.
  await link.click();
  await expect(page).toHaveURL(/\/staff$/);
  await expect(heading(page, "Staff")).toBeVisible();
  await expect(link).toHaveAttribute("aria-current", "page");
  await expect(nav.locator('[aria-current="page"]')).toHaveCount(1);
  await expect(main.locator("p.staff-note")).toHaveText(
    "A person is shown by name wherever the product names them, and by email address where no name is set. The email address is what a person signs in with.",
  );
  const table = main.locator(".table-card table.staff");
  await expect(main.locator(".table-card")).toHaveCount(1);
  expect(await texts(table.locator("thead th"))).toEqual([
    "Name",
    "Email",
    "Role",
    "Change",
  ]);
  const rows = table.locator("tbody tr");
  await expect(rows).toHaveCount(staff.length);
  for (const [place, member] of staff.entries()) {
    const cells = rows.nth(place).locator("td");
    await expect(cells).toHaveCount(4);
    await expect(cells.nth(0), member.email).toHaveText(
      member.name ?? "No name set",
    );
    await expect(cells.nth(1), member.email).toHaveText(member.email);
    await expect(cells.nth(2), member.email).toHaveText(
      ROLE_WORDS[member.role] ?? "",
    );
    // As the admin: a button on every row, by whether a name is set.
    await expect(cells.nth(3).getByRole("button"), member.email).toHaveText(
      member.name === null ? "Set a name" : "Change the name",
    );
  }
  // Nine by a name, and one with the plain words and their own address.
  await expect(table.locator("span.staff-no-name")).toHaveCount(1);
  const unnamed = rows.filter({
    has: page.getByRole("cell", { name: READ_ONLY_EMAIL, exact: true }),
  });
  await expect(unnamed).toHaveCount(1);
  await expect(unnamed.locator("td").first()).toHaveText("No name set");
  await expect(unnamed.locator("td").nth(2)).toHaveText("Read only");

  // No form is open at first. The button of the member with no name opens
  // it, under the table, with the keyboard in its one field.
  const form = main.locator("form.staff-form");
  await expect(form).toHaveCount(0);
  const opener = unnamed.getByRole("button", {
    name: "Set a name",
    exact: true,
  });
  await opener.click();
  await expect(form).toHaveCount(1);
  await expect(
    form.getByRole("heading", {
      name: `Name for ${READ_ONLY_EMAIL}`,
      level: 2,
    }),
  ).toBeVisible();
  const field = form.getByRole("textbox", { name: "Name", exact: true });
  await expect(field).toHaveValue("");
  await expect(field).toBeFocused();
  await expect(field).toHaveAttribute("maxlength", "100");
  await expect(
    form.getByRole("button", { name: "Save the name", exact: true }),
  ).toBeDisabled();
  // A person with no name is offered no removal.
  await expect(
    form.getByRole("button", { name: "Remove the name", exact: true }),
  ).toHaveCount(0);
  const [tableBox, formBox] = [
    await table.boundingBox(),
    await form.boundingBox(),
  ];
  expect((tableBox?.y ?? 0) + (tableBox?.height ?? 0)).toBeLessThanOrEqual(
    formBox?.y ?? 0,
  );
  // Cancel closes it, gives the keyboard back to the row's button, and
  // sends nothing.
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(opener).toBeFocused();
  await expect(rows).toHaveCount(staff.length);
  await expect(main.locator(".staff-message")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=N1-43: a person who is no admin is offered a button on their own row of the Staff page and on no other, and is shown by their name at the foot of the side navigation;
// fails_when=signed in as the first manager the foot does not hold that person's name, the Staff page offers no button, more than one, or one on another person's row, or the page sends anything but the sign-in;
// no_claim=Chromium only; the page only chooses who is offered a button: that the server refuses a manager who names another person is the server tests'; an accountant and a read-only member are tried by the page tests.
test("as the first manager the Staff page offers one button, on that person's own row", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAs(page, MANAGER_EMAIL);
  const main = page.getByRole("main");
  await expect(page.locator("header.app-header .who")).toHaveText(
    labelOf(MANAGER_EMAIL),
  );
  await page.goto("/staff");
  await expect(heading(page, "Staff")).toBeVisible();
  const rows = main.locator("table.staff tbody tr");
  await expect(rows).toHaveCount(worldStaff().length);
  await expect(rows.getByRole("button")).toHaveCount(1);
  const own = rows.filter({
    has: page.getByRole("cell", { name: MANAGER_EMAIL, exact: true }),
  });
  await expect(own).toHaveCount(1);
  await expect(own.locator("td").first()).toHaveText(labelOf(MANAGER_EMAIL));
  await expect(own.getByRole("button")).toHaveText("Change the name");
  await expect(main.locator("form.staff-form")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=N1-43: the Audit log is read by actor and by day in the world: the row of the filters follows the title and the two lines follow it; the filter Actor holds the actors the log holds, the staff by their labels; with the first manager chosen every row is that person's, with the address under the name, and the rows are the reading's own; the entries that gave the world's staff their names are the system's, each with an address and the name it set; and a day keeps that day's entries;
// fails_when=something stands between the title and the filters, a line is missing, reworded or out of its place, the filter Actor holds another list than "All" and the labels of the reading of the log's actors in its order, a staff member's choice is not the label the world's files give, the staff do not stand before the agents and the system last, a row under the manager's filter holds another actor or lacks the address under the name, the rows differ from the entries the reading gives under the same parameters, the entries of the new command are not as many as the file of names has lines, one of them is not the system's on one line or does not hold its address and its name under What, a day's filter shows an entry of another day, a day of 2020 shows an entry, or the page sends anything but the sign-in;
// no_claim=Chromium only, in the zone of Los Angeles; no number of entries or of actors is written here: each is read from the log's two readings with the page's session, so a reading that is wrong the same way on both sides is not seen here, and the server tests hold the filters to rows a test stores; the day tried is the one the world was loaded on.
test("the Audit log is read by one actor, by one command and by a day", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const rows = main.locator("table.audit tbody tr");
  await expect(rows).toHaveCount(50);

  // From its top: the title, the row of the filters directly after it,
  // the two lines, the row of the button, and the table's card.
  expect(
    await main.locator("h1 + *").evaluate((element) => element.className),
  ).toBe("filters");
  expect(await texts(main.locator(".filters + p.log-note"))).toEqual([
    NEVER_CHANGED,
  ]);
  expect(
    await texts(main.locator(".filters + p.log-note + p.log-note")),
  ).toEqual([DAYS_IN_UTC]);
  await expect(main.locator("p.log-note")).toHaveCount(2);
  await expect(
    main.locator("p.log-note + p.log-note + div.table-tools"),
  ).toHaveCount(1);
  await expect(main.locator("div.table-tools + div.table-card")).toHaveCount(1);
  expect(
    await texts(
      main.locator(".filters label > select, .filters label > input"),
    ),
  ).toHaveLength(5);

  // The five filters, in their order.
  const outcome = main.getByRole("combobox", { name: "Outcome", exact: true });
  const action = main.getByRole("combobox", { name: "Action", exact: true });
  const actor = main.getByRole("combobox", { name: "Actor", exact: true });
  const from = main.getByLabel("From", { exact: true });
  const to = main.getByLabel("To", { exact: true });
  for (const one of [outcome, action, actor, from, to]) {
    await expect(one).toBeVisible();
  }
  const lefts: number[] = [];
  for (const one of [outcome, action, actor, from, to]) {
    lefts.push((await one.boundingBox())?.x ?? -1);
  }
  expect([...lefts].sort((first, second) => first - second)).toEqual(lefts);

  // Actor: "All", and then the actors the log holds, by their labels, in
  // the reading's order: the staff, then the agents, then the system.
  const actors = await actorsOfTheLog(page);
  expect(actors.length).toBeGreaterThan(0);
  await expect(actor.locator("option")).toHaveCount(actors.length + 1);
  expect(await texts(actor.locator("option"))).toEqual([
    "All",
    ...actors.map((one) => one.label),
  ]);
  const kinds = actors.map((one) => one.type);
  expect(
    [...kinds].sort((first, second) => rank(first) - rank(second)),
  ).toEqual(kinds);
  // Each staff member once, by the label the world's two files give, in
  // the order of the labels in lower case.
  const people = actors.filter((one) => one.type === "staff");
  const labels = worldStaff().map((member) => member.label);
  expect(people.length).toBeGreaterThan(0);
  expect(new Set(people.map((one) => one.label)).size).toBe(people.length);
  for (const person of people) {
    expect(labels, person.label).toContain(person.label);
  }
  const lowered = people.map((one) => one.label.toLowerCase());
  expect([...lowered].sort()).toEqual(lowered);
  expect(people.map((one) => one.label)).toContain(labelOf(MANAGER_EMAIL));
  // The agents by their names, and the system last, in its own word.
  expect(actors.filter((one) => one.type === "agent").length).toBeGreaterThan(
    0,
  );
  expect(actors.at(-1)).toEqual({ type: "system", id: null, label: "system" });
  // An actor of the reading holds a type, an id and a label, and no address.
  for (const one of actors) {
    expect(Object.keys(one).sort()).toEqual(["id", "label", "type"]);
  }

  // The first manager chosen: the list is asked for that one actor, every
  // row's Actor is the name with the address under it, and the rows are
  // the entries the reading gives under the same parameters.
  const manager = people.find((one) => one.label === labelOf(MANAGER_EMAIL));
  expect(manager?.id).toBeTruthy();
  const answered = underAnActor(page);
  await actor.selectOption({ label: labelOf(MANAGER_EMAIL) });
  const first = await answered;
  const sent = new URL(first.url()).searchParams;
  expect([sent.get("actor_type"), sent.get("actor_id")]).toEqual([
    "staff",
    manager?.id,
  ]);
  await expect(rows).toHaveCount((await first.json()).items.length);
  const theirs = await entriesOfTheLog(page, {
    actor_type: "staff",
    actor_id: manager?.id ?? "",
  });
  expect(theirs.length).toBeGreaterThan(0);
  await loadEveryRow(page, rows, theirs.length);
  const shown = await shownRows(rows);
  expect(shown.map((row) => row.datetime)).toEqual(
    theirs.map((entry) => entry.occurred_at),
  );
  expect(shown.map((row) => row.command)).toEqual(
    theirs.map((entry) => entry.command_name),
  );
  for (const [place, row] of shown.entries()) {
    expect(row.actor, `row ${place}`).toMatch(actorCell(MANAGER_EMAIL));
    expect(row.address, `row ${place}`).toBe(MANAGER_EMAIL);
    expect(row.association, `row ${place}`).toBe(
      theirs[place]?.association_name ?? "Company",
    );
  }
  for (const entry of theirs) {
    expect([entry.actor_type, entry.actor_id]).toEqual(["staff", manager?.id]);
    expect([entry.actor_label, entry.actor_email]).toEqual([
      labelOf(MANAGER_EMAIL),
      MANAGER_EMAIL,
    ]);
  }
  await expect(rows.locator("span.actor-email")).toHaveCount(theirs.length);

  // Action on the new command, with every actor: the entries that gave
  // the world's staff their names, as many as the file has lines, each of
  // the system, on one line, with the person's address and the name the
  // file gives them under What.
  await actor.selectOption({ label: "All" });
  await action.selectOption({ label: "Change a staff member's name" });
  await expect(rows).toHaveCount(nameLineCount());
  const named = await shownRows(rows);
  for (const row of named) {
    expect(row.command).toBe("set_staff_name");
    expect(row.phrase).toBe("Changed a staff member's name");
    expect(row.actor).toBe("system");
    expect(row.address).toBeNull();
  }
  const emails = new Map(
    worldStaff().map((member) => [member.key, member.email]),
  );
  expect(named.map((row) => row.what).sort()).toEqual(
    nameLines()
      .map((line) => `${emails.get(line.key)}${BETWEEN}${line.name}`)
      .sort(),
  );
  expect(named.map((row) => row.what)).toContain(
    `${MANAGER_EMAIL}${BETWEEN}${labelOf(MANAGER_EMAIL)}`,
  );

  // From and To on the UTC day of the newest entry, taken from its
  // `datetime`: the rows are that day's, the first the reading gives.
  await action.selectOption({ label: "All" });
  await expect(rows).toHaveCount(50);
  const newest =
    (await rows.first().locator("time").getAttribute("datetime")) ?? "";
  const day = newest.slice(0, 10);
  expect(day).toMatch(/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/);
  const ofBothDays = page.waitForResponse((response) => {
    const query = new URL(response.url()).searchParams;
    return (
      new URL(response.url()).pathname === "/api/audit" &&
      query.get("from_day") === day &&
      query.get("to_day") === day
    );
  });
  await from.fill(day);
  await to.fill(day);
  await ofBothDays;
  const ofTheDay: Entry[] = (
    await (
      await page.request.get(
        `/api/audit?limit=50&from_day=${day}&to_day=${day}`,
      )
    ).json()
  ).items;
  expect(ofTheDay.length).toBeGreaterThan(0);
  await expect(rows).toHaveCount(ofTheDay.length);
  const thatDay = await shownRows(rows);
  expect(thatDay.map((row) => row.datetime)).toEqual(
    ofTheDay.map((entry) => entry.occurred_at),
  );
  for (const row of thatDay) {
    expect(row.datetime.slice(0, 10)).toBe(day);
    // The exact UTC value over the time holds the same day.
    expect(row.title.slice(0, 10)).toBe(day);
  }

  // Both on a day of 2020: nothing, in the page's own words, and the
  // filters and the two lines stay.
  await from.fill("2020-01-01");
  await to.fill("2020-01-01");
  await expect(
    main.getByText("No activity yet", { exact: true }),
  ).toBeVisible();
  await expect(rows).toHaveCount(0);
  await expect(main.locator("div.table-tools")).toHaveCount(0);
  await expect(main.locator("p.log-note")).toHaveCount(2);
  await expect(actor).toBeVisible();
  await expect(from).toHaveValue("2020-01-01");

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** Where a type of actor stands in the filter: the staff, the agents, the
 * system. */
function rank(type: string): number {
  return ["staff", "agent", "system"].indexOf(type);
}

// protects=N1-43: the log is taken away as a file the page makes itself: under the first manager's filter a press on "Download CSV" raises one download, `audit-log.csv`, asks nothing but the list's own reading with that filter, and the file's bytes are a header of fourteen columns and one row for each entry the page lists when everything is loaded, with the time in UTC, the address in a column of its own and a thing's values as data;
// fails_when=a press raises no download or two, asks anything that is no GET of the list with `limit=200` and the manager's filter, suggests another name, or the file's bytes differ from the bytes this file writes with its own writer from the entries the reading gives and the rows the page draws: a row more or fewer than the page lists, another order, a time that is not the title of the row's time, a missing address, a thing written as the page words it, an amount with a separator or a month in words;
// no_claim=Chromium only, which raises a download for the link the page presses: where a person's browser saves a file and how a sheet opens it are not tried; the phrase, the outcome's words, the association and the names of a thing are taken from the row the page draws, so a word that is wrong on the page is wrong the same way in what this file writes; the limit of 10,000 entries is the page tests' and the build's own measurement.
test("a press on Download CSV saves the manager's entries of the log, made in the page", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const rows = main.locator("table.audit tbody tr");
  await expect(rows).toHaveCount(50);

  const actors = await actorsOfTheLog(page);
  const manager = actors.find(
    (one) => one.type === "staff" && one.label === labelOf(MANAGER_EMAIL),
  );
  expect(manager?.id).toBeTruthy();
  const filter = { actor_type: "staff", actor_id: manager?.id ?? "" };
  const answered = underAnActor(page);
  await main
    .getByRole("combobox", { name: "Actor", exact: true })
    .selectOption({ label: labelOf(MANAGER_EMAIL) });
  await expect(rows).toHaveCount((await (await answered).json()).items.length);
  const pages = await pagesOfTheLog(page, filter);
  const entries = pages.flat();
  expect(entries.length).toBeGreaterThan(0);
  // Everything loaded: the page lists every entry of the filter.
  await loadEveryRow(page, rows, entries.length);
  const shown = await shownRows(rows);

  // The rows this file writes, entry for entry, in the page's order.
  const wanted: string[][] = [];
  for (const [place, entry] of entries.entries()) {
    const row = shown[place] as Shown;
    expect(row.datetime, `row ${place}`).toBe(entry.occurred_at);
    // The time is the title of the row's time element.
    expect(row.title, `row ${place}`).toBe(utcToTheSecond(entry.occurred_at));
    // The address of the file's own column is the text under the label,
    // or the label itself for a person with no name.
    expect(row.address ?? row.actor, `row ${place}`).toBe(entry.actor_email);
    const thing = entry.thing;
    wanted.push([
      utcToTheSecond(entry.occurred_at),
      entry.actor_label,
      entry.actor_email ?? "",
      row.phrase,
      entry.command_name,
      row.outcome,
      row.association,
      namesOf(row.what, thing),
      thing?.invoice_number ?? "",
      thing === null || thing.amount_cents === null
        ? ""
        : plainAmount(thing.amount_cents),
      thing?.day ?? "",
      thing?.period ?? "",
      thing === null || thing.version === null ? "" : String(thing.version),
      thing?.rule_kind ?? "",
    ]);
  }

  // The press: one download, and nothing asked but the list's own reading
  // with the filter as it stands, 200 at a time.
  const asked: Request[] = [];
  const listen = (request: Request) => asked.push(request);
  let downloads = 0;
  const count = () => {
    downloads += 1;
  };
  page.on("request", listen);
  page.on("download", count);
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    main.getByRole("button", { name: "Download CSV", exact: true }).click(),
  ]);
  const path = await file.path();
  // The button can be pressed again: the file is made.
  await expect(
    main.getByRole("button", { name: "Download CSV", exact: true }),
  ).toBeEnabled();
  page.off("request", listen);
  page.off("download", count);
  expect(downloads).toBe(1);
  const ofTheServer = asked.filter(
    (request) => !request.url().startsWith("blob:"),
  );
  // As many requests as this file's own reading of the same entries made.
  expect(ofTheServer.length).toBe(pages.length);
  for (const [place, request] of ofTheServer.entries()) {
    const address = new URL(request.url());
    expect(request.method()).toBe("GET");
    expect(address.pathname).toBe("/api/audit");
    expect([...address.searchParams.keys()]).toEqual(
      place === 0
        ? ["limit", "actor_type", "actor_id"]
        : ["limit", "actor_type", "actor_id", "cursor"],
    );
    expect(address.searchParams.get("limit")).toBe("200");
    expect(address.searchParams.get("actor_type")).toBe("staff");
    expect(address.searchParams.get("actor_id")).toBe(manager?.id);
  }

  // The file: its name, and byte for byte what this file writes.
  expect(file.suggestedFilename()).toBe("audit-log.csv");
  const bytes = readFileSync(path);
  expect(bytes.equals(fileOf(wanted))).toBe(true);
  const lines = bytes.toString("utf8").split("\r\n");
  expect(lines[0]).toBe(COLUMNS.join(","));
  // A header and a row for each entry, and the last row ended.
  expect(lines).toHaveLength(entries.length + 2);
  expect(lines.at(-1)).toBe("");
  // No mark before the header.
  expect(bytes[0]).toBe("T".charCodeAt(0));
  // The address stands in its own column on every row, beside the name.
  for (const row of wanted) {
    expect([row[1], row[2]]).toEqual([labelOf(MANAGER_EMAIL), MANAGER_EMAIL]);
    expect(row[0]).toMatch(
      /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC$/,
    );
  }
  // A thing is data: the bill the manager's approval recorded holds its
  // number and its amount as a plain number, and a packet its month as
  // stored.
  const bills = wanted.filter((row) => row[8] === "DEMO-0001");
  expect(bills.length).toBeGreaterThan(0);
  for (const bill of bills) {
    expect(bill[9]).toBe("1250.00");
    expect(bill[7]).not.toContain("1,250.00");
    expect(bill[7]).not.toContain("DEMO-0001");
  }
  const packets = wanted.filter((row) => row[4] === "make_board_packet");
  expect(packets.length).toBeGreaterThan(0);
  expect(packets.map((row) => row[11])).toContain("2025-02");
  for (const packet of packets) {
    expect(packet[11]).toMatch(/^[0-9]{4}-[0-9]{2}$/);
    expect(packet[12]).toMatch(/^[0-9]+$/);
  }
  // The kind of rule of an inspection's thing stands in the last column,
  // as stored: the manager recorded findings, a notice, a closing and a
  // rule line in `inspections.spec.ts`.
  const ofAKind = wanted.filter((row) => row[13] !== "");
  expect(ofAKind.length).toBeGreaterThan(0);
  for (const row of ofAKind) {
    expect(row[13]).toMatch(/^(lawn|trash_containers|vehicles)$/);
  }
  const text = bytes.toString("utf8");
  expect(text).not.toContain("1,250.00");
  expect(text).not.toContain("Feb 2025");

  // The page is as it was: the same rows, the filter as it stood, and no
  // line of a failure.
  await expect(rows).toHaveCount(entries.length);
  await expect(main.getByRole("alert")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

// The nine cards, as the files before this one leave the world: a card's
// name, its rows in order, each a label and a whole number, and the line
// under its counts where it has one. The fifth is the Inspection agent's
// (docs/specs/m4-7-2-photograph-reading.md), which reads nothing before
// every file of this folder has run: its eleven rows hold nothing. The
// sixth is the Owner reply agent's
// (docs/specs/m4-2-2-owner-reply-agent.md), which drafts nothing before
// every browser file but its own and the inbox's has run: its seven rows
// hold nothing. The seventh is the Homeowner assistant's
// (docs/specs/m4-3-homeowner-assistant.md), which is asked nothing before
// the owners' questions' own file runs: its six rows hold nothing. The
// eighth is the Architectural request agent's
// (docs/specs/m4-8-architectural-request-agent.md), which is sent nothing
// before the architectural requests' own script runs: its six rows hold
// nothing. The ninth is the Onboarding agent's
// (docs/specs/m5-1-association-onboarding.md), which is asked for nothing
// before the last browser file of all: its six rows hold nothing.
const CARDS: { name: string; rows: [string, string][]; note: string | null }[] =
  [
    {
      name: "Invoice agent",
      rows: [
        ["To decide", "0"],
        ["Carried out as proposed", "1"],
        ["Carried out after a change", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "2"],
        ["Then recorded by hand", "0"],
        ["Then set aside", "0"],
      ],
      note: null,
    },
    {
      name: "Lender questionnaire agent",
      rows: [
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Carried out after a change", "1"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
      ],
      note: null,
    },
    {
      name: "Board report agent",
      rows: [
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "1"],
        ["Stopped: a person was needed", "0"],
      ],
      note: "A draft that a manager changed before making the packet is counted under Rejected. The record does not tie a packet to a draft.",
    },
    {
      name: "Close agent",
      rows: [
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
      ],
      note: "The first three rows count steps, and the close of one month is several steps. The last row counts months.",
    },
    {
      name: "Inspection agent",
      rows: [
        ["Photographs read", "0"],
        ["Nothing found", "0"],
        ["Handed to a person", "0"],
        ["Findings proposed", "0"],
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
        ["Closings proposed", "0"],
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
      ],
      note: null,
    },
    {
      name: "Owner reply agent",
      rows: [
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Carried out after a change", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
        ["Then replied to by hand", "0"],
        ["Then set aside", "0"],
      ],
      note: "A draft that cites a figure of an account can be finalized as drafted only on the day it was drafted. Later the figures are read again, and the draft is counted under Carried out after a change. So is a reply a person wrote after the draft was rejected: the record does not compare a reply with its draft.",
    },
    {
      name: "Homeowner assistant",
      rows: [
        ["To decide", "0"],
        ["Posted with no person between", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
        ["Its owner then asked for a person", "0"],
      ],
      note: "An answer that a person posted with the figures of now, or replied past, is counted under Rejected. The last row counts answers that are counted above as well.",
    },
    {
      name: "Architectural request agent",
      rows: [
        ["Requests read", "0"],
        ["Days proposed", "0"],
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
      ],
      note: "A proposed day that a person did not use, since they recorded another or the request was decided first, is counted under Rejected.",
    },
    {
      name: "Onboarding agent",
      rows: [
        ["Requests read", "0"],
        ["Groups of rules proposed", "0"],
        ["To decide", "0"],
        ["Carried out as proposed", "0"],
        ["Rejected", "0"],
        ["Stopped: a person was needed", "0"],
      ],
      note: "A group that a person recorded with a rule changed is counted under Rejected, and so is one that a later reading replaced. The first and the last row count requests.",
    },
  ];

/** A card of the Agents page, by its agent's name. */
function card(page: Page, name: string): Locator {
  return page.getByRole("main").getByRole("region", { name, exact: true });
}

// protects=N1-43: above the runs the Agents page shows, for each of the nine agents, what became of its proposals in the world as the earlier browser files leave it: the invoice agent's one coding carried out as proposed and two emails it stopped on, with nothing a person did after; the lender questionnaire agent's one draft carried out after a change; the board report agent's one draft rejected, with the line that says a changed report is counted so; the fourth agent's card with four zeros, since no month is prepared yet; the fifth agent's card, the Inspection agent's, with eleven zeros, since no photograph is read yet; the sixth agent's card, the Owner reply agent's, with seven zeros and its line on a draft that cites a figure, since no reply is drafted yet; the seventh agent's card, the Homeowner assistant's, with six zeros and its line on what is counted under Rejected, since no owner has asked yet; the eighth agent's card, the Architectural request agent's, with six zeros and its line on what is counted under Rejected, since no owner has asked to change a home yet; and the ninth agent's card, the Onboarding agent's, with six zeros and its line on what is counted under Rejected, since no documents were asked for yet;
// fails_when=the heading, a card, its name, a row, its label or its number is missing, out of order or another than written here, a count the record cannot establish has a row, a card holds a rate, a percentage or a pill, the line under the cards or the heading "Runs" is missing, the runs' table is not under it, a card is drawn on a run's own page, or the page sends anything but the sign-in;
// no_claim=Chromium only; the numbers are what the scripts and the browser files before this one leave, written out here, so a change of what those files do moves them; the card of the fourth agent after its month is carried out, the invoice agent's last two rows after a person finished its emails, the fifth agent's card once it has read a round, the sixth agent's card once it has drafted, the seventh agent's once an owner has asked, the eighth's once it has read a request, and the ninth's once it has read an association's documents, are not read here: those presses, that reading and those drafts come after this file, and the fifth card's and the sixth card's counts are then read by each agent's own browser file, which runs alone.
test("the Agents page shows what became of each agent's proposals, above the runs", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(
    heading(page, "What became of each agent's proposals", 2),
  ).toBeVisible();

  // Nine cards, in the reading's order.
  const cards = main.locator("section.agent-card");
  await expect(cards).toHaveCount(CARDS.length);
  expect(await texts(cards.locator("h3"))).toEqual(
    CARDS.map((one) => one.name),
  );
  for (const wanted of CARDS) {
    const one = card(page, wanted.name);
    await expect(one).toHaveCount(1);
    await expect(
      one.getByRole("heading", { name: wanted.name, exact: true, level: 3 }),
    ).toBeVisible();
    // One line on what the agent does and that a person decides.
    await expect(one.locator("p.agent-card-line")).toHaveCount(1);
    const counts = one.locator("dl > div");
    await expect(counts, wanted.name).toHaveCount(wanted.rows.length);
    const held: [string, string][] = [];
    for (let place = 0; place < wanted.rows.length; place += 1) {
      held.push([
        (await counts.nth(place).locator("dt").textContent()) ?? "",
        (await counts.nth(place).locator("dd").textContent()) ?? "",
      ]);
    }
    expect(held, wanted.name).toEqual(wanted.rows);
    if (wanted.note === null) {
      await expect(one.locator("p.agent-card-note")).toHaveCount(0);
    } else {
      await expect(one.locator("p.agent-card-note")).toHaveText(wanted.note);
    }
    // No rate, no percentage, no score and no pill.
    const words = (await one.textContent()) ?? "";
    expect(words).not.toContain("%");
    expect(words.toLowerCase()).not.toContain("rate");
    expect(words.toLowerCase()).not.toContain("score");
    expect(words.toLowerCase()).not.toContain("accuracy");
    await expect(one.locator(".pill")).toHaveCount(0);
  }
  // The invoice agent's last two rows stand set in under its fifth.
  const invoice = card(page, "Invoice agent").locator("dl > div");
  await expect(
    card(page, "Invoice agent").locator("dl > div.part"),
  ).toHaveCount(2);
  const [fifth, sixth] = [
    await invoice.nth(4).locator("dt").boundingBox(),
    await invoice.nth(5).locator("dt").boundingBox(),
  ];
  expect(sixth?.x ?? 0).toBeGreaterThan(fifth?.x ?? 0);

  // The line under the cards, and the runs under their own heading.
  await expect(main.locator("p.records-note")).toHaveText(
    "Counted from what this company's records hold today. A count says what people decided. It does not say how well an agent works.",
  );
  await expect(heading(page, "Runs", 2)).toBeVisible();
  await expect(
    main.locator("h2.runs-heading + div.table-card table.runs"),
  ).toHaveCount(1);
  expect(await texts(main.locator("table.runs thead th"))).toEqual([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  const cardsBox = await main.locator("div.agent-cards").boundingBox();
  const runsBox = await main.locator("table.runs").boundingBox();
  expect((cardsBox?.y ?? 0) + (cardsBox?.height ?? 0)).toBeLessThanOrEqual(
    runsBox?.y ?? 0,
  );
  // Side by side where there is room: at this width the first two cards
  // stand in one row.
  const [first, second] = [
    await cards.nth(0).boundingBox(),
    await cards.nth(1).boundingBox(),
  ];
  expect(second?.y).toBe(first?.y);
  expect(second?.x ?? 0).toBeGreaterThan(first?.x ?? 0);

  // A run's own page holds no card.
  await main.locator("table.runs tbody tr a.row-link").first().click();
  await expect(page).toHaveURL(/\/agents\/[a-z-]+:[0-9a-f-]{36}$/);
  await expect(main.locator("table.run-steps")).toBeVisible();
  await expect(main.locator("section.agent-card")).toHaveCount(0);
  await expect(main.locator("h2.records-heading")).toHaveCount(0);

  expect(made).toEqual(["POST /api/auth/login"]);
});

type CardStyle = {
  boxShadow: string;
  background: string;
  borderTop: string;
  radius: string;
};

/** What a browser makes of a card: what it is drawn with. */
function styleOf(found: Locator): Promise<CardStyle> {
  return found.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      boxShadow: style.boxShadow,
      background: style.backgroundColor,
      borderTop: style.borderTopWidth,
      radius: style.borderTopLeftRadius,
    };
  });
}

const NO_CARD: CardStyle = {
  boxShadow: "none",
  background: "rgba(0, 0, 0, 0)",
  borderTop: "0px",
  radius: "0px",
};

// protects=N1-45: on a telephone the Staff page, also with its form open, the Audit log with its five filters, its two lines and the row of its button, and the Agents page with its cards are no wider than the window: the Staff page's table scrolls inside its card, the cards stand one under another, and on /staff the twelfth link stands wholly in the row of links; and on paper an agent's card is no card, and the Staff page's buttons, its form and the row of "Download CSV" are not printed;
// fails_when=at 390 by 844 the document is wider than the window on one of the three pages, the Staff page's table does not scroll inside its card, the form is not in the page, a card stands beside another, the twelfth link is cut off on /staff; under print media a card keeps its ground, border, corners or shadow, a button of a row or the form of the Staff page shows, the row of "Download CSV" shows, or what is printed is gone with them; or the page sends anything but the sign-in;
// no_claim=Chromium only; one size of small window; print is checked by the styles a browser computes under print media, not on paper; how the pages look is judged from the photographs.
test("the Staff page, the Audit log and the cards fit a telephone, and print without what is of the screen alone", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");
  const nav = side(page);
  await page.setViewportSize(SMALL);

  // The Staff page, with its form open.
  await page.goto("/staff");
  await expect(heading(page, "Staff")).toBeVisible();
  const rows = main.locator("table.staff tbody tr");
  await expect(rows).toHaveCount(worldStaff().length);
  await expectNoSidewaysScroll(page, "the staff");
  // The twelfth link is marked and stands wholly in the row.
  const link = nav.getByRole("link", { name: "Staff", exact: true });
  await expect(link).toHaveAttribute("aria-current", "page");
  await expect(link).toBeInViewport({ ratio: 1 });
  const [box, around] = [await link.boundingBox(), await nav.boundingBox()];
  expect(box?.x ?? 0).toBeGreaterThanOrEqual(around?.x ?? 0);
  expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(
    (around?.x ?? 0) + (around?.width ?? 0),
  );
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  // The table is wider than the window: it scrolls inside its card.
  const staffCard = main.locator("div.table-card");
  expect(
    await staffCard.evaluate((element) => ({
      scrolls: element.scrollWidth > element.clientWidth,
      overflow: getComputedStyle(element).overflowX,
    })),
  ).toEqual({ scrolls: true, overflow: "auto" });
  const opener = rows
    .filter({
      has: page.getByRole("cell", { name: READ_ONLY_EMAIL, exact: true }),
    })
    .getByRole("button", { name: "Set a name", exact: true });
  await opener.scrollIntoViewIfNeeded();
  await opener.click();
  const form = main.locator("form.staff-form");
  await expect(form).toBeVisible();
  await expect(
    form.getByRole("textbox", { name: "Name", exact: true }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "the staff, the form open");
  // The form stands in the card, which was moved sideways to reach the
  // button: its field, which holds the keyboard, is wholly in the window.
  await expect(
    form.getByRole("textbox", { name: "Name", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  await expect(
    form.getByRole("button", { name: "Cancel", exact: true }),
  ).toBeInViewport({ ratio: 1 });

  // The same page on paper: the table is printed, and neither the rows'
  // buttons nor the form.
  await page.emulateMedia({ media: "print" });
  await expect(main.locator("table.staff")).toBeVisible();
  await expect(rows.first().locator("td").nth(1)).toBeVisible();
  await expect(form).toBeHidden();
  for (const button of await rows
    .getByRole("button", { includeHidden: true })
    .all()) {
    await expect(button).toBeHidden();
  }
  await expect(main.locator("table.staff td.staff-change button")).toHaveCount(
    worldStaff().length,
  );
  await expect(nav).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  await expect(form).toBeVisible();

  // The Audit log: five filters that wrap, two lines, the row of the
  // button, and a table that scrolls inside its card.
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(50);
  await expect(main.locator("p.log-note")).toHaveCount(2);
  const tools = main.locator("div.table-tools");
  await expect(
    tools.getByRole("button", { name: "Download CSV", exact: true }),
  ).toBeVisible();
  await expectNoSidewaysScroll(page, "the audit log");
  for (const label of ["Outcome", "Action", "Actor"]) {
    const field = main.getByRole("combobox", { name: label, exact: true });
    await expect(field).toBeVisible();
    const place = await field.boundingBox();
    expect((place?.x ?? 0) + (place?.width ?? 0), label).toBeLessThanOrEqual(
      SMALL.width,
    );
  }
  for (const label of ["From", "To"]) {
    const field = main.getByLabel(label, { exact: true });
    await expect(field).toBeVisible();
    const place = await field.boundingBox();
    expect((place?.x ?? 0) + (place?.width ?? 0), label).toBeLessThanOrEqual(
      SMALL.width,
    );
  }
  expect(
    await main
      .locator("div.table-card")
      .evaluate((element) => getComputedStyle(element).overflowX),
  ).toBe("auto");
  // On paper the row of the button is not printed, and the table is.
  await page.emulateMedia({ media: "print" });
  await expect(tools).toBeHidden();
  await expect(main.locator("table.audit tbody tr").first()).toBeVisible();
  await expect(main.locator("p.log-note").first()).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  await expect(tools).toBeVisible();

  // The Agents page: the cards stand one under another, each as wide as
  // the page lets it be, and the runs' table scrolls inside its card.
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  const cards = main.locator("section.agent-card");
  await expect(cards).toHaveCount(CARDS.length);
  await expect(main.locator("table.runs tbody tr").first()).toBeVisible();
  await expectNoSidewaysScroll(page, "the agents");
  let above = await cards.nth(0).boundingBox();
  for (let place = 1; place < CARDS.length; place += 1) {
    const below = await cards.nth(place).boundingBox();
    expect(below?.x, `card ${place}`).toBe(above?.x);
    expect(below?.y ?? 0, `card ${place}`).toBeGreaterThanOrEqual(
      (above?.y ?? 0) + (above?.height ?? 0),
    );
    expect((below?.x ?? 0) + (below?.width ?? 0)).toBeLessThanOrEqual(
      SMALL.width,
    );
    above = below;
  }
  // On a screen a card is a card.
  const drawn = await styleOf(cards.first());
  expect(drawn.boxShadow).not.toBe("none");
  expect(drawn.background).not.toBe(NO_CARD.background);
  expect(drawn.borderTop).not.toBe("0px");
  expect(drawn.radius).not.toBe("0px");
  // On paper it is none, and its words are still there.
  await page.emulateMedia({ media: "print" });
  for (let place = 0; place < CARDS.length; place += 1) {
    expect(await styleOf(cards.nth(place)), `card ${place}`).toEqual(NO_CARD);
    await expect(cards.nth(place).locator("h3")).toBeVisible();
    await expect(cards.nth(place).locator("dl > div").first()).toBeVisible();
  }
  await page.emulateMedia({ media: "screen" });

  expect(made).toEqual(["POST /api/auth/login"]);
});
