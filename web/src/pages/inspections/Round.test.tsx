// One round of an association (docs/specs/m4-7-1-inspections.md, "A
// round", criteria 8, 21 and 22, and
// docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages"): the
// heading, the filter and its place in the address, the table of the
// photographs with what each row says, Load more, the photograph open
// beside the list and the browser's Back, who is offered a button, and a
// copy that takes no photograph in. What the agent's reading adds to a
// row and to the round is held in `RoundReadings.test.tsx`.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { StaffUser } from "../../api/client";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  address,
  drawRound,
  goBack,
  HOME_0044,
  LIST_ROUTE,
  listed,
  PHOTOGRAPH_0042,
  PHOTOGRAPH_0043,
  PHOTOGRAPH_0044,
  photograph,
  photographRoute,
  photographs,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0042,
  ROW_0043,
  ROW_0044,
} from "../../test/inspectionRound";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  MANAGER,
  READ_ONLY,
  READING_ROUTE,
  reading,
  signedInAs,
} from "../../test/inspections";
import { Inspections } from "../Inspections";

const ROWS = [ROW_0042, ROW_0043, ROW_0044];
// The list's reading, as the list of what was asked writes it.
const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs`;
const NOTE =
  "“Nothing found” and “Not read” each say only that no finding is recorded here.";
const UPLOADS_OFF = "Photographs cannot be added or withdrawn on this copy.";

/** The table of the round's photographs, named by the round's heading. */
function table(): HTMLElement {
  return screen.getByRole("table", { name: "Round of Feb 12, 2025" });
}

/** The rows of the table's body: for each, the label, the street, the
 * words of its state and the lines of its findings. */
function rows(): (string | null)[][] {
  return Array.from(table().querySelectorAll("tbody tr")).map((row) => {
    const [home, findings] = Array.from(row.children);
    return [
      home?.querySelector("a")?.textContent ?? null,
      home?.querySelector(".inspection-street")?.textContent ?? null,
      ...Array.from(findings?.querySelectorAll("p, td > span") ?? []).map(
        (line) => line.textContent,
      ),
    ];
  });
}

function filter(): HTMLSelectElement {
  return screen.getByLabelText("Show") as HTMLSelectElement;
}

/** The words of the page's buttons, in the page's order. */
function buttons(): (string | null)[] {
  return screen.queryAllByRole("button").map((button) => button.textContent);
}

// protects=a person reads a round as the spec has it: the heading "Round of" and the day in words, the filter Show with its seven choices, which opens on the photographs that are not finished, and a table of two columns in a card that scrolls: the home, with its label and its street under it, and what the photograph has come to, the words of its state, one of five, and under them each finding with its kind and what was seen; a finding that was taken back says "Withdrawn" beside its kind and its photograph needs a person; and under the table, in the card, the sentence that a photograph with no finding says only that nobody recorded one;
// fails_when=the heading is missing, is no heading of the second level or prints the day as stored, the filter has another name, another choice, another order or opens on another choice, the list is asked with another state or without a limit, a column is missing or headed otherwise, a row lacks its label, its street, the words of its state, a finding's kind or what was seen, a state's words are no pill of the state's colour, "Withdrawn" is missing beside a finding that was taken back or stands beside one that was not, the table is not in `div.table-card`, or the sentence is missing, worded otherwise or stands outside the card;
// no_claim=the list is stubbed with three rows; that the server puts a photograph whose finding was taken back among those that need a person, and orders the rows by label, is the server's tests'. jsdom lays nothing out: that the card scrolls and the page does not is the browser file's.
test("a round is a heading, a filter that opens on not finished, and a table of homes and findings in a card", async () => {
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
  });
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });

  // The heading, and the filter with its seven choices.
  const heading = screen.getByRole("heading", { level: 2 });
  expect(heading.textContent).toBe("Round of Feb 12, 2025");
  expect(
    Array.from(filter().options).map((option) => [option.text, option.value]),
  ).toEqual([
    ["Not finished", "unfinished"],
    ["Needs a person", "needs_person"],
    ["Finding proposed", "finding_proposed"],
    ["Not read", "not_read"],
    ["Nothing found", "nothing_found"],
    ["Finding recorded", "finding_recorded"],
    ["All", "all"],
  ]);
  expect(filter().selectedOptions[0]?.text).toBe("Not finished");
  expect(filter().closest(".inspection-tools")).not.toBeNull();
  // The list was asked once, under that choice, fifty at a time.
  expect(fetched.seen()).toEqual([`${LIST}?state=unfinished&limit=50`]);
  // The address holds no choice until a person makes one.
  expect(address()).toBe(ROUND_PAGE);

  // Two columns.
  expect(
    Array.from(table().querySelectorAll("thead th")).map((cell) => [
      cell.textContent,
      cell.getAttribute("scope"),
    ]),
  ).toEqual([
    ["Home", "col"],
    ["Findings", "col"],
  ]);
  // The two photographs that are not finished: one nobody has read or
  // looked at, which shows the state's words alone, and one whose finding
  // was taken back, which needs a person, shows the finding and says so
  // beside its kind.
  expect(rows()).toEqual([
    ["0043", "14 Birch Hollow", "Not read"],
    [
      "0044",
      "7 Cedar Row",
      "Needs a person",
      "Vehicles Withdrawn",
      "A trailer stands on the driveway.",
    ],
  ]);
  const [none, takenBack] = Array.from(table().querySelectorAll("tbody tr"));
  // The state's words are a pill of the state's colour, and so is the
  // word of a finding that was taken back: each is asked of the one table.
  const pills = (row: Element | undefined) =>
    Array.from(row?.querySelectorAll(".pill") ?? []).map((pill) => [
      pill.className,
      pill.textContent,
      pill.parentElement?.className,
    ]);
  expect(pills(none)).toEqual([
    ["pill grey", "Not read", "inspection-row-state"],
  ]);
  expect(pills(takenBack)).toEqual([
    ["pill amber", "Needs a person", "inspection-row-state"],
    ["pill grey", "Withdrawn", "inspection-finding-kind"],
  ]);

  // The table stands in a card that scrolls, and the sentence under it,
  // in the card.
  const card = table().parentElement as HTMLElement;
  expect([card.tagName, card.className]).toEqual(["DIV", "table-card"]);
  const note = card.lastElementChild;
  expect([note?.tagName, note?.className, note?.textContent]).toEqual([
    "P",
    "inspection-note",
    NOTE,
  ]);
  expect(table().nextElementSibling).toBe(note);
  // No photograph is open, and no row is marked.
  expect(document.querySelector(".inspection-pane")).toBeNull();
  expect(table().querySelectorAll("tr.chosen")).toHaveLength(0);

  // Under "Finding recorded": the state's words, the finding with its
  // kind and what was seen, and no "Withdrawn".
  await userEvent.selectOptions(filter(), "Finding recorded");
  await waitFor(() =>
    expect(rows()).toEqual([
      [
        "0042",
        "961 Ashlee Grove",
        "Finding recorded",
        "Lawn",
        "The front lawn has not been mowed and weeds stand above the door's sill.",
      ],
    ]),
  );
  expect(pills(table().querySelector("tbody tr") ?? undefined)).toEqual([
    ["pill blue", "Finding recorded", "inspection-row-state"],
  ]);
});

// protects=look rule 13 and the spec's "keeps the choice in the address": the choice of the filter stands in the address as `?state=`, so that a link to a round and the browser's Back show the list a person was reading; `unfinished` and a state are asked of the server as that value, and All, `?state=all`, is asked with no state at all, which is how the server lists every photograph; an address with no choice, or with one that is none of the seven, opens on not finished;
// fails_when=a choice is not written to the address or is written under another name or value, All is asked with a state, a state is asked for under All's address, an address that holds a choice opens on another, a value that is no choice is sent to the server, which answers 422 for one, or changing the filter closes the photograph that is open;
// no_claim=the list is stubbed and answers by the state it is asked with; the address is read from the router of the test.
test("the filter's choice stands in the address, and All is asked with no state", async () => {
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
    [photographRoute(PHOTOGRAPH_0043)]: () => json(200, photograph()),
  });
  drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  const open = `photograph=${PHOTOGRAPH_0043}`;

  await userEvent.selectOptions(filter(), "All");
  expect(address()).toBe(`${ROUND_PAGE}?state=all&${open}`);
  await waitFor(() => expect(rows()).toHaveLength(3));
  expect(rows().map((row) => row[0])).toEqual(["0042", "0043", "0044"]);
  expect(filter().selectedOptions[0]?.text).toBe("All");

  await userEvent.selectOptions(filter(), "Finding recorded");
  expect(address()).toBe(`${ROUND_PAGE}?state=finding_recorded&${open}`);
  await waitFor(() => expect(rows()).toHaveLength(1));

  await userEvent.selectOptions(filter(), "Not finished");
  expect(address()).toBe(`${ROUND_PAGE}?state=unfinished&${open}`);
  await waitFor(() => expect(rows()).toHaveLength(2));

  // A state of its own is a choice too, and is asked as itself.
  await userEvent.selectOptions(filter(), "Needs a person");
  expect(address()).toBe(`${ROUND_PAGE}?state=needs_person&${open}`);
  await waitFor(() => expect(rows().map((row) => row[0])).toEqual(["0044"]));
  await userEvent.selectOptions(filter(), "Not read");
  expect(address()).toBe(`${ROUND_PAGE}?state=not_read&${open}`);
  await waitFor(() => expect(rows().map((row) => row[0])).toEqual(["0043"]));

  // What the list was asked with, choice by choice: the fourth was held
  // already, and is asked again since the address names it anew.
  const asked = fetched.seen().filter((request) => request.startsWith(LIST));
  expect(asked.slice(0, 3)).toEqual([
    `${LIST}?state=unfinished&limit=50`,
    `${LIST}?limit=50`,
    `${LIST}?state=finding_recorded&limit=50`,
  ]);
  expect(asked.slice(-2)).toEqual([
    `${LIST}?state=needs_person&limit=50`,
    `${LIST}?state=not_read&limit=50`,
  ]);
  for (const request of asked.slice(3, -2)) {
    expect(request).toBe(`${LIST}?state=unfinished&limit=50`);
  }
  // The photograph stayed open throughout.
  expect(document.querySelector(".inspection-pane")).not.toBeNull();
});

// protects=an address that holds a choice opens the list under it, so that a link a person was sent, or kept, shows what it showed; and a value that is no choice of the filter, the first piece's `no_finding` among them, is not sent to the server, which would refuse it, but is read as no choice;
// fails_when=`?state=all` opens on another choice or asks with a state, `?state=finding_recorded`, `?state=needs_person` or `?state=not_read` opens on not finished, or `?state=` with a value that is none of the seven is sent on or shows no list;
// no_claim=eight addresses, each drawn alone; the list is stubbed.
test.each([
  ["?state=all", "All", "?limit=50", 3],
  [
    "?state=finding_recorded",
    "Finding recorded",
    "?state=finding_recorded&limit=50",
    1,
  ],
  ["?state=unfinished", "Not finished", "?state=unfinished&limit=50", 2],
  ["?state=needs_person", "Needs a person", "?state=needs_person&limit=50", 1],
  ["?state=not_read", "Not read", "?state=not_read&limit=50", 1],
  ["?state=no_finding", "Not finished", "?state=unfinished&limit=50", 2],
  ["?state=cured", "Not finished", "?state=unfinished&limit=50", 2],
  ["?state=", "Not finished", "?state=unfinished&limit=50", 2],
])(
  "the address %s opens the list under %s",
  async (search, choice, asked, count) => {
    const fetched = stubFetch({
      [LIST_ROUTE]: (request) => listed(request, ROWS),
    });
    drawRound(`${ROUND_PAGE}${search}`);
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    expect(filter().selectedOptions[0]?.text).toBe(choice);
    expect(fetched.seen()).toEqual([`${LIST}${asked}`]);
    expect(rows()).toHaveLength(count);
  },
);

// protects=a round of more photographs than one reading holds is read to its end: Load more stands under the card while the server says there is more, as the Audit log has it, asks for what follows the last row, and adds the rows under those that were there;
// fails_when=the button is missing while `next_cursor` is there, stays once it is not, asks without the cursor or with another state, replaces the rows in the place of adding to them, or stands inside the card;
// no_claim=the list is stubbed with two pages of one row each; the server's cursor is its own, and its tests hold that no row is skipped or sent twice.
test("Load more stands under the card while there is more, and adds the next rows", async () => {
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-0043"
        ? json(200, photographs([ROW_0044]))
        : json(200, photographs([ROW_0043], { next_cursor: "after-0043" })),
  });
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  expect(rows().map((row) => row[0])).toEqual(["0043"]);

  const more = screen.getByRole("button", { name: "Load more" });
  expect(more.className).toBe("load-more");
  // Under the card, and not in it.
  expect(more.previousElementSibling?.className).toBe("table-card");

  await userEvent.click(more);
  await waitFor(() =>
    expect(rows().map((row) => row[0])).toEqual(["0043", "0044"]),
  );
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(fetched.seen()).toEqual([
    `${LIST}?state=unfinished&limit=50`,
    `${LIST}?state=unfinished&cursor=after-0043&limit=50`,
  ]);
});

// protects=M4-7-1 criterion 21 and look rule 13: a home's label is the link that opens its photograph beside the list, at an address that holds it, and the open row is marked; the pane is drawn only while a photograph is open, after the list in the page; its link Close leads back to the list; and the browser's Back returns from an open photograph to the list as it stood, under the same choice of the filter and with the rows that were loaded, without asking the list again;
// fails_when=the label is no link or leads to an address without the photograph or without the filter's choice, the open row is not marked or another is, the marked link does not say it is the current one, a pane is drawn with no photograph open or stands before the list in the page, Close is missing or loses the filter's choice, or Back leaves the pane open, resets the filter, drops the rows Load more had added or asks the list again;
// no_claim=the list and the photograph are stubbed, and Back is the router's own in a test, not a browser's; jsdom lays nothing out, so that the pane stands beside the list in a wide window and before it in a narrow one is the style sheet's and the browser file's.
test("a home's label opens its photograph beside the list, marks the row, and Back returns to the list as it stood", async () => {
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-0043"
        ? json(200, photographs([ROW_0044]))
        : json(
            200,
            photographs([ROW_0042, ROW_0043], { next_cursor: "after-0043" }),
          ),
    [photographRoute(PHOTOGRAPH_0043)]: () => json(200, photograph()),
    [photographRoute(PHOTOGRAPH_0044)]: () =>
      json(200, photograph({ id: PHOTOGRAPH_0044, unit: HOME_0044 })),
  });
  const listAddress = `${ROUND_PAGE}?state=all`;
  drawRound(listAddress);
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await waitFor(() => expect(rows()).toHaveLength(3));

  // Every label is a link to its photograph, with the choice kept.
  expect(
    within(table())
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["0042", `${listAddress}&photograph=${PHOTOGRAPH_0042}`],
    ["0043", `${listAddress}&photograph=${PHOTOGRAPH_0043}`],
    ["0044", `${listAddress}&photograph=${PHOTOGRAPH_0044}`],
  ]);
  const columns = document.querySelector(".inspection-columns") as HTMLElement;
  expect(Array.from(columns.children).map((child) => child.className)).toEqual([
    "inspection-list",
  ]);

  await userEvent.click(within(table()).getByRole("link", { name: "0043" }));
  expect(address()).toBe(`${listAddress}&photograph=${PHOTOGRAPH_0043}`);
  await screen.findByRole("img");
  // The pane follows the list in the page.
  expect(Array.from(columns.children).map((child) => child.className)).toEqual([
    "inspection-list",
    "inspection-pane",
  ]);
  // The open row is marked, and no other.
  expect(
    Array.from(table().querySelectorAll("tbody tr")).map((row) => [
      row.querySelector("a")?.textContent,
      row.className,
      row.querySelector("a")?.getAttribute("aria-current"),
    ]),
  ).toEqual([
    ["0042", "", null],
    ["0043", "chosen", "page"],
    ["0044", "", null],
  ]);
  // The pane begins with the way back to the list.
  const pane = columns.querySelector(".inspection-pane") as HTMLElement;
  const close = pane.firstElementChild as HTMLElement;
  expect(close.className).toBe("inspection-pane-close");
  expect(
    within(close)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Close", listAddress]]);
  const askedSoFar = fetched.seen();
  expect(askedSoFar).toEqual([
    `${LIST}?limit=50`,
    `${LIST}?cursor=after-0043&limit=50`,
    `GET /api/inspection-photographs/${PHOTOGRAPH_0043}`,
  ]);

  // Back: the list as it stood.
  await goBack();
  expect(address()).toBe(listAddress);
  expect(document.querySelector(".inspection-pane")).toBeNull();
  expect(filter().selectedOptions[0]?.text).toBe("All");
  expect(rows().map((row) => row[0])).toEqual(["0042", "0043", "0044"]);
  expect(table().querySelectorAll("tr.chosen")).toHaveLength(0);
  expect(fetched.seen()).toEqual(askedSoFar);

  // And Close does what Back did.
  await userEvent.click(within(table()).getByRole("link", { name: "0044" }));
  expect(address()).toBe(`${listAddress}&photograph=${PHOTOGRAPH_0044}`);
  const open = document.querySelector(".inspection-pane") as HTMLElement;
  await userEvent.click(within(open).getByRole("link", { name: "Close" }));
  expect(address()).toBe(listAddress);
  expect(document.querySelector(".inspection-pane")).toBeNull();
  expect(rows()).toHaveLength(3);
});

/** The page's frame at the round's address, as a person of a role or as
 * nobody: the frame asks the page's reading and draws the view. */
function drawFrame(user: StaffUser | null, path: string = ROUND_PAGE) {
  signedInAs(user);
  return renderAt(path, <Inspections />);
}

// protects=M4-7-1 criterion 21, for this view: the round's address opens the app's Inspections page with the round drawn in it and the link Rounds marked, since a round is reached from the rounds; the frame hands the view the round the address names;
// fails_when=the address draws another view or none, the heading of the round is missing, no link or another than Rounds is marked, the section is not named for the round, or the list of another round is asked;
// no_claim=the frame is drawn without the shell; that the tab Inspections is marked and the route exists in the app is `shell/Shell.test.tsx`'s and `pages/Inspections.test.tsx`'s, which draw a probe in this view's place.
test("the round's address opens the round in the page's frame, with Rounds marked", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: (request) => listed(request, ROWS),
  });
  drawFrame(MANAGER);
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  const section = document.querySelector("section") as HTMLElement;
  expect(section.className).toBe("inspections-page inspections-round");
  expect(within(section).getByRole("heading", { level: 1 }).textContent).toBe(
    "Inspections",
  );
  expect(within(section).getByRole("heading", { level: 2 }).textContent).toBe(
    "Round of Feb 12, 2025",
  );
  const nav = screen.getByRole("navigation", { name: "Inspections" });
  expect(
    within(nav)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("aria-current")]),
  ).toEqual([
    ["Rounds", "page"],
    ["Violations", null],
    ["Rules", null],
  ]);
  expect(fetched.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/inspections`,
    `${LIST}?state=unfinished&limit=50`,
  ]);
});

