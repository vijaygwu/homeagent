// The letter of a reply (docs/specs/m4-2-1-owner-emails.md, "The reply's
// form", and criterion 18): the letter's reading and what it is sent, the
// letter in the place of the form, the command that finalizes the letter a
// person read, and in words what came of a reading or a call that made no
// reply.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { WAITING_KEY } from "../../shell/waiting";
import { json } from "../../test/helpers";
import questionnairesSource from "../Questionnaires.tsx?raw";
import type { Detail } from "./reading";
import {
  ABBOTT,
  addFigure,
  addSection,
  answerField,
  associationField,
  DOCUMENT_ID,
  detail,
  detailOf,
  executed,
  FEES,
  FINALIZE,
  FINALIZE_PATH,
  HOME_101,
  holdWaiting,
  homeField,
  LETTER_SHA256,
  LIST,
  letterAnswer,
  letterOf,
  letterPathOf,
  letterRefusal,
  noAnswer,
  OLD_PETS,
  OWNER_OF_ONE,
  openReply,
  PETS,
  PETS_WORDS,
  page,
  pane,
  paneButtons,
  pointField,
  refusal,
  reply,
  replyForm,
  row,
  type Sent,
  searchOf,
  sentTo,
  sheet,
  sheetOf,
  sourcesOf,
  staff,
  stub,
  waitingIsStale,
} from "./support";

const WAITING = row(1, "new", { sender: OWNER_OF_ONE });
const OWED = "Amount owed: $125.00";
// A letter of two parts, as the server would write it.
const TWO_PARTS =
  "An owner may keep two pets.\nSource: Rules of Abbott Townhomes, section 7.2, Pets: Number.\nSource: your account for home 101, as of March 12, 2025. Amount owed: $125.00.\n\nThank you for writing.\nImogen";

type LetterBody = {
  association_id: string;
  unit_id: string | null;
  parts: { point: string | null; answer: string; sources: unknown[] }[];
};

/** The email as it reads once its reply was finalized. */
function repliedNow(): Detail {
  return detail(
    { ...WAITING, status: "replied" },
    { reply: reply({ letter: TWO_PARTS }) },
  );
}

/** The routes the form asks, with the email as `current` gives it. */
function routesOf(current: () => Detail = () => detail(WAITING)) {
  return {
    [LIST]: () => json(200, page([{ ...WAITING, status: current().status }])),
    [detailOf(WAITING)]: () => json(200, current()),
    [searchOf(ABBOTT)]: () => json(200, { items: [PETS, OLD_PETS, FEES] }),
    [sheetOf(WAITING)]: () => json(200, sheet()),
  };
}

/** Writes a reply of two parts: the first with a point, a section and a
 * figure, the second with neither a point nor a source. */
async function writeTwoParts(): Promise<void> {
  fireEvent.change(pointField(1), { target: { value: "Pets" } });
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets." },
  });
  await addSection(1, "7.2");
  await addFigure(1);
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Add another answer" }),
  );
  fireEvent.change(answerField(2), {
    target: { value: "Thank you for writing.\nImogen" },
  });
}

/** What the form holds of the two parts, as it was typed. */
function typed() {
  return {
    association: associationField().value,
    home: homeField()?.value,
    point: pointField(1).value,
    first: answerField(1).value,
    firstSources: sourcesOf(1),
    second: answerField(2).value,
    secondSources: sourcesOf(2),
  };
}

const AS_TYPED = {
  association: ABBOTT.id,
  home: HOME_101.unit_id,
  point: "Pets",
  first: "An owner may keep two pets.",
  firstSources: [PETS_WORDS, OWED],
  second: "Thank you for writing.\nImogen",
  secondSources: [],
};

