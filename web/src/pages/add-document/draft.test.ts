// The sections of a document before it is saved
// (docs/specs/m5-1-association-onboarding.md, "The two forms").
import { expect, test } from "vitest";
import type { Split, SplitSection } from "../../api/onboarding";
import {
  beginningOf,
  beginSection,
  changeHeading,
  changeNumber,
  documentProblems,
  endHeadingAt,
  endsTheText,
  headingEnds,
  isTicked,
  joinWithAbove,
  lengthOf,
  MOST_CHARACTERS,
  MOST_SECTIONS,
  type Piece,
  piecesOf,
  problemsOf,
  sayAllParts,
  sayNoHeading,
  sayPart,
  sectionsOf,
  setTick,
  stillMissing,
  takeOutTitle,
  textOf,
  tickFor,
  titlesAsked,
} from "./draft";

const TEXT = [
  "2025 Rules",
  "1. Pets",
  "Two pets.",
  "1. dogs",
  "2. cats",
  "4 Late Fees. A fee of $50.00",
  "is added.",
].join("\n");

function split(number: string, given: Partial<SplitSection>): SplitSection {
  return {
    number,
    heading: "Pets",
    body: "Two pets.",
    line: 2,
    missing: [],
    article: null,
    numbers_in_text: [],
    titles_in_text: [],
    amends: null,
    ...given,
  };
}

const SPLIT: Split = {
  sections: [
    split("1", {
      body: "Two pets.\n1. dogs\n2. cats",
      numbers_in_text: [
        { number: "1", line: 4 },
        { number: "2", line: 5 },
      ],
    }),
    split("4", {
      heading: "Late Fees",
      body: "A fee of $50.00\nis added.",
      line: 6,
      missing: ["2", "3"],
    }),
  ],
  outside: [
    { line: 1, text: "2025 Rules", reason: "before", before_section: 0 },
  ],
  question: null,
};

function pieces(): Piece[] {
  return piecesOf(SPLIT, TEXT);
}

/** Every word of the pieces, with the numbers and headings. */
function wordsOf(made: readonly Piece[]): string[] {
  return made
    .flatMap((one) =>
      one.is === "section" ? [one.number, one.heading, one.body] : [one.text],
    )
    .join(" ")
    .split(/[\s.]+/)
    .filter((word) => word !== "")
    .sort();
}

// protects=every word that was pasted stands in a piece, in the text's order;
// fails_when=text in no section is dropped or moved, or a section loses its missing numbers;
// no_claim=how the server splits is its own test.
test("the pieces of a split text stand in the text's order and drop nothing", () => {
  const made = pieces();
  expect(made.map((one) => one.is)).toEqual(["loose", "section", "section"]);
  expect(new Set(made.map((one) => one.id)).size).toBe(3);
  expect(wordsOf(made)).toEqual(
    TEXT.split(/[\s.]+/)
      .filter((word) => word !== "")
      .sort(),
  );
  const [, last] = sectionsOf(made);
  expect(last && stillMissing(last, sectionsOf(made))).toEqual(["2", "3"]);
});

// protects=joining and splitting keep what was pasted, with its number and heading;
// fails_when=a join drops the joined section's first line or its place, or a split drops a line;
// no_claim=nothing here is saved.
test("a section is joined with the one above and split off again", () => {
  const [, first, second] = pieces();
  const joined = joinWithAbove(pieces(), second?.id ?? 0);
  expect(joined).toHaveLength(2);
  expect(textOf(joined[1] as Piece)).toBe(
    "Two pets.\n1. dogs\n2. cats\n4 Late Fees.\nA fee of $50.00\nis added.",
  );
  expect(sectionsOf(joined)[0]?.inText).toEqual(["1", "2", "4"]);

  const again = beginSection(
    joined,
    first?.id ?? 0,
    3,
    beginningOf("4 Late Fees."),
  );
  expect(
    sectionsOf(again).map((one) => [one.number, one.heading, one.body]),
  ).toEqual([
    ["1", "Pets", "Two pets.\n1. dogs\n2. cats"],
    ["4", "Late Fees", "A fee of $50.00\nis added."],
  ]);
  expect(sectionsOf(again).map((one) => one.inText)).toEqual([["1", "2"], []]);

  // What stands between two sections in no section goes along, in its place.
  const between: Piece[] = [
    ...pieces().slice(1, 2),
    { is: "loose", id: 9, text: "ARTICLE IV" },
    ...pieces().slice(2),
  ];
  expect(textOf(joinWithAbove(between, second?.id ?? 0)[0] as Piece)).toBe(
    "Two pets.\n1. dogs\n2. cats\nARTICLE IV\n4 Late Fees.\nA fee of $50.00\nis added.",
  );
  // The first section has none above it.
  expect(joinWithAbove(pieces(), first?.id ?? 0)).toEqual(pieces());
});