// protects=M4-7-1 criterion 22: a read-only member and an accountant see the round, the photograph that is open and its findings, and no button of this view, and neither does a page drawn with nobody signed in; an admin and a manager are offered the button that adds a photograph and the three of the pane of a photograph that was not read;
// fails_when=an accountant, a read-only member or nobody is shown "Add a photograph", "Mark as looked at", "Record a finding", "Withdraw" or any form, is not shown the table, the picture or the findings, or an admin or a manager is not shown the four buttons;
// no_claim=who is signed in is put in the session the app holds, as the app does, and the frame says who may act; the server decides who may carry a command out, and its tests hold that.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
  ["nobody", null, false],
] as const)(
  "%s sees the round and its open photograph, and the buttons only where the role may act",
  async (_who, user, offered) => {
    stubFetch({
      [READING_ROUTE]: () => json(200, reading()),
      [LIST_ROUTE]: (request) => listed(request, ROWS),
      [photographRoute(PHOTOGRAPH_0043)]: () => json(200, photograph()),
    });
    drawFrame(user, `${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    const picture = await screen.findByRole("img");
    // The list, the picture and the findings are there for everyone.
    expect(rows()).toHaveLength(2);
    expect(picture.getAttribute("alt")).toBe(
      "Photograph of 0043, 14 Birch Hollow, taken on Feb 12, 2025",
    );
    const pane = document.querySelector(".inspection-pane") as HTMLElement;
    expect(
      within(pane).getByRole("heading", { name: "Findings" }),
    ).toBeTruthy();
    expect(buttons()).toEqual(
      offered
        ? [
            "Add a photograph",
            "Mark as looked at",
            "Record a finding",
            "Withdraw",
          ]
        : [],
    );
    expect(document.querySelector("form")).toBeNull();
  },
);

// protects=M4-7-1 criterion 8, its last sentence: on a copy that takes no photograph from a person, where the page's reading says `uploads` is false, the page says so in the place of the button that adds one and offers neither that button nor the one that withdraws a photograph; marking a photograph as looked at and recording a finding are still offered, since they need no file;
// fails_when=with `uploads` false "Add a photograph" or "Withdraw" is drawn, for any role, the sentence is missing, worded otherwise or stands outside the row of the tools, "Mark as looked at" or "Record a finding" is taken away with them, or with `uploads` true the sentence is drawn;
// no_claim=the reading is handed to the view by the test; that the server refuses both commands with `uploads_off` on such a copy, and that a hosted copy is one, are the server's tests' and `scripts/check_prod.sh`'s.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
] as const)(
  "where uploads is false %s is shown the sentence, no Add a photograph and no Withdraw",
  async (_who, user, mayAct) => {
    stubFetch({
      [LIST_ROUTE]: (request) => listed(request, ROWS),
      [photographRoute(PHOTOGRAPH_0043)]: () => json(200, photograph()),
    });
    drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`, {
      reading: reading({ uploads: false }),
      user,
      mayAct,
    });
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    await screen.findByRole("img");
    const sentence = screen.getByText(UPLOADS_OFF);
    expect([sentence.tagName, sentence.className]).toEqual([
      "P",
      "inspection-note",
    ]);
    // In the row of the tools, where the button would stand.
    expect(sentence.parentElement?.className).toBe("inspection-tools");
    expect(sentence.previousElementSibling).toBe(filter().parentElement);
    expect(buttons()).toEqual(
      mayAct ? ["Mark as looked at", "Record a finding"] : [],
    );
  },
);

