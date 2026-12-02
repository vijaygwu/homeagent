// The list of the Owner emails page
// (docs/specs/m4-2-1-owner-emails.md, "The list", and criterion 18): what
// it opens on and asks, its choice and its open email in the address, a
// row's four cells, whose record a sender's address is on, in the spec's
// seven sentences, and what the read-only role is offered.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import { dayInWords } from "../../dates";
import { NOT_FINISHED, OWNER_EMAIL, pillClass, STATES } from "../../states";
import { json } from "../../test/helpers";
import {
  ACTING,
  address,
  detail,
  detailOf,
  LIST,
  LIST_PATH,
  page,
  RECORD_SENTENCES,
  ROLES,
  renderPage,
  row,
  staff,
  stub,
} from "./support";

const NEW = row(1, "new");
const REPLIED = row(2, "replied", {
  received_date: "2025-03-04",
  subject: "Late fees",
});
const SET_ASIDE = row(3, "set_aside", {
  received_date: "2025-03-03",
  subject: "",
});

/** The rows of the list's table, each as the texts of its cells. */
function cells(): string[][] {
  return Array.from(
    document.querySelectorAll(".owner-email-table tbody tr"),
  ).map((line) =>
    Array.from(line.querySelectorAll("td")).map(
      (cell) => cell.textContent ?? "",
    ),
  );
}

/** The requests of the list so far, as they were written: those of an
 * email's own reading aside. */
function listRequests(seen: () => string[]): string[] {
  return seen().filter((request) => request.startsWith(`${LIST}?`));
}

// protects=M4-2-1 criterion 18, "The list", and look rule 13: the list opens on the emails that are not finished and asks for them with `status=waiting`; the choice has the four the spec names, in its order, each in its words, the first the one table's word; a choice is kept in the address and asks with its stored value, and "All" with none; and with nothing waiting the page says so and leads to every email;
// fails_when=the list opens on every email or on another choice, asks with no status or with `new`, a choice is missing, out of order, worded otherwise or writes "Not finished" itself, a choice is not put in the address or is asked with another value, "All" is asked with a status, a value of the address that is no choice is taken for one, or an empty list under "Not finished" offers no way to every email;
// no_claim=the answers are stubbed: that `status=waiting` selects the emails that are not finished is the server's test. A browser file follows the choice against the real server.
test("the list opens on Not finished and asks status=waiting, and a choice is kept in the address", async () => {
  const { seen } = stub({
    [LIST]: (request) => {
      const asked = new URL(request.url).searchParams.get("status");
      return json(
        200,
        page(
          asked === "waiting"
            ? [NEW]
            : asked === "replied"
              ? [REPLIED]
              : asked === "set_aside"
                ? [SET_ASIDE]
                : [NEW, REPLIED, SET_ASIDE],
        ),
      );
    },
  });
  renderPage(staff("manager"));
  await screen.findByRole("link", { name: "A second dog" });
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Owner emails",
  );
  // Under the title, for every reader: the product sends nothing.
  const note = screen.getByRole("heading", { level: 1 }).nextElementSibling;
  expect([note?.tagName, note?.textContent]).toEqual([
    "P",
    "The product sends nothing. A reply here is a letter for you to send.",
  ]);

  // It opened on those that are not finished: nothing in the address, and
  // one request, with `waiting`.
  expect(address()).toBe("/owner-emails");
  expect(listRequests(seen)).toEqual([
    `GET ${LIST_PATH}?status=waiting&limit=50`,
  ]);
  expect(cells()).toHaveLength(1);

  // The four choices, in order, the first chosen. The first is the word
  // the other lists open on, taken from the one table.
  const choice = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(
    Array.from(choice.options).map((option) => [option.value, option.text]),
  ).toEqual([
    ["", "Not finished"],
    ["replied", "Replied"],
    ["set_aside", "Set aside"],
    ["all", "All"],
  ]);
  expect(choice.options[0]?.text).toBe(NOT_FINISHED);
  expect(choice.value).toBe("");

  // Each choice is kept in the address, and asks with its stored value.
  await userEvent.selectOptions(choice, "Replied");
  await screen.findByRole("link", { name: "Late fees" });
  expect(address()).toBe("/owner-emails?status=replied");
  await userEvent.selectOptions(choice, "Set aside");
  await screen.findByRole("link", { name: "(no subject)" });
  expect(address()).toBe("/owner-emails?status=set_aside");
  // "All" asks with no status.
  await userEvent.selectOptions(choice, "All");
  await waitFor(() => expect(cells()).toHaveLength(3));
  expect(address()).toBe("/owner-emails?status=all");
  // And back to the first, which leaves the address bare.
  await userEvent.selectOptions(choice, NOT_FINISHED);
  await waitFor(() => expect(cells()).toHaveLength(1));
  expect(address()).toBe("/owner-emails");
  expect(listRequests(seen)).toEqual([
    `GET ${LIST_PATH}?status=waiting&limit=50`,
    `GET ${LIST_PATH}?status=replied&limit=50`,
    `GET ${LIST_PATH}?status=set_aside&limit=50`,
    `GET ${LIST_PATH}?limit=50`,
    `GET ${LIST_PATH}?status=waiting&limit=50`,
  ]);
});

