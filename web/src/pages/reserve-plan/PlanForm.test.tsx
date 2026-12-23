// The form of a reserve plan (docs/specs/f1-reserve-fund-planner.md, "The
// form", criteria 28, 30 and 33).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import { json } from "../../test/helpers";
import { plansKey } from "./reading";
import {
  ASSOCIATION,
  address,
  button,
  example,
  FILLED_IN,
  field,
  fillIn,
  held,
  LIST_PAGE,
  openForm,
  PLAN_PAGE,
  PLANS,
  part,
  renderPage,
  SAVE,
  START_PATH,
  staff,
  startReading,
  stub,
  type,
  WORK_OUT,
} from "./support";

const MANAGER = staff("manager");
const WORK = "Work it out";
const SAVE_IT = "Save this plan";
const RATES = [
  "Yearly change in it, percent",
  "Interest the bank pays in a year, percent",
  "Yearly rise in costs, percent",
];

/** How often a route was asked. */
function asked(seen: () => string[], route: string): number {
  return seen().filter((one) => one === route).length;
}

function result() {
  return screen.queryByRole("heading", { name: "Year by year" });
}

async function workOut() {
  await userEvent.click(button(WORK));
}

function savesOf(calls: Request[]) {
  return Promise.all(
    calls
      .filter((call) => call.url.endsWith("save_reserve_plan"))
      .map((call) => call.clone().json()),
  );
}

const SAVED = () =>
  json(200, {
    status: "executed",
    result: { reserve_plan_id: example().id, version: 1 },
  });
const WORKED = () =>
  json(200, { plan: example().plan, sources: example().sources });
const OLD =
  "Worked out before the form changed. It is not the plan the form holds now.";

/** The form filled in and worked out, with a name: ready to be saved. */
async function readyToSave(name = "The roof") {
  await openForm();
  await fillIn();
  await type("Name of the plan", name);
  await workOut();
  await waitFor(() => expect(button(SAVE_IT).disabled).toBe(false));
}

// protects=a refusal that comes after the form was changed moves nothing: the keyboard stays where the person types, no field is marked, and what was refused is said to be the form as it was sent;
// fails_when=the keyboard jumps to the field of the refusal, so that the next keys land in another figure, or the refusal is not said;
// no_claim=the refusal is stubbed.
test("a late refusal leaves the keyboard where it is", async () => {
  const late = held(() =>
    json(422, { detail: "component_before_start", about: "components.0" }),
  );
  stub({ [WORK_OUT]: late.answer });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await workOut();
  const floor = field("The floor (optional)");
  await userEvent.type(floor, "5,0");
  late.open();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The form changed while it was worked out. Of what was sent: Roofing is due before the plan starts. Enter the year it will be done.",
  );
  expect(document.activeElement).toBe(floor);
  await userEvent.keyboard("00");
  expect(floor.value).toBe("5,000");
  expect(field("Year", part("Thing 1")).value).toBe("2029");
  expect(document.querySelector('[aria-invalid="true"]')).toBeNull();
});

// protects=a press while an answer is awaited sends nothing more, for working out and for saving, and the button keeps the keyboard's place through the wait and after it;
// fails_when=a second press sends a second request, or a button that waits is switched off and the keyboard falls to the page;
// no_claim=nothing.
test("a second press sends nothing, and the keyboard keeps its place", async () => {
  const working = held(WORKED);
  const saving = held(() => json(500, {}));
  const { seen } = stub({ [WORK_OUT]: working.answer, [SAVE]: saving.answer });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await type("Name of the plan", "The roof");
  await workOut();
  const work = button("Working it out…");
  expect(work.getAttribute("aria-disabled")).toBe("true");
  await userEvent.click(work);
  await userEvent.click(work);
  working.open();
  await waitFor(() => expect(result()).toBeTruthy());
  expect(asked(seen, WORK_OUT)).toBe(1);
  expect(document.activeElement).toBe(button(WORK));

  await userEvent.click(button(SAVE_IT));
  const save = button("Saving…");
  await userEvent.click(save);
  await userEvent.click(save);
  await userEvent.click(button(WORK));
  // Nor is the form closed under a save.
  await userEvent.click(button("Cancel"));
  expect(document.querySelector(".plan-form")).toBeTruthy();
  save.focus();
  saving.open();
  await screen.findByRole("alert");
  expect(asked(seen, SAVE)).toBe(1);
  expect(asked(seen, WORK_OUT)).toBe(1);
  expect(document.activeElement).toBe(button(SAVE_IT));
});

