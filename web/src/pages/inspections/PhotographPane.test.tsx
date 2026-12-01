// A photograph open beside the list of its round
// (docs/specs/m4-7-1-inspections.md, "A photograph", criteria 21 and 22):
// the picture, the home, the day walked and who added it, its findings,
// what the pane says of a photograph that was withdrawn or is another
// round's, of an association with no rule in force, and when it offers
// the button that records a finding. What the agent's reading, a proposed
// finding and a person's look add to the pane
// (docs/specs/m4-7-2-photograph-reading.md) is held in
// `PhotographReading.test.tsx`.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { json, stubFetch } from "../../test/helpers";
import {
  drawRound,
  finding,
  HOME_0042,
  LAWN_SEEN,
  LIST_ROUTE,
  listed,
  PHOTOGRAPH_0042,
  PHOTOGRAPH_0043,
  photograph,
  photographRoute,
  ROUND_ID,
  ROUND_PAGE,
  ROW_0042,
  ROW_0043,
  ROW_0044,
  TRAILER_SEEN,
  VIOLATION_LAWN,
  VIOLATION_VEHICLES,
} from "../../test/inspectionRound";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  MANAGER,
  PAGE,
  READ_ONLY,
} from "../../test/inspections";

const ROWS = [ROW_0042, ROW_0043, ROW_0044];
const LIST = `GET /api/inspection-rounds/${ROUND_ID}/photographs`;
const GONE = "This photograph was withdrawn or is not in this round.";
const NO_RULE =
  "No rule is recorded for this association. A finding needs one.";

/** The photograph of home 0042: a finding of the lawn that stands, and
 * one of vehicles that was taken back. */
function withFindings() {
  return photograph({
    id: PHOTOGRAPH_0042,
    unit: HOME_0042,
    state: "finding_recorded",
    may_withdraw: false,
    findings: [
      finding(),
      finding({
        id: "01960000-0000-7000-8000-000000000345",
        kind: "vehicles",
        observation: TRAILER_SEEN,
        violation_id: VIOLATION_VEHICLES,
        taken_back: true,
        recorded_by: "manager@alder.example.com",
      }),
    ],
  });
}

/** The pane: what stands beside the list while a photograph is open. */
function pane(): HTMLElement {
  return document.querySelector(".inspection-pane") as HTMLElement;
}

/** The words of the page's buttons, in the page's order. */
function buttons(): (string | null)[] {
  return screen.queryAllByRole("button").map((button) => button.textContent);
}

