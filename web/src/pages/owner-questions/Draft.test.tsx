// What the staff's page of an owner's question shows and offers once the
// homeowner assistant has read it (docs/specs/m4-3-homeowner-assistant.md,
// "What the staff see"): why a person is needed, a draft that waits, one
// whose figures have changed, one that can no longer be used, and an answer
// that was posted; and each press's calls in their order.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { json } from "../../test/helpers";
import type { Detail } from "./reading";
import {
  ANSWER_ID,
  CLOSE,
  CLOSE_PATH,
  DRAFT_ID,
  detail,
  detailOf,
  draft,
  executed,
  handling,
  holdWaiting,
  LIST,
  noAnswer,
  open,
  owed,
  page,
  pane,
  paneButtons,
  posted,
  REPLY,
  REPLY_PATH,
  refusal,
  row,
  SECTION,
  saidWaitingChanged,
  sentTo,
  staff,
  stub,
} from "./support";
import { whyWords } from "./words";

const WAITS = row(1, "to_approve");
const NEEDS = row(1, "needs_person");
const ANSWERED = row(1, "answered");
const REPLIED = row(1, "replied");
const APPROVE_PATH = "/api/commands/approve_proposal";
const REJECT_PATH = "/api/commands/reject_proposal";
const POST_PATH = "/api/commands/post_assistant_answer";
const TYPED = "Green, please.";
const CHANGED_WORDS =
  "This draft has changed or was already decided. It is shown as it is now.";
const STAYS_WORDS =
  "It was saved, but the draft was not rejected. Reject it to finish.";
const USER = staff("manager");

type Reply = () => Response | Promise<Response>;

/** A server whose question changes as a test says, with an answer for each
 * of the five commands: one that is not named is carried out. */
function server(start: Detail, answers: Record<string, Reply> = {}) {
  const state = { current: start, readFails: false };
  const done = () => executed({});
  const stubbed = stub({
    [LIST]: () => json(200, page([])),
    [detailOf(WAITS)]: () =>
      state.readFails ? json(500, {}) : json(200, state.current),
    [REPLY]: answers[REPLY_PATH] ?? done,
    [CLOSE]: answers[CLOSE_PATH] ?? done,
    [`POST ${APPROVE_PATH}`]: answers[APPROVE_PATH] ?? done,
    [`POST ${REJECT_PATH}`]: answers[REJECT_PATH] ?? done,
    [`POST ${POST_PATH}`]: answers[POST_PATH] ?? done,
  });
  /** The paths of the commands sent so far, in order. */
  const sent = () =>
    stubbed.calls
      .map((request) => new URL(request.url).pathname)
      .filter((path) => path.startsWith("/api/commands/"));
  return { ...stubbed, state, sent };
}

function press(name: string) {
  return userEvent.click(within(pane()).getByRole("button", { name }));
}

function box(): HTMLTextAreaElement {
  return within(pane()).getByLabelText("Your reply") as HTMLTextAreaElement;
}

function drafted(): HTMLElement | null {
  return pane().querySelector(".owner-question-draft");
}

function alerts(): (string | null)[] {
  return within(pane())
    .queryAllByRole("alert")
    .map((one) => one.textContent);
}

