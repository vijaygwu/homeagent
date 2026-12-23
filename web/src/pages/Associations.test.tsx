// The list of the associations (docs/specs/u1-the-association-in-view.md,
// U1-9 to U1-11), drawn alone with stubbed answers: what a row says, what
// the page holds in each state, the search, the order, and the tab a
// person came from. The address is read from a small element drawn beside
// the page.
import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import {
  MemoryRouter,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useNavigationType,
} from "react-router";
import { expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { SESSION_KEY } from "../session";
import {
  ADMIN,
  associationRow,
  json,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import { Associations } from "./Associations";

const LIST = "GET /api/work/associations";

const id = (number: number) => `01960000-0000-7000-8000-0000000000a${number}`;

// Five associations, in the server's order, by name. Abbott and Dune have
// the same units, the same count and the same operating cash; Baker has
// books and no closed month; Elm has no books. The closed months are in
// another order by their words than by the months themselves.
const ABBOTT = associationRow({
  id: id(1),
  name: "Abbott Townhomes",
  kind: "townhome",
  state: "TX",
  unit_count: 84,
  waiting: 3,
  closed_through: "2025-02",
  open_from: "2025-03",
  operating_cash_cents: 123456,
  reserve_cash_cents: 0,
});
const BAKER = associationRow({
  id: id(2),
  name: "Baker Condominiums",
  kind: "condo",
  state: "FL",
  unit_count: 212,
  open_from: "2025-01",
});
const CEDAR = associationRow({
  id: id(3),
  name: "Cedar Court",
  kind: "hoa",
  state: "AZ",
  unit_count: 12,
  waiting: 25,
  closed_through: "2024-12",
  open_from: "2025-01",
  operating_cash_cents: -5000,
  reserve_cash_cents: 900000,
});
const DUNE = associationRow({
  id: id(4),
  name: "Dune Villas",
  kind: "hoa",
  state: "TX",
  unit_count: 84,
  waiting: 3,
  closed_through: "2025-04",
  open_from: "2025-05",
  operating_cash_cents: 123456,
  reserve_cash_cents: 10000,
});
const ELM = associationRow({
  id: id(5),
  name: "Elm Park",
  kind: "condo",
  state: "CA",
  unit_count: 7,
});
const FIVE = [ABBOTT, BAKER, CEDAR, DUNE, ELM];

// What each row says, cell by cell.
const CELLS: Record<string, string[]> = {
  Abbott: [
    "Abbott Townhomes",
    "townhome",
    "TX",
    "84",
    "3",
    "February 2025",
    "1,234.56",
    "0.00",
  ],
  Baker: [
    "Baker Condominiums",
    "condo",
    "FL",
    "212",
    "0",
    "No month closed",
    "",
    "",
  ],
  Cedar: [
    "Cedar Court",
    "hoa",
    "AZ",
    "12",
    "25",
    "December 2024",
    "-50.00",
    "9,000.00",
  ],
  Dune: [
    "Dune Villas",
    "hoa",
    "TX",
    "84",
    "3",
    "April 2025",
    "1,234.56",
    "100.00",
  ],
  Elm: ["Elm Park", "condo", "CA", "7", "0", "No books yet", "", ""],
};

const HEADINGS = [
  "Name",
  "Kind",
  "State",
  "Units",
  "Waiting",
  "Closed through",
  "Operating cash",
  "Reserve cash",
];
const NOTE =
  "Operating cash and reserve cash are the balances at the end of the month the books are closed through.";

/** The address the list stands at, drawn beside it. */
function Where() {
  const location = useLocation();
  return (
    <output data-testid="where">{`${location.pathname}${location.search}`}</output>
  );
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** The list at an address, with the address drawn beside it. */
function draw(path = "/associations") {
  // An admin is signed in, so the button that adds one stands beside it all.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  return renderAt(
    path,
    <>
      <Associations />
      <Where />
    </>,
  );
}

function answerWith(rows: unknown[]) {
  return stubFetch({ [LIST]: () => json(200, { items: rows }) });
}

function rowTexts(): string[][] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

/** The first word of each row's name, in the order the rows stand. */
function order(): string {
  return rowTexts()
    .map((cells) => (cells[0] ?? "").split(" ")[0])
    .join(" ");
}

function field(): HTMLInputElement {
  return screen.getByLabelText("Search associations") as HTMLInputElement;
}

function heading(words: string): HTMLElement {
  return screen.getByRole("button", { name: words });
}

/** Each heading that carries `aria-sort`, with what it says. */
function sortedBy(): (string | null)[][] {
  return screen
    .getAllByRole("columnheader")
    .filter((cell) => cell.hasAttribute("aria-sort"))
    .map((cell) => [cell.textContent, cell.getAttribute("aria-sort")]);
}

/** The page holds its title, the button that adds one and one more element,
 * and nothing else: no field, no sentence, no note, no table. */
function expectTitleAnd(text: string) {
  const section = screen.getByRole("heading", { level: 1 }).parentElement;
  expect(
    Array.from(section?.children ?? []).map((child) => child.tagName),
  ).toHaveLength(3);
  expect(section?.textContent).toBe(`AssociationsAdd an association${text}`);
  expect(screen.queryByLabelText("Search associations")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(
    section?.querySelector(".list-note, .filters, .table-card"),
  ).toBeNull();
}

// protects=while the list is on its way the page says so, and holds its title and nothing else, also when the address names a tab;
// fails_when=the loading words are missing, a field, a sentence, a note or a table is shown before the answer, or the words stay after it;
// no_claim=the answer is held back by the test.
test.each(["/associations", "/associations?tab=bank&q=ab"])(
  "at %s shows a loading state until the answer arrives, and nothing else",
  async (path) => {
    let answer: ((response: Response) => void) | undefined;
    stubFetch({
      [LIST]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    draw(path);

    expect(screen.getByText("Loading associations…")).toBeTruthy();
    expectTitleAnd("Loading associations…");

    // The request is sent a tick after render; answer it once it is waiting.
    await vi.waitFor(() => expect(answer).toBeDefined());
    expectTitleAnd("Loading associations…");
    answer?.(json(200, { items: [ABBOTT] }));
    expect(await screen.findByText("Abbott Townhomes")).toBeTruthy();
    expect(screen.queryByText("Loading associations…")).toBeNull();
  },
);

// protects=a company with no associations gets a message, not an empty table, and the page holds its title and nothing else, also when the address names a tab;
// fails_when=an empty table, a search field, the sentence of a tab or the note on cash is shown for a company with no association;
// no_claim=requests are stubbed.
test.each(["/associations", "/associations?tab=bank"])(
  "at %s shows the empty state when there are no associations, and nothing else",
  async (path) => {
    answerWith([]);
    draw(path);

    expect(await screen.findByText("No associations yet")).toBeTruthy();
    expectTitleAnd("No associations yet");
    expect(
      screen.getAllByRole("button").map((button) => button.textContent),
    ).toEqual(["Add an association"]);
  },
);

// protects=a server error is shown as an error, never as an empty list, with a button that asks again, and the page holds its title and nothing else, also when the address names a tab;
// fails_when=a failed read shows an empty list, a table, a field, a sentence or a note, is not an alert, or "Try again" asks nothing;
// no_claim=requests are stubbed.
test.each(["/associations", "/associations?tab=bank"])(
  "at %s shows the error state when the request fails, and nothing else",
  async (path) => {
    let fails = true;
    const { seen } = stubFetch({
      [LIST]: () =>
        fails
          ? json(500, { detail: "figure too large" })
          : json(200, { items: [ABBOTT] }),
    });
    draw(path);

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Could not load associations.");
    expectTitleAnd("Could not load associations. Try again");
    expect(screen.queryByText("No associations yet")).toBeNull();

    fails = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Abbott Townhomes")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(seen()).toEqual([
      "GET /api/work/associations",
      "GET /api/work/associations",
    ]);
  },
);

// protects=U1-10: a row says what its association is, how many things wait there and how its books stand, the name is the one way into the association, and the list is read once, whole;
// fails_when=a heading is missing, out of order or no button, a cell differs from the spec's table, a closed month is written as it is stored, a pill is coloured or shares its cell, a count above zero is no link to that association's work or zero is one, a cash figure of zero is empty or a missing one is not, a row holds a link to another page than the name's, the table stands outside its card, the note on cash is missing, the page has a line of links or "Load more", or it asks `GET /api/associations`;
// no_claim=requests are stubbed with five associations; the browser test reads the list against the real server.
test("each row says what its association is, what waits there and how its books stand", async () => {
  const { seen } = answerWith(FIVE);
  const { container } = draw();

  expect(await screen.findByText("Elm Park")).toBeTruthy();
  // The eight headings in order, each a button named by its words.
  expect(
    screen.getAllByRole("columnheader").map((cell) => cell.textContent),
  ).toEqual(HEADINGS);
  for (const cell of screen.getAllByRole("columnheader")) {
    const button = within(cell).getByRole("button");
    expect(button.textContent).toBe(cell.textContent);
    expect(button.getAttribute("type")).toBe("button");
    expect(cell.getAttribute("scope")).toBe("col");
  }
  for (const words of HEADINGS) {
    expect(heading(words)).toBeTruthy();
  }
  expect(rowTexts()).toEqual([
    CELLS.Abbott,
    CELLS.Baker,
    CELLS.Cedar,
    CELLS.Dune,
    CELLS.Elm,
  ]);

  const cellsOf = (name: string) =>
    Array.from(
      (screen.getByText(name).closest("tr") as HTMLElement).querySelectorAll(
        "td",
      ),
    );
  // A row with a closed month: the name is a link to the trial balance; the
  // kind a quiet pill; the count a link to the association's work; the
  // month in words, as text; a cash figure of zero written out.
  const abbott = cellsOf("Abbott Townhomes");
  expect(
    within(abbott[0] as HTMLElement)
      .getByRole("link", { name: "Abbott Townhomes" })
      .getAttribute("href"),
  ).toBe(`/associations/${ABBOTT.id}/trial-balance`);
  expect(abbott[1]?.querySelector("span")?.className).toBe("pill grey kind");
  expect(
    within(abbott[4] as HTMLElement)
      .getByRole("link", { name: "3" })
      .getAttribute("href"),
  ).toBe(`/work?association_id=${ABBOTT.id}`);
  expect(abbott[5]?.children).toHaveLength(0);
  expect(abbott[7]?.textContent).toBe("0.00");
  for (const index of [3, 4, 6, 7]) {
    expect(abbott[index]?.className, `cell ${index}`).toBe("number");
  }
  // The two links of the row, and no other.
  expect(
    within(abbott[0]?.parentElement as HTMLElement)
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual(["Abbott Townhomes", "3"]);

  // Books and no closed month, and no books: a grey pill alone in its
  // cell; nothing waiting is the text 0 and no link; no cash is an empty
  // cell; and the name is the row's only link.
  for (const [name, words] of [
    ["Baker Condominiums", "No month closed"],
    ["Elm Park", "No books yet"],
  ] as const) {
    const cells = cellsOf(name);
    expect(cells[5]?.children).toHaveLength(1);
    const pill = cells[5]?.firstElementChild;
    expect([pill?.tagName, pill?.className, pill?.textContent]).toEqual([
      "SPAN",
      "pill grey",
      words,
    ]);
    expect(cells[5]?.textContent).toBe(words);
    expect(cells[4]?.textContent).toBe("0");
    expect(cells[4]?.children).toHaveLength(0);
    expect(cells[6]?.childNodes).toHaveLength(0);
    expect(cells[7]?.childNodes).toHaveLength(0);
    expect(
      within(cells[0]?.parentElement as HTMLElement)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual([name]);
  }
  // No row links to a tab by the tab's name.
  for (const words of [
    "Trial balance",
    "Bills",
    "Bank",
    "Statements",
    "Board packets",
    "Reserve plan",
    "Owners",
    "Documents",
  ]) {
    expect(screen.queryByRole("link", { name: words })).toBeNull();
  }

  // The table stands in a card that scrolls, and the note on cash under it.
  const table = screen.getByRole("table");
  expect(table.className).toBe("associations");
  const card = table.parentElement as HTMLElement;
  expect([card.tagName, card.className]).toEqual(["DIV", "table-card"]);
  const note = card.nextElementSibling;
  expect([note?.tagName, note?.className, note?.textContent]).toEqual([
    "P",
    "list-note",
    NOTE,
  ]);
  expect(note?.nextElementSibling).toBeNull();
  // The search stands above the table, in the filters.
  const filters = field().closest("div");
  expect(filters?.classList.contains("filters")).toBe(true);
  expect(filters?.nextElementSibling).toBe(card);
  expect(field().maxLength).toBe(100);
  expect(field().value).toBe("");

  // No line of links, no sentence of a tab and no "Load more".
  expect(container.querySelector("p.page-links")).toBeNull();
  expect(container.querySelectorAll("p.list-note")).toHaveLength(1);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(screen.queryByRole("link", { name: "Audit log" })).toBeNull();
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(seen()).toEqual(["GET /api/work/associations"]);
});

// protects=look rule 5 and U1-10: a name the server sends is shown as text, whatever characters it holds;
// fails_when=markup in an association's name is set as HTML and makes an element;
// no_claim=one name with a tag in it.
test("a name that holds markup is shown as those characters", async () => {
  const name = "Abbott <b>Townhomes</b>";
  answerWith([{ ...ABBOTT, name }]);
  const { container } = draw();
  const link = await screen.findByRole("link", { name });
  expect(link.textContent).toBe(name);
  expect(link.children).toHaveLength(0);
  expect(container.querySelector("b")).toBeNull();
});

// A session that ended while the page was open sends the browser to /signin.
test("a 401 from the list redirects to /signin", async () => {
  const assign = stubLocation("/associations");
  stubFetch({ [LIST]: () => json(401, { detail: "Unauthorized" }) });
  draw();

  await vi.waitFor(() => expect(assign).toHaveBeenCalledWith("/signin"));
  expect(assign).toHaveBeenCalledTimes(1);
  // The cache was cleared with the redirect, so no rows and no stale error.
  expect(screen.queryByRole("table")).toBeNull();
});

// protects=U1-11: a person finds an association by a part of its name as they type it, in any letter case; the search is kept in the address as it is typed, and asks the server nothing;
// fails_when=the search minds the letter case, finds words in another order than typed, loses a space typed at the end, hides every row for a text of spaces, leaves an empty `q` in the address, shows a table or the note when nothing matches, or asks the server again;
// no_claim=five rows, stubbed; names are compared as they are, with no folding of accents.
test("the search finds by a part of the name, in any letter case, as it is typed", async () => {
  const { seen } = answerWith(FIVE);
  const { container } = draw();
  await screen.findByText("Elm Park");
  const user = userEvent.setup();

  // A part of a name, in another letter case.
  await user.type(field(), "TOWN");
  expect(order()).toBe("Abbott");
  expect(where()).toBe("/associations?q=TOWN");
  await user.clear(field());
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  // An empty search is left out of the address.
  expect(where()).toBe("/associations");

  // The whole text as one piece: its words in the order typed.
  await user.type(field(), "abbott town");
  expect(order()).toBe("Abbott");
  expect(where()).toBe("/associations?q=abbott+town");
  // A space typed at the end stays in the field and in the address, and
  // the rows stay.
  await user.type(field(), " ");
  expect(field().value).toBe("abbott town ");
  expect(where()).toBe("/associations?q=abbott+town+");
  expect(order()).toBe("Abbott");
  await user.clear(field());
  await user.type(field(), "town abbott");
  expect(screen.getByText("No association matches.")).toBeTruthy();
  // With none: the field and the line, and no table and no note.
  expect(screen.queryByRole("table")).toBeNull();
  expect(container.querySelector(".table-card, .list-note")).toBeNull();
  expect(field().value).toBe("town abbott");
  expect(field().closest("div")?.nextElementSibling?.textContent).toBe(
    "No association matches.",
  );

  // A text of spaces alone shows every row.
  await user.clear(field());
  await user.type(field(), "   ");
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  expect(where()).toBe("/associations?q=+++");
  // Letters from the middle of a name, and letters two names hold, which
  // stand in the server's order.
  await user.clear(field());
  await user.type(field(), "il");
  expect(order()).toBe("Dune");
  await user.clear(field());
  await user.type(field(), "co");
  expect(order()).toBe("Baker Cedar");
  expect(screen.queryByText("No association matches.")).toBeNull();

  // The answer holds every association: a search asks the server nothing.
  expect(seen()).toEqual(["GET /api/work/associations"]);
});

// The order each column gives at its first press and at its second, by
// the first word of each name.
const ORDERS: [string, string, string, string, string, string][] = [
  // heading, the name in the address, first direction, its order, second direction, its order
  [
    "Kind",
    "kind",
    "asc",
    "Baker Elm Cedar Dune Abbott",
    "desc",
    "Abbott Cedar Dune Baker Elm",
  ],
  [
    "State",
    "state",
    "asc",
    "Cedar Elm Baker Abbott Dune",
    "desc",
    "Abbott Dune Baker Elm Cedar",
  ],
  [
    "Units",
    "units",
    "desc",
    "Baker Abbott Dune Cedar Elm",
    "asc",
    "Elm Cedar Abbott Dune Baker",
  ],
  [
    "Waiting",
    "waiting",
    "desc",
    "Cedar Abbott Dune Baker Elm",
    "asc",
    "Baker Elm Abbott Dune Cedar",
  ],
  // By the month, 2024-12, 2025-02, 2025-04, and not by its words, which
  // would put April first. Baker and Elm have no closed month: last, both
  // times.
  [
    "Closed through",
    "closed",
    "asc",
    "Cedar Abbott Dune Baker Elm",
    "desc",
    "Dune Abbott Cedar Baker Elm",
  ],
  // Baker and Elm have no cash: last, both times. A zero is a value.
  [
    "Operating cash",
    "operating",
    "desc",
    "Abbott Dune Cedar Baker Elm",
    "asc",
    "Cedar Abbott Dune Baker Elm",
  ],
  [
    "Reserve cash",
    "reserve",
    "desc",
    "Cedar Dune Abbott Baker Elm",
    "asc",
    "Abbott Dune Cedar Baker Elm",
  ],
];

// protects=U1-11: a person sorts the list by any column: a press on a heading sorts by it in its first direction, a second press turns it round, and the order is kept in the address;
// fails_when=a heading is no button, a first or a second press gives another order than the spec states, a closed month is sorted by its words, a row with no value does not come last in both directions, rows with equal values change places, `aria-sort` is missing from the sorted heading, wrong, or on another one, the arrow stands elsewhere, or the order is not in the address;
// no_claim=five rows, stubbed; text is compared by its characters' codes, and names stand in the server's order.
test("each heading sorts by its column, first in its own direction and then the other way", async () => {
  const { seen } = answerWith(FIVE);
  const { container } = draw();
  await screen.findByText("Elm Park");
  const arrows = () => container.querySelectorAll("th svg");

  // At rest: the server's order, which is Name, A to Z.
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  expect(sortedBy()).toEqual([["Name", "ascending"]]);
  expect(where()).toBe("/associations");
  expect(arrows()).toHaveLength(1);
  expect(heading("Name").querySelector("svg")).toBe(arrows()[0]);
  expect(arrows()[0]?.getAttribute("aria-hidden")).toBe("true");
  expect(arrows()[0]?.textContent).toBe("");

  // A press on Name sorts Z to A, and the next leaves nothing in the
  // address.
  await userEvent.click(heading("Name"));
  expect(order()).toBe("Elm Dune Cedar Baker Abbott");
  expect(sortedBy()).toEqual([["Name", "descending"]]);
  expect(where()).toBe("/associations?sort=name&dir=desc");
  await userEvent.click(heading("Name"));
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  expect(sortedBy()).toEqual([["Name", "ascending"]]);
  expect(where()).toBe("/associations");

  for (const [words, name, first, firstOrder, second, secondOrder] of ORDERS) {
    const said = (direction: string) =>
      direction === "asc" ? "ascending" : "descending";
    await userEvent.click(heading(words));
    expect(order(), `${words}, first press`).toBe(firstOrder);
    expect(sortedBy(), words).toEqual([[words, said(first)]]);
    expect(where(), words).toBe(`/associations?sort=${name}&dir=${first}`);
    // The arrow stands in the sorted heading, and in no other.
    expect(arrows()).toHaveLength(1);
    expect(heading(words).querySelector("svg")).toBe(arrows()[0]);

    await userEvent.click(heading(words));
    expect(order(), `${words}, second press`).toBe(secondOrder);
    expect(sortedBy(), words).toEqual([[words, said(second)]]);
    expect(where(), words).toBe(`/associations?sort=${name}&dir=${second}`);
    expect(arrows()).toHaveLength(1);
  }

  // From another column a press on Name is A to Z again, its first
  // direction, and leaves nothing in the address.
  await userEvent.click(heading("Name"));
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  expect(where()).toBe("/associations");
  // A sort asks the server nothing.
  expect(seen()).toEqual(["GET /api/work/associations"]);
});

// protects=U1-11: the search, the order and the tab are read from the address and keep each other there, so that a person who comes back to the list finds it as they left it;
// fails_when=a page opened with a search, an order and a tab in its address does not show all three, a `sort` with no `dir` or with an unknown one does not take the column's first direction, a `dir` with no `sort` or an unknown `sort` is not the list at rest, or changing one of the three drops another from the address;
// no_claim=five rows, stubbed.
test("the address holds the search, the order and the tab, and each keeps the others", async () => {
  answerWith(FIVE);
  const first = draw("/associations?sort=waiting&dir=desc&q=ab&tab=bank");
  await screen.findByText("Abbott Townhomes");
  // That search, that order and that tab.
  expect(field().value).toBe("ab");
  expect(order()).toBe("Abbott");
  expect(sortedBy()).toEqual([["Waiting", "descending"]]);
  expect(
    screen.getByText("Choose an association to open its Bank page."),
  ).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "Abbott Townhomes" }).getAttribute("href"),
  ).toBe(`/associations/${ABBOTT.id}/bank`);
  // Each change keeps the other two in the address.
  await userEvent.clear(field());
  expect(where()).toBe("/associations?sort=waiting&dir=desc&tab=bank");
  expect(order()).toBe("Cedar Abbott Dune Baker Elm");
  await userEvent.type(field(), "c");
  expect(where()).toBe("/associations?sort=waiting&dir=desc&tab=bank&q=c");
  expect(order()).toBe("Cedar Baker");
  await userEvent.click(heading("Waiting"));
  expect(where()).toBe("/associations?sort=waiting&dir=asc&tab=bank&q=c");
  expect(order()).toBe("Baker Cedar");
  await userEvent.click(heading("Units"));
  expect(where()).toBe("/associations?sort=units&dir=desc&tab=bank&q=c");
  expect(order()).toBe("Baker Cedar");
  await userEvent.click(heading("Name"));
  expect(where()).toBe("/associations?tab=bank&q=c");
  expect(order()).toBe("Baker Cedar");
  expect(
    screen.getByText("Choose an association to open its Bank page."),
  ).toBeTruthy();
  first.unmount();

  // A `sort` alone takes its column's first direction; so does a `sort`
  // with a `dir` that is neither of the two. A `dir` alone and a `sort`
  // that is none of the eight are the list at rest.
  for (const [search, rows, sorted] of [
    ["?sort=waiting", "Cedar Abbott Dune Baker Elm", ["Waiting", "descending"]],
    ["?sort=kind&dir=up", "Baker Elm Cedar Dune Abbott", ["Kind", "ascending"]],
    ["?sort=kind&dir=", "Baker Elm Cedar Dune Abbott", ["Kind", "ascending"]],
    [
      "?sort=name&dir=desc",
      "Elm Dune Cedar Baker Abbott",
      ["Name", "descending"],
    ],
    ["?sort=name", "Abbott Baker Cedar Dune Elm", ["Name", "ascending"]],
    ["?dir=desc", "Abbott Baker Cedar Dune Elm", ["Name", "ascending"]],
    ["?sort=nothing", "Abbott Baker Cedar Dune Elm", ["Name", "ascending"]],
    [
      "?sort=nothing&dir=desc",
      "Abbott Baker Cedar Dune Elm",
      ["Name", "ascending"],
    ],
    [
      "?sort=Waiting&dir=desc",
      "Abbott Baker Cedar Dune Elm",
      ["Name", "ascending"],
    ],
  ] as const) {
    queryClient.clear();
    const drawn = draw(`/associations${search}`);
    await screen.findByText("Elm Park");
    expect(order(), search).toBe(rows);
    expect(sortedBy(), search).toEqual([sorted]);
    drawn.unmount();
  }
});

// protects=U1-9: reached by the header's link, the list says what a person is choosing for and each name opens that tab of its association; any other `tab` is read as none;
// fails_when=with `?tab=bank` the sentence is missing or a name leads to another page than the bank's, the sentence does not name the tab by its own words, or with an unknown `tab` or none a sentence is shown or a name leads anywhere but to the trial balance;
// no_claim=five rows, stubbed; the eight tabs are the shell's own list.
test("with a tab in the address each name leads to that tab, and any other tab is read as none", async () => {
  answerWith(FIVE);
  const links = () =>
    FIVE.map((row) =>
      screen.getByRole("link", { name: row.name }).getAttribute("href"),
    );
  const sentence = () =>
    Array.from(document.querySelectorAll("p.list-note"))
      .map((note) => note.textContent)
      .filter((text) => text !== NOTE);

  for (const [segment, words] of [
    ["bank", "Bank"],
    ["trial-balance", "Trial balance"],
    ["bills", "Bills"],
    ["close", "Close"],
    ["statements", "Statements"],
    ["board-packets", "Board packets"],
    ["reserve-plan", "Reserve plan"],
    ["owners", "Owners"],
    ["documents", "Documents"],
    ["inspections", "Inspections"],
  ]) {
    queryClient.clear();
    const drawn = draw(`/associations?tab=${segment}`);
    await screen.findByText("Elm Park");
    expect(sentence(), segment).toEqual([
      `Choose an association to open its ${words} page.`,
    ]);
    expect(links(), segment).toEqual(
      FIVE.map((row) => `/associations/${row.id}/${segment}`),
    );
    // The sentence stands under the title and its button, above the search.
    const button = screen.getByRole("heading", { level: 1 }).nextElementSibling;
    expect(button?.className).toBe("add-association-open");
    expect(button?.nextElementSibling?.className).toBe("list-note");
    expect(button?.nextElementSibling?.nextElementSibling).toBe(
      field().closest("div"),
    );
    // A count still leads to the association's work.
    expect(screen.getByRole("link", { name: "25" }).getAttribute("href")).toBe(
      `/work?association_id=${CEDAR.id}`,
    );
    drawn.unmount();
  }

  // Any other `tab`, and none: no sentence, and the trial balance.
  for (const search of [
    "?tab=nothing",
    "?tab=",
    "?tab=Bank",
    "?tab=reports",
    "?tab=board-packets/reports",
    "",
  ]) {
    queryClient.clear();
    const drawn = draw(`/associations${search}`);
    await screen.findByText("Elm Park");
    expect(sentence(), search).toEqual([]);
    expect(links(), search).toEqual(
      FIVE.map((row) => `/associations/${row.id}/trial-balance`),
    );
    expect(
      screen.getByRole("heading", { level: 1 }).nextElementSibling
        ?.nextElementSibling,
    ).toBe(field().closest("div"));
    drawn.unmount();
  }

  // With a tab and a search that finds none: the sentence, the field and
  // the line for none, and no table and no note.
  queryClient.clear();
  const none = draw("/associations?tab=owners&q=zzz");
  expect(await screen.findByText("No association matches.")).toBeTruthy();
  const section = screen.getByRole("heading", { level: 1 }).parentElement;
  expect(
    Array.from(section?.children ?? []).map((child) => [
      child.tagName,
      child.className,
      child.textContent,
    ]),
  ).toEqual([
    ["H1", "", "Associations"],
    ["DIV", "add-association-open", "Add an association"],
    ["P", "list-note", "Choose an association to open its Owners page."],
    ["DIV", "filters association-search", "Search associations"],
    ["P", "status", "No association matches."],
  ]);
  expect(field().value).toBe("zzz");
  expect(screen.queryByRole("table")).toBeNull();
  expect(none.container.querySelector(".table-card")).toBeNull();
  expect(screen.queryByText(NOTE)).toBeNull();
});

// Leads the list to an address as a link would, or back as the browser's
// Back would, and keeps how the list came to each address it stood at.
let lead: (to: string) => void = () => {};
let back: () => void = () => {};
const visits: { key: string; kind: string }[] = [];
function Lead() {
  const navigate = useNavigate();
  const kind = useNavigationType();
  const { key } = useLocation();
  useEffect(() => {
    lead = (to) => navigate(to);
    back = () => navigate(-1);
  }, [navigate]);
  useEffect(() => {
    visits.push({ key, kind });
  }, [key, kind]);
  return null;
}

// protects=U1-11 and part 3: the address is replaced, not added to, as the text or the order changes, so that the browser's Back leaves the list; and the field follows the address when a link or the browser's Back changes it;
// fails_when=typing or sorting adds an entry to the browser's history, so that Back steps through searches; the field keeps a search the address no longer holds after a link led to the list anew; or a person who comes back to the list does not find the search and the order it had;
// no_claim=a router in memory stands for the browser's history: two addresses, the audit log and the list.
test("typing and sorting replace the address, and the field follows a link and the browser's Back", async () => {
  answerWith(FIVE);
  visits.length = 0;
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter
        initialEntries={["/audit", "/associations"]}
        initialIndex={1}
      >
        <Routes>
          <Route path="/associations" element={<Associations />} />
          <Route path="*" element={<p>Another page</p>} />
        </Routes>
        <Where />
        <Lead />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByText("Elm Park");
  const user = userEvent.setup();

  // Six changes of the address, each a replacement.
  await user.type(field(), "une");
  await user.click(heading("Waiting"));
  await user.click(heading("Waiting"));
  await user.type(field(), " ");
  expect(where()).toBe("/associations?q=une+&sort=waiting&dir=asc");
  expect(field().value).toBe("une ");
  expect(order()).toBe("Dune");
  expect(visits.map((visit) => visit.kind)).toEqual([
    "POP",
    ...Array(6).fill("REPLACE"),
  ]);

  // A link into an association, and the browser's Back: the list has the
  // search and the order it had.
  await user.click(screen.getByRole("link", { name: "Dune Villas" }));
  expect(where()).toBe(`/associations/${DUNE.id}/trial-balance`);
  expect(screen.getByText("Another page")).toBeTruthy();
  act(() => back());
  expect(await screen.findByText("Dune Villas")).toBeTruthy();
  expect(where()).toBe("/associations?q=une+&sort=waiting&dir=asc");
  expect(field().value).toBe("une ");
  expect(order()).toBe("Dune");
  expect(sortedBy()).toEqual([["Waiting", "ascending"]]);

  // A link to the list anew, as the side navigation's is, while the list
  // is shown: the field follows the address, and is empty.
  act(() => lead("/associations"));
  expect(where()).toBe("/associations");
  expect(field().value).toBe("");
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  // And one that carries a search: the field holds it.
  act(() => lead("/associations?q=elm"));
  expect(field().value).toBe("elm");
  expect(order()).toBe("Elm");

  // The browser's Back, three times: the list as the first of the two
  // links found it, the list as it was left before them, and then out of
  // the list, to the page before it. No search was stepped through.
  act(() => back());
  expect(where()).toBe("/associations");
  expect(field().value).toBe("");
  expect(order()).toBe("Abbott Baker Cedar Dune Elm");
  act(() => back());
  expect(where()).toBe("/associations?q=une+&sort=waiting&dir=asc");
  expect(field().value).toBe("une ");
  expect(order()).toBe("Dune");
  act(() => back());
  expect(where()).toBe("/audit");
  expect(screen.getByText("Another page")).toBeTruthy();
});