// protects=M4-2-1, "The list": a value of the address that is no choice is ignored, `new` among them, which is a status and no choice, so the page shows what is not finished; and where nothing waits the page says so and leads to every email, at the same address;
// fails_when=`?status=new` or a made-up value is sent on to the server or shown as a choice, or an empty list under "Not finished" says only that there is nothing, with no link, or its link drops the open email;
// no_claim=the answers are stubbed.
test("a value of the address that is no choice shows what is not finished, and an empty list leads to every email", async () => {
  const { seen } = stub({ [LIST]: () => json(200, page([])) });
  for (const value of ["new", "waiting", "finished", ""]) {
    const view = renderPage(staff("manager"), `/owner-emails?status=${value}`);
    const link = await screen.findByRole("link", { name: "Show all emails" });
    expect(link.parentElement?.textContent, value).toBe(
      "No email waits. Show all emails",
    );
    expect(link.getAttribute("href"), value).toBe("/owner-emails?status=all");
    expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe(
      "",
    );
    view.unmount();
    queryClient.clear();
  }
  expect(new Set(listRequests(seen))).toEqual(
    new Set([`GET ${LIST_PATH}?status=waiting&limit=50`]),
  );

  // Under another choice an empty list says so, with no link.
  renderPage(staff("manager"), "/owner-emails?status=replied");
  expect((await screen.findByText("No emails to show.")).tagName).toBe("P");
  expect(screen.queryByRole("link", { name: "Show all emails" })).toBeNull();
});

// protects=M4-2-1 criterion 18 and "The list": a row holds the day received in words, by `dayInWords`, the sender's line as written with whose record its address is on under it, the subject as the row's link, "(no subject)" for none, and the status as a pill by `ownerEmail` of the one table: "To answer" on amber, "Replied" on green, "Set aside" on grey; the table has those four columns and stands in the card that scrolls;
// fails_when=a day is shown as stored or by another function, the sender's line is changed, the record's line is missing or stands in a column of its own, the subject is no link or an empty one reads empty, a status has other words or another colour or is no pill, the page writes a pill's class itself, a column is added, or the table stands outside `div.table-card`;
// no_claim=the answers are stubbed; how the row looks, and that the list is no wider than its card, is the photographs' and a browser file's.
test("a row holds the day in words, the sender's line with its record, the subject as its link and the status as a pill", async () => {
  stub({ [LIST]: () => json(200, page([NEW, REPLIED, SET_ASIDE])) });
  renderPage(staff("manager"), "/owner-emails?status=all");
  await screen.findByRole("link", { name: "A second dog" });

  const table = document.querySelector("table.owner-email-table");
  expect(table?.parentElement?.className).toBe("table-card");
  expect(
    Array.from(table?.querySelectorAll("thead th") ?? []).map((heading) => [
      heading.textContent,
      heading.getAttribute("scope"),
    ]),
  ).toEqual([
    ["Received", "col"],
    ["From", "col"],
    ["Subject", "col"],
    ["Status", "col"],
  ]);
  const record =
    "On the record of Imogen Vale, owner of home 101, Abbott Townhomes";
  const from = "Imogen Vale <imogen.vale@example.com>";
  expect(cells()).toEqual([
    ["Mar 5, 2025", `${from}${record}`, "A second dog", "To answer"],
    ["Mar 4, 2025", `${from}${record}`, "Late fees", "Replied"],
    ["Mar 3, 2025", `${from}${record}`, "(no subject)", "Set aside"],
  ]);
  // The day is the one `dayInWords` writes.
  expect(cells()[0]?.[0]).toBe(dayInWords(NEW.received_date));

  const lines = Array.from(table?.querySelectorAll("tbody tr") ?? []);
  for (const [place, item] of [NEW, REPLIED, SET_ASIDE].entries()) {
    const line = lines[place] as HTMLElement;
    // The sender's line and the record's, each an element of its own in
    // the one cell.
    const second = line.querySelectorAll("td")[1];
    expect(
      Array.from(second?.children ?? []).map((part) => [
        part.className,
        part.textContent,
      ]),
    ).toEqual([
      ["owner-email-from", from],
      ["owner-email-record", record],
    ]);
    // The subject is the row's one link, to the email's own address.
    const links = within(line).getAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0]?.getAttribute("href")).toBe(
      `/owner-emails/${item.id}?status=all`,
    );
    expect(links[0]?.className).toBe("row-link");
    // The status: one pill, by the one table.
    const pills = line.querySelectorAll(".pill");
    expect(pills).toHaveLength(1);
    expect(pills[0]?.className).toBe(pillClass(OWNER_EMAIL[item.status]));
    expect(pills[0]?.textContent).toBe(OWNER_EMAIL[item.status].text);
    expect(pills[0]?.parentElement?.tagName).toBe("TD");
  }
  // The three states, as the spec's table gives them.
  expect(STATES.ownerEmail).toBe(OWNER_EMAIL);
  expect(lines.map((line) => line.querySelector(".pill")?.className)).toEqual([
    "pill amber",
    "pill green",
    "pill grey",
  ]);
});

