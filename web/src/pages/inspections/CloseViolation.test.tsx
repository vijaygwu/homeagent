// The form that closes a violation (docs/specs/m4-7-1-inspections.md, "A
// violation", criterion 21): its reason, the later photographs it offers
// for a violation that was put right, the two pictures side by side, why
// for one that is withdrawn, the command and its key, its refusals, and
// what is asked again after it. The form is drawn through the violation's
// pane, behind the pane's button, as a person meets it.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { json, renderAt, stubFetch } from "../../test/helpers";
import { frameProps, MANAGER, TRASH_RULE } from "../../test/inspections";
import {
  aMoment,
  CLOSE_ROUTE,
  CLOSING_CURED,
  CLOSING_WITHDRAWN,
  carriedOut,
  later,
  lost,
  NOTICE_ONE,
  PICTURE_APRIL,
  PICTURE_MARCH,
  refused,
  SIGHTING_FEBRUARY,
  SIGHTING_MARCH,
  sentBodies,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
  waitForBodies,
} from "../../test/inspectionViolations";
import { photographsThatCanShowIt } from "./CloseViolation";
import type { FrameProps, PictureOf, Violation } from "./reading";
import { ViolationPane } from "./ViolationPane";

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

type Body = components["schemas"]["Command_close_violation_Body"];

const CLOSING_ID = "01960000-0000-7000-8000-000000000e19";

/** The home's photograph of a round walked in May, after April's. */
const PICTURE_MAY: PictureOf = {
  id: "01960000-0000-7000-8000-000000000a04",
  round_id: "01960000-0000-7000-8000-0000000000f5",
  walked_on: "2025-05-05",
  width: 800,
  height: 600,
};

/** A violation seen in February and in March, with one notice and two
 * later photographs, the latest first as the server gives them. */
function seenTwice(given: Partial<Violation> = {}): Violation {
  return violation({
    status: "noticed",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE],
    later_photographs: [later(PICTURE_MAY), later(PICTURE_APRIL)],
    ...given,
  });
}

/** The pane alone, for a manager unless a test says otherwise. */
function drawPane(given: Partial<FrameProps> = {}) {
  const props = frameProps(given);
  const listAgain = vi.fn(async () => {});
  const drawn = renderAt(
    violationPage(),
    <ViolationPane
      {...props}
      violationId={VIOLATION_ID}
      listAgain={listAgain}
    />,
  );
  return { ...drawn, props, listAgain };
}

function opener(): HTMLElement {
  return screen.getByRole("button", { name: "Record a closing" });
}

/** Opens the form, once the pane has its reading. */
async function openForm(): Promise<HTMLFormElement> {
  await userEvent.click(
    await screen.findByRole("button", { name: "Record a closing" }),
  );
  return document.querySelector("form") as HTMLFormElement;
}

function reason(words: string): HTMLInputElement {
  return screen.getByRole("radio", { name: words }) as HTMLInputElement;
}

function photographs(): HTMLSelectElement {
  return screen.getByLabelText("Photograph that shows it") as HTMLSelectElement;
}

function why(): HTMLTextAreaElement {
  return screen.getByLabelText("Why") as HTMLTextAreaElement;
}

function closeViolation(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Close violation",
  }) as HTMLButtonElement;
}

/** The choices of a list, each as its words and its value. */
function choices(list: HTMLSelectElement): [string | null, string][] {
  return Array.from(list.options).map((option) => [
    option.textContent,
    option.value,
  ]);
}

/** The two pictures the form sets side by side, each as the words above
 * it and what its picture is of. */
function compared(form: HTMLElement): (string | null)[][] {
  return Array.from(form.querySelectorAll(".inspection-compare > figure")).map(
    (figure) => [
      figure.querySelector("figcaption")?.textContent ?? null,
      figure.querySelector("img")?.getAttribute("src") ?? null,
      figure.querySelector("img")?.getAttribute("alt") ?? null,
    ],
  );
}