// protects=the same view on a copy that does take photographs in says nothing of the kind: the sentence is a fact of the copy, and a page that showed it everywhere would tell a manager of the laptop's stack that nothing can be added;
// fails_when=with `uploads` true the sentence is drawn;
// no_claim=one drawing, as a manager and as an accountant.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
] as const)(
  "where uploads is true %s is not shown the sentence",
  async (_who, user, mayAct) => {
    stubFetch({ [LIST_ROUTE]: (request) => listed(request, ROWS) });
    drawRound(ROUND_PAGE, { user, mayAct });
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    expect(screen.queryByText(UPLOADS_OFF)).toBeNull();
    expect(buttons()).toEqual(mayAct ? ["Add a photograph"] : []);
  },
);

// protects=an address that names no round of this association says so, and shows nothing of another: a round the company does not hold, an id that is none, and a round of another association of the company, whose photographs would otherwise stand under this association's header;
// fails_when=a 404 or a 422 is shown as a failure to load, the view draws a filter, a button or a table for a round that is none, or the round of another association is listed;
// no_claim=the list is stubbed; that the server answers 404 for another company's round is its tests'.
test.each([
  [
    "a round the server does not know",
    () => json(404, { detail: "Not found" }),
  ],
  ["an id that is none", () => json(422, { detail: [] })],
  [
    "a round of another association",
    () =>
      json(
        200,
        photographs(ROWS, {
          round: {
            id: ROUND_ID,
            association_id: "01960000-0000-7000-8000-0000000000a2",
            walked_on: "2025-02-12",
          },
        }),
      ),
  ],
])("%s is no round of this page", async (_what, answer) => {
  stubFetch({ [LIST_ROUTE]: answer });
  drawRound();
  const none = await screen.findByText("No such round.");
  expect(none.className).toBe("status");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByLabelText("Show")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(buttons()).toEqual([]);
});

