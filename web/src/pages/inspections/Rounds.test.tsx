// The rounds of an association (docs/specs/m4-7-1-inspections.md,
// "Rounds", criteria 21 and 22): the table, the form that starts a round
// behind its button, its key, its refusals, and who is offered the button.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  MANAGER,
  PAGE,
  READ_ONLY,
  READING_ROUTE,
  ROUND_FEBRUARY,
  ROUND_MARCH,
  reading,
  signedInAs,
} from "../../test/inspections";
import { Inspections } from "../Inspections";
import type { RoundRow } from "./reading";

// What `keyFor` was asked with, in order: the function is the real one,
// and each call of it is kept here beside it.
const keys = vi.hoisted(() => ({ scopes: [] as unknown[] }));
vi.mock("../../idempotency", async (original) => {
  const real = await original<typeof import("../../idempotency")>();
  return {
    ...real,
    keyFor: (scope: KeyScope, payload: unknown) => {
      keys.scopes.push(scope);
      return real.keyFor(scope, payload);
    },
  };
});
beforeEach(() => {
  keys.scopes.length = 0;
});

type Body = components["schemas"]["Command_start_inspection_round_Body"];

const START = "POST /api/commands/start_inspection_round";
const READ = `GET /api/associations/${ASSOCIATION_ID}/inspections`;
const NEW_ROUND_ID = "01960000-0000-7000-8000-0000000000f4";

/** The page at the rounds' address, as a person of a role or as nobody:
 * the view is drawn by the frame, which asks the reading. */
function drawAs(user: StaffUser | null) {
  signedInAs(user);
  return renderAt(PAGE, <Inspections />);
}

/** A round that was started: the command's answer. */
function started() {
  return json(200, {
    outcome: "executed",
    result: { round_id: NEW_ROUND_ID },
    audit_id: "01960000-0000-7000-8000-00000000aaa1",
  });
}

/** A call that was refused with a code. */
function refused(status: number, code: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: "",
    audit_id: "01960000-0000-7000-8000-00000000aaa2",
  });
}

/** The bodies of the commands sent so far, in order. */
function sentBodies(calls: Request[]): Promise<Body[]> {
  return Promise.all(
    calls
      .filter((request) => request.method === "POST")
      .map((request) => request.clone().json() as Promise<Body>),
  );
}

/** Waits until so many commands were sent. */
async function waitForBodies(calls: Request[], count: number) {
  await waitFor(() =>
    expect(calls.filter((request) => request.method === "POST")).toHaveLength(
      count,
    ),
  );
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Start a round" });
}

function dayField(): HTMLInputElement {
  return screen.getByLabelText("Day walked") as HTMLInputElement;
}

/** The rows of the table's body, as the texts of their cells. */
function rows(): (string | null)[][] {
  const table = screen.getByRole("table", { name: "Rounds" });
  return Array.from(table.querySelectorAll("tbody tr")).map((row) =>
    Array.from(row.children).map((cell) => cell.textContent),
  );
}

// protects=a person reads the rounds of an association, the latest first, each with the day it was walked in words, how many photographs it holds and how many of them hold a finding, and opens a round by its day; the table stands in a card that scrolls; where there is no round the page says so;
// fails_when=a column is missing, out of order or headed otherwise, a day is printed as stored, the rows stand in another order than the reading's, a count is another figure's, the day is no link or leads to another round, the table is not in `div.table-card`, "No round yet." is missing or stands beside a table, or the view asks a reading of its own;
// no_claim=the reading is stubbed with two rounds and with none; that the counts leave a withdrawn photograph out is the server's tests'.
test("the rounds are a table of three columns whose day opens the round, or one line where there is none", async () => {
  let rounds: RoundRow[] = [ROUND_MARCH, ROUND_FEBRUARY];
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading({ rounds })),
  });
  const first = drawAs(MANAGER);
  const table = await screen.findByRole("table", { name: "Rounds" });
  expect(
    Array.from(table.querySelectorAll("thead th")).map((cell) => [
      cell.textContent,
      cell.getAttribute("scope"),
    ]),
  ).toEqual([
    ["Day walked", "col"],
    ["Photographs", "col"],
    ["With a finding", "col"],
  ]);
  expect(rows()).toEqual([
    ["Mar 12, 2025", "100", "2"],
    ["Feb 12, 2025", "100", "12"],
  ]);
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Mar 12, 2025", `${PAGE}/rounds/${ROUND_MARCH.id}`],
    ["Feb 12, 2025", `${PAGE}/rounds/${ROUND_FEBRUARY.id}`],
  ]);
  const card = table.parentElement as HTMLElement;
  expect([card.tagName, card.className]).toEqual(["DIV", "table-card"]);
  expect(screen.queryByText("No round yet.")).toBeNull();
  // The view asks nothing of its own: the rounds are the page's reading.
  expect(fetched.seen()).toEqual([READ]);
  first.unmount();
  const { queryClient } = await import("../../api/client");
  queryClient.clear();

  // No round: one line in the card, and no table.
  rounds = [];
  drawAs(MANAGER);
  const none = await screen.findByText("No round yet.");
  expect(none.className).toBe("status");
  expect(none.parentElement?.className).toBe("table-card");
  expect(screen.queryByRole("table")).toBeNull();
  // The button is there all the same.
  expect(opener()).toBeTruthy();
});