// protects=M4-7-1, "A violation", and criterion 21: Record a closing opens a form with Reason, "Put right" or "Withdrawn", with nothing chosen. For "Put right" the form offers the home's later photographs in the list Photograph that shows it, the latest first as the server gives them, and sets the chosen picture beside the picture of the last sighting, under the words "Last seen" and "Later", so that the person compares them before pressing. Close violation then sends `close_violation` with the chosen photograph and an empty note, under the key of the person, the command and the violation; when it is carried out the form closes, the keyboard's place returns to the button, what waits is said to have changed once, and the readings are asked again, so that the closing is shown and no button is offered any more;
// fails_when=a reason is chosen when the form opens, a reason has other words than the one table's, the list is missing, is in another order than the reading's or lacks the choice of none, a picture stands in the form before one is chosen, the picture under "Last seen" is not the latest sighting's or the one under "Later" not the chosen one, the command holds another photograph, a note, a name more or another reason, the key is asked for another person, command or row, the form stays open after the closing, the keyboard's place is not on the button, what waits is not said to have changed once, or a reading is not asked again;
// no_claim=the command and the readings are stubbed, and the pane's second reading is held back by the test, so that the button is seen before the closed violation takes it away; jsdom decodes no picture and lays nothing out.
test("a violation is closed as put right by a later photograph the person chose, with the two pictures side by side", async () => {
  let closed = false;
  let letGo: (answer: Response) => void = () => {};
  const heldBack = new Promise<Response>((resolve) => {
    letGo = resolve;
  });
  const fetched = stubFetch({
    [violationRoute()]: () => (closed ? heldBack : json(200, seenTwice())),
    [CLOSE_ROUTE]: () => {
      closed = true;
      return carriedOut({ closing_id: CLOSING_ID });
    },
  });
  const { props, listAgain } = drawPane();
  const form = await openForm();
  expect(form.className).toBe("inspection-form");

  // Reason: a group of two choices, neither chosen.
  const group = within(form).getByRole("group", { name: "Reason" });
  expect(
    within(group)
      .getAllByRole("radio")
      .map((choice) => [
        choice.parentElement?.textContent,
        (choice as HTMLInputElement).value,
        (choice as HTMLInputElement).checked,
      ]),
  ).toEqual([
    ["Put right", "cured", false],
    ["Withdrawn", "withdrawn", false],
  ]);
  expect(document.activeElement).toBe(reason("Put right"));
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Close violation", "Cancel"]);
  expect(form.querySelector("select, textarea, img")).toBeNull();

  // Put right: the later photographs, the latest first, none chosen.
  await userEvent.click(reason("Put right"));
  expect(choices(photographs())).toEqual([
    ["Choose a photograph", ""],
    ["May 5, 2025", PICTURE_MAY.id],
    ["Apr 7, 2025", PICTURE_APRIL.id],
  ]);
  expect(photographs().value).toBe("");
  expect(form.querySelector("img")).toBeNull();
  expect(form.querySelector("textarea")).toBeNull();

  // A photograph is chosen: it stands beside the last sighting's.
  await userEvent.selectOptions(photographs(), PICTURE_APRIL.id);
  expect(compared(form)).toEqual([
    [
      "Last seen",
      `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
      "Photograph of 0042, 961 Ashlee Grove, taken on Mar 12, 2025",
    ],
    [
      "Later",
      `/api/inspection-photographs/${PICTURE_APRIL.id}/image`,
      "Photograph of 0042, 961 Ashlee Grove, taken on Apr 7, 2025",
    ],
  ]);
  const laterPicture = form.querySelectorAll("img")[1] as HTMLImageElement;
  expect([
    laterPicture.getAttribute("width"),
    laterPicture.getAttribute("height"),
  ]).toEqual(["640", "480"]);
  // Another choice changes the picture under "Later" alone.
  await userEvent.selectOptions(photographs(), PICTURE_MAY.id);
  expect(compared(form).map(([, source]) => source)).toEqual([
    `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
    `/api/inspection-photographs/${PICTURE_MAY.id}/image`,
  ]);
  await userEvent.selectOptions(photographs(), PICTURE_APRIL.id);

  // Close violation: the one command.
  await userEvent.click(closeViolation());
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  // Closed, with the keyboard's place on the button that opened it, while
  // the pane's reading is on its way.
  expect(document.activeElement).toBe(opener());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  // A closing by hand never says that it rests on the agent's readings.
  expect(bodies[0]?.payload).toEqual({
    violation_id: VIOLATION_ID,
    reason: "cured",
    photograph_id: PICTURE_APRIL.id,
    note: "",
    from_readings: false,
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(bodies[0]?.idempotency_key).toBeTruthy();
  expect(keys.scopes).toEqual([
    {
      userId: "01960000-0000-7000-8000-000000000002",
      command: "close_violation",
      rowId: "01960000-0000-7000-8000-000000000c01",
    },
  ]);
  expect(MANAGER.id).toBe("01960000-0000-7000-8000-000000000002");
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(props.readAgain).toHaveBeenCalledTimes(1);

  // The pane's reading arrives: the closing, and no button any more.
  letGo(
    json(
      200,
      seenTwice({
        status: "cured",
        closing: CLOSING_CURED,
        later_photographs: [],
      }),
    ),
  );
  await screen.findByRole("heading", { level: 3, name: "Closing" });
  expect(screen.queryAllByRole("button")).toEqual([]);
  expect(listAgain).toHaveBeenCalledTimes(1);
  expect(fetched.seen()).toEqual([
    violationRoute(),
    CLOSE_ROUTE,
    violationRoute(),
  ]);
});

// protects=M4-7-1, "A violation": a violation is withdrawn with why, a text of 1 to 300 characters, which is sent as it was typed, with no photograph, whatever was chosen before the reason was changed; and a closing as put right is sent with an empty note, whatever was typed before;
// fails_when=the field Why is missing, takes more than 300 characters or is not required, a withdrawn closing is sent with the photograph that was chosen under the other reason, with a note changed from what was typed or with none, or a closing as put right is sent with the words typed under the other reason;
// no_claim=the command is stubbed and refuses every call, so that the form stays for the next press; a refused call's payload is what the form sent.
test("a withdrawn closing is sent with why and no photograph, and one as put right with no note, whatever was chosen before", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, seenTwice()),
    [CLOSE_ROUTE]: () => refused(409, "already_closed"),
  });
  drawPane();
  const form = await openForm();

  // A photograph is chosen under Put right, and then the reason changes.
  await userEvent.click(reason("Put right"));
  await userEvent.selectOptions(photographs(), PICTURE_MAY.id);
  await userEvent.click(reason("Withdrawn"));
  expect(form.querySelector("select")).toBeNull();
  expect(form.querySelector("img")).toBeNull();
  expect(why().tagName).toBe("TEXTAREA");
  expect(why().maxLength).toBe(300);
  expect(why().required).toBe(true);
  const typed =
    'The picture shows the <b>neighbour\'s</b> lawn & "ours" is kept.';
  fireEvent.change(why(), { target: { value: typed } });
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 1);

  // Back to Put right: the photograph is still chosen, and no note goes.
  await userEvent.click(reason("Put right"));
  expect(photographs().value).toBe(PICTURE_MAY.id);
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 2);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => body.payload)).toEqual([
    {
      violation_id: VIOLATION_ID,
      reason: "withdrawn",
      photograph_id: null,
      note: typed,
      from_readings: false,
    },
    {
      violation_id: VIOLATION_ID,
      reason: "cured",
      photograph_id: PICTURE_MAY.id,
      note: "",
      from_readings: false,
    },
  ]);
  // What was typed is in the field as text, and made no element.
  await userEvent.click(reason("Withdrawn"));
  expect(why().value).toBe(typed);
  expect(form.querySelector("b")).toBeNull();
});

