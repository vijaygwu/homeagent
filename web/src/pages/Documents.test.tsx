// test_documents_page_views, the card of every test in this file:
// protects=a person reads a document, jumps to a section and searches;
// fails_when=a view shows the wrong section, loses the address, or renders
// server text as HTML;
// no_claim=requests are stubbed.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Documents, snippetParts } from "./Documents";

type DocumentItem = components["schemas"]["DocumentItemOut"];
type DocumentData = components["schemas"]["DocumentOut"];
type DocumentSection = components["schemas"]["DocumentSectionOut"];
type Hit = components["schemas"]["DocumentHitOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const OTHER_ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a2";
const PAGE = `/associations/${ASSOCIATION_ID}/documents`;
const LIST = `GET /api/associations/${ASSOCIATION_ID}/documents`;
const SEARCH = `GET /api/associations/${ASSOCIATION_ID}/document-search`;
const NOT_FOUND = { detail: "not found" };
const HOSTILE = "<img src=x onerror=alert(1)>";

function id(number: number): string {
  return `01960000-0000-7000-8000-0000000000d${number}`;
}

function item(
  number: number,
  kind: DocumentItem["kind"],
  title: string,
  more: Partial<DocumentItem> = {},
): DocumentItem {
  return {
    id: id(number),
    kind,
    title,
    effective_date: "2020-01-01",
    amends_document_id: null,
    amended_by: [],
    section_count: 2,
    recorded_at: "2026-11-26T10:00:00.000000Z",
    ...more,
  };
}

const DECLARATION = item(1, "declaration", "Declaration of Abbott Townhomes", {
  amended_by: [id(6), id(7)],
});
const BYLAWS = item(2, "bylaws", "Bylaws of Abbott Townhomes");
const RULES = item(3, "rules", "Rules and Regulations of Abbott Townhomes", {
  effective_date: "2021-01-01",
});
const INSURANCE = item(
  4,
  "insurance_summary",
  "Summary of Insurance of Abbott Townhomes",
  { effective_date: "2026-03-01" },
);
const RESERVE = item(
  5,
  "reserve_study",
  "Reserve Study Summary of Abbott Townhomes",
  { effective_date: "2023-07-01" },
);
const FIRST_AMENDMENT = item(
  6,
  "amendment",
  "First Amendment to Declaration of Abbott Townhomes",
  { amends_document_id: id(1), effective_date: "2021-06-01", section_count: 1 },
);
const SECOND_AMENDMENT = item(
  7,
  "amendment",
  "Second Amendment to Declaration of Abbott Townhomes",
  { amends_document_id: id(1), effective_date: "2022-06-01", section_count: 1 },
);
const ITEMS = [
  DECLARATION,
  BYLAWS,
  RULES,
  INSURANCE,
  RESERVE,
  FIRST_AMENDMENT,
  SECOND_AMENDMENT,
];
const LISTED = {
  association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
  items: ITEMS,
};
const BY_SECOND = { document_id: id(7), title: SECOND_AMENDMENT.title };

function section(
  number: string,
  heading: string,
  body: string,
  replaced_by: DocumentSection["replaced_by"] = null,
): DocumentSection {
  return { number, heading, body, replaced_by };
}

function documentOf(
  listed: DocumentItem,
  sections: DocumentSection[],
): DocumentData {
  return { ...listed, association_id: ASSOCIATION_ID, sections };
}

const DOCUMENTS: Record<string, DocumentData> = {
  [id(1)]: documentOf(DECLARATION, [
    section(
      "1.1",
      "Definitions: Terms",
      "What the words mean.\nA second line.",
    ),
    section(
      "4.3",
      "Assessments: Late Fees",
      "The Association adds a late fee of $25.00.",
      BY_SECOND,
    ),
  ]),
  [id(2)]: documentOf(BYLAWS, [
    section("1.1", "Name and Offices: Name", "The name of the corporation."),
    section("2.3", "Meetings of Owners: Quorum", "A quorum of the owners."),
  ]),
  [id(6)]: documentOf(FIRST_AMENDMENT, [
    section(
      "4.3",
      "Assessments: Late Fees",
      "Section 4.3 is replaced: a late fee of $35.00.",
      BY_SECOND,
    ),
  ]),
  [id(7)]: documentOf(SECOND_AMENDMENT, [
    section(
      "4.3",
      "Assessments: Late Fees",
      "Section 4.3 is replaced: a late fee of $50.00.",
    ),
  ]),
};

function hit(
  listed: DocumentItem,
  number: string,
  heading: string,
  snippet: string,
  replaced = false,
): Hit {
  return {
    document_id: listed.id,
    title: listed.title,
    kind: listed.kind,
    number,
    heading,
    snippet,
    replaced,
  };
}

const HITS: Hit[] = [
  hit(
    SECOND_AMENDMENT,
    "4.3",
    "Assessments: Late Fees",
    "Section 4.3 is replaced: a [[late]] [[fee]] of $50.00.",
  ),
  hit(
    DECLARATION,
    "4.3",
    "Assessments: Late Fees",
    "The Association adds a [[late]] [[fee]] of $25.00.",
    true,
  ),
];

/** Answers for the list, every document and the search. */
function routes(
  more: Record<string, (request: Request) => Response | Promise<Response>> = {},
) {
  const answers: Record<
    string,
    (request: Request) => Response | Promise<Response>
  > = {
    [LIST]: () => json(200, LISTED),
    [SEARCH]: () => json(200, { items: HITS }),
    [`GET /api/associations/${ASSOCIATION_ID}/document-entry`]: () =>
      json(200, { open: true }),
  };
  for (const [documentId, body] of Object.entries(DOCUMENTS)) {
    answers[`GET /api/documents/${documentId}`] = () => json(200, body);
  }
  return { ...answers, ...more };
}

function Address() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="address">{`${pathname}${search}${hash}`}</output>;
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

function renderPage(path = PAGE) {
  // An admin is signed in, so the button that adds one stands beside it all.
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  return renderAt(
    path,
    <>
      <Routes>
        <Route
          path="/associations/:associationId/documents"
          element={<Documents />}
        />
        <Route
          path="/associations/:associationId/documents/:documentId"
          element={<Documents />}
        />
        <Route path="/associations" element={<p>The associations page</p>} />
      </Routes>
      <Address />
    </>,
  );
}

/** The left side: the list, or the hits of a search. */
function list(): HTMLElement {
  return screen.getByRole("navigation", { name: "Documents" });
}

/** The right side: the document that is shown. */
async function shown(title: string): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", { name: title, level: 3 });
  const article = heading.closest("article");
  expect(article).not.toBeNull();
  return article as HTMLElement;
}

