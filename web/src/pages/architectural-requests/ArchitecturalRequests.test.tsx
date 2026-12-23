// The list of the Architectural requests page
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"): what it
// opens on and asks, its two choices and its open request in the address, a
// row with its day to decide by, and paging.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ARCHITECTURAL_REQUEST, DUE, pillClass } from "../../states";
import { json } from "../../test/helpers";
import {
  architecturalRequestAddress,
  associationOf,
  FILTERS,
  filterOf,
} from "./reading";
import {
  ABBOTT,
  address,
  BIRCH,
  detail,
  detailOf,
  LIST,
  LIST_PATH,
  page,
  renderPage,
  row,
  staff,
  stub,
  TEXT,
} from "./support";

// The reader's own day is fixed here, so that the marks are too.
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const PAST = row(1, "waiting", { decide_by: "2026-12-14" });
const TODAY = row(2, "waiting", { decide_by: "2026-12-15" });
const NO_DAY = row(3);
const DENIED = row(4, "denied", { kind: "roof", decide_by: "2026-12-01" });

function lines(): HTMLElement[] {
  return Array.from(
    document.querySelectorAll<HTMLElement>(".architectural-table tbody tr"),
  );
}

function listRequests(seen: () => string[]): string[] {
  return seen().filter((request) => request.startsWith(`${LIST}?`));
}

const FIRST = `GET ${LIST_PATH}?status=waiting&limit=50`;

// protects=M2-3, "What the staff see", criteria 13 and 20: the list opens on what waits and stands alone, in the server's order; a row holds the day it was sent and, on one that waits, "Decide by {day}" with the mark "Overdue" where that day is before the reader's own, or "No day to decide by"; the owner with the home and the association; the kind with the text's beginning as the link; and the status by the one table;
// fails_when=the first request asks another status, the rows are put in another order, a request due today is marked, a decided one shows a day to decide by, a cell is missing or reworded, a text is read as HTML, or a request past its day has another status than its own;
// no_claim=the answers are stubbed: the server's order is the server's test.
test("the list opens on what waits, and a row holds its day to decide by", async () => {
  const rows = [PAST, TODAY, NO_DAY, DENIED];
  const { seen } = stub({ [LIST]: () => json(200, page(rows)) });
  renderPage(staff("manager"));
  await waitFor(() => expect(lines()).toHaveLength(4));
  expect(listRequests(seen)).toEqual([FIRST]);
  expect(document.querySelector(".architectural-pane")).toBeNull();
  const from = "Imogen ValeHome 0101 · Abbott Townhomes";
  expect(
    lines().map((line) =>
      Array.from(line.querySelectorAll("td")).map((cell) => cell.textContent),
    ),
  ).toEqual([
    [
      "Dec 5, 2026Decide by Dec 14, 2026Overdue",
      from,
      `Fence or gate ${TEXT}`,
      "Decision needed",
    ],
    [
      "Dec 5, 2026Decide by Dec 15, 2026",
      from,
      `Fence or gate ${TEXT}`,
      "Decision needed",
    ],
    [
      "Dec 5, 2026No day to decide by",
      from,
      `Fence or gate ${TEXT}`,
      "Decision needed",
    ],
    ["Dec 5, 2026", from, `Roof ${TEXT}`, "Denied"],
  ]);
  for (const [place, one] of rows.entries()) {
    const line = lines()[place] as HTMLElement;
    expect(within(line).getByRole("link").getAttribute("href")).toBe(
      `/architectural-requests/${one.id}`,
    );
    expect(line.querySelector("td:last-child .pill")?.className).toBe(
      pillClass(ARCHITECTURAL_REQUEST[one.status]),
    );
  }
  expect(lines()[0]?.querySelector("td .pill")?.className).toBe(
    pillClass(DUE.overdue),
  );
  expect(document.querySelector(".architectural-table b")).toBeNull();
  expect(
    document.querySelector(".architectural-table")?.parentElement?.className,
  ).toBe("table-card");
});

// protects=M4-8, "On the list and on Work": a row whose request waits and whose documents count a silence as an approval shows the pill "Silence approves" after its status, in the colour of what waits, and no quotation; one where that is unconfirmed shows "Silence may approve: unconfirmed" in its place; another row shows none;
// fails_when=a pill is missing, reworded, of another colour or before the status, stands for the other, or stands on a row the server does not name;
// no_claim=the answers are stubbed: which rows the server names is the server's test.
test("a row says where silence approves", async () => {
  const rows = [
    row(1, "waiting", { silence_approves: true }),
    row(5, "waiting", { silence_may_approve: true }),
    NO_DAY,
  ];
  stub({ [LIST]: () => json(200, page(rows)) });
  renderPage(staff("read_only"));
  await waitFor(() => expect(lines()).toHaveLength(3));
  expect(
    lines().map((line) =>
      Array.from(line.querySelectorAll("td:last-child .pill")).map((pill) => [
        pill.textContent,
        pill.className,
      ]),
    ),
  ).toEqual([
    [
      ["Decision needed", "pill amber"],
      ["Silence approves", "pill amber"],
    ],
    [
      ["Decision needed", "pill amber"],
      ["Silence may approve: unconfirmed", "pill amber"],
    ],
    [["Decision needed", "pill amber"]],
  ]);
});