// protects=a person reads a photograph as the spec has it, whatever their role: the picture, with the alternative text that names the home and the day, its stored width and height and the photograph's own address on this server as its source; under it the home, the day walked and who added it and when, the time in the reader's zone; then Findings, each with its kind, what was seen, who recorded it and a link to its violation, and "Withdrawn" beside the kind of one that was taken back and of no other;
// fails_when=the picture is missing, is drawn twice, has another source, no size or another alternative text, the home, the day walked or who added it is missing or stands above the picture, the day is printed as stored or the time is cut, a finding lacks its kind, what was seen, who recorded it or its link, the link leads to another violation, "Withdrawn" is missing beside the finding that was taken back or stands beside the one that was not, or the pane asks more than its one reading;
// no_claim=the photograph is stubbed; the picture's bytes are not asked for in jsdom, and that the server answers that address with a picture is the server's tests'. The words "Walked on", "Added by", "Recorded by" and the link's word "Violation" are this part's: the spec says what stands there and not how it is worded. The tests run in the zone of Los Angeles.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "%s reads the picture, the home, the day, who added it, and the findings with their violations",
  async (_who, user, mayAct) => {
    const fetched = stubFetch({
      [LIST_ROUTE]: (request) => listed(request, ROWS),
      [photographRoute(PHOTOGRAPH_0042)]: () => json(200, withFindings()),
    });
    drawRound(`${ROUND_PAGE}?state=all&photograph=${PHOTOGRAPH_0042}`, {
      user,
      mayAct,
    });
    const picture = await screen.findByRole("img");

    // The one picture of the page, as `Picture` draws it.
    expect(document.querySelectorAll("img")).toHaveLength(1);
    expect(picture.getAttribute("alt")).toBe(
      "Photograph of 0042, 961 Ashlee Grove, taken on Feb 12, 2025",
    );
    expect(picture.getAttribute("src")).toBe(
      `/api/inspection-photographs/${PHOTOGRAPH_0042}/image`,
    );
    expect([
      picture.getAttribute("width"),
      picture.getAttribute("height"),
    ]).toEqual(["800", "600"]);

    // After "Close": the picture, the home, the day walked, who added it
    // and when, that a finding of it was taken back, and then the
    // findings, under the words of the photograph's state.
    const shown = picture.parentElement as HTMLElement;
    expect(shown.parentElement).toBe(pane());
    expect(
      Array.from(shown.children)
        .slice(0, 7)
        .map((part) => [part.tagName, part.textContent]),
    ).toEqual([
      ["IMG", ""],
      ["H3", "0042, 961 Ashlee Grove"],
      ["P", "Walked on Feb 12, 2025"],
      ["P", "Added by Dana Whitcombe on Dec 1, 2026, 9:05 AM PST"],
      ["P", "A finding was recorded here and taken back."],
      ["H3", "Findings"],
      ["P", "Finding recorded"],
    ]);
    const state = shown.querySelector(".inspection-photograph-state > .pill");
    expect([state?.className, state?.textContent]).toEqual([
      "pill blue",
      "Finding recorded",
    ]);
    const added = shown.querySelector("time");
    expect([
      added?.getAttribute("datetime"),
      added?.getAttribute("title"),
    ]).toEqual(["2026-12-01T17:05:09.000000Z", "2026-12-01 17:05:09 UTC"]);

    // The findings, each as its four lines.
    const findings = Array.from(shown.querySelectorAll("ul > li"));
    expect(
      findings.map((one) =>
        Array.from(one.querySelectorAll("p")).map((line) => line.textContent),
      ),
    ).toEqual([
      ["Lawn", LAWN_SEEN, "Recorded by Dana Whitcombe", "Violation"],
      [
        "Vehicles Withdrawn",
        TRAILER_SEEN,
        "Recorded by manager@alder.example.com",
        "Violation",
      ],
    ]);
    expect(
      findings.map((one) =>
        within(one as HTMLElement)
          .getAllByRole("link")
          .map((link) => [link.textContent, link.getAttribute("href")]),
      ),
    ).toEqual([
      [["Violation", `${PAGE}/violations/${VIOLATION_LAWN}`]],
      [["Violation", `${PAGE}/violations/${VIOLATION_VEHICLES}`]],
    ]);
    // "Withdrawn" is the word of the one table, as a quiet pill, beside
    // the kind of the finding that was taken back and nowhere else.
    expect(findings[0]?.querySelector(".pill")).toBeNull();
    const mark = findings[1]?.querySelector(".pill");
    expect([mark?.className, mark?.textContent]).toEqual([
      "pill grey",
      "Withdrawn",
    ]);

    // The lawn holds a finding that stands, so it is not offered again;
    // the two other kinds are, to a person who may act. The photograph
    // may not be withdrawn: it holds a finding.
    expect(buttons()).toEqual(
      mayAct ? ["Add a photograph", "Record a finding"] : [],
    );
    // The list once and the photograph once, whichever was asked first.
    expect(fetched.seen().sort()).toEqual([
      `GET /api/inspection-photographs/${PHOTOGRAPH_0042}`,
      `${LIST}?limit=50`,
    ]);
  },
);

// protects=a photograph with no finding at all says what it has come to under Findings, in the words of its state, so that the part is never an empty heading; and it says nothing of a rule or a violation that is not there;
// fails_when=the pane of a photograph with no finding shows an empty list, no word, another word than the state's, a word that is no pill of the state's colour, or a link to a violation;
// no_claim=the photograph is stubbed with no finding, no reading and no look. That such a photograph is in the state "Not read" is the server's one rule; the pane asks the one table for the words and works no state out.
test("a photograph with no finding says so under Findings", async () => {
  stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
    [photographRoute(PHOTOGRAPH_0043)]: () => json(200, photograph()),
  });
  drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
  await screen.findByRole("img");
  const heading = within(pane()).getByRole("heading", { name: "Findings" });
  const none = heading.nextElementSibling;
  expect([none?.tagName, none?.className, none?.textContent]).toEqual([
    "P",
    "inspection-photograph-state",
    "Not read",
  ]);
  expect(
    Array.from(none?.children ?? []).map((part) => [
      part.tagName,
      part.className,
      part.textContent,
    ]),
  ).toEqual([["SPAN", "pill grey", "Not read"]]);
  expect(pane().querySelector("ul")).toBeNull();
  expect(within(pane()).queryByRole("link", { name: "Violation" })).toBeNull();
});

