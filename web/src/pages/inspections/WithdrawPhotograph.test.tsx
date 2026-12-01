// The form that withdraws a photograph
// (docs/specs/m4-7-1-inspections.md, "A photograph", criteria 8 and 21):
// when its button is offered, its one field and its sentence, what it
// sends and under which key, that the pane closes once the photograph was
// withdrawn, its refusals, and what it does after a call with no answer.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { json, stubFetch } from "../../test/helpers";
import {
  address,
  carriedOut,
  drawRound,
  goBack,
  LIST_ROUTE,
  lost,
  PHOTOGRAPH_0043,
  photograph,
  photographRoute,
  photographs,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0043,
  ROW_0044,
  refused,
  sentBodies,
  WITHDRAW_ROUTE,
  waitForBodies,
} from "../../test/inspectionRound";
import { MANAGER, reading } from "../../test/inspections";
import type { Photograph, RoundPhotograph } from "./reading";

// What `keyFor` was asked with and what it gave, in order: the function
// is the real one, and each call of it is kept here beside it.
const keys = vi.hoisted(() => ({
  asked: [] as { scope: unknown; payload: unknown; key: string }[],
}));
vi.mock("../../idempotency", async (original) => {
  const real = await original<typeof import("../../idempotency")>();
  return {
    ...real,
    keyFor: (scope: KeyScope, payload: unknown) => {
      const key = real.keyFor(scope, payload);
      keys.asked.push({ scope, payload, key });
      return key;
    },
  };
});
beforeEach(() => {
  keys.asked.length = 0;
});

type Body =
  components["schemas"]["Command_withdraw_inspection_photograph_Body"];

