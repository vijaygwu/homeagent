// The board of every association (docs/specs/m2-2-work-in-view.md, W-10 to
// W-12): what the page shows of the answer of GET /api/work/board, in the
// words the spec gives, and its place in the shell.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import agentRunsSource from "./AgentRuns.tsx?raw";
import todaySource from "./Today.tsx?raw";
import workSource from "./Work.tsx?raw";

type Board = components["schemas"]["BoardOut"];
type Square = components["schemas"]["BoardItemOut"];

const WAITING_ID = "01960000-0000-7000-8000-0000000000a1";
const CLEAR_ID = "01960000-0000-7000-8000-0000000000a2";
const NO_BOOKS_ID = "01960000-0000-7000-8000-0000000000a3";
const SESSION = {
  "GET /api/auth/csrf": () => noContent(),
  "GET /api/me": () => json(200, ADMIN),
};

const WAITING: Square = {
  association_id: WAITING_ID,
  name: "Abbott Townhomes",
  mine: true,
  state: "waiting",
  waiting: 25,
  kinds: { bill_to_approve: 1, bill_to_pay: 24 },
  closed_through: "2025-02",
};
const CLEAR: Square = {
  association_id: CLEAR_ID,
  name: "Baker Condominiums",
  mine: false,
  state: "clear",
  waiting: 0,
  kinds: {},
  closed_through: "2025-01",
};
const NO_BOOKS: Square = {
  association_id: NO_BOOKS_ID,
  name: "Cole Homeowners Association",
  mine: false,
  state: "no_books",
  waiting: 0,
  kinds: {},
  closed_through: null,
};

function board(answer: Partial<Board> = {}): Board {
  return {
    scope: "all",
    items: [WAITING, CLEAR, NO_BOOKS],
    unplaced: 2,
    ...answer,
  };
}

function stubBoard(answer: Board) {
  return stubFetch({
    ...SESSION,
    "GET /api/work/board": () => json(200, answer),
  });
}

/** The words of the links of the side navigation that are marked. */
function markedInMain(): (string | null)[] {
  return within(screen.getByRole("navigation", { name: "Main" }))
    .getAllByRole("link")
    .filter((link) => link.getAttribute("aria-current") === "page")
    .map((link) => link.textContent);
}

// protects=W-10: under All a person sees every association as a square that says whether anything waits there, which of them are their own, how many are in each state and how many items belong to no association, and each square leads to that association's work;
// fails_when=a square, its words, its colour's class or its address is wrong, an association that is the asker's has no rule or no "Yours", one that is not has either, a count of the three is wrong, the line of unplaced items is missing or leads elsewhere, the scope asked for is not the address's, or All is not the link that is marked;
// no_claim=the answer is stubbed; which colour a class draws is held by the style sheet's own tests and judged from the photographs.
test("under All the board shows a square for each association, and marks the asker's own", async () => {
  const fetched = stubBoard(board());
  renderAt("/today?scope=all", <App />);

  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Abbott Townhomes")).toBeTruthy();
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board?scope=all",
  ]);
  expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
    "Today",
  );
  // Everything the page says, in order.
  expect(main.textContent).toBe(
    [
      "Today",
      "MineAll",
      "2 items belong to no association",
      "1 association with work waiting 1 association with nothing waiting 1 association with no books yet",
      "Abbott Townhomes 25 items waiting Closed through February 2025 Yours",
      "Baker Condominiums Nothing waiting Closed through January 2025",
      "Cole Homeowners Association No books yet",
    ].join(""),
  );

  // The two links of the scope, with the one the answer names marked.
  const mine = within(main).getByRole("link", { name: "Mine" });
  const all = within(main).getByRole("link", { name: "All" });
  expect(mine.getAttribute("href")).toBe("/today?scope=mine");
  expect(all.getAttribute("href")).toBe("/today?scope=all");
  expect(mine.hasAttribute("aria-current")).toBe(false);
  expect(all.getAttribute("aria-current")).toBe("page");

  // The items of no association lead to the work.
  expect(
    within(main)
      .getByRole("link", { name: "2 items belong to no association" })
      .getAttribute("href"),
  ).toBe("/work");

  // The three counts, each in the colour of its squares.
  const counts = main.querySelector(".board-counts") as HTMLElement;
  expect(
    Array.from(counts.children).map((count) => [
      count.textContent,
      count.className,
    ]),
  ).toEqual([
    ["1 association with work waiting", "pill amber"],
    ["1 association with nothing waiting", "pill green"],
    ["1 association with no books yet", "pill grey"],
  ]);

  // The squares: one for each association, in the answer's order, each a
  // link to that association's work.
  const squares = Array.from(main.querySelectorAll(".board a"));
  expect(
    squares.map((square) => [
      square.getAttribute("href"),
      square.className,
      square.querySelector(".square-name")?.textContent,
      square.querySelector(".square-state")?.textContent,
      square.querySelector(".square-closed")?.textContent ?? null,
    ]),
  ).toEqual([
    [
      `/work?association_id=${WAITING_ID}`,
      "square waiting mine",
      "Abbott Townhomes",
      "25 items waiting",
      "Closed through February 2025",
    ],
    [
      `/work?association_id=${CLEAR_ID}`,
      "square clear",
      "Baker Condominiums",
      "Nothing waiting",
      "Closed through January 2025",
    ],
    [
      `/work?association_id=${NO_BOOKS_ID}`,
      "square no_books",
      "Cole Homeowners Association",
      "No books yet",
      null,
    ],
  ]);
  // "Yours" is for a screen reader: it is in the link's name and is not
  // drawn.
  const yours = within(main).getAllByText("Yours");
  expect(yours).toHaveLength(1);
  expect(yours[0]?.className).toBe("visually-hidden");
  expect(squares[0]?.contains(yours[0] ?? null)).toBe(true);
});