// protects=the spec's sentence for a photograph that is not there: an address that names a photograph that was withdrawn, one the company does not hold, an id that is none, or a photograph of another round shows "This photograph was withdrawn or is not in this round." in the pane's place, and nothing of the photograph: no picture, no home and no button; the list beside it stands as it was, and Close still leads back;
// fails_when=a 404 or a 422 is shown as a failure to load, the photograph of another round is drawn under this round, the sentence is worded otherwise or stands outside the pane, a picture or a button of the pane is drawn, or the list is not;
// no_claim=the photograph is stubbed; that the server answers 404 for a withdrawn photograph, at its reading and at its image, is the server's tests'.
test.each([
  ["a photograph that was withdrawn", () => json(404, { detail: "Not found" })],
  ["an id that is none", () => json(422, { detail: [] })],
  [
    "a photograph of another round",
    () =>
      json(
        200,
        photograph({
          round: {
            id: "01960000-0000-7000-8000-0000000000f2",
            association_id: ASSOCIATION_ID,
            walked_on: "2025-03-12",
          },
        }),
      ),
  ],
])("%s shows the sentence in the pane's place", async (_what, answer) => {
  stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
    [photographRoute(PHOTOGRAPH_0043)]: answer,
  });
  drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
  const sentence = await screen.findByText(GONE);
  expect([sentence.tagName, sentence.className]).toEqual(["P", "status"]);
  expect(sentence.parentElement).toBe(pane());
  // "Close", the sentence, and nothing else.
  expect(Array.from(pane().children).map((part) => part.textContent)).toEqual([
    "Close",
    GONE,
  ]);
  expect(document.querySelector("img")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(buttons()).toEqual(["Add a photograph"]);
  expect(
    screen.getByRole("table", { name: "Round of Feb 12, 2025" }),
  ).toBeTruthy();
});

// protects=a withdrawn photograph is shown to nobody: nothing of a photograph is kept once its pane is closed, so a photograph that was withdrawn since it was last open is not drawn again from what the page held, not even until its reading answers;
// fails_when=opening a photograph a second time draws its picture or its home before the reading has answered, or does not ask the reading again;
// no_claim=the photograph is stubbed to be there at the first opening and gone at the second, and the second answer comes only when the test lets it, so that what the pane draws before it is seen. No test caught a pane that drew what the page still held while the second answer was on its way, as long as that answer came at once; the answer was made to wait for that.
test("a photograph is asked for again each time it is opened, and nothing of it is kept in between", async () => {
  let gone = false;
  let answer: (response: Response) => void = () => {};
  const later = new Promise<Response>((resolve) => {
    answer = resolve;
  });
  const fetched = stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
    [photographRoute(PHOTOGRAPH_0043)]: () =>
      gone ? later : json(200, photograph()),
  });
  drawRound();
  const table = await screen.findByRole("table", {
    name: "Round of Feb 12, 2025",
  });
  await userEvent.click(within(table).getByRole("link", { name: "0043" }));
  await screen.findByRole("img");
  await userEvent.click(within(pane()).getByRole("link", { name: "Close" }));
  expect(document.querySelector(".inspection-pane")).toBeNull();

  gone = true;
  await userEvent.click(within(table).getByRole("link", { name: "0043" }));
  // The reading is on its way. Not from what the page held: no picture
  // and no home, only that the photograph is being read.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(document.querySelector("img")).toBeNull();
  expect(screen.queryByText("0043, 14 Birch Hollow")).toBeNull();
  expect(Array.from(pane().children).map((part) => part.textContent)).toEqual([
    "Close",
    "Loading the photograph…",
  ]);
  answer(json(404, { detail: "Not found" }));
  await screen.findByText(GONE);
  expect(document.querySelector("img")).toBeNull();
  expect(screen.queryByText("0043, 14 Birch Hollow")).toBeNull();
  expect(
    fetched
      .seen()
      .filter((request) => request.includes("/api/inspection-photographs/")),
  ).toHaveLength(2);
});