// protects=text with no numbers can be made into sections by hand, and no line is lost;
// fails_when=the line it begins at is dropped where the person writes another heading, or the text above it goes;
// no_claim=none.
test("a section is made of text that stands in none", () => {
  const loose: Piece[] = [
    { is: "loose", id: 1, text: "ARTICLE I\nPets are allowed.\nTwo at most." },
  ];
  const made = beginSection(loose, 1, 1, { number: "1", heading: "Pets" });
  expect(made).toMatchObject([
    { is: "loose", text: "ARTICLE I" },
    {
      is: "section",
      number: "1",
      heading: "Pets",
      body: "Pets are allowed.\nTwo at most.",
    },
  ]);
  expect(
    beginSection(loose, 1, 0, { number: "1", heading: "Pets" }),
  ).toHaveLength(1);
});

// protects=the beginning of a section is read by the rule of the splitter;
// fails_when=a line with no number is given one, or a sentence is taken for a heading;
// no_claim=the person can write over both.
test("a line gives its number and its heading", () => {
  expect(beginningOf("4.2 Late Fees. The Association adds a fee")).toEqual({
    number: "4.2",
    heading: "Late Fees",
    rest: "The Association adds a fee",
  });
  expect(beginningOf("Section 7. Parking")).toMatchObject({
    number: "7",
    heading: "Parking",
  });
  expect(beginningOf("30 days after")).toMatchObject({ number: "" });
  expect(beginningOf("Two pets.")).toMatchObject({ number: "", heading: "" });
});

// protects=the end of a heading can be moved into the text, and no word of it goes;
// fails_when=the moved words are dropped or stand after the text;
// no_claim=none.
test("the end of a heading goes into the text", () => {
  const [, first] = pieces();
  const id = first?.id ?? 0;
  const long = pieces().map((one) =>
    one.id === id && one.is === "section"
      ? { ...one, heading: "Pets Two dogs" }
      : one,
  );
  expect(headingEnds("Pets Two dogs")).toEqual([
    { at: 4, text: "Pets" },
    { at: 8, text: "Pets Two" },
  ]);
  expect(sectionsOf(endHeadingAt(long, id, 4))[0]).toMatchObject({
    heading: "Pets",
    body: "Two dogs\nTwo pets.\n1. dogs\n2. cats",
  });
});

// protects=criterion 3: each thing that keeps a document from being saved is found;
// fails_when=an empty text or heading, a number twice, a sign it cannot hold or a limit passes;
// no_claim=the server holds the same limits by itself.
test("what is wrong with a section and with the whole is found", () => {
  const [one, two] = sectionsOf(pieces());
  if (one === undefined || two === undefined) {
    throw new Error("two sections are given");
  }
  const kinds = (given: Partial<typeof one>) =>
    problemsOf({ ...one, ...given }, [{ ...one, ...given }, two]).map(
      ({ kind }) => kind,
    );
  expect(kinds({})).toEqual([]);
  expect(kinds({ body: " \n" })).toEqual(["no_text"]);
  expect(kinds({ heading: "" })).toEqual(["no_heading"]);
  expect(kinds({ number: "4" })).toEqual(["twice"]);
  expect(kinds({ number: "4.2(a)" })).toEqual(["sign"]);
  expect(kinds({ number: "" })).toEqual(["sign"]);
  expect(
    problemsOf({ ...one, body: "é".repeat(MOST_CHARACTERS + 3) }, [one]),
  ).toEqual([
    {
      kind: "over",
      what: "text",
      length: MOST_CHARACTERS + 3,
      most: MOST_CHARACTERS,
    },
  ]);
  expect(lengthOf("a\u{1F600}")).toBe(2);
  expect(documentProblems([])).toEqual([{ kind: "no_sections" }]);
  expect(
    documentProblems(Array.from({ length: MOST_SECTIONS + 1 }, () => one)),
  ).toMatchObject([{ what: "sections", length: MOST_SECTIONS + 1 }]);
  expect(
    documentProblems(
      Array.from({ length: 30 }, () => ({ ...one, body: "é".repeat(9000) })),
    ),
  ).toMatchObject([{ what: "bytes", length: 540_000 }]);
});