// protects=M4-2-1 criterion 18 and "Who sent it": each of the four standings reads in its words in the list, for an address on one person's record and for one on several people's: the spec's seven sentences, with the record's name, the home's label and its association, or how many people and how many homes; the sentence says whose record the address is on, and never who wrote;
// fails_when=a sentence differs from the spec's by a letter, the plural forms are used for one person or the singular for two, the number of people stands where the number of homes should, the home or its association is left out, or an address on no record is said to be somebody's;
// no_claim=the answers are stubbed with a sender of each standing; that the server gives an address its standing by the one rule is the server's test.
test.each(RECORD_SENTENCES)(
  "in the list an address on the record of %s reads in the spec's words",
  async (_, sender, sentence) => {
    stub({
      [LIST]: () =>
        json(
          200,
          page([row(1, "new", { sender }), row(2, "replied", { sender })]),
        ),
    });
    renderPage(staff("manager"), "/owner-emails?status=all");
    await screen.findAllByRole("link", { name: "A second dog" });
    const records = Array.from(
      document.querySelectorAll(".owner-email-table .owner-email-record"),
    ).map((line) => line.textContent);
    // In the row of an email that waits and of a finished one alike.
    expect(records).toEqual([sentence, sentence]);
    // The sender's line stays as the email wrote it.
    expect(
      Array.from(document.querySelectorAll(".owner-email-from")).map(
        (line) => line.textContent,
      ),
    ).toEqual([
      "Imogen Vale <imogen.vale@example.com>",
      "Imogen Vale <imogen.vale@example.com>",
    ]);
  },
);