// protects=the spec's sentence for an association with no rule: where no kind is in force the pane says that no rule is recorded and that a finding needs one, with a link to the rule lines, and offers no button that records a finding, to anyone; a finding needs a rule in force (the rule proposed as inspection rule 6);
// fails_when=with no rule in force "Record a finding" is offered, the sentence is missing or worded otherwise, the link is missing, has other words or leads elsewhere, or the sentence is drawn where a rule is in force;
// no_claim=the photograph's reading is stubbed with no rule line and with three; that it sends the lines in force and no other is the server's tests'.
test.each([
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
] as const)(
  "with no rule in force %s is told so, with a link to Rules, and no finding can be recorded",
  async (_who, user, mayAct) => {
    stubFetch({
      [LIST_ROUTE]: (request) => listed(request, ROWS),
      [photographRoute(PHOTOGRAPH_0043)]: () =>
        json(200, photograph({ rules: [] })),
    });
    drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`, { user, mayAct });
    await screen.findByRole("img");
    const sentence = within(pane()).getByText(
      (_text, element) =>
        element?.tagName === "P" && element.textContent === `${NO_RULE} Rules`,
    );
    expect(sentence.className).toBe("inspection-note");
    expect(
      within(sentence)
        .getAllByRole("link")
        .map((link) => [link.textContent, link.getAttribute("href")]),
    ).toEqual([["Rules", `${PAGE}/rules`]]);
    // A photograph with no finding may still be marked as looked at and
    // be withdrawn.
    expect(buttons()).toEqual(
      mayAct ? ["Add a photograph", "Mark as looked at", "Withdraw"] : [],
    );
  },
);

// protects=the button that records a finding is offered while a kind in force holds no finding on the photograph that was not taken back, and only then: a photograph holds one finding of a kind that stands, and a finding that was taken back does not count, so that a mistyped one is taken again on the same photograph;
// fails_when=the button is offered though every kind in force holds a finding that stands, is not offered though a kind holds none or holds only one that was taken back, or the sentence of no rule is drawn where rules are in force;
// no_claim=three stubbed photographs; which kinds the form then offers is `RecordFinding.test.tsx`'s, and that the server refuses a second finding of a kind is the server's tests'.
test.each([
  [
    "every kind in force holds a finding that stands",
    [
      finding({ kind: "lawn" }),
      finding({ id: "01960000-0000-7000-8000-000000000346", kind: "vehicles" }),
      finding({
        id: "01960000-0000-7000-8000-000000000347",
        kind: "trash_containers",
      }),
    ],
    false,
  ],
  [
    "one kind holds only a finding that was taken back",
    [
      finding({ kind: "lawn" }),
      finding({ id: "01960000-0000-7000-8000-000000000346", kind: "vehicles" }),
      finding({
        id: "01960000-0000-7000-8000-000000000347",
        kind: "trash_containers",
        taken_back: true,
      }),
    ],
    true,
  ],
  ["no kind holds a finding", [], true],
])(
  "whether Record a finding is offered where %s",
  async (_what, findings, offered) => {
    stubFetch({
      [LIST_ROUTE]: (request) => listed(request, ROWS),
      [photographRoute(PHOTOGRAPH_0043)]: () =>
        json(
          200,
          photograph({
            // A photograph that holds a finding that stands is in that
            // state, by the server's one rule; one that holds none here
            // was not read, and can be marked as looked at.
            state: findings.length > 0 ? "finding_recorded" : "not_read",
            findings,
            may_withdraw: false,
          }),
        ),
    });
    drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
    await screen.findByRole("img");
    expect(buttons()).toEqual([
      "Add a photograph",
      ...(findings.length > 0 ? [] : ["Mark as looked at"]),
      ...(offered ? ["Record a finding"] : []),
    ]);
    expect(screen.queryByText(new RegExp(NO_RULE))).toBeNull();
  },
);

// protects=a photograph whose reading failed says so and can be asked again, and is never shown as one that was withdrawn: a person who is told a photograph is gone stops looking for it;
// fails_when=a failure is shown as the sentence of a withdrawn photograph or as an empty pane, is no alert, has no way to ask again, or the list beside it is taken away with it;
// no_claim=the photograph is stubbed to fail once and then to answer. The words of the failure are this part's.
test("a photograph that could not be read says so and can be asked again", async () => {
  let fails = true;
  stubFetch({
    [LIST_ROUTE]: (request) => listed(request, ROWS),
    [photographRoute(PHOTOGRAPH_0043)]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, photograph()),
  });
  drawRound(`${ROUND_PAGE}?photograph=${PHOTOGRAPH_0043}`);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the photograph. Try again");
  expect(alert.parentElement).toBe(pane());
  expect(screen.queryByText(GONE)).toBeNull();
  expect(
    screen.getByRole("table", { name: "Round of Feb 12, 2025" }),
  ).toBeTruthy();

  fails = false;
  await userEvent.click(within(alert).getByRole("button"));
  expect((await screen.findByRole("img")).getAttribute("alt")).toBe(
    "Photograph of 0043, 14 Birch Hollow, taken on Feb 12, 2025",
  );
  expect(screen.queryByRole("alert")).toBeNull();
});
