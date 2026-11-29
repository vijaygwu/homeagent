// The header of an association, drawn alone with stubbed answers
// (docs/specs/u1-the-association-in-view.md, U1-7): what it holds for each
// answer of its one reading, in order, and that it asks again when it is
// told to. Where it stands in the shell is held by Shell.test.tsx.
import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import listSource from "../pages/Associations.tsx?raw";
import { json, renderAt, stubFetch } from "../test/helpers";
import { AssociationHeader, associationHeaderKey } from "./AssociationHeader";
import headerSource from "./AssociationHeader.tsx?raw";
import marksSource from "./marks.tsx?raw";

type AssociationInView = components["schemas"]["AssociationInViewOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const ROUTE = `GET /api/work/associations/${ASSOCIATION_ID}`;

/** An association with both months, but for what a test gives it. */
function association(
  given: Partial<AssociationInView> = {},
): AssociationInView {
  return {
    id: ASSOCIATION_ID,
    name: "Abbott Townhomes",
    kind: "townhome",
    unit_count: 84,
    closed_through: "2025-02",
    open_from: "2025-03",
    ...given,
  };
}

function draw(segment = "bank") {
  return renderAt(
    `/associations/${ASSOCIATION_ID}/${segment}`,
    <AssociationHeader associationId={ASSOCIATION_ID} segment={segment} />,
  );
}

function header(): HTMLElement {
  return screen.getByRole("region", { name: "Association in view" });
}

/** The parts of the header in order: each one's element, its classes and
 * its whole text. */
function parts(): string[][] {
  return Array.from(header().children).map((part) => [
    part.tagName,
    part.className,
    part.textContent ?? "",
  ]);
}

const LINK = ["A", "", "Change association"];
const NAME = ["H2", "", "Abbott Townhomes"];
const KIND = ["SPAN", "pill grey kind", "townhome"];

/** No element of the header has "Closed" or "Open" as its whole text: the
 * browser tests that find a month's state by that exact text must not
 * meet the header. */
function expectNoBareState() {
  const texts = [header(), ...header().querySelectorAll("*")].map(
    (element) => element.textContent ?? "",
  );
  expect(texts.filter((text) => /^\s*(closed|open)\s*$/i.test(text))).toEqual(
    [],
  );
  expect(within(header()).queryByText("Closed")).toBeNull();
  expect(within(header()).queryByText("Open")).toBeNull();
}

// protects=U1-7: the header says which association a person is in: a region a person can go to, with the name as a heading, the kind, the units, the two months of the books in words and the way to another association, in that order;
// fails_when=the header is no region of that name, a part is missing, out of order or worded otherwise, the name is no heading of level 2, the kind is not the quiet pill with the server's text, a month is written as it is stored, a phrase of the books holds an element or is not the whole text of its own, or an element of the header has "Closed" or "Open" as its whole text;
// no_claim=the header is drawn alone, with a stubbed answer; how it looks is judged from the photographs.
test("the header holds the name, the kind, the units, the books and the link, in order", async () => {
  const { seen } = stubFetch({ [ROUTE]: () => json(200, association()) });
  draw();

  const name = await screen.findByRole("heading", {
    level: 2,
    name: "Abbott Townhomes",
  });
  expect(header().tagName).toBe("SECTION");
  expect(header().className).toBe("association-header");
  expect(header().getAttribute("aria-label")).toBe("Association in view");
  // The name of the region is not drawn: it is no part of the text.
  expect(header().textContent).not.toContain("Association in view");
  expect(header().contains(name)).toBe(true);
  expect(parts()).toEqual([
    NAME,
    KIND,
    ["SPAN", "header-fact", "84 units"],
    ["SPAN", "header-fact", "Closed through February 2025"],
    ["SPAN", "header-fact", "Open from March 2025"],
    LINK,
  ]);
  // The kind: the grey pill the list has, with the server's text.
  const kind = header().querySelector("span.pill.grey.kind");
  expect(kind?.textContent).toBe("townhome");
  // Each phrase of the books is the whole text of an element that holds no
  // element.
  for (const phrase of [
    "Closed through February 2025",
    "Open from March 2025",
  ]) {
    const found = within(header()).getByText(phrase, { exact: true });
    expect(found.children).toHaveLength(0);
    expect(found.textContent).toBe(phrase);
  }
  expectNoBareState();
  // One heading, one link, and no button: nothing to try again.
  expect(within(header()).getAllByRole("heading")).toHaveLength(1);
  expect(within(header()).getAllByRole("link")).toHaveLength(1);
  expect(within(header()).queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([`GET /api/work/associations/${ASSOCIATION_ID}`]);
});

// protects=U1-7: where a month is missing the header says so with a quiet pill in that month's place, and with one pill where the association has no books; one unit is written in the singular;
// fails_when=a missing month is left out, written as text or as a coloured pill, both pills stand where there are no books, the units are worded otherwise, or an element of the header has "Closed" or "Open" as its whole text;
// no_claim=stubbed answers; a month the server would not send, such as an open month before a closed one, is not tried.
test.each([
  [
    "no closed month",
    association({ closed_through: null, open_from: "2025-01" }),
    [
      ["SPAN", "header-fact", "84 units"],
      ["SPAN", "pill grey", "No month closed"],
      ["SPAN", "header-fact", "Open from January 2025"],
    ],
  ],
  [
    "no open month",
    association({ closed_through: "2026-12", open_from: null }),
    [
      ["SPAN", "header-fact", "84 units"],
      ["SPAN", "header-fact", "Closed through December 2026"],
      ["SPAN", "pill grey", "No month open"],
    ],
  ],
  [
    "no books",
    association({ closed_through: null, open_from: null }),
    [
      ["SPAN", "header-fact", "84 units"],
      ["SPAN", "pill grey", "No books yet"],
    ],
  ],
  [
    "one unit",
    association({ unit_count: 1 }),
    [
      ["SPAN", "header-fact", "1 unit"],
      ["SPAN", "header-fact", "Closed through February 2025"],
      ["SPAN", "header-fact", "Open from March 2025"],
    ],
  ],
  [
    "no unit",
    association({ unit_count: 0, closed_through: null, open_from: null }),
    [
      ["SPAN", "header-fact", "0 units"],
      ["SPAN", "pill grey", "No books yet"],
    ],
  ],
])("the header of an association with %s", async (_name, answer, facts) => {
  stubFetch({ [ROUTE]: () => json(200, answer) });
  draw();
  await screen.findByRole("heading", { level: 2, name: "Abbott Townhomes" });
  expect(parts()).toEqual([NAME, KIND, ...facts, LINK]);
  expectNoBareState();
  // A pill holds its state and nothing else.
  for (const pill of header().querySelectorAll(".pill")) {
    expect(pill.children).toHaveLength(0);
  }
});

// protects=U1-7 and look rule 5 of the header: a name the server sends is shown as text, whatever characters it holds;
// fails_when=markup in an association's name is set as HTML and makes an element;
// no_claim=one name with a tag in it.
test("a name that holds markup is shown as those characters", async () => {
  const name = "Abbott <b>Townhomes</b> & <img src=x>";
  stubFetch({ [ROUTE]: () => json(200, association({ name })) });
  draw();
  const heading = await screen.findByRole("heading", { level: 2 });
  expect(heading.textContent).toBe(name);
  expect(heading.children).toHaveLength(0);
  expect(header().querySelector("b, img")).toBeNull();
});

// protects=U1-7: while the reading is on its way the header says so and still offers the way to another association, so that the tabs and the page need not wait for it;
// fails_when=the header is empty or absent while it waits, shows a name before the answer, or has no link;
// no_claim=the answer is held back by the test.
test("the header says that it is loading until the answer comes", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  draw("owners");

  const waiting = [["P", "header-status", "Loading the association…"], LINK];
  expect(parts()).toEqual(waiting);
  expect(screen.queryByRole("heading")).toBeNull();
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(parts()).toEqual(waiting);
  expect(
    within(header())
      .getByRole("link", { name: "Change association" })
      .getAttribute("href"),
  ).toBe("/associations?tab=owners");
  expectNoBareState();

  answer?.(json(200, association()));
  expect(
    await screen.findByRole("heading", { level: 2, name: "Abbott Townhomes" }),
  ).toBeTruthy();
  expect(screen.queryByText("Loading the association…")).toBeNull();
});

// protects=U1-7: a reading that failed is said quietly, with a button that asks again and the way to another association; it is no alert, since the tabs and the page work without the header;
// fails_when=a failure is shown as an alert, as an empty header or as no association, there is no "Try again", pressing it does not ask again, or the link is gone;
// no_claim=two failures, an answer of 500 and a request that never reached the server.
test.each([
  ["the reading answers 500", () => json(500, { detail: "Server error" })],
  ["the request fails", () => Promise.reject(new TypeError("Failed to fetch"))],
])(
  "the header says it could not load when %s, and asks again",
  async (_name, failure) => {
    let fails = true;
    const { seen } = stubFetch({
      [ROUTE]: () => (fails ? failure() : json(200, association())),
    });
    draw("statements");

    expect(
      await screen.findByText(/Could not load the association\./),
    ).toBeTruthy();
    expect(parts()).toEqual([
      ["P", "header-status", "Could not load the association. Try again"],
      ["A", "", "Change association"],
    ]);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(header().querySelector("[role]")).toBeNull();
    expect(screen.queryByRole("heading")).toBeNull();
    expect(screen.queryByText("No such association.")).toBeNull();
    expect(
      within(header())
        .getByRole("link", { name: "Change association" })
        .getAttribute("href"),
    ).toBe("/associations?tab=statements");
    expectNoBareState();
    expect(seen()).toHaveLength(1);

    fails = false;
    await userEvent.click(
      within(header()).getByRole("button", { name: "Try again" }),
    );
    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: "Abbott Townhomes",
      }),
    ).toBeTruthy();
    expect(screen.queryByText(/Could not load the association\./)).toBeNull();
    expect(seen()).toHaveLength(2);
  },
);