const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs?state=unfinished&limit=50`;
const PHOTOGRAPH = `GET /api/inspection-photographs/${PHOTOGRAPH_0043}`;
const WITHDRAW = "POST /api/commands/withdraw_inspection_photograph";
const LIST_ADDRESS = `${ROUND_PAGE}?state=unfinished`;
const OPEN_ADDRESS = `${LIST_ADDRESS}&photograph=${PHOTOGRAPH_0043}`;
const SENTENCE =
  "A withdrawn photograph is shown to nobody and cannot be used. It is not deleted.";
const GONE = "This photograph was withdrawn or is not in this round.";
const WHY = "Added to the wrong home.";

/** What the command answers for a photograph that was withdrawn. */
function withdrawn() {
  return carriedOut({
    withdrawal_id: "01960000-0000-7000-8000-000000000550",
  });
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Withdraw" });
}

function whyField(): HTMLTextAreaElement {
  return screen.getByLabelText("Why") as HTMLTextAreaElement;
}

function theForm(): HTMLFormElement {
  return document.querySelector("form") as HTMLFormElement;
}

function press() {
  return userEvent.click(
    screen.getByRole("button", { name: "Withdraw photograph" }),
  );
}

/** The labels of the homes the table lists. */
function listedHomes(): (string | null)[] {
  return within(screen.getByRole("table", { name: "Round of Feb 12, 2025" }))
    .getAllByRole("link")
    .map((link) => link.textContent);
}

/** Routes for a round of two photographs, one of which is open. */
function routes(
  withdraw: (request: Request) => Response | Promise<Response>,
  shown: () => Response = () => json(200, photograph()),
  rows: () => RoundPhotograph[] = () => [ROW_0043, ROW_0044],
) {
  return {
    [LIST_ROUTE]: () => json(200, photographs(rows())),
    [photographRoute(PHOTOGRAPH_0043)]: shown,
    [WITHDRAW_ROUTE]: withdraw,
  };
}

/** The view with the photograph of home 0043 open, and its pane drawn. */
async function drawOpen(
  stubbed: ReturnType<typeof routes>,
  given: Parameters<typeof drawRound>[1] = {},
) {
  const fetched = stubFetch(stubbed);
  const props = drawRound(OPEN_ADDRESS, given);
  await screen.findByRole("img");
  return { fetched, props };
}

// protects=the spec's three conditions for the button: Withdraw is offered where the photograph's reading says it may be withdrawn, where this copy takes photographs in, and to a person who may act; a photograph that holds a finding or is named by a notice or a closing is in use and stays, and a hosted copy takes no withdrawal (M4-7-1 criterion 8);
// fails_when=Withdraw is offered though `may_withdraw` is false, though `uploads` is false or to a person who may not act, or is not offered where all three hold;
// no_claim=the photograph's reading and the page's are stubbed; that `may_withdraw` is false for a photograph in use, and that the server refuses the command on a copy with uploads off, are the server's tests'. An accountant and a read-only member are held by `Round.test.tsx`.
test.each([
  ["it may be withdrawn, uploads are on and the person may act", {}, {}, true],
  [
    "the photograph is in use",
    { may_withdraw: false } satisfies Partial<Photograph>,
    {},
    false,
  ],
  ["uploads are off", {}, { reading: reading({ uploads: false }) }, false],
  ["the person may not act", {}, { mayAct: false }, false],
])(
  "whether Withdraw is offered where %s",
  async (_what, shown, given, offered) => {
    await drawOpen(
      routes(
        () => withdrawn(),
        () => json(200, photograph(shown)),
      ),
      given,
    );
    expect(screen.queryByRole("button", { name: "Withdraw" }) !== null).toBe(
      offered,
    );
  },
);

// protects=M4-7-1 criterion 21 and look rule 14: the form that withdraws a photograph stands behind its button in the pane, with one field, Why, of 1 to 300 characters, the sentence that says what a withdrawal does and that nothing is deleted, and Withdraw photograph and Cancel; the keyboard's place goes to the field when it opens and back to the button when it closes; Cancel closes it and sends nothing; and a form with no reason sends nothing;
// fails_when=the form is open when the pane opens, the button stays while it is open, the field has another name, is not required or takes more than 300 characters, the sentence is missing or worded otherwise, the buttons are worded otherwise, the keyboard's place is not on Why on opening or not on the button on closing, Cancel sends a command or keeps what was typed, or a press with no reason sends a command;
// no_claim=the readings are stubbed; jsdom lays nothing out.
test("Withdraw opens a form with Why and the sentence, which closes on Cancel and returns the keyboard's place", async () => {
  const { fetched } = await drawOpen(routes(() => withdrawn()));
  expect(document.querySelector("form")).toBeNull();

  await userEvent.click(opener());
  const form = theForm();
  expect(form.className).toBe("inspection-form");
  expect(form.closest(".inspection-pane")).not.toBeNull();
  expect(screen.queryByRole("button", { name: "Withdraw" })).toBeNull();
  expect(document.activeElement).toBe(whyField());
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(["Why"]);
  expect([
    whyField().tagName,
    whyField().required,
    whyField().maxLength,
    whyField().value,
  ]).toEqual(["TEXTAREA", true, 300, ""]);
  // The sentence, between the field and the buttons.
  expect(
    Array.from(form.querySelectorAll("p")).map((line) => [
      line.className,
      line.textContent,
    ]),
  ).toEqual([["inspection-note", SENTENCE]]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Withdraw photograph", "Cancel"]);

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  await userEvent.type(whyField(), WHY);
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  await userEvent.click(opener());
  expect(whyField().value).toBe("");
  expect(document.activeElement).toBe(whyField());

  // A press with no reason sends nothing, and the form stays.
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();
  // The pane is still open, at its address.
  expect(address()).toBe(OPEN_ADDRESS);
});

// protects=the spec's command and what follows it: Withdraw photograph sends `withdraw_inspection_photograph` with the photograph and the reason, and nothing else, under the key `keyFor` gives the person signed in, the command and the photograph; after it the round's list is read again and the pane closes: the address loses its photograph and keeps the choice of the filter, the withdrawn photograph is not asked for again, and the browser's Back does not lead to it; a reason is sent as it was typed;
// fails_when=the payload holds another name or another photograph, the reason is cut, trimmed or changed, the key is asked for another person, another command or another row, the pane stays open after the withdrawal, the address keeps the photograph or loses the filter's choice, the list is not asked again or still shows the photograph, the photograph's own reading is asked again, the page's reading is not, what waits is said to have changed, or Back opens the withdrawn photograph;
// no_claim=the command and the readings are stubbed, and the list answers without the photograph once the command was sent. Once the pane has closed its button is gone with it, so the keyboard's place has no button to return to: that is this part's reading of look rule 14 for this one form, and it is said in the notes.
test("Withdraw photograph sends the photograph and the reason, and then the list is read again and the pane closes", async () => {
  // With a space before it and one after it: what is sent is what was
  // typed, to the character.
  const TYPED = ' Wrong home: <b>0044</b> & not "0043". ';
  let gone = false;
  const fetched = stubFetch(
    routes(
      () => {
        gone = true;
        return withdrawn();
      },
      () =>
        gone ? json(404, { detail: "Not found" }) : json(200, photograph()),
      () => (gone ? [ROW_0044] : [ROW_0043, ROW_0044]),
    ),
  );
  // From the list, so that Back has an address to return to.
  const props = drawRound(LIST_ADDRESS);
  const table = await screen.findByRole("table", {
    name: "Round of Feb 12, 2025",
  });
  await userEvent.click(within(table).getByRole("link", { name: "0043" }));
  await screen.findByRole("img");
  expect(address()).toBe(OPEN_ADDRESS);

  await userEvent.click(opener());
  await userEvent.type(whyField(), TYPED);
  // What was typed is text in its field, and no element of the page.
  expect(whyField().value).toBe(TYPED);
  expect(document.querySelector("b")).toBeNull();
  await press();

  // The pane closes, and the list no longer holds the photograph.
  await waitFor(() => expect(listedHomes()).toEqual(["0044"]));
  expect(document.querySelector(".inspection-pane")).toBeNull();
  expect(document.querySelector("form")).toBeNull();
  expect(address()).toBe(LIST_ADDRESS);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    photograph_id: PHOTOGRAPH_0043,
    why: TYPED,
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(keys.asked).toEqual([
    {
      scope: {
        userId: MANAGER.id,
        command: "withdraw_inspection_photograph",
        rowId: PHOTOGRAPH_0043,
      },
      payload: bodies[0]?.payload,
      key: bodies[0]?.idempotency_key,
    },
  ]);
  expect(bodies[0]?.idempotency_key).toBeTruthy();
  // The list, the photograph, the command, and the list again: the
  // withdrawn photograph is not asked for a second time.
  expect(fetched.seen()).toEqual([LIST, PHOTOGRAPH, WITHDRAW, LIST]);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  // A photograph that could be withdrawn held no finding: nothing that
  // waits has changed.
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(screen.queryByRole("alert")).toBeNull();

  // Back does not lead to the photograph that was withdrawn: the address
  // that held it was not kept.
  await goBack();
  expect(address()).toBe(LIST_ADDRESS);
  expect(document.querySelector(".inspection-pane")).toBeNull();
  expect(fetched.seen()).toEqual([LIST, PHOTOGRAPH, WITHDRAW, LIST]);
});

// protects=the spec's rule of a command's key for this form: a press sent twice is one call, which the server answers with what the first did, and another reason is another call;
// fails_when=an unchanged form pressed again goes out under a new key, so that a withdrawal whose answer was lost is refused as already withdrawn where it should be answered as done; a changed reason goes out under the key of the one before, so that the server refuses it as a key used for another payload; or the key is asked for another row than the photograph;
// no_claim=the command is stubbed and refuses every call, so that the form stays; the keys are compared with each other and held to what `keyFor` gave for the scope written out. That a key is a UUID is `idempotency.test.ts`'s.
test("the same reason pressed again goes out under the same key, and another under another", async () => {
  const { fetched } = await drawOpen(routes(() => refused(409, "in_use")));
  await userEvent.click(opener());
  await userEvent.type(whyField(), WHY);
  await press();
  await screen.findByRole("alert");
  await press();
  await waitForBodies(fetched.calls, 2);
  await userEvent.type(whyField(), " Twice.");
  await press();
  await waitForBodies(fetched.calls, 3);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => body.payload.why)).toEqual([
    WHY,
    WHY,
    `${WHY} Twice.`,
  ]);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  expect(sentKeys[2]).toBeTruthy();
  expect(sentKeys[2]).not.toBe(sentKeys[0]);
  const scope = {
    userId: MANAGER.id,
    command: "withdraw_inspection_photograph",
    rowId: PHOTOGRAPH_0043,
  };
  expect(keys.asked.map((one) => one.scope)).toEqual([scope, scope, scope]);
  expect(keys.asked.map((one) => one.key)).toEqual(sentKeys);
});

// protects=M4-7-1 criterion 21: every refusal this form can meet is an alert in the form, in the spec's words: that photographs cannot be withdrawn on this copy, that the photograph holds a finding or is named by a notice or a closing and stays, that it was withdrawn already, that the role cannot do this for a 403, and that it could not be saved for anything else; the form stays as it was and the pane stays open; and what a person typed stays text;
// fails_when=a refusal closes the form or the pane, empties the field, shows a code, shows another code's sentence, is no alert, stands outside the form, leaves a button disabled, a reading is asked again after a refusal, or a `<b>` a person typed becomes an element of the page;
// no_claim=the command is stubbed with one refusal at a time; the table of every code's words is `refusals.test.ts`'s, and that the server refuses with these codes is the server's tests'.
test.each([
  [
    409,
    "uploads_off",
    "Photographs cannot be added or withdrawn on this copy.",
  ],
  [
    409,
    "in_use",
    "This photograph holds a finding, is named by a notice or a closing, or has a proposal waiting, and stays.",
  ],
  [409, "already_withdrawn", "This photograph was withdrawn."],
  [409, "withdrawn", "This photograph was withdrawn."],
  [403, "role_not_allowed", "Your role cannot do this."],
  [409, "something_new", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const TYPED = "<b>Wrong</b> home.";
  const { fetched, props } = await drawOpen(
    routes(() => refused(status, code)),
  );
  await userEvent.click(opener());
  await userEvent.type(whyField(), TYPED);
  await press();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  expect(theForm().contains(alert)).toBe(true);
  // The form is as it was, with what was typed as text, and its buttons
  // can be pressed again.
  expect(whyField().value).toBe(TYPED);
  expect(document.querySelector("b")).toBeNull();
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  // The pane is open, and nothing was read again.
  expect(address()).toBe(OPEN_ADDRESS);
  expect(fetched.seen().slice(2)).toEqual([WITHDRAW]);
  expect(props.readAgain).not.toHaveBeenCalled();
  // Cancel closes it, and the next opening says nothing of the last.
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await userEvent.click(opener());
  expect(screen.queryByRole("alert")).toBeNull();
});

/** A promise a test settles when it chooses to. */
function gate() {
  let open: (answered: boolean) => void = () => {};
  const promise = new Promise<boolean>((resolve) => {
    open = resolve;
  });
  return { promise, open };
}

// protects=Bills page rule 5, as this page keeps it: after a call with no answer nothing more is sent until the page's reading has been asked again; while that reading is on its way neither button of the form can be pressed and a second press sends nothing; the list and the photograph are then read again too, the form says that the result is not known, and the same press goes out under the same key, so that the server answers a withdrawal it did carry out as done;
// fails_when=after a call with no answer the pane closes as if the photograph were withdrawn, the form says that it was refused, lets a second command out before the reading was answered, asks no reading, does not read the list or the photograph again, or sends the next press under a new key;
// no_claim=the lost answer is a fetch that rejects; the page's reading is a function of the test that answers when the test lets it; the photograph is read again as it was, as it stands where the command was not carried out.
test("after a call with no answer nothing more is sent until the reading has been asked again, and the same press keeps its key", async () => {
  let answers = false;
  const asked = gate();
  const { fetched, props } = await drawOpen(
    routes(() => (answers ? withdrawn() : lost())),
    { readAgain: vi.fn(() => asked.promise) },
  );
  await userEvent.click(opener());
  await userEvent.type(whyField(), WHY);
  await press();
  await waitFor(() => expect(props.readAgain).toHaveBeenCalledTimes(1));

  // The reading is on its way: nothing can be pressed, and a press that
  // reaches the form all the same sends nothing.
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(true);
  }
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen().slice(2)).toEqual([WITHDRAW]);
  expect(screen.queryByRole("alert")).toBeNull();

  // The reading was answered: the list and the photograph are read
  // again, and the form says what is known. The pane is still open.
  asked.open(true);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(fetched.seen().slice(2)).toEqual([WITHDRAW, LIST, PHOTOGRAPH]);
  expect(address()).toBe(OPEN_ADDRESS);
  expect(whyField().value).toBe(WHY);

  // The same press, under the same key: the server answers what it did.
  answers = true;
  await press();
  await waitFor(() => expect(address()).toBe(LIST_ADDRESS));
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(2);
  expect(bodies[1]).toEqual(bodies[0]);
});

// protects=the same rule where the withdrawal was carried out and only its answer was lost: the photograph's reading, asked again, answers that it is gone, and the pane says so in the form's place, so that the person is not left with a form for a photograph nobody can be shown;
// fails_when=after a lost answer and a photograph that is gone the form is still there to be pressed, the picture is still drawn, or the sentence is missing;
// no_claim=the command is stubbed to lose its answer and the photograph to be gone when it is asked again.
test("after a lost answer, a photograph that is gone when it is read again says so in the pane", async () => {
  let gone = false;
  const { fetched } = await drawOpen(
    routes(
      () => {
        gone = true;
        return lost();
      },
      () =>
        gone ? json(404, { detail: "Not found" }) : json(200, photograph()),
      () => (gone ? [ROW_0044] : [ROW_0043, ROW_0044]),
    ),
  );
  await userEvent.click(opener());
  await userEvent.type(whyField(), WHY);
  await press();
  expect(await screen.findByText(GONE)).toBeTruthy();
  expect(document.querySelector("form")).toBeNull();
  expect(document.querySelector("img")).toBeNull();
  expect(listedHomes()).toEqual(["0044"]);
  expect(fetched.seen().slice(2)).toEqual([WITHDRAW, LIST, PHOTOGRAPH]);
});