/** The body the two parts are sent as. */
const BODY: LetterBody = {
  association_id: ABBOTT.id,
  unit_id: HOME_101.unit_id,
  parts: [
    {
      point: "Pets",
      answer: "An owner may keep two pets.",
      sources: [
        { kind: "section", document_id: DOCUMENT_ID, section: "7.2" },
        { kind: "figure", figure: "owed", value: "$125.00" },
      ],
    },
    { point: null, answer: "Thank you for writing.\nImogen", sources: [] },
  ],
};

function review(): HTMLButtonElement {
  return within(replyForm()).getByRole("button", {
    name: "Review the letter",
  }) as HTMLButtonElement;
}

/** The letter that stands in the place of the form, or null. */
function reviewed(): HTMLElement | null {
  return pane().querySelector<HTMLElement>(".owner-email-review");
}

function finalize(): HTMLButtonElement {
  return within(reviewed() as HTMLElement).getByRole("button", {
    name: "Finalize the reply",
  }) as HTMLButtonElement;
}

/** Presses "Review the letter" and waits for the letter. */
async function reviewTheLetter(): Promise<void> {
  await userEvent.click(review());
  await waitFor(() => expect(reviewed()).not.toBeNull());
}

/** How often the page said that what waits has changed. */
function saidTimes(said: { mock: { calls: unknown[][] } }): number {
  return said.mock.calls.filter(
    ([filters]) =>
      JSON.stringify((filters as { queryKey?: unknown })?.queryKey) ===
      JSON.stringify(WAITING_KEY),
  ).length;
}