// protects=a list that could not be read says so and can be asked again, and is never shown as a round with no photograph; and a round that holds no photograph, or none under the choice of the filter, says which, in the card, with the sentence still under it;
// fails_when=a failure is shown as an empty round, the failure is no alert or has no way to ask again, an empty round shows a table, says nothing or says that there is none to show where the round holds none at all, or the sentence under the table is gone with the table;
// no_claim=the list is stubbed to fail once, then to answer a round with no photograph, then one whose photographs all stand under the other choice. The words of the two empty lists and of the failure are this part's: the spec gives none.
test("a list that fails says so and can be asked again, and an empty list says which kind of empty it is", async () => {
  let answer: () => Response = () => json(500, { detail: "Server error" });
  stubFetch({ [LIST_ROUTE]: () => answer() });
  drawRound();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the photographs. Try again");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText(/No photograph/)).toBeNull();

  // A round that holds no photograph at all.
  answer = () =>
    json(
      200,
      photographs([], {
        counts: {
          all: 0,
          finding_proposed: 0,
          finding_recorded: 0,
          needs_person: 0,
          nothing_found: 0,
          not_read: 0,
        },
      }),
    );
  await userEvent.click(within(alert).getByRole("button"));
  const yet = await screen.findByText("No photograph yet.");
  expect(yet.className).toBe("status");
  expect(yet.parentElement?.className).toBe("table-card");
  expect(yet.nextElementSibling?.textContent).toBe(NOTE);
  expect(screen.queryByRole("table")).toBeNull();
  // The heading is there all the same.
  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe(
    "Round of Feb 12, 2025",
  );

  // A round whose photographs all hold a finding, under not finished.
  answer = () =>
    json(
      200,
      photographs([], {
        counts: {
          all: 3,
          finding_proposed: 0,
          finding_recorded: 3,
          needs_person: 0,
          nothing_found: 0,
          not_read: 0,
        },
      }),
    );
  await userEvent.selectOptions(filter(), "Finding recorded");
  await userEvent.selectOptions(filter(), "Not finished");
  const none = await screen.findByText("No photograph to show.");
  expect(none.parentElement?.className).toBe("table-card");
  expect(screen.queryByText("No photograph yet.")).toBeNull();
});

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

