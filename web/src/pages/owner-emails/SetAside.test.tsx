// The form that sets an owner's email aside
// (docs/specs/m4-2-1-owner-emails.md, "The form to set aside", and
// criterion 18): a reason of five, a note for "Other" alone, the one
// command, and in words what came of a call that set nothing aside.
import { fireEvent, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { WAITING_KEY } from "../../shell/waiting";
import { json } from "../../test/helpers";
import type { Detail } from "./reading";
import {
  detail,
  detailOf,
  executed,
  holdWaiting,
  LIST,
  noAnswer,
  open,
  page,
  pane,
  paneButtons,
  refusal,
  row,
  SET_ASIDE,
  SET_ASIDE_PATH,
  type Sent,
  sentTo,
  setAside,
  staff,
  stub,
  waitingIsStale,
} from "./support";

const NEW = row(1, "new");
const ALREADY_FINISHED = "This email is already finished.";

/** The email as it reads once it was set aside. */
function asideNow(reason = "duplicate", note: string | null = null): Detail {
  return detail(
    { ...NEW, status: "set_aside" },
    { handling: setAside({ reason, note }) },
  );
}

/** Opens the form by the pane's button. */
async function openTheForm(): Promise<void> {
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Set aside" }),
  );
}

function reason(): HTMLSelectElement {
  return within(pane()).getByLabelText("Reason") as HTMLSelectElement;
}

/** The reason a finished email shows under its text, or nothing while the
 * email still waits. */
function shownReason(): string | undefined {
  return pane().querySelector(".owner-email-reason")?.textContent ?? undefined;
}

/** The form's own button: the one that sends it. */
function send(): HTMLButtonElement {
  return pane().querySelector(
    '.owner-email-aside-form button[type="submit"]',
  ) as HTMLButtonElement;
}

/** How often the page said that what waits has changed. */
function saidTimes(said: { mock: { calls: unknown[][] } }): number {
  return said.mock.calls.filter(
    ([filters]) =>
      JSON.stringify((filters as { queryKey?: unknown })?.queryKey) ===
      JSON.stringify(WAITING_KEY),
  ).length;
}

