// The Reserve plan page at its two addresses
// (docs/specs/f1-reserve-fund-planner.md, "The screens").
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { json } from "../../test/helpers";
import {
  address,
  example,
  field,
  LIST_PAGE,
  PLAN,
  PLAN_ID,
  PLAN_PAGE,
  PLANS,
  part,
  ROLES,
  renderPage,
  START,
  staff,
  startReading,
  stub,
} from "./support";

function row(name: string, id = PLAN_ID) {
  const { version, period, made_by, made_at } = example();
  return { id, version, name, period, made_by, made_at };
}

// protects=the list: the plans as the server orders them, each with its name as the link, its month, who made it and the day, and the open one marked;
// fails_when=a cell is missing or reworded, a name is read as HTML, the order is changed or the open row is not marked;
// no_claim=the rows are stubbed.
test("the list holds the plans, and marks the one that is open", async () => {
  const markup = "<b>The roof</b>";
  stub({
    [PLANS]: () =>
      json(200, {
        items: [
          row(markup, "00000000-0000-4000-8000-0000000000a2"),
          row("One"),
        ],
      }),
  });
  renderPage(staff("manager"), PLAN_PAGE);
  const table = await screen.findByRole("table", { name: "Reserve plans" });
  expect(
    Array.from(table.querySelectorAll("tr")).map((one) =>
      Array.from(one.children).map((cell) => cell.textContent),
    ),
  ).toEqual([
    ["Plan", "From", "Made by", "Made"],
    [markup, "December 2025", "Tomas Villaseca", "Dec 22, 2026"],
    ["One", "December 2025", "Tomas Villaseca", "Dec 22, 2026"],
  ]);
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => link.getAttribute("aria-current")),
  ).toEqual([null, "page"]);
});

// protects=who is offered the form: three roles have the button, and a read-only member has none but reads the plan;
// fails_when=a role is offered it wrongly or refused it, or a reader is kept from a plan;
// no_claim=the server decides: its own test holds each role.
test.each(ROLES)("the button of the form, for %s", async (role) => {
  stub();
  const { unmount } = renderPage(staff(role));
  await screen.findByText("No reserve plan is saved.");
  const offered = role !== "read_only";
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "Make a plan" }) !== null).toBe(
      offered,
    ),
  );
  unmount();
  renderPage(staff(role), PLAN_PAGE);
  await screen.findByRole("heading", { name: "Year by year" });
  await waitFor(() =>
    expect(
      screen.queryByRole("button", {
        name: "Start a new plan from this one",
      }) !== null,
    ).toBe(offered),
  );
});