// protects=M4-2-1 criterion 18, "The reply's form", and owner email rule 5: "Review the letter" sends the letter's reading the association, the home or null, and each part with its point, or null where none was typed, its answer and its sources, a section by its document and its number and a figure by its name with the value a person read; the letter the reading gives is shown as text in the place of the form, whole, with "Finalize the reply" and "Back"; "Back" brings the form back with nothing lost of what was typed; "Finalize the reply" sends `finalize_owner_reply` once, with exactly the body the reading of the shown letter was sent, the email and the digest that reading gave, under the key `keyFor` gives the user, the command and the email; the pane then shows the replied email, and the page says once that what waits has changed;
// fails_when=the reading's body lacks the home, a part or a source, holds a figure's text or a section's title, sends an empty point as a text, the letter is drawn beside the form or cut, "Back" loses a typed text or a source, the command's payload differs from the reading's body by anything but the email and the digest, as when it is built again from a form a person has changed since, the digest is another than the shown letter's, the command is sent twice or before the letter is read, the key is not `keyFor`'s, the pane still shows the form, or the count's key is not invalidated exactly once;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here. That the command makes the letter the reading gave, or refuses, is the server's test.
test("the letter is reviewed in the place of the form, and the command is sent the body the reading was sent, with its digest", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = detail(WAITING);
  let letters = 0;
  const { calls, seen } = stub({
    ...routesOf(() => current),
    [letterOf(WAITING)]: () => {
      letters += 1;
      // Each reading gives a digest of its own.
      return json(200, {
        ...letterAnswer(TWO_PARTS),
        letter_sha256: letters === 1 ? "cd".repeat(32) : LETTER_SHA256,
      });
    },
    [FINALIZE]: () => {
      current = repliedNow();
      return executed({
        reply_id: "01960000-0000-7000-8000-0000000000d1",
        letter_sha256: LETTER_SHA256,
      });
    },
  });
  const user = staff("accountant");
  await openReply(user, WAITING);
  holdWaiting();
  await writeTwoParts();
  expect(typed()).toEqual(AS_TYPED);

  // The reading: one request, with the body of what was typed.
  await reviewTheLetter();
  const first = await sentTo<LetterBody>(calls, letterPathOf(WAITING));
  expect(first).toEqual([BODY]);
  // The letter stands in the place of the form: as text, whole, in an
  // element of its own that holds no element.
  expect(pane().querySelector("form")).toBeNull();
  const letter = (reviewed() as HTMLElement).querySelector(
    ".owner-email-letter",
  );
  expect(letter?.textContent).toBe(TWO_PARTS);
  expect(letter?.children).toHaveLength(0);
  expect(document.activeElement).toBe(letter);
  expect(paneButtons()).toEqual(["Finalize the reply", "Back"]);
  // Nothing was finalized by the reading.
  expect(await sentTo(calls, FINALIZE_PATH)).toEqual([]);

  // Back: the form, with nothing lost of what was typed.
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  expect(reviewed()).toBeNull();
  expect(typed()).toEqual(AS_TYPED);
  expect(document.activeElement).toBe(associationField());

  // The first answer is changed, and the letter is read again: the
  // second reading is sent the changed body.
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets, of any kind." },
  });
  await reviewTheLetter();
  const changed: LetterBody = {
    ...BODY,
    parts: [
      {
        ...(BODY.parts[0] as LetterBody["parts"][number]),
        answer: "An owner may keep two pets, of any kind.",
      },
      BODY.parts[1] as LetterBody["parts"][number],
    ],
  };
  const readings = await sentTo<LetterBody>(calls, letterPathOf(WAITING));
  expect(readings).toEqual([BODY, changed]);

  // Finalize: one command, with the body of the reading whose letter is
  // shown, the email, and the digest that reading gave.
  await userEvent.click(finalize());
  await waitFor(() =>
    expect(pane().querySelector(".owner-email-outcome")).not.toBeNull(),
  );
  const sent = await sentTo(calls, FINALIZE_PATH);
  expect(sent).toHaveLength(1);
  const [{ idempotency_key: key, payload }] = sent as [Sent];
  expect(payload).toEqual({
    ...readings[1],
    email_id: WAITING.id,
    letter_sha256: LETTER_SHA256,
  });
  // Held to each other: what the command was sent, less the email and the
  // digest, is what the reading was sent, key for key.
  const { email_id, letter_sha256, ...rest } = payload;
  expect(rest).toEqual(readings[1]);
  expect(Object.keys(rest).sort()).toEqual(
    Object.keys(readings[1] as LetterBody).sort(),
  );
  expect([email_id, letter_sha256]).toEqual([WAITING.id, LETTER_SHA256]);
  expect(key).toBe(
    keyFor(
      { userId: user.id, command: "finalize_owner_reply", rowId: WAITING.id },
      payload,
    ),
  );

  // The pane shows the replied email, and offers nothing.
  expect(pane().querySelector(".owner-email-outcome .pill")?.textContent).toBe(
    "Replied",
  );
  expect(pane().querySelector(".owner-email-letter")?.textContent).toBe(
    TWO_PARTS,
  );
  expect(reviewed()).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(
    seen().filter(
      (request) => request === `GET /api/owner-emails/${WAITING.id}`,
    ),
  ).toHaveLength(2);
  // What waits has changed: said once.
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
});

// The nine codes the letter's reading answers 409 with, each with the
// detail the server sends and the words the table has for it.
const READING_REFUSALS: [string, string | undefined, string][] = [
  ["already_finished", undefined, "This email is already finished."],
  [
    "wrong_association",
    undefined,
    "That home is not a home of the chosen association.",
  ],
  [
    "not_the_senders_home",
    undefined,
    "The sender's address is not on the record of an owner of that home today.",
  ],
  [
    "figure_without_home",
    undefined,
    "Choose a home before you cite a figure of an account.",
  ],
  ["no_books", undefined, "This association has no books in the product."],
  [
    "unknown_source",
    "part 2, source 1",
    "Answer 2, source 1 is not a section of this association's documents or a figure of the account.",
  ],
  [
    "replaced_source",
    "part 2, source 1",
    "Answer 2, source 1 is a section that has been replaced.",
  ],
  [
    "figure_changed",
    undefined,
    "A figure of the account has changed since it was added. Remove it and add it again.",
  ],
  [
    "letter_too_long",
    undefined,
    "The letter is too long. Shorten an answer or remove a source.",
  ],
];