// protects=criterion 4: no section of an amendment is settled but by a person's tick, whatever its text says, and a changed number takes the tick back;
// fails_when=a number that stands in the document or a text that names it settles a section, or a tick outlives its number;
// no_claim=what a text names is the server's to read.
test("an amendment's section is settled by a person's tick alone", () => {
  const [one] = sectionsOf(pieces());
  if (one === undefined) {
    throw new Error("a section is given");
  }
  const pets = {
    number: "1",
    heading: "Pets",
    body: "Two pets.",
    replaced_by: null,
  };
  const ticked = (tick: "replaces" | "addition") => ({ ...one, tick });
  const names = [{ number: "1", sentence: "Section 1 is replaced." }];
  const named = { replaces: pets, names };
  const silent = { replaces: pets, names: [] };
  const nowhere = { replaces: null, names: [] };
  expect([named, silent, nowhere].map(tickFor)).toEqual([
    "replaces",
    "replaces",
    "addition",
  ]);
  for (const amends of [named, silent, nowhere]) {
    expect(isTicked(one, amends)).toBe(false);
    // A tick of the one kind never settles the other.
    expect(isTicked(ticked("replaces"), amends)).toBe(amends !== nowhere);
    expect(isTicked(ticked("addition"), amends)).toBe(amends === nowhere);
  }

  const held = setTick(pieces(), one.id, "replaces");
  expect(sectionsOf(held)[0]?.tick).toBe("replaces");
  expect(sectionsOf(changeNumber(held, one.id, "7"))[0]).toMatchObject({
    number: "7",
    tick: null,
  });
});

// protects=a number and a heading that a person wrote go into the text when the section is joined with the one above, and a tick is of the text it was set on;
// fails_when=a join drops the words a person typed, of a pasted section or of one made by hand, or a tick outlives a join or a split;
// no_claim=nothing here is saved.
test("a join keeps what a person wrote and takes the upper section's tick back", () => {
  const [, first, second] = pieces();
  const upper = first?.id ?? 0;
  const lower = second?.id ?? 0;
  const retyped = changeHeading(pieces(), lower, "Late Fees and interest");
  const ticked = setTick(retyped, upper, "replaces");
  const joined = sectionsOf(joinWithAbove(ticked, lower))[0];
  expect(joined?.body).toBe(
    "Two pets.\n1. dogs\n2. cats\n4 Late Fees and interest\nA fee of $50.00\nis added.",
  );
  expect(joined?.inText).toEqual(["1", "2", "4"]);
  expect(joined?.tick).toBeNull();
  expect(
    sectionsOf(joinWithAbove(changeNumber(pieces(), lower, "7"), lower))[0]
      ?.body,
  ).toContain("\n7 Late Fees\n");

  // A section made by hand gives its heading back to the text.
  const split = beginSection(setTick(pieces(), upper, "replaces"), upper, 1, {
    number: "2",
    heading: "Dogs",
  });
  const [above, made] = sectionsOf(split);
  expect(above?.tick).toBeNull();
  expect(textOf(joinWithAbove(split, made?.id ?? 0)[1] as Piece)).toBe(
    "Two pets.\n2 Dogs\n1. dogs\n2. cats",
  );
});

const LONG =
  "The Association keeps the roofs and the outside walls of every home in good repair and pays for it out of the assessments that each of the owners owes";

