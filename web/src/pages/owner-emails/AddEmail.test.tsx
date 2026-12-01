// The form that adds an owner's email
// (docs/specs/m4-2-1-owner-emails.md, "The form to add one", and criterion
// 18): it waits behind its button, says what may be typed, sends the one
// command under a key of the form's own, opens the email it added, and
// says in words what came of a call that added nothing.
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { WAITING_KEY } from "../../shell/waiting";
import { json } from "../../test/helpers";
import {
  address,
  detail,
  detailOf,
  executed,
  holdWaiting,
  LIST,
  noAnswer,
  page,
  RECEIVE,
  RECEIVE_PATH,
  refusal,
  renderPage,
  row,
  type Sent,
  sentTo,
  staff,
  stub,
  waitingIsStale,
} from "./support";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const OPEN = "Add an owner's email";
const MADE_UP_ONLY =
  "Use made-up text only. What you add is kept for good and is read by everyone who signs in here.";
const MAY_BE_ADDED =
  "This email may have been added already. Look for it in the list before you add it again.";
const FROM = "Imogen Vale <imogen.vale@example.com>";
// A source key the form makes: `form:` and a UUID.
const SOURCE_KEY =
  /^form:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

const ADDED = row(9, "new");
const OTHER = row(1, "new", { subject: "Late fees" });

/** Opens the form by the page's button, once the list is there. */
async function openTheForm(): Promise<void> {
  await userEvent.click(await screen.findByRole("button", { name: OPEN }));
}

function field(label: "From" | "Received" | "Subject" | "Message") {
  return screen.getByLabelText(label) as HTMLInputElement | HTMLTextAreaElement;
}

function type(label: Parameters<typeof field>[0], value: string): void {
  fireEvent.change(field(label), { target: { value } });
}

/** Fills the three fields that start empty. */
function fill(subject = "A second dog"): void {
  type("From", FROM);
  type("Subject", subject);
  type("Message", "May I keep a second dog?");
}

/** The form's own button: the one that sends it. */
function add(): HTMLButtonElement {
  return document.querySelector(
    '.owner-email-form button[type="submit"]',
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

// protects=M4-2-1 criterion 18, "The form to add one", and look rule 14: the form waits behind the button "Add an owner's email" and opens in place, with the keyboard's place in its first field; above its fields it says, for everyone, to use made-up text only; its fields are From, Received, which holds the reader's own day by `today()` to begin with, Subject and Message; Cancel closes it, sends nothing and puts the keyboard's place back on the button; and the form sends `receive_owner_email` with what was typed, under the key `keyFor` gives the command and its payload, with a source key of `form:` and a UUID; it then opens the email it added, with the list's choice kept, and says once that what waits has changed;
// fails_when=the form is open before the button is pressed, the sentence is missing or changed, a field is missing, out of order or named otherwise, Received starts empty or with a day the page read from a clock of its own, Cancel sends something or leaves the keyboard's place nowhere, the payload lacks a field, holds another or changes what was typed, the source key is not of that form, the key is not `keyFor`'s, the new email is not opened, the choice of the address is dropped, or the count's key is not invalidated exactly once;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here. That the server stores the email as it came is the server's test.
test("the form waits behind its button, says what may be typed, and adds an email that it then opens", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let list = [OTHER];
  const { calls, seen } = stub({
    [LIST]: () => json(200, page(list)),
    [RECEIVE]: () => {
      list = [ADDED, OTHER];
      return executed({ email_id: ADDED.id });
    },
    [detailOf(ADDED)]: () => json(200, detail(ADDED)),
  });
  const user = staff("accountant");
  renderPage(user, "/owner-emails?status=all");
  holdWaiting();
  const opener = await screen.findByRole("button", { name: OPEN });
  // Behind its button: no form, and no field.
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryByLabelText("From")).toBeNull();

  await userEvent.click(opener);
  const form = document.querySelector("form.owner-email-form") as HTMLElement;
  // The sentence, above the fields.
  expect(
    Array.from(form.children).map((part) =>
      part.tagName === "LABEL"
        ? (part.firstChild?.textContent ?? "")
        : `${part.tagName.toLowerCase()}.${part.className}`,
    ),
  ).toEqual([
    "p.owner-email-note",
    "From",
    "Received",
    "Subject",
    "Message",
    "div.form-buttons",
  ]);
  expect(form.firstElementChild?.textContent).toBe(MADE_UP_ONLY);
  // The reader's own day to begin with, and the rest empty.
  expect(field("Received").value).toBe("2026-12-15");
  expect(field("Received").getAttribute("type")).toBe("date");
  expect(field("From").value).toBe("");
  expect(field("Subject").value).toBe("");
  expect(field("Message").value).toBe("");
  expect(field("Message").tagName).toBe("TEXTAREA");
  // The keyboard's place is in the first field, and the button that
  // opened the form is not drawn beside it.
  expect(document.activeElement).toBe(field("From"));
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual([OPEN, "Cancel"]);
  expect(add().textContent).toBe(OPEN);

  // Cancel: closed, nothing sent, and the keyboard's place on the button.
  fill();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(document.querySelector("form")).toBeNull();
  expect(await sentTo(calls, RECEIVE_PATH)).toEqual([]);
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: OPEN }),
  );
  expect(waitingIsStale()).toBe(false);

  // Opened again it starts empty, and is sent with what was typed.
  await openTheForm();
  expect(field("From").value).toBe("");
  fill();
  type("Received", "2025-03-05");
  await userEvent.click(add());
  await screen.findByRole("heading", { level: 2, name: "A second dog" });

  const sent = await sentTo(calls, RECEIVE_PATH);
  expect(sent).toHaveLength(1);
  const [{ idempotency_key: key, payload }] = sent as [Sent];
  expect(Object.keys(payload).sort()).toEqual([
    "body",
    "from_address",
    "received_date",
    "source_key",
    "subject",
  ]);
  expect(payload).toEqual({
    source_key: payload.source_key,
    received_date: "2025-03-05",
    from_address: FROM,
    subject: "A second dog",
    body: "May I keep a second dog?",
  });
  expect(payload.source_key).toMatch(SOURCE_KEY);
  // The key is the one `keyFor` gives the command and its payload.
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "receive_owner_email", rowId: "form" },
      payload,
    ),
  );

  // The new email is open, with the list's choice kept, the form is
  // closed, and the list was asked again.
  expect(address()).toBe(`/owner-emails/${ADDED.id}?status=all`);
  expect(document.querySelector("form")).toBeNull();
  expect(
    seen().filter((request) => request.startsWith(`${LIST}?`)),
  ).toHaveLength(2);
  // What waits has changed: said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
});