// protects=M4-2-1 criterion 18, "The reply's form": a 409 of the letter's reading is shown above the form in the table's words, each of the nine codes the reading has, with the answer and the source a detail names, counted as the server counts them; the form stays, and nothing is lost of what was typed: the association, the home, every point, answer and source; no letter is shown, nothing is finalized, and nothing is said of what waits;
// fails_when=a code's words differ from the table's by a letter, `part 2, source 1` is not written as "Answer 2, source 1", the sentence stands under the form or outside it, a refusal empties a field, removes a source, closes the form or shows a letter, the email is read again so that the form is lost, or the count's key is invalidated;
// no_claim=the reading is stubbed with each code; that the reading answers the code the command would refuse with is the server's test.
test.each(READING_REFUSALS)(
  "a 409 of the reading with %s keeps what was typed and reads in the table's words",
  async (code, refusedDetail, words) => {
    const said = vi.spyOn(queryClient, "invalidateQueries");
    const { calls, seen } = stub({
      ...routesOf(),
      [letterOf(WAITING)]: () => letterRefusal(code, refusedDetail),
    });
    await openReply(staff("manager"), WAITING);
    holdWaiting();
    await writeTwoParts();
    await userEvent.click(review());
    const alert = await within(pane()).findByRole("alert");
    expect(alert.textContent).toBe(words);
    // Above the form: the first thing in it.
    expect(replyForm().firstElementChild).toBe(alert);
    // Nothing is lost of what was typed, and the form can be sent again.
    expect(typed()).toEqual(AS_TYPED);
    expect(reviewed()).toBeNull();
    await waitFor(() => expect(review().disabled).toBe(false));
    expect(await sentTo(calls, letterPathOf(WAITING))).toHaveLength(1);
    expect(await sentTo(calls, FINALIZE_PATH)).toEqual([]);
    // The email was read once, when it was opened, and not again.
    expect(
      seen().filter(
        (request) => request === `GET /api/owner-emails/${WAITING.id}`,
      ),
    ).toHaveLength(1);
    expect(waitingIsStale()).toBe(false);
    expect(saidTimes(said)).toBe(0);
  },
);

// protects=M4-2-1 criterion 18, "The reply's form": a refusal of the command stands above the letter while the letter is shown, in the same words as the reading's: that the letter has changed since it was read, that the email is already finished, for `already_finished` and for `duplicate`, and for a source the answer and the source its detail names; the letter stays, "Back" brings the form back as it was typed, and nothing is said of what waits;
// fails_when=a refusal of the command takes the letter away, stands under it or in the form, reads otherwise than the table has it, loses what was typed, sends the command again by itself, or invalidates the count's key;
// no_claim=the command is stubbed with each refusal; that the command refuses a letter other than the one it was handed the digest of is the server's test.
test("a refusal of the command stands above the letter while the letter is shown", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer: () => Response = () => refusal(409, "another_letter");
  const { calls } = stub({
    ...routesOf(),
    [letterOf(WAITING)]: () => json(200, letterAnswer(TWO_PARTS)),
    [FINALIZE]: () => answer(),
  });
  await openReply(staff("manager"), WAITING);
  holdWaiting();
  await writeTwoParts();
  await reviewTheLetter();

  const refusals: [string, string | undefined, string][] = [
    [
      "another_letter",
      undefined,
      "The letter has changed since you read it. Review it again.",
    ],
    ["already_finished", undefined, "This email is already finished."],
    ["duplicate", undefined, "This email is already finished."],
    [
      "replaced_source",
      "part 1, source 1",
      "Answer 1, source 1 is a section that has been replaced.",
    ],
    [
      "unknown_source",
      "part 12, source 5",
      "Answer 12, source 5 is not a section of this association's documents or a figure of the account.",
    ],
    [
      "figure_changed",
      undefined,
      "A figure of the account has changed since it was added. Remove it and add it again.",
    ],
  ];
  for (const [code, refusedDetail, words] of refusals) {
    answer = () => refusal(409, code, refusedDetail);
    await waitFor(() => expect(finalize().disabled).toBe(false));
    await userEvent.click(finalize());
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent, code).toBe(words),
    );
    // Above the letter, which stays.
    expect(reviewed(), `${code}: the letter is still shown`).not.toBeNull();
    const shown = reviewed() as HTMLElement;
    expect(
      Array.from(shown.children).map((part) => part.className),
      code,
    ).toEqual(["error", "owner-email-letter", "form-buttons"]);
    expect(shown.querySelector(".owner-email-letter")?.textContent).toBe(
      TWO_PARTS,
    );
    expect(pane().querySelector("form")).toBeNull();
  }
  // One command for each press, and no more.
  expect(await sentTo(calls, FINALIZE_PATH)).toHaveLength(refusals.length);
  expect(waitingIsStale()).toBe(false);
  expect(saidTimes(said)).toBe(0);

  // Back: the form, as it was typed, and the refusal is gone.
  await waitFor(() => expect(finalize().disabled).toBe(false));
  await userEvent.click(within(pane()).getByRole("button", { name: "Back" }));
  expect(typed()).toEqual(AS_TYPED);
  expect(within(pane()).queryByRole("alert")).toBeNull();
});

