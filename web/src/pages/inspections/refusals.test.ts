// What a refusal says on the Inspections page
// (docs/specs/m4-7-1-inspections.md, "What a refusal says", criterion 21):
// the one table of the page is the spec's, code by code, and how a command
// ended is read from its answer.
import { expect, test } from "vitest";
import {
  canOnlyBeRejected,
  NO_LONGER,
  NOT_ALLOWED,
  NOT_KNOWN,
  NOT_SAVED,
  REFUSALS,
  refusalWords,
  sent,
} from "./refusals";

// The spec's table, written out: each code with its words. Where the spec
// gives two codes one line, each stands here with those words.
const TABLE: [string, string][] = [
  ["round_exists", "This association already has a round for that day."],
  ["not_an_image", "That file is not a PNG picture."],
  [
    "not_a_world_picture",
    "Only a picture the made-up company already holds can be added.",
  ],
  [
    "image_too_large",
    "That picture has no size, or is wider or taller than 4,096 pixels.",
  ],
  ["duplicate", "This home already has that file in this round."],
  ["uploads_off", "Photographs cannot be added or withdrawn on this copy."],
  ["wrong_association", "That does not belong to this association."],
  ["no_such_section", "That document has no such section."],
  // The words the reading of the photographs gave the code
  // (docs/specs/m4-7-2-photograph-reading.md, "Commands"): a proposal
  // that waits keeps its photograph too.
  [
    "in_use",
    "This photograph holds a finding, is named by a notice or a closing, or has a proposal waiting, and stays.",
  ],
  ["already_withdrawn", "This photograph was withdrawn."],
  ["withdrawn", "This photograph was withdrawn."],
  ["no_rule", "No rule of this kind is in force for this association."],
  ["already_recorded", "This photograph already holds a finding of this kind."],
  [
    "shows_it_put_right",
    "This photograph was used to close a violation of this kind as put right.",
  ],
  [
    "not_after_cure",
    "A violation of this kind was put right at this home in the same round or a later one.",
  ],
  ["closed", "This violation is closed."],
  ["already_closed", "This violation is closed."],
  [
    "before_last_seen",
    "The notice cannot be dated before the day this was last seen.",
  ],
  ["letter_too_long", "The letter would be too long to store."],
  [
    "draft_changed",
    "Something was recorded since this draft was made. Read it again.",
  ],
  [
    "before_last_notice",
    "The notice cannot be dated before the notice before it.",
  ],
  ["wrong_home", "That photograph is of another home."],
  ["not_later", "That photograph was not taken after the last sighting."],
  ["still_seen", "That photograph holds a finding of this kind."],
  [
    "pickup_day",
    "That photograph was taken on the pickup day or the day before it, when containers may stand out.",
  ],
  // The four codes that came with the reading of the photographs
  // (docs/specs/m4-7-2-photograph-reading.md). The first two have the
  // spec's words; the words of a photograph that was marked already and of
  // a proposal that somebody decided meanwhile are this part's.
  [
    "finding_waits",
    "A proposed finding of this kind waits on a later photograph. Decide it first.",
  ],
  ["premise_changed", "What this proposal rested on has changed. Reject it."],
  ["already_looked_at", "This photograph was marked as looked at already."],
  ["proposal_not_pending", "This proposal was decided already."],
];

// protects=M4-7-1 criterion 21: every code of the spec's table of refusals shows its words, in whichever form the command was sent from: a person is told why nothing was done, in the spec's own sentence, and never by a code;
// fails_when=a code of the table has other words than the spec's by a letter, a code is left out or one more stands in the table, `duplicate` says in the form that starts a round that a home has the file, or says anywhere else that the association has a round, a 403 says anything but that the role cannot do this, or a code the table does not list, no code at all or a name every object has is shown as anything but "Could not save. Try again.";
// no_claim=the words are held to the spec's as written out here; that each form shows what this gives is the forms' own tests'. The server decides which code a call ends with.
test("the table of refusals is the spec's, code by code", () => {
  expect(Object.entries(REFUSALS)).toEqual(TABLE);
  expect(TABLE).toHaveLength(29);
  // Twenty-nine codes say twenty-seven things: two pairs share a line.
  expect(new Set(TABLE.map(([, words]) => words)).size).toBe(27);

  for (const [code, words] of TABLE) {
    // A refused call is a 409, and the words are the table's.
    expect(refusalWords({ status: 409, code }), code).toBe(words);
    // A sentence, and no code: a capital first, a full stop last.
    expect(words, code).toMatch(/^[A-Z].*\.$/);
    expect(words, code).not.toContain("_");
    // A role that may not act is told so whatever the code.
    expect(refusalWords({ status: 403, code }), code).toBe(
      "Your role cannot do this.",
    );
  }

  // The one case where a code's words depend on the form: two calls at
  // once that start a round for one day end `duplicate`.
  expect(refusalWords({ status: 409, code: "duplicate" }, "start_round")).toBe(
    "This association already has a round for that day.",
  );
  expect(refusalWords({ status: 409, code: "duplicate" })).toBe(
    "This home already has that file in this round.",
  );
  // Every other code says in that form what it says in any.
  for (const [code, words] of TABLE) {
    if (code !== "duplicate") {
      expect(refusalWords({ status: 409, code }, "start_round"), code).toBe(
        words,
      );
    }
  }

  // Anything not listed.
  for (const refused of [
    { status: 409, code: "something_new" },
    { status: 409, code: undefined },
    { status: 422, code: "validation_error" },
    { status: 404, code: "not_found" },
    { status: 500, code: undefined },
    // A name every object has is no code of the table.
    { status: 409, code: "toString" },
    { status: 409, code: "constructor" },
  ]) {
    expect(refusalWords(refused), JSON.stringify(refused)).toBe(
      "Could not save. Try again.",
    );
    expect(refusalWords(refused, "start_round")).toBe(
      "Could not save. Try again.",
    );
  }
  expect(refusalWords({ status: 403, code: undefined })).toBe(
    "Your role cannot do this.",
  );
  expect(NOT_ALLOWED).toBe("Your role cannot do this.");
  expect(NOT_SAVED).toBe("Could not save. Try again.");
  expect(NOT_KNOWN).toBe(
    "The result is not known. The page has been read again.",
  );
});

