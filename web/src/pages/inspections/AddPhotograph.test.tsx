// The form that adds a photograph to a round
// (docs/specs/m4-7-1-inspections.md, "A round" and "Where the bytes
// travel", criterion 21): its fields behind the button, what it sends and
// under which key, the file it refuses before anything is sent, its
// refusals, and what it does after a call with no answer.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../../api/schema";
import { json, renderAt, stubFetch } from "../../test/helpers";
import {
  ADD_ROUTE,
  carriedOut,
  drawRound,
  HOME_0043,
  HOME_0044,
  HOMES,
  HOMES_ROUTE,
  LIST_ROUTE,
  lost,
  photographs,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0043,
  refused,
  sentBodies,
  waitForBodies,
} from "../../test/inspectionRound";
import {
  ASSOCIATION_ID,
  MANAGER,
  READING_ROUTE,
  reading,
  signedInAs,
} from "../../test/inspections";
import { Inspections } from "../Inspections";
import type { RoundPhotograph } from "./reading";

// The keys this form's own key is made by, in the order they were made:
// `made-1`, `made-2` and so on. `keyFor` stays the real one; this form
// does not ask it.
const made = vi.hoisted(() => ({ count: 0 }));
vi.mock("../../idempotency", async (original) => {
  const real = await original<typeof import("../../idempotency")>();
  return {
    ...real,
    randomKey: () => {
      made.count += 1;
      return `made-${made.count}`;
    },
  };
});
beforeEach(() => {
  made.count = 0;
});

type Body = components["schemas"]["InspectionPhotographUploadIn"];