// The four sentences the page has for what the table does not list, as
// the questionnaires' page writes them.
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const NOT_KNOWN = "The result is not known. The list has been refreshed.";
const NOT_KNOWN_NOT_REFRESHED =
  "The result is not known. The list could not be refreshed.";

// protects=M4-2-1 criterion 18, "The reply's form": for what the table does not list the page takes the words the questionnaires' page has: for a body the payload would not take and for a call that failed, "Could not save. Try again."; for a role that may not, "Your role cannot do this."; and for a call that got no answer, that the result is not known, after which nothing more is sent until the email and the list have been asked again; for the letter's reading and for the command alike, above the form and above the letter; each of the four sentences is one the questionnaires' page's own file holds;
// fails_when=a 422, a 403, a 500 or a call with no answer reads otherwise than the questionnaires' page has it, one of the four sentences is no longer in that page's file, a 409 with a code the table lacks or a detail that names no place prints the code or the detail, the form or the letter can be sent while a result is not known, or what was typed is lost;
// no_claim=requests are stubbed. The questionnaires' page says of an open questionnaire that it was fetched again, which is no sentence for an email: this page takes that page's two sentences of the list, and asks the list again with the email so that they are true.
test("a body the payload would not take, a 403, a 500 and no answer read in the questionnaires' page's words", async () => {
  for (const sentence of [
    NOT_ALLOWED,
    NOT_SAVED,
    NOT_KNOWN,
    NOT_KNOWN_NOT_REFRESHED,
  ]) {
    expect(questionnairesSource, sentence).toContain(`"${sentence}"`);
  }
  expect(questionnairesSource).toContain("Refresh the list");

  let reading: () => Response = () => json(200, letterAnswer(TWO_PARTS));
  let command: () => Response = noAnswer;
  let readFails = false;
  const { calls, seen } = stub({
    ...routesOf(),
    [detailOf(WAITING)]: () =>
      readFails ? json(500, { detail: "down" }) : json(200, detail(WAITING)),
    [letterOf(WAITING)]: () => reading(),
    [FINALIZE]: () => command(),
  });
  await openReply(staff("manager"), WAITING);
  await writeTwoParts();

  // The reading, refused in each way the table does not list.
  const refused: [string, () => Response, string][] = [
    ["422", () => json(422, { detail: [{ msg: "too long" }] }), NOT_SAVED],
    ["403", () => json(403, { detail: "forbidden" }), NOT_ALLOWED],
    ["500", () => json(500, { detail: "Server error" }), NOT_SAVED],
    ["404", () => json(404, { detail: "not found" }), NOT_SAVED],
    // A code the table lacks, and a detail that names no place.
    ["409 new_code", () => letterRefusal("new_code"), NOT_SAVED],
    [
      "409 no place",
      () => letterRefusal("unknown_source", "unknown_source"),
      NOT_SAVED,
    ],
    // A table's code under another status is not the table's.
    [
      "500 with a code",
      () => json(500, { error_code: "no_books", detail: "no_books" }),
      NOT_SAVED,
    ],
  ];
  for (const [name, answer, words] of refused) {
    reading = answer;
    await waitFor(() => expect(review().disabled).toBe(false));
    await userEvent.click(review());
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent, name).toBe(words),
    );
    expect(replyForm().firstElementChild?.getAttribute("role"), name).toBe(
      "alert",
    );
    expect(typed(), name).toEqual(AS_TYPED);
  }

  // The reading with no answer, while the email cannot be asked again:
  // nothing more is sent.
  reading = noAnswer;
  readFails = true;
  await waitFor(() => expect(review().disabled).toBe(false));
  const before = (await sentTo(calls, letterPathOf(WAITING))).length;
  await userEvent.click(review());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      `${NOT_KNOWN_NOT_REFRESHED}Refresh the list`,
    ),
  );
  expect(review().disabled).toBe(true);
  await userEvent.click(review());
  expect(await sentTo(calls, letterPathOf(WAITING))).toHaveLength(before + 1);
  expect(typed()).toEqual(AS_TYPED);
  // Once they have been asked again the letter can be read.
  readFails = false;
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(NOT_KNOWN),
  );
  expect(review().disabled).toBe(false);
  reading = () => json(200, letterAnswer(TWO_PARTS));
  await reviewTheLetter();
  expect(within(pane()).queryByRole("alert")).toBeNull();

  // The command with no answer: the same two sentences, above the letter.
  readFails = true;
  await userEvent.click(finalize());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(
      `${NOT_KNOWN_NOT_REFRESHED}Refresh the list`,
    ),
  );
  expect(finalize().disabled).toBe(true);
  expect((reviewed() as HTMLElement).firstElementChild?.className).toBe(
    "error",
  );
  readFails = false;
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(NOT_KNOWN),
  );
  // The command, refused in each way the table does not list. The same
  // call goes out under the key it had.
  const commands: [string, () => Response, string][] = [
    ["422", () => refusal(422, "validation_error"), NOT_SAVED],
    ["403", () => refusal(403, "forbidden"), NOT_ALLOWED],
    ["500", () => refusal(500, "internal_error"), NOT_SAVED],
    ["404", () => refusal(404, "not_found"), NOT_SAVED],
    ["409 key", () => refusal(409, "key_reuse_mismatch"), NOT_SAVED],
  ];
  for (const [name, answer, words] of commands) {
    command = answer;
    await waitFor(() => expect(finalize().disabled).toBe(false));
    await userEvent.click(finalize());
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent, name).toBe(words),
    );
    expect(
      (reviewed() as HTMLElement).querySelector(".owner-email-letter")
        ?.textContent,
      name,
    ).toBe(TWO_PARTS);
  }
  const sent = await sentTo(calls, FINALIZE_PATH);
  expect(sent).toHaveLength(commands.length + 1);
  expect(new Set(sent.map((one) => JSON.stringify(one))).size).toBe(1);
  // The list was asked again with the email after each call with no
  // answer, and not after a refusal.
  expect(
    seen().filter((request) => request.startsWith(`${LIST}?`)),
  ).toHaveLength(5);
});