// protects=M4-7-1 criterion 21 and look rule 14: the form that starts a round stands behind its button and opens in place, with one field; the keyboard's place goes to that field when it opens and back to the button when it closes; Cancel closes it and sends nothing; a form with no day sends nothing; and a round that was started closes the form, returns the keyboard's place to the button and shows the round, since the page's reading is asked again;
// fails_when=the form is open when the page opens, the button stays while the form is open, the field has another name or is not the place of the keyboard, Cancel sends a command, leaves the form open or what was typed in it, or loses the keyboard's place, a press with no day sends a command, the command is sent to another operation or with another payload than the association and the day, the form stays open after it was carried out, the keyboard's place is not on the button, or the new round is not shown;
// no_claim=the command and the reading are stubbed; jsdom lays nothing out, so that the form stands in the button's place is read from the page's elements and not from where they are drawn.
test("Start a round opens a form in place, which closes on Cancel and on success and returns the keyboard's place", async () => {
  let rounds: RoundRow[] = [ROUND_FEBRUARY];
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading({ rounds })),
    [START]: () => {
      rounds = [
        {
          id: NEW_ROUND_ID,
          walked_on: "2025-04-07",
          photographs: 0,
          with_finding: 0,
        },
        ...rounds,
      ];
      return started();
    },
  });
  drawAs(MANAGER);
  await screen.findByRole("table", { name: "Rounds" });
  // No form is open when the page opens.
  expect(document.querySelector("form")).toBeNull();

  await userEvent.click(opener());
  const form = document.querySelector("form") as HTMLFormElement;
  expect(form.className).toBe("inspection-form");
  // In place: the button is gone while the form is open, and the form
  // stands where the button's row stood, before the table's card.
  expect(screen.queryByRole("button", { name: "Start a round" })).toBeNull();
  expect(form.nextElementSibling?.className).toBe("table-card");
  // One field, and the two buttons.
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(["Day walked"]);
  expect(dayField().type).toBe("date");
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Start", "Cancel"]);
  expect(document.activeElement).toBe(dayField());

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  fireEvent.change(dayField(), { target: { value: "2025-04-01" } });
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  await userEvent.click(opener());
  expect(dayField().value).toBe("");
  expect(document.activeElement).toBe(dayField());

  // A press with no day sends nothing, and the form stays.
  fireEvent.submit(document.querySelector("form") as HTMLFormElement);
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();

  // A day, and Start: the one command, with the association and the day.
  fireEvent.change(dayField(), { target: { value: "2025-04-07" } });
  await userEvent.click(screen.getByRole("button", { name: "Start" }));
  await screen.findByRole("link", { name: "Apr 7, 2025" });
  const bodies = await sentBodies(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    walked_on: "2025-04-07",
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(fetched.seen()).toEqual([READ, START, READ]);
  // Closed, with the place on the button, and the round in the table.
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(rows()).toEqual([
    ["Apr 7, 2025", "0", "0"],
    ["Feb 12, 2025", "100", "12"],
  ]);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=web-common's rule of a command's key and the spec's: a command is sent under the key `keyFor` gives the user, the command and the association, so that a press sent twice is one call and the server answers the second with what the first did, and another day is another call;
// fails_when=an unchanged form pressed again goes out under a new key, so that a round could be started twice where the first answer was lost; a changed day goes out under the key of the day before, so that the server answers it with the other day's result or refuses it as a key used for another payload; or the key is empty;
// no_claim=the command is stubbed and refuses every call, so that the form stays; the keys are compared with each other and are not held to a form: that a key is a UUID is `idempotency.test.ts`'s.
test("the same day pressed again goes out under the same key, and another day under another", async () => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [START]: () => refused(409, "round_exists"),
  });
  drawAs(MANAGER);
  await screen.findByRole("table", { name: "Rounds" });
  await userEvent.click(opener());
  const press = () =>
    userEvent.click(screen.getByRole("button", { name: "Start" }));

  fireEvent.change(dayField(), { target: { value: "2025-03-12" } });
  await press();
  await screen.findByRole("alert");
  await press();
  await waitForBodies(fetched.calls, 2);
  fireEvent.change(dayField(), { target: { value: "2025-03-13" } });
  await press();
  await waitForBodies(fetched.calls, 3);
  const bodies = await sentBodies(fetched.calls);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(bodies.map((body) => body.payload.walked_on)).toEqual([
    "2025-03-12",
    "2025-03-12",
    "2025-03-13",
  ]);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  expect(sentKeys[2]).toBeTruthy();
  expect(sentKeys[2]).not.toBe(sentKeys[0]);
  // Each key was asked for the person signed in, this command and the
  // association: a key of another person, another command or another
  // association is never this form's.
  const scope = {
    userId: MANAGER.id,
    command: "start_inspection_round",
    rowId: ASSOCIATION_ID,
  };
  expect(keys.scopes).toEqual([scope, scope, scope]);
});