// protects=M4-2-1 criterion 18, "The form to add one": the same email sent again after no answer is a replay: a second press sends the same idempotency key and the same source key; a call that got no answer says so in the questionnaires' page's words and sends nothing more until the list has been asked again; a call that ends `duplicate`, the form's own key sent again with a field changed, keeps the form open and says that the email may have been added already; a body the payload would not take, a 403 and a 500 read in the questionnaires' page's words; once the form was closed and opened again it has another source key, so that an email typed twice is two emails; and what waits is said to have changed after the email was added, once, and not after a refusal or a call with no answer;
// fails_when=a second press after no answer goes out under another key or another source key, the form can be sent while the list could not be asked again, the words for no answer, for `duplicate`, for a 422, a 403 or a 500 differ by a letter, a refusal closes the form or empties a field, the source key changes while the form stays open or stays the same after it was closed and opened, or the count's key is invalidated by a refusal or by a call with no answer;
// no_claim=requests are stubbed: that the server ends a repeated source key `duplicate` and replays a repeated key is the server's test.
test("a second press after no answer is the same call, a duplicate says so, and a form opened again is another email", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer: () => Response = noAnswer;
  let listFails = true;
  let list = [OTHER];
  const { calls, seen } = stub({
    [LIST]: () =>
      listFails && seen().some((one) => one.startsWith("POST"))
        ? json(500, { detail: "down" })
        : json(200, page(list)),
    [RECEIVE]: () => answer(),
    [detailOf(ADDED)]: () => json(200, detail(ADDED)),
  });
  renderPage(staff("admin"));
  holdWaiting();
  await openTheForm();
  fill();

  // No answer, and the list cannot be asked again: nothing more is sent.
  await userEvent.click(add());
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The list could not be refreshed.Refresh the list",
  );
  expect(add().disabled).toBe(true);
  expect(screen.getByRole("button", { name: "Cancel" })).toHaveProperty(
    "disabled",
    true,
  );
  await userEvent.click(add());
  expect(await sentTo(calls, RECEIVE_PATH)).toHaveLength(1);
  // Once the list has been asked again, the same email can be sent.
  listFails = false;
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "The result is not known. The list has been refreshed.",
    ),
  );
  expect(add().disabled).toBe(false);

  // The second press: the same key and the same source key. No answer
  // again, and the list is read at once this time.
  await userEvent.click(add());
  await waitFor(async () =>
    expect(await sentTo(calls, RECEIVE_PATH)).toHaveLength(2),
  );
  await waitFor(() => expect(add().disabled).toBe(false));
  const [first, second] = (await sentTo(calls, RECEIVE_PATH)) as [Sent, Sent];
  expect(second).toEqual(first);
  expect(second.idempotency_key).toBe(first.idempotency_key);
  expect(second.payload.source_key).toBe(first.payload.source_key);
  expect(first.payload.source_key).toMatch(SOURCE_KEY);

  // A field is changed and the form is sent again: another key, the same
  // source key, and the server ends it `duplicate`. The form stays open,
  // as it was typed, and says so.
  type("Subject", "A second dog, again");
  answer = () => refusal(409, "duplicate");
  await userEvent.click(add());
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(MAY_BE_ADDED),
  );
  const third = (await sentTo(calls, RECEIVE_PATH))[2] as Sent;
  expect(third.idempotency_key).not.toBe(first.idempotency_key);
  expect(third.payload.source_key).toBe(first.payload.source_key);
  expect(field("From").value).toBe(FROM);
  expect(field("Subject").value).toBe("A second dog, again");
  expect(field("Message").value).toBe("May I keep a second dog?");

  // What the table does not list, in the questionnaires' page's words.
  const refusals: [number, string, string][] = [
    [403, "forbidden", "Your role cannot do this."],
    [422, "validation_error", "Could not save. Try again."],
    [500, "internal_error", "Could not save. Try again."],
    [409, "something_else", "Could not save. Try again."],
    // `duplicate` under another status is no duplicate.
    [500, "duplicate", "Could not save. Try again."],
  ];
  for (const [status, code, words] of refusals) {
    answer = () => refusal(status, code);
    await waitFor(() => expect(add().disabled).toBe(false));
    await userEvent.click(add());
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent, `${status} ${code}`).toBe(
        words,
      ),
    );
    expect(document.querySelector("form.owner-email-form")).not.toBeNull();
    expect(field("Subject").value).toBe("A second dog, again");
  }
  // Nothing of all that said that what waits has changed.
  expect(waitingIsStale()).toBe(false);
  expect(saidTimes(said)).toBe(0);
  const before = await sentTo(calls, RECEIVE_PATH);
  expect(new Set(before.map((one) => one.payload.source_key)).size).toBe(1);

  // Closed and opened again: another source key, and the email is added.
  await waitFor(() => expect(add().disabled).toBe(false));
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await openTheForm();
  fill();
  answer = () => {
    list = [ADDED, OTHER];
    return executed({ email_id: ADDED.id });
  };
  await userEvent.click(add());
  await screen.findByRole("heading", { level: 2, name: "A second dog" });
  const all = await sentTo(calls, RECEIVE_PATH);
  const last = all[all.length - 1] as Sent;
  expect(last.payload.source_key).toMatch(SOURCE_KEY);
  expect(last.payload.source_key).not.toBe(first.payload.source_key);
  expect(last.idempotency_key).not.toBe(first.idempotency_key);
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
});