// protects=a result is of the month it was worked out from: with another month chosen it is old, is marked so and cannot be saved, and the mark and the line stay while it is worked out again;
// fails_when=a result of one month can be saved under another, or stands with no mark on it;
// no_claim=nothing of how the mark looks.
test("another month makes the result an old one", async () => {
  const again = held(WORKED);
  let times = 0;
  const { seen } = stub({
    [WORK_OUT]: () => {
      times += 1;
      return times === 1 ? WORKED() : again.answer();
    },
  });
  renderPage(MANAGER);
  await readyToSave();
  expect(screen.queryByText(OLD)).toBeNull();
  await userEvent.selectOptions(
    field("The closed month it starts from"),
    "2025-11",
  );
  expect(button(SAVE_IT).disabled).toBe(true);
  const sheet = document.querySelector(".plan-sheet");
  expect(sheet?.firstElementChild?.textContent).toBe(OLD);
  expect(sheet?.classList.contains("plan-old")).toBe(true);

  await workOut();
  expect(screen.getByRole("status").textContent).toBe(
    "The form has changed. Work it out again.",
  );
  expect(screen.getByText(OLD)).toBeTruthy();
  again.open();
  await waitFor(() => expect(button(SAVE_IT).disabled).toBe(false));
  expect(screen.queryByText(OLD)).toBeNull();
  expect(asked(seen, SAVE)).toBe(0);
});

// protects=a connection that drops on a save is told as not known; and once the name or the form is another, the page no longer says that a press saves nothing twice, but that it would save another plan, with the way to the list, also after it is worked out again;
// fails_when=a dropped connection reads as not saved, or the promise stands beside a plan with another name;
// no_claim=whether the first save went through is the server's.
test("after a dropped save another name is said to be another plan", async () => {
  stub({ [SAVE]: () => Promise.reject(new TypeError("dropped")) });
  renderPage(MANAGER);
  await readyToSave();
  await userEvent.click(button(SAVE_IT));
  const same =
    "No answer came, so it is not known whether the plan was saved. Press the button again: the same plan is not saved twice.";
  const other =
    "No answer came to the last save, so it is not known whether that plan was saved. The form has changed since, so the button would save another plan, and a plan cannot be deleted. Look in the list of plans first.";
  const said = () => screen.getByRole("alert").textContent;
  await screen.findByRole("alert");
  expect(said()).toBe(same);
  await type("Name of the plan", "The roof 2");
  expect(said()).toBe(other);
  const link = screen.getByRole("link", { name: /^Look in the list/ });
  expect(link.getAttribute("href")).toBe(LIST_PAGE);
  expect(link.getAttribute("target")).toBe("_blank");
  await type("Name of the plan", "The roof");
  expect(said()).toBe(same);
  await type("The floor (optional)", "5,000");
  await workOut();
  await waitFor(() => expect(button(SAVE_IT).disabled).toBe(false));
  expect(said()).toBe(other);
});

// protects=what follows a save: the list is read again, the keyboard is at the plan's name, and the same plan saved once more has a key of its own, so that it is the next version;
// fails_when=the list lacks the plan, the keyboard falls to the page, or the second save repeats the first one's key and gives the old plan;
// no_claim=the version is the server's.
test("after a save the list is new, and the same plan can be saved again", async () => {
  const { seen, calls } = stub({ [SAVE]: SAVED });
  renderPage(MANAGER);
  await screen.findByText("No reserve plan is saved.");
  for (const time of [1, 2]) {
    const before = asked(seen, PLANS);
    await readyToSave();
    await userEvent.click(button(SAVE_IT));
    const name = await screen.findByRole("heading", {
      level: 2,
      name: "The roof in 2029",
    });
    await waitFor(() => expect(document.activeElement).toBe(name));
    await waitFor(() =>
      expect(asked(seen, PLANS), `save ${time}`).toBeGreaterThan(before),
    );
    await userEvent.click(screen.getByRole("link", { name: "Close" }));
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { level: 1, name: "Reserve plan" }),
    );
  }
  const [first, second] = await savesOf(calls);
  expect(second.payload).toEqual(first.payload);
  expect(second.idempotency_key).not.toBe(first.idempotency_key);
});

