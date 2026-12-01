// The violations of an association, and one violation open beside the
// list (docs/specs/m4-7-1-inspections.md, "Violations", criteria 21 and
// 22): the table from its reading, the filter and the address, Load more,
// the mark of what is past its day on a stated day, the open row and the
// browser's Back, and who sees what. The view is drawn by the frame, at
// its own addresses, as a person meets it.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import type { StaffUser } from "../../api/client";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  MANAGER,
  READ_ONLY,
  READING_ROUTE,
  reading,
  signedInAs,
  TRASH_RULE,
} from "../../test/inspections";
import {
  Address,
  Back,
  carriedOut,
  DRAFT_ONE,
  draftRoute,
  HOME_0007,
  HOME_0119,
  LIST_ROUTE,
  listed,
  listRequest,
  NOTICE_ONE,
  NOTICE_ROUTE,
  row,
  rowsOf,
  SECOND_VIOLATION_ID,
  VIOLATION_ID,
  VIOLATIONS_PAGE,
  violation,
  violationPage,
  violationRoute,
} from "../../test/inspectionViolations";
import { Inspections } from "../Inspections";
import closeSource from "./CloseViolation.tsx?raw";
import letterSource from "./Letter.tsx?raw";
import letterTextSource from "./LetterText.tsx?raw";
import noticeSource from "./MakeNotice.tsx?raw";
import type { ViolationRow, Violations as ViolationsPage } from "./reading";
import paneSource from "./ViolationPane.tsx?raw";
import violationsSource from "./Violations.tsx?raw";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is the one a test sets here,
// so that a mark of what is overdue hangs on no day the tests run on.
const clock = vi.hoisted(() => ({ day: "2026-12-15" }));
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => clock.day,
}));
beforeEach(() => {
  clock.day = "2026-12-15";
});

const READ = `GET /api/associations/${ASSOCIATION_ID}/inspections`;
const THIRD_ID = "01960000-0000-7000-8000-000000000c03";
const FOURTH_ID = "01960000-0000-7000-8000-000000000c04";
const FIFTH_ID = "01960000-0000-7000-8000-000000000c05";
const SIXTH_ID = "01960000-0000-7000-8000-000000000c06";

// Six rows, in an order no page would sort them into: by neither label
// nor day. The second's day to put it right by is the day before the
// tests' day, the third's that day, the fourth's the day after.
const NEEDS_NOTICE: ViolationRow = row();
const PAST_ITS_DAY: ViolationRow = row({
  id: SECOND_VIOLATION_ID,
  unit: HOME_0119,
  kind: "trash_containers",
  status: "noticed",
  first_seen: "2025-02-12",
  last_seen: "2025-03-12",
  sightings: 2,
  notice: { number: 2, notice_date: "2025-03-14", cure_by: "2026-12-14" },
});
const ON_ITS_DAY: ViolationRow = row({
  id: THIRD_ID,
  unit: HOME_0007,
  kind: "vehicles",
  status: "noticed",
  notice: { number: 1, notice_date: "2026-12-01", cure_by: "2026-12-15" },
});
const BEFORE_ITS_DAY: ViolationRow = row({
  id: FOURTH_ID,
  unit: HOME_0007,
  kind: "lawn",
  status: "noticed",
  notice: { number: 1, notice_date: "2026-12-02", cure_by: "2026-12-16" },
});
const PUT_RIGHT: ViolationRow = row({
  id: FIFTH_ID,
  unit: HOME_0119,
  kind: "lawn",
  status: "cured",
  last_seen: "2025-03-12",
  sightings: 2,
  notice: { number: 1, notice_date: "2025-02-14", cure_by: "2025-02-28" },
  closed: { reason: "cured", at: "2026-12-03T18:30:00.000000Z" },
});
const TAKEN_BACK: ViolationRow = row({
  id: SIXTH_ID,
  unit: HOME_0007,
  kind: "trash_containers",
  status: "withdrawn",
  closed: { reason: "withdrawn", at: "2026-12-03T18:45:10.000000Z" },
});
const SIX = [
  NEEDS_NOTICE,
  PAST_ITS_DAY,
  ON_ITS_DAY,
  BEFORE_ITS_DAY,
  PUT_RIGHT,
  TAKEN_BACK,
];

/** A route of the list that answers by the filter and the cursor asked:
 * "open", or "all bmV4dA" for a second page. */
