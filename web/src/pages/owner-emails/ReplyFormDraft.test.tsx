// The letter of a drafted reply
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page", and criterion 16):
// which of the three buttons stands under the letter a person reviewed,
// what each sends and in which order, the box that is ticked before a
// draft that left something out is finalized as drafted, and in words what
// came of a call that finalized nothing. What an open email shows of its
// draft is held by `EmailPaneDraft.test.tsx`.
import { fireEvent, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { json } from "../../test/helpers";
import type { Detail, Draft } from "./reading";
import {
  ABBOTT,
  APPROVE,
  APPROVE_PATH,
  answerField,
  DOCUMENT_ID,
  DRAFT_ANSWER,
  DRAFT_SHA256,
  detail,
  detailOf,
  draft,
  draftNotes,
  executed,
  FINALIZE,
  FINALIZE_PATH,
  figurePart,
  finalizeButton,
  HOME_101,
  HOME_204,
  holdWaiting,
  homeField,
  LIST,
  LIST_PATH,
  letterAnswer,
  letterOf,
  letterPathOf,
  letterRefusal,
  noAnswer,
  OWNER_OF_ONE,
  open,
  PETS_WORDS,
  PROPOSAL_ID,
  page,
  pane,
  paneButtons,
  postsOf,
  proposal,
  REJECT,
  REJECT_PATH,
  refusal,
  reply,
  replyForm,
  reviewButtons,
  reviewedLetter,
  reviewTheLetter,
  row,
  type Sent,
  saidWaitingChanged,
  sectionPart,
  sentTo,
  sheet,
  sheetOf,
  sourcesOf,
  staff,
  stub,
  waitingIsStale,
} from "./support";

const DRAFTED = row(5, "drafted");
const OTHER_SHA256 = "ef".repeat(32);
const AS_DRAFTED = "Finalize as drafted";
const WITH_CHANGES = "Finalize with changes";
const THE_REPLY = "Finalize the reply";
const TICK = "Finalize without what the draft left out";
const READ_AGAIN =
  "The figures were read again today, so this letter is not the one that was drafted.";
const DRAFT_FIGURE_CHANGED =
  "A figure of the account has changed since this reply was drafted. Remove the figure, add it again, and change the answer, which still states the earlier value.";
const NOT_KNOWN = "The result is not known. The list has been refreshed.";

type LetterBody = {
  association_id: string;
  unit_id: string | null;
  parts: { point: string | null; answer: string; sources: unknown[] }[];
};

/** The body the default draft's proposal is: what a form nobody changed
 * sends to the letter's reading. */
const DRAFT_BODY: LetterBody = {
  association_id: ABBOTT.id,
  unit_id: null,
  parts: [
    {
      point: "A question on the documents",
      answer: DRAFT_ANSWER,
      sources: [{ kind: "section", document_id: DOCUMENT_ID, section: "7.2" }],
    },
  ],
};

/** A drafted email as its reading gives it. */
function drafted(given: Partial<Draft> = {}): Detail {
  return detail(DRAFTED, { draft: draft(given) });
}

/** A draft that states what is owed for the sender's one home. */
function withAFigure(given: Partial<Draft> = {}): Detail {
  return drafted({
    unit_id: HOME_101.unit_id,
    unit_label: "101",
    proposal: proposal({
      unit_id: HOME_101.unit_id,
      parts: [sectionPart(), figurePart()],
    }),
    ...given,
  });
}

/** The email as it reads once its reply was finalized. */
function repliedNow(given: Partial<Draft> = {}): Detail {
  return detail(
    { ...DRAFTED, status: "replied" },
    {
      reply: reply(),
      draft: draft({ proposal: proposal({ status: "approved" }), ...given }),
    },
  );
}

/** The routes a drafted email's form asks, with the email as `current`
 * gives it. */
function routesOf(current: () => Detail) {
  return {
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current().status }])),
    [detailOf(DRAFTED)]: () => json(200, current()),
    [sheetOf(DRAFTED)]: () => json(200, sheet()),
  };
}