// protects=a save that answers after the person has left the page does not bring them back, and the list is read anew when they return;
// fails_when=the answer opens the plan over what they are doing, or the list from before the save is still taken for the newest;
// no_claim=nothing.
test("a save that answers late takes nobody from another page", async () => {
  const late = held(SAVED);
  const { seen } = stub({ [SAVE]: late.answer });
  renderPage(MANAGER);
  await readyToSave();
  await userEvent.click(button(SAVE_IT));
  await userEvent.click(screen.getByRole("link", { name: "Elsewhere" }));
  late.open();
  // The list that was read is known to be old, for when they come back.
  await waitFor(() =>
    expect(
      queryClient.getQueryState(plansKey(ASSOCIATION.id))?.isInvalidated,
    ).toBe(true),
  );
  expect(asked(seen, SAVE)).toBe(1);
  expect(address()).toBe("/elsewhere");
});

// protects=a name that is pasted too long is kept whole, is said beside its field at once, and is neither sent nor saved;
// fails_when=it is cut without a word, or goes to the server;
// no_claim=nothing.
test("a name that is too long is kept and said", async () => {
  const { seen } = stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  const what = field("What", part("Thing 1"));
  await userEvent.clear(what);
  await userEvent.click(what);
  await userEvent.paste("R".repeat(90));
  expect(what.value).toHaveLength(90);
  const said = screen.getByText("Use at most 80 characters. This has 90.");
  expect(what.getAttribute("aria-describedby")).toBe(said.id);
  await workOut();
  expect(asked(seen, WORK_OUT)).toBe(0);
  await type("What", "Roofing", part("Thing 1"));
  await workOut();
  await waitFor(() => expect(result()).toBeTruthy());
  const name = field("Name of the plan");
  await userEvent.click(name);
  await userEvent.paste("N".repeat(101));
  expect(name.value).toHaveLength(101);
  screen.getByText("Use at most 100 characters. This has 101.");
  expect(button(SAVE_IT).disabled).toBe(true);
});

// protects=with the thing asked about taken away the question is asked again;
// fails_when=it moves to another thing by itself, or a removal of another thing clears it;
// no_claim=nothing.
test("removing the thing asked about asks again", async () => {
  const { seen } = stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  for (const [place, name] of [
    [2, "Painting"],
    [3, "Paving"],
  ] as const) {
    await userEvent.click(button("Add another"));
    await type("What", name, part(`Thing ${place}`));
  }
  const question = field("The thing the question is about");
  const chosen = () =>
    (question as unknown as HTMLSelectElement).selectedOptions[0]?.textContent;
  await userEvent.selectOptions(question, "Paving");
  await userEvent.click(button("Remove Painting"));
  expect(chosen()).toBe("Paving");
  await userEvent.click(button("Remove Paving"));
  expect(chosen()).toBe("Choose one");
  await workOut();
  expect(asked(seen, WORK_OUT)).toBe(0);
  expect(document.activeElement).toBe(question);
  screen.getByText("Choose the thing the question is about.");
  await userEvent.selectOptions(question, "Roofing");
  await workOut();
  await waitFor(() => expect(asked(seen, WORK_OUT)).toBe(1));
});