/** The item at a place of a list that must hold one. */
function nth<T>(items: T[], place: number): T {
  const found = items[place];
  if (found === undefined) {
    throw new Error(`the list holds nothing at ${place}`);
  }
  return found;
}

function links(scope: HTMLElement): [string | null, string | null][] {
  return within(scope)
    .getAllByRole("link")
    .map((link) => [link.textContent, link.getAttribute("href")]);
}

/**
 * Leave a page as a reload does: take it off the screen and forget what it
 * had read. The cache outlives a page within one test.
 */
function leave(page: { unmount: () => void }) {
  page.unmount();
  queryClient.clear();
}

// jsdom has no scrollIntoView. The one given here records the element the
// page scrolled to.
const scrolledTo: Element[] = [];
beforeEach(() => {
  scrolledTo.length = 0;
  Element.prototype.scrollIntoView = function (this: Element) {
    scrolledTo.push(this);
  };
});
afterEach(() => {
  Reflect.deleteProperty(Element.prototype, "scrollIntoView");
});

// The page's heading, its one link, the loading text and, once the list is
// read, the association's name.
test("shows its heading, its link and the association's name once the list is read", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch(
    routes({
      [LIST]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    }),
  );
  renderPage();

  expect(
    screen.getByRole("heading", { name: "Documents", level: 1 }),
  ).toBeTruthy();
  // No line of links under the title: the side navigation has the
  // associations.
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByText("Loading documents…")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();

  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(200, LISTED));
  // Once the list is read the page shows it, and names the association in
  // no line of its own: the header above the tabs names it.
  expect(
    await screen.findByRole("navigation", { name: "Documents" }),
  ).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(screen.queryByRole("link", { name: "Associations" })).toBeNull();
  await shown(DECLARATION.title);
  expect(screen.queryByText("Loading documents…")).toBeNull();
});