// protects=M4-7-2 criterion 15, "a refused approval shows its words and Reject", and the spec's "A refused approval": a proposal whose own command refuses at the approval stays pending and can only be rejected, and the page says so in the spec's sentence; an approval that was refused for another reason says nothing of the kind: a role that may not act, a proposal somebody decided meanwhile, a key that was used for another call, an answer with no code, and a call that failed on the server, after which the proposal may well be carried out;
// fails_when=the sentence is worded otherwise by a letter, a refusal of the proposal's own command, of whatever code, is not read as one, or a 403, `proposal_not_pending`, `key_reuse_mismatch`, a refusal with no code or a 500 is;
// no_claim=the rule alone; that the two buttons of a proposal ask it, and what they then draw, is held where they are drawn, in `PhotographReading.test.tsx` and `ProposedClosing.test.tsx`. Which code a refused approval ends with is the server's.
test("a refused approval is the proposal's own command's refusal by its status and its code, and its sentence is the spec's", () => {
  expect(NO_LONGER).toBe(
    "This proposal can no longer be carried out. Reject it.",
  );
  // The command the proposal holds refused: a conflict with what is
  // stored now, a stored payload that is no longer valid, or a row it
  // names that is gone.
  for (const refused of [
    { status: 409, code: "still_seen" },
    { status: 409, code: "finding_waits" },
    { status: 409, code: "premise_changed" },
    { status: 409, code: "already_recorded" },
    { status: 409, code: "no_rule" },
    { status: 409, code: "withdrawn" },
    { status: 409, code: "something_new" },
    { status: 422, code: "validation_error" },
    { status: 404, code: "not_found" },
  ]) {
    expect(canOnlyBeRejected(refused), JSON.stringify(refused)).toBe(true);
  }
  for (const refused of [
    { status: 403, code: "forbidden" },
    { status: 403, code: "still_seen" },
    { status: 409, code: "proposal_not_pending" },
    { status: 409, code: "key_reuse_mismatch" },
    { status: 409, code: undefined },
    { status: 422, code: undefined },
    { status: 500, code: "internal_error" },
    { status: 502, code: "still_seen" },
  ]) {
    expect(canOnlyBeRejected(refused), JSON.stringify(refused)).toBe(false);
  }
});

/** A request as `api.POST` answers one. */
function answered(status: number, body: unknown) {
  const response = new Response(JSON.stringify(body), { status });
  return Promise.resolve(
    status === 200
      ? { data: body as { result: { round_id: string } }, response }
      : { error: body, response },
  );
}

// protects=after a command a form knows which of three things happened: it was carried out, with its result; it was refused, with the status and the command's own code; or no answer came, so that nothing more is sent until the reading has been asked again (Bills page rule 5);
// fails_when=a call that was carried out is read as refused or loses its result, a refusal loses its status or its code or takes a code from a body that holds none, an empty code or a code that is no text, or a request that fails with no answer is thrown or read as a refusal;
// no_claim=the answers are written by the test in the shape `api.POST` gives; that the client gives that shape is the client's own typing, which `tsc` holds in the two forms that call this.
test("sent reads how a command ended: done, refused with its code, or not known", async () => {
  expect(
    await sent(
      answered(200, {
        outcome: "executed",
        audit_id: "01960000-0000-7000-8000-0000000000b1",
        result: { round_id: "01960000-0000-7000-8000-0000000000f1" },
      }),
    ),
  ).toEqual({
    kind: "done",
    result: { round_id: "01960000-0000-7000-8000-0000000000f1" },
  });
  expect(
    await sent(
      answered(409, {
        outcome: "rejected_invalid",
        error_code: "round_exists",
        detail: "",
        audit_id: "01960000-0000-7000-8000-0000000000b2",
      }),
    ),
  ).toEqual({ kind: "refused", status: 409, code: "round_exists" });
  expect(
    await sent(
      answered(403, {
        outcome: "denied_permission",
        error_code: "role_not_allowed",
        detail: "",
        audit_id: "01960000-0000-7000-8000-0000000000b3",
      }),
    ),
  ).toEqual({ kind: "refused", status: 403, code: "role_not_allowed" });
  // A body with no code, as a body Ninja refused has, an empty code, a
  // code that is no text and a body that is no object.
  for (const body of [
    { detail: [{ msg: "Field required" }] },
    { error_code: "" },
    { error_code: 7 },
    "Bad Gateway",
    null,
  ]) {
    expect(await sent(answered(422, body)), JSON.stringify(body)).toEqual({
      kind: "refused",
      status: 422,
      code: undefined,
    });
  }
  // No answer at all.
  expect(await sent(Promise.reject(new TypeError("Failed to fetch")))).toEqual({
    kind: "unknown",
  });
});