/** How often the open email was read. */
function emailReads(seen: () => string[]): number {
  return seen().filter(
    (request) => request === `GET ${LIST_PATH}/${DRAFTED.id}`,
  ).length;
}

/** Waits until the pane shows the email as replied. */
async function shownAsReplied(): Promise<void> {
  await waitFor(() =>
    expect(
      pane().querySelector(".owner-email-outcome .pill")?.textContent,
    ).toBe("Replied"),
  );
}

// protects=M4-2-2 criterion 16 and "The page", "Finalize as drafted": for a drafted email "Review the letter" sends the letter's reading the body the proposal's own payload is, and where the proposal is pending, the person changed nothing and the digest the reading gave is the proposal's, the button under the letter is "Finalize as drafted", which sends one call, `approve_proposal` with the proposal's id, under the key `keyFor` gives the person, the command and the email, and nothing else: no `finalize_owner_reply` and no `reject_proposal`; the pane then shows the replied email, and the page says once that what waits has changed; the button shows only while nothing was changed: once an answer is changed the letter stands under "Finalize with changes", and changed back, under "Finalize as drafted" again; and a draft that left nothing out asks for no tick;
// fails_when=a form nobody changed sends the reading another body than the proposal's, as a home the proposal does not name or a source's title, "Finalize as drafted" is offered for a changed answer or is missing for an unchanged one, it sends the person's own command, a rejection, two approvals, another proposal's id or a key that is not `keyFor`'s, the pane still shows the letter, the count's key is not invalidated exactly once, or a box stands above the button of a draft that left nothing out;
// no_claim=requests are stubbed and no shell is drawn. That an approval makes the letter of the stored digest, or ends `another_letter`, is the server's test.
test("Finalize as drafted shows only while nothing was changed and the digests are equal, and sends one approve_proposal", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = drafted();
  const { calls, seen } = stub({
    ...routesOf(() => current),
    [letterOf(DRAFTED)]: () => json(200, letterAnswer()),
    [APPROVE]: () => {
      current = repliedNow();
      return executed({
        proposal_id: PROPOSAL_ID,
        status: "approved",
        result: {},
      });
    },
  });
  const user = staff("accountant");
  await open(user, DRAFTED);
  holdWaiting();

  // The reading of a form nobody changed: the proposal's own body.
  await reviewTheLetter();
  expect(await sentTo<LetterBody>(calls, letterPathOf(DRAFTED))).toEqual([
    DRAFT_BODY,
  ]);
  expect(reviewButtons()).toEqual([AS_DRAFTED, "Back"]);
  // Nothing was left out: the letter and the buttons, and no box.
  expect(
    Array.from((reviewedLetter() as HTMLElement).children).map(
      (part) => part.className,
    ),
  ).toEqual(["owner-email-letter", "form-buttons"]);
  expect(finalizeButton(AS_DRAFTED).disabled).toBe(false);

  // Back, a changed answer: the same letter stands under another button.
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  fireEvent.change(answerField(1), {
    target: { value: `${DRAFT_ANSWER} Thank you.` },
  });
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([WITH_CHANGES, "Back"]);
  // Changed back: as drafted again.
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  fireEvent.change(answerField(1), { target: { value: DRAFT_ANSWER } });
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([AS_DRAFTED, "Back"]);
  expect(postsOf(calls)).toEqual([
    letterPathOf(DRAFTED),
    letterPathOf(DRAFTED),
    letterPathOf(DRAFTED),
  ]);

  // One call: the approval of the draft's proposal.
  await userEvent.click(finalizeButton(AS_DRAFTED));
  await shownAsReplied();
  expect(postsOf(calls).slice(3)).toEqual([APPROVE_PATH]);
  const [{ idempotency_key: key, payload }] = (await sentTo(
    calls,
    APPROVE_PATH,
  )) as [Sent];
  expect(payload).toEqual({ proposal_id: PROPOSAL_ID });
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "approve_proposal", rowId: DRAFTED.id },
      payload,
    ),
  );
  expect(await sentTo(calls, FINALIZE_PATH)).toEqual([]);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
  // The pane shows the replied email: no letter to review, no form, no
  // draft's element and no button.
  expect(reviewedLetter()).toBeNull();
  expect(pane().querySelector("form")).toBeNull();
  expect(draftNotes()).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(emailReads(seen)).toBe(2);
  // What waits has changed: said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-2-2 criterion 16 and "The page", "Finalize with changes": a changed answer shows "Finalize with changes", which sends the person's own `finalize_owner_reply`, with the body the reading of the shown letter was sent, the email and the digest that reading gave, and then, once that was carried out, `reject_proposal` with the proposal's id and the reason "finalized with changes", in that order and each once, each under the key `keyFor` gives the person, its command and the email; the second call's answer is not read: where it is refused the pane shows the replied email all the same; and the page says once that what waits has changed, for the run of the two commands;
