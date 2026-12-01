// The words of the Owner emails page
// (docs/specs/m4-2-1-owner-emails.md, "The page"): the table of the codes a
// reply is refused with, held to the spec's words and to the codes the
// server's own files write, and the sentences of whose record an address
// is on.
//
// This is a test of the screens and not of the server: the `web` service
// has the whole repository at `/repo`, so the server's files are read from
// the disk, as text, as `web/src/commands.test.ts` reads them.
import { expect, test } from "vitest";
import {
  filterOf,
  ownerEmailAddress,
  sectionAddress,
  statusAsked,
} from "./reading";
import { RECORD_SENTENCES } from "./support";
import {
  addRefusalWords,
  clean,
  figureWords,
  moreOnFigures,
  NOT_ALLOWED,
  NOT_SAVED,
  REFUSAL_CODES,
  recordWords,
  refusalWords,
  sectionWords,
  subjectText,
} from "./words";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

/** A file of the server, by its path from `server/`, as text. */
function server(path: string): string {
  return node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/../server/${path}`, "utf8");
}

// The spec's table, written out: a code, the detail the server sends with
// it, and the words.
const TABLE: [string, string, string][] = [
  ["already_finished", "already_finished", "This email is already finished."],
  ["duplicate", "duplicate", "This email is already finished."],
  [
    "wrong_association",
    "wrong_association",
    "That home is not a home of the chosen association.",
  ],
  [
    "not_the_senders_home",
    "not_the_senders_home",
    "The sender's address is not on the record of an owner of that home today.",
  ],
  [
    "figure_without_home",
    "figure_without_home",
    "Choose a home before you cite a figure of an account.",
  ],
  ["no_books", "no_books", "This association has no books in the product."],
  [
    "unknown_source",
    "part 2, source 1",
    "Answer 2, source 1 is not a section of this association's documents or a figure of the account.",
  ],
  [
    "replaced_source",
    "part 3, source 5",
    "Answer 3, source 5 is a section that has been replaced.",
  ],
  [
    "figure_changed",
    "figure_changed",
    "A figure of the account has changed since it was added. Remove it and add it again.",
  ],
  [
    "letter_too_long",
    "letter_too_long",
    "The letter is too long. Shorten an answer or remove a source.",
  ],
  [
    "another_letter",
    "another_letter",
    "The letter has changed since you read it. Review it again.",
  ],
];

// protects=M4-2-1 criterion 18, "The reply's form": the table of the ten codes stands in a file of the page's folder and holds the spec's words, letter for letter, for each of the ten codes `finalize_owner_reply` refuses with and for `duplicate`, which reads as `already_finished` does; the two codes whose detail names a part and a source read with them, as "Answer {n}, source {m}"; a 403 reads in the questionnaires' page's words whatever its code, and everything the table does not list in that page's words for a call that was not saved; and the table holds every code the server's own rule and command write;
// fails_when=a code's words differ from the spec's by a letter, a code of the spec is missing or one more stands in the table, `duplicate` reads otherwise than `already_finished`, a detail's numbers are swapped, left out or printed as the server wrote them, a detail that names no place prints anything of itself, a code the table lacks or a table's code under another status than 409 prints the code, or the server's rule or its command comes to refuse with a code the table has no words for;
// no_claim=the words are held to the spec's as written out here, and the codes to the server's two files read as text: a code a handler raised under a name put together at run time would not be seen. That the page draws these words where the spec puts them is the forms' own tests.
test("the table of the codes holds the spec's words, and every code the server refuses a reply with", () => {
  for (const [code, detail, words] of TABLE) {
    expect(refusalWords({ status: 409, code, detail }), code).toBe(words);
  }
  // The table holds those eleven and no other.
  expect([...REFUSAL_CODES].sort()).toEqual(TABLE.map(([code]) => code).sort());
  expect(new Set(REFUSAL_CODES).size).toBe(11);
  // The ten of the command are each said in words of their own, and
  // `duplicate` in the first's.
  expect(new Set(TABLE.map(([, , words]) => words)).size).toBe(10);

  // The nine codes of the server's one rule, in its order, and the tenth,
  // which the handler alone raises: each has its words.
  const rule = /REFUSALS = \(([^)]*)\)/.exec(server("correspondence/rules.py"));
  const ofTheRule = [...(rule?.[1] ?? "").matchAll(/"([a-z_]+)"/g)].map(
    (found) => found[1] ?? "",
  );
  expect(ofTheRule).toEqual([
    "already_finished",
    "wrong_association",
    "not_the_senders_home",
    "figure_without_home",
    "no_books",
    "unknown_source",
    "replaced_source",
    "figure_changed",
    "letter_too_long",
  ]);
  const raised = [
    "correspondence/commands/finalize_owner_reply.py",
    "correspondence/commands/set_owner_email_aside.py",
  ].flatMap((path) =>
    [...server(path).matchAll(/CommandError\(\s*"([a-z_]+)"/g)].map(
      (found) => found[1] ?? "",
    ),
  );
  expect(raised.sort()).toEqual(["already_finished", "another_letter"]);
  for (const code of [...ofTheRule, ...raised, "duplicate"]) {
    expect(REFUSAL_CODES, code).toContain(code);
  }

  // The two codes that name a place read with the numbers the detail
  // holds, and with nothing else of it.
  expect(
    refusalWords({
      status: 409,
      code: "unknown_source",
      detail: "part 12, source 3",
    }),
  ).toBe(
    "Answer 12, source 3 is not a section of this association's documents or a figure of the account.",
  );
  for (const detail of [
    undefined,
    "",
    "unknown_source",
    "part 0, source 1",
    "part 2, source 0",
    "part 2",
    "part 2, source 1 and more",
    "Part 2, source 1",
    "part two, source one",
  ]) {
    for (const code of ["unknown_source", "replaced_source"]) {
      expect(
        refusalWords({ status: 409, code, detail }),
        `${code}: ${detail}`,
      ).toBe(NOT_SAVED);
    }
  }
  // A detail is read for those two codes alone.
  expect(
    refusalWords({
      status: 409,
      code: "no_books",
      detail: "part 2, source 1",
    }),
  ).toBe("This association has no books in the product.");

  // What the table does not list.
  expect(NOT_ALLOWED).toBe("Your role cannot do this.");
  expect(NOT_SAVED).toBe("Could not save. Try again.");
  for (const [code] of TABLE) {
    // A role that may not act, whatever the code.
    expect(refusalWords({ status: 403, code, detail: undefined }), code).toBe(
      NOT_ALLOWED,
    );
    // A table's code under another status is not the table's.
    for (const status of [400, 404, 422, 500, 503]) {
      expect(
        refusalWords({ status, code, detail: "part 2, source 1" }),
        `${status} ${code}`,
      ).toBe(NOT_SAVED);
    }
  }
  for (const code of [
    undefined,
    "",
    "validation_error",
    "key_reuse_mismatch",
    "toString",
    "constructor",
    "some_new_code",
  ]) {
    expect(
      refusalWords({ status: 409, code, detail: undefined }),
      String(code),
    ).toBe(NOT_SAVED);
  }

  // The form that adds an email has its own sentence for `duplicate`, and
  // the page's words for everything else.
  expect(
    addRefusalWords({ status: 409, code: "duplicate", detail: undefined }),
  ).toBe(
    "This email may have been added already. Look for it in the list before you add it again.",
  );
  expect(
    addRefusalWords({ status: 409, code: "already_finished", detail: "" }),
  ).toBe("This email is already finished.");
  expect(
    addRefusalWords({ status: 403, code: "duplicate", detail: undefined }),
  ).toBe(NOT_ALLOWED);
  expect(
    addRefusalWords({ status: 422, code: "duplicate", detail: undefined }),
  ).toBe(NOT_SAVED);
});

// protects=M4-2-1 criterion 18 and "Who sent it": whose record an address is on reads in the spec's seven sentences, by the standing and by whether one person or several have the address, and what follows from a standing for a figure of an account in the spec's two; the record's name, the home's label and its association are written as they came;
// fails_when=a sentence differs from the spec's by a letter, the forms for one person and for several are swapped, the number of homes stands for the number of people, or a standing has the other's sentence about a figure;
// no_claim=the function alone, with a sender of each standing written out in this folder's fixtures; that the list and the pane draw the sentence is their own tests'.
test("whose record an address is on reads in the spec's seven sentences, and what follows for a figure in its two", () => {
  expect(RECORD_SENTENCES).toHaveLength(7);
  for (const [name, sender, sentence] of RECORD_SENTENCES) {
    expect(recordWords(sender), name).toBe(sentence);
  }
  expect(new Set(RECORD_SENTENCES.map(([, , sentence]) => sentence)).size).toBe(
    7,
  );
  // What follows for a figure, by the standing alone.
  expect(
    RECORD_SENTENCES.map(([, sender]) => [
      sender.standing,
      moreOnFigures(sender),
    ]),
  ).toEqual([
    ["owner_of_one", null],
    [
      "owner_of_several",
      "Choose the home this is about before you add a figure.",
    ],
    [
      "owns_no_home",
      "A reply to this address can hold no figure of an account.",
    ],
    ["unknown", "A reply to this address can hold no figure of an account."],
    ["owner_of_one", null],
    [
      "owner_of_several",
      "Choose the home this is about before you add a figure.",
    ],
    [
      "owns_no_home",
      "A reply to this address can hold no figure of an account.",
    ],
  ]);
});

// protects=M4-2-1 criterion 18: a text is sent without a NUL character and without the white space around it, and is otherwise as it was typed; an email with no subject reads "(no subject)"; a cited section is named by its document's title, its number and its heading, and by what is there where one could not be read; a figure by its text and its value as they came; and the page's two addresses and the list's choices are written in one place;
// fails_when=`clean` leaves a NUL character or the white space at an end, or changes a line break or a letter inside a text; an empty or a missing subject reads empty; a section's name prints "null" or an empty part; a figure's value is rewritten; an address is written otherwise than the routes have it; or a value that is no choice is taken for one;
// no_claim=the functions alone.
test("a text is cleaned of a NUL character alone, and the page's small words and addresses are as the spec has them", () => {
  expect(clean(" \u0000a\u0000b \n c\u0000 ")).toBe("ab \n c");
  expect(clean("\u0000")).toBe("");
  expect(clean("  ")).toBe("");
  expect(clean("as typed")).toBe("as typed");
  expect(clean("line one\r\nline two")).toBe("line one\r\nline two");

  expect(subjectText("")).toBe("(no subject)");
  expect(subjectText(null)).toBe("(no subject)");
  expect(subjectText("A second dog")).toBe("A second dog");
  expect(subjectText(" ")).toBe(" ");

  expect(sectionWords("Rules of Abbott Townhomes", "7.2", "Pets: Number")).toBe(
    "Rules of Abbott Townhomes, section 7.2, Pets: Number",
  );
  expect(sectionWords(null, "7.2", "Pets: Number")).toBe(
    "section 7.2, Pets: Number",
  );
  expect(sectionWords("Rules of Abbott Townhomes", "7.2", null)).toBe(
    "Rules of Abbott Townhomes, section 7.2",
  );
  expect(sectionWords(null, "7.2", null)).toBe("section 7.2");
  expect(figureWords("Amount owed", "$125.00")).toBe("Amount owed: $125.00");
  expect(figureWords("Day of the latest payment", "none")).toBe(
    "Day of the latest payment: none",
  );

  // The two addresses, and a section's on the Documents page.
  expect(ownerEmailAddress(null)).toBe("/owner-emails");
  expect(ownerEmailAddress(undefined, "status=all")).toBe(
    "/owner-emails?status=all",
  );
  expect(ownerEmailAddress("e1")).toBe("/owner-emails/e1");
  expect(ownerEmailAddress("e1", "status=replied")).toBe(
    "/owner-emails/e1?status=replied",
  );
  expect(sectionAddress("a1", "d1", "7.2")).toBe(
    "/associations/a1/documents/d1#s-7.2",
  );

  // The choices of the list: what an address holds, and what is asked.
  for (const [value, filter, asked] of [
    [null, "waiting", "waiting"],
    ["", "waiting", "waiting"],
    ["waiting", "waiting", "waiting"],
    ["new", "waiting", "waiting"],
    ["Replied", "waiting", "waiting"],
    ["replied", "replied", "replied"],
    ["set_aside", "set_aside", "set_aside"],
    ["all", "all", undefined],
  ] as const) {
    expect(filterOf(value), String(value)).toBe(filter);
    expect(statusAsked(filterOf(value)), String(value)).toBe(asked);
  }
});
