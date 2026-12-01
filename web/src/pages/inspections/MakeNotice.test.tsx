// The form that makes a notice (docs/specs/m4-7-1-inspections.md, "A
// violation", criterion 21, and inspection rule 8 as proposed): its two
// fields, the draft it asks for and shows as text, the command with the
// shown draft's digest and with no other, its key, its refusals, and what
// is asked again after it. The form is drawn through the violation's
// pane, behind the pane's button, as a person meets it.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../../api/schema";
import type { KeyScope } from "../../idempotency";
import { json, renderAt, stubFetch } from "../../test/helpers";
import { frameProps, MANAGER } from "../../test/inspections";
import {
  aMoment,
  carriedOut,
  DRAFT_ONE,
  draftRequest,
  draftRoute,
  LETTER_ONE,
  LETTER_TWO,
  lost,
  NOTICE_ONE,
  NOTICE_ROUTE,
  PICTURE_FEBRUARY,
  refused,
  sentBodies,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
  waitForBodies,
} from "../../test/inspectionViolations";
import type { FrameProps, NoticeDraft } from "./reading";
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

type Body = components["schemas"]["Command_make_violation_notice_Body"];

const NOTICE_ID = "01960000-0000-7000-8000-000000000e09";

/** The draft the server gives once something was recorded since the
 * first: another letter, and so another digest. */
const DRAFT_CHANGED: NoticeDraft = {
  number: 1,
  letter: LETTER_ONE.replace(
    "weeds stand above the door's sill.",
    "weeds stand above the door's sill. It was seen again on February 13, 2025: A second look.",
  ),
  letter_sha256:
    "9e8d7c6b5a493827160f1e2d3c4b5a69788796a5b4c3d2e1f00112233445566f",
  photograph_id: PICTURE_FEBRUARY.id,
};

/** The draft for another day to put it right by: the letter says that
 * day, and its digest is its own. */
const DRAFT_MARCH_7: NoticeDraft = {
  number: 1,
  letter: LETTER_ONE.replace("February 28, 2025", "March 7, 2025"),
  letter_sha256:
    "4a5b6c7d8e9f00112233445566778899aabbccddeeff0123456789abcdef0123",
  photograph_id: PICTURE_FEBRUARY.id,
};

/** The draft of a second notice. */
const DRAFT_TWO: NoticeDraft = {
  number: 2,
  letter: LETTER_TWO,
  letter_sha256:
    "0badc0de0badc0de0badc0de0badc0de0badc0de0badc0de0badc0de0badc0de",
  photograph_id: PICTURE_FEBRUARY.id,
};

type Answer = () => Response | Promise<Response>;

/** A route of the draft's reading that answers by the two days asked. */
function draftsBy(table: Record<string, Answer>) {
  return (request: Request) => {
    const asked = new URL(request.url).searchParams;
    const days = `${asked.get("notice_date")} ${asked.get("cure_by")}`;
    const answer = table[days];
    if (answer === undefined) {
      throw new Error(`no draft was expected for ${days}`);
    }
    return answer();
  };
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
  return screen.getByRole("button", { name: "Make a notice" });
}

/** Opens the form, once the pane has its reading. */
async function openForm(): Promise<HTMLFormElement> {
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a notice" }),
  );
  return document.querySelector("form") as HTMLFormElement;
}

function noticeDate(): HTMLInputElement {
  return screen.getByLabelText("Notice date") as HTMLInputElement;
}

function cureBy(): HTMLInputElement {
  return screen.getByLabelText("Put right by") as HTMLInputElement;
}

function makeNotice(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Make notice",
  }) as HTMLButtonElement;
}

/** The paragraphs of the letter the form shows, as their texts. */
function letterShown(): (string | null)[] {
  return Array.from(
    document.querySelectorAll("form .inspection-letter-text p"),
  ).map((paragraph) => paragraph.textContent);
}

/** How often a request was made, by its method and path. */
function asked(seen: string[], route: string): number {
  return seen.filter((request) => request.split("?")[0] === route).length;
}