// The list shows a heading for each kind that has a document, by the six
// labels, and the titles in the order of the list, with what amends what.
test("lists the documents under each kind's heading, with Amends and Amended by links", async () => {
  stubFetch(routes());
  renderPage();
  await shown(DECLARATION.title);

  expect(
    within(list())
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual([
    "Declaration",
    "Bylaws",
    "Rules and regulations",
    "Insurance summary",
    "Reserve study",
    "Amendments",
  ]);
  const path = (number: number) => `${PAGE}/${id(number)}`;
  expect(links(list())).toEqual([
    [DECLARATION.title, path(1)],
    // The declaration has been amended twice: each amendment is a link.
    [FIRST_AMENDMENT.title, path(6)],
    [SECOND_AMENDMENT.title, path(7)],
    [BYLAWS.title, path(2)],
    [RULES.title, path(3)],
    [INSURANCE.title, path(4)],
    [RESERVE.title, path(5)],
    // Each amendment says what it amends, as a link.
    [FIRST_AMENDMENT.title, path(6)],
    [DECLARATION.title, path(1)],
    [SECOND_AMENDMENT.title, path(7)],
    [DECLARATION.title, path(1)],
  ]);
  const amended = within(list()).getAllByText(/^Amended by/);
  expect(amended.map((line) => line.textContent)).toEqual([
    `Amended by ${FIRST_AMENDMENT.title}`,
    `Amended by ${SECOND_AMENDMENT.title}`,
  ]);
  const amends = within(list()).getAllByText(/^Amends/);
  expect(amends.map((line) => line.textContent)).toEqual([
    `Amends ${DECLARATION.title}`,
    `Amends ${DECLARATION.title}`,
  ]);
});

// Only a kind that has a document gets a heading.
test("a kind with no document has no heading", async () => {
  stubFetch(
    routes({
      [LIST]: () => json(200, { ...LISTED, items: [BYLAWS, SECOND_AMENDMENT] }),
    }),
  );
  renderPage();
  await shown(BYLAWS.title);
  expect(
    within(list())
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual(["Bylaws", "Amendments"]);
});

// A read that fails says so, with a button that reads again: the list, and
// then a document.
test("a failed read shows its text with a button that reads again", async () => {
  let listFails = true;
  let documentFails = true;
  const { seen } = stubFetch(
    routes({
      [LIST]: () =>
        listFails ? json(500, { detail: "Server error" }) : json(200, LISTED),
      [`GET /api/documents/${id(1)}`]: () =>
        documentFails
          ? json(500, { detail: "Server error" })
          : json(200, DOCUMENTS[id(1)]),
    }),
  );
  renderPage();

  let alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the documents.");
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  listFails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await screen.findByRole("navigation", { name: "Documents" }),
  ).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();

  // The list is there; the document on the right could not be read.
  alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the documents.");
  expect(within(list()).getByText(BYLAWS.title)).toBeTruthy();
  documentFails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await shown(DECLARATION.title);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/document-entry`,
    `GET /api/associations/${ASSOCIATION_ID}/documents`,
    `GET /api/associations/${ASSOCIATION_ID}/documents`,
    `GET /api/documents/${id(1)}`,
    `GET /api/documents/${id(1)}`,
  ]);
});

// With no document chosen the first of the list is shown, and the address
// stays as it is. The document shows its title, its kind by the label of
// its heading on the left, its date and its sections.
test("with no document chosen the first of the list is shown", async () => {
  const { seen } = stubFetch(routes());
  renderPage();

  const article = await shown(DECLARATION.title);
  expect(address()).toBe(PAGE);
  expect(article.querySelector(".document-meta")?.textContent).toBe(
    "Declaration · Jan 1, 2020",
  );
  expect(
    within(article)
      .getAllByRole("heading", { level: 4 })
      .map((heading) => heading.textContent),
  ).toEqual(["1.1 Definitions: Terms", "4.3 Assessments: Late Fees"]);
  // A body is in an element with the class the style sheet gives
  // `white-space: pre-wrap`, and holds the text with its line break.
  const bodies = [...article.querySelectorAll(".document-body")];
  expect(bodies.map((body) => body.textContent)).toEqual([
    "What the words mean.\nA second line.",
    "The Association adds a late fee of $25.00.",
  ]);
  // Each section has an anchor, `s-` and its number.
  expect(
    [...article.querySelectorAll("section")].map((element) => element.id),
  ).toEqual(["s-1.1", "s-4.3"]);
  // The link of the document that is shown is marked as the current one.
  expect(
    within(list())
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.textContent),
  ).toEqual([DECLARATION.title]);
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/document-entry`,
    `GET /api/associations/${ASSOCIATION_ID}/documents`,
    `GET /api/documents/${id(1)}`,
  ]);
  // No section is scrolled to: the address names none.
  expect(scrolledTo).toEqual([]);
});