// protects=a section whose first line is too long for a heading arrives with none, and its text is neither lost nor doubled: whether a person writes a heading, says that there is none, joins it or begins it by hand;
// fails_when=a join repeats the line, drops its number or its words, writes "No heading" into the text, or a section begun at such a line loses a word;
// no_claim=when the server gives no heading is its own test.
test("a section with no heading keeps its text once", () => {
  const text = `1 Pets.\nTwo pets.\nSection 2. ${LONG}\nand more.`;
  const made = piecesOf(
    {
      sections: [
        split("1", { heading: "Pets", body: "Two pets.", line: 1 }),
        split("2", { heading: "", body: `${LONG}\nand more.`, line: 3 }),
      ],
      outside: [],
      question: null,
    },
    text,
  );
  const id = sectionsOf(made)[1]?.id ?? 0;
  const [, bare] = sectionsOf(made);
  expect(bare && problemsOf(bare, sectionsOf(made))).toEqual([
    { kind: "no_heading" },
  ]);
  const joined = (pieces: Piece[]) =>
    textOf(joinWithAbove(pieces, id)[0] as Piece);
  const asPasted = `Two pets.\nSection 2.\n${LONG}\nand more.`;
  expect(joined(made)).toBe(asPasted);

  const none = sayNoHeading(made, id);
  const [, said] = sectionsOf(none);
  expect(said?.heading).toBe("No heading");
  expect(said?.body).toBe(`${LONG}\nand more.`);
  expect(said && problemsOf(said, sectionsOf(none))).toEqual([]);
  expect(headingEnds("No heading")).toEqual([]);
  expect(joined(none)).toBe(asPasted);
  expect(joined(changeNumber(none, id, "3"))).toBe(
    `Two pets.\n3\n${LONG}\nand more.`,
  );
  expect(joined(changeHeading(made, id, "Roofs"))).toBe(
    `Two pets.\n2 Roofs\n${LONG}\nand more.`,
  );

  // Begun by hand at such a line, with a heading or with none.
  const loose: Piece[] = [{ is: "loose", id: 1, text: `2. ${LONG}\nmore` }];
  const given = beginningOf(`2. ${LONG}`);
  expect(given).toEqual({ number: "2", heading: "", rest: LONG });
  for (const heading of ["", "Roofs"]) {
    expect(beginSection(loose, 1, 0, { number: "2", heading })).toMatchObject([
      { number: "2", heading, body: `${LONG}\nmore`, line: "2." },
    ]);
  }
  // Another number than the line's leaves the line whole.
  expect(
    beginSection(loose, 1, 0, { number: "7", heading: "Roofs" }),
  ).toMatchObject([{ number: "7", body: `2. ${LONG}\nmore` }]);
});

// protects=a line is read as the server reads it: the full stop of "U.S." ends no heading, and words up to a full stop that are too many are no heading;
// fails_when=a heading is cut at "U.S.", or one of more than 120 characters is given;
// no_claim=the person can write over both.
test("a heading is not cut at initials and is never too long", () => {
  expect(beginningOf("5 Flags of the U.S. and others. One each.")).toEqual({
    number: "5",
    heading: "Flags of the U.S. and others",
    rest: "One each.",
  });
  expect(beginningOf(`5 ${LONG}. More.`)).toEqual({
    number: "5",
    heading: "",
    rest: `${LONG}. More.`,
  });
});

const TITLED = [
  "1. Pets",
  "Use of the Pond",
  "Two pets.",
  "",
  "Boats and Ducks",
  "2. Trash",
  "Put it out.",
  "Of Lamps",
].join("\n");

function titled(): Piece[] {
  return piecesOf(
    {
      sections: [
        split("1", {
          body: "Use of the Pond\nTwo pets.\n\nBoats and Ducks",
          line: 1,
          titles_in_text: [2, 5],
        }),
        split("2", {
          heading: "Trash",
          body: "Put it out.\nOf Lamps",
          line: 6,
          titles_in_text: [8],
        }),
      ],
      outside: [],
      question: null,
    },
    TITLED,
    [1, 1, 1, 1, 2, 3, 3, 4],
  );
}
const asked = (pieces: readonly Piece[]) =>
  sectionsOf(pieces).map((one) =>
    titlesAsked(one).map((at) => one.body.split("\n")[at]),
  );