// protects=M4-7-1, "A violation": which photograph can show a violation put right. For trash containers the form offers only the later photographs taken neither on the pickup day nor on the day before it, when containers may stand out; and where no later photograph can show it, the form says "No later photograph of this home can show it put right." and offers no button for that reason, so that the violation can only be withdrawn;
// fails_when=a photograph of the pickup day is offered for trash containers, a photograph is left out for another kind, "Put right" is offered where there is no later photograph or none that can show it, the sentence is missing there, is worded otherwise or stands where a photograph can show it, or "Withdrawn" is not offered;
// no_claim=the readings are stubbed: which day is the pickup day or the day before it is the server's rule, `pickup_day` of the reading, held by the server's tests.
test("for trash containers a photograph of the pickup day is not offered, and with no photograph that can show it Put right is not offered", async () => {
  const onPickupDay = later(PICTURE_MAY, { pickup_day: true });
  const trash = {
    kind: "trash_containers",
    rule: TRASH_RULE,
  } as const;
  // The rule itself, for each kind.
  expect(
    photographsThatCanShowIt({
      ...trash,
      later_photographs: [onPickupDay, later(PICTURE_APRIL)],
    }).map((photograph) => photograph.id),
  ).toEqual([PICTURE_APRIL.id]);
  expect(
    photographsThatCanShowIt({
      kind: "lawn",
      later_photographs: [onPickupDay, later(PICTURE_APRIL)],
    }).map((photograph) => photograph.id),
  ).toEqual([PICTURE_MAY.id, PICTURE_APRIL.id]);

  let answer = seenTwice({
    ...trash,
    later_photographs: [onPickupDay, later(PICTURE_APRIL)],
  });
  stubFetch({ [violationRoute()]: () => json(200, answer) });
  const { queryClient } = await import("../../api/client");

  // Trash containers, one photograph of the pickup day and one of
  // another day: the second alone is offered.
  const mixed = drawPane();
  let form = await openForm();
  expect(screen.queryByText(/No later photograph/)).toBeNull();
  await userEvent.click(reason("Put right"));
  expect(choices(photographs())).toEqual([
    ["Choose a photograph", ""],
    ["Apr 7, 2025", PICTURE_APRIL.id],
  ]);
  mixed.unmount();
  queryClient.clear();

  // Trash containers, and every later photograph is of the pickup day or
  // the day before it: no Put right, the sentence, and Withdrawn.
  answer = seenTwice({
    ...trash,
    later_photographs: [
      onPickupDay,
      later(PICTURE_APRIL, { pickup_day: true }),
    ],
  });
  const none = drawPane();
  form = await openForm();
  expect(screen.queryByRole("radio", { name: "Put right" })).toBeNull();
  expect(
    within(form)
      .getAllByRole("radio")
      .map((choice) => choice.parentElement?.textContent),
  ).toEqual(["Withdrawn"]);
  const sentence = within(form).getByText(
    "No later photograph of this home can show it put right.",
  );
  expect(sentence.className).toBe("inspection-note");
  expect(form.querySelector("select")).toBeNull();
  expect(document.activeElement).toBe(reason("Withdrawn"));
  none.unmount();
  queryClient.clear();

  // No later photograph at all, of any kind: the same.
  answer = seenTwice({ later_photographs: [] });
  drawPane();
  form = await openForm();
  expect(screen.queryByRole("radio", { name: "Put right" })).toBeNull();
  expect(reason("Withdrawn").checked).toBe(false);
  expect(
    within(form).getByText(
      "No later photograph of this home can show it put right.",
    ),
  ).toBeTruthy();
  // The violation can still be withdrawn.
  await userEvent.click(reason("Withdrawn"));
  expect(why()).toBeTruthy();
  expect(closeViolation().disabled).toBe(false);
});