// protects=W-10: each of the three counts is the number of squares in its own state;
// fails_when=a count is of another state than its words say, or is the number of all the squares;
// no_claim=two answers, in which no two states have the same number of squares. A deliberate break that swapped two counts passed every test while the first test's answer, with one square in each state, was the only one that held them.
test("each of the three counts is of its own state", async () => {
  const square = (state: Square["state"], number: number): Square => ({
    ...NO_BOOKS,
    association_id: `01960000-0000-7000-8000-0000000001${state.length}${number}`,
    name: `${state} ${number}`,
    state,
    waiting: state === "waiting" ? number : 0,
  });
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/work/board": (request) =>
      json(
        200,
        new URL(request.url).searchParams.get("scope") === "mine"
          ? board({
              scope: "mine",
              items: [1, 2, 3, 4]
                .map((number) => square("waiting", number))
                .concat([square("no_books", 1), square("no_books", 2)]),
            })
          : board({
              items: [
                square("waiting", 1),
                square("clear", 1),
                square("clear", 2),
                square("no_books", 1),
                square("no_books", 2),
                square("no_books", 3),
              ],
            }),
      ),
  });
  renderAt("/today?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("clear 2");
  const counts = () =>
    Array.from(main.querySelectorAll(".board-counts span")).map(
      (count) => count.textContent,
    );
  expect(counts()).toEqual([
    "1 association with work waiting",
    "2 associations with nothing waiting",
    "3 associations with no books yet",
  ]);

  await userEvent.click(within(main).getByRole("link", { name: "Mine" }));
  await within(main).findByText("waiting 4");
  expect(counts()).toEqual([
    "4 associations with work waiting",
    "0 associations with nothing waiting",
    "2 associations with no books yet",
  ]);
  expect(fetched.seen().slice(2)).toEqual([
    "GET /api/work/board?scope=all",
    "GET /api/work/board?scope=mine",
  ]);
});