// protects=M4-7-1, "A violation", and look rule 14: the form that makes a notice stands behind its button and opens in place with two fields, Notice date and Put right by; once both hold a day, and not before, the page asks for the draft of those two days and shows its letter under the fields, paragraph by paragraph as text, so that a person reads the letter before making it; Cancel closes the form, sends nothing and keeps nothing;
// fails_when=a field has another name or is no field of a day, the draft is asked while a field is empty, is asked for other days than the fields hold or is not asked, the letter is missing, stands elsewhere than between the fields and the buttons, or lacks a paragraph, Make notice can be pressed while no draft is shown, Cancel sends a command or leaves the days in the form, or the keyboard's place is not in the first field on opening and on the button after Cancel;
// no_claim=the readings are stubbed; the letter is the spec's own first notice. jsdom lays nothing out.
test("Make a notice opens a form of two days, asks for the draft once both hold a day and shows its letter under the fields", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: draftsBy({
      "2025-02-14 2025-02-28": () => json(200, DRAFT_ONE),
    }),
  });
  drawPane();
  const form = await openForm();
  expect(form.className).toBe("inspection-form");
  expect(
    Array.from(form.querySelectorAll("label")).map((label) => [
      label.firstChild?.textContent,
      label.querySelector("input")?.type,
    ]),
  ).toEqual([
    ["Notice date", "date"],
    ["Put right by", "date"],
  ]);
  expect(
    within(form)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Make notice", "Cancel"]);
  expect(document.activeElement).toBe(noticeDate());
  // No draft yet: nothing is asked, nothing is shown, nothing can be made.
  expect(makeNotice().disabled).toBe(true);
  expect(form.querySelector(".inspection-letter-text")).toBeNull();
  expect(fetched.seen()).toEqual([violationRoute()]);

  // One day alone asks for nothing.
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  await aMoment();
  expect(fetched.seen()).toEqual([violationRoute()]);
  expect(makeNotice().disabled).toBe(true);

  // Both days: the draft of those two days, and its letter.
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Notice 1 about the lawn");
  expect(fetched.seen()).toEqual([
    violationRoute(),
    draftRequest("2025-02-14", "2025-02-28"),
  ]);
  expect(letterShown()).toEqual([
    "Example Management\nOn behalf of Taylor Homeowners Association",
    "February 14, 2025",
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
    "Notice 1 about the lawn",
    "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.",
    "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    "Please put this right by February 28, 2025.",
    "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
  ]);
  // Under the fields and above the buttons.
  expect(Array.from(form.children).map((child) => child.className)).toEqual([
    "inspection-fields",
    "inspection-letter-text",
    "form-buttons",
  ]);
  expect(makeNotice().disabled).toBe(false);
  expect(screen.queryByRole("alert")).toBeNull();

  // A field emptied again: no letter, and nothing can be made.
  fireEvent.change(cureBy(), { target: { value: "" } });
  expect(form.querySelector(".inspection-letter-text")).toBeNull();
  expect(makeNotice().disabled).toBe(true);

  // Cancel: closed, the place on the button, nothing sent, nothing kept.
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentBodies(fetched.calls)).toEqual([]);
  await openForm();
  expect([noticeDate().value, cureBy().value]).toEqual(["", ""]);
  expect(document.activeElement).toBe(noticeDate());
});

// protects=M4-7-1 criterion 21, inspection rule 8 as proposed and web-common's rule of a key: Make notice sends `make_violation_notice` with the violation, the two days and the digest the shown draft gave, and nothing else, under the key `keyFor` gives the person signed in, the command and the violation with the number the draft gave the notice; when the notice is made the form closes, the keyboard's place returns to its button, what waits is said to have changed once, and the page's reading, the pane and the list are asked again, so that the notice is shown;
// fails_when=the command goes to another operation, lacks the digest or holds another, holds another day than the fields', holds a name more, the key is asked for another person, another command or a row that lacks the draft's number, the form stays open after the notice was made, the keyboard's place is not on the button, `WAITING_KEY` is invalidated twice or not at all, the page's reading, the pane or the list is not asked again, or the new notice is not shown;
// no_claim=the command and the readings are stubbed; the frame's `readAgain` and `waitingChanged` are spies, and that they ask the page's reading and invalidate `WAITING_KEY` is `Inspections.test.tsx`'s.
test("Make notice sends the shown draft's digest under the key of the user, the command and the violation with the draft's number, and a made notice closes the form", async () => {
  let made = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        made
          ? violation({ status: "noticed", notices: [NOTICE_ONE] })
          : violation(),
      ),
    [draftRoute()]: draftsBy({
      "2025-02-14 2025-02-28": () => json(200, DRAFT_ONE),
    }),
    [NOTICE_ROUTE]: () => {
      made = true;
      return carriedOut({ notice_id: NOTICE_ID, number: 1 });
    },
  });
  const { props, listAgain } = drawPane();
  await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(makeNotice());

  // The notice is shown in the pane, and the form is closed.
  await screen.findByText(
    "Notice 1, dated Feb 14, 2025, to put right by Feb 28, 2025",
  );
  expect(document.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(screen.queryByRole("alert")).toBeNull();

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    violation_id: VIOLATION_ID,
    notice_date: "2025-02-14",
    cure_by: "2025-02-28",
    letter_sha256:
      "1f0c3a5e7b9d2468ace013579bdf02468ace13579bdf0246a8c1e3f507192b3d",
  });
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(bodies[0]?.idempotency_key).toBeTruthy();
  // The key: this person, this command, this violation and notice 1.
  expect(keys.scopes).toEqual([
    {
      userId: "01960000-0000-7000-8000-000000000002",
      command: "make_violation_notice",
      rowId: "01960000-0000-7000-8000-000000000c01:1",
    },
  ]);
  expect(MANAGER.id).toBe("01960000-0000-7000-8000-000000000002");

  // What waits changed once; the page's reading, the pane and the list
  // were each asked again once, after the command.
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  expect(props.readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);
  expect(fetched.seen()).toEqual([
    violationRoute(),
    draftRequest("2025-02-14", "2025-02-28"),
    NOTICE_ROUTE,
    violationRoute(),
  ]);
});