// protects=M4-7-3, "The six kinds": nothing but the pickup day is special to a kind, and none of the three new kinds has one: for weeds, for mildew and for the mailbox, as for the lawn and for vehicles, every later photograph of the home can show a violation put right, one the reading marks as of the pickup day among them, and trash containers alone leave such a photograph out;
// fails_when=the rule of which photograph can show a violation put right is written by the kinds it does not hold for, as "neither the lawn nor vehicles", so that a kind added to the one table is treated as trash containers are, or it leaves a photograph out for a new kind;
// no_claim=the rule is asked alone, for every kind of the one table of the kinds in the table's order, with a later photograph marked as of the pickup day, which the server marks only for an association whose trash containers have a day. That the form offers what the rule gives is the test above's.
test("a later photograph of the pickup day is left out for trash containers alone, of the six kinds", async () => {
  const { RULE_KIND } = await import("../../states");
  const onPickupDay = later(PICTURE_MAY, { pickup_day: true });
  const both = [PICTURE_MAY.id, PICTURE_APRIL.id];
  expect(
    (Object.keys(RULE_KIND) as Violation["kind"][]).map((kind) => [
      kind,
      photographsThatCanShowIt({
        kind,
        later_photographs: [onPickupDay, later(PICTURE_APRIL)],
      }).map((photograph) => photograph.id),
    ]),
  ).toEqual([
    ["lawn", both],
    ["trash_containers", [PICTURE_APRIL.id]],
    ["vehicles", both],
    ["weeds", both],
    ["mildew", both],
    ["mailbox", both],
  ]);
});