// protects=M4-3, the table "Why a person is needed": each stored name reads in the spec's words, and a question of two reasons shows both, in the server's order, while nobody has handled it;
// fails_when=a name's words differ from the table's, a name nobody knows is hidden, one of two lines is missing, or a handled question still says why it needed a person;
// no_claim=which names a question has is the server's.
test("why a person is needed, in the spec's words", async () => {
  const table: [string[], string][] = [
    [["person_asked"], "The owner asked for a person after this answer."],
    [
      ["not_answered", "nothing_picked"],
      "The assistant found nothing that answers this.",
    ],
    [["report"], "The owner reports something broken."],
    [["complaint"], "The owner has a complaint."],
    [["request"], "The owner asks for something to be done."],
    [["other"], "Something here needs a person."],
    [
      ["part_left_out", "nothing_usable"],
      "Part of the assistant's answer failed a check and was not used.",
    ],
    [
      ["invalid_answer", "refused", "truncated", "unparsed"],
      "The assistant gave no usable answer.",
    ],
    [
      ["too_large", "nothing_to_send", "tag_in_text"],
      "This question could not be sent to the assistant.",
    ],
    [["call_failed"], "The assistant could not be reached."],
    [["not_cleared"], "The assistant may not answer by itself here."],
    [["level_off"], "The assistant is switched off for this association."],
    [["not_the_askers_home"], "The owner no longer owns this home."],
    [["blocked"], "The assistant's answer was not accepted."],
    [["proposal_rejected"], "The assistant's answer was rejected."],
    [["not_read"], "The assistant has not read this yet."],
    [["toString"], "toString"],
  ];
  for (const [names, words] of table) {
    for (const name of names) {
      expect(whyWords(name), name).toBe(words);
    }
  }
  const { state } = server(detail(NEEDS, { why: ["report", "not_answered"] }));
  const view = await open(USER, NEEDS);
  const lines = () =>
    Array.from(pane().querySelectorAll(".owner-question-why")).map(
      (one) => one.textContent,
    );
  expect(lines()).toEqual([
    "The owner reports something broken.",
    "The assistant found nothing that answers this.",
  ]);
  expect(paneButtons()).toEqual(["Reply", "Close without a reply"]);
  view.unmount();
  queryClient.clear();
  state.current = detail(REPLIED, { why: ["report"] });
  await open(USER, REPLIED);
  expect(lines()).toEqual([]);
});

// protects=M4-3: a draft that waits is drawn as the owner will read it, each quotation with its title, number, heading and whole section and each figure with its day, all as text; a person who may act is offered Approve, Reject and a reply and no closing, and a reader nothing to press;
// fails_when=a part is missing, a text becomes markup or loses its line break, the day is missing, "Close without a reply" is offered while a draft waits, or a reader is drawn a button;
// no_claim=the answers are stubbed; the look is the style sheet's.
test("a draft that waits is drawn as the owner will read it", async () => {
  server(detail(WAITS, { draft: draft() }));
  const view = await open(USER, WAITS);
  expect(paneButtons()).toEqual(["Approve", "Reject", "Reply"]);
  const shown = drafted() as HTMLElement;
  expect(shown.querySelector("h3")?.textContent).toBe("Drafted answer");
  expect(shown.textContent).toContain(
    "Rules of Abbott, section 4.2, Doors, says:",
  );
  expect(shown.querySelector("blockquote")?.textContent).toBe(
    "Doors are <b>green</b>.\nAsk first.",
  );
  expect(shown.querySelector("details summary")?.textContent).toBe(
    "Read the whole section",
  );
  expect(shown.querySelector("details div")?.textContent).toBe(
    "Doors are <b>green</b>.\nAsk first. Gates are not doors.",
  );
  expect(shown.querySelector("b")).toBeNull();
  expect(shown.textContent).toContain("Amount owed: $100.00");
  expect(shown.textContent).toContain("as of Dec 7, 2026");
  view.unmount();
  queryClient.clear();
  await open(staff("read_only"), WAITS);
  expect(drafted()?.textContent).toContain("Amount owed: $100.00");
  expect(paneButtons()).toEqual([]);
});

