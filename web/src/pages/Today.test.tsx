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
  const given = {
    scope: "all" as const,
    items: [WAITING, CLEAR, NO_BOOKS],
    unplaced: 2,
    ...answer,
  };
  // What waits by kind, as the server adds it up: each kind over the
  // squares, and the items of no association, which here are invoice
  // emails. A test that wants other totals gives them.
  const totals: Board["totals"] = {};
  if (given.unplaced > 0) {
    totals.invoice_email = given.unplaced;
  }
  for (const square of given.items) {
    for (const [kind, count] of Object.entries(square.kinds)) {
      totals[kind] = (totals[kind] ?? 0) + count;
    }
  }
  return { totals, ...given };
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

// protects=W-10: under All a person sees every association as a square that says whether anything waits there, which of them are their own, how many are in each state and how many items belong to no association, and the square of an association with work leads to that association's work;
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
      // What waits by kind, in the order of the kinds.
      "2 invoice emails for a person",
      "1 bill to approve",
      "24 bills to pay",
      "2 items belong to no association",
      // The three groups, each under its pill. The squares with no books
      // stand behind their button.
      "1 association with work waiting",
      "Abbott Townhomes 25 items waiting Closed through February 2025 Yours",
      "1 association with nothing waiting",
      "Baker Condominiums Nothing waiting Closed through January 2025",
      "1 association with no books yet Show them",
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

  // The three counts, each in the colour of its squares, each the pill
  // that heads its group.
  expect(
    Array.from(main.querySelectorAll("section.board-group")).map((group) => {
      const count = group.querySelector(":scope > .board-counts > span");
      return [count?.textContent, count?.className];
    }),
  ).toEqual([
    ["1 association with work waiting", "pill amber"],
    ["1 association with nothing waiting", "pill green"],
    ["1 association with no books yet", "pill grey"],
  ]);

  // The squares: one for each association. The one with work is the one
  // link, to that association's work; the one with nothing waiting is an
  // element that is no link; and the one with no books is read once
  // "Show them" is pressed.
  const drawn = () =>
    Array.from(main.querySelectorAll(".board .square")).map((square) => [
      square.tagName,
      square.getAttribute("href"),
      square.className,
      square.querySelector(".square-name")?.textContent,
      square.querySelector(".square-state")?.textContent,
      square.querySelector(".square-closed")?.textContent ?? null,
    ]);
  const withBooks = [
    [
      "A",
      `/work?association_id=${WAITING_ID}`,
      "square waiting mine",
      "Abbott Townhomes",
      "25 items waiting",
      "Closed through February 2025",
    ],
    [
      "DIV",
      null,
      "square clear",
      "Baker Condominiums",
      "Nothing waiting",
      "Closed through January 2025",
    ],
  ];
  expect(drawn()).toEqual(withBooks);
  await userEvent.click(
    within(main).getByRole("button", { name: "Show them" }),
  );
  expect(drawn()).toEqual([
    ...withBooks,
    [
      "DIV",
      null,
      "square no_books",
      "Cole Homeowners Association",
      "No books yet",
      null,
    ],
  ]);
  expect(main.querySelectorAll(".board a")).toHaveLength(1);
  // "Yours" is for a screen reader: it is in the link's name and is not
  // drawn.
  const squares = Array.from(main.querySelectorAll(".board .square"));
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
  // Under Mine no association has books and nothing waiting: that pill is
  // not drawn, and no count of zero is written.
  expect(counts()).toEqual([
    "4 associations with work waiting",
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
  // Under Mine no square has the rule or the word. The squares are read
  // once the ones with no books are shown; one of the three is a link.
  await userEvent.click(
    within(main).getByRole("button", { name: "Show them" }),
  );
  expect(
    Array.from(main.querySelectorAll(".board .square")).map(
      (square) => square.className,
    ),
  ).toEqual(["square waiting", "square clear", "square no_books"]);
  expect(main.querySelectorAll(".board a")).toHaveLength(1);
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
  expect(await screen.findByText("Nothing waits.")).toBeTruthy();
  expect(second.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board",
  ]);
  const shown = screen.getByRole("main");
  // With no association nothing waits, and no pill is drawn: a group with
  // no association is not there.
  expect(shown.textContent).toBe(
    ["Today", "MineAll", "Nothing waits."].join(""),
  );
  expect(shown.querySelectorAll(".board-group, .pill")).toHaveLength(0);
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
              // A square with work: one with no books stands behind
              // the fold.
              items: [{ ...WAITING, name: "<b>Bold</b> & <script>Homes" }],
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

// protects=W-11: on the board the side navigation holds the twelve links and marks Today, and there are no tabs of an association;
// fails_when=Today is not the one link marked at /today, with a scope in the address or without, or the tabs are drawn;
// no_claim=the twelve links, their order and their icons at every other route are held by the shell's own test.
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
      "Owner emails",
      "Owner questions",
      "Architectural requests",
      "Agents",
      "Audit log",
      "Staff",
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
// no_claim=the answer is stubbed: two squares that wait, one with one item and one with three, and one of each other state. A count of zero is not drawn (docs/specs/u4-what-waits-first.md), which the tests of that piece hold.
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
  // The square with three items stands before the one with one, and the
  // one with no books is read once "Show them" is pressed.
  await userEvent.click(
    within(main).getByRole("button", { name: "Show them" }),
  );
  expect(
    Array.from(main.querySelectorAll(".board .square")).map((square) => [
      square.querySelector(".square-name")?.textContent,
      square.querySelector(".square-state")?.textContent,
      square.querySelector(".square-closed")?.textContent ?? null,
    ]),
  ).toEqual([
    ["Dale Villas", "3 items waiting", "Closed through December 2024"],
    ["Abbott Townhomes", "1 item waiting", "Closed through February 2025"],
    ["Baker Condominiums", "Nothing waiting", "Closed through January 2025"],
    ["Cole Homeowners Association", "No books yet", null],
  ]);
  // No month as stored anywhere on the page.
  expect(main.textContent).not.toMatch(/[0-9]{4}-[0-9]{2}/);
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

/** A square of a state, by a name of at most six letters, with what a test
 * gives it. Its id is made of its name's letters, so that no two names
 * have one id. */
function squareOf(
  name: string,
  state: Square["state"],
  given: Partial<Square> = {},
): Square {
  const letters = Array.from(name)
    .map((letter) => letter.charCodeAt(0).toString(16))
    .join("")
    .padEnd(12, "0");
  return {
    association_id: `01960000-0000-7000-8000-${letters}`,
    name,
    mine: false,
    state,
    waiting: 0,
    kinds: {},
    closed_through: null,
    ...given,
  };
}

// protects=U4-13: Today leads with what waits by kind: each kind that has an item in the scope is a link whose words are the count with its noun, in the order of the kinds, and it leads to the Work page on that kind, in the scope the answer names;
// fails_when=a kind of the totals has no link or a kind with none has one, the links stand in the order the answer gave them and not in the order of the kinds, a count reads with the wrong noun, a link leads to /work with no kind, to another kind or with the address's scope and not the answer's, a link is drawn as a pill, the list has no name for assistive technology, empty totals leave the place empty or draw a link, or the page asks the server anything but the board, once;
// no_claim=the answers are stubbed; that the totals are the queue's counts is held by the server's tests, and that Work shows the kind is held by its own.
test("what waits by kind is a list of links, each to Work on that kind", async () => {
  // The totals come in an order that is not the order of the kinds.
  const fetched = stubBoard(
    board({
      scope: "all",
      totals: {
        packet_to_make: 3,
        bill_to_pay: 24,
        proposal: 1,
        month_to_close: 1,
        invoice_email: 2,
        bank_to_reconcile: 5,
        bill_to_approve: 1,
      },
    }),
  );
  // The address names no scope: the links hold the one the answer names.
  const first = renderAt("/today", <App />);
  const main = await screen.findByRole("main");
  const list = await within(main).findByRole("list", { name: "What waits" });
  expect(list.tagName).toBe("UL");
  expect(list.className).toBe("board-kinds");
  const links = within(list).getAllByRole("link");
  expect(
    links.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["1 proposal to decide", "/work?scope=all&kind=proposal"],
    ["2 invoice emails for a person", "/work?scope=all&kind=invoice_email"],
    ["1 bill to approve", "/work?scope=all&kind=bill_to_approve"],
    ["24 bills to pay", "/work?scope=all&kind=bill_to_pay"],
    ["5 bank accounts to reconcile", "/work?scope=all&kind=bank_to_reconcile"],
    ["1 month ready to close", "/work?scope=all&kind=month_to_close"],
    ["3 packets to make", "/work?scope=all&kind=packet_to_make"],
  ]);
  // Each entry is one item of the list, and a link is no pill.
  expect(list.children).toHaveLength(7);
  expect(list.querySelector(".pill")).toBeNull();
  for (const link of links) {
    expect(link.className).toBe("");
    expect(link.parentElement?.tagName).toBe("LI");
  }
  // The list stands before the line of the items of no association and
  // before the first group.
  const order = Array.from(
    main.querySelectorAll(".board-kinds, .unplaced, .board-group"),
  ).map((part) => part.className);
  expect(order.slice(0, 3)).toEqual(["board-kinds", "unplaced", "board-group"]);
  // The page asked the board once, and nothing else.
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board",
  ]);
  first.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // Under Mine the links hold that scope, and one kind is one link.
  stubBoard(board({ scope: "mine", totals: { bill_to_pay: 1 } }));
  const second = renderAt("/today?scope=mine", <App />);
  const mine = within(await screen.findByRole("main"));
  expect(
    within(await mine.findByRole("list", { name: "What waits" }))
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["1 bill to pay", "/work?scope=mine&kind=bill_to_pay"]]);
  second.unmount();
  queryClient.clear();

  // With nothing in the totals the place says so, and holds no link: the
  // associations are still drawn under it.
  const third = stubBoard(
    board({ items: [CLEAR, NO_BOOKS], unplaced: 0, totals: {} }),
  );
  renderAt("/today?scope=all", <App />);
  const empty = await screen.findByRole("main");
  const says = await within(empty).findByText("Nothing waits.");
  expect(says.tagName).toBe("P");
  expect(says.querySelector("a")).toBeNull();
  expect(within(empty).queryByRole("list", { name: "What waits" })).toBeNull();
  expect(empty.querySelector(".board-kinds")).toBeNull();
  expect(
    Array.from(empty.querySelectorAll("a")).filter((link) =>
      (link.getAttribute("href") ?? "").includes("kind="),
    ),
  ).toEqual([]);
  expect(empty.textContent).toBe(
    [
      "Today",
      "MineAll",
      "Nothing waits.",
      "1 association with nothing waiting",
      "Baker Condominiums Nothing waiting Closed through January 2025",
      "1 association with no books yet Show them",
    ].join(""),
  );
  expect(third.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/board?scope=all",
  ]);
});

