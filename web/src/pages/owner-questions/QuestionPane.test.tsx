// An open question of the Owner questions page
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): each of
// its states, a former owner's, who is offered what, the two commands with
// their payloads and keys, and what each failure says and keeps.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { OWNER_QUESTION, pillClass } from "../../states";
import { json } from "../../test/helpers";
import type { Detail } from "./reading";
import {
  ACTING,
  CLOSE,
  CLOSE_PATH,
  detail,
  detailOf,
  executed,
  handling,
  holdWaiting,
  LIST,
  LIST_PATH,
  noAnswer,
  open,
  page,
  pane,
  paneButtons,
  REPLY,
  REPLY_PATH,
  ROLES,
  refusal,
  renderPage,
  row,
  saidWaitingChanged,
  sentTo,
  staff,
  stub,
  TEXT,
  waitingIsStale,
} from "./support";

const NEW = row(1, "new");
const REPLIED = row(1, "replied");
const CLOSED = row(1, "closed");
const HANDLING_ID = "01960000-0000-7000-8000-0000000000d9";
const TYPED = "Yes, you may.\nTell us the colour.";
const FIRST_WORDS = "Somebody has already finished this question.";

function box(): HTMLTextAreaElement {
  return within(pane()).getByLabelText("Your reply") as HTMLTextAreaElement;
}

function button(name: string): HTMLButtonElement {
  return within(pane()).getByRole("button", { name }) as HTMLButtonElement;
}

function type(text: string) {
  fireEvent.change(box(), { target: { value: text } });
}

/** The texts of what a person wrote, as the pane shows them. */
function replies(): (string | null)[] {
  return Array.from(pane().querySelectorAll(".owner-question-reply")).map(
    (one) => one.textContent,
  );
}

/** A server whose question changes as a test says. */
function server(
  answer: () => Response | Promise<Response>,
  start: Detail = detail(NEW),
) {
  const state = { current: start, readFails: false };
  const stubbed = stub({
    [LIST]: () => json(200, page([{ ...NEW, status: state.current.status }])),
    [detailOf(NEW)]: () =>
      state.readFails ? json(500, {}) : json(200, state.current),
    [REPLY]: answer,
    [CLOSE]: answer,
  });
  return { ...stubbed, state };
}

// protects=M4-3, "What the staff see": a question shows its association, home, asker, time, state and whole text; a new one says "The assistant has not read this yet."; a replied one shows the reply with who and when; a closed one who closed it and when; and a text that holds a tag is shown as those characters;
// fails_when=a fact is missing, a text loses its line breaks or becomes markup, a finished question says that nothing has read it or offers a form, or a state's pill is not the table's;
// no_claim=the answers are stubbed; that line breaks are drawn is the style sheet's.
test.each([
  [NEW, null],
  [REPLIED, "Replied by Dana Whitcombe · Dec 6, 2026"],
  [CLOSED, "Closed by Dana Whitcombe · Dec 6, 2026"],
])("the pane of a question by its state: $status", async (of, by) => {
  stub({ [detailOf(of)]: () => json(200, detail(of)) });
  await open(staff("manager"), of);
  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe(
    "Question from Imogen Vale",
  );
  const facts = Array.from(pane().querySelectorAll("dd"));
  expect(facts[0]?.textContent).toBe("Abbott Townhomes");
  expect(facts[1]?.textContent).toBe("101");
  expect(facts[2]?.querySelector("time")?.dateTime).toBe(
    "2026-12-05T17:03:11.000000Z",
  );
  expect(facts[3]?.querySelector(".pill")?.className).toBe(
    pillClass(OWNER_QUESTION[of.status]),
  );
  expect(facts[3]?.textContent).toBe(OWNER_QUESTION[of.status].text);
  expect(pane().querySelector(".owner-question-text")?.textContent).toBe(TEXT);
  expect(pane().querySelector("b, i")).toBeNull();
  expect(pane().textContent).not.toContain("no longer owns");

  const unread = within(pane()).queryByText(
    "The assistant has not read this yet.",
  );
  const line = pane().querySelector(".owner-question-by");
  if (by === null) {
    expect(unread).not.toBeNull();
    expect(line).toBeNull();
    expect(paneButtons()).toEqual(["Reply", "Close without a reply"]);
  } else {
    expect(unread).toBeNull();
    expect(line?.textContent?.startsWith(by)).toBe(true);
    expect(line?.querySelector("time")?.dateTime).toBe(
      "2026-12-06T18:30:00.000000Z",
    );
    expect(paneButtons()).toEqual([]);
    expect(pane().querySelector("form")).toBeNull();
  }
  expect(replies()).toEqual(of === REPLIED ? [handling().reply] : []);
});