// protects=M4-7-1 criterion 21: a refusal of the command is an alert in its form, in the spec's words: that the association already has a round for that day, for `round_exists` and, in this form, for `duplicate`, which two calls at once end with; that the role cannot do this, for a 403; and that it could not be saved, for anything else; the form stays as it was, so that the person can change the day;
// fails_when=a refusal closes the form, empties its field, shows a code, shows `duplicate` as a file a home already has, shows another sentence, is no alert, stands outside the form, or the page's reading is asked again after a refusal;
// no_claim=the command is stubbed with four refusals; the table of every code's words is `refusals.test.ts`'s.
test.each([
  [409, "round_exists", "This association already has a round for that day."],
  [409, "duplicate", "This association already has a round for that day."],
  [403, "role_not_allowed", "Your role cannot do this."],
  [409, "wrong_association", "That does not belong to this association."],
  [409, "something_new", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
    [START]: () => refused(status, code),
  });
  drawAs(MANAGER);
  await screen.findByRole("table", { name: "Rounds" });
  await userEvent.click(opener());
  fireEvent.change(dayField(), { target: { value: "2025-03-12" } });
  await userEvent.click(screen.getByRole("button", { name: "Start" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  const form = document.querySelector("form") as HTMLFormElement;
  expect(form.contains(alert)).toBe(true);
  // The form is as it was, and its buttons can be pressed again.
  expect(dayField().value).toBe("2025-03-12");
  for (const button of within(form).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  expect(fetched.seen()).toEqual([READ, START]);
  // Cancel closes it, and the next opening says nothing of the last.
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  await userEvent.click(opener());
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=Bills page rule 5, as this page keeps it: after a command with no answer nothing more is sent until the page's reading has been asked again; the form then says that the result is not known, and the same press goes out under the same key, so that a round the server did start is not started twice; and where the reading fails too, the page shows its own failure and the form is gone;
// fails_when=after a call with no answer the form closes as if the round were started, says that it was refused, sends a second command before the reading was asked again, asks no reading, sends the next press under a new key, or stays open over a reading that failed;
// no_claim=the lost answer is a fetch that rejects, and the readings are stubbed.
test("after a call with no answer the reading is asked again before anything more is sent", async () => {
  let lost = true;
  let readFails = false;
  const fetched = stubFetch({
    [READING_ROUTE]: () =>
      readFails ? json(500, { detail: "Server error" }) : json(200, reading()),
    [START]: () => {
      if (lost) {
        return Promise.reject(new TypeError("Failed to fetch"));
      }
      return started();
    },
  });
  drawAs(MANAGER);
  await screen.findByRole("table", { name: "Rounds" });
  await userEvent.click(opener());
  fireEvent.change(dayField(), { target: { value: "2025-04-07" } });
  await userEvent.click(screen.getByRole("button", { name: "Start" }));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  // The reading was asked again after the call, and nothing else was sent.
  expect(fetched.seen()).toEqual([READ, START, READ]);
  expect(document.querySelector("form")).not.toBeNull();
  expect(dayField().value).toBe("2025-04-07");

  // The same press, under the same key: the server answers what it did.
  lost = false;
  await userEvent.click(screen.getByRole("button", { name: "Start" }));
  await waitForBodies(fetched.calls, 2);
  const [first, second] = await sentBodies(fetched.calls);
  expect(second?.idempotency_key).toBe(first?.idempotency_key);
  expect(second?.payload).toEqual(first?.payload);
  await screen.findByRole("button", { name: "Start a round" });
  expect(document.querySelector("form")).toBeNull();

  // No answer, and the reading fails too: the page's own failure, and no
  // form to press.
  lost = true;
  readFails = true;
  await userEvent.click(opener());
  fireEvent.change(dayField(), { target: { value: "2025-04-08" } });
  await userEvent.click(screen.getByRole("button", { name: "Start" }));
  const failure = await screen.findByText(/Could not load the inspections\./);
  expect(failure.getAttribute("role")).toBe("alert");
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryByRole("button", { name: "Start" })).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// protects=M4-7-1 criterion 22: a read-only member and an accountant see the rounds and are offered no button of them, and neither is a page drawn with nobody signed in; an admin and a manager are offered the one button;
// fails_when=an accountant, a read-only member or nobody is shown "Start a round" or any other button or form, is not shown the table, or an admin or a manager is not shown the button;
// no_claim=who is signed in is put in the session the app holds, as the app does; the server decides who may carry the command out, and its tests hold that.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
  ["nobody", null, false],
] as const)(
  "%s sees the rounds, and the button only where the role may act",
  async (_who, user, offered) => {
    stubFetch({ [READING_ROUTE]: () => json(200, reading()) });
    drawAs(user);
    await screen.findByRole("table", { name: "Rounds" });
    expect(rows()).toHaveLength(2);
    expect(
      screen.queryAllByRole("button").map((button) => button.textContent),
    ).toEqual(offered ? ["Start a round"] : []);
    expect(document.querySelector("form")).toBeNull();
    expect(document.querySelector(".inspection-tools") !== null).toBe(offered);
  },
);