// protects=W-10: with no scope in the address the page asks for none, so that the server chooses, and marks the scope the answer names; under Mine every square is the asker's and none is marked as theirs; the line of unplaced items is in the singular for one and is not shown for none;
// fails_when=the page sends a scope the address did not hold, marks the link the address would suggest and not the answer's, draws a rule or says "Yours" under Mine, writes "1 items", or shows the line for no item;
// no_claim=the answers are stubbed.
test("with no scope in the address the page asks for none and marks the one the answer names", async () => {
  const fetched = stubBoard(board({ scope: "mine", unplaced: 1 }));
  const first = renderAt("/today", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Abbott Townhomes")).toBeTruthy();

  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board",
  ]);
  expect(
    within(main)
      .getByRole("link", { name: "Mine" })
      .getAttribute("aria-current"),
  ).toBe("page");
  expect(
    within(main)
      .getByRole("link", { name: "All" })
      .hasAttribute("aria-current"),
  ).toBe(false);
  // Under Mine no square has the rule or the word.
  expect(
    Array.from(main.querySelectorAll(".board a")).map(
      (square) => square.className,
    ),
  ).toEqual(["square waiting", "square clear", "square no_books"]);
  expect(within(main).queryByText("Yours")).toBeNull();
  expect(
    within(main)
      .getByRole("link", { name: "1 item belongs to no association" })
      .getAttribute("href"),
  ).toBe("/work");
  first.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // A scope the page does not know is not passed on either.
  const second = stubBoard(board({ scope: "all", unplaced: 0, items: [] }));
  renderAt("/today?scope=everyone", <App />);
  expect(
    await screen.findByText("0 associations with no books yet"),
  ).toBeTruthy();
  expect(second.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board",
  ]);
  const shown = screen.getByRole("main");
  expect(shown.textContent).toBe(
    [
      "Today",
      "MineAll",
      "0 associations with work waiting 0 associations with nothing waiting 0 associations with no books yet",
    ].join(""),
  );
  expect(within(shown).queryByText(/no association/)).toBeNull();
  expect(shown.querySelectorAll(".board a")).toHaveLength(0);
});

// protects=choosing the other scope fetches the board again for it, and the mark follows the answer;
// fails_when=the link leads nowhere, the board is not fetched for the scope chosen, or the mark stays on the first;
// no_claim=the answers are stubbed, one for each scope.
test("choosing Mine fetches the board for it", async () => {
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/work/board": (request) =>
      json(
        200,
        new URL(request.url).searchParams.get("scope") === "mine"
          ? board({ scope: "mine", items: [WAITING], unplaced: 2 })
          : board(),
      ),
  });
  renderAt("/today?scope=all", <App />);
  const main = await screen.findByRole("main");
  expect(await within(main).findByText("Baker Condominiums")).toBeTruthy();

  await userEvent.click(within(main).getByRole("link", { name: "Mine" }));
  await waitFor(() =>
    expect(within(main).queryByText("Baker Condominiums")).toBeNull(),
  );
  expect(within(main).getByText("Abbott Townhomes")).toBeTruthy();
  expect(fetched.seen().slice(2)).toEqual([
    "GET /api/work/board?scope=all",
    "GET /api/work/board?scope=mine",
  ]);
  expect(
    within(main)
      .getByRole("link", { name: "Mine" })
      .getAttribute("aria-current"),
  ).toBe("page");
  expect(
    within(main)
      .getByRole("link", { name: "All" })
      .hasAttribute("aria-current"),
  ).toBe(false);
});

// protects=a board that cannot be read says so and can be asked for again, and a name the server sends is shown as text;
// fails_when=a failed request leaves the page empty or shows squares, Try again does not ask again, or markup in a name is drawn as markup;
// no_claim=one failure, a 500.
test("a board that could not be loaded says so, and a name is shown as text", async () => {
  let failing = true;
  const fetched = stubFetch({
    ...SESSION,
    "GET /api/work/board": () =>
      failing
        ? json(500, { detail: "Server error" })
        : json(
            200,
            board({
              items: [{ ...NO_BOOKS, name: "<b>Bold</b> & <script>Homes" }],
            }),
          ),
  });
  renderAt("/today", <App />);
  const main = await screen.findByRole("main");
  const alert = await within(main).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the board. Try again");
  expect(main.querySelectorAll(".board a")).toHaveLength(0);
  // Neither link is marked while there is no answer.
  expect(
    main.querySelectorAll('.scope-links a[aria-current="page"]'),
  ).toHaveLength(0);

  failing = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  const name = await within(main).findByText("<b>Bold</b> & <script>Homes");
  expect(name.className).toBe("square-name");
  expect(main.querySelector("b, script")).toBeNull();
  expect(
    fetched.seen().filter((request) => request.startsWith("GET /api/work")),
  ).toHaveLength(2);
});