// protects=U4-14: the associations stand in the order of the work: those with work first, the most work first, then those with nothing waiting, each group a region under the pill that counts it, and a group with no association is not drawn;
// fails_when=the squares stand in the answer's order, two with the same number of items change places, a square with nothing waiting stands before one with work, a group is no region or is named otherwise than by its pill, a pill's words or its class differ from those of `main`, a pill is drawn for a group with no association, so that it holds a zero, or the page's text differs from the one written out;
// no_claim=the answers are stubbed: eight associations, two of them with two items each; which colour a class draws is held by the style sheet's own tests and judged from the photographs.
test("the associations with work stand first, the most work first, each group under its pill", async () => {
  const items = [
    squareOf("Abbott", "waiting", { waiting: 2, kinds: { proposal: 2 } }),
    squareOf("Baker", "clear", { closed_through: "2025-01" }),
    squareOf("Cole", "no_books"),
    squareOf("Dale", "waiting", { waiting: 7, kinds: { bill_to_pay: 7 } }),
    squareOf("Elm", "waiting", { waiting: 2, kinds: { bill_to_pay: 2 } }),
    squareOf("Fir", "clear"),
    squareOf("Gale", "no_books"),
    squareOf("Hale", "waiting", { waiting: 1, kinds: { proposal: 1 } }),
  ];
  stubBoard(board({ items, unplaced: 0 }));
  const first = renderAt("/today?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Dale");

  // Everything the page says, in order.
  expect(main.textContent).toBe(
    [
      "Today",
      "MineAll",
      "3 proposals to decide",
      "9 bills to pay",
      "4 associations with work waiting",
      "Dale 7 items waiting",
      // Two with two items each: in the answer's order.
      "Abbott 2 items waiting",
      "Elm 2 items waiting",
      "Hale 1 item waiting",
      "2 associations with nothing waiting",
      "Baker Nothing waiting Closed through January 2025",
      "Fir Nothing waiting",
      "2 associations with no books yet Show them",
    ].join(""),
  );
  // Each group is a region named by its pill, which has the words and the
  // class it has on `main`.
  const regions = within(main).getAllByRole("region");
  expect(
    regions.map((region) => {
      const pill = region.querySelector(":scope > .board-counts > span");
      return [
        region.tagName,
        region.className,
        region.getAttribute("aria-labelledby") === pill?.id && pill?.id !== "",
        pill?.textContent,
        pill?.className,
        Array.from(region.querySelectorAll(".square-name")).map(
          (name) => name.textContent,
        ),
      ];
    }),
  ).toEqual([
    [
      "SECTION",
      "board-group",
      true,
      "4 associations with work waiting",
      "pill amber",
      ["Dale", "Abbott", "Elm", "Hale"],
    ],
    [
      "SECTION",
      "board-group",
      true,
      "2 associations with nothing waiting",
      "pill green",
      ["Baker", "Fir"],
    ],
    [
      "SECTION",
      "board-group",
      true,
      "2 associations with no books yet",
      "pill grey",
      [],
    ],
  ]);
  for (const name of [
    "4 associations with work waiting",
    "2 associations with nothing waiting",
    "2 associations with no books yet",
  ]) {
    expect(within(main).getByRole("region", { name })).toBeTruthy();
  }
  // Under each pill its squares stand in a list of their own.
  for (const region of regions.slice(0, 2)) {
    expect(region.querySelectorAll(":scope > ul.board")).toHaveLength(1);
  }
  first.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // A group with no association is not drawn, so no pill holds a zero:
  // with work alone, with nothing waiting alone, and with no books alone.
  for (const [alone, said] of [
    ["waiting", "1 association with work waiting"],
    ["clear", "1 association with nothing waiting"],
    ["no_books", "1 association with no books yet"],
  ] as const) {
    stubBoard(
      board({
        items: [
          squareOf("Ivy", alone, alone === "waiting" ? { waiting: 1 } : {}),
        ],
        unplaced: 0,
        totals: {},
      }),
    );
    const drawn = renderAt("/today?scope=all", <App />);
    const shown = await screen.findByRole("main");
    await within(shown).findByText(said);
    expect(within(shown).getAllByRole("region")).toHaveLength(1);
    expect(
      Array.from(shown.querySelectorAll(".board-counts span")).map(
        (pill) => pill.textContent,
      ),
    ).toEqual([said]);
    expect(shown.textContent).not.toMatch(/\b0 associations?\b/);
    drawn.unmount();
    queryClient.clear();
  }
});

