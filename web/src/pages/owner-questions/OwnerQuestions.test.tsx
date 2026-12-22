// The list of the Owner questions page
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): what it
// opens on and asks, its two choices and its open question in the address,
// a row, and paging.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { NOT_FINISHED, OWNER_QUESTION, pillClass } from "../../states";
import { json } from "../../test/helpers";
import { ownerQuestionAddress } from "./reading";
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

const NEW = row(1, "new");
const REPLIED = row(2, "replied", { text: "When is the pool open?" });
const CLOSED = row(3, "closed", { text: "Test" });

function lines(): HTMLElement[] {
  return Array.from(
    document.querySelectorAll<HTMLElement>(".owner-question-table tbody tr"),
  );
}

function listRequests(seen: () => string[]): string[] {
  return seen().filter((request) => request.startsWith(`${LIST}?`));
}

const FIRST = `GET ${LIST_PATH}?status=waiting&limit=50`;

// protects=M4-3, "What the staff see", and look rules 5 and 13: the list opens on what is not finished and stands alone; a row holds the day in words, who asked with the home and the association, the whole text as the row's link and as text, and the status as a pill by the one table;
// fails_when=the first request asks another status, a pane is drawn with no question named, a cell of a row is missing or worded otherwise, the text is cut by the page or read as HTML, or a pill has another class or words than the table's;
// no_claim=the answers are stubbed; that the style sheet shows two lines of a text is its own test.
test("the list opens on what is not finished, and a row holds what a person needs to weigh it", async () => {
  const { seen } = stub({
    [LIST]: () => json(200, page([NEW, REPLIED, CLOSED])),
  });
  renderPage(staff("manager"));
  await waitFor(() => expect(lines()).toHaveLength(3));
  expect(listRequests(seen)).toEqual([FIRST]);
  expect(address()).toBe("/owner-questions");
  expect(document.querySelector(".owner-question-pane")).toBeNull();
  expect(
    lines().map((line) =>
      Array.from(line.querySelectorAll("td")).map((cell) => cell.textContent),
    ),
  ).toEqual(
    [NEW, REPLIED, CLOSED].map((one) => [
      "Dec 5, 2026",
      "Imogen ValeHome 101 · Abbott Townhomes",
      one.text,
      OWNER_QUESTION[one.status].text,
    ]),
  );
  for (const [place, one] of [NEW, REPLIED, CLOSED].entries()) {
    const line = lines()[place] as HTMLElement;
    expect(within(line).getByRole("link").getAttribute("href")).toBe(
      `/owner-questions/${one.id}`,
    );
    expect(line.querySelector(".pill")?.className).toBe(
      pillClass(OWNER_QUESTION[one.status]),
    );
  }
  expect(lines()[0]?.querySelector("b")).toBeNull();
  expect(
    document.querySelector(".owner-question-table")?.parentElement?.className,
  ).toBe("table-card");
});

// protects=M4-3, "What the staff see": the status and the association are kept in the address, each asks the server with its stored value, neither drops the other nor the open question, and a value that is no choice is ignored;
// fails_when=a choice is missing, asks with another value or is not in the address, one choice empties the other, a choice closes the open question, "All" sends a status, or a made-up value reaches the server;
// no_claim=the answers are stubbed: that the server filters is its own test.
test("the two choices are kept in the address and asked with", async () => {
  const { seen } = stub({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
  });
  renderPage(
    staff("manager"),
    `/owner-questions/${NEW.id}?status=finished&association_id=1`,
  );
  await waitFor(() => expect(lines()).toHaveLength(1));
  expect(listRequests(seen)).toEqual([FIRST]);

  const status = screen.getByLabelText("Status") as HTMLSelectElement;
  const association = screen.getByLabelText("Association") as HTMLSelectElement;
  expect(
    Array.from(status.options).map((option) => [option.value, option.text]),
  ).toEqual([
    ["", NOT_FINISHED],
    ["new", OWNER_QUESTION.new.text],
    ["to_approve", "To decide"],
    ["needs_person", "Needs a person"],
    ["answered", "Answered"],
    ["replied", "Replied"],
    ["closed", "Closed"],
    ["all", "All"],
  ]);
  await waitFor(() =>
    expect(Array.from(association.options).map((one) => one.text)).toEqual([
      "All associations",
      "Abbott Townhomes",
      "Birch Hollow Condominiums",
      "Cedar Ridge Homes",
    ]),
  );
  await userEvent.selectOptions(association, BIRCH.name);
  expect(address()).toBe(
    `/owner-questions/${NEW.id}?status=finished&association_id=${BIRCH.id}`,
  );
  for (const choice of [
    "new",
    "to_approve",
    "needs_person",
    "answered",
    "replied",
    "closed",
    "all",
  ]) {
    await userEvent.selectOptions(status, choice);
    expect(address()).toBe(
      `/owner-questions/${NEW.id}?status=${choice}&association_id=${BIRCH.id}`,
    );
  }
  await userEvent.selectOptions(association, "");
  expect(address()).toBe(`/owner-questions/${NEW.id}?status=all`);
  await userEvent.selectOptions(status, "");
  expect(address()).toBe(`/owner-questions/${NEW.id}`);
  const of = `association_id=${BIRCH.id}&limit=50`;
  await waitFor(() =>
    expect(listRequests(seen).slice(1, 10)).toEqual([
      `${LIST}?status=waiting&${of}`,
      `${LIST}?status=new&${of}`,
      `${LIST}?status=to_approve&${of}`,
      `${LIST}?status=needs_person&${of}`,
      `${LIST}?status=answered&${of}`,
      `${LIST}?status=replied&${of}`,
      `${LIST}?status=closed&${of}`,
      `${LIST}?${of}`,
      `${LIST}?limit=50`,
    ]),
  );
});