// protects=criterion 28 and look rule 14: the form opens in place with the keyboard in its first field, every box empty, no box saying what to put in a rate, and nothing chosen; and closed again it gives the keyboard back;
// fails_when=a rate opens with a figure or a placeholder, a box suggests one, an option or a choice is made, or the keyboard is lost;
// no_claim=nothing.
test("the form opens with nothing filled in or suggested", async () => {
  stub();
  renderPage(MANAGER);
  await openForm();
  expect(document.activeElement).toBe(field("The closed month it starts from"));
  const boxes = Array.from(
    document.querySelectorAll<HTMLInputElement>(
      '.plan-make input[type="text"]',
    ),
  );
  expect(boxes.length).toBeGreaterThan(8);
  for (const box of boxes) {
    expect(box.value, box.id).toBe("");
    expect(box.placeholder, box.id).toBe("");
    expect(box.getAttribute("list"), box.id).toBeNull();
  }
  for (const name of RATES) {
    expect(field(name).getAttribute("aria-describedby"), name).toBeNull();
  }
  expect(document.querySelector("input:checked")).toBeNull();
  expect(
    screen.getByText(
      "The product suggests no rates. The board decides them, with whoever advises it.",
    ),
  ).toBeTruthy();
  await userEvent.click(button("Cancel"));
  expect(document.activeElement).toBe(button("Make a plan"));
});

// protects=criterion 28: nothing is sent while a rate is empty or is no percent, each is said beside its own field, and the keyboard goes to the first;
// fails_when=the form is sent, a rate left empty counts as 0, or what is wrong is not tied to its field;
// no_claim=nothing.
test("nothing is sent while a rate is empty or no percent", async () => {
  const { seen } = stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await type("Interest the bank pays in a year, percent", "");
  await type("Yearly rise in costs, percent", "2.255");
  await workOut();
  expect(asked(seen, WORK_OUT)).toBe(0);
  for (const name of RATES.slice(1)) {
    const box = field(name);
    expect(box.getAttribute("aria-invalid")).toBe("true");
    expect(
      document.getElementById(box.getAttribute("aria-describedby") ?? "")
        ?.textContent,
    ).toBe("Enter a percent from 0 to 20, with at most two decimals.");
  }
  expect(document.activeElement).toBe(field(RATES[1] ?? ""));
  expect(field(RATES[2] ?? "").value).toBe("2.255");
});

// protects=what is worked out is what was typed, asked for without a name, and what comes back stands under the form;
// fails_when=another body is sent, a name is asked for, or no result is drawn;
// no_claim=the answer is stubbed.
test("a filled form is worked out and its plan drawn", async () => {
  const { calls } = stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await workOut();
  await waitFor(() => expect(result()).toBeTruthy());
  const sent = calls.find((call) => call.url.endsWith("/work-out"));
  expect(await sent?.json()).toEqual(FILLED_IN);
  expect(screen.getByRole("status").textContent).toBe(
    "Worked out. The plan is below.",
  );
});

// protects=criterion 30: the plan is saved only under a name and only as it was worked out; a changed name makes nothing old, any other change does until it is worked out again;
// fails_when=the button is on with no name or after a change, a changed name turns it off, or what is saved is not what was worked out;
// no_claim=the answer is stubbed.
test("a plan is saved under a name, as it was worked out", async () => {
  const { calls, seen } = stub({
    [SAVE]: () =>
      json(200, {
        status: "executed",
        result: { reserve_plan_id: example().id, version: 1 },
      }),
  });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await type("Name of the plan", "The roof");
  expect(button(SAVE_IT).disabled).toBe(true);
  await workOut();
  await waitFor(() => expect(button(SAVE_IT).disabled).toBe(false));
  await type("Name of the plan", "  ");
  expect(button(SAVE_IT).disabled).toBe(true);
  await type("Name of the plan", " The roof in 2029 ");
  expect(button(SAVE_IT).disabled).toBe(false);

  await type("The floor (optional)", "5,000");
  expect(button(SAVE_IT).disabled).toBe(true);
  expect(screen.getByRole("status").textContent).toBe(
    "The form has changed. Work it out again.",
  );
  expect(result()).toBeTruthy();
  await type("The floor (optional)", "");
  expect(button(SAVE_IT).disabled).toBe(false);

  await userEvent.click(button(SAVE_IT));
  await waitFor(() => expect(address()).toBe(PLAN_PAGE));
  const sent = calls.find((call) => call.url.endsWith("save_reserve_plan"));
  const body = await sent?.json();
  expect(body.payload).toEqual({
    association_id: ASSOCIATION.id,
    name: "The roof in 2029",
    ...FILLED_IN,
  });
  expect(asked(seen, WORK_OUT)).toBe(1);
  expect(
    await screen.findByRole("heading", { level: 2, name: "The roof in 2029" }),
  ).toBeTruthy();
});