// protects=M4-7-1 criterion 21: a refusal of the command is an alert in its form, in the spec's words for its code, for a role that may not act and for anything else; the form stays as it was, with its reason and its photograph, so that the person can choose another; nothing is said to have changed and nothing is asked again;
// fails_when=a refusal closes the form, clears the reason or the photograph, shows a code or another code's words, is no alert or stands outside the form, or after a refusal what waits is said to have changed or a reading is asked again;
// no_claim=the command is stubbed with each refusal; the table of every code's words is `refusals.test.ts`'s.
test.each([
  [409, "already_closed", "This violation is closed."],
  [409, "withdrawn", "This photograph was withdrawn."],
  [409, "wrong_home", "That photograph is of another home."],
  [409, "not_later", "That photograph was not taken after the last sighting."],
  [409, "still_seen", "That photograph holds a finding of this kind."],
  [
    409,
    "pickup_day",
    "That photograph was taken on the pickup day or the day before it, when containers may stand out.",
  ],
  [409, "something_new", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
  [403, "role_not_allowed", "Your role cannot do this."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, seenTwice()),
    [CLOSE_ROUTE]: () => refused(status, code),
  });
  const { props, listAgain } = drawPane();
  const form = await openForm();
  await userEvent.click(reason("Put right"));
  await userEvent.selectOptions(photographs(), PICTURE_APRIL.id);
  await userEvent.click(closeViolation());
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  expect(form.contains(alert)).toBe(true);
  expect(form.lastElementChild).toBe(alert);
  // The form is as it was, and its buttons can be pressed again.
  expect(reason("Put right").checked).toBe(true);
  expect(photographs().value).toBe(PICTURE_APRIL.id);
  expect(compared(form)).toHaveLength(2);
  for (const button of within(form).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(props.readAgain).not.toHaveBeenCalled();
  expect(listAgain).not.toHaveBeenCalled();
  expect(fetched.seen()).toEqual([violationRoute(), CLOSE_ROUTE]);
  // Another choice takes the refusal's words away.
  await userEvent.selectOptions(photographs(), PICTURE_MAY.id);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=web-common's rule of a key and look rule 14: a press sent twice is one call, since an unchanged form goes out under the same key; another photograph or another reason is another call; every key is asked for the person signed in, the command and the violation; a form that lacks its reason, its photograph or its word of why sends nothing; and Cancel closes the form, sends nothing and returns the keyboard's place to its button;
// fails_when=an unchanged form pressed again goes out under a new key, another photograph goes out under the key of the one before, the key is empty or is asked for another row, a press with no reason, with "Put right" and no photograph or with "Withdrawn" and nothing typed sends a command, or Cancel sends one, leaves the form open or loses the keyboard's place;
// no_claim=the command is stubbed and refuses every call, so that the form stays; a press that must send nothing is made with `fireEvent.submit`, since a required field stops a click.
test("an unchanged form pressed again goes out under the same key, a form that lacks something sends nothing, and Cancel closes it", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, seenTwice()),
    [CLOSE_ROUTE]: () => refused(409, "not_later"),
  });
  drawPane();
  let form = await openForm();

  // No reason; Put right and no photograph; Withdrawn and nothing typed.
  fireEvent.submit(form);
  await userEvent.click(reason("Put right"));
  fireEvent.submit(form);
  await userEvent.click(reason("Withdrawn"));
  fireEvent.submit(form);
  await aMoment();
  expect(await sentBodies(fetched.calls)).toEqual([]);
  expect(document.querySelector("form")).not.toBeNull();

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  fireEvent.change(why(), { target: { value: "A mistake." } });
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  form = await openForm();
  expect(
    within(form)
      .getAllByRole("radio")
      .map((choice) => (choice as HTMLInputElement).checked),
  ).toEqual([false, false]);

  // The same photograph twice, then another, then another reason.
  await userEvent.click(reason("Put right"));
  await userEvent.selectOptions(photographs(), PICTURE_APRIL.id);
  await userEvent.click(closeViolation());
  await screen.findByRole("alert");
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 2);
  await userEvent.selectOptions(photographs(), PICTURE_MAY.id);
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 3);
  await userEvent.click(reason("Withdrawn"));
  fireEvent.change(why(), { target: { value: "A mistake." } });
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 4);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(
    bodies.map((body) => [body.payload.reason, body.payload.photograph_id]),
  ).toEqual([
    ["cured", PICTURE_APRIL.id],
    ["cured", PICTURE_APRIL.id],
    ["cured", PICTURE_MAY.id],
    ["withdrawn", null],
  ]);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  expect(new Set(sentKeys).size).toBe(3);
  const scope = {
    userId: "01960000-0000-7000-8000-000000000002",
    command: "close_violation",
    rowId: "01960000-0000-7000-8000-000000000c01",
  };
  expect(keys.scopes).toEqual([scope, scope, scope, scope]);
});