// Choosing a document puts it in the address and shows its sections with
// their numbers and headings.
test("choosing a document shows its sections", async () => {
  stubFetch(routes());
  renderPage();
  await shown(DECLARATION.title);

  await userEvent.click(
    within(list()).getByRole("link", { name: BYLAWS.title }),
  );
  const article = await shown(BYLAWS.title);
  expect(address()).toBe(`${PAGE}/${id(2)}`);
  expect(article.querySelector(".document-meta")?.textContent).toBe(
    "Bylaws · Jan 1, 2020",
  );
  expect(
    within(article)
      .getAllByRole("heading", { level: 4 })
      .map((heading) => heading.textContent),
  ).toEqual(["1.1 Name and Offices: Name", "2.3 Meetings of Owners: Quorum"]);
  expect(
    screen.queryByText("What the words mean.", { exact: false }),
  ).toBeNull();
  // An amendment is shown under the label of its heading on the left.
  await userEvent.click(
    nth(
      within(list()).getAllByRole("link", { name: FIRST_AMENDMENT.title }),
      0,
    ),
  );
  const amendment = await shown(FIRST_AMENDMENT.title);
  expect(amendment.querySelector(".document-meta")?.textContent).toBe(
    "Amendments · Jun 1, 2021",
  );
});

// A section that an amendment replaces says so above its body, with a link
// to that section of the amendment: of the base document, and of an
// earlier amendment. So the old words are never read as the rule in force.
test("a replaced section shows Replaced by, with a link to the later amendment's section", async () => {
  stubFetch(routes());
  renderPage();
  const later = `${PAGE}/${id(7)}#s-4.3`;

  const declaration = await shown(DECLARATION.title);
  const replaced = declaration.querySelector("#s-4\\.3") as HTMLElement;
  const note = within(replaced).getByText(/^Replaced by/);
  expect(note.textContent).toBe(`Replaced by ${SECOND_AMENDMENT.title}`);
  expect(links(replaced)).toEqual([[SECOND_AMENDMENT.title, later]]);
  // The note stands above the body.
  expect(
    note.compareDocumentPosition(
      replaced.querySelector(".document-body") as Element,
    ) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  // A section that stands has no note.
  const standing = declaration.querySelector("#s-1\\.1") as HTMLElement;
  expect(within(standing).queryByText(/Replaced/)).toBeNull();

  // The earlier amendment's section is replaced by the later one as well.
  await userEvent.click(
    nth(
      within(list()).getAllByRole("link", { name: FIRST_AMENDMENT.title }),
      0,
    ),
  );
  const earlier = await shown(FIRST_AMENDMENT.title);
  expect(links(earlier)).toEqual([[SECOND_AMENDMENT.title, later]]);

  // Following the link shows the later amendment, at that section, whose
  // own section stands.
  await userEvent.click(
    within(earlier).getByRole("link", { name: SECOND_AMENDMENT.title }),
  );
  const last = await shown(SECOND_AMENDMENT.title);
  expect(address()).toBe(later);
  expect(within(last).queryByText(/Replaced/)).toBeNull();
  const target = last.querySelector("#s-4\\.3");
  expect(scrolledTo).toEqual([target]);
  expect(document.activeElement).toBe(target);
});

// An address that ends `#s-4.3` opens that section: the page scrolls to it
// and gives it the focus.
test("an address ending #s-4.3 scrolls to that section", async () => {
  stubFetch(routes());
  renderPage(`${PAGE}/${id(1)}#s-4.3`);

  const article = await shown(DECLARATION.title);
  const target = article.querySelector("#s-4\\.3");
  expect(target).not.toBeNull();
  await vi.waitFor(() => expect(scrolledTo).toEqual([target]));
  expect(document.activeElement).toBe(target);
  expect(target?.textContent).toContain("4.3 Assessments: Late Fees");
  expect(address()).toBe(`${PAGE}/${id(1)}#s-4.3`);
});

// A search puts `q` in the address and shows the hits in place of the
// list, with each marked word in a <mark>, and "Searching…" until they
// come. The chosen document stays on the right, and the list is still
// read.
test("a search shows the hits and marks the matched words, with the document still on the right", async () => {
  let answer: ((response: Response) => void) | undefined;
  const { seen } = stubFetch(
    routes({
      [SEARCH]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    }),
  );
  renderPage(`${PAGE}/${id(2)}`);
  await shown(BYLAWS.title);

  const box = screen.getByLabelText("Search the documents");
  await userEvent.type(box, "  late fee ");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
  expect(address()).toBe(`${PAGE}/${id(2)}?q=late+fee`);
  // While the search is on its way: no list, no hit, and the document.
  expect(within(list()).getByText("Searching…")).toBeTruthy();
  expect(within(list()).queryByRole("link")).toBeNull();
  await shown(BYLAWS.title);

  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(200, { items: HITS }));
  const results = await within(list()).findAllByRole("listitem");
  expect(screen.queryByText("Searching…")).toBeNull();
  expect(results.map((result) => result.textContent)).toEqual([
    `${SECOND_AMENDMENT.title} 4.3 Assessments: Late Fees` +
      "Section 4.3 is replaced: a late fee of $50.00.",
    // A hit in a replaced section says "Replaced" before its heading.
    `${DECLARATION.title} Replaced 4.3 Assessments: Late Fees` +
      "The Association adds a late fee of $25.00.",
  ]);
  expect(
    results.map((result) =>
      [...result.querySelectorAll("mark")].map((mark) => mark.textContent),
    ),
  ).toEqual([
    ["late", "fee"],
    ["late", "fee"],
  ]);
  // No marker is left in the text.
  expect(list().textContent).not.toContain("[[");
  expect(list().textContent).not.toContain("]]");
  // A hit is a link to its section, with no search in its address.
  expect(links(list())).toEqual([
    [
      `${SECOND_AMENDMENT.title} 4.3 Assessments: Late Fees`,
      `${PAGE}/${id(7)}#s-4.3`,
    ],
    [
      `${DECLARATION.title} Replaced 4.3 Assessments: Late Fees`,
      `${PAGE}/${id(1)}#s-4.3`,
    ],
  ]);
  // The headings of the kinds are gone with the list; the chosen document
  // is still on the right, and the box holds what was asked.
  expect(within(list()).queryByRole("heading")).toBeNull();
  await shown(BYLAWS.title);
  expect(
    (screen.getByLabelText("Search the documents") as HTMLInputElement).value,
  ).toBe("late fee");
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/document-entry`,
    `GET /api/associations/${ASSOCIATION_ID}/documents`,
    `GET /api/documents/${id(2)}`,
    `GET /api/associations/${ASSOCIATION_ID}/document-search?q=late%20fee`,
  ]);
});

// Nothing the server sends is ever set as HTML: a snippet, a title, a
// heading and a body that hold a tag are shown as text.
test("server text that holds a tag is shown as text and creates no element", async () => {
  const hostileDocument = documentOf(
    { ...DECLARATION, title: `Declaration ${HOSTILE}` },
    [section("1.1", `Heading ${HOSTILE}`, `Body ${HOSTILE}`)],
  );
  stubFetch(
    routes({
      [LIST]: () =>
        json(200, {
          association: { id: ASSOCIATION_ID, name: `Abbott ${HOSTILE}` },
          items: [{ ...DECLARATION, title: `Declaration ${HOSTILE}` }],
        }),
      [`GET /api/documents/${id(1)}`]: () => json(200, hostileDocument),
      [SEARCH]: () =>
        json(200, {
          items: [
            hit(
              { ...DECLARATION, title: `Declaration ${HOSTILE}` },
              "1.1",
              `Heading ${HOSTILE}`,
              `[[${HOSTILE}]] and ${HOSTILE} and [[an open marker`,
            ),
          ],
        }),
    }),
  );
  renderPage(`${PAGE}?q=img`);

  const article = await shown(`Declaration ${HOSTILE}`);
  // The page shows no name of the association: that a name with a tag in
  // it is shown as text is held where the name is shown, in the header's
  // test.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(article.querySelector(".document-body")?.textContent).toBe(
    `Body ${HOSTILE}`,
  );
  expect(within(article).getByRole("heading", { level: 4 }).textContent).toBe(
    `1.1 Heading ${HOSTILE}`,
  );
  const result = nth(await within(list()).findAllByRole("listitem"), 0);
  expect(result.querySelector(".hit-snippet")?.textContent).toBe(
    `${HOSTILE} and ${HOSTILE} and [[an open marker`,
  );
  expect(
    [...result.querySelectorAll("mark")].map((mark) => mark.textContent),
  ).toEqual([HOSTILE]);
  expect(result.textContent).toContain(`Declaration ${HOSTILE}`);
  expect(result.textContent).toContain(`Heading ${HOSTILE}`);
  expect(document.querySelector("img")).toBeNull();
  expect(document.body.innerHTML).toContain("&lt;img src=x");
});

// Following a hit leaves the search: `q` is no longer in the address and
// the list is back. So does submitting the box empty, or with spaces only,
// which sends no search.
test("following a hit, or submitting the box empty, takes q out of the address and shows the list again", async () => {
  const { seen } = stubFetch(routes());
  renderPage(`${PAGE}?q=late+fee`);

  await shown(DECLARATION.title);
  const results = await within(list()).findAllByRole("listitem");
  expect(results).toHaveLength(2);
  await userEvent.click(within(nth(results, 1)).getByRole("link"));
  const article = await shown(DECLARATION.title);
  expect(address()).toBe(`${PAGE}/${id(1)}#s-4.3`);
  expect(scrolledTo).toEqual([article.querySelector("#s-4\\.3")]);
  // The list is back, and the box is empty again.
  expect(
    within(list()).getByRole("heading", { name: "Bylaws", level: 3 }),
  ).toBeTruthy();
  let box = screen.getByLabelText("Search the documents") as HTMLInputElement;
  expect(box.value).toBe("");

  // A search again, then the box submitted with spaces only.
  await userEvent.type(box, "quorum{Enter}");
  expect(address()).toBe(`${PAGE}/${id(1)}?q=quorum#s-4.3`);
  await within(list()).findAllByRole("listitem");
  box = screen.getByLabelText("Search the documents") as HTMLInputElement;
  expect(box.value).toBe("quorum");
  const before = seen().length;
  await userEvent.clear(box);
  await userEvent.type(box, "   {Enter}");
  expect(address()).toBe(`${PAGE}/${id(1)}#s-4.3`);
  expect(
    within(list()).getByRole("heading", { name: "Bylaws", level: 3 }),
  ).toBeTruthy();
  // And submitted empty, with nothing asked for: nothing changes.
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
  expect(address()).toBe(`${PAGE}/${id(1)}#s-4.3`);
  // No search was sent for either.
  expect(seen().slice(before)).toEqual([]);
  expect(
    seen().filter((request) => request.includes("document-search")),
  ).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/document-search?q=late%20fee`,
    `GET /api/associations/${ASSOCIATION_ID}/document-search?q=quorum`,
  ]);
});

// A search that fails says so, with a button that searches again.
test("a failed search shows its text with a button that searches again", async () => {
  let fails = true;
  const { seen } = stubFetch(
    routes({
      [SEARCH]: () =>
        fails
          ? json(500, { detail: "Server error" })
          : json(200, { items: HITS }),
    }),
  );
  renderPage(`${PAGE}?q=late`);

  await shown(DECLARATION.title);
  const alert = await within(list()).findByRole("alert");
  expect(alert.textContent).toContain("Could not search the documents.");
  // The document is still shown beside it.
  await shown(DECLARATION.title);
  fails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await within(list()).findAllByRole("listitem")).toHaveLength(2);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(
    seen().filter((request) => request.includes("document-search")),
  ).toHaveLength(2);
});

// The three messages: an association with no document, a search with no
// hit, and an association or a document that is not there. A document of
// another association than the address names is not there either.
test("shows No documents yet, Nothing found and No such association or document in their cases", async () => {
  // An association with no document: the message, and no request for one.
  let stub = stubFetch(
    routes({ [LIST]: () => json(200, { ...LISTED, items: [] }) }),
  );
  let page = renderPage();
  expect(await screen.findByText("No documents yet.")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(stub.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/document-entry`,
    `GET /api/associations/${ASSOCIATION_ID}/documents`,
  ]);
  leave(page);

  // A search with no hit.
  stubFetch(routes({ [SEARCH]: () => json(200, { items: [] }) }));
  page = renderPage(`${PAGE}?q=zeppelin`);
  expect(await screen.findByText("Nothing found.")).toBeTruthy();
  expect(screen.queryByText("No documents yet.")).toBeNull();
  leave(page);

  // An association that is not there.
  stub = stubFetch(routes({ [LIST]: () => json(404, NOT_FOUND) }));
  page = renderPage();
  expect(
    await screen.findByText("No such association or document."),
  ).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByLabelText("Search the documents")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  leave(page);

  // A document that is not there: the list is shown, and the message
  // stands in the document's place.
  stubFetch(
    routes({ [`GET /api/documents/${id(9)}`]: () => json(404, NOT_FOUND) }),
  );
  page = renderPage(`${PAGE}/${id(9)}`);
  expect(
    await screen.findByText("No such association or document."),
  ).toBeTruthy();
  expect(within(list()).getByText(BYLAWS.title)).toBeTruthy();
  expect(screen.queryByRole("article")).toBeNull();
  leave(page);

  // A document of another association than the address names.
  stubFetch(
    routes({
      [`GET /api/documents/${id(8)}`]: () =>
        json(200, {
          ...DOCUMENTS[id(2)],
          id: id(8),
          association_id: OTHER_ASSOCIATION_ID,
        }),
    }),
  );
  renderPage(`${PAGE}/${id(8)}`);
  expect(
    await screen.findByText("No such association or document."),
  ).toBeTruthy();
  expect(screen.queryByRole("article")).toBeNull();
  expect(screen.queryByText("The name of the corporation.")).toBeNull();
});

// The search box takes 200 characters and not a 201st.
test("the search box takes 200 characters and no more", async () => {
  stubFetch(routes());
  renderPage();
  await shown(DECLARATION.title);

  const box = screen.getByLabelText("Search the documents") as HTMLInputElement;
  expect(box.maxLength).toBe(200);
  await userEvent.click(box);
  await userEvent.paste("x".repeat(199));
  await userEvent.type(box, "yz");
  expect(box.value).toBe(`${"x".repeat(199)}y`);
  expect(box.value).toHaveLength(200);
});

// `q`, the document and the section are kept in the address, so a reload,
// which is the page rendered anew at the same address, shows the same.
test("q, the document and the section are kept in the address and survive a reload", async () => {
  stubFetch(routes());
  const where = `${PAGE}/${id(7)}?q=late+fee#s-4.3`;
  for (let reload = 0; reload < 2; reload += 1) {
    scrolledTo.length = 0;
    const page = renderPage(where);
    const article = await shown(SECOND_AMENDMENT.title);
    expect(await within(list()).findAllByRole("listitem")).toHaveLength(2);
    expect(
      (screen.getByLabelText("Search the documents") as HTMLInputElement).value,
    ).toBe("late fee");
    const target = article.querySelector("#s-4\\.3");
    await vi.waitFor(() => expect(scrolledTo).toEqual([target]));
    expect(address()).toBe(where);
    leave(page);
  }
});

// The app routes both addresses of the page to it.
test("the app shows the page at both of its routes", async () => {
  stubFetch({
    ...routes(),
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [`GET /api/associations/${ASSOCIATION_ID}/document-entry`]: () =>
      json(200, { open: true }),
  });
  let page = renderAt(PAGE, <App />);
  expect(
    await screen.findByRole("heading", { name: "Documents", level: 1 }),
  ).toBeTruthy();
  await shown(DECLARATION.title);
  leave(page);

  page = renderAt(`${PAGE}/${id(2)}`, <App />);
  await shown(BYLAWS.title);
});

// protects=U1-14: the documents and a document at its own address have no line of links under their title and no line with the association's name: the side navigation, the tabs and the header above the tabs have them;
// fails_when=the list or a document at its own address shows `p.page-links`, a link named Associations, or `h2.association-name`;
// no_claim=requests are stubbed; the page is drawn alone, without the shell that draws the header.
test("the documents and a document have no line of links and no line with the name", async () => {
  stubFetch(routes());
  for (const [path, title] of [
    [PAGE, DECLARATION.title],
    [`${PAGE}/${id(2)}`, BYLAWS.title],
  ] as const) {
    const page = renderPage(path);
    await shown(title);
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading.textContent, path).toBe("Documents");
    expect(document.querySelector("p.page-links"), path).toBeNull();
    expect(document.querySelector("h2.association-name"), path).toBeNull();
    expect(screen.queryByRole("heading", { level: 2 }), path).toBeNull();
    expect(
      screen.queryByRole("link", { name: "Associations" }),
      path,
    ).toBeNull();
    // The search stands right under the title.
    expect(
      heading.nextElementSibling?.contains(
        screen.getByLabelText("Search the documents"),
      ),
      path,
    ).toBe(true);
    leave(page);
  }
});

// A snippet is split on the markers in the page.
test("a snippet is split on its markers", () => {
  const texts = (snippet: string) =>
    snippetParts(snippet).map((part) => [part.text, part.marked]);
  expect(texts("a [[late]] [[fee]] of $25.00")).toEqual([
    ["a ", false],
    ["late", true],
    [" ", false],
    ["fee", true],
    [" of $25.00", false],
  ]);
  expect(texts("no marker at all")).toEqual([["no marker at all", false]]);
  expect(texts("[[whole]]")).toEqual([["whole", true]]);
  expect(texts("")).toEqual([]);
  // A marker with no partner, and a closing one alone, are text.
  expect(texts("an [[open marker")).toEqual([["an [[open marker", false]]);
  expect(texts("a closing]] one")).toEqual([["a closing]] one", false]]);
  expect(texts("[[a]] then [[open")).toEqual([
    ["a", true],
    [" then [[open", false],
  ]);
  // Every part has a place of its own in the snippet, which is its key.
  const places = snippetParts("[[a]][[a]] a [[a]]").map((part) => part.at);
  expect(new Set(places).size).toBe(places.length);
});

/**
 * Wait until the page has been drawn with the answer of the document
 * `id(number)`. The page shows nothing of a document before its list has
 * arrived, so the answer is looked for where the page keeps it. Its
 * listeners are told by a timer of zero that was set when the answer was
 * stored, and React draws in that timer's own turn: one more timer of zero,
 * set here after the answer is seen, runs after both.
 */
async function drawnWithDocument(number: number) {
  await vi.waitFor(() =>
    expect(queryClient.getQueryData(["document", id(number)])).toBeDefined(),
  );
  await new Promise((resolve) => setTimeout(resolve, 0));
}

// protects=C2-1: an address that ends in a section's anchor scrolls to that section once and gives it the focus where the document's answer comes before the list's;
// fails_when=the scroll is tried only when the document arrives, while no section is in the page, and never again once the list has arrived;
// no_claim=requests are stubbed and jsdom lays nothing out: that the section is then in view is the browser file's (C2-2).
test("with the document answered before the list, an address ending #s-4.3 scrolls to that section once", async () => {
  let answerList: ((response: Response) => void) | undefined;
  stubFetch(
    routes({
      [LIST]: () =>
        new Promise<Response>((resolve) => {
          answerList = resolve;
        }),
    }),
  );
  renderPage(`${PAGE}/${id(1)}#s-4.3`);

  // The document is there and the list is not: no section is in the page,
  // and nothing was scrolled.
  await drawnWithDocument(1);
  expect(answerList).toBeDefined();
  expect(screen.getByText("Loading documents…")).toBeTruthy();
  expect(document.querySelector("#s-4\\.3")).toBeNull();
  expect(scrolledTo).toEqual([]);

  answerList?.(json(200, LISTED));
  const article = await shown(DECLARATION.title);
  const target = article.querySelector("#s-4\\.3");
  expect(target).not.toBeNull();
  await vi.waitFor(() => expect(scrolledTo).toEqual([target]));
  expect(document.activeElement).toBe(target);
  expect(address()).toBe(`${PAGE}/${id(1)}#s-4.3`);
});

// protects=C2-3: a list that is read again after the document and the list both arrived, and is answered with one document more, scrolls nothing more: the section was scrolled to once;
// fails_when=the scroll hangs on the list's answer itself, so that every new answer of the list scrolls the page back to the section a person has read on from;
// no_claim=requests are stubbed; the list is read again by the test, through the page's own cache, as a browser that comes back on line reads it again.
test("a list read again with one document more scrolls nothing more", async () => {
  let reads = 0;
  stubFetch(
    routes({
      [LIST]: () => {
        reads += 1;
        // The first answer holds no second amendment; the second holds it.
        return json(
          200,
          reads === 1 ? { ...LISTED, items: ITEMS.slice(0, 6) } : LISTED,
        );
      },
    }),
  );
  renderPage(`${PAGE}/${id(1)}#s-4.3`);

  const article = await shown(DECLARATION.title);
  const target = article.querySelector("#s-4\\.3");
  expect(target).not.toBeNull();
  await vi.waitFor(() => expect(scrolledTo).toEqual([target]));
  expect(
    within(list()).queryByRole("link", { name: SECOND_AMENDMENT.title }),
  ).toBeNull();

  await queryClient.refetchQueries({ queryKey: ["documents", ASSOCIATION_ID] });
  // The second answer is drawn: the amendment is in the list, as a row of
  // its own and under the declaration.
  expect(
    await within(list()).findAllByRole("link", {
      name: SECOND_AMENDMENT.title,
    }),
  ).toHaveLength(2);
  expect(reads).toBe(2);
  // One more turn of the timers, so that an effect of that drawing has run.
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(scrolledTo).toEqual([target]);
});

// protects=R1: a list that failed, and is read on Try again after the document arrived, scrolls to the section once when it arrives;
// fails_when=the scroll is tried only when the document arrives, so that a list that comes later, by a second reading, leaves the page at its top;
// no_claim=requests are stubbed and jsdom lays nothing out.
test("a list that failed and is read again after the document arrived scrolls to the section once", async () => {
  let listFails = true;
  stubFetch(
    routes({
      [LIST]: () =>
        listFails ? json(500, { detail: "Server error" }) : json(200, LISTED),
    }),
  );
  renderPage(`${PAGE}/${id(1)}#s-4.3`);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the documents.");
  await drawnWithDocument(1);
  expect(document.querySelector("#s-4\\.3")).toBeNull();
  expect(scrolledTo).toEqual([]);

  listFails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  const article = await shown(DECLARATION.title);
  const target = article.querySelector("#s-4\\.3");
  expect(target).not.toBeNull();
  await vi.waitFor(() => expect(scrolledTo).toEqual([target]));
  expect(document.activeElement).toBe(target);
});