// protects=web-common's rule of a key: a press sent twice is one call, since an unchanged form goes out under the same key and the server answers the second with what the first did; another day is another draft, another digest and so another call; and the row of the key holds the number the draft gave the notice, so that a second notice of a violation is never answered with the first;
// fails_when=an unchanged form pressed again goes out under a new key, a changed day goes out under the key of the days before, the key is empty, or the row of a second notice's key is the first notice's or holds no number;
// no_claim=the command is stubbed and refuses every call, so that the form stays; the keys are compared with each other, and their scopes with texts written out.
test("the same days pressed again go out under the same key, other days under another, and a second notice under its own row", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: draftsBy({
      "2025-02-14 2025-02-28": () => json(200, DRAFT_ONE),
      "2025-02-14 2025-03-07": () => json(200, DRAFT_MARCH_7),
      // What the fields hold for a moment, between the two changes below.
      "2025-03-14 2025-03-07": () => json(422, { detail: [] }),
      "2025-03-14 2025-03-28": () => json(200, DRAFT_TWO),
    }),
    [NOTICE_ROUTE]: () => refused(409, "no_rule"),
  });
  drawPane();
  await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Please put this right by February 28, 2025.");
  await userEvent.click(makeNotice());
  await screen.findByRole("alert");
  await userEvent.click(makeNotice());
  await waitForBodies(fetched.calls, 2);

  fireEvent.change(cureBy(), { target: { value: "2025-03-07" } });
  await screen.findByText("Please put this right by March 7, 2025.");
  await userEvent.click(makeNotice());
  await waitForBodies(fetched.calls, 3);

  fireEvent.change(noticeDate(), { target: { value: "2025-03-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-03-28" } });
  await screen.findByText("Notice 2 about the lawn");
  await userEvent.click(makeNotice());
  await waitForBodies(fetched.calls, 4);

  const bodies = await sentBodies<Body>(fetched.calls);
  expect(
    bodies.map((body) => [
      body.payload.notice_date,
      body.payload.cure_by,
      body.payload.letter_sha256,
    ]),
  ).toEqual([
    ["2025-02-14", "2025-02-28", DRAFT_ONE.letter_sha256],
    ["2025-02-14", "2025-02-28", DRAFT_ONE.letter_sha256],
    ["2025-02-14", "2025-03-07", DRAFT_MARCH_7.letter_sha256],
    ["2025-03-14", "2025-03-28", DRAFT_TWO.letter_sha256],
  ]);
  const sentKeys = bodies.map((body) => body.idempotency_key);
  expect(sentKeys[0]).toBeTruthy();
  expect(sentKeys[1]).toBe(sentKeys[0]);
  expect(sentKeys[2]).toBeTruthy();
  expect(sentKeys[2]).not.toBe(sentKeys[0]);
  expect(sentKeys[3]).toBeTruthy();
  expect(new Set(sentKeys).size).toBe(3);
  const first = {
    userId: "01960000-0000-7000-8000-000000000002",
    command: "make_violation_notice",
    rowId: "01960000-0000-7000-8000-000000000c01:1",
  };
  expect(keys.scopes).toEqual([
    first,
    first,
    first,
    { ...first, rowId: "01960000-0000-7000-8000-000000000c01:2" },
  ]);
});