// protects=M4-3: of an asker who does not own the home today the pane says that they will not see a reply here;
// fails_when=the sentence is missing or worded otherwise;
// no_claim=who owns a home today is the server's.
test("a former owner's question says that a reply will not be seen", async () => {
  stub({
    [detailOf(NEW)]: () => json(200, detail(NEW, { asker_owns_home: false })),
  });
  await open(staff("manager"), NEW);
  expect(pane().querySelector(".owner-question-former")?.textContent).toBe(
    "This owner no longer owns this home and will not see a reply here.",
  );
});

// protects=M4-3 and look rule 4: the three roles are offered the form; the read-only role and a page with no session are offered no form and no button, and the page asks nothing about the session;
// fails_when=a reader is drawn a button or the text box, a role that may act is not, or the page asks who is signed in;
// no_claim=that the server refuses the read-only role is the server's test.
test("a reader who may not act is offered no form and no button", async () => {
  for (const user of [...ROLES.map((role) => staff(role)), null]) {
    const { seen } = server(noAnswer);
    const view = await open(user, NEW);
    const acts = user !== null && ACTING.includes(user.role);
    expect(paneButtons()).toEqual(
      acts ? ["Reply", "Close without a reply"] : [],
    );
    expect(pane().querySelector("form") !== null).toBe(acts);
    expect(
      within(pane()).getByText("The assistant has not read this yet."),
    ).toBeTruthy();
    expect([...seen()].sort()).toEqual([
      "GET /api/associations?limit=200",
      `GET ${LIST_PATH}/${NEW.id}`,
      `GET ${LIST_PATH}?status=waiting&limit=50`,
    ]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M4-3: a question that does not exist and an address with no id say so, and one that could not be read can be asked again;
// fails_when=a 404 reads as a failure, or a failure as no question;
// no_claim=the answers are stubbed.
test("no such question, and one that could not be read", async () => {
  let status = 404;
  stub({
    [detailOf(NEW)]: () =>
      status === 200 ? json(200, detail(NEW)) : json(status, {}),
  });
  for (const none of [404, 422]) {
    status = none;
    const view = renderPage(staff("manager"), `/owner-questions/${NEW.id}`);
    expect(await screen.findByText("No such question.")).toBeTruthy();
    view.unmount();
    queryClient.clear();
  }
  status = 500;
  renderPage(staff("manager"), `/owner-questions/${NEW.id}`);
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the question. Try again");
  status = 200;
  await userEvent.click(within(alert).getByRole("button"));
  expect(await screen.findByRole("heading", { level: 2 })).toBeTruthy();
});

// protects=M4-3, "The commands": Reply sends `reply_to_owner_question` once, with the question and the text without its outer white space or a NUL character, under `keyFor`'s key; both buttons are disabled while it is away; the pane then shows the reply; and the list, the question and the count of what waits are asked again, the count once;
// fails_when=an empty reply is sent, a second press sends again, the payload holds another name or value, the key is another, the note on the portal is missing, the box takes more than 4,000 characters, or a reading is left as it was;
// no_claim=requests are stubbed and no shell is drawn: the invalidated key asks nothing here.
test("Reply sends the one command, and the pane then shows the reply", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let release: (response: Response) => void = () => {};
  const { calls, seen, state } = server(
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  const user = staff("accountant");
  await open(user, NEW);
  holdWaiting();
  expect(
    within(pane()).getByText(
      "The owner reads this in the portal. Nothing is emailed.",
    ).nextElementSibling?.tagName,
  ).toBe("LABEL");
  expect(box().maxLength).toBe(4000);

  // White space is no reply.
  type(" \u0000\n ");
  await userEvent.click(button("Reply"));
  expect(document.activeElement).toBe(box());
  expect(await sentTo(calls, REPLY_PATH)).toEqual([]);

  type(`  ${TYPED}\u0000 \n`);
  fireEvent.click(button("Reply"));
  fireEvent.click(button("Reply"));
  await waitFor(() => expect(button("Reply").disabled).toBe(true));
  expect(button("Close without a reply").disabled).toBe(true);
  const payload = { question_id: NEW.id, reply: TYPED };
  expect(await sentTo(calls, REPLY_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        { userId: user.id, command: "reply_to_owner_question", rowId: NEW.id },
        payload,
      ),
      payload,
    },
  ]);

  state.current = detail(REPLIED, { handling: handling({ reply: TYPED }) });
  release(executed({ handling_id: HANDLING_ID }));
  await waitFor(() => expect(replies()).toEqual([TYPED]));
  expect(paneButtons()).toEqual([]);
  expect(pane().textContent).not.toContain("was not saved");
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { level: 2 }),
    ),
  );
  expect(
    seen().filter((one) => one === `GET ${LIST_PATH}/${NEW.id}`),
  ).toHaveLength(2);
  expect(seen().filter((one) => one.startsWith(`${LIST}?`))).toHaveLength(2);
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3, "The commands": "Close without a reply" asks in the page first and sends nothing; Cancel sends nothing and gives the keyboard's place back; the confirming press sends `close_owner_question` once with the question alone, under `keyFor`'s key, and the count is said to have changed once;
// fails_when=the first press sends, the question does not say that a typed reply is not sent, Cancel loses the typed reply, the payload holds more than the question, or a second press sends again;
// no_claim=requests are stubbed.
test("Close without a reply asks first, and then sends the one command", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { calls, state } = server(() => {
    state.current = detail(CLOSED);
    return executed({ handling_id: HANDLING_ID });
  });
  const user = staff("manager");
  await open(user, NEW);
  holdWaiting();
  const ask = "Close this question without a reply? It cannot be opened again.";
  await userEvent.click(button("Close without a reply"));
  expect(document.activeElement?.textContent).toBe(ask);
  expect(paneButtons()).toEqual(["Close the question", "Cancel"]);
  await userEvent.click(button("Cancel"));
  expect(document.activeElement).toBe(button("Close without a reply"));

  type(TYPED);
  await userEvent.click(button("Close without a reply"));
  expect(document.activeElement?.textContent).toBe(
    `${ask} The reply you typed will not be sent.`,
  );
  expect(box().value).toBe(TYPED);
  expect(await sentTo(calls, CLOSE_PATH)).toEqual([]);

  const confirm = button("Close the question");
  fireEvent.click(confirm);
  fireEvent.click(confirm);
  await waitFor(() =>
    expect(pane().querySelector(".pill")?.textContent).toBe("Closed"),
  );
  const payload = { question_id: NEW.id };
  expect(await sentTo(calls, CLOSE_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        { userId: user.id, command: "close_owner_question", rowId: NEW.id },
        payload,
      ),
      payload,
    },
  ]);
  expect(await sentTo(calls, REPLY_PATH)).toEqual([]);
  expect(paneButtons()).toEqual([]);
  // The person chose not to send it.
  expect(pane().textContent).not.toContain("was not saved");
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: a call that carried nothing out says why, in the Owner emails page's words, keeps the typed reply and says nothing of what waits; the same reply sent again has the key it had and a changed one another;
// fails_when=a refusal's words differ, the reply is emptied, the count is invalidated, or the key is new for the same call or old for another;
// no_claim=requests are stubbed.
test("a refused reply says why and is kept, and the same call keeps its key", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer = () => refusal(403, "forbidden");
  const { calls } = server(() => answer());
  await open(staff("manager"), NEW);
  type(TYPED);
  for (const [status, code, words] of [
    [403, "forbidden", "Your role cannot do this."],
    [422, "validation_error", "Could not save. Try again."],
    [500, "internal_error", "Could not save. Try again."],
  ] as const) {
    answer = () => refusal(status, code);
    await userEvent.click(button("Reply"));
    await waitFor(() => expect(button("Reply").disabled).toBe(false));
    expect(within(pane()).getByRole("alert").textContent).toBe(words);
    expect(box().value).toBe(TYPED);
  }
  type("Another reply");
  await userEvent.click(button("Reply"));
  await waitFor(() => expect(button("Reply").disabled).toBe(false));
  const keys = (await sentTo(calls, REPLY_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(keys).toHaveLength(4);
  expect(new Set(keys.slice(0, 3)).size).toBe(1);
  expect(keys[3]).not.toBe(keys[0]);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M4-3, "The commands": a call refused `already_finished` says that somebody finished the question, reads it again and shows it as it is, and a reply that was typed is still there to copy; `duplicate` reads the same;
// fails_when=the pane keeps the form or does not read again, the typed reply is lost, or the count is said to have changed by a call that changed nothing;
// no_claim=requests are stubbed. That one of two calls stands is the server's test.
test.each(["already_finished", "duplicate"])(
  "a reply that came second says so and is kept: %s",
  async (code) => {
    const said = vi.spyOn(queryClient, "invalidateQueries");
    const { state } = server(() => {
      state.current = detail(REPLIED);
      return refusal(409, code);
    });
    await open(staff("manager"), NEW);
    type(TYPED);
    await userEvent.click(button("Reply"));
    await waitFor(() => expect(replies()).toEqual([handling().reply, TYPED]));
    expect(within(pane()).getByRole("alert").textContent).toBe(FIRST_WORDS);
    expect(pane().querySelector(".owner-question-unsent p")?.textContent).toBe(
      "Your reply was not saved. Copy it if you still need it.",
    );
    expect(paneButtons()).toEqual([]);
    expect(saidWaitingChanged(said)).toBe(0);
  },
);

// protects=M4-3: after a call with no answer nothing more is sent until the question and the list were read again; where the question still waits the reply is there to send under the same key; where it reads as this call would have left it, it was carried out; and where another person's reply stands, the typed one is kept;
// fails_when=a second call can go out while the result is not known, the reply is lost, a call that was carried out reads as not saved, another's reply reads as this person's, or the count is not said to have changed once;
// no_claim=requests are stubbed.
test("a reply with no answer sends nothing more until the question was read again", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let then: Detail = detail(NEW);
  const { calls, state } = server(() => {
    state.current = then;
    return noAnswer();
  });
  await open(staff("manager"), NEW);
  type(TYPED);
  state.readFails = true;
  await userEvent.click(button("Reply"));
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "The result is not known. The list could not be refreshed.Refresh the list",
    ),
  );
  expect(button("Reply").disabled).toBe(true);
  expect(button("Close without a reply").disabled).toBe(true);
  expect(box().value).toBe(TYPED);

  state.readFails = false;
  await userEvent.click(button("Refresh the list"));
  await waitFor(() => expect(button("Reply").disabled).toBe(false));
  expect(within(pane()).getByRole("alert").textContent).toBe(
    "The result is not known. The list has been refreshed.",
  );
  expect(saidWaitingChanged(said)).toBe(0);

  // Sent again, under the same key, and carried out though no answer came.
  then = detail(REPLIED, { handling: handling({ reply: TYPED }) });
  await userEvent.click(button("Reply"));
  await waitFor(() => expect(replies()).toEqual([TYPED]));
  expect(within(pane()).queryByRole("alert")).toBeNull();
  const sent = await sentTo(calls, REPLY_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]).toEqual(sent[0]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: after a call with no answer, a question that reads as finished by another reply than the one sent shows that reply, says that somebody finished it, and keeps the typed one to copy;
// fails_when=the typed reply is lost or read as stored, or the count is not said to have changed once;
// no_claim=requests are stubbed.
test("a reply with no answer is kept where another person's stands", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { state } = server(() => {
    state.current = detail(REPLIED);
    return noAnswer();
  });
  await open(staff("manager"), NEW);
  type(TYPED);
  await userEvent.click(button("Reply"));
  await waitFor(() => expect(replies()).toEqual([handling().reply, TYPED]));
  expect(within(pane()).getByRole("alert").textContent).toBe(FIRST_WORDS);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: a question this person finished that cannot be read again is not shown as one that waits;
// fails_when=the form comes back after a reply that was stored, so that a second is tried;
// no_claim=requests are stubbed.
test("a finished question that cannot be read again offers no second reply", async () => {
  const { state } = server(() => {
    state.current = detail(REPLIED, { handling: handling({ reply: TYPED }) });
    state.readFails = true;
    return executed({ handling_id: HANDLING_ID });
  });
  await open(staff("manager"), NEW);
  type(TYPED);
  await userEvent.click(button("Reply"));
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the question. Try again");
  expect(pane().querySelector("form")).toBeNull();
  state.readFails = false;
  await userEvent.click(within(alert).getByRole("button"));
  await waitFor(() => expect(replies()).toEqual([TYPED]));
});