// protects=M4-3: Approve sends one `approve_proposal` and Reject one `reject_proposal`, each once, with the proposal alone and under `keyFor`'s key; the page then shows the question as it is, and what waits is said to have changed once;
// fails_when=a second press sends again, another command or a reason of the page's own is sent, or the draft stands with its buttons after it was decided;
// no_claim=requests are stubbed.
test.each([
  ["Approve", APPROVE_PATH, "approve_proposal"],
  ["Reject", REJECT_PATH, "reject_proposal"],
])("%s decides the draft with one call", async (name, path, command) => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { calls, sent, state } = server(detail(WAITS, { draft: draft() }));
  await open(USER, WAITS);
  holdWaiting();
  state.current =
    name === "Approve"
      ? detail(ANSWERED, { answer: posted() })
      : detail(NEEDS, { why: ["proposal_rejected"] });
  const button = within(pane()).getByRole("button", { name });
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(() => expect(drafted()).toBeNull());
  expect(sent()).toEqual([path]);
  const payload = { proposal_id: DRAFT_ID };
  expect(await sentTo(calls, path)).toEqual([
    {
      idempotency_key: keyFor(
        { userId: USER.id, command, rowId: WAITS.id },
        payload,
      ),
      payload,
    },
  ]);
  if (name === "Approve") {
    const shown = pane().querySelector(".owner-question-posted");
    expect(shown?.querySelector(".owner-question-by")?.textContent).toMatch(
      /^Posted by Dana Whitcombe · Dec 7, 2026/,
    );
    expect(shown?.querySelector("blockquote")?.textContent).toBe(
      SECTION.kind === "section" ? SECTION.quotation : "",
    );
    // Nothing is open, and a person may still add to it.
    expect(paneButtons()).toEqual(["Reply"]);
  } else {
    expect(pane().textContent).toContain(
      "The assistant's answer was rejected.",
    );
    expect(paneButtons()).toEqual(["Reply", "Close without a reply"]);
  }
  expect(alerts()).toEqual([]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: an Approve refused `figure_changed` reads the question again and shows the changed account; the page then shows the figures of now, no Approve, and "Post with these figures", which sends the person's own post with the picks of now and only then the rejection, with its reason;
// fails_when=Approve is still offered, the figures drafted are shown as those of now, the picks sent are not the server's of now, the two calls go in the other order or side by side, or the reason is another;
// no_claim=requests are stubbed: that the server refuses a changed figure is its own test.
test("a changed account is posted with the figures of now, and the draft then rejected", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const now = draft({ figures_changed: true });
  let release: (response: Response) => void = () => {};
  const { calls, sent, state } = server(detail(WAITS, { draft: draft() }), {
    [APPROVE_PATH]: () => refusal(409, "figure_changed"),
    [POST_PATH]: () => new Promise<Response>((resolve) => (release = resolve)),
  });
  await open(USER, WAITS);
  state.current = detail(WAITS, { draft: now });
  await press("Approve");
  await waitFor(() =>
    expect(paneButtons()).toEqual([
      "Post with these figures",
      "Reject",
      "Reply",
    ]),
  );
  expect(alerts()).toEqual([CHANGED_WORDS]);
  expect(saidWaitingChanged(said)).toBe(0);
  expect(drafted()?.textContent).toContain(
    "The account has changed since this answer was drafted",
  );
  expect(drafted()?.textContent).toContain("Amount owed: $120.00");
  expect(drafted()?.textContent).not.toContain("$100.00");

  await press("Post with these figures");
  expect(sent()).toEqual([APPROVE_PATH, POST_PATH]);
  state.current = detail(ANSWERED, { answer: posted() });
  release(executed({ answer_id: ANSWER_ID }));
  await waitFor(() => expect(drafted()).toBeNull());
  expect(sent()).toEqual([APPROVE_PATH, POST_PATH, REJECT_PATH]);
  const payload = {
    question_id: WAITS.id,
    unit_id: WAITS.unit_id,
    association_id: WAITS.association_id,
    picks: now.picks_now,
  };
  expect(await sentTo(calls, POST_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        {
          userId: USER.id,
          command: "post_assistant_answer",
          rowId: WAITS.id,
        },
        payload,
      ),
      payload,
    },
  ]);
  expect((await sentTo(calls, REJECT_PATH))[0]?.payload).toEqual({
    proposal_id: DRAFT_ID,
    reason: "posted with current figures",
  });
  expect(alerts()).toEqual([]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: where the post is not carried out the draft is not rejected; and where the post was and the rejection was not, the page says so and offers the rejection alone;
// fails_when=the rejection is sent after a refused post, which would leave the owner with no answer; or a draft that still waits after a post is passed over in silence or can be approved;
// no_claim=requests are stubbed.
test("the two calls of a post stop at the first that is not carried out", async () => {
  let post: Reply = () => refusal(403, "forbidden");
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { sent, state } = server(
    detail(WAITS, { draft: draft({ figures_changed: true }) }),
    {
      [POST_PATH]: () => post(),
      [REJECT_PATH]: () => refusal(500, "internal_error"),
    },
  );
  await open(USER, WAITS);
  await press("Post with these figures");
  await waitFor(() => expect(alerts()).toEqual(["Your role cannot do this."]));
  expect(sent()).toEqual([POST_PATH]);
  expect(saidWaitingChanged(said)).toBe(0);

  post = () => executed({ answer_id: ANSWER_ID });
  state.current = detail(ANSWERED, {
    answer: posted(),
    draft: draft({ stopped_by: "answered" }),
  });
  await press("Post with these figures");
  await waitFor(() => expect(alerts()).toEqual([STAYS_WORDS]));
  expect(sent()).toEqual([POST_PATH, POST_PATH, REJECT_PATH]);
  expect(paneButtons()).toEqual(["Reject the draft", "Reply"]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: a draft that can no longer be approved says so with its reason and offers "Reject the draft" in the place of Approve, whatever its figures; the text box stands beside it where nobody has handled the question;
// fails_when=Approve or a post is offered on one of the five reasons, a reason is missing or worded otherwise, a figure is given a day it is not of, or the box is missing;
// no_claim=which reason holds is the server's.
test.each([
  ["answered", ANSWERED, "This question was already answered.", true],
  ["replied", REPLIED, "Somebody already replied to this question.", false],
  ["closed", row(1, "closed"), "This question was already closed.", false],
  ["not_the_askers_home", WAITS, "The owner no longer owns this home.", true],
  [
    "replaced_source",
    WAITS,
    "An amendment has replaced a section it quotes.",
    true,
  ],
] as const)(
  "a draft that can no longer be used: %s",
  async (stopped, of, words, form) => {
    server(
      detail(of, {
        draft: draft({ stopped_by: stopped, figures_changed: true }),
      }),
    );
    await open(USER, of);
    const lines = Array.from(drafted()?.querySelectorAll(":scope > p") ?? []);
    expect(lines.map((one) => one.textContent)).toEqual([
      "This draft can no longer be used",
      words,
    ]);
    expect(drafted()?.textContent).not.toContain("as of");
    expect(paneButtons()).toEqual(
      form ? ["Reject the draft", "Reply"] : ["Reject the draft"],
    );
  },
);

// protects=M4-3: a reply while a draft waits is sent first and the draft then rejected with the reason "replied by a person"; a refused reply rejects nothing;
// fails_when=the draft is rejected before or without the reply, the reason is another, or the count is said to have changed twice for one press;
// no_claim=requests are stubbed.
test("a reply past a draft rejects the draft after it", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let reply: Reply = () => refusal(500, "internal_error");
  const { calls, sent, state } = server(detail(WAITS, { draft: draft() }), {
    [REPLY_PATH]: () => reply(),
  });
  await open(USER, WAITS);
  fireEvent.change(box(), { target: { value: TYPED } });
  await press("Reply");
  await waitFor(() => expect(alerts()).toEqual(["Could not save. Try again."]));
  expect(sent()).toEqual([REPLY_PATH]);
  expect(box().value).toBe(TYPED);

  reply = () => executed({});
  state.current = detail(REPLIED, { handling: handling({ reply: TYPED }) });
  await press("Reply");
  await waitFor(() => expect(paneButtons()).toEqual([]));
  expect(sent()).toEqual([REPLY_PATH, REPLY_PATH, REJECT_PATH]);
  expect((await sentTo(calls, REPLY_PATH))[1]?.payload).toEqual({
    question_id: WAITS.id,
    reply: TYPED,
  });
  expect((await sentTo(calls, REJECT_PATH))[0]?.payload).toEqual({
    proposal_id: DRAFT_ID,
    reason: "replied by a person",
  });
  expect(alerts()).toEqual([]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3, "The commands": a reply and a closing name the answer the page showed; one refused `answered_meanwhile` reads the question again, shows the answer, says so and keeps the typed text; the next press then names that answer;
// fails_when=`answer_seen` is sent where no answer was shown or left out where one was, the typed reply is lost, the answer is not shown, or a refused call is said to have changed what waits;
// no_claim=requests are stubbed: that the server refuses is its own test.
test("a reply past an answer nobody had seen shows it and keeps the text", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer: Reply = () => refusal(409, "answered_meanwhile");
  const { calls, state } = server(detail(NEEDS, { why: ["report"] }), {
    [REPLY_PATH]: () => answer(),
    [CLOSE_PATH]: () => answer(),
  });
  await open(USER, NEEDS);
  fireEvent.change(box(), { target: { value: TYPED } });
  state.current = detail(NEEDS, { why: ["report"], answer: posted() });
  await press("Reply");
  await waitFor(() =>
    expect(alerts()).toEqual([
      "An answer was posted in the meantime. Read it before you reply or close the question.",
    ]),
  );
  expect(pane().querySelector(".owner-question-posted")).not.toBeNull();
  expect(box().value).toBe(TYPED);
  expect(saidWaitingChanged(said)).toBe(0);

  answer = () => refusal(500, "internal_error");
  await press("Reply");
  await press("Close without a reply");
  await press("Close the question");
  await waitFor(() => expect(alerts()).toEqual(["Could not save. Try again."]));
  expect((await sentTo(calls, REPLY_PATH)).map((one) => one.payload)).toEqual([
    { question_id: NEEDS.id, reply: TYPED },
    { question_id: NEEDS.id, reply: TYPED, answer_seen: ANSWER_ID },
  ]);
  expect((await sentTo(calls, CLOSE_PATH))[0]?.payload).toEqual({
    question_id: NEEDS.id,
    answer_seen: ANSWER_ID,
  });
});

// protects=M4-3: a closing refused `nothing_open` reads the question again and says why, and the question that is answered offers no closing any more;
// fails_when=the refusal reads as a failure to save, or the button stays;
// no_claim=requests are stubbed.
test("a closing of a question with nothing left open says so", async () => {
  const { state } = server(detail(NEEDS, { answer: posted() }), {
    [CLOSE_PATH]: () => refusal(409, "nothing_open"),
  });
  await open(USER, NEEDS);
  await press("Close without a reply");
  state.current = detail(ANSWERED, { answer: posted() });
  await press("Close the question");
  await waitFor(() =>
    expect(alerts()).toEqual([
      "Nothing of this question is left open, so there is nothing to close.",
    ]),
  );
  expect(paneButtons()).toEqual(["Reply"]);
});

// protects=M4-3: after an approval with no answer nothing more is sent until the question was read again; where it then reads as answered the approval was carried out, and what waits is said to have changed once;
// fails_when=a second call can go out while the result is not known, the sentence stays once it is known, or the buttons stay held back;
// no_claim=requests are stubbed.
test("an approval with no answer holds back until the question was read again", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const { sent, state } = server(detail(WAITS, { draft: draft() }), {
    [APPROVE_PATH]: noAnswer,
  });
  await open(USER, WAITS);
  state.readFails = true;
  await press("Approve");
  await waitFor(() =>
    expect(alerts()).toEqual([
      "The result is not known. The list could not be refreshed.Refresh the list",
    ]),
  );
  for (const name of ["Approve", "Reject", "Reply"]) {
    expect(
      (within(pane()).getByRole("button", { name }) as HTMLButtonElement)
        .disabled,
      name,
    ).toBe(true);
  }
  state.readFails = false;
  state.current = detail(ANSWERED, { answer: posted() });
  await press("Refresh the list");
  await waitFor(() => expect(paneButtons()).toEqual(["Reply"]));
  expect(alerts()).toEqual([]);
  await waitFor(() =>
    expect(
      (screen.getByRole("button", { name: "Reply" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false),
  );
  expect(sent()).toEqual([APPROVE_PATH]);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-3: a quoted section an amendment has replaced since is marked, and a figure of now is drawn as sent;
// fails_when=the mark is missing or stands beside a section in force;
// no_claim=which section is replaced is the documents piece's.
test("a posted answer marks a section replaced since", async () => {
  const answer = posted();
  answer.parts = [
    { ...SECTION, replaced: true } as typeof SECTION,
    owed("$1.00"),
  ];
  server(detail(ANSWERED, { answer }));
  await open(USER, ANSWERED);
  const parts = pane().querySelectorAll(".assistant-answer-part");
  const mark = "An amendment has replaced this section since.";
  expect(parts[0]?.textContent).toContain(mark);
  expect(parts[1]?.textContent).toBe("Amount owed: $1.00as of Dec 7, 2026");
});