// protects=M4-7-1, "A violation": where the command would refuse, the draft's reading answers 409 with the command's own code, and the form shows that code's words, by the page's one table, and no letter; where the day to put it right by is before the notice's day it answers 422, and the form says so; in neither case can a notice be made;
// fails_when=a refused draft shows a letter, shows a code or another code's words, is no alert or stands outside the form, the sentence of the two days is worded otherwise, Make notice can be pressed, or a press sends the command all the same;
// no_claim=the draft's reading is stubbed with each answer; the table of every code's words is `refusals.test.ts`'s.
test.each([
  [409, "closed", "This violation is closed."],
  [409, "no_rule", "No rule of this kind is in force for this association."],
  [
    409,
    "before_last_seen",
    "The notice cannot be dated before the day this was last seen.",
  ],
  [
    409,
    "before_last_notice",
    "The notice cannot be dated before the notice before it.",
  ],
  [409, "letter_too_long", "The letter would be too long to store."],
  [409, "something_new", "Could not save. Try again."],
  [
    422,
    "validation_error",
    "The day to put it right by cannot be before the notice's day.",
  ],
])(
  "a draft that answers %s %s shows: %s, and no letter",
  async (status, code, words) => {
    const fetched = stubFetch({
      [violationRoute()]: () => json(200, violation()),
      [draftRoute()]: () =>
        status === 409
          ? json(409, { error_code: code })
          : json(422, { detail: [{ type: "value_error", loc: ["query"] }] }),
    });
    drawPane();
    const form = await openForm();
    fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
    fireEvent.change(cureBy(), { target: { value: "2025-02-10" } });
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(alert.className).toBe("error");
    expect(form.contains(alert)).toBe(true);
    expect(form.querySelector(".inspection-letter-text")).toBeNull();
    // In the letter's place: under the fields, above the buttons.
    expect(Array.from(form.children)).toEqual([
      form.querySelector(".inspection-fields"),
      alert,
      form.querySelector(".form-buttons"),
    ]);
    expect(makeNotice().disabled).toBe(true);
    // A press that reaches the form all the same sends nothing.
    fireEvent.submit(form);
    await aMoment();
    expect(await sentBodies(fetched.calls)).toEqual([]);
    expect(fetched.seen()).toEqual([
      violationRoute(),
      draftRequest("2025-02-14", "2025-02-10"),
    ]);
  },
);

// protects=M4-7-1 criterion 21: a refusal of the command is an alert in its form, in the spec's words for its code, for a role that may not act and for anything else; the form stays as it was, with its days and its letter, so that the person can change a day or press again; nothing is said to have changed and nothing is asked again;
// fails_when=a refusal closes the form, empties a field, takes the letter away, shows a code or another code's words, is no alert or stands outside the form, or after a refusal what waits is said to have changed or a reading is asked again;
// no_claim=the command is stubbed with each refusal; `draft_changed`, which also asks for the draft again, has a test of its own.
test.each([
  [409, "closed", "This violation is closed."],
  [409, "no_rule", "No rule of this kind is in force for this association."],
  [
    409,
    "before_last_seen",
    "The notice cannot be dated before the day this was last seen.",
  ],
  [
    409,
    "before_last_notice",
    "The notice cannot be dated before the notice before it.",
  ],
  [409, "letter_too_long", "The letter would be too long to store."],
  [409, "something_new", "Could not save. Try again."],
  [422, "validation_error", "Could not save. Try again."],
  [403, "role_not_allowed", "Your role cannot do this."],
])("a refusal of %s %s says: %s", async (status, code, words) => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: () => json(200, DRAFT_ONE),
    [NOTICE_ROUTE]: () => refused(status, code),
  });
  const { props, listAgain } = drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(makeNotice());
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(alert.className).toBe("error");
  expect(form.contains(alert)).toBe(true);
  expect(form.lastElementChild).toBe(alert);
  // The form is as it was, and its buttons can be pressed again.
  expect([noticeDate().value, cureBy().value]).toEqual([
    "2025-02-14",
    "2025-02-28",
  ]);
  expect(letterShown()).toHaveLength(9);
  for (const button of within(form).getAllByRole("button")) {
    expect((button as HTMLButtonElement).disabled).toBe(false);
  }
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(props.readAgain).not.toHaveBeenCalled();
  expect(listAgain).not.toHaveBeenCalled();
  expect(fetched.seen()).toEqual([
    violationRoute(),
    draftRequest("2025-02-14", "2025-02-28"),
    NOTICE_ROUTE,
  ]);
  // A changed day takes the refusal's words away.
  fireEvent.change(cureBy(), { target: { value: "2025-03-01" } });
  expect(
    screen.queryAllByRole("alert").map((one) => one.textContent),
  ).not.toContain(words);
});