// protects=M4-2-1 criterion 18, "The form to set aside", and look rule 14: "Set aside" opens its form in the place of the email's two buttons, with the keyboard's place in its first field: Reason, the five of the one table in its order, each sending the stored value, and the buttons "Set aside" and "Cancel"; Cancel closes it, sends nothing and puts the keyboard's place back on the button; the form sends `set_owner_email_aside` with the email, the reason and a note of null, under the key `keyFor` gives the user, the command and the email; the pane then shows the email as set aside, and the page says once that what waits has changed;
// fails_when=the form is open before the button is pressed or stands beside the two buttons, a reason is missing, out of order or worded otherwise, Note is drawn for a reason other than "Other", Cancel sends something, the payload names another email or reason or leaves the note out, the key is not `keyFor`'s, the pane still shows the email as one that waits, or the count's key is not invalidated exactly once;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here. That the server finishes the email once is the server's test.
test("Set aside opens its form in place, sends the one command, and the pane then shows the email as set aside", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = detail(NEW);
  const { calls, seen } = stub({
    [LIST]: () => json(200, page([{ ...NEW, status: current.status }])),
    [detailOf(NEW)]: () => json(200, current),
    [SET_ASIDE]: () => {
      current = asideNow();
      return executed({ handling_id: "01960000-0000-7000-8000-0000000000d7" });
    },
  });
  const user = staff("accountant");
  await open(user, NEW);
  holdWaiting();
  expect(pane().querySelector("form")).toBeNull();

  await openTheForm();
  // In the place of the two buttons: the form, and its own two.
  expect(pane().querySelector(".owner-email-next")).toBeNull();
  expect(paneButtons()).toEqual(["Set aside", "Cancel"]);
  expect(send().textContent).toBe("Set aside");
  expect(document.activeElement).toBe(reason());
  expect(
    Array.from(reason().options).map((option) => [option.value, option.text]),
  ).toEqual([
    ["no_reply_needed", "No reply needed"],
    ["not_for_us", "Not for us"],
    ["answered_another_way", "Answered another way"],
    ["duplicate", "A duplicate"],
    ["other", "Other"],
  ]);
  expect(reason().value).toBe("no_reply_needed");
  // No note for a reason that takes none.
  expect(within(pane()).queryByLabelText("Note")).toBeNull();

  // Cancel: the two buttons again, the keyboard's place on "Set aside",
  // and nothing sent.
  await userEvent.click(within(pane()).getByRole("button", { name: "Cancel" }));
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
  expect(document.activeElement).toBe(
    within(pane()).getByRole("button", { name: "Set aside" }),
  );
  expect(await sentTo(calls, SET_ASIDE_PATH)).toEqual([]);

  await openTheForm();
  await userEvent.selectOptions(reason(), "A duplicate");
  await userEvent.click(send());
  await waitFor(() => expect(shownReason()).toBe("A duplicate"));

  const sent = await sentTo(calls, SET_ASIDE_PATH);
  expect(sent).toHaveLength(1);
  const [{ idempotency_key: key, payload }] = sent as [Sent];
  expect(payload).toEqual({
    email_id: NEW.id,
    reason: "duplicate",
    note: null,
  });
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "set_owner_email_aside", rowId: NEW.id },
      payload,
    ),
  );
  // The pane shows the email as it now is, and offers nothing.
  expect(pane().querySelector(".owner-email-outcome .pill")?.textContent).toBe(
    "Set aside",
  );
  expect(paneButtons()).toEqual([]);
  // The email and the list were asked again, and the row follows.
  expect(
    seen().filter((request) => request === `GET /api/owner-emails/${NEW.id}`),
  ).toHaveLength(2);
  expect(
    seen().filter((request) => request.startsWith(`${LIST}?`)),
  ).toHaveLength(2);
  await waitFor(() =>
    expect(
      document.querySelector(".owner-email-table .pill")?.textContent,
    ).toBe("Set aside"),
  );
  // What waits has changed: said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
});