// fails_when=a changed draft is approved, so that the stored letter and not the person's is made, the rejection is sent before the person's command or without it, twice, with another reason or for another proposal, the command's payload differs from the reading's body by anything but the email and the digest, a refused rejection is shown as a failure or keeps the letter, or the count's key is invalidated twice or not at all;
// no_claim=requests are stubbed. A proposal the second call left waiting is offered for rejection on the finished email, which `EmailPaneDraft.test.tsx` holds.
test("a changed answer shows Finalize with changes, which sends finalize_owner_reply and then reject_proposal", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = drafted();
  const { calls } = stub({
    ...routesOf(() => current),
    [letterOf(DRAFTED)]: () =>
      json(200, { ...letterAnswer(), letter_sha256: OTHER_SHA256 }),
    [FINALIZE]: () => {
      current = repliedNow({ proposal: proposal() });
      return executed({
        reply_id: "01960000-0000-7000-8000-0000000000d1",
        letter_sha256: OTHER_SHA256,
      });
    },
    // The rejection is refused: its answer is not read.
    [REJECT]: () => refusal(409, "proposal_not_pending"),
  });
  const user = staff("manager");
  await open(user, DRAFTED);
  holdWaiting();
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets." },
  });
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([WITH_CHANGES, "Back"]);
  // A changed answer is no letter of another day: no line stands above
  // the button, and no box.
  expect(
    Array.from((reviewedLetter() as HTMLElement).children).map(
      (part) => part.className,
    ),
  ).toEqual(["owner-email-letter", "form-buttons"]);

  await userEvent.click(finalizeButton(WITH_CHANGES));
  await shownAsReplied();
  // The two calls, in their order, each once.
  expect(postsOf(calls)).toEqual([
    letterPathOf(DRAFTED),
    FINALIZE_PATH,
    REJECT_PATH,
  ]);
  const [reading] = await sentTo<LetterBody>(calls, letterPathOf(DRAFTED));
  const [finalized] = (await sentTo(calls, FINALIZE_PATH)) as [Sent];
  expect(finalized.payload).toEqual({
    ...DRAFT_BODY,
    parts: [
      {
        ...(DRAFT_BODY.parts[0] as LetterBody["parts"][number]),
        answer: "An owner may keep two pets.",
      },
    ],
    email_id: DRAFTED.id,
    letter_sha256: OTHER_SHA256,
  });
  const { email_id, letter_sha256, ...rest } = finalized.payload;
  expect(rest).toEqual(reading);
  expect([email_id, letter_sha256]).toEqual([DRAFTED.id, OTHER_SHA256]);
  expect(finalized.idempotency_key).toBe(
    keyFor(
      { userId: user.id, command: "finalize_owner_reply", rowId: DRAFTED.id },
      finalized.payload,
    ),
  );
  const [rejected] = (await sentTo(calls, REJECT_PATH)) as [Sent];
  expect(rejected.payload).toEqual({
    proposal_id: PROPOSAL_ID,
    reason: "finalized with changes",
  });
  expect(rejected.idempotency_key).toBe(
    keyFor(
      { userId: user.id, command: "reject_proposal", rowId: DRAFTED.id },
      rejected.payload,
    ),
  );
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  // The refused rejection is not said: the pane shows the replied email.
  expect(within(pane()).queryByRole("alert")).toBeNull();
  expect(reviewedLetter()).toBeNull();
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
});