// protects=inspection rule 8 as proposed: a person makes the letter they read. Where something was recorded since the draft was made, the command ends `draft_changed`: the form shows the refusal's words, asks for the draft again and shows the letter the command would now make, and makes nothing until the person presses once more; that press sends the new draft's digest;
// fails_when=after `draft_changed` the form shows no words or another code's, does not ask for the draft again, still shows the letter that was read, sends the command again without a press, or the next press sends the first draft's digest;
// no_claim=the two drafts and the command are stubbed; what the server records between a draft and a command is the server's tests'.
test("on draft_changed the form says so, shows the draft anew, and makes nothing until the person presses once more", async () => {
  let drafts = 0;
  let calls = 0;
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: () => {
      drafts += 1;
      return json(200, drafts === 1 ? DRAFT_ONE : DRAFT_CHANGED);
    },
    [NOTICE_ROUTE]: () => {
      calls += 1;
      return calls === 1
        ? refused(409, "draft_changed")
        : carriedOut({ notice_id: NOTICE_ID, number: 1 });
    },
  });
  drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(makeNotice());

  // The words, and the letter the command would now make.
  await screen.findByText(
    /It was seen again on February 13, 2025: A second look\./,
  );
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe(
    "Something was recorded since this draft was made. Read it again.",
  );
  expect(form.contains(alert)).toBe(true);
  expect(letterShown()[4]).toBe(
    "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on February 13, 2025: A second look.",
  );
  expect(asked(fetched.seen(), draftRoute())).toBe(2);
  // Nothing more was sent: one command, with the first draft's digest.
  await waitFor(() => expect(makeNotice().disabled).toBe(false));
  await aMoment();
  expect(calls).toBe(1);
  expect(document.querySelector("form")).not.toBeNull();

  // The person presses once more: the new draft's digest, and it is made.
  await userEvent.click(makeNotice());
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => body.payload.letter_sha256)).toEqual([
    DRAFT_ONE.letter_sha256,
    DRAFT_CHANGED.letter_sha256,
  ]);
  expect(bodies[1]?.idempotency_key).not.toBe(bodies[0]?.idempotency_key);
});

// protects=inspection rule 8 as proposed and what must hold whatever else: the command is sent with the digest the draft that is shown gave, and with no other. Once a day is changed the letter that was read is taken away, and nothing can be sent until the draft of the days the fields now hold is shown; the press then sends that draft's digest with those days;
// fails_when=after a day was changed the earlier letter still stands under the fields, Make notice can be pressed before the new draft is shown, a press that reaches the form sends the earlier draft's digest, alone or with the new days, or the command sent after the new draft holds the earlier digest or the earlier day;
// no_claim=the second draft is held back by the test until it lets it go; the drafts and the command are stubbed.
test("after a day is changed nothing can be sent until the new draft is shown, and then its digest is sent", async () => {
  let letGo: (answer: Response) => void = () => {};
  const held = new Promise<Response>((resolve) => {
    letGo = resolve;
  });
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: draftsBy({
      "2025-02-14 2025-02-28": () => json(200, DRAFT_ONE),
      "2025-02-14 2025-03-07": () => held,
    }),
    [NOTICE_ROUTE]: () => refused(409, "no_rule"),
  });
  drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Please put this right by February 28, 2025.");
  expect(makeNotice().disabled).toBe(false);

  // The day to put it right by is changed, and its draft is on its way.
  fireEvent.change(cureBy(), { target: { value: "2025-03-07" } });
  await screen.findByText("Loading the draft…");
  expect(form.querySelector(".inspection-letter-text")).toBeNull();
  expect(
    screen.queryByText("Please put this right by February 28, 2025."),
  ).toBeNull();
  expect(makeNotice().disabled).toBe(true);
  // A press that reaches the form all the same sends nothing.
  fireEvent.submit(form);
  await aMoment();
  expect(await sentBodies(fetched.calls)).toEqual([]);

  // The new draft arrives: its letter, and now its digest can be sent.
  letGo(json(200, DRAFT_MARCH_7));
  await screen.findByText("Please put this right by March 7, 2025.");
  expect(makeNotice().disabled).toBe(false);
  await userEvent.click(makeNotice());
  await waitForBodies(fetched.calls, 1);
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies[0]?.payload).toEqual({
    violation_id: VIOLATION_ID,
    notice_date: "2025-02-14",
    cure_by: "2025-03-07",
    letter_sha256:
      "4a5b6c7d8e9f00112233445566778899aabbccddeeff0123456789abcdef0123",
  });
  expect(bodies.map((body) => body.payload.letter_sha256)).not.toContain(
    DRAFT_ONE.letter_sha256,
  );
});