// protects=M2-3, "What the staff see": the status and the association are kept in the address, each asks the server with its stored value, neither drops the other nor the open request, and a value that is no choice is ignored;
// fails_when=a choice is missing, asks with another value or is not in the address, one choice empties the other or closes the request, "All" sends a status, or a made-up value reaches the server;
// no_claim=the answers are stubbed: that the server filters is its own test.
test("the two choices are kept in the address and asked with", async () => {
  const { seen } = stub({
    [LIST]: () => json(200, page([NO_DAY])),
    [detailOf(NO_DAY)]: () => json(200, detail(NO_DAY)),
  });
  const own = `/architectural-requests/${NO_DAY.id}`;
  renderPage(staff("manager"), `${own}?status=late&association_id=1`);
  await waitFor(() => expect(lines()).toHaveLength(1));
  expect(listRequests(seen)).toEqual([FIRST]);
  const status = screen.getByRole("combobox", {
    name: /^Status/,
  }) as HTMLSelectElement;
  expect(
    Array.from(status.options).map((option) => [option.value, option.text]),
  ).toEqual([
    ["", "Not finished"],
    ["approved", "Approved"],
    ["approved_with_conditions", "Approved with conditions"],
    ["denied", "Denied"],
    ["more_information", "More information asked for"],
    ["closed", "Closed"],
    ["all", "All"],
  ]);
  const association = screen.getByRole("combobox", {
    name: /^Association/,
  }) as HTMLSelectElement;
  await waitFor(() => expect(association.options).toHaveLength(4));
  await userEvent.selectOptions(association, BIRCH.id);
  await userEvent.selectOptions(status, "denied");
  expect(address()).toBe(`${own}?status=denied&association_id=${BIRCH.id}`);
  await userEvent.selectOptions(status, "all");
  await waitFor(() =>
    expect(listRequests(seen).slice(1)).toEqual([
      `GET ${LIST_PATH}?status=waiting&association_id=${BIRCH.id}&limit=50`,
      `GET ${LIST_PATH}?status=denied&association_id=${BIRCH.id}&limit=50`,
      `GET ${LIST_PATH}?association_id=${BIRCH.id}&limit=50`,
    ]),
  );
  expect(document.querySelector(".architectural-pane")).not.toBeNull();
  // "Close" leads back to the list with its choices.
  await userEvent.click(screen.getByRole("link", { name: "Close" }));
  expect(address()).toBe(
    `/architectural-requests?status=all&association_id=${BIRCH.id}`,
  );
});

// protects=M2-3, "What the staff see": an empty list says "No request waits for a decision." or, under another choice, "No requests to show.", and one that could not be read says so and can be asked again;
// fails_when=a failure reads as an empty list, the two sentences are exchanged or reworded, or "Try again" asks nothing;
// no_claim=the answers are stubbed.
test("an empty list and a failed one each say so", async () => {
  let status = 500;
  stub({ [LIST]: () => json(status, status === 200 ? page([]) : {}) });
  renderPage(staff("manager"));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the requests. Try again");
  status = 200;
  await userEvent.click(within(alert).getByRole("button"));
  const none = await screen.findByText(/No request waits for a decision\./);
  await userEvent.click(within(none).getByRole("link"));
  expect(address()).toBe("/architectural-requests?status=all");
  expect(await screen.findByText("No requests to show.")).toBeTruthy();
});

// protects=M2-3: "Load more" asks for the next page under the same choices and adds its rows under those there, and is gone with the last page;
// fails_when=the cursor or a choice is dropped, the rows are replaced, or the button stays;
// no_claim=the pages are stubbed.
test("Load more adds the next page under the same choices", async () => {
  const { seen } = stub({
    [LIST]: (request) =>
      json(
        200,
        new URL(request.url).searchParams.get("cursor") === "next"
          ? page([DENIED])
          : page([PAST], "next"),
      ),
  });
  renderPage(
    staff("manager"),
    `/architectural-requests?status=all&association_id=${ABBOTT.id}`,
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "Load more" }),
  );
  await waitFor(() => expect(lines()).toHaveLength(2));
  expect(listRequests(seen)).toEqual([
    `GET ${LIST_PATH}?association_id=${ABBOTT.id}&limit=50`,
    `GET ${LIST_PATH}?association_id=${ABBOTT.id}&limit=50&cursor=next`,
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

// protects=M2-3: a row's link opens its request beside the list with the choices kept, and the row is marked as the open one;
// fails_when=the link drops a choice, no row or another row is marked, or the list is gone;
// no_claim=how the mark looks is the style sheet's.
test("an open request is kept in the address and its row is marked", async () => {
  stub({
    [LIST]: () => json(200, page([PAST, DENIED])),
    [detailOf(DENIED)]: () => json(200, detail(DENIED)),
  });
  renderPage(staff("manager"), "/architectural-requests?status=all");
  await userEvent.click(await screen.findByRole("link", { name: /^Roof/ }));
  expect(address()).toBe(`/architectural-requests/${DENIED.id}?status=all`);
  expect(await screen.findByRole("heading", { level: 2 })).toBeTruthy();
  expect(lines().map((line) => line.className)).toEqual(["", "chosen"]);
  expect(
    lines().map((line) =>
      line.querySelector("a")?.getAttribute("aria-current"),
    ),
  ).toEqual([null, "page"]);
});

// protects=M2-3: a request and the list have one address each, and an address's choices are read by one rule;
// fails_when=an address holds `null` or a stray question mark, or a value that is no choice or no id is taken;
// no_claim=nothing is drawn.
test("the addresses, and what an address may hold", () => {
  expect(architecturalRequestAddress("1")).toBe("/architectural-requests/1");
  expect(architecturalRequestAddress(null)).toBe("/architectural-requests");
  expect(architecturalRequestAddress(undefined, "status=all")).toBe(
    "/architectural-requests?status=all",
  );
  expect(FILTERS.map(filterOf)).toEqual(FILTERS);
  expect([filterOf(null), filterOf("waiting"), filterOf("late")]).toEqual(
    Array(3).fill("waiting"),
  );
  expect([associationOf(null), associationOf("1")]).toEqual([
    undefined,
    undefined,
  ]);
  expect(associationOf(ABBOTT.id)).toBe(ABBOTT.id);
});