// protects=U1-7: an address that names no association of the company is said as that, and not as a failure;
// fails_when=an answer of 404 or of 422 is shown as a failure with "Try again", as loading, or without the link;
// no_claim=the two answers the reading gives for such an id.
test.each([
  [404, { detail: "not found" }],
  [
    422,
    { detail: [{ type: "uuid_parsing", loc: ["path", "association_id"] }] },
  ],
])(
  "the header says there is no such association for an answer of %s",
  async (status, body) => {
    const { seen } = stubFetch({ [ROUTE]: () => json(status, body) });
    draw("documents");

    expect(await screen.findByText("No such association.")).toBeTruthy();
    expect(parts()).toEqual([
      ["P", "header-status", "No such association."],
      ["A", "", "Change association"],
    ]);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(within(header()).queryByRole("button")).toBeNull();
    expect(screen.queryByRole("heading")).toBeNull();
    expect(
      within(header())
        .getByRole("link", { name: "Change association" })
        .getAttribute("href"),
    ).toBe("/associations?tab=documents");
    expect(seen()).toHaveLength(1);
  },
);

// protects=the header says what its latest reading said: when a later reading fails, after one that answered, the failure is said, with "Try again", and the earlier answer is not left standing as if it were the association's state now;
// fails_when=after a reading that failed the header still shows the name and the months of an earlier answer, with nothing that says the reading failed, or "Try again" does not bring the answer back;
// no_claim=the later reading is asked by invalidating the key, as a page would after its command; entering the association again asks in the same way, with the earlier answer still kept.
test("a later reading that fails is said, and the earlier answer is not kept", async () => {
  let fails = false;
  const { seen } = stubFetch({
    [ROUTE]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, association()),
  });
  draw();
  expect(
    await screen.findByRole("heading", { level: 2, name: "Abbott Townhomes" }),
  ).toBeTruthy();

  fails = true;
  await act(() =>
    queryClient.invalidateQueries({
      queryKey: associationHeaderKey(ASSOCIATION_ID),
    }),
  );
  expect(
    await screen.findByText(/Could not load the association\./),
  ).toBeTruthy();
  expect(parts()).toEqual([
    ["P", "header-status", "Could not load the association. Try again"],
    LINK,
  ]);
  expect(screen.queryByRole("heading")).toBeNull();
  expect(screen.queryByText("Closed through February 2025")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toHaveLength(2);

  fails = false;
  await userEvent.click(
    within(header()).getByRole("button", { name: "Try again" }),
  );
  expect(
    await screen.findByRole("heading", { level: 2, name: "Abbott Townhomes" }),
  ).toBeTruthy();
  expect(screen.queryByText(/Could not load the association\./)).toBeNull();
  expect(seen()).toHaveLength(3);
});