// protects=M4-2-1 criterion 18 and the known limit of a NUL character: the form takes a NUL character out of every text it sends, the sender's line, the subject and the message, and the white space around each, as the questionnaire's form does, and changes nothing else of a text: a line break inside a message stays; a field that holds nothing but white space or a NUL is empty, and a required one then sends nothing and takes the keyboard's place;
// fails_when=a NUL character reaches the payload in any of the three texts, a text is sent with the white space around it, a line break or a letter inside a text is changed, or a form whose sender's line or message is only white space is sent;
// no_claim=requests are stubbed; that a call made by hand with a NUL records nothing is the known limit, and not this form's to change.
test("a NUL character is taken out of every text the form sends, and a required field of white space sends nothing", async () => {
  const { calls } = stub({
    [LIST]: () => json(200, page([OTHER])),
    [RECEIVE]: () => executed({ email_id: ADDED.id }),
    [detailOf(ADDED)]: () => json(200, detail(ADDED)),
  });
  renderPage(staff("manager"));
  await openTheForm();

  // White space alone is no sender's line: nothing is sent, and the
  // keyboard's place is put in the field.
  type("From", " \u0000 ");
  type("Message", "May I keep a second dog?");
  await userEvent.click(add());
  expect(document.activeElement).toBe(field("From"));
  // Nor is it a message.
  type("From", FROM);
  type("Message", "\u0000\n ");
  await userEvent.click(add());
  expect(document.activeElement).toBe(field("Message"));
  expect(await sentTo(calls, RECEIVE_PATH)).toEqual([]);

  type("From", `  Imogen\u0000 Vale <imogen.vale@example.com>\u0000 `);
  type("Subject", "\u0000A second\u0000 dog ");
  type("Message", " May I keep\u0000 a second dog?\n\nImogen\u0000 Vale\n");
  await userEvent.click(add());
  await screen.findByRole("heading", { level: 2, name: "A second dog" });
  const [sent] = (await sentTo(calls, RECEIVE_PATH)) as [Sent];
  expect(sent.payload.from_address).toBe(FROM);
  expect(sent.payload.subject).toBe("A second dog");
  expect(sent.payload.body).toBe("May I keep a second dog?\n\nImogen Vale");
  expect(JSON.stringify(sent)).not.toContain("\\u0000");
});