// protects=M4-2-1 criterion 18, "The reply's form": where the email reads as replied after a call of the command that got no answer, the command was carried out after all: the pane shows the replied email, and what waits is said to have changed, once; where it still reads as one that waits, the letter stays, nothing is said of what waits, and the same call can be sent again under the key it had;
// fails_when=a call with no answer that was carried out leaves the letter and its button, so that a second reply is tried, says nothing of what waits or says it twice; or a call with no answer that changed nothing invalidates the count's key or goes out again under another key;
// no_claim=requests are stubbed.
test("after no answer the email is asked again: replied, the pane shows it and what waits has changed, once", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let current = detail(WAITING);
  let carriedOut = false;
  const { calls } = stub({
    ...routesOf(() => current),
    [letterOf(WAITING)]: () => json(200, letterAnswer(TWO_PARTS)),
    [FINALIZE]: () => {
      if (carriedOut) {
        current = repliedNow();
      }
      return noAnswer();
    },
  });
  await openReply(staff("manager"), WAITING);
  holdWaiting();
  await writeTwoParts();
  await reviewTheLetter();

  // No answer, and the email still waits: the letter stays.
  await userEvent.click(finalize());
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(NOT_KNOWN),
  );
  expect(reviewed()).not.toBeNull();
  expect(waitingIsStale()).toBe(false);
  expect(saidTimes(said)).toBe(0);

  // No answer again, and this time the call was carried out.
  carriedOut = true;
  await waitFor(() => expect(finalize().disabled).toBe(false));
  await userEvent.click(finalize());
  await waitFor(() =>
    expect(pane().querySelector(".owner-email-outcome")).not.toBeNull(),
  );
  expect(pane().querySelector(".owner-email-outcome .pill")?.textContent).toBe(
    "Replied",
  );
  expect(reviewed()).toBeNull();
  expect(paneButtons()).toEqual([]);
  expect(waitingIsStale()).toBe(true);
  expect(saidTimes(said)).toBe(1);
  // The two presses were one call.
  const sent = await sentTo(calls, FINALIZE_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[1]).toEqual(sent[0]);
});