// protects=the header's query has a key a page can name: a page that closes or opens a month invalidates it after its command, and the header then asks again and shows the new month;
// fails_when=the exported key is not the key the header asks under, so that invalidating it asks nothing, or the header keeps the old month after the new answer;
// no_claim=no page on this branch closes or opens a month: the key is invalidated by the test itself.
test("invalidating the header's key asks again", async () => {
  let closed = "2025-02";
  const { seen } = stubFetch({
    [ROUTE]: () =>
      json(
        200,
        association({
          closed_through: closed,
          open_from: closed === "2025-02" ? "2025-03" : "2025-04",
        }),
      ),
  });
  draw();
  expect(await screen.findByText("Closed through February 2025")).toBeTruthy();
  expect(seen()).toHaveLength(1);
  expect(associationHeaderKey(ASSOCIATION_ID)).toEqual([
    "association-header",
    ASSOCIATION_ID,
  ]);

  closed = "2025-03";
  await act(() =>
    queryClient.invalidateQueries({
      queryKey: associationHeaderKey(ASSOCIATION_ID),
    }),
  );
  expect(await screen.findByText("Closed through March 2025")).toBeTruthy();
  expect(screen.getByText("Open from April 2025")).toBeTruthy();
  expect(screen.queryByText("Closed through February 2025")).toBeNull();
  expect(seen()).toHaveLength(2);
  // Another association's key asks nothing of this one.
  await act(() =>
    queryClient.invalidateQueries({
      queryKey: associationHeaderKey("01960000-0000-7000-8000-0000000000a2"),
    }),
  );
  expect(seen()).toHaveLength(2);
});

// protects=the look rules and rule 5 of the spec, for the header and the list: neither writes a colour or a style of its own, names another origin, or sets what the server sends as HTML, and the arrow of a sorted column is drawn in the code with no text in it;
// fails_when=a source holds an inline style, a colour, an address of another host, an element that loads something, or sets HTML;
// no_claim=the sources are read as text; the style sheet's own rules are held by its tests, and that a name with markup is shown as text by the tests of the header and of the list.
test.each([
  ["AssociationHeader.tsx", headerSource],
  ["Associations.tsx", listSource],
  ["marks.tsx", marksSource],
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
    expect(
      source.match(/<img\b|<link\b|<script\b|<iframe\b|@import|url\(/g),
    ).toBeNull();
  },
);