// protects=M4-2-1 criterion 18, "The form to set aside": Note is drawn for "Other" alone and is required there: left empty, or holding only white space or a NUL character, nothing is sent and the keyboard's place is put in it; a note is sent as text, without a NUL character and without the white space around it, and for every other reason the note is null, also where one was typed before the reason was changed;
// fails_when=Note is drawn for another reason or is not drawn for "Other", "Other" is sent with no note or with white space, a NUL character or the white space around a note reaches the payload, or a note typed for "Other" is sent with another reason, which the command's payload refuses;
// no_claim=requests are stubbed; that the payload refuses a note with another reason and a missing one with "Other" is the server's test.
test("Note is for Other alone and is required there, and is sent without a NUL character", async () => {
  let current = detail(NEW);
  const { calls } = stub({
    [LIST]: () => json(200, page([{ ...NEW, status: current.status }])),
    [detailOf(NEW)]: () => json(200, current),
    [SET_ASIDE]: () => {
      current = asideNow("other", "The owner called the office");
      return executed({ handling_id: "01960000-0000-7000-8000-0000000000d7" });
    },
  });
  const first = await open(staff("manager"), NEW);
  await openTheForm();
  await userEvent.selectOptions(reason(), "Other");
  const note = within(pane()).getByLabelText("Note") as HTMLInputElement;
  expect(note.required).toBe(true);
  expect(note.value).toBe("");

  // White space and a NUL character are no note: nothing is sent.
  fireEvent.change(note, { target: { value: " \u0000 " } });
  await userEvent.click(send());
  expect(document.activeElement).toBe(note);
  expect(await sentTo(calls, SET_ASIDE_PATH)).toEqual([]);

  // A note typed for "Other" is not sent with another reason.
  fireEvent.change(note, { target: { value: "The owner called" } });
  await userEvent.selectOptions(reason(), "Not for us");
  expect(within(pane()).queryByLabelText("Note")).toBeNull();
  current = detail(NEW);
  await userEvent.click(send());
  await waitFor(async () =>
    expect(await sentTo(calls, SET_ASIDE_PATH)).toHaveLength(1),
  );
  expect((await sentTo(calls, SET_ASIDE_PATH))[0]?.payload).toEqual({
    email_id: NEW.id,
    reason: "not_for_us",
    note: null,
  });
  first.unmount();
  queryClient.clear();

  // "Other", with a note that holds a NUL character and white space
  // around it.
  current = detail(NEW);
  await open(staff("manager"), NEW);
  await openTheForm();
  await userEvent.selectOptions(reason(), "Other");
  fireEvent.change(within(pane()).getByLabelText("Note"), {
    target: { value: "  The owner\u0000 called the office\u0000 " },
  });
  await userEvent.click(send());
  await waitFor(() => expect(shownReason()).toBe("Other"));
  expect(pane().querySelector(".owner-email-aside-note")?.textContent).toBe(
    "The owner called the office",
  );
  const sent = (await sentTo(calls, SET_ASIDE_PATH))[1] as Sent;
  expect(sent.payload).toEqual({
    email_id: NEW.id,
    reason: "other",
    note: "The owner called the office",
  });
  expect(JSON.stringify(sent)).not.toContain("\\u0000");
  // The reason and the note stand under the email, as text.
  expect(
    Array.from(pane().querySelectorAll(".owner-email-outcome > *")).map(
      (part) => part.className,
    ),
  ).toEqual([
    "pill grey",
    "owner-email-reason",
    "owner-email-aside-note",
    "owner-email-by",
  ]);
});

// protects=M4-2-1, "An open email": an email a command of the pane finished is never shown again as one that waits: where the email cannot be read again after it was set aside, the pane says that it could not be loaded, with a way to try again, and offers neither of the two buttons of an email that waits nor a form; once it is read it is shown as set aside; and what waits was said to have changed, once, when the command was carried out;
// fails_when=after a command that was carried out and a reading that failed the pane still shows the email with "Write a reply" and "Set aside", or the form, so that a second ending is tried; the count's key is not invalidated because the reading failed; or the email is not shown as set aside once it can be read;
// no_claim=requests are stubbed, with the email's reading failing once after the command.
test("an email that was set aside and cannot be read again is not shown as one that waits", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = detail(NEW);
  let readFails = false;
  const { calls } = stub({
    [LIST]: () => json(200, page([{ ...NEW, status: current.status }])),
    [detailOf(NEW)]: () =>
      readFails ? json(500, { detail: "down" }) : json(200, current),
    [SET_ASIDE]: () => {
      current = asideNow("no_reply_needed");
      readFails = true;
      return executed({ handling_id: "01960000-0000-7000-8000-0000000000d7" });
    },
  });
  await open(staff("manager"), NEW);
  holdWaiting();
  await openTheForm();
  await userEvent.click(send());

  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the email. Try again");
  // Nothing of an email that waits: no form, and neither of its buttons.
  expect(pane().querySelector("form")).toBeNull();
  expect(paneButtons()).toEqual(["Try again"]);
  expect(pane().querySelector(".owner-email-text")).toBeNull();
  // The command was carried out: what waits has changed, said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);

  // Read again, it is shown as set aside.
  readFails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await waitFor(() => expect(shownReason()).toBe("No reply needed"));
  expect(paneButtons()).toEqual([]);
  expect(await sentTo(calls, SET_ASIDE_PATH)).toHaveLength(1);
  expect(saidTimes(said)).toBe(1);
});