// protects=what was typed is kept through a refusal, which stands beside the field it is about with the keyboard there, and goes once the form holds another plan;
// fails_when=a box is emptied, the refusal stands elsewhere or names no thing, the keyboard is lost, or it stays after a change;
// no_claim=the refusal is stubbed.
test("a refusal stands beside its field and keeps what was typed", async () => {
  stub({
    [WORK_OUT]: () =>
      json(422, { detail: "component_before_start", about: "components.0" }),
  });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await type("Year", "2024", part("Thing 1"));
  await workOut();
  const text =
    "Roofing is due before the plan starts. Enter the year it will be done.";
  await screen.findByText(text);
  const box = field("Year", part("Thing 1"));
  expect(document.activeElement).toBe(box);
  expect(box.value).toBe("2024");
  expect(box.getAttribute("aria-describedby")).toBe(screen.getByText(text).id);
  expect(field("Cost", part("Thing 1")).value).toBe("67,354.40");
  expect(field(RATES[1] ?? "").value).toBe("1.5");
  expect(result()).toBeNull();
  await type("Year", "2029", part("Thing 1"));
  expect(screen.queryByText(text)).toBeNull();
});

// protects=what was typed is kept where no answer comes and where the server refuses the shape of it, and each is said;
// fails_when=a box is emptied, or a failure is silent or reads as a rule's refusal;
// no_claim=the failures are stubbed.
test.each([
  ["no answer", 500, "No answer came. What you typed is kept. Try again."],
  [
    "a body that is not taken",
    422,
    "The server did not take what the form holds. What you typed is kept.",
  ],
  [
    "another refusal",
    404,
    "The plan could not be worked out. What you typed is kept.",
  ],
])("what was typed is kept: %s", async (_, status, sentence) => {
  stub({
    [WORK_OUT]: () =>
      json(status, status === 422 ? { detail: [{ msg: "x" }] } : {}),
  });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await workOut();
  expect((await screen.findByRole("alert")).textContent).toBe(sentence);
  expect(field("What", part("Thing 1")).value).toBe("Roofing");
  expect(field("Billed for reserves in a whole year").value).toBe("14,436.00");
  expect(field("The last year to show").value).toBe("2035");
});

// protects=a save that gets no answer says that it is not known, keeps everything, and sent again has the same key, so that the plan is not saved twice; and a role that may not is told so;
// fails_when=the second press sends another key, the name or the result is lost, or the page says that nothing was saved;
// no_claim=that one key saves once is the server's.
test("a save without an answer is sent again under the same key", async () => {
  let status = 500;
  const { calls } = stub({
    [SAVE]: () => json(status, status === 500 ? {} : { error_code: "x" }),
  });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await type("Name of the plan", "The roof");
  await workOut();
  await waitFor(() => expect(button(SAVE_IT).disabled).toBe(false));
  await userEvent.click(button(SAVE_IT));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "No answer came, so it is not known whether the plan was saved. Press the button again: the same plan is not saved twice.",
  );
  status = 403;
  await userEvent.click(button(SAVE_IT));
  await screen.findByText("Your role cannot do this.");
  const keys = (await savesOf(calls)).map((save) => save.idempotency_key);
  expect(keys).toHaveLength(2);
  expect(keys[0]).toBe(keys[1]);
  expect(field("Name of the plan").value).toBe("The roof");
  expect(result()).toBeTruthy();
  expect(address()).toBe(LIST_PAGE);
});