// protects=M4-2-2 criterion 16, "The page" and owner reply rule 8: an unchanged draft whose reviewed digest is another shows "Finalize with changes", and where the draft cites a figure a line above the button says "The figures were read again today, so this letter is not the one that was drafted."; the button sends the person's own command with the digest of the letter that is shown, and then the rejection; an unchanged draft of sections alone whose digest is another shows the button and no such line; and an unchanged draft whose digest is the proposal's shows neither the line nor that button;
// fails_when=an unchanged draft whose letter is another is offered "Finalize as drafted", which the command would refuse as another letter, the line is missing for a draft that cites a figure, stands under the button, or is shown for a draft of sections alone, for a changed answer or for a letter that is the drafted one, or the command is sent the proposal's digest and not the shown letter's;
// no_claim=requests are stubbed with another digest; that a letter which cites a figure is another on the next day of the database, and no other, is the server's.
test("an unchanged draft whose reviewed digest is another shows Finalize with changes, with the line on its day", async () => {
  let current = withAFigure();
  let digest = OTHER_SHA256;
  const { calls } = stub({
    ...routesOf(() => current),
    [letterOf(DRAFTED)]: () =>
      json(200, { ...letterAnswer(), letter_sha256: digest }),
    [FINALIZE]: () => {
      current = repliedNow();
      return executed({
        reply_id: "01960000-0000-7000-8000-0000000000d1",
        letter_sha256: OTHER_SHA256,
      });
    },
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID, status: "rejected" }),
  });
  const first = await open(staff("manager"), DRAFTED);
  expect(homeField()?.value).toBe(HOME_101.unit_id);
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([WITH_CHANGES, "Back"]);
  // The line, between the letter and the buttons.
  expect(
    Array.from((reviewedLetter() as HTMLElement).children).map((part) => [
      part.className,
      part.className === "owner-email-draft-note" ? part.textContent : null,
    ]),
  ).toEqual([
    ["owner-email-letter", null],
    ["owner-email-draft-note", READ_AGAIN],
    ["form-buttons", null],
  ]);

  // The letter of the drafted digest: as drafted, and no line.
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  digest = DRAFT_SHA256;
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([AS_DRAFTED, "Back"]);
  expect(pane().textContent).not.toContain(READ_AGAIN);

  // Another digest again: the person's own command, with the digest of
  // the letter that is shown, and then the rejection.
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  digest = OTHER_SHA256;
  await reviewTheLetter();
  await userEvent.click(finalizeButton(WITH_CHANGES));
  await shownAsReplied();
  expect(postsOf(calls).slice(-2)).toEqual([FINALIZE_PATH, REJECT_PATH]);
  const [finalized] = (await sentTo(calls, FINALIZE_PATH)) as [Sent];
  expect(finalized.payload.letter_sha256).toBe(OTHER_SHA256);
  expect(finalized.payload.unit_id).toBe(HOME_101.unit_id);
  first.unmount();
  queryClient.clear();

  // A draft of sections alone whose digest is another: the button, and
  // no line about figures.
  stub({
    ...routesOf(() => drafted()),
    [letterOf(DRAFTED)]: () =>
      json(200, { ...letterAnswer(), letter_sha256: OTHER_SHA256 }),
  });
  await open(staff("manager"), DRAFTED);
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([WITH_CHANGES, "Back"]);
  expect(pane().textContent).not.toContain(READ_AGAIN);
});