// protects=M4-3, "What the staff see": an empty list says so, and where nothing waits leads to every question with the association kept; a list and the associations that cannot be read say so and can be asked again; and an association the choice could not load is still named by it;
// fails_when=an empty list draws a table, the link drops the association, a failed reading shows an empty list, or the choice reads "All associations" while the list is of one;
// no_claim=the answers are stubbed.
test("an empty list and a failed one each say so", async () => {
  let fails = true;
  stub({
    [LIST]: () => (fails ? json(500, {}) : json(200, page([]))),
    "GET /api/associations": () => json(500, {}),
  });
  renderPage(staff("manager"), `/owner-questions?association_id=${ABBOTT.id}`);
  const alert = (
    await screen.findByText(/Could not load the questions/)
  ).closest("p") as HTMLElement;
  await screen.findByText(/Could not load the associations/);
  expect(
    (screen.getByLabelText("Association") as HTMLSelectElement).value,
  ).toBe(ABBOTT.id);
  fails = false;
  await userEvent.click(within(alert).getByRole("button"));
  const link = await screen.findByRole("link", { name: "Show all questions" });
  expect(link.parentElement?.textContent).toBe(
    "No question waits. Show all questions",
  );
  await userEvent.click(link);
  expect(address()).toBe(
    `/owner-questions?association_id=${ABBOTT.id}&status=all`,
  );
  expect(await screen.findByText("No questions to show.")).toBeTruthy();
});

// protects=M4-3, "Endpoints": "Load more" asks for the next page with the cursor the last one gave under the same choices, adds its rows after the first's, and is gone at the end;
// fails_when=the cursor or a choice is left out, the second page takes the first's place, the rows are sorted by the page, or the button stays;
// no_claim=the answers are stubbed with two pages of one row.
test("Load more adds the next page under the same choices", async () => {
  const { seen } = stub({
    [LIST]: (request) =>
      json(
        200,
        new URL(request.url).searchParams.has("cursor")
          ? page([NEW])
          : page([REPLIED], "next-one"),
      ),
  });
  renderPage(
    staff("read_only"),
    `/owner-questions?status=all&association_id=${ABBOTT.id}`,
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "Load more" }),
  );
  await waitFor(() => expect(lines()).toHaveLength(2));
  expect(lines().map((line) => line.querySelector("a")?.textContent)).toEqual([
    REPLIED.text,
    TEXT,
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  const of = `association_id=${ABBOTT.id}&limit=50`;
  expect(listRequests(seen)).toEqual([
    `${LIST}?${of}`,
    `${LIST}?${of}&cursor=next-one`,
  ]);
});

// protects=look rule 13: the open question is the address's, its row is marked, its pane follows the list in the page, and "Close" leads back with the choices kept;
// fails_when=opening or closing drops a choice, another row or none is marked, or the pane stays once the address names no question;
// no_claim=where the two stand in a window is the style sheet's.
test("an open question is kept in the address and its row is marked", async () => {
  stub({
    [LIST]: () => json(200, page([NEW, REPLIED])),
    [detailOf(REPLIED)]: () => json(200, detail(REPLIED)),
  });
  renderPage(staff("manager"), "/owner-questions?status=all");
  await userEvent.click(
    await screen.findByRole("link", { name: REPLIED.text }),
  );
  await screen.findByRole("heading", { level: 2 });
  expect(address()).toBe(`/owner-questions/${REPLIED.id}?status=all`);
  expect(lines().map((line) => line.className)).toEqual(["", "chosen"]);
  expect(
    screen
      .getByRole("link", { name: REPLIED.text })
      .getAttribute("aria-current"),
  ).toBe("page");
  expect(
    Array.from(
      document.querySelector(".owner-question-columns")?.children ?? [],
    ).map((part) => part.className),
  ).toEqual(["owner-question-list", "owner-question-pane"]);
  await userEvent.click(screen.getByRole("link", { name: "Close" }));
  expect(address()).toBe("/owner-questions?status=all");
  expect(document.querySelector(".owner-question-pane")).toBeNull();
});

// protects=M4-3, "What the staff see": a question's address and the list's are written by one function, which Work and the Audit log use;
// fails_when=an address differs from the page's two routes or loses what stands after the question mark;
// no_claim=nothing of the pages that use it.
test("the addresses of a question and of the list", () => {
  expect(ownerQuestionAddress("q")).toBe("/owner-questions/q");
  expect(ownerQuestionAddress("q", "status=all")).toBe(
    "/owner-questions/q?status=all",
  );
  expect(ownerQuestionAddress(null)).toBe("/owner-questions");
  expect(ownerQuestionAddress(undefined, "status=all")).toBe(
    "/owner-questions?status=all",
  );
});