// protects=criterion 33: a source asks which year's dollars its cost is in, with neither chosen; the form is not sent until one is; and another section clears it;
// fails_when=one is chosen for the person, the form is sent with neither, the choice is carried over to another section, or a section out of force is offered;
// no_claim=nothing.
test("a source asks which year's dollars, with nothing chosen", async () => {
  const { seen } = stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  const thing = part("Thing 1");
  const source = field("Source of the cost", thing);
  expect(within(source).queryByText(/Out of force/)).toBeNull();
  await userEvent.selectOptions(
    source,
    within(source).getByRole("option", { name: /^Section 2, Roofing/ }),
  );
  const choice = part("Which year's dollars the cost is in");
  const both = () => within(choice).getAllByRole("radio") as HTMLInputElement[];
  expect(both().map((one) => one.checked)).toEqual([false, false]);
  await workOut();
  expect(asked(seen, WORK_OUT)).toBe(0);
  expect(document.activeElement).toBe(both()[0]);
  await userEvent.click(field("The source does not say"));
  expect(both().map((one) => one.checked)).toEqual([false, true]);
  await userEvent.selectOptions(
    source,
    within(source).getByRole("option", { name: /^Section 3, Painting/ }),
  );
  expect(both().map((one) => one.checked)).toEqual([false, false]);
});

// protects=what the study says stands beside the things as the document's own words, of the newest study alone, and the budget's figure goes into its box only by a press;
// fails_when=an older study is read, a section is cut or left out, a sentence is added to it, or the box is filled by itself;
// no_claim=nothing.
test("the study's words and the budget's figure stand beside the boxes", async () => {
  stub();
  renderPage(MANAGER);
  await openForm();
  const study = screen.getByRole("region", {
    name: "What the study on file says",
  });
  expect(
    Array.from(study.querySelectorAll(".plan-section-words")).map(
      (one) => one.textContent,
    ),
  ).toEqual(
    example()
      .sources.slice(0, 3)
      .map((source) => source.body),
  );
  const box = field("Billed for reserves in a whole year");
  expect(screen.getByText(/The 2026 budget gives \$14,436\.00\./)).toBeTruthy();
  expect(box.value).toBe("");
  await userEvent.click(button("Use this"));
  expect(box.value).toBe("14,436.00");
});

// protects=another month is asked for by its own reading, with everything typed kept;
// fails_when=the start is not read again, or a box is emptied;
// no_claim=nothing.
test("another month reads its own start and keeps what was typed", async () => {
  const { seen } = stub({
    [`GET ${START_PATH}`]: (request) =>
      json(
        200,
        request.url.includes("2025-11")
          ? startReading({
              start: {
                ...example().plan.start,
                as_of: "2025-11-30",
                balance_cents: 100,
              },
            })
          : startReading(),
      ),
  });
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await userEvent.selectOptions(
    field("The closed month it starts from"),
    "2025-11",
  );
  await screen.findByText(
    /^On November 30, 2025 the reserve fund held \$1\.00:/,
  );
  expect(asked(seen, `GET ${START_PATH}?period=2025-11`)).toBe(1);
  expect(field("The last year to show").value).toBe("2035");
  expect(field("What", part("Thing 1")).value).toBe("Roofing");
});

// protects=things are added and taken away with the keyboard kept, and each option shows its own fields with neither amount chosen;
// fails_when=another row is removed, a box of the rest is emptied, or an option opens with the least chosen;
// no_claim=nothing.
test("things are added and removed, and an option opens its own fields", async () => {
  stub();
  renderPage(MANAGER);
  await openForm();
  await fillIn();
  await userEvent.click(button("Add another"));
  expect(document.activeElement).toBe(field("What", part("Thing 2")));
  await type("What", "Painting", part("Thing 2"));
  await userEvent.click(button("Remove Roofing"));
  expect(field("What", part("Thing 1")).value).toBe("Painting");
  expect(screen.queryByRole("group", { name: "Thing 2" })).toBeNull();
  expect(document.activeElement).toBe(button("Add another"));

  await userEvent.click(screen.getByRole("checkbox", { name: "Raise dues" }));
  expect(document.querySelector('input[type="radio"]:checked')).toBeNull();
  expect(
    within(field("The first year of the raise"))
      .getAllByRole("option")
      .slice(0, 2)
      .map((one) => one.textContent),
  ).toEqual(["Choose one", "2026"]);
  expect(screen.queryByLabelText("The raise in a whole year")).toBeNull();
  await userEvent.click(field("An amount"));
  expect(field("The raise in a whole year").value).toBe("");
});