// protects=each line that looks like a title is asked about where it stands, and an answer is of that line in that section alone;
// fails_when=a line is asked about that is another, an answer reaches another line, or a line that comes to another section keeps its answer;
// no_claim=which lines look like a title is the server's to say.
test("a line that looks like a title waits for an answer and keeps it only where it stands", () => {
  const made = titled();
  const [one, two] = sectionsOf(made);
  const [first, second] = [one?.id ?? 0, two?.id ?? 0];
  expect(asked(made)).toEqual([
    ["Use of the Pond", "Boats and Ducks"],
    ["Of Lamps"],
  ]);
  const said = sayPart(made, first, 0);
  expect(asked(said)).toEqual([["Boats and Ducks"], ["Of Lamps"]]);
  expect(asked(sayAllParts(made))).toEqual([[], []]);
  // A split asks again of what moved, and not of what stayed.
  const moved = beginSection(sayAllParts(made), first, 2, {
    number: "1.1",
    heading: "More",
  });
  expect(asked(moved)).toEqual([[], ["Boats and Ducks"], []]);
  // So does a join.
  expect(asked(joinWithAbove(sayAllParts(made), second))).toEqual([
    ["Of Lamps"],
  ]);
});

// protects=a title above the next section goes to the text in no section, whole, and nothing else goes with it;
// fails_when=a word is lost, a line in the middle of a text can go, or a tick outlives it;
// no_claim=none.
test("a title that ends a section's text can stand above the next section", () => {
  const made = titled();
  const id = sectionsOf(made)[0]?.id ?? 0;
  const [one] = sectionsOf(made);
  expect(one && [0, 3].map((at) => endsTheText(one, at))).toEqual([
    false,
    true,
  ]);
  const out = takeOutTitle(setTick(made, id, "replaces"), id, 3);
  expect(out.map((piece) => [piece.is, textOf(piece)])).toEqual([
    ["section", "Use of the Pond\nTwo pets."],
    ["loose", "Boats and Ducks"],
    ["section", "Put it out.\nOf Lamps"],
  ]);
  expect(sectionsOf(out)[0]?.tick).toBeNull();
  expect(wordsOf(out)).toEqual(wordsOf(made));
  expect(new Set(out.map((piece) => piece.id)).size).toBe(3);
  expect(takeOutTitle(made, id, 0)).toEqual(made);
  // Joined again, it is in a section's text and is asked about.
  expect(asked(joinWithAbove(out, sectionsOf(out)[1]?.id ?? 0))).toEqual([
    ["Use of the Pond", "Boats and Ducks", "Of Lamps"],
  ]);
});

// protects=a title with no number becomes the heading of the section it begins and stands there alone, and gives itself back on a join, asked about;
// fails_when=the title stands in the heading and in the text, or is lost;
// no_claim=none.
test("a title can begin a section and is its heading", () => {
  const made = titled();
  const id = sectionsOf(made)[0]?.id ?? 0;
  const begun = beginSection(made, id, 3, {
    number: "1.1",
    heading: "Boats and Ducks",
  });
  expect(sectionsOf(begun)[1]).toMatchObject({
    number: "1.1",
    heading: "Boats and Ducks",
    body: "",
    page: 2,
  });
  const unnumbered = changeNumber(begun, sectionsOf(begun)[1]?.id ?? 0, "");
  const joined = joinWithAbove(unnumbered, sectionsOf(begun)[1]?.id ?? 0);
  expect(asked(joined)[0]).toEqual(["Use of the Pond", "Boats and Ducks"]);
});

// protects=each section says the page of the PDF it begins on, one that a person begins too, and none where that is not known;
// fails_when=a page is another line's, or a pasted text has one;
// no_claim=none.
test("a section knows the page it begins on", () => {
  const pagesOf = (pieces: readonly Piece[]) =>
    sectionsOf(pieces).map((one) => one.page);
  const made = titled();
  expect(pagesOf(made)).toEqual([1, 3]);
  const second = sectionsOf(made)[1]?.id ?? 0;
  const begun = beginSection(made, second, 1, { number: "3", heading: "L" });
  expect(pagesOf(begun)).toEqual([1, 3, 4]);
  // A line keeps its page through a join and a split.
  const first = sectionsOf(made)[0]?.id ?? 0;
  const back = beginSection(joinWithAbove(made, second), first, 4, {
    number: "2",
    heading: "Trash",
  });
  expect(pagesOf(back)).toEqual([1, 3]);
  expect(pagesOf(pieces())).toEqual([null, null]);
});