function listBy(pages: Record<string, () => ViolationsPage>) {
  return (request: Request) => {
    const asked = new URL(request.url).searchParams;
    const cursor = asked.get("cursor");
    const name =
      cursor === null
        ? String(asked.get("status"))
        : `${asked.get("status")} ${cursor}`;
    const page = pages[name];
    if (page === undefined) {
      throw new Error(`no list was expected for ${name}`);
    }
    return json(200, page());
  };
}

/** The page at an address under the Inspections page's, as a person of a
 * role or as nobody, with the address shown and a way one step back. */
function drawPage(path: string, user: StaffUser | null = MANAGER) {
  signedInAs(user);
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/inspections/*"
        element={
          <>
            <Inspections />
            <Address />
            <Back />
          </>
        }
      />
    </Routes>,
  );
}

function address(): string | null {
  return screen.getByTestId("address").textContent;
}

function table(): Promise<HTMLElement> {
  return screen.findByRole("table", { name: "Violations" });
}

function filter(): HTMLSelectElement {
  return screen.getByLabelText("Status") as HTMLSelectElement;
}

/** The links of the page's own `nav` that are marked as the place. */
function marked(): (string | null)[] {
  return within(screen.getByRole("navigation", { name: "Inspections" }))
    .getAllByRole("link")
    .filter((link) => link.getAttribute("aria-current") === "page")
    .map((link) => link.textContent);
}

/** The cell of a column of each row of the table's body, as the classes
 * and the texts of what it holds. */
function cells(
  shown: HTMLElement,
  column: number,
): [string, string | null][][] {
  return Array.from(shown.querySelectorAll("tbody tr")).map((one) =>
    Array.from(one.children[column]?.children ?? []).map((part) => [
      part.className,
      part.textContent,
    ]),
  );
}

// protects=M4-7-1, "Violations", and criterion 21: the address of the violations opens the list under Violations: a table in a card that scrolls, with the columns Home, Kind, First seen, Last seen, Notice and State, whose rows stand in the order the server gives them. A row holds the home's label, which is the link that opens the violation beside the list, its street, the kind's name, the two days in words, the latest notice's number with its day to put it right by under it, and the state as a pill of the one table. The list opens on the violations that are not closed and asks its reading once;
// fails_when=a column is missing, out of order or headed otherwise, the rows are sorted by the page, a day is printed as stored, a kind or a state is printed as stored, a state is plain words or a pill of another colour, a violation with no notice shows anything in its Notice cell, the label is no link or leads to another violation, the table is not in `div.table-card`, another link than Violations is marked, the list is asked under another filter than Open, with another size of page or more than once, or the view asks another reading;
// no_claim=the readings are stubbed with six rows; that the server orders them as the spec says is the server's tests'. jsdom lays nothing out: that the card scrolls and the page does not is a browser file's.
test("the violations are a table of six columns in the server's order, whose home's label opens the violation", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({ open: () => listed(SIX) }),
  });
  const { container } = drawPage(VIOLATIONS_PAGE);
  const shown = await table();
  expect(
    Array.from(shown.querySelectorAll("thead th")).map((cell) => [
      cell.textContent,
      cell.getAttribute("scope"),
    ]),
  ).toEqual([
    ["Home", "col"],
    ["Kind", "col"],
    ["First seen", "col"],
    ["Last seen", "col"],
    ["Notice", "col"],
    ["State", "col"],
  ]);
  expect(rowsOf(shown)).toEqual([
    [
      "0042961 Ashlee Grove",
      "Lawn",
      "Feb 12, 2025",
      "Feb 12, 2025",
      "",
      "Needs a notice",
    ],
    [
      "01193 Linden Close",
      "Trash containers",
      "Feb 12, 2025",
      "Mar 12, 2025",
      "2Dec 14, 2026Overdue",
      "Notice made",
    ],
    [
      "000712 Quarry Bend",
      "Vehicles",
      "Feb 12, 2025",
      "Feb 12, 2025",
      "1Dec 15, 2026",
      "Notice made",
    ],
    [
      "000712 Quarry Bend",
      "Lawn",
      "Feb 12, 2025",
      "Feb 12, 2025",
      "1Dec 16, 2026",
      "Notice made",
    ],
    [
      "01193 Linden Close",
      "Lawn",
      "Feb 12, 2025",
      "Mar 12, 2025",
      "1Feb 28, 2025",
      "Put right",
    ],
    [
      "000712 Quarry Bend",
      "Trash containers",
      "Feb 12, 2025",
      "Feb 12, 2025",
      "",
      "Withdrawn",
    ],
  ]);
  // The home: its label, which is the link, and its street under it.
  expect(cells(shown, 0)[0]).toEqual([
    ["row-link", "0042"],
    ["inspection-violation-street", "961 Ashlee Grove"],
  ]);
  expect(
    within(shown)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["0042", `${VIOLATIONS_PAGE}/${VIOLATION_ID}`],
    ["0119", `${VIOLATIONS_PAGE}/${SECOND_VIOLATION_ID}`],
    ["0007", `${VIOLATIONS_PAGE}/${THIRD_ID}`],
    ["0007", `${VIOLATIONS_PAGE}/${FOURTH_ID}`],
    ["0119", `${VIOLATIONS_PAGE}/${FIFTH_ID}`],
    ["0007", `${VIOLATIONS_PAGE}/${SIXTH_ID}`],
  ]);
  // The state: an element that holds the state and nothing else.
  expect(cells(shown, 5)).toEqual([
    [["pill amber", "Needs a notice"]],
    [["pill blue", "Notice made"]],
    [["pill blue", "Notice made"]],
    [["pill blue", "Notice made"]],
    [["pill green", "Put right"]],
    [["pill grey", "Withdrawn"]],
  ]);
  const card = shown.parentElement as HTMLElement;
  expect([card.tagName, card.className]).toEqual(["DIV", "table-card"]);
  expect(card.parentElement?.className).toBe("inspection-list");

  // Under Violations, in the section of that view, with no row open.
  expect(marked()).toEqual(["Violations"]);
  expect(container.querySelector("section")?.className).toBe(
    "inspections-page inspections-violations",
  );
  expect(container.querySelector(".inspection-pane")).toBeNull();
  expect(container.querySelector("tr.chosen")).toBeNull();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  // The page's reading, and the list once: the open ones, fifty to a page.
  expect(fetched.seen()).toEqual([READ, listRequest("open")]);
  expect(listRequest("open")).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/violations?status=open&limit=50`,
  );
});

// protects=M4-7-1, "One rule each", look rule 15 and due day rules 5 and 8: past its day is a mark by the page's own day and no state. Under a notice's number stand its day to put it right by and, for a violation that is not closed whose day is before the reader's own day, the mark of what is overdue, in that cell: the list gains no column. A violation whose day is the reader's day is not marked, one whose day is after it is not, a closed one never is, and no count of days stands in a row;
// fails_when=the mark stands on a violation whose day is the page's day or after it, on a closed violation, or on one with no notice; it is missing from one whose day is before the page's day; it is plain words or a pill of another colour than the one table's; it stands in a cell or a column of its own; a row writes how many days; or the day the mark is of is read from anywhere but `readersDay`, so that another day in its place changes nothing;
// no_claim=the reader's day is put in the place of today by replacing `readersDay`, on three stated days; what two zones do to that day is `dueDay.test.tsx`'s and `times.test.tsx`'s. The readings are stubbed.
test("on a stated day a violation past its day to put it right by is marked under that day, one on it and one after it are not, and a closed one never", async () => {
  stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({ open: () => listed(SIX) }),
  });
  const { queryClient } = await import("../../api/client");

  // The tests' day, December 15, 2026.
  const first = drawPage(VIOLATIONS_PAGE);
  expect(cells(await table(), 4)).toEqual([
    [],
    [
      ["day-line", "2"],
      ["day-line", "Dec 14, 2026"],
      ["pill amber", "Overdue"],
    ],
    [
      ["day-line", "1"],
      ["day-line", "Dec 15, 2026"],
    ],
    [
      ["day-line", "1"],
      ["day-line", "Dec 16, 2026"],
    ],
    [
      ["day-line", "1"],
      ["day-line", "Feb 28, 2025"],
    ],
    [],
  ]);
  // Six columns, and no count of days anywhere in the table.
  const shown = await table();
  expect(shown.querySelectorAll("thead th")).toHaveLength(6);
  for (const one of Array.from(shown.querySelectorAll("tbody tr"))) {
    expect(one.children).toHaveLength(6);
  }
  expect(shown.textContent).not.toMatch(/\bdays?\b/);
  first.unmount();
  queryClient.clear();

  // The day before: nothing is past its day.
  clock.day = "2026-12-14";
  const second = drawPage(VIOLATIONS_PAGE);
  expect(
    cells(await table(), 4).map((cell) => cell.map(([, words]) => words)),
  ).toEqual([
    [],
    ["2", "Dec 14, 2026"],
    ["1", "Dec 15, 2026"],
    ["1", "Dec 16, 2026"],
    ["1", "Feb 28, 2025"],
    [],
  ]);
  second.unmount();
  queryClient.clear();

  // Two days later: the three that are not closed are marked, and the
  // closed one, long past its day, is not.
  clock.day = "2026-12-17";
  drawPage(VIOLATIONS_PAGE);
  expect(
    cells(await table(), 4).map((cell) => cell.map(([, words]) => words)),
  ).toEqual([
    [],
    ["2", "Dec 14, 2026", "Overdue"],
    ["1", "Dec 15, 2026", "Overdue"],
    ["1", "Dec 16, 2026", "Overdue"],
    ["1", "Feb 28, 2025"],
    [],
  ]);
});

// protects=what must hold whatever else, look rule 12 and due day rule 4: the page reads no clock for itself. The day a mark is of reaches the list through `today()` of `web/src/today.ts` and from nowhere else, the mark and its class are the one table's, and no file of the violations or of a letter builds a calendar object or writes the mark's word;
// fails_when=one of the six files names `Date`, `Intl` or a locale's formatter, in code or in a comment, the list gets its day otherwise than from `today()`, tells what is overdue otherwise than by `dueState`, writes the class of its pill itself, a file writes the mark's word as a text of its own, or another file of the part asks for today's day;
// no_claim=the sources are read as text: a clock read through a name put together at run time would not be seen. What the mark then shows on a stated day is the test above's.
test("no file of the violations or of a letter reads a clock, and the list takes its day from today() and its mark from the one table", () => {
  const sources: Record<string, string> = {
    "Violations.tsx": violationsSource,
    "ViolationPane.tsx": paneSource,
    "MakeNotice.tsx": noticeSource,
    "CloseViolation.tsx": closeSource,
    "Letter.tsx": letterSource,
    "LetterText.tsx": letterTextSource,
  };
  for (const [name, source] of Object.entries(sources)) {
    expect(source.length, name).toBeGreaterThan(500);
    expect(source, name).not.toMatch(/\bDate\b/);
    expect(source, name).not.toMatch(/Intl|toLocale|performance\.now/);
    expect(source, name).not.toMatch(/\bOverdue\b/);
    if (name !== "Violations.tsx") {
      expect(source, name).not.toMatch(/\btoday\(/);
      expect(source, name).not.toMatch(/\breadersDay\b/);
    }
  }
  // The list asks the one place for its day, the one rule for the mark
  // and the one table for the mark's class.
  expect(violationsSource).toMatch(
    /import \{ today \} from "\.\.\/\.\.\/today";/,
  );
  expect(violationsSource.match(/\btoday\(\)/g)).toHaveLength(1);
  expect(violationsSource).toMatch(/\bdueState\(/);
  expect(violationsSource).toMatch(/\bpillClass\(mark\)/);
  expect(violationsSource).not.toMatch(/\breadersDay\b/);
  // The scans see what they look for, and a field's name is no clock.
  expect("const now = new Date();").toMatch(/\bDate\b/);
  expect("Date.now()").toMatch(/\bDate\b/);
  expect("const [noticeDate, setNoticeDate] = useState();").not.toMatch(
    /\bDate\b/,
  );
  expect("day.toLocaleDateString()").toMatch(/Intl|toLocale|performance\.now/);
});

// protects=M4-7-1, "Violations", and look rule 13: the filter Status holds Open, Needs a notice, Notice made, Closed and All, opens on Open, and keeps the choice in the address: nothing for Open, and `?status=` with the value the reading takes for the others, so that the address Work's line leads to opens the list under Needs a notice. A choice asks the list under that filter, and where a violation is open beside the list the address keeps it;
// fails_when=a choice is missing, out of order or worded otherwise, the list opens on another choice, a choice does not change the address, writes a status for Open, or sends another value than the address holds, the address `?status=to_notice` opens under another choice, an address that names no choice does not open under Open, or a changed filter closes the open violation;
// no_claim=the readings are stubbed: a list answers with rows of its own for each filter, which this test tells apart by their first row. That Work's line holds that address is `Work.test.tsx`'s.
test("the filter Status opens on Open, holds five choices and keeps the choice in the address", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({
      open: () => listed([NEEDS_NOTICE, PAST_ITS_DAY]),
      to_notice: () => listed([NEEDS_NOTICE]),
      noticed: () => listed([PAST_ITS_DAY]),
      closed: () => listed([PUT_RIGHT, TAKEN_BACK]),
      all: () => listed(SIX),
    }),
    [violationRoute()]: () => json(200, violation()),
  });
  const { queryClient } = await import("../../api/client");
  const first = drawPage(VIOLATIONS_PAGE);
  await table();
  expect(filter().parentElement?.parentElement?.className).toBe(
    "inspection-tools",
  );
  expect(
    Array.from(filter().options).map((option) => [
      option.textContent,
      option.value,
    ]),
  ).toEqual([
    ["Open", "open"],
    ["Needs a notice", "to_notice"],
    ["Notice made", "noticed"],
    ["Closed", "closed"],
    ["All", "all"],
  ]);
  expect(filter().value).toBe("open");
  expect(address()).toBe(VIOLATIONS_PAGE);

  // Each choice: the address, and the list under it.
  await userEvent.selectOptions(filter(), "closed");
  expect(address()).toBe(`${VIOLATIONS_PAGE}?status=closed`);
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(2));
  expect(rowsOf(await table()).map((cells) => cells[5])).toEqual([
    "Put right",
    "Withdrawn",
  ]);
  expect(filter().value).toBe("closed");
  await userEvent.selectOptions(filter(), "noticed");
  expect(address()).toBe(`${VIOLATIONS_PAGE}?status=noticed`);
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(1));
  await userEvent.selectOptions(filter(), "all");
  expect(address()).toBe(`${VIOLATIONS_PAGE}?status=all`);
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(6));
  // Open again: the address holds nothing for it.
  await userEvent.selectOptions(filter(), "open");
  expect(address()).toBe(VIOLATIONS_PAGE);
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(2));
  expect(fetched.seen()).toEqual([
    READ,
    listRequest("open"),
    listRequest("closed"),
    listRequest("noticed"),
    listRequest("all"),
    listRequest("open"),
  ]);
  first.unmount();
  queryClient.clear();

  // The address Work's line leads to opens under Needs a notice.
  const fromWork = drawPage(`${VIOLATIONS_PAGE}?status=to_notice`);
  await table();
  expect(filter().value).toBe("to_notice");
  expect(rowsOf(await table())).toHaveLength(1);
  expect(fetched.seen().at(-1)).toBe(listRequest("to_notice"));
  fromWork.unmount();
  queryClient.clear();

  // An address that names no choice of the filter opens under Open.
  const unknown = drawPage(`${VIOLATIONS_PAGE}?status=overdue`);
  await table();
  expect(filter().value).toBe("open");
  expect(fetched.seen().at(-1)).toBe(listRequest("open"));
  unknown.unmount();
  queryClient.clear();

  // With a violation open beside the list, a choice keeps it open.
  drawPage(violationPage());
  await screen.findByRole("heading", { level: 2 });
  await userEvent.selectOptions(filter(), "all");
  expect(address()).toBe(`${violationPage()}?status=all`);
  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe(
    "Lawn, 0042, 961 Ashlee Grove",
  );
  await userEvent.selectOptions(filter(), "open");
  expect(address()).toBe(violationPage());
});

// protects=M4-7-1, "Violations": while the reading names a next page, Load more stands under the table's card and asks that page by the reading's own cursor, under the filter of the address; its rows are added under those that were there, in the server's order, and the button goes when the reading names no next page;
// fails_when=Load more is missing while there is more or stays when there is none, asks without the cursor, with another cursor or under another filter, replaces the rows that were there, puts the new rows first, or stands inside the card that scrolls;
// no_claim=the two pages are stubbed, with a cursor the test made up: the cursor is the server's own text and the page reads nothing of it.
test("Load more asks the next page by the cursor and adds its rows under those that were there", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({
      all: () => listed([NEEDS_NOTICE, PAST_ITS_DAY], "bmV4dA"),
      "all bmV4dA": () => listed([ON_ITS_DAY]),
    }),
  });
  drawPage(`${VIOLATIONS_PAGE}?status=all`);
  const shown = await table();
  expect(rowsOf(shown).map((cells) => cells[1])).toEqual([
    "Lawn",
    "Trash containers",
  ]);
  const more = screen.getByRole("button", { name: "Load more" });
  expect(more.className).toBe("load-more");
  expect(more.previousElementSibling).toBe(shown.parentElement);
  await userEvent.click(more);
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(3));
  expect(rowsOf(await table()).map((cells) => cells[1])).toEqual([
    "Lawn",
    "Trash containers",
    "Vehicles",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(fetched.seen()).toEqual([
    READ,
    listRequest("all"),
    listRequest("all", "bmV4dA"),
  ]);
});

// protects=M4-7-1 criterion 21 and look rule 13: the home's label opens the violation beside the list, at an address of its own that keeps the filter; the open row is marked and the pane is drawn only while a violation is open, after the list, beginning with the link Close, which leads back to the list under its filter; and the browser's Back returns from an open violation to the list as it stood: under its filter, with the rows it had loaded, and without asking the list again;
// fails_when=a press on a label does not change the address or loses the filter, no pane is drawn or it is drawn with no violation open, the open row is not marked or another row is, the link Close loses the filter, opening a violation asks the list again or drops the rows of a later page, Back does not return to the list's address, leaves the pane open, shows the list under another filter or with fewer rows, or another link than Violations is marked on the way;
// no_claim=the history is the test's own, one step back by a button that stands for the browser's Back; the readings are stubbed. jsdom lays nothing out: that the pane stands beside the list, and before it in a narrow window, is the style sheet's, which `styles.test.ts` holds as text.
test("a home's label opens the violation beside the list and marks its row, and Back returns to the list as it stood", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({
      all: () => listed([NEEDS_NOTICE, PAST_ITS_DAY], "bmV4dA"),
      "all bmV4dA": () => listed([ON_ITS_DAY]),
    }),
    [violationRoute()]: () => json(200, violation()),
    [violationRoute(SECOND_VIOLATION_ID)]: () =>
      json(
        200,
        violation({
          id: SECOND_VIOLATION_ID,
          unit: HOME_0119,
          kind: "trash_containers",
          rule: TRASH_RULE,
          status: "noticed",
          notices: [{ ...NOTICE_ONE, number: 2 }],
        }),
      ),
  });
  const { container } = drawPage(`${VIOLATIONS_PAGE}?status=all`);
  await table();
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await waitFor(async () => expect(rowsOf(await table())).toHaveLength(3));
  const listed3 = rowsOf(await table());
  const before = [READ, listRequest("all"), listRequest("all", "bmV4dA")];
  expect(fetched.seen()).toEqual(before);

  // The second row's home: its violation, beside the list.
  await userEvent.click(
    within(await table()).getByRole("link", { name: "0119" }),
  );
  expect(address()).toBe(`${violationPage(SECOND_VIOLATION_ID)}?status=all`);
  const heading = await screen.findByRole("heading", { level: 2 });
  expect(heading.textContent).toBe("Trash containers, 0119, 3 Linden Close");
  expect(marked()).toEqual(["Violations"]);
  const columns = container.querySelector(".inspection-columns") as HTMLElement;
  expect(Array.from(columns.children).map((child) => child.className)).toEqual([
    "inspection-list",
    "inspection-pane",
  ]);
  const pane = columns.querySelector(".inspection-pane") as HTMLElement;
  const close = pane.firstElementChild as HTMLElement;
  expect(close.className).toBe("inspection-pane-close");
  expect(
    within(close)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Close", `${VIOLATIONS_PAGE}?status=all`]]);
  // The open row, and no other, is marked.
  const marks = () =>
    Array.from(container.querySelectorAll("tbody tr")).map((one) => [
      one.className,
      one.querySelector("a")?.getAttribute("aria-current") ?? null,
    ]);
  expect(marks()).toEqual([
    ["", null],
    ["chosen", "page"],
    ["", null],
  ]);
  // The rows' links keep the filter.
  expect(
    within(await table())
      .getAllByRole("link")
      .map((link) => link.getAttribute("href")),
  ).toEqual([
    `${VIOLATIONS_PAGE}/${VIOLATION_ID}?status=all`,
    `${VIOLATIONS_PAGE}/${SECOND_VIOLATION_ID}?status=all`,
    `${VIOLATIONS_PAGE}/${THIRD_ID}?status=all`,
  ]);
  // The list is as it stood, and was not asked again.
  expect(rowsOf(await table())).toEqual(listed3);
  expect(filter().value).toBe("all");
  expect(fetched.seen()).toEqual([
    ...before,
    violationRoute(SECOND_VIOLATION_ID),
  ]);

  // Another row: its violation in the pane's place, and its row marked.
  await userEvent.click(
    within(await table()).getByRole("link", { name: "0042" }),
  );
  expect(address()).toBe(`${violationPage()}?status=all`);
  await screen.findByText("Lawn, 0042, 961 Ashlee Grove");
  expect(marks()).toEqual([
    ["chosen", "page"],
    ["", null],
    ["", null],
  ]);
  expect(container.querySelectorAll(".inspection-pane")).toHaveLength(1);
  // A form is opened on this violation, and left open.
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a notice" }),
  );
  expect(container.querySelector("form")).not.toBeNull();

  // Back, and Back again: the list as it stood, with no pane. The
  // violation before is shown on the way, with nothing of the other's
  // form: a violation keeps its own state.
  await userEvent.click(screen.getByTestId("back"));
  expect(address()).toBe(`${violationPage(SECOND_VIOLATION_ID)}?status=all`);
  await screen.findByText("Trash containers, 0119, 3 Linden Close");
  expect(container.querySelector("form")).toBeNull();
  expect(
    within(container.querySelector(".inspection-pane") as HTMLElement)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Make a notice", "Record a closing"]);
  await userEvent.click(screen.getByTestId("back"));
  expect(address()).toBe(`${VIOLATIONS_PAGE}?status=all`);
  expect(container.querySelector(".inspection-pane")).toBeNull();
  expect(
    Array.from(
      (container.querySelector(".inspection-columns") as HTMLElement).children,
    ).map((child) => child.className),
  ).toEqual(["inspection-list"]);
  expect(marks()).toEqual([
    ["", null],
    ["", null],
    ["", null],
  ]);
  expect(rowsOf(await table())).toEqual(listed3);
  expect(filter().value).toBe("all");
  expect(marked()).toEqual(["Violations"]);
  // The list was asked twice in all, for its two pages, and never again.
  expect(
    fetched.seen().filter((request) => request.startsWith(LIST_ROUTE)),
  ).toEqual([listRequest("all"), listRequest("all", "bmV4dA")]);
});

// protects=M4-7-1, "A violation": after a command of the pane was carried out, the pane and the list are read again, so that the row beside the open violation shows what the violation has come to: a violation that needed a notice stands as one with a notice, its number and its day in the row;
// fails_when=after a notice was made the list still shows the violation as needing one, the list is not asked again or is asked under another filter than the address holds, the page's reading is not asked again, or the open violation is closed by the command;
// no_claim=the command and the readings are stubbed, and answer by whether the command was sent; that the count beside the side links is asked again is held by the forms' tests and by `Inspections.test.tsx`, since no shell is drawn here.
test("after a notice is made through the pane, the list and the pane are read again and the row shows the notice", async () => {
  let made = false;
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: listBy({
      open: () =>
        listed([
          made
            ? row({
                status: "noticed",
                notice: {
                  number: 1,
                  notice_date: "2025-02-14",
                  cure_by: "2025-02-28",
                },
              })
            : row(),
        ]),
    }),
    [violationRoute()]: () =>
      json(
        200,
        made
          ? violation({ status: "noticed", notices: [NOTICE_ONE] })
          : violation(),
      ),
    [draftRoute()]: () => json(200, DRAFT_ONE),
    [NOTICE_ROUTE]: () => {
      made = true;
      return carriedOut({
        notice_id: "01960000-0000-7000-8000-000000000e09",
        number: 1,
      });
    },
  });
  drawPage(violationPage());
  expect(rowsOf(await table()).map((cells) => cells.slice(4))).toEqual([
    ["", "Needs a notice"],
  ]);
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a notice" }),
  );
  fireEvent.change(screen.getByLabelText("Notice date"), {
    target: { value: "2025-02-14" },
  });
  fireEvent.change(screen.getByLabelText("Put right by"), {
    target: { value: "2025-02-28" },
  });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(screen.getByRole("button", { name: "Make notice" }));

  await waitFor(async () =>
    expect(rowsOf(await table()).map((cells) => cells.slice(4))).toEqual([
      ["1Feb 28, 2025Overdue", "Notice made"],
    ]),
  );
  await screen.findByText(
    "Notice 1, dated Feb 14, 2025, to put right by Feb 28, 2025",
  );
  expect(address()).toBe(violationPage());
  expect(document.querySelector("form")).toBeNull();
  const seen = fetched.seen();
  expect(seen.slice(0, 3).sort()).toEqual(
    [READ, listRequest("open"), violationRoute()].sort(),
  );
  expect(seen[3]).toMatch(/^GET \/api\/violations\/.*\/notice-draft\?/);
  expect(seen[4]).toBe(NOTICE_ROUTE);
  // After the command: the page's reading, then the pane and the list.
  expect(seen[5]).toBe(READ);
  expect(seen.slice(6).sort()).toEqual(
    [listRequest("open"), violationRoute()].sort(),
  );
});

// protects=a list with no violation under its filter says so in the card, with no table; and a list that could not be read says so and can be asked again, also where an earlier reading was answered;
// fails_when=an empty list draws a table with no row, its sentence stands outside the card or is worded otherwise, a failed reading is shown as an empty list, or "Try again" does not ask again;
// no_claim=the answers are stubbed; the words of an empty list are the page's own, since the spec gives none.
test("a list with no violation says so in its card, and a list that could not be loaded can be asked again", async () => {
  let answer: () => Response = () => json(200, listed([]));
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [LIST_ROUTE]: () => answer(),
  });
  const { queryClient } = await import("../../api/client");
  const empty = drawPage(VIOLATIONS_PAGE);
  const none = await screen.findByText("No violation to show.");
  expect(none.className).toBe("status");
  expect(none.parentElement?.className).toBe("table-card");
  expect(screen.queryByRole("table")).toBeNull();
  // The filter is there all the same.
  expect(filter().value).toBe("open");
  empty.unmount();
  queryClient.clear();

  answer = () => json(500, { detail: "Server error" });
  drawPage(VIOLATIONS_PAGE);
  const failure = await screen.findByRole("alert");
  expect(failure.textContent).toBe("Could not load the violations. Try again");
  expect(failure.className).toBe("error");
  expect(screen.queryByText("No violation to show.")).toBeNull();
  answer = () => json(200, listed([NEEDS_NOTICE]));
  const before = fetched.seen().length;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(rowsOf(await table())).toHaveLength(1);
  expect(fetched.seen()).toHaveLength(before + 1);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=M4-7-1 criterion 22: a read-only member and an accountant see the list and a violation open beside it and are offered no button; neither is a page drawn with nobody signed in; an admin and a manager are offered the two buttons of a violation that is not closed, and no other;
// fails_when=an accountant, a read-only member or nobody is shown "Make a notice", "Record a closing" or any other button or a form, is not shown the table or the violation, or an admin or a manager is not offered the two buttons;
// no_claim=who is signed in is put in the session the app holds, as the app does; the list here names no next page, so Load more, which reads and is offered to every role, is not drawn; the server decides who may carry a command out.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
  ["nobody", null, false],
] as const)(
  "%s sees the violations and an open one, and a button only where the role may act",
  async (_who, user, offered) => {
    stubFetch({
      [READING_ROUTE]: () => json(200, reading()),
      [LIST_ROUTE]: listBy({ open: () => listed(SIX) }),
      [violationRoute()]: () => json(200, violation()),
    });
    const { container } = drawPage(violationPage(), user);
    expect(rowsOf(await table())).toHaveLength(6);
    const heading = await screen.findByRole("heading", { level: 2 });
    expect(heading.textContent).toBe("Lawn, 0042, 961 Ashlee Grove");
    expect(container.querySelector("tr.chosen")).not.toBeNull();
    expect(filter().value).toBe("open");
    // A violation's own address is under Violations too.
    expect(marked()).toEqual(["Violations"]);
    expect(
      within(container.querySelector("section") as HTMLElement)
        .queryAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(offered ? ["Make a notice", "Record a closing"] : []);
    expect(container.querySelector("form")).toBeNull();
  },
);