// protects=M4-2-2 criterion 16 and "The page", "Finalize with changes": the rejection is sent only once the person's own command was carried out: where that command is refused, or gets no answer while the email still reads as drafted, no `reject_proposal` is sent, the letter stays with the refusal above it, in the first piece's words, and nothing is said of what waits;
// fails_when=a refused `finalize_owner_reply` is followed by a rejection, so that a draft is rejected though no reply was made, a call with no answer is, the refusal's words differ from the table's, the letter is taken away, or the count's key is invalidated;
// no_claim=requests are stubbed with `another_letter`, `replaced_source` and a call with no answer.
test("the rejection is not sent where the person's own command was refused or got no answer", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer: () => Response = () => refusal(409, "another_letter");
  const { calls } = stub({
    ...routesOf(() => drafted()),
    [letterOf(DRAFTED)]: () => json(200, letterAnswer()),
    [FINALIZE]: () => answer(),
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID, status: "rejected" }),
  });
  await open(staff("manager"), DRAFTED);
  holdWaiting();
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets." },
  });
  await reviewTheLetter();

  const refusals: [() => Response, string][] = [
    [
      () => refusal(409, "another_letter"),
      "The letter has changed since you read it. Review it again.",
    ],
    [
      () => refusal(409, "replaced_source", "part 1, source 1"),
      "Answer 1, source 1 is a section that has been replaced.",
    ],
    [() => refusal(403, "forbidden"), "Your role cannot do this."],
    [noAnswer, NOT_KNOWN],
  ];
  for (const [refused, words] of refusals) {
    answer = refused;
    await waitFor(() =>
      expect(finalizeButton(WITH_CHANGES).disabled).toBe(false),
    );
    await userEvent.click(finalizeButton(WITH_CHANGES));
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent).toBe(words),
    );
    // The letter stays, with the refusal above it.
    expect(
      (reviewedLetter() as HTMLElement).firstElementChild?.getAttribute("role"),
    ).toBe("alert");
  }
  expect(postsOf(calls)).toEqual([
    letterPathOf(DRAFTED),
    FINALIZE_PATH,
    FINALIZE_PATH,
    FINALIZE_PATH,
    FINALIZE_PATH,
  ]);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M4-2-2 criterion 16 and "The page", "Finalize as drafted": where the draft left a point open or did not use a part, the letter answers less than the email asked, and an email is finished once: "Finalize as drafted" on such a draft cannot be pressed before the person has ticked the box above it, "Finalize without what the draft left out"; a press before the tick sends nothing; a letter that is read again is asked about again; and "Finalize with changes" asks for no tick;