// protects=U4-15: the associations with no books are one line until a person asks for them, and only a square with work can be pressed: one with nothing waiting or with no books would lead to a page that says nothing waits;
// fails_when=the squares with no books are drawn when the page opens, the button does not say whether they are shown, pressing it does not show them in the answer's order or pressing it again does not take them away, a square with nothing waiting or with no books is a link, the square with work leads elsewhere than to that association's work, or under All a square of the asker's own loses its rule or its "Yours" in one of the three groups;
// no_claim=the answer is stubbed: two associations in each state, one of each the asker's own. The fold is not kept in the address: it is closed each time the page opens.
test("the squares with no books stand behind a button, and only a square with work is a link", async () => {
  const items = [
    squareOf("Abbott", "waiting", { waiting: 2, mine: true }),
    squareOf("Baker", "clear", { mine: true }),
    squareOf("Cole", "no_books"),
    squareOf("Dale", "waiting", { waiting: 5 }),
    squareOf("Elm", "clear"),
    squareOf("Fir", "no_books", { mine: true }),
  ];
  stubBoard(board({ items, unplaced: 0 }));
  renderAt("/today?scope=all", <App />);
  const main = await screen.findByRole("main");
  await within(main).findByText("Dale");
  const named = () =>
    Array.from(main.querySelectorAll(".board .square")).map((square) => [
      square.querySelector(".square-name")?.textContent,
      square.tagName,
      square.className,
      square.querySelector(".visually-hidden")?.textContent ?? null,
    ]);
  const withBooks = [
    ["Dale", "A", "square waiting", null],
    ["Abbott", "A", "square waiting mine", "Yours"],
    ["Baker", "DIV", "square clear mine", "Yours"],
    ["Elm", "DIV", "square clear", null],
  ];

  // As the page opens: no square with no books, and a button that says so.
  expect(named()).toEqual(withBooks);
  expect(within(main).queryByText("Cole")).toBeNull();
  expect(within(main).queryByText("Fir")).toBeNull();
  const group = within(main).getByRole("region", {
    name: "2 associations with no books yet",
  });
  expect(group.querySelector(".board")).toBeNull();
  const fold = within(group).getByRole("button", { name: "Show them" });
  expect(fold.getAttribute("aria-expanded")).toBe("false");
  expect(fold.getAttribute("type")).toBe("button");
  // The button stands in the head of its group, after the pill, and is no
  // pill.
  expect(fold.parentElement?.className).toBe("board-counts");
  expect(fold.previousElementSibling?.className).toBe("pill grey");
  expect(fold.className).not.toMatch(/\bpill\b/);
  expect(within(main).getAllByRole("button")).toEqual([fold]);

  // Pressed: the squares stand under it, in the answer's order, none a
  // link, and the button offers to hide them.
  await userEvent.click(fold);
  expect(named()).toEqual([
    ...withBooks,
    ["Cole", "DIV", "square no_books", null],
    ["Fir", "DIV", "square no_books mine", "Yours"],
  ]);
  const open = within(group).getByRole("button", { name: "Hide them" });
  expect(open).toBe(fold);
  expect(open.getAttribute("aria-expanded")).toBe("true");
  expect(within(group).queryByRole("button", { name: "Show them" })).toBeNull();
  expect(
    Array.from(group.querySelectorAll(".board .square-name")).map(
      (name) => name.textContent,
    ),
  ).toEqual(["Cole", "Fir"]);

  // Only a square with work is a link, and it leads to that association's
  // work.
  expect(
    Array.from(main.querySelectorAll(".board a")).map((link) =>
      link.getAttribute("href"),
    ),
  ).toEqual(
    ["Dale", "Abbott"].map(
      (name) =>
        `/work?association_id=${items.find((item) => item.name === name)?.association_id}`,
    ),
  );
  expect(main.querySelectorAll(".board .square")).toHaveLength(6);

  // Pressed again: they are gone.
  await userEvent.click(open);
  expect(named()).toEqual(withBooks);
  expect(
    within(group)
      .getByRole("button", { name: "Show them" })
      .getAttribute("aria-expanded"),
  ).toBe("false");
});