// protects=M4-2-1 criterion 18, "The form to set aside": a call that set nothing aside says why, in the form, which stays as it was filled: `already_finished` and `duplicate` in the table's words, a role that may not, a body the payload would not take and a call that failed in the questionnaires' page's words; a call that got no answer says so in that page's words and sends nothing more until the email and the list have been asked again; and none of these says that what waits has changed. Where the email reads as finished after a call with no answer, the command was carried out after all: the pane shows it so, and what waits is said to have changed, once;
// fails_when=a refusal's words differ from the table's or the questionnaires' page's by a letter, a refusal closes the form or changes the reason, the form can be sent while a result is not known, the count's key is invalidated by a refusal or by a call with no answer that changed nothing, or is not invalidated, or is invalidated twice, when the email reads as finished after a call with no answer;
// no_claim=requests are stubbed. That two calls for one email end `already_finished` or `duplicate` is the server's test.
test("each call that set nothing aside says why and keeps the form, and what waits is not said to have changed", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer: () => Response = noAnswer;
  let readFails = true;
  let current = detail(NEW);
  const { calls, seen } = stub({
    [LIST]: () => json(200, page([{ ...NEW, status: current.status }])),
    [detailOf(NEW)]: () =>
      readFails && seen().some((one) => one.startsWith("POST"))
        ? json(500, { detail: "down" })
        : json(200, current),
    [SET_ASIDE]: () => answer(),
  });
  await open(staff("manager"), NEW);
  holdWaiting();
  await openTheForm();
  await userEvent.selectOptions(reason(), "Answered another way");

  // No answer, and the email cannot be asked again: nothing more is sent.
  await userEvent.click(send());
  expect((await within(pane()).findByRole("alert")).textContent).toBe(
    "The result is not known. The list could not be refreshed.Refresh the list",
  );
  expect(send().disabled).toBe(true);
  await userEvent.click(send());
  expect(await sentTo(calls, SET_ASIDE_PATH)).toHaveLength(1);
  // Once they have been asked again, and the email still waits, the same
  // call can be sent, and goes out under the key it had.
  readFails = false;
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "The result is not known. The list has been refreshed.",
    ),
  );
  expect(send().disabled).toBe(false);
  expect(reason().value).toBe("answered_another_way");

  const refusals: [number, string, string][] = [
    [409, "already_finished", ALREADY_FINISHED],
    [409, "duplicate", ALREADY_FINISHED],
    [403, "forbidden", "Your role cannot do this."],
    [422, "validation_error", "Could not save. Try again."],
    [500, "internal_error", "Could not save. Try again."],
    [404, "not_found", "Could not save. Try again."],
  ];
  for (const [status, code, words] of refusals) {
    answer = () => refusal(status, code);
    await userEvent.click(send());
    await waitFor(() =>
      expect(
        within(pane()).getByRole("alert").textContent,
        `${status} ${code}`,
      ).toBe(words),
    );
    await waitFor(() => expect(send().disabled).toBe(false));
    // The form stays, as it was filled.
    expect(reason().value, code).toBe("answered_another_way");
  }
  const sent = await sentTo(calls, SET_ASIDE_PATH);
  expect(sent).toHaveLength(7);
  // Every one the same call, under the one key.
  expect(new Set(sent.map((one) => JSON.stringify(one))).size).toBe(1);
  // Nothing of all that said that what waits has changed.
  expect(waitingIsStale()).toBe(false);
  expect(saidTimes(said)).toBe(0);

  // No answer once more, and this time the email reads as set aside: the
  // command was carried out after all.
  answer = () => {
    current = asideNow("answered_another_way");
    return noAnswer();
  };
  await userEvent.click(send());
  await waitFor(() => expect(shownReason()).toBe("Answered another way"));
  expect(pane().querySelector(".owner-email-outcome .pill")?.textContent).toBe(
    "Set aside",
  );
  expect(pane().querySelector("form")).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
});