// protects=inspection rule 8 as proposed: a draft is of the moment it was asked for. Days the fields held before and hold again are asked for afresh, and the draft that was read for them earlier is not shown in the new one's place: what a person reads, and what a press then sends, is the letter the server gives now;
// fails_when=the form keeps a draft for days the fields have left and shows it again when they return, so that Make notice can be pressed before the draft of now is shown, or sends the digest of the draft that was read before;
// no_claim=the third reading of the draft is held back by the test until it lets it go; the drafts and the command are stubbed.
test("days chosen again are asked for afresh, and the draft read for them before is not shown in the new one's place", async () => {
  let letGo: (answer: Response) => void = () => {};
  const held = new Promise<Response>((resolve) => {
    letGo = resolve;
  });
  let first = true;
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: draftsBy({
      "2025-02-14 2025-02-28": () => {
        if (first) {
          first = false;
          return json(200, DRAFT_ONE);
        }
        return held;
      },
      "2025-02-14 2025-03-07": () => json(200, DRAFT_MARCH_7),
    }),
    [NOTICE_ROUTE]: () => refused(409, "no_rule"),
  });
  drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Please put this right by February 28, 2025.");
  fireEvent.change(cureBy(), { target: { value: "2025-03-07" } });
  await screen.findByText("Please put this right by March 7, 2025.");
  // A little while, so that what the form no longer shows is let go.
  await aMoment();

  // The first days again: asked for again, and nothing shown meanwhile.
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Loading the draft…");
  expect(form.querySelector(".inspection-letter-text")).toBeNull();
  expect(makeNotice().disabled).toBe(true);
  expect(asked(fetched.seen(), draftRoute())).toBe(3);
  fireEvent.submit(form);
  await aMoment();
  expect(await sentBodies(fetched.calls)).toEqual([]);

  // The draft of now arrives, and it is the one a press sends.
  letGo(json(200, DRAFT_CHANGED));
  await screen.findByText(/It was seen again on February 13, 2025/);
  await userEvent.click(makeNotice());
  await waitForBodies(fetched.calls, 1);
  const bodies = await sentBodies<Body>(fetched.calls);
  expect(bodies.map((body) => body.payload.letter_sha256)).toEqual([
    DRAFT_CHANGED.letter_sha256,
  ]);
});