// protects=Bills page rule 5, as this page keeps it: after a command with no answer nothing more is sent until the readings have been asked again: the page's, the pane's and the list's; the form then says that the result is not known, and the same press goes out under the same key, so that a violation the server did close is not sent a second closing; and where the pane then shows the violation closed, the form is gone with its button;
// fails_when=after a call with no answer the form closes as if the violation were closed, says that it was refused, sends a second command before the readings were asked again, asks no reading, sends the next press under a new key, or stays open over a violation the reading shows closed;
// no_claim=the lost answer is a fetch that rejects; the frame's `readAgain` is a spy that answers true.
test("after a call with no answer the readings are asked again before anything more is sent", async () => {
  let answers = 0;
  let shownClosed = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        shownClosed
          ? seenTwice({
              status: "withdrawn",
              closing: CLOSING_WITHDRAWN,
              later_photographs: [],
            })
          : seenTwice(),
      ),
    [CLOSE_ROUTE]: () => {
      answers += 1;
      return answers === 2 ? refused(409, "not_later") : lost();
    },
  });
  const { props, listAgain } = drawPane();
  let form = await openForm();
  await userEvent.click(reason("Put right"));
  await userEvent.selectOptions(photographs(), PICTURE_APRIL.id);
  await userEvent.click(closeViolation());

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(form.contains(alert)).toBe(true);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(fetched.seen()).toEqual([
    violationRoute(),
    CLOSE_ROUTE,
    violationRoute(),
  ]);
  // The form is as it was.
  expect(reason("Put right").checked).toBe(true);
  expect(photographs().value).toBe(PICTURE_APRIL.id);

  // The same press, under the same key.
  await userEvent.click(closeViolation());
  await waitForBodies(fetched.calls, 2);
  const [first, second] = await sentBodies<Body>(fetched.calls);
  expect(second?.idempotency_key).toBe(first?.idempotency_key);
  expect(second?.payload).toEqual(first?.payload);
  await screen.findByText(
    "That photograph was not taken after the last sighting.",
  );

  // No answer again, and the pane then shows the violation closed: the
  // form is gone, and no button is offered.
  shownClosed = true;
  form = document.querySelector("form") as HTMLFormElement;
  await userEvent.click(closeViolation());
  await screen.findByRole("heading", { level: 3, name: "Closing" });
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryAllByRole("button")).toEqual([]);
  expect(props.readAgain).toHaveBeenCalledTimes(2);
  expect(listAgain).toHaveBeenCalledTimes(2);
  expect(form.isConnected).toBe(false);
});
