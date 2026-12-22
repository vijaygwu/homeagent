// The owner's home page (docs/specs/m2-3-architectural-requests.md, "The
// owner's home page", criteria 26 to 31). What the page says of a home,
// word for word, is held by `look.test.tsx`; its paging and its failures by
// `PortalApp.test.tsx`; where nothing scrolls, by a browser file.
import { cleanup, screen, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { Root } from "../Root";
import { json, noContent, renderAt, stubFetch } from "../test/helpers";
import type {
  ActivityItem,
  PortalChange,
  PortalQuestion,
  PortalUnit,
} from "./client";
import {
  balanceParts,
  descriptionInWords,
  dollars,
  homeInWords,
  streetInWords,
} from "./homeWords";

const COMPANY = "01960000-0000-7000-8000-00000000000a";
const OWNER = {
  person: {
    id: "01960000-0000-7000-8000-0000000000c1",
    full_name: "Casey Morgan",
  },
  email: "casey@example.com",
  company: { id: COMPANY, name: "Alder Management" },
};
const QUESTIONS = "GET /api/portal/questions";
const CHANGES = "GET /api/portal/architectural-requests";

beforeEach(() => {
  queryClient.clear();
  window.localStorage.clear();
});

function idOf(number: number): string {
  return `01960000-0000-7000-8000-0000000000b${number}`;
}

function unit(number: number, changes: Partial<PortalUnit> = {}): PortalUnit {
  return {
    unit: {
      id: idOf(number),
      label: `000${number}`,
      street: `061${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: {
      id: "01960000-0000-7000-8000-0000000000a1",
      name: "Alder Association 1",
    },
    owned_since: "2024-06-01",
    has_ledger: true,
    balance_cents: 0,
    brought_forward_cents: 0,
    ...changes,
  };
}

function charge(date: string, cents: number): ActivityItem {
  return {
    date,
    kind: "charge",
    description: `Assessment ${date.slice(0, 7)}`,
    amount_cents: cents,
  };
}

function payment(date: string, cents: number): ActivityItem {
  return {
    date,
    kind: "payment",
    description: "Payment by check",
    amount_cents: cents,
  };
}

function question(
  id: string,
  home: number,
  day: string,
  text: string,
  state: PortalQuestion["state"] = "with_staff",
): PortalQuestion {
  return {
    id,
    unit: { id: idOf(home), label: `000${home}` },
    asked_on: day,
    text,
    state,
    answer: null,
    person_asked: false,
    may_ask_for_a_person: false,
    reply: null,
  };
}

function change(
  id: string,
  home: number,
  day: string,
  text: string,
  state: PortalChange["state"] = "waiting",
): PortalChange {
  return {
    id,
    unit: { id: idOf(home), label: `000${home}`, street: "" },
    association: {
      id: "01960000-0000-7000-8000-0000000000a1",
      name: "Alder Association 1",
    },
    kind: "fence",
    text,
    sent_on: day,
    state,
    follows_sent_on: null,
    sent_again_on: null,
    may_send_again: false,
    corrects_shown_on: null,
    decision: null,
  };
}

type Routes = Parameters<typeof stubFetch>[0];

/** The page of these homes, each with the activity it is given. */
function open(
  homes: PortalUnit[],
  activity: { items: ActivityItem[]; next_cursor: string | null } = {
    items: [],
    next_cursor: null,
  },
  routes: Routes = {},
) {
  const all: Routes = {
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/portal/me": () => json(200, OWNER),
    "GET /api/portal/units": () =>
      json(200, { as_of: "2025-02-28", items: homes }),
  };
  for (const { unit: home } of homes) {
    all[`GET /api/portal/units/${home.id}/activity`] = () =>
      json(200, activity);
  }
  const stub = stubFetch({ ...all, ...routes });
  renderAt("/portal", <Root />);
  return stub;
}

async function sectionOf(home: PortalUnit): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", {
    level: 1,
    name: streetInWords(home.unit.street),
  });
  return heading.closest("section") as HTMLElement;
}

/** The facts under the balance, each as its name and what it says. */
function factsOf(section: HTMLElement): (string | null)[][] {
  return Array.from(section.querySelectorAll("dl > div")).map((fact) =>
    Array.from(fact.children).map((part) => part.textContent),
  );
}

/** The card of what the owner asked: each line's link, address, day and
 * state. */
function recentOf(section: HTMLElement): (string | null | undefined)[][] {
  return Array.from(section.querySelectorAll(".home-recent li")).map((line) => {
    const link = line.querySelector("a");
    return [
      link?.textContent,
      link?.getAttribute("href"),
      ...Array.from(line.querySelectorAll("span"), (part) => part.textContent),
    ];
  });
}

// protects=M2-3 criteria 26 and 27: a street is shown without the zeros at its front and loses nothing else, an assessment's month is in words and any other description is as it was sent, an amount has a dollar sign and a zero its digits, and the balance is one sentence in its three cases;
// fails_when=a zero inside or at the end of a number goes, a street of a name alone or of a zero alone changes, a description that is no assessment is reworded, a month 13 is written as a month, or a sentence is another;
// no_claim=how a day and a month are written is `dates.test.ts`'s to hold.
test("the words of a home: its street, its activity, its balance", () => {
  for (const [stored, shown] of [
    ["0616 Maria Junctions", "616 Maria Junctions"],
    ["0010 Oak Street", "10 Oak Street"],
    ["1001 Oak Street", "1001 Oak Street"],
    ["000 Oak Street", "000 Oak Street"],
    ["Oak Street 007", "Oak Street 007"],
  ] as const) {
    expect(streetInWords(stored)).toBe(shown);
  }
  expect(homeInWords({ label: "0001", street: "0616 Maria Junctions" })).toBe(
    "616 Maria Junctions (home 0001)",
  );
  expect([0, 5, 34700, 123456789].map(dollars)).toEqual([
    "$0.00",
    "$0.05",
    "$347.00",
    "$1,234,567.89",
  ]);
  const described = (description: string) =>
    descriptionInWords({ ...charge("2025-02-01", 1), description });
  expect(described("Assessment 2025-02")).toBe("February 2025 assessment");
  for (const other of [
    "Assessment 2025-13",
    "Assessment 2025-02 late",
    "Payment by card",
  ]) {
    expect(described(other)).toBe(other);
  }
  expect(balanceParts(unit(1, { balance_cents: 1 }), "2025-02-28")).toEqual({
    before: "You owe",
    figure: "$0.01",
    after: "as of Feb 28, 2025.",
  });
  expect(balanceParts(unit(1, { balance_cents: -1 }), "2025-02-28")).toEqual({
    before: "You have a credit of",
    figure: "$0.01",
    after: "as of Feb 28, 2025.",
  });
  expect(balanceParts(unit(1), "2025-02-28")).toEqual({
    before: null,
    figure: "Nothing is owed",
    after: "as of Feb 28, 2025.",
  });
});

// protects=M2-3 criterion 27: the last payment and the last assessment are the newest of the activity's first page; one that is not on it is left out while more follows, and is said to be none, with the owner's first day, where nothing does;
// fails_when=an older item is shown, a charge is taken for a payment, the page says that there was none while earlier activity stands unread, or it leaves a fact out where it knows there is none;
// no_claim=the order of the activity is the server's: the page takes the first of a kind.
test("under the balance stand the last payment and the last assessment, where they are known", async () => {
  const home = unit(1);
  open([home], {
    items: [
      payment("2025-02-05", 34700),
      charge("2025-02-01", 34700),
      payment("2025-01-05", 100),
      charge("2025-01-01", 200),
    ],
    next_cursor: "more",
  });
  const section = await sectionOf(home);
  await vi.waitFor(() =>
    expect(factsOf(section)).toEqual([
      ["Last payment", "$347.00 Feb 5, 2025"],
      ["Last assessment", "$347.00 Feb 1, 2025"],
    ]),
  );

  cleanup();
  queryClient.clear();
  open([home], { items: [charge("2025-02-01", 34700)], next_cursor: "more" });
  const unread = await sectionOf(home);
  await vi.waitFor(() =>
    expect(factsOf(unread)).toEqual([
      ["Last assessment", "$347.00 Feb 1, 2025"],
    ]),
  );

  cleanup();
  queryClient.clear();
  open([home], { items: [charge("2025-02-01", 34700)], next_cursor: null });
  const none = await sectionOf(home);
  await vi.waitFor(() =>
    expect(factsOf(none)).toEqual([
      ["Last payment", "None since Jun 1, 2024"],
      ["Last assessment", "$347.00 Feb 1, 2025"],
    ]),
  );
});

// protects=M2-3, "The owner's home page": where money is owed, and nowhere else, the page says that it takes no payment and leads to a question;
// fails_when=the line stands beside a credit or beside nothing owed, is missing where money is owed, or leads elsewhere;
// no_claim=how to pay is the company's to say.
test("only a home that owes says that the page takes no payments", async () => {
  const owes = unit(1, { balance_cents: 34700 });
  const credit = unit(2, { balance_cents: -34700 });
  const even = unit(3);
  open([owes, credit, even]);
  const line = "This page takes no payments. Ask Alder Management how to pay.";
  const section = await sectionOf(owes);
  expect(
    section.querySelector(".home-balance > p.home-note")?.textContent,
  ).toBe(line);
  expect(
    within(section)
      .getByRole("link", { name: "Ask Alder Management how to pay" })
      .getAttribute("href"),
  ).toBe("/portal/ask");
  for (const home of [credit, even]) {
    expect((await sectionOf(home)).textContent).not.toContain("no payments");
  }
});

// protects=M2-3 criterion 28: each of a home's three rows is named by its first line and described by its second, and leads where it says;
// fails_when=a row is named by both its lines, so that a reader of the screen hears a sentence for a name, has no description, or leads elsewhere;
// no_claim=how high a row is drawn is a browser file's to measure.
test("a home's three rows are links with a name and a line of their own", async () => {
  const home = unit(1);
  open([home]);
  const section = await sectionOf(home);
  const rows: [string, string, string][] = [
    ["Ask a question", "Your home, your account or the rules", "/portal/ask"],
    [
      "Ask to change the outside of your home",
      "A fence, a color, a roof, solar, planting",
      "/portal/changes",
    ],
    [
      "Where the assessments go",
      "Your association's budget, line by line",
      `/portal/associations/${home.association.id}/assessments`,
    ],
  ];
  for (const [name, description, to] of rows) {
    const link = within(section).getByRole("link", { name, description });
    expect(link.getAttribute("href"), name).toBe(to);
  }
});

// protects=M2-3 criterion 29: the card holds the three newest of its own home, of both kinds by day, each as text with its state and its page, but one that was sent again, none of another home, and is absent from a home with none;
// fails_when=a question of another home stands on it, a request that was sent again does, a fourth does, an older one stands before a newer, a request leads to the questions, a state has other words, a text becomes markup, or an empty card is drawn;
// no_claim=requests are stubbed; whose questions and requests these are is the server's to hold.
test("a home's card holds the three newest of what its owner asked", async () => {
  const first = unit(1);
  const second = unit(2);
  const third = unit(3);
  open([first, second, third], undefined, {
    [QUESTIONS]: () =>
      json(200, {
        items: [
          question("q3", 1, "2025-02-20", "<b>Newest</b>"),
          question("q2", 2, "2025-02-18", "Of the second", "closed"),
          question("q1", 1, "2025-01-02", "Too old to show", "answered"),
        ],
        next_cursor: null,
        suggested: [],
      }),
    [CHANGES]: () =>
      json(200, {
        items: [
          change("c2", 1, "2025-02-19", "A fence", "more_information"),
          {
            ...change("c0", 1, "2025-02-10", "Sent again", "denied"),
            sent_again_on: "2025-02-19",
          },
          change("c1", 1, "2025-02-01", "A roof", "approved"),
        ],
        next_cursor: null,
      }),
  });
  const card = await sectionOf(first);
  await vi.waitFor(() =>
    expect(recentOf(card)).toEqual([
      ["<b>Newest</b>", "/portal/ask", "Asked Feb 20, 2025", "With the staff"],
      [
        "A fence",
        "/portal/changes",
        "Requested Feb 19, 2025",
        "More information needed",
      ],
      ["A roof", "/portal/changes", "Requested Feb 1, 2025", "Approved"],
    ]),
  );
  expect(card.querySelector("b")).toBeNull();
  expect(recentOf(await sectionOf(second))).toEqual([
    ["Of the second", "/portal/ask", "Asked Feb 18, 2025", "Closed"],
  ]);
  expect((await sectionOf(third)).querySelector(".home-recent")).toBeNull();
});

// protects=M2-3 criteria 29 and 31: where one of the two lists cannot be read the card says so, what the other gave stands, and so do the balance and the activity; a 401 leads to the sign-in; and the page sends nothing but the readings it is given;
// fails_when=the failure is silent, takes the page or the other list with it, a 401 leaves the page as it was, or the page issues a command or asks for one thing more;
// no_claim=whether the browser asks again by itself is the query client's.
test("a list that cannot be read is said on the card, and the page stands", async () => {
  const home = unit(1, { balance_cents: 34700 });
  const { seen } = open(
    [home],
    { items: [charge("2025-02-01", 34700)], next_cursor: null },
    {
      [CHANGES]: () => json(500, { detail: "Server error" }),
      [QUESTIONS]: () =>
        json(200, {
          items: [question("q1", 1, "2025-02-20", "Still here")],
          next_cursor: null,
          suggested: [],
        }),
    },
  );
  const section = await sectionOf(home);
  expect(
    await within(section).findByText(
      "Some of these could not load. Reload the page to try again.",
    ),
  ).toBeTruthy();
  expect(recentOf(section)).toHaveLength(1);
  expect(await within(section).findByRole("table")).toBeTruthy();
  expect(section.querySelector(".portal-balance")?.textContent).toBe(
    "You owe $347.00 as of Feb 28, 2025.",
  );
  expect([...new Set(seen())].sort()).toEqual(
    [
      "GET /api/auth/csrf",
      "GET /api/portal/me",
      "GET /api/portal/units",
      `GET /api/portal/units/${idOf(1)}/activity?limit=12`,
      `${QUESTIONS}?limit=50`,
      `${CHANGES}?limit=50`,
    ].sort(),
  );

  // A 401 of either is heard also where the other failed for another reason.
  for (const [gone, other] of [
    [QUESTIONS, CHANGES],
    [CHANGES, QUESTIONS],
  ] as const) {
    cleanup();
    queryClient.clear();
    window.localStorage.setItem("portal.company", COMPANY);
    open([home], undefined, {
      [other]: () => json(500, { detail: "Server error" }),
      [gone]: () => json(401, { detail: "Unauthorized" }),
    });
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
      gone,
    ).toBeTruthy();
  }
});