// fails_when=the button of a draft that left a point open, or of one that did not use a part, can be pressed before the box is ticked, the box is missing, stands under the button or reads otherwise, a tick outlasts "Back" and a second review, the approval is sent while the box is not ticked, or the box is drawn above "Finalize with changes" or for a draft that left nothing out;
// no_claim=requests are stubbed with a draft that left one point open and one that did not use one part.
test("Finalize as drafted on a draft that left something out cannot be pressed before its box is ticked", async () => {
  const leftOut: [string, Partial<Draft>][] = [
    ["an open point", { left_open: ["What is owed on the account"] }],
    [
      "an unusable part",
      { unusable: [{ part: 2, rule: "stray_digit", point: null }] },
    ],
  ];
  for (const [name, given] of leftOut) {
    let current = drafted(given);
    const { calls } = stub({
      ...routesOf(() => current),
      [letterOf(DRAFTED)]: () => json(200, letterAnswer()),
      [APPROVE]: () => {
        current = repliedNow(given);
        return executed({
          proposal_id: PROPOSAL_ID,
          status: "approved",
          result: {},
        });
      },
    });
    const view = await open(staff("manager"), DRAFTED);
    await reviewTheLetter();
    // The box, above the button, and not ticked.
    expect(
      Array.from((reviewedLetter() as HTMLElement).children).map(
        (part) => part.className,
      ),
      name,
    ).toEqual(["owner-email-letter", "owner-email-draft-tick", "form-buttons"]);
    const box = () =>
      within(reviewedLetter() as HTMLElement).getByLabelText(
        TICK,
      ) as HTMLInputElement;
    expect(box().type, name).toBe("checkbox");
    expect(box().checked, name).toBe(false);
    expect(finalizeButton(AS_DRAFTED).disabled, name).toBe(true);
    // A press before the tick sends nothing.
    await userEvent.click(finalizeButton(AS_DRAFTED));
    fireEvent.click(finalizeButton(AS_DRAFTED));
    expect(await sentTo(calls, APPROVE_PATH), name).toEqual([]);

    // Ticked, and then read again: asked about again.
    await userEvent.click(box());
    expect(finalizeButton(AS_DRAFTED).disabled, name).toBe(false);
    await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
    await reviewTheLetter();
    expect(box().checked, name).toBe(false);
    expect(finalizeButton(AS_DRAFTED).disabled, name).toBe(true);

    // A changed answer: "Finalize with changes", which asks for no tick.
    await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
    fireEvent.change(answerField(1), {
      target: { value: "An owner may keep two pets." },
    });
    await reviewTheLetter();
    expect(reviewButtons(), name).toEqual([WITH_CHANGES, "Back"]);
    expect(
      (reviewedLetter() as HTMLElement).querySelector(
        ".owner-email-draft-tick",
      ),
      name,
    ).toBeNull();
    expect(finalizeButton(WITH_CHANGES).disabled, name).toBe(false);

    // As drafted again, ticked: the one approval.
    await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
    fireEvent.change(answerField(1), { target: { value: DRAFT_ANSWER } });
    await reviewTheLetter();
    await userEvent.click(box());
    await userEvent.click(finalizeButton(AS_DRAFTED));
    await shownAsReplied();
    expect(await sentTo(calls, APPROVE_PATH), name).toHaveLength(1);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M4-2-2 criterion 16 and "The page": a 409 of `figure_changed` on a draft reads in its own words, since the agent's answer states the figure's earlier value and nothing reads an answer's words: "A figure of the account has changed since this reply was drafted. Remove the figure, add it again, and change the answer, which still states the earlier value."; so for the letter's reading, above the form, with nothing lost of the draft, and for an approval and for the person's own command, above the letter; every other code reads in the first piece's words;
// fails_when=`figure_changed` on a draft reads in the first piece's words, which do not say that the answer must change, the draft's words are shown for another code, the form loses the draft's parts after the refusal, or the letter is taken away;
// no_claim=requests are stubbed with the code for each of the three calls. That the first piece's form, which holds no draft, keeps the first piece's words is `ReplyLetter.test.tsx`'s.
test("a 409 of figure_changed on a draft reads in its own words, for the reading and for both commands", async () => {
  let reading: () => Response = () => letterRefusal("figure_changed");
  const { calls } = stub({
    ...routesOf(() => withAFigure()),
    [letterOf(DRAFTED)]: () => reading(),
    [APPROVE]: () => refusal(409, "figure_changed"),
    [FINALIZE]: () => refusal(409, "figure_changed"),
  });
  await open(staff("manager"), DRAFTED);

  // The reading: above the form, which keeps the draft.
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Review the letter" }),
  );
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe(DRAFT_FIGURE_CHANGED);
  expect(replyForm().firstElementChild).toBe(alert);
  expect(answerField(1).value).toBe(DRAFT_ANSWER);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(sourcesOf(2)).toEqual(["Amount owed: $125.00"]);
  // Another code of the reading reads in the first piece's words.
  reading = () => letterRefusal("no_books");
  await waitFor(() =>
    expect(
      (
        within(replyForm()).getByRole("button", {
          name: "Review the letter",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Review the letter" }),
  );
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      "This association has no books in the product.",
    ),
  );

  // The approval: above the letter, which stays.
  reading = () => json(200, letterAnswer());
  await waitFor(() =>
    expect(
      (
        within(replyForm()).getByRole("button", {
          name: "Review the letter",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  await reviewTheLetter();
  await userEvent.click(finalizeButton(AS_DRAFTED));
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      DRAFT_FIGURE_CHANGED,
    ),
  );
  expect(reviewedLetter()).not.toBeNull();
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);

  // The person's own command, after a changed answer.
  await waitFor(() => expect(finalizeButton(AS_DRAFTED).disabled).toBe(false));
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets." },
  });
  await reviewTheLetter();
  await userEvent.click(finalizeButton(WITH_CHANGES));
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      DRAFT_FIGURE_CHANGED,
    ),
  );
  expect(reviewedLetter()).not.toBeNull();
  expect(await sentTo(calls, FINALIZE_PATH)).toHaveLength(1);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
});

// protects=M4-2-2 criterion 16 and "The page": `proposal_not_pending`, which an approval ends with where another person decided the draft first, reads "This draft was already decided.", and the page reads the email again: the pane then shows the email as it now is, here one whose draft was not used, with its two buttons; nothing is said of what waits, since this person's call changed nothing; and the approval was sent once;
// fails_when=`proposal_not_pending` reads as a failure to save or in another code's words, the sentence is lost when the email is read again, the email is not read again so that the letter and "Finalize as drafted" stay, the approval is sent a second time by itself, or the count's key is invalidated;
// no_claim=requests are stubbed with an approval that another person's rejection came before.
test("proposal_not_pending reads as This draft was already decided, and the email is read again", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = drafted();
  const { calls, seen } = stub({
    ...routesOf(() => current),
    [letterOf(DRAFTED)]: () => json(200, letterAnswer()),
    [APPROVE]: () => {
      // Another person rejected the draft first.
      current = detail(
        { ...DRAFTED, status: "needs_person" },
        { draft: draft({ proposal: proposal({ status: "rejected" }) }) },
      );
      return refusal(409, "proposal_not_pending");
    },
  });
  await open(staff("manager"), DRAFTED);
  holdWaiting();
  await reviewTheLetter();
  await userEvent.click(finalizeButton(AS_DRAFTED));

  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("This draft was already decided.");
  // The email was read again, and is shown as it now is.
  await waitFor(() =>
    expect(paneButtons()).toEqual(["Write a reply", "Set aside"]),
  );
  expect(emailReads(seen)).toBe(2);
  expect(reviewedLetter()).toBeNull();
  expect(pane().querySelector("form")).toBeNull();
  expect(
    (draftNotes() as HTMLElement).querySelector(".owner-email-draft-reason")
      ?.textContent,
  ).toBe("The draft was not used.");
  // The sentence stands above what the email now shows.
  expect(within(pane()).getByRole("alert").textContent).toBe(
    "This draft was already decided.",
  );
  // The list was read again too: the row reads as the email now does.
  await waitFor(() =>
    expect(
      document.querySelector(".owner-email-table .pill")?.textContent,
    ).toBe("Needs a person"),
  );
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M4-2-2 criterion 16 and "The page", item 4: a draft whose home the sender no longer owns counts as changed: the form holds no home and none of the draft's figures, so the letter it reviews is never offered as drafted, though the digest the reading gave is the proposal's; it stands under "Finalize with changes", which sends the person's own command with no home, and then the rejection;
// fails_when=such a draft is offered "Finalize as drafted", whose approval the command would refuse since the sender does not own the home, or the person's command still names the home or a figure of it;
// no_claim=requests are stubbed with a sender who owns another home, and with a reading that answers the proposal's own digest, which no server would for another body.
test("a draft whose home the sender no longer owns counts as changed, whatever digest the reading gives", async () => {
  const mail = { ...DRAFTED, sender: { ...OWNER_OF_ONE, homes: [HOME_204] } };
  let current = detail(mail, {
    draft: draft({
      unit_id: HOME_101.unit_id,
      unit_label: "101",
      proposal: proposal({
        unit_id: HOME_101.unit_id,
        parts: [sectionPart(), figurePart()],
      }),
    }),
  });
  const { calls } = stub({
    [LIST]: () => json(200, page([{ ...mail, status: current.status }])),
    [detailOf(mail)]: () => json(200, current),
    [letterOf(mail)]: () => json(200, letterAnswer()),
    [FINALIZE]: () => {
      current = detail({ ...mail, status: "replied" }, { reply: reply() });
      return executed({
        reply_id: "01960000-0000-7000-8000-0000000000d1",
        letter_sha256: DRAFT_SHA256,
      });
    },
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID, status: "rejected" }),
  });
  await open(staff("manager"), mail);
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([WITH_CHANGES, "Back"]);
  const [body] = await sentTo<LetterBody>(calls, letterPathOf(mail));
  expect(body?.unit_id).toBeNull();
  expect(body?.parts.map((part) => part.sources)).toEqual([
    [{ kind: "section", document_id: DOCUMENT_ID, section: "7.2" }],
    [],
  ]);
  await userEvent.click(finalizeButton(WITH_CHANGES));
  await shownAsReplied();
  expect(postsOf(calls)).toEqual([
    letterPathOf(mail),
    FINALIZE_PATH,
    REJECT_PATH,
  ]);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
});

// protects=M4-2-2 criterion 16 and "The page", "Finalize the reply": where no proposal is pending the button under the letter is the first piece's, "Finalize the reply", which sends the person's own command and nothing after it: so for the form of an email whose draft was rejected, which opens holding the rejected proposal's parts, changed or not;
// fails_when=the form of a rejected draft offers "Finalize as drafted" or "Finalize with changes", sends an approval of a proposal that was decided, or sends a rejection after the person's command;
// no_claim=requests are stubbed. That an approval of a decided proposal ends `proposal_not_pending` is the server's.
test("Finalize the reply stands under the letter where no proposal is pending, and sends the person's command alone", async () => {
  const needs = row(6, "needs_person");
  let current = detail(needs, {
    draft: draft({ proposal: proposal({ status: "rejected" }) }),
  });
  const { calls } = stub({
    [LIST]: () => json(200, page([{ ...needs, status: current.status }])),
    [detailOf(needs)]: () => json(200, current),
    [letterOf(needs)]: () => json(200, letterAnswer()),
    [FINALIZE]: () => {
      current = detail({ ...needs, status: "replied" }, { reply: reply() });
      return executed({
        reply_id: "01960000-0000-7000-8000-0000000000d1",
        letter_sha256: DRAFT_SHA256,
      });
    },
  });
  await open(staff("manager"), needs);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Write a reply" }),
  );
  expect(answerField(1).value).toBe(DRAFT_ANSWER);
  // Unchanged, and with the proposal's own digest: the first piece's
  // button all the same.
  await reviewTheLetter();
  expect(reviewButtons()).toEqual([THE_REPLY, "Back"]);
  await userEvent.click(finalizeButton(THE_REPLY));
  await shownAsReplied();
  expect(postsOf(calls)).toEqual([letterPathOf(needs), FINALIZE_PATH]);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
});