// protects=M4-2-1 criterion 18 and the known limit of a NUL character: the reply's form takes a NUL character out of every text it sends, a point and an answer, and the white space around each, as the questionnaire's form does, and changes nothing else: a line break inside an answer stays; a point that holds nothing but white space or a NUL is sent as null; an answer that holds nothing else sends nothing and takes the keyboard's place; and the command is sent the texts the reading was sent;
// fails_when=a NUL character reaches the reading's body or the command's payload, a text is sent with the white space around it, a line break inside an answer is lost, an empty point is sent as an empty text, which the payload refuses, an answer of white space is sent, or the command's texts differ from the reading's;
// no_claim=requests are stubbed; that the reading and the command trim a text alike is the server's test.
test("a NUL character is taken out of every text the reply's form sends", async () => {
  const { calls } = stub({
    ...routesOf(),
    [letterOf(WAITING)]: () => json(200, letterAnswer()),
    [FINALIZE]: () => refusal(409, "another_letter"),
  });
  await openReply(staff("manager"), WAITING);

  // An answer of white space and a NUL character is no answer.
  fireEvent.change(answerField(1), { target: { value: " \u0000\n " } });
  await userEvent.click(review());
  expect(document.activeElement).toBe(answerField(1));
  expect(await sentTo(calls, letterPathOf(WAITING))).toEqual([]);

  fireEvent.change(pointField(1), { target: { value: " \u0000Pe\u0000ts " } });
  fireEvent.change(answerField(1), {
    target: {
      value: "\u0000 An owner may keep\u0000 two pets.\nOf any kind.\n",
    },
  });
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Add another answer" }),
  );
  // A point of white space alone is no point.
  fireEvent.change(pointField(2), { target: { value: " \u0000 " } });
  fireEvent.change(answerField(2), { target: { value: "Thank\u0000 you." } });
  await reviewTheLetter();
  const [body] = await sentTo<LetterBody>(calls, letterPathOf(WAITING));
  expect(body?.parts).toEqual([
    {
      point: "Pets",
      answer: "An owner may keep two pets.\nOf any kind.",
      sources: [],
    },
    { point: null, answer: "Thank you.", sources: [] },
  ]);
  expect(JSON.stringify(body)).not.toContain("\\u0000");

  // The command is sent the same texts.
  await userEvent.click(finalize());
  await within(pane()).findByRole("alert");
  const [sent] = (await sentTo(calls, FINALIZE_PATH)) as [Sent];
  expect(sent.payload.parts).toEqual(body?.parts);
  expect(JSON.stringify(sent)).not.toContain("\\u0000");
});