// protects=Bills page rule 5, as this page keeps it: after a command with no answer nothing more is sent until the readings have been asked again: the page's, the pane's and the list's; the form then says that the result is not known, keeps the draft it sent and asks for no new one, so that the same press goes out under the same key and a notice the server did make is not made twice; and where the page's reading fails too, nothing of this view is asked and the form says nothing;
// fails_when=after a call with no answer the form closes as if the notice were made, says that it was refused, sends a second command before the readings were asked again, asks no reading, asks for the draft again, so that the next press could make a second notice, sends the next press under a new key or with another digest, or says that the page has been read again where its reading failed;
// no_claim=the lost answer is a fetch that rejects; the frame's `readAgain` is a spy that answers true and then false: that the frame shows its own failure in the view's place is `Inspections.test.tsx`'s.
test("after a call with no answer the readings are asked again before anything more is sent, and the same press sends the same key", async () => {
  let answers = 0;
  let made = false;
  const fetched = stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        made
          ? violation({ status: "noticed", notices: [NOTICE_ONE] })
          : violation(),
      ),
    [draftRoute()]: () => json(200, DRAFT_ONE),
    [NOTICE_ROUTE]: () => {
      answers += 1;
      if (answers === 2) {
        made = true;
        return carriedOut({ notice_id: NOTICE_ID, number: 1 });
      }
      return lost();
    },
  });
  const readAgain = vi.fn(async () => true);
  const { props, listAgain } = drawPane({ readAgain });
  await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(makeNotice());

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  // The readings were asked again after the call: the page's, the pane's
  // and the list's. No second command, and no second draft.
  expect(readAgain).toHaveBeenCalledTimes(1);
  expect(listAgain).toHaveBeenCalledTimes(1);
  expect(fetched.seen()).toEqual([
    violationRoute(),
    draftRequest("2025-02-14", "2025-02-28"),
    NOTICE_ROUTE,
    violationRoute(),
  ]);
  expect(props.waitingChanged).not.toHaveBeenCalled();
  expect(document.querySelector("form")).not.toBeNull();
  expect(letterShown()).toHaveLength(9);
  expect(makeNotice().disabled).toBe(false);

  // The same press, under the same key: the server answers what it did.
  await userEvent.click(makeNotice());
  await waitFor(() => expect(document.querySelector("form")).toBeNull());
  const [first, second] = await sentBodies<Body>(fetched.calls);
  expect(second?.idempotency_key).toBe(first?.idempotency_key);
  expect(second?.payload).toEqual(first?.payload);
  expect(asked(fetched.seen(), draftRoute())).toBe(1);
  expect(props.waitingChanged).toHaveBeenCalledTimes(1);
  // The pane was read again, and shows the notice.
  await screen.findByText(
    "Notice 1, dated Feb 14, 2025, to put right by Feb 28, 2025",
  );

  // No answer, and the page's reading fails too: the frame then shows its
  // own failure; this view asks nothing more and says nothing.
  readAgain.mockImplementation(async () => false);
  const before = fetched.seen().length;
  await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-03-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-03-28" } });
  await screen.findByText("Notice 1 about the lawn");
  await userEvent.click(makeNotice());
  await waitFor(() => expect(readAgain).toHaveBeenCalledTimes(3));
  await aMoment();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(listAgain).toHaveBeenCalledTimes(2);
  expect(fetched.seen().slice(before)).toEqual([
    draftRequest("2025-03-14", "2025-03-28"),
    NOTICE_ROUTE,
  ]);
});

// protects=a draft that could not be read is said to be that, in the form, and can be asked for again; while there is none, no notice can be made;
// fails_when=a failed reading of the draft shows a letter, shows a refusal's words, lets Make notice be pressed, or "Try again" does not ask again;
// no_claim=the failure is a stubbed answer of 500; the words of this line are the page's own, since the spec gives none.
test("a draft that could not be loaded says so, and can be asked for again", async () => {
  let fails = true;
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, DRAFT_ONE),
  });
  drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the draft. Try again");
  expect(form.contains(alert)).toBe(true);
  expect(form.querySelector(".inspection-letter-text")).toBeNull();
  expect(makeNotice().disabled).toBe(true);
  fails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText("Notice 1 about the lawn");
  expect(asked(fetched.seen(), draftRoute())).toBe(2);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(makeNotice().disabled).toBe(false);
});

// protects=what must hold whatever else: a draft's letter holds what a person typed, an observation, and is shown as text and never set as HTML: markup and a script in it are read back character for character and make no element in the form;
// fails_when=a `b` or a `script` element stands in the form, or a paragraph's text is not the letter's characters;
// no_claim=one draft with two kinds of markup, drawn by jsdom, which runs no script either way.
test("a draft that holds markup is read back as text", async () => {
  const letter =
    "Example Management\n\nThis was seen at the home: <b>weeds</b><script>window.owned = true</script>";
  stubFetch({
    [violationRoute()]: () => json(200, violation()),
    [draftRoute()]: () => json(200, { ...DRAFT_ONE, letter }),
  });
  drawPane();
  const form = await openForm();
  fireEvent.change(noticeDate(), { target: { value: "2025-02-14" } });
  fireEvent.change(cureBy(), { target: { value: "2025-02-28" } });
  await screen.findByText("Example Management");
  expect(letterShown()).toEqual([
    "Example Management",
    "This was seen at the home: <b>weeds</b><script>window.owned = true</script>",
  ]);
  expect(form.querySelector("b, script")).toBeNull();
  expect((window as unknown as { owned?: boolean }).owned).toBeUndefined();
});
