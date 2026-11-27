import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { Association } from "../api/client";
import { json, renderAt, stubFetch, stubLocation } from "../test/helpers";
import { Associations } from "./Associations";

const ABBOTT: Association = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Abbott Townhomes",
  kind: "townhome",
  state: "TX",
  unit_count: 84,
};
const BAKER: Association = {
  id: "01960000-0000-7000-8000-0000000000a2",
  name: "Baker Condominiums",
  kind: "condo",
  state: "FL",
  unit_count: 212,
};

function rowTexts(): string[][] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

// While the first page is on its way, the page says so.
test("shows a loading state until the first page arrives", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    "GET /api/associations": () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderAt("/associations", <Associations />);

  expect(screen.getByText("Loading associations…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();

  // The request is sent a tick after render; answer it once it is waiting.
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(screen.getByText("Loading associations…")).toBeTruthy();
  answer?.(json(200, { items: [ABBOTT], next_cursor: null }));
  expect(await screen.findByText("Abbott Townhomes")).toBeTruthy();
  expect(screen.queryByText("Loading associations…")).toBeNull();
});

// A company with no associations gets a message, not an empty table.
test("shows the empty state when there are no associations", async () => {
  stubFetch({
    "GET /api/associations": () => json(200, { items: [], next_cursor: null }),
  });
  renderAt("/associations", <Associations />);

  expect(await screen.findByText("No associations yet")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

// A server error is shown as an error, never as an empty list.
test("shows the error state when the request fails", async () => {
  stubFetch({
    "GET /api/associations": () => json(500, { detail: "Server error" }),
  });
  renderAt("/associations", <Associations />);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load associations.");
  expect(screen.queryByText("No associations yet")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// Rows show name, kind, state, units and the links to the trial balance, the
// bills and the bank; Load more appends the next page.
// Since M3 piece 1 each row ends with the link to the association's owners.
// Since M2 piece 1 a "Records" cell follows it, with the link to the
// association's documents.
test("renders the loaded rows and appends the next page on Load more", async () => {
  const { seen } = stubFetch({
    "GET /api/associations": (request) =>
      new URL(request.url).searchParams.get("cursor") === "cursor-after-abbott"
        ? json(200, { items: [BAKER], next_cursor: null })
        : json(200, { items: [ABBOTT], next_cursor: "cursor-after-abbott" }),
  });
  renderAt("/associations", <Associations />);

  expect(await screen.findByText("Abbott Townhomes")).toBeTruthy();
  expect(rowTexts()).toEqual([
    [
      "Abbott Townhomes",
      "townhome",
      "TX",
      "84",
      "Trial balance · Bills · Bank · Statements · Packets",
      "Owners",
      "Documents",
    ],
  ]);

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));

  expect(await screen.findByText("Baker Condominiums")).toBeTruthy();
  expect(rowTexts()).toEqual([
    [
      "Abbott Townhomes",
      "townhome",
      "TX",
      "84",
      "Trial balance · Bills · Bank · Statements · Packets",
      "Owners",
      "Documents",
    ],
    [
      "Baker Condominiums",
      "condo",
      "FL",
      "212",
      "Trial balance · Bills · Bank · Statements · Packets",
      "Owners",
      "Documents",
    ],
  ]);
  // The last page has no cursor, so there is nothing more to load.
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    "GET /api/associations?limit=50",
    "GET /api/associations?limit=50&cursor=cursor-after-abbott",
  ]);
});

// A session that ended while the page was open sends the browser to /signin.
test("a 401 from GET /associations redirects to /signin", async () => {
  const assign = stubLocation("/associations");
  stubFetch({
    "GET /api/associations": () => json(401, { detail: "Unauthorized" }),
  });
  renderAt("/associations", <Associations />);

  await vi.waitFor(() => expect(assign).toHaveBeenCalledWith("/signin"));
  expect(assign).toHaveBeenCalledTimes(1);
  // The cache was cleared with the redirect, so no rows and no stale error.
  expect(screen.queryByRole("table")).toBeNull();
});