// protects=M4-2-1 criterion 18 and look rule 13: an open email is kept in the address, its row is marked and its link says so, the pane stands only while the address names an email, the choice of the list stays in the address when an email is opened and when it is closed, and another choice keeps the open email;
// fails_when=the list has a pane with no email named or none with one, the open row is not marked or another is, opening or closing an email drops the list's choice, the link "Close" leads elsewhere than the list, or changing the choice closes the email;
// no_claim=the answers are stubbed; that the pane stands beside the list, and before it in a small window, is the style sheet's test and a browser file's.
test("an open email is kept in the address and its row is marked, and the choice stays", async () => {
  stub({
    [LIST]: () => json(200, page([NEW, REPLIED])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
    [detailOf(REPLIED)]: () => json(200, detail(REPLIED)),
  });
  renderPage(staff("manager"), "/owner-emails?status=all");
  const link = await screen.findByRole("link", { name: "A second dog" });
  // The list stands alone: no pane, and no row marked.
  expect(document.querySelector(".owner-email-pane")).toBeNull();
  expect(document.querySelector("tr.chosen")).toBeNull();
  expect(link.hasAttribute("aria-current")).toBe(false);

  await userEvent.click(link);
  await screen.findByRole("heading", { level: 2, name: "A second dog" });
  expect(address()).toBe(`/owner-emails/${NEW.id}?status=all`);
  const marked = () =>
    Array.from(document.querySelectorAll("tr.chosen")).map(
      (line) => line.querySelector("a")?.textContent,
    );
  expect(marked()).toEqual(["A second dog"]);
  expect(
    screen
      .getAllByRole("link")
      .filter((one) => one.getAttribute("aria-current") === "page")
      .map((one) => one.textContent),
  ).toEqual(["A second dog"]);
  // The pane follows the list in the page.
  const columns = document.querySelector(".owner-email-columns");
  expect(
    Array.from(columns?.children ?? []).map((part) => part.className),
  ).toEqual(["owner-email-list", "owner-email-pane"]);

  // Another email: the mark follows, and the choice stays.
  await userEvent.click(screen.getByRole("link", { name: "Late fees" }));
  await screen.findByRole("heading", { level: 2, name: "Late fees" });
  expect(address()).toBe(`/owner-emails/${REPLIED.id}?status=all`);
  expect(marked()).toEqual(["Late fees"]);

  // Another choice keeps the open email.
  await userEvent.selectOptions(screen.getByLabelText("Status"), "Replied");
  expect(address()).toBe(`/owner-emails/${REPLIED.id}?status=replied`);
  expect(document.querySelector(".owner-email-pane")).not.toBeNull();

  // "Close" leads back to the list, with the choice kept.
  const close = within(
    document.querySelector(".owner-email-pane") as HTMLElement,
  ).getByRole("link", { name: "Close" });
  expect(close.getAttribute("href")).toBe("/owner-emails?status=replied");
  await userEvent.click(close);
  expect(address()).toBe("/owner-emails?status=replied");
  expect(document.querySelector(".owner-email-pane")).toBeNull();
  expect(document.querySelector("tr.chosen")).toBeNull();
});

// protects=M4-2-1 criterion 18 and vendor record rule 10: the page reads who is signed in from the session the app holds and asks nothing for it: an admin, a manager and an accountant are offered the button that opens the form; the read-only role, and a page drawn with nobody signed in, read the list and are offered no button;
// fails_when=the read-only role or a page with no session is drawn the button "Add an owner's email", one of the three roles is not, the list is hidden from a reader who may not act, or the page asks the server who is signed in;
// no_claim=the answers are stubbed; that the server refuses the read-only role's call is the server's test. What an open email offers each role is the pane's own test.
test("the three roles are offered the button that adds an email, and the read-only role reads the list with no button", async () => {
  for (const role of ROLES) {
    const { seen } = stub({ [LIST]: () => json(200, page([NEW])) });
    const view = renderPage(staff(role));
    await screen.findByRole("link", { name: "A second dog" });
    expect(
      screen.queryAllByRole("button").map((button) => button.textContent),
      role,
    ).toEqual(ACTING.includes(role) ? ["Add an owner's email"] : []);
    // The list is read whoever reads it, and nothing else was asked.
    expect(cells(), role).toHaveLength(1);
    expect(seen(), role).toEqual([`GET ${LIST_PATH}?status=waiting&limit=50`]);
    view.unmount();
    queryClient.clear();
  }

  // With no session: the list, and no button.
  const { seen } = stub({ [LIST]: () => json(200, page([NEW])) });
  renderPage(null);
  await screen.findByRole("link", { name: "A second dog" });
  expect(screen.queryAllByRole("button")).toEqual([]);
  expect(seen()).toEqual([`GET ${LIST_PATH}?status=waiting&limit=50`]);
});

// protects=M4-2-1, "Reading": the list is read a page at a time, newest first as the server gives it: "Load more" asks for the next page with the cursor the last one gave, under the same choice, and is gone when there is no next page; a list that cannot be read says so, with a way to try again;
// fails_when=the next page is asked with no cursor, with another status or by a second request for the first page, the rows of the second page take the place of the first's, the page sorts the rows, the button stays after the last page, or a failed reading shows an empty list;
// no_claim=the answers are stubbed with two pages of one row each.
test("Load more asks for the next page under the same choice, and a list that cannot be read says so", async () => {
  let fails = false;
  const { seen } = stub({
    [LIST]: (request) => {
      if (fails) {
        return json(500, { detail: "Server error" });
      }
      const cursor = new URL(request.url).searchParams.get("cursor");
      return json(
        200,
        cursor === null ? page([REPLIED], "next-one") : page([NEW]),
      );
    },
  });
  renderPage(staff("read_only"), "/owner-emails?status=all");
  await screen.findByRole("link", { name: "Late fees" });
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await screen.findByRole("link", { name: "A second dog" });
  // In the server's order: the first page's row, then the second's.
  expect(cells().map((line) => line[2])).toEqual(["Late fees", "A second dog"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    `GET ${LIST_PATH}?limit=50`,
    `GET ${LIST_PATH}?limit=50&cursor=next-one`,
  ]);

  // A list that cannot be read.
  fails = true;
  await userEvent.selectOptions(screen.getByLabelText("Status"), "Set aside");
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the emails. Try again");
  expect(document.querySelector("table.owner-email-table")).toBeNull();
  fails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await screen.findByRole("link", { name: "Late fees" });
});