// The files a round and its open photograph are drawn by, and the two
// they work with.
const SOURCES = [
  "Round.tsx",
  "PhotographPane.tsx",
  "AddPhotograph.tsx",
  "RecordFinding.tsx",
  "WithdrawPhotograph.tsx",
  "weekday.ts",
  "fileBytes.ts",
  // What the reading of the photographs gave the view
  // (docs/specs/m4-7-2-photograph-reading.md): the agent's reading in
  // words, the two buttons of a proposal and the form of a look.
  "AgentReading.tsx",
  "Decide.tsx",
  "MarkLookedAt.tsx",
];

// protects=what must hold whatever else: nothing a person typed, nothing the server sends and nothing of a file is set as HTML by this view: a home's street, what was seen, a reason and a label are text; and the page works out no digest of a file and states no type of one, since what a file is comes from its own bytes;
// fails_when=a file of this view names `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML` or `insertAdjacentHTML`, in code or in a comment, names the browser's digest or a SHA, or writes a content type of a picture anywhere but in what the file's field accepts;
// no_claim=the sources are read as text, comments among them: markup built another way would not be seen. That a typed `<b>` is read back as text is held where it is typed, in `RecordFinding.test.tsx` and `WithdrawPhotograph.test.tsx`, and the body's four names in `AddPhotograph.test.tsx`.
test("no file of a round sets anything as HTML, works out a digest or states a file's type", () => {
  const files = node.process.getBuiltinModule("node:fs");
  const html = /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML/;
  const digest = /crypto\.subtle|\bsha-?(1|256|384|512)\b|\bdigest\(/i;
  for (const name of SOURCES) {
    const source = files.readFileSync(
      `${node.process.cwd()}/src/pages/inspections/${name}`,
      "utf8",
    );
    expect(html.test(source), `${name} sets HTML`).toBe(false);
    expect(digest.test(source), `${name} works out a digest`).toBe(false);
    // A picture's type is written once: what the field of a file accepts.
    expect(source.split("image/png").length - 1, name).toBe(
      name === "AddPhotograph.tsx" ? 1 : 0,
    );
    expect(/content[_-]?type/i.test(source), `${name} states a type`).toBe(
      false,
    );
  }
  // The scans see what they look for.
  expect(html.test('<p dangerouslySetInnerHTML={{ __html: "" }} />')).toBe(
    true,
  );
  expect(digest.test('crypto.subtle.digest("SHA-256", bytes)')).toBe(true);
  expect(digest.test("sha256: digestOf(bytes)")).toBe(true);
});