const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs?state=unfinished&limit=50`;
const HOMES_ASKED = `GET /api/associations/${ASSOCIATION_ID}/inspection-homes`;
const ADD = "POST /api/inspection-photographs";
const NEW_PHOTOGRAPH = "01960000-0000-7000-8000-000000000250";

// A PNG's eight-byte signature and three more bytes, written out, and the
// same bytes as standard base64. No picture of a real place.
const BYTES = [137, 80, 78, 71, 13, 10, 26, 10, 0, 251, 255];
const BYTES_BASE64 = "iVBORw0KGgoA+/8=";

/** A file of the bytes written out above. */
function picture(name = "home-0044.png"): File {
  return new File([new Uint8Array(BYTES)], name, { type: "image/png" });
}

/** A file of so many bytes, each of them nothing. */
function fileOf(bytes: number): File {
  return new File([new Uint8Array(bytes)], "large.png", { type: "image/png" });
}

/** What the endpoint answers for a photograph that was added. */
function added() {
  return carriedOut({
    photograph_id: NEW_PHOTOGRAPH,
    content_type: "image/png",
    width: 800,
    height: 600,
  });
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Add a photograph" });
}

function homeField(): HTMLSelectElement {
  return screen.getByLabelText("Home") as HTMLSelectElement;
}

function fileField(): HTMLInputElement {
  return screen.getByLabelText("File") as HTMLInputElement;
}

function theForm(): HTMLFormElement {
  return document.querySelector("form") as HTMLFormElement;
}

/** Opens the form and waits for the homes to arrive. */
async function openForm() {
  await userEvent.click(opener());
  await waitFor(() => expect(homeField().options).toHaveLength(4));
}

/** Chooses a home by its label and a file. */
async function fill(home: string, file: File) {
  await userEvent.selectOptions(homeField(), home);
  fireEvent.change(fileField(), { target: { files: [file] } });
}

/**
 * Presses Add. jsdom keeps the file a test gives a field apart from the
 * files its own check of a required field reads, so it stops a click on
 * the button as if no file were chosen, which no browser does. The form
 * is therefore submitted as its button submits it, once the button was
 * seen to be the form's own, of the kind that submits, and not disabled.
 */
function press() {
  const button = screen.getByRole("button", {
    name: "Add",
  }) as HTMLButtonElement;
  expect([button.type, button.disabled]).toEqual(["submit", false]);
  expect(button.form).toBe(theForm());
  fireEvent.submit(theForm());
}

/** The labels of the homes the table lists. */
function listedHomes(): (string | null)[] {
  return within(screen.getByRole("table", { name: "Round of Feb 12, 2025" }))
    .getAllByRole("link")
    .map((link) => link.textContent);
}

/** Routes for a round with one photograph and the three homes. */
function routes(add: (request: Request) => Response | Promise<Response>) {
  return {
    [LIST_ROUTE]: () => json(200, photographs([ROW_0043])),
    [HOMES_ROUTE]: () => json(200, { items: HOMES }),
    [ADD_ROUTE]: add,
  };
}

// protects=M4-7-1 criterion 21 and look rule 14: the form that adds a photograph stands behind its button and opens in place, under the row of the filter and above the list; it holds Home, the association's homes by label with their streets, asked when the form opens, and File, one PNG file, and Add and Cancel; the keyboard's place goes to the first field when it opens and back to the button when it closes; Cancel closes it and sends nothing; and a form with no home or no file sends nothing;
// fails_when=the form is open when the view opens, the button stays while the form is open or the filter goes with it, the form stands elsewhere than between the row of the tools and the list, a field has another name, the homes are asked before the form opens or not again when it opens again, a home is listed without its street or in another order than the reading's, the file's field takes another type than PNG or more than one file, the buttons are worded otherwise, the keyboard's place is not on Home on opening or not on the button on closing, Cancel sends something or keeps the home that was chosen, or a press with no home or no file sends a call;
// no_claim=the homes are stubbed with three; jsdom lays nothing out, so that the form stands in place is read from the page's elements. That a browser offers only PNG files for `accept` is the browser's own.
test("Add a photograph opens a form in place, which asks the homes, and closes on Cancel with the keyboard's place on the button", async () => {
  const fetched = stubFetch(routes(() => added()));
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  // No form is open when the view opens, and the homes were not asked.
  expect(document.querySelector("form")).toBeNull();
  expect(fetched.seen()).toEqual([LIST]);

  await userEvent.click(opener());
  const form = theForm();
  expect(form.className).toBe("inspection-form");
  // In place: the button is gone while the form is open, the filter is
  // not, and the form stands under the row of the tools, above the list.
  expect(screen.queryByRole("button", { name: "Add a photograph" })).toBeNull();
  expect(screen.getByLabelText("Show")).toBeTruthy();
  expect(form.previousElementSibling?.className).toBe("inspection-tools");
  expect(form.nextElementSibling?.className).toBe("inspection-columns");
  // The keyboard's place is in the first field at once.
  expect(document.activeElement).toBe(homeField());

  // Two fields and two buttons.
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(["Home", "File"]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Add", "Cancel"]);
  // The homes, asked when the form opened: by label, with their streets.
  await waitFor(() => expect(homeField().options).toHaveLength(4));
  expect(Array.from(homeField().options).map((option) => option.text)).toEqual([
    "Choose a home",
    "0042, 961 Ashlee Grove",
    "0043, 14 Birch Hollow",
    "0044, 7 Cedar Row",
  ]);
  expect(homeField().value).toBe("");
  expect(homeField().required).toBe(true);
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED]);
  // One PNG file.
  expect([
    fileField().type,
    fileField().accept,
    fileField().required,
    fileField().multiple,
  ]).toEqual(["file", "image/png", true, false]);

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  await userEvent.selectOptions(homeField(), "0044, 7 Cedar Row");
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);

  // Opened again: the homes are asked again, and nothing is chosen.
  await openForm();
  expect(homeField().value).toBe("");
  expect(document.activeElement).toBe(homeField());
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, HOMES_ASKED]);

  // A press with no home, and one with a home and no file, send nothing.
  fireEvent.submit(theForm());
  await userEvent.selectOptions(homeField(), "0044, 7 Cedar Row");
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=what must hold whatever else, and the spec's "Where the bytes travel": the page sends the file's bytes as standard base64 to the one endpoint that takes a file, with the round, the home and a key, and with nothing else: no SHA-256, no type, no name of the file and no `payload` object, so that nothing a request says about a file can be believed and no entry of the audit log can hold a character of one; and after a success the form closes, the keyboard's place returns to the button, and the page's reading and the list are read again, so that the photograph is in the list;
// fails_when=the body holds a fifth name, lacks one of the four, names another round or another home, the bytes are sent in another alphabet, cut or as a text of the file, the call goes to the command's own operation or as a form of parts, the form stays open after it was added, the keyboard's place is not on the button, the list is not asked again, or the page's reading is not;
// no_claim=the endpoint and the readings are stubbed; that the server decodes the text to the same bytes, reads the type and the size from them and stores them is the server's tests'.
test("Add sends the round, the home, a key and the file's bytes as base64, and nothing else; then the list is read again and the form closes", async () => {
  let rows: RoundPhotograph[] = [ROW_0043];
  const fetched = stubFetch({
    [LIST_ROUTE]: () => json(200, photographs(rows)),
    [HOMES_ROUTE]: () => json(200, { items: HOMES }),
    [ADD_ROUTE]: () => {
      rows = [
        ...rows,
        {
          id: NEW_PHOTOGRAPH,
          unit: HOME_0044,
          state: "not_read",
          findings: [],
          reading: null,
          looked_at: false,
        },
      ];
      return added();
    },
  });
  const props = drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await openForm();
  await fill("0044, 7 Cedar Row", picture());
  await press();

  await waitFor(() => expect(listedHomes()).toEqual(["0043", "0044"]));
  const bodies = await sentBodies<Record<string, unknown>>(fetched.calls);
  expect(bodies).toEqual([
    {
      idempotency_key: "made-3",
      round_id: ROUND_ID,
      unit_id: HOME_0044.id,
      image_base64: BYTES_BASE64,
    },
  ]);
  // The four names, written out: no digest, no type, no payload.
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "image_base64",
    "round_id",
    "unit_id",
  ]);
  const call = fetched.calls.find((request) => request.method === "POST");
  expect(call?.headers.get("Content-Type")).toBe("application/json");
  expect(new URL(call?.url ?? "").search).toBe("");
  // The call, and after it the list again; the page's reading once.
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, ADD, LIST]);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  // What waits has not changed: a photograph is no work.
  expect(props.waitingChanged).not.toHaveBeenCalled();
  // Closed, with the place on the button.
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=the spec's rule of this form's key: it is made when the form opens, made anew when the home or the file is changed, and kept until then or until the form closes, so that a press sent twice is one call, which the server answers with what the first did, and a file added again after its withdrawal is a new call and not the withdrawn photograph's;
// fails_when=a second press of an unchanged form goes out under a new key, so that a photograph could be added twice where the first answer was lost; a changed file or a changed home goes out under the key of the one before, so that the server answers with the other photograph or refuses the key as used for another payload; or a form opened again sends under the key of the one that was closed;
// no_claim=the keys are the texts a stand-in for `randomKey` makes, in the order they are made, so each key is held to its exact text; that a key of the real function is a UUID is `idempotency.test.ts`'s. The endpoint is stubbed and refuses every call, so that the form stays.
test("the key is made when the form opens and anew when the home or the file changes, and a second press sends the same", async () => {
  const fetched = stubFetch(routes(() => refused(409, "duplicate")));
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  // The first key is made when the form opens; a home and a file are two
  // changes, so the first press goes out under the third.
  await openForm();
  await fill("0044, 7 Cedar Row", picture());
  await press();
  await waitForBodies(fetched.calls, 1);
  await screen.findByRole("alert");
  // The same press again: the same key.
  await press();
  await waitForBodies(fetched.calls, 2);
  // Another file: another key.
  fireEvent.change(fileField(), {
    target: { files: [picture("home-0044-again.png")] },
  });
  await press();
  await waitForBodies(fetched.calls, 3);
  // Another home: another key.
  await userEvent.selectOptions(homeField(), "0043, 14 Birch Hollow");
  await press();
  await waitForBodies(fetched.calls, 4);
  await press();
  await waitForBodies(fetched.calls, 5);
  // Closed and opened again: a key of its own, then the two changes.
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await openForm();
  await fill("0043, 14 Birch Hollow", picture("home-0044-again.png"));
  await press();
  await waitForBodies(fetched.calls, 6);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => [body.idempotency_key, body.unit_id])).toEqual([
    ["made-3", HOME_0044.id],
    ["made-3", HOME_0044.id],
    ["made-4", HOME_0044.id],
    ["made-5", HOME_0043.id],
    ["made-5", HOME_0043.id],
    ["made-8", HOME_0043.id],
  ]);
  // Nothing else of a body changed with its key.
  for (const body of bodies) {
    expect(body.round_id).toBe(ROUND_ID);
    expect(body.image_base64).toBe(BYTES_BASE64);
  }
});

// protects=the spec's size check: a file over 1,500,000 bytes is refused by the page with a sentence before anything is sent, so that a person is told why at once and the server is not sent a body it would refuse unread; a file of exactly 1,500,000 bytes is sent whole, as the 2,000,000 characters the endpoint takes;
// fails_when=a file of 1,500,001 bytes is read or sent, the sentence is missing, worded otherwise, no alert or outside the form, the form closes, a file of 1,500,000 bytes is refused, or its text is cut;
// no_claim=the files are bytes of nothing, made in the test; the endpoint is stubbed. That the server refuses a longer body before it reads it is the server's tests'.
test("a file over 1,500,000 bytes is refused with a sentence before anything is sent, and one of exactly that size is sent", async () => {
  const fetched = stubFetch(routes(() => refused(409, "not_an_image")));
  const props = drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await openForm();
  await fill("0044, 7 Cedar Row", fileOf(1_500_001));
  await press();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("That file is over 1,500,000 bytes.");
  expect(alert.className).toBe("error");
  expect(theForm().contains(alert)).toBe(true);
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED]);
  expect(props.readAgain).not.toHaveBeenCalled();
  // The form is as it was, and its buttons can be pressed.
  expect(homeField().value).toBe(HOME_0044.id);
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }

  // Another file: the sentence about the one before is gone, and a file
  // of exactly the most bytes is sent, whole.
  fireEvent.change(fileField(), { target: { files: [fileOf(1_500_000)] } });
  expect(screen.queryByRole("alert")).toBeNull();
  await press();
  await waitForBodies(fetched.calls, 1);
  const [body] = await sentBodies<Body>(fetched.calls);
  expect(body?.image_base64).toHaveLength(2_000_000);
  expect(/^A+$/.test(body?.image_base64 ?? "")).toBe(true);
});

// protects=M4-7-1 criterion 21: every refusal this form can meet is an alert in the form, in the spec's words: that the file is no PNG picture, that only a picture the made-up company holds can be added, that the picture has no size or is too wide or too tall, that the home already has the file in this round, that photographs cannot be added on this copy, that the home is not this association's, that the role cannot do this for a 403, and that it could not be saved for anything else; the form stays as it was, so that the person can choose another file or another home;
// fails_when=a refusal closes the form, drops the home that was chosen, shows a code, shows another code's sentence, shows `duplicate` as a round that exists, is no alert, stands outside the form, leaves a button disabled, or a reading is asked again after a refusal;
// no_claim=the endpoint is stubbed with one refusal at a time; the table of every code's words is `refusals.test.ts`'s, and that the server refuses with these codes, in the spec's order, is the server's tests'.
test.each([
  [409, "not_an_image", "That file is not a PNG picture."],
  [
    409,
    "not_a_world_picture",
    "Only a picture the made-up company already holds can be added.",
  ],
  [
    409,
    "image_too_large",
    "That picture has no size, or is wider or taller than 4,096 pixels.",
  ],
  [409, "duplicate", "This home already has that file in this round."],
  [
    409,
    "uploads_off",
    "Photographs cannot be added or withdrawn on this copy.",
  ],
  [409, "wrong_association", "That does not belong to this association."],
  [403, "role_not_allowed", "Your role cannot do this."],
  [409, "bytes_differ", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const fetched = stubFetch(routes(() => refused(status, code)));
  const props = drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await openForm();
  await fill("0044, 7 Cedar Row", picture());
  await press();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  expect(theForm().contains(alert)).toBe(true);
  // The form is as it was, and its buttons can be pressed again.
  expect(homeField().value).toBe(HOME_0044.id);
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  // Nothing was read again.
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, ADD]);
  expect(props.readAgain).not.toHaveBeenCalled();
  // Cancel closes it, and the next opening says nothing of the last.
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await openForm();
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

// protects=Bills page rule 5, as this page keeps it: after a call with no answer nothing more is sent until the page's reading has been asked again; while that reading is on its way neither button of the form can be pressed and a second press sends nothing; the list is then read again too, the form says that the result is not known, and the same press goes out under the same key, so that a photograph the server did add is not added twice;
// fails_when=after a call with no answer the form closes as if the photograph were added, says that it was refused, lets a second call out before the reading was answered, asks no reading, does not read the list again, or sends the next press under a new key;
// no_claim=the lost answer is a fetch that rejects; the page's reading is a function of the test that answers when the test lets it, and the list is stubbed.
test("after a call with no answer nothing more is sent until the reading has been asked again, and the same press keeps its key", async () => {
  let answers = false;
  const fetched = stubFetch(routes(() => (answers ? added() : lost())));
  const asked = gate();
  const props = drawRound(ROUND_PAGE, {
    readAgain: vi.fn(() => asked.promise),
  });
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await openForm();
  await fill("0044, 7 Cedar Row", picture());
  await press();
  await waitFor(() => expect(props.readAgain).toHaveBeenCalledTimes(1));

  // The reading is on its way: nothing can be pressed, and a press that
  // reaches the form all the same sends nothing.
  for (const button of within(theForm()).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(true);
  }
  fireEvent.submit(theForm());
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, ADD]);
  expect(screen.queryByRole("alert")).toBeNull();

  // The reading was answered: the list is read again, and the form says
  // what is known.
  asked.open(true);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, ADD, LIST]);
  expect(document.querySelector("form")).not.toBeNull();
  expect(homeField().value).toBe(HOME_0044.id);

  // The same press, under the same key: the server answers what it did.
  answers = true;
  await press();
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => body.idempotency_key)).toEqual([
    "made-3",
    "made-3",
  ]);
  expect(bodies[1]).toEqual(bodies[0]);
});

// protects=the same rule where the page's reading fails too: the page shows its own failure in the view's place, and the form is gone, so that nothing more can be sent from a page that does not know what the server holds;
// fails_when=after a call with no answer and a reading that failed the form is still there to be pressed, the view still shows its list, or the failure is not said;
// no_claim=the view is drawn by the page's frame here, whose reading is stubbed to fail the second time it is asked.
test("after a call with no answer and a reading that fails, the frame's failure stands in the view's place", async () => {
  let reads = 0;
  stubFetch({
    ...routes(() => lost()),
    [READING_ROUTE]: () => {
      reads += 1;
      return reads === 1
        ? json(200, reading())
        : json(500, { detail: "Server error" });
    },
  });
  signedInAs(MANAGER);
  renderAt(ROUND_PAGE, <Inspections />);
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await openForm();
  await fill("0044, 7 Cedar Row", picture());
  await press();
  const failure = await screen.findByText(/Could not load the inspections\./);
  expect(failure.getAttribute("role")).toBe("alert");
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryByRole("button", { name: "Add" })).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// protects=a person is told when the homes could not be read, and can ask again, so that the list of homes is never an empty list taken for an association with no home;
// fails_when=a failure of the homes' reading shows no alert, shows the form's own refusal, offers no way to ask again, or the homes do not arrive when asked again;
// no_claim=the homes are stubbed to fail once. The words of this failure are this part's, after the ones the form of a rule line has for its documents.
test("homes that could not be read say so, and can be asked again", async () => {
  let fails = true;
  const fetched = stubFetch({
    ...routes(() => added()),
    [HOMES_ROUTE]: () =>
      fails
        ? json(500, { detail: "Server error" })
        : json(200, { items: HOMES }),
  });
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  await userEvent.click(opener());
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the homes. Try again");
  expect(theForm().contains(alert)).toBe(true);
  expect(Array.from(homeField().options).map((option) => option.text)).toEqual([
    "Choose a home",
  ]);
  fails = false;
  await userEvent.click(within(alert).getByRole("button"));
  await waitFor(() => expect(homeField().options).toHaveLength(4));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(fetched.seen()).toEqual([LIST, HOMES_ASKED, HOMES_ASKED]);
});