// protects=M4-2-2 criterion 16 and "The page": an approval that got no answer says so in the page's words and sends nothing more until the email and the list were asked again; where the email then still reads as drafted the letter stays and the same call goes out under the key it had; where it reads as replied the approval was carried out after all: the pane shows the replied email, and what waits is said to have changed, once;
// fails_when=an approval with no answer is shown as a refusal, takes the letter away while the email still waits, goes out again under another key, leaves the letter and its button though the email was replied to, or says what waits has changed twice or not at all;
// no_claim=requests are stubbed with an approval that never answers.
test("after an approval with no answer the email is asked again: replied, the pane shows it and what waits has changed, once", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = drafted();
  let carriedOut = false;
  const { calls } = stub({
    ...routesOf(() => current),
    [letterOf(DRAFTED)]: () => json(200, letterAnswer()),
    [APPROVE]: () => {
      if (carriedOut) {
        current = repliedNow();
      }
      return noAnswer();
    },
  });
  await open(staff("manager"), DRAFTED);
  holdWaiting();
  await reviewTheLetter();

  await userEvent.click(finalizeButton(AS_DRAFTED));
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(NOT_KNOWN),
  );
  expect(reviewedLetter()).not.toBeNull();
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);

  carriedOut = true;
  await waitFor(() => expect(finalizeButton(AS_DRAFTED).disabled).toBe(false));
  await userEvent.click(finalizeButton(AS_DRAFTED));
  await shownAsReplied();
  expect(reviewedLetter()).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(waitingIsStale()).toBe(true);
  expect(saidWaitingChanged(said)).toBe(1);
  // The two presses were one call.
  const sent = await sentTo(calls, APPROVE_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]).toEqual(sent[0]);
});
