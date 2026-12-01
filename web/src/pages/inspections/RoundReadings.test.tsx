// What the reading of the photographs gave a round's list
// (docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages" and "A
// reading and the rules that stand", criteria 15 and 21): the agent's
// reading in words under a home, what the round says above its list of a
// rule that was recorded or changed after its photographs were read, and
// where a photograph that holds a finding and a waiting proposal stands.
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { json, stubFetch } from "../../test/helpers";
import {
  drawRound,
  LIST_ROUTE,
  listed,
  photographs,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0042,
  ROW_0043,
  ROW_0044,
} from "../../test/inspectionRound";
import { notReadAgainstWords } from "./Round";
import type { RoundPhotograph, RoundReading } from "./reading";

const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs`;
const READ_BY = "Read by the Inspection agent:";
// A reason as the server stores one, and the digits a reading read.
const REASON = "The house number is behind a parked van.";
const DIGITS = "0417";

function table(): HTMLElement {
  return screen.getByRole("table", { name: "Round of Feb 12, 2025" });
}

function filter(): HTMLSelectElement {
  return screen.getByLabelText("Show") as HTMLSelectElement;
}

/** The row of a home, by its label. */
function rowOf(label: string): HTMLElement {
  const found = Array.from(table().querySelectorAll("tbody tr")).find(
    (row) => row.querySelector("a")?.textContent === label,
  );
  expect(found, label).toBeDefined();
  return found as HTMLElement;
}

/** The lines of the reading under a home: each block of it, in order. */
function readingOf(row: HTMLElement): (string | null)[] {
  return Array.from(
    row.querySelectorAll("td:first-child .inspection-row-reading > span"),
  ).map((line) => line.textContent);
}

/** The lines of what a row says its photograph has come to. */
function comeTo(row: HTMLElement): (string | null)[] {
  return Array.from(row.querySelectorAll("td:last-child p")).map(
    (line) => line.textContent,
  );
}

/** A row of the list with a reading, in the state a reading of that kind
 * leaves a photograph in. */
function read(
  reading: RoundReading,
  state: RoundPhotograph["state"],
): RoundPhotograph {
  return { ...ROW_0043, state, reading };
}

// protects=M4-7-2, "Reading and the pages": under a home the list shows the agent's reading in words, "Read by the Inspection agent:" and what the one table says of how it ended: "nothing found.", "something found.", or "handed to a person." for each of the ten ways a reading stops, with the stored reason under it and, where the number is why, "Number read:" and the digits; so that a person weighs a photograph without opening it (look rule 13);
// fails_when=a way a reading ended reads otherwise than the spec's sentence by a letter, a reading that stopped is shown as one that found nothing or the other way round, the reason is missing, stands before the sentence or is shown for a reading that holds none, the digits are shown for another way of stopping than a number that is not the home's, or are missing for that one, or the name a reading ended by is printed;
// no_claim=one stubbed row for each of the twelve ways; that the server stores a reason for the ten and none for the two, and digits only where it read some, is the server's tests'. The digits are sent with every row here, so that a page that showed them wherever they are sent would fail.
test.each([
  ["read_nothing", "nothing_found", "nothing found.", false, false],
  ["read_findings", "finding_proposed", "something found.", false, false],
  ["declined", "needs_person", "handed to a person.", true, false],
  ["no_number", "needs_person", "handed to a person.", true, false],
  ["wrong_number", "needs_person", "handed to a person.", true, true],
  ["invalid_answer", "needs_person", "handed to a person.", true, false],
  ["refused", "needs_person", "handed to a person.", true, false],
  ["truncated", "needs_person", "handed to a person.", true, false],
  ["unparsed", "needs_person", "handed to a person.", true, false],
  ["too_large", "needs_person", "handed to a person.", true, false],
  ["rejected_picture", "needs_person", "handed to a person.", true, false],
  ["blocked", "needs_person", "handed to a person.", true, false],
] as const)(
  "a reading that ended %s reads under its home as the table words it",
  async (disposition, state, words, stopped, number) => {
    const row = read(
      {
        disposition,
        reason: stopped ? REASON : null,
        number_seen: DIGITS,
      },
      state,
    );
    stubFetch({ [LIST_ROUTE]: () => json(200, photographs([row])) });
    drawRound(`${ROUND_PAGE}?state=all`);
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    expect(readingOf(rowOf("0043"))).toEqual([
      `${READ_BY} ${words}`,
      ...(stopped ? [REASON] : []),
      ...(number ? [`Number read: ${DIGITS}`] : []),
    ]);
    // The name a reading ended by is printed nowhere.
    expect(table().textContent).not.toContain(disposition);
    expect(table().textContent).not.toContain("_");
  },
);

// protects=inspection rule 22 of the spec, "what the agent read is the agent's record", and M4-7-2 criterion 15, "a reading that found nothing is nowhere shown as a person's look": a row whose photograph the agent read clean says that the agent read it and found nothing, and says nothing of a person; a row with no reading shows none; the reading stands in the home's cell, under the street, as a block of its own; and everything of a reading is shown as text;
// fails_when=a reading that found nothing is worded as a look or as a person's, a row with no reading shows a reading's words, the reading stands in the other cell, before the street or outside its own element, or a reason that holds markup makes an element or runs;
// no_claim=three stubbed rows. That the server never counts a reading as a look is the server's tests'.
test("a reading is the agent's and never a person's look, stands under the street, and is shown as text", async () => {
  const markup = '<b>Dark</b> picture.<script>window.owned = "row"</script>';
  const clean: RoundPhotograph = {
    ...ROW_0042,
    state: "nothing_found",
    findings: [],
    reading: { disposition: "read_nothing", reason: null, number_seen: null },
    looked_at: false,
  };
  const stopped: RoundPhotograph = {
    ...ROW_0044,
    findings: [],
    reading: { disposition: "declined", reason: markup, number_seen: null },
  };
  stubFetch({
    [LIST_ROUTE]: () => json(200, photographs([clean, ROW_0043, stopped])),
  });
  drawRound(`${ROUND_PAGE}?state=all`);
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });

  // Read clean: the agent's words, the state "Nothing found", and no
  // word of a look.
  const first = rowOf("0042");
  expect(readingOf(first)).toEqual([`${READ_BY} nothing found.`]);
  expect(comeTo(first)).toEqual(["Nothing found"]);
  expect(first.querySelector(".pill")?.className).toBe("pill green");
  expect(table().textContent).not.toMatch(/[Ll]ooked at/);
  expect(table().textContent).not.toMatch(/by a person/);

  // In the home's cell: the label, the street, and then the reading.
  expect(
    Array.from(first.querySelector("td")?.children ?? []).map((part) => [
      part.tagName,
      part.className,
    ]),
  ).toEqual([
    ["A", "row-link nowrap"],
    ["SPAN", "inspection-street"],
    ["SPAN", "inspection-row-reading"],
  ]);

  // Not read: no reading's words at all.
  expect(rowOf("0043").querySelector(".inspection-row-reading")).toBeNull();
  expect(readingOf(rowOf("0043"))).toEqual([]);
  expect(comeTo(rowOf("0043"))).toEqual(["Not read"]);

  // A reason is text: what it holds makes no element and runs nothing.
  const third = rowOf("0044");
  expect(readingOf(third)).toEqual([`${READ_BY} handed to a person.`, markup]);
  expect(third.querySelector("b, script")).toBeNull();
  expect((window as unknown as { owned?: string }).owned).toBeUndefined();
});

// protects=M4-7-2 criterion 21 and "A reading and the rules that stand": a round whose photographs were read before a rule line was recorded again, or before a kind gained its first line, says so above its list, for each such kind, with the count: "N photographs of this round were read before the rule for" the kind's name "was recorded or changed. They were not read against it.", and for one photograph in the singular; a kind every reading still stands against is not named; and the sentences are the round's own, whatever the filter shows;
// fails_when=a sentence is missing for a kind whose count is above none, is drawn for a kind whose count is none, names another kind or another count, reads in the plural for one photograph or in the singular for several, is worded otherwise by a letter, stands under the list or below the row of the filter, or leaves when the filter is changed;
// no_claim=the list's reading is stubbed with the counts; that the server counts the readings that found nothing or proposed and were not held against a kind's line and words as they stand is the server's tests', by `reading_stands`.
test("above its list the round says how many photographs were read before a kind's rule was recorded or changed, for one and for several", async () => {
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) =>
      json(
        200,
        photographs(
          [ROW_0042, ROW_0043, ROW_0044].filter(
            (row) =>
              new URL(request.url).searchParams.get("state") === null ||
              row.state !== "finding_recorded",
          ),
          {
            not_read_against: [
              { kind: "lawn", photographs: 12 },
              { kind: "trash_containers", photographs: 0 },
              { kind: "vehicles", photographs: 1 },
            ],
          },
        ),
      ),
  });
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  const several =
    "12 photographs of this round were read before the rule for Lawn was recorded or changed. They were not read against it.";
  const one =
    "1 photograph of this round was read before the rule for Vehicles was recorded or changed. It was not read against it.";
  const sentences = () =>
    Array.from(document.querySelectorAll(".inspection-round-caution"));
  expect(sentences().map((line) => [line.tagName, line.textContent])).toEqual([
    ["P", several],
    ["P", one],
  ]);
  // Under the heading and above the row of the filter, which stands above
  // the list.
  const heading = screen.getByRole("heading", { level: 2 });
  expect(heading.nextElementSibling).toBe(sentences()[0]);
  expect(sentences()[1]?.nextElementSibling?.className).toBe(
    "inspection-tools",
  );
  expect(filter().closest(".inspection-tools")).toBe(
    sentences()[1]?.nextElementSibling,
  );
  // The kind every reading stands against is not named.
  expect(document.body.textContent).not.toContain(
    "the rule for Trash containers",
  );

  // Under another choice of the filter the sentences stay: they are the
  // round's, and not the list's.
  await userEvent.selectOptions(filter(), "All");
  await waitFor(() =>
    expect(table().querySelectorAll("tbody tr")).toHaveLength(3),
  );
  expect(sentences().map((line) => line.textContent)).toEqual([several, one]);
  expect(fetched.seen()).toEqual([
    `${LIST}?state=unfinished&limit=50`,
    `${LIST}?limit=50`,
  ]);

  // The words, for one, for several and for a count that ends in one.
  expect(notReadAgainstWords({ kind: "vehicles", photographs: 1 })).toBe(one);
  expect(notReadAgainstWords({ kind: "lawn", photographs: 12 })).toBe(several);
  expect(
    notReadAgainstWords({ kind: "trash_containers", photographs: 21 }),
  ).toBe(
    "21 photographs of this round were read before the rule for Trash containers was recorded or changed. They were not read against it.",
  );
  expect(notReadAgainstWords({ kind: "lawn", photographs: 2 })).toBe(
    "2 photographs of this round were read before the rule for Lawn was recorded or changed. They were not read against it.",
  );
});

// protects=the same view where every reading stands: a round says nothing above its list, so that the sentence is read when it is there;
// fails_when=a round whose reading counts none for every kind, or names no kind at all, draws a sentence;
// no_claim=two stubbed readings.
test.each([
  ["no kind is named", []],
  [
    "every kind counts none",
    [
      { kind: "lawn", photographs: 0 },
      { kind: "trash_containers", photographs: 0 },
      { kind: "vehicles", photographs: 0 },
    ],
  ],
] as const)(
  "where %s the round says nothing above its list",
  async (_what, counted) => {
    stubFetch({
      [LIST_ROUTE]: () =>
        json(200, photographs([ROW_0043], { not_read_against: [...counted] })),
    });
    drawRound();
    await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
    expect(document.querySelector(".inspection-round-caution")).toBeNull();
    expect(
      screen.getByRole("heading", { level: 2 }).nextElementSibling?.className,
    ).toBe("inspection-tools");
  },
);

// protects=M4-7-2 criterion 21, its first sentence, as far as a page reaches: a photograph that holds a finding of one kind and a waiting proposal of another is in the state the server gives it, "Finding proposed", and stands in the list the round opens on, "Not finished", with its finding under the words of its state; it stands under "Finding proposed" as well, and not under "Finding recorded";
// fails_when=the list the round opens on is asked without `state=unfinished`, a row that holds a finding shows no state or the state of a finding that was recorded, the state is no pill of the colour that says a person must act, the finding is not shown under it, or the row is listed under "Finding recorded";
// no_claim=the list is stubbed and answers by the state it is asked with, as `listed` of the tests' fixtures does; that the server asks a waiting proposal before a recorded finding, and lists the three states that are not finished under `unfinished`, is the server's tests'.
test("a photograph with a finding of one kind and a proposal of another is Finding proposed and stands under Not finished", async () => {
  const both: RoundPhotograph = {
    ...ROW_0042,
    state: "finding_proposed",
    reading: {
      disposition: "read_findings",
      reason: null,
      number_seen: null,
    },
  };
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) => listed(request, [both, ROW_0043]),
  });
  drawRound();
  await screen.findByRole("table", { name: "Round of Feb 12, 2025" });
  expect(filter().selectedOptions[0]?.text).toBe("Not finished");
  expect(fetched.seen()).toEqual([`${LIST}?state=unfinished&limit=50`]);

  const row = rowOf("0042");
  expect(comeTo(row)).toEqual([
    "Finding proposed",
    "Lawn",
    "The front lawn has not been mowed and weeds stand above the door's sill.",
  ]);
  expect(
    Array.from(row.querySelectorAll(".pill")).map((pill) => [
      pill.className,
      pill.textContent,
    ]),
  ).toEqual([["pill amber", "Finding proposed"]]);
  expect(readingOf(row)).toEqual([`${READ_BY} something found.`]);

  // Under its own state too, and not among the photographs whose finding
  // was recorded and that are finished.
  await userEvent.selectOptions(filter(), "Finding proposed");
  await waitFor(() =>
    expect(
      Array.from(table().querySelectorAll("tbody tr a")).map(
        (link) => link.textContent,
      ),
    ).toEqual(["0042"]),
  );
  await userEvent.selectOptions(filter(), "Finding recorded");
  const none = await screen.findByText("No photograph to show.");
  expect(none.className).toBe("status");
  expect(fetched.seen().slice(-2)).toEqual([
    `${LIST}?state=finding_proposed&limit=50`,
    `${LIST}?state=finding_recorded&limit=50`,
  ]);
});