// protects=W-11: on the board the side navigation holds the eight links and marks Today, and there are no tabs of an association;
// fails_when=Today is not the one link marked at /today, with a scope in the address or without, or the tabs are drawn;
// no_claim=the eight links, their order and their icons at every other route are held by the shell's own test.
test.each(["/today", "/today?scope=all", "/today?scope=mine"])(
  "%s is drawn in the shell with Today marked",
  async (path) => {
    stubBoard(board());
    renderAt(path, <App />);
    await screen.findByText("Abbott Townhomes");
    expect(markedInMain()).toEqual(["Today"]);
    expect(
      within(screen.getByRole("navigation", { name: "Main" }))
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual([
      "Today",
      "Work",
      "Associations",
      "Vendors",
      "Invoice inbox",
      "Lender questionnaires",
      "Agents",
      "Audit log",
    ]);
    expect(
      screen.queryByRole("navigation", { name: "Association" }),
    ).toBeNull();
    expect(screen.getAllByRole("main")).toHaveLength(1);
  },
);

// protects=W-12 and rule 5: the three pages write no colour and no style of their own, name no other origin, and set nothing the server sends as HTML;
// fails_when=a page's source holds an inline style, a colour, an address of another host, or sets HTML;
// no_claim=the sources are read as text; the style sheet's own rules are held by its tests, and that no dependency or file was added is shown by the list of changed paths.
test.each([
  ["Today.tsx", todaySource],
  ["Work.tsx", workSource],
  ["AgentRuns.tsx", agentRunsSource],
])(
  "%s writes no colour, names no other origin and sets no HTML",
  (_, source) => {
    expect(source.length).toBeGreaterThan(1000);
    expect(source.match(/\bstyle\s*=/g)).toBeNull();
    expect(source.match(/#[0-9a-f]{3,8}\b/gi)).toBeNull();
    expect(source.match(/\b(rgba?|hsla?)\s*\(/gi)).toBeNull();
    expect(source.match(/\b(fill|stroke|color)\s*=/g)).toBeNull();
    expect(source.match(/https?:|\/\/[a-z0-9.-]+\.[a-z]{2,}/gi)).toBeNull();
    expect(
      source.match(/dangerouslySetInnerHTML|innerHTML|outerHTML/g),
    ).toBeNull();
    // The elements of HTML that load something, in lower case as HTML
    // writes them: `Link` is the router's, and leads to a page of the app.
    expect(
      source.match(/<img\b|<link\b|<script\b|<iframe\b|@import|url\(/g),
    ).toBeNull();
  },
);

// protects=U3-20 and U3-18: a count of Today says what it counts: a pill counts associations and a square counts items, each with its noun in the singular for one, and a square's month is written in words;
// fails_when=a pill reads "1 associations" or "2 association", a square reads "1 items waiting" or a bare "N waiting", a pill counts the items of its squares, or the month a square is closed through is shown as stored;
// no_claim=the answer is stubbed: two squares that wait, one with one item and one with three, and one of each other state. The count of zero is left as it is, to the piece that owns the page's order.
test("a pill counts associations and a square counts items, each with its noun", async () => {
  stubBoard(
    board({
      unplaced: 0,
      items: [
        { ...WAITING, waiting: 1, kinds: { bill_to_approve: 1 } },
        {
          ...WAITING,
          association_id: "01960000-0000-7000-8000-0000000000a4",
          name: "Dale Villas",
          mine: false,
          waiting: 3,
          kinds: { bill_to_pay: 3 },
          closed_through: "2024-12",
        },
        CLEAR,
        NO_BOOKS,
      ],
    }),
  );
  renderAt("/today?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Dale Villas");

  expect(
    Array.from(main.querySelectorAll(".board-counts span")).map((count) => [
      count.textContent,
      count.className,
    ]),
  ).toEqual([
    // Two associations wait, with four items between them: the pill
    // counts the associations.
    ["2 associations with work waiting", "pill amber"],
    ["1 association with nothing waiting", "pill green"],
    ["1 association with no books yet", "pill grey"],
  ]);
  expect(
    Array.from(main.querySelectorAll(".board .square")).map((square) => [
      square.querySelector(".square-name")?.textContent,
      square.querySelector(".square-state")?.textContent,
      square.querySelector(".square-closed")?.textContent ?? null,
    ]),
  ).toEqual([
    ["Abbott Townhomes", "1 item waiting", "Closed through February 2025"],
    ["Dale Villas", "3 items waiting", "Closed through December 2024"],
    ["Baker Condominiums", "Nothing waiting", "Closed through January 2025"],
    ["Cole Homeowners Association", "No books yet", null],
  ]);
  // No month as stored anywhere on the page.
  expect(main.textContent).not.toMatch(/[0-9]{4}-[0-9]{2}/);
});