// A text that would be markup if it were ever set as HTML.
function markup(what: string): string {
  return `<b>${what}</b><script>window.planted = "${what}"</script><img src=x onerror="window.planted = 1">`;
}

// protects=M4-2-1 criterion 18, owner email rule 7 and document rule 4: nothing of a reply is ever set as HTML while it is written and reviewed: a section's title, heading and snippet in the search, a source in an answer's list, a figure's text and value, and the letter the reading gave, each of which holds a tag, are in the document as those characters, and no such element exists and nothing ran;
// fails_when=a result of the search, a source, a figure or the reviewed letter is set as HTML, so that a `b`, a `script` or an `img` element stands in the document or the planted code ran, or a text is cut at its first tag;
// no_claim=the answers are stubbed. The email itself and a finalized reply are held to the same by the pane's own test.
test("a search's result, a source, a figure and the reviewed letter that hold a tag are shown as text", async () => {
  const planted = () => (window as unknown as { planted?: unknown }).planted;
  const elements = () =>
    document.body.querySelectorAll("b, script, img").length;
  const marked = {
    ...PETS,
    title: markup("title"),
    heading: markup("heading"),
    snippet: `${markup("snippet")} [[two]] pets`,
  };
  stub({
    ...routesOf(),
    [searchOf(ABBOTT)]: () => json(200, { items: [marked] }),
    [sheetOf(WAITING)]: () =>
      json(200, {
        ...sheet(),
        figures: [
          { name: "owed", text: markup("text"), value: markup("value") },
        ],
      }),
    [letterOf(WAITING)]: () =>
      json(200, letterAnswer(`${markup("letter")}\nSource: a section.`)),
  });
  await openReply(staff("manager"), WAITING);
  fireEvent.change(pointField(1), { target: { value: markup("point") } });
  fireEvent.change(answerField(1), { target: { value: markup("answer") } });

  // The search's result.
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Add a section" }),
  );
  fireEvent.change(screen.getByLabelText("Search the documents"), {
    target: { value: "pets" },
  });
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
  const result = await waitFor(() => {
    const found = replyForm().querySelector(".owner-email-hits > li");
    expect(found).not.toBeNull();
    return found as HTMLElement;
  });
  expect(elements()).toBe(0);
  expect(result.querySelector(".owner-email-hit-title")?.textContent).toBe(
    markup("title"),
  );
  expect(result.querySelector(".owner-email-hit-section")?.textContent).toBe(
    `7.2 ${markup("heading")}`,
  );
  expect(result.querySelector(".owner-email-hit-snippet")?.textContent).toBe(
    `${markup("snippet")} two pets`,
  );
  // The source it becomes, and a figure.
  await userEvent.click(
    within(result).getByRole("button", { name: "Add this section" }),
  );
  await addFigure(1, markup("text"));
  expect(sourcesOf(1)).toEqual([
    `${markup("title")}, section 7.2, ${markup("heading")}`,
    `${markup("text")}: ${markup("value")}`,
  ]);
  expect(elements()).toBe(0);

  // The letter the reading gave.
  await reviewTheLetter();
  const letter = (reviewed() as HTMLElement).querySelector(
    ".owner-email-letter",
  );
  expect(letter?.textContent).toBe(`${markup("letter")}\nSource: a section.`);
  expect(letter?.children).toHaveLength(0);
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
});