// protects=an association from which no plan can start says why and offers no button;
// fails_when=the button is there, or the page says nothing or fails;
// no_claim=the answers are stubbed.
test.each([
  [
    "no closed month",
    () => json(200, startReading({ closed: [], start: null, budget: null })),
    "No month is closed yet. A plan starts from a closed month.",
  ],
  [
    "no books",
    () => json(422, { detail: "not_set_up" }),
    "This association has no books yet.",
  ],
])("no plan starts with %s", async (_, answer, sentence) => {
  stub({ [START]: answer });
  renderPage(staff("admin"));
  expect(await screen.findByText(sentence)).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

// protects=a plan's own address: its name as text, its version and its month, Print and Close;
// fails_when=one is missing, the name is read as HTML, Print does not print or Close leads elsewhere;
// no_claim=what the paper shows is the style sheet's test and the browser's.
test("a saved plan has its name, its version, Print and Close", async () => {
  const name = "<i>The roof</i> in 2029";
  stub({ [PLAN]: () => json(200, { ...example(), name }) });
  const print = vi.fn();
  vi.stubGlobal("print", print);
  renderPage(staff("read_only"), PLAN_PAGE);
  await screen.findByRole("heading", { level: 2, name });
  expect(document.querySelector("i")).toBeNull();
  expect(
    screen.getByText("Version 1. From the end of December 2025."),
  ).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Print" }));
  expect(print).toHaveBeenCalledOnce();
  await userEvent.click(screen.getByRole("link", { name: "Close" }));
  expect(address()).toBe(LIST_PAGE);
  expect(screen.queryByRole("heading", { level: 2, name })).toBeNull();
});

// protects=a plan that is not there, one of another association and an address that names none are the same to a reader;
// fails_when=a plan of another association is drawn under this one, or one of the three says more than the others;
// no_claim=another company's plan is the server's 404.
test.each([
  ["not found", () => json(404, { detail: "not_found" })],
  ["no id", () => json(422, { detail: [] })],
  [
    "another association's",
    () =>
      json(200, {
        ...example(),
        association: { id: "another", name: "Another" },
      }),
  ],
])("a plan that is none of this page's: %s", async (_, answer) => {
  stub({ [PLAN]: answer });
  renderPage(staff("manager"), PLAN_PAGE);
  expect(
    await screen.findByText("There is no such reserve plan."),
  ).toBeTruthy();
  expect(document.querySelector(".plan-sheet")).toBeNull();
});

// protects=a reading that fails says so and can be asked for again, for the list, the start and the plan alike;
// fails_when=a failure reads as an empty list or as no such plan, or there is no way to ask again;
// no_claim=the failures are stubbed.
test("a reading that fails is said and can be asked for again", async () => {
  let fails = true;
  const or = (body: () => unknown) => () =>
    fails ? json(500, {}) : json(200, body());
  stub({
    [PLANS]: or(() => ({ items: [row("One")] })),
    [START]: or(startReading),
    [PLAN]: or(example),
  });
  renderPage(staff("manager"), PLAN_PAGE);
  for (const sentence of [
    "Could not load the reserve plans.",
    "Could not read where the fund stands.",
    "Could not load the plan.",
  ]) {
    await screen.findByText(new RegExp(sentence));
  }
  fails = false;
  for (const again of screen.getAllByRole("button", { name: "Try again" })) {
    await userEvent.click(again);
  }
  await screen.findByRole("table", { name: "Reserve plans" });
  await screen.findByRole("heading", { name: "Year by year" });
  await screen.findByRole("button", { name: "Start a new plan from this one" });
});

// protects=a plan and a list that were read stay when a later reading of them fails, as when a connection returns;
// fails_when=the open plan or the list is taken away for a message of failure;
// no_claim=that what happened since can then be older is not said.
test("what was read stays when it cannot be read again", async () => {
  let fails = false;
  const or = (body: () => unknown) => () =>
    fails ? json(500, {}) : json(200, body());
  const { seen } = stub({
    [PLANS]: or(() => ({ items: [row("One")] })),
    [PLAN]: or(example),
  });
  renderPage(staff("manager"), PLAN_PAGE);
  await screen.findByRole("heading", { name: "Year by year" });
  await screen.findByRole("table", { name: "Reserve plans" });
  fails = true;
  const before = seen().length;
  await queryClient.invalidateQueries();
  await waitFor(() => expect(seen().length).toBeGreaterThan(before));
  await waitFor(() => expect(queryClient.isFetching()).toBe(0));
  expect(screen.getByRole("heading", { name: "Year by year" })).toBeTruthy();
  expect(screen.getByRole("table", { name: "Reserve plans" })).toBeTruthy();
  expect(screen.queryByText(/^Could not load/)).toBeNull();
});

// protects=the list is not beside an open form, where a press on a name would lose what was typed, and is back once the form is closed;
// fails_when=a link of the list can be pressed under the form, or the list does not come back;
// no_claim=a press on a tab still leaves the page.
test("the list is away while the form is open", async () => {
  stub({ [PLANS]: () => json(200, { items: [row("One")] }) });
  renderPage(staff("manager"));
  await screen.findByRole("table", { name: "Reserve plans" });
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a plan" }),
  );
  expect(screen.queryByRole("table", { name: "Reserve plans" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  const link = within(
    screen.getByRole("table", { name: "Reserve plans" }),
  ).getByRole("link");
  await userEvent.click(link);
  const name = await screen.findByRole("heading", {
    level: 2,
    name: example().name,
  });
  expect(document.activeElement).toBe(name);
});

// protects=a new plan from a saved one: the form holds what that one was made from, with the latest closed month and no name, and the saved plan is not changed or shown beside it;
// fails_when=an input is lost, the old month is kept, the old name is filled in, or both plans are drawn;
// no_claim=nothing is sent here.
test("a new plan starts from a saved one's inputs and the latest month", async () => {
  stub({
    [START]: () => json(200, startReading({ closed: ["2026-01", "2025-12"] })),
  });
  renderPage(staff("manager"), PLAN_PAGE);
  await userEvent.click(
    await screen.findByRole("button", {
      name: "Start a new plan from this one",
    }),
  );
  await screen.findAllByRole("option", { name: "2035" });
  expect(field("The closed month it starts from").value).toBe("2026-01");
  expect(field("What", part("Thing 3")).value).toBe("Paving");
  expect(field("Yearly rise in costs, percent").value).toBe("6");
  expect(field("The floor (optional)").value).toBe("5,000.00");
  expect(field("What waiting adds to the cost").value).toBe("5,000.00");
  expect(field("Name of the plan").value).toBe("");
  expect(document.querySelector(".plan-saved")).toBeNull();
});
