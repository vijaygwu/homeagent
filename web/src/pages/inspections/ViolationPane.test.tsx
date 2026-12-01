// One violation, open beside the list (docs/specs/m4-7-1-inspections.md,
// "A violation", criteria 21 and 22): what the pane shows from its
// reading, what stands in the place of a violation that is not found, the
// two buttons of a violation that is not closed, and who is offered them.
// The two forms have their own tests, `MakeNotice.test.tsx` and
// `CloseViolation.test.tsx`.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  AMENDMENT_ID,
  ASSOCIATION_ID,
  DECLARATION_ID,
  frameProps,
  MANAGER,
  PAGE,
  READ_ONLY,
  ROUND_FEBRUARY,
  ROUND_MARCH,
  RULES_ID,
  VEHICLES_RULE,
} from "../../test/inspections";
import {
  CLOSING_CURED,
  CLOSING_WITHDRAWN,
  HOME_0119,
  later,
  NOTICE_ONE,
  NOTICE_TWO,
  PICTURE_APRIL,
  PICTURE_FEBRUARY,
  PICTURE_MARCH,
  ROUND_APRIL_ID,
  SIGHTING_FEBRUARY,
  SIGHTING_MARCH,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
} from "../../test/inspectionViolations";
import type { FrameProps } from "./reading";
import { ViolationPane } from "./ViolationPane";

/** The pane alone, as the list's view draws it for the violation of the
 * address, with a way to ask the list again that a test can look at. */
function drawPane(given: Partial<FrameProps> = {}, id: string = VIOLATION_ID) {
  const props = frameProps(given);
  const listAgain = vi.fn(async () => {});
  const drawn = renderAt(
    violationPage(id),
    <ViolationPane {...props} violationId={id} listAgain={listAgain} />,
  );
  return { ...drawn, props, listAgain };
}

/** A violation seen twice, with two notices. */
function noticedTwice() {
  return violation({
    status: "noticed",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE, NOTICE_TWO],
    later_photographs: [later(PICTURE_APRIL)],
  });
}

/** The children of an element, each as its class and its text. */
function partsOf(element: Element | null): [string, string | null][] {
  return Array.from(element?.children ?? []).map((child) => [
    child.className,
    child.textContent,
  ]);
}

/** The links of an element, each as its words and its address. */
function linksOf(element: HTMLElement): [string | null, string | null][] {
  return within(element)
    .queryAllByRole("link")
    .map((link) => [link.textContent, link.getAttribute("href")]);
}

// protects=M4-7-1, "A violation": a person reads one violation whole beside the list: the kind and the home as its heading, its state as a pill of the one table, the rule as a letter would read it now, with its document as a link, its section and its text, the sightings in the reading's order, each with the day of its round in words, what was seen, who recorded it and a link to its photograph in its round, the picture of the latest sighting under them, and the notices, each one line with its number, its two days in words and the link to its letter;
// fails_when=the heading lacks the kind's name, the label or the street, the state is plain words or a pill of another colour, the rule's source, section or text is missing, a sighting's day is the day it was recorded and not its round's, a day is printed as stored, the sightings or the notices stand in another order than the reading's, the link of a sighting leads elsewhere than to its photograph in its round, the picture is of another sighting than the latest, a second picture is drawn, a notice's line is worded otherwise, "Open letter" leads to another notice's letter, a heading of a part is missing or one more is drawn, or the pane asks another reading than the violation's;
// no_claim=the reading is stubbed; the words are held to texts written out here. jsdom lays nothing out and decodes no picture.
test("a violation shows its kind and home, its state, its rule, its sightings with the latest picture, and its notices", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, noticedTwice()),
  });
  const { container } = drawPane({ user: ACCOUNTANT, mayAct: false });
  const heading = await screen.findByRole("heading", { level: 2 });
  expect(heading.textContent).toBe("Lawn, 0042, 961 Ashlee Grove");
  const pane = container.querySelector(".inspection-violation") as HTMLElement;
  expect(pane.firstElementChild).toBe(heading);

  // The state: an element that holds the state and nothing else.
  const state = pane.querySelector(".inspection-violation-state");
  expect(partsOf(state)).toEqual([["pill blue", "Notice made"]]);
  expect(state?.textContent).toBe("Notice made");

  // The rule, as the one component of the page draws a rule.
  const rule = pane.querySelector(".inspection-rule-text") as HTMLElement;
  expect(partsOf(rule)).toEqual([
    [
      "inspection-rule-source",
      "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot",
    ],
    [
      "inspection-rule-body",
      "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    ],
  ]);
  expect(linksOf(rule)).toEqual([
    [
      "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association",
      `/associations/${ASSOCIATION_ID}/documents/${DECLARATION_ID}`,
    ],
  ]);

  // The parts of the pane, by their headings.
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((part) => part.textContent),
  ).toEqual(["Sightings", "Notices"]);

  // The sightings, in the reading's order.
  const sightings = Array.from(
    pane.querySelectorAll(".inspection-sightings > li"),
  );
  expect(sightings.map((sighting) => partsOf(sighting))).toEqual([
    [
      ["inspection-sighting-day", "Feb 12, 2025"],
      [
        "inspection-sighting-observation",
        "The front lawn has not been mowed and weeds stand above the door's sill.",
      ],
      ["inspection-sighting-by", "Recorded by Dana Whitcombe"],
      ["", "Photograph"],
    ],
    [
      ["inspection-sighting-day", "Mar 12, 2025"],
      [
        "inspection-sighting-observation",
        "Grass and weeds still stand above the door's sill.",
      ],
      ["inspection-sighting-by", "Recorded by manager@alder.example.com"],
      ["", "Photograph"],
    ],
  ]);
  expect(sightings.map((sighting) => linksOf(sighting as HTMLElement))).toEqual(
    [
      [
        [
          "Photograph",
          `${PAGE}/rounds/${ROUND_FEBRUARY.id}?photograph=${PICTURE_FEBRUARY.id}`,
        ],
      ],
      [
        [
          "Photograph",
          `${PAGE}/rounds/${ROUND_MARCH.id}?photograph=${PICTURE_MARCH.id}`,
        ],
      ],
    ],
  );

  // One picture: the latest sighting's, under the sightings.
  const pictures = container.querySelectorAll("img");
  expect(pictures).toHaveLength(1);
  const picture = pictures[0] as HTMLImageElement;
  expect(picture.className).toBe("inspection-picture");
  expect(picture.getAttribute("src")).toBe(
    `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
  );
  expect(picture.getAttribute("alt")).toBe(
    "Photograph of 0042, 961 Ashlee Grove, taken on Mar 12, 2025",
  );
  expect(pane.querySelector(".inspection-sightings")?.nextElementSibling).toBe(
    picture.parentElement,
  );

  // The notices, in the reading's order, each one line and its link.
  const notices = Array.from(pane.querySelectorAll(".inspection-notices > li"));
  expect(notices.map((notice) => notice.textContent)).toEqual([
    "Notice 1, dated Feb 14, 2025, to put right by Feb 28, 2025 Open letter",
    "Notice 2, dated Mar 14, 2025, to put right by Mar 28, 2025 Open letter",
  ]);
  expect(notices.map((notice) => linksOf(notice as HTMLElement))).toEqual([
    [["Open letter", `${PAGE}/violations/${VIOLATION_ID}/notices/1`]],
    [["Open letter", `${PAGE}/violations/${VIOLATION_ID}/notices/2`]],
  ]);

  // No closing, and the one reading.
  expect(pane.querySelector(".inspection-closing")).toBeNull();
  expect(fetched.seen()).toEqual([violationRoute()]);
});

// protects=a violation that waits for a notice says so on the amber of a thing a person must act on and draws no heading of notices it does not have; a rule whose section an amendment replaced is shown with "Replaced by" and the amendment's title, as a link to the amendment, so that a person reads whose words the letter would quote; and a violation whose kind has no rule line at all is still shown, without a rule;
// fails_when=a violation with no notice is drawn with a heading "Notices" or an empty list, its state is another colour's, the kind's name is not the one table's, "Replaced by" is missing where the reading names an amendment or is drawn where it names none, its link leads to the cited document and not to the amendment, or a reading with no rule draws nothing at all;
// no_claim=the readings are stubbed; that the heading and the text are the amendment's is the server's rule of a rule's text, held by its tests.
test("a violation with no notice has no part of notices, and a replaced section says which amendment replaced it", async () => {
  let answer = violation({ kind: "vehicles", rule: VEHICLES_RULE });
  stubFetch({ [violationRoute()]: () => json(200, answer) });
  const first = drawPane({ user: READ_ONLY, mayAct: false });
  const heading = await screen.findByRole("heading", { level: 2 });
  expect(heading.textContent).toBe("Vehicles, 0042, 961 Ashlee Grove");
  const pane = first.container.querySelector(
    ".inspection-violation",
  ) as HTMLElement;
  expect(partsOf(pane.querySelector(".inspection-violation-state"))).toEqual([
    ["pill amber", "Needs a notice"],
  ]);
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((part) => part.textContent),
  ).toEqual(["Sightings"]);
  expect(pane.querySelector(".inspection-notices")).toBeNull();

  const rule = pane.querySelector(".inspection-rule-text") as HTMLElement;
  expect(partsOf(rule)).toEqual([
    [
      "inspection-rule-source",
      "Rules and Regulations of Taylor Homeowners Association, section 4.1, Parking",
    ],
    [
      "inspection-rule-replaced",
      "Replaced by First Amendment to the Rules and Regulations of Taylor Homeowners Association",
    ],
    [
      "inspection-rule-body",
      "Each home uses its own garage, driveway or assigned space before any guest space. No vehicle may be parked on grass or across a walkway, and inoperable vehicles, trailers and boats are not to be stored in the community.",
    ],
  ]);
  expect(linksOf(rule)).toEqual([
    [
      "Rules and Regulations of Taylor Homeowners Association",
      `/associations/${ASSOCIATION_ID}/documents/${RULES_ID}`,
    ],
    [
      "First Amendment to the Rules and Regulations of Taylor Homeowners Association",
      `/associations/${ASSOCIATION_ID}/documents/${AMENDMENT_ID}`,
    ],
  ]);
  first.unmount();
  const { queryClient } = await import("../../api/client");
  queryClient.clear();

  // No rule line of the kind at all: the violation, without a rule.
  answer = violation({ kind: "trash_containers", rule: null, unit: HOME_0119 });
  const second = drawPane({ user: READ_ONLY, mayAct: false });
  const other = await screen.findByRole("heading", { level: 2 });
  expect(other.textContent).toBe("Trash containers, 0119, 3 Linden Close");
  expect(second.container.querySelector(".inspection-rule-text")).toBeNull();
  expect(second.container.querySelectorAll("img")).toHaveLength(1);
});

// protects=a closed violation shows how it ended: the reason in the words of the one table, the note as it was typed, who closed it and when, in the reader's own zone, and for a closing as put right the way to the photograph that shows it; its state is the closing's; and it offers no button, also to a person who may act, since a closed violation takes no notice and no second closing;
// fails_when=the reason is printed as stored, the note is missing or is drawn for a closing that has none, who closed it or when is missing, the time is cut from the stored text and not written by the page's one way to write a time, the link of a cure leads elsewhere than to its photograph in its round or is drawn for a withdrawn closing, the state is not the closing's, or a manager is offered "Make a notice" or "Close" on a closed violation;
// no_claim=the readings are stubbed with one closing of each reason; the tests run in the zone of Los Angeles, which `web/vite.config.ts` names.
test("a closed violation shows its closing, by its reason, and offers no button", async () => {
  let answer = violation({
    status: "cured",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE],
    closing: CLOSING_CURED,
  });
  stubFetch({ [violationRoute()]: () => json(200, answer) });
  const first = drawPane({ user: MANAGER, mayAct: true });
  await screen.findByRole("heading", { level: 2 });
  const pane = first.container.querySelector(
    ".inspection-violation",
  ) as HTMLElement;
  expect(partsOf(pane.querySelector(".inspection-violation-state"))).toEqual([
    ["pill green", "Put right"],
  ]);
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((part) => part.textContent),
  ).toEqual(["Sightings", "Notices", "Closing"]);
  const closing = pane.querySelector(".inspection-closing") as HTMLElement;
  expect(partsOf(closing)).toEqual([
    ["inspection-closing-reason", "Put right"],
    [
      "inspection-closing-by",
      "Closed by Dana Whitcombe on Dec 3, 2026, 10:30 AM PST",
    ],
    ["inspection-closing-photograph", "Photograph that shows it"],
  ]);
  const when = closing.querySelector("time") as HTMLTimeElement;
  expect(when.getAttribute("datetime")).toBe("2026-12-03T18:30:00.000000Z");
  expect(linksOf(closing)).toEqual([
    [
      "Photograph that shows it",
      `${PAGE}/rounds/${ROUND_APRIL_ID}?photograph=${PICTURE_APRIL.id}`,
    ],
  ]);
  // The picture is still the latest sighting's, and no button is offered.
  expect(first.container.querySelectorAll("img")).toHaveLength(1);
  expect(screen.queryAllByRole("button")).toEqual([]);
  expect(
    first.container.querySelector(".inspection-violation-acts"),
  ).toBeNull();
  first.unmount();
  const { queryClient } = await import("../../api/client");
  queryClient.clear();

  // Withdrawn: the note as text, and no photograph.
  answer = violation({ status: "withdrawn", closing: CLOSING_WITHDRAWN });
  const second = drawPane({ user: ADMIN, mayAct: true });
  await screen.findByRole("heading", { level: 2 });
  const again = second.container.querySelector(
    ".inspection-violation",
  ) as HTMLElement;
  expect(partsOf(again.querySelector(".inspection-violation-state"))).toEqual([
    ["pill grey", "Withdrawn"],
  ]);
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((part) => part.textContent),
  ).toEqual(["Sightings", "Closing"]);
  const withdrawn = again.querySelector(".inspection-closing") as HTMLElement;
  expect(partsOf(withdrawn)).toEqual([
    ["inspection-closing-reason", "Withdrawn"],
    ["inspection-closing-note", "The picture shows the neighbour's lawn."],
    [
      "inspection-closing-by",
      "Closed by manager@alder.example.com on Dec 3, 2026, 10:45 AM PST",
    ],
  ]);
  expect(
    (withdrawn.querySelector("time") as HTMLTimeElement).getAttribute(
      "datetime",
    ),
  ).toBe("2026-12-03T18:45:10.000000Z");
  expect(linksOf(withdrawn)).toEqual([]);
  expect(screen.queryAllByRole("button")).toEqual([]);
});

// protects=what must hold whatever else: an observation and a closing's note are what a person typed, and are shown as text and never set as HTML: markup and a script in either are read back character for character and make no element;
// fails_when=a `b`, an `i` or a `script` element stands in the pane, or the text of an observation or of a note is not the characters the reading sent;
// no_claim=one observation and one note, drawn by jsdom, which runs no script either way; that no file of the views names a way to set HTML is `Letter.test.tsx`'s.
test("an observation and a note that hold markup are read back as text", async () => {
  const seen = "<b>Weeds</b> above the sill<script>window.owned = 1</script>";
  const note = 'Recorded on the <i>wrong</i> home & "taken back"';
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        violation({
          status: "withdrawn",
          sightings: [{ ...SIGHTING_FEBRUARY, observation: seen }],
          closing: { ...CLOSING_WITHDRAWN, note },
        }),
      ),
  });
  const { container } = drawPane({ user: ACCOUNTANT, mayAct: false });
  await screen.findByRole("heading", { level: 2 });
  expect(
    container.querySelector(".inspection-sighting-observation")?.textContent,
  ).toBe(seen);
  expect(container.querySelector(".inspection-closing-note")?.textContent).toBe(
    note,
  );
  expect(container.querySelector("b, i, script")).toBeNull();
  expect((window as unknown as { owned?: number }).owned).toBeUndefined();
});

// protects=an address that names a violation the reading does not hold, an id of no violation, an address whose id is no id, or a violation of another association, shows "This violation was not found." in the pane's place; and a reading that failed says so and can be asked again;
// fails_when=a 404 or a 422 is shown as a failure to load or draws a part of a violation, a violation of another association is shown under this one's address, the sentence is worded otherwise, a failure is shown as a violation that is not there, or "Try again" does not ask again;
// no_claim=the answers are stubbed; that the server answers 404 for another company's violation is the server's tests'.
test("a violation the reading does not hold says that it was not found, and a failed reading can be asked again", async () => {
  let answer: () => Response = () => json(404, { detail: "Not found" });
  const fetched = stubFetch({ [violationRoute()]: () => answer() });
  const { queryClient } = await import("../../api/client");

  const missing = drawPane();
  const none = await screen.findByText("This violation was not found.");
  expect(none.className).toBe("status");
  expect(missing.container.textContent).toBe("This violation was not found.");
  expect(screen.queryAllByRole("button")).toEqual([]);
  missing.unmount();
  queryClient.clear();

  answer = () => json(422, { detail: [] });
  const noId = drawPane();
  await screen.findByText("This violation was not found.");
  expect(noId.container.textContent).toBe("This violation was not found.");
  noId.unmount();
  queryClient.clear();

  answer = () =>
    json(200, {
      ...noticedTwice(),
      association_id: "01960000-0000-7000-8000-0000000000a2",
    });
  const other = drawPane();
  await screen.findByText("This violation was not found.");
  expect(other.container.textContent).toBe("This violation was not found.");
  other.unmount();
  queryClient.clear();

  answer = () => json(500, { detail: "Server error" });
  drawPane();
  const failure = await screen.findByRole("alert");
  expect(failure.textContent).toBe("Could not load the violation. Try again");
  expect(failure.className).toBe("error");
  expect(screen.queryByText("This violation was not found.")).toBeNull();
  answer = () => json(200, noticedTwice());
  const before = fetched.seen().length;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByRole("heading", { level: 2 });
  expect(fetched.seen()).toHaveLength(before + 1);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=M4-7-1 criterion 22: a read-only member and an accountant see a violation whole, its rule, its sightings, its picture and its notices, and are offered no button; neither is a page drawn with nobody signed in; an admin and a manager are offered "Make a notice" and "Record a closing" while the violation is not closed;
// fails_when=an accountant, a read-only member or nobody is shown "Make a notice", "Record a closing" or any other button or a form, is not shown a part of the violation, or an admin or a manager is not offered the two buttons, in that order;
// no_claim=the pane is handed who may act, as the frame hands it; the server decides who may carry a command out, and its tests hold that.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
  ["nobody", null, false],
] as const)(
  "%s sees a violation, and its two buttons only where the role may act",
  async (_who, user, offered) => {
    stubFetch({ [violationRoute()]: () => json(200, noticedTwice()) });
    const { container } = drawPane({ user, mayAct: offered });
    await screen.findByRole("heading", { level: 2 });
    expect(
      container.querySelectorAll(".inspection-sightings > li"),
    ).toHaveLength(2);
    expect(container.querySelectorAll(".inspection-notices > li")).toHaveLength(
      2,
    );
    expect(container.querySelector(".inspection-rule-text")).not.toBeNull();
    expect(container.querySelectorAll("img")).toHaveLength(1);
    expect(
      within(container).getAllByRole("link", { name: "Open letter" }),
    ).toHaveLength(2);
    expect(
      screen.queryAllByRole("button").map((button) => button.textContent),
    ).toEqual(offered ? ["Make a notice", "Record a closing"] : []);
    expect(container.querySelector("form")).toBeNull();
    expect(container.querySelector(".inspection-violation-acts") !== null).toBe(
      offered,
    );
  },
);

// protects=look rule 14 and M4-7-1 criterion 21: the two forms of a violation stand behind their buttons at the pane's end and open in place, one at a time: the row of the two buttons gives way to the form of the one that was pressed; Cancel closes it, brings the row back and returns the keyboard's place to the button that opened it, and to no other;
// fails_when=a form is open when the pane opens, the buttons stay while a form is open, both forms can be open at once, a form opens elsewhere than at the pane's end, the keyboard's place is not in the form's first field when it opens, Cancel leaves the form open or sends a command, or after Cancel the keyboard's place is on the other button or on none;
// no_claim=jsdom lays nothing out: that the form stands in the buttons' place is read from the page's elements. What each form holds and sends is its own test's.
test("the two forms open in place, one at a time, and Cancel returns the keyboard's place to the form's own button", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, noticedTwice()),
  });
  const { container } = drawPane();
  await screen.findByRole("heading", { level: 2 });
  const acts = container.querySelector(
    ".inspection-violation-acts",
  ) as HTMLElement;
  // At the pane's end, after the notices; a row of two buttons.
  expect(acts.parentElement?.lastElementChild).toBe(acts);
  expect(partsOf(acts)).toEqual([
    ["inspection-tools", "Make a noticeRecord a closing"],
  ]);
  expect(container.querySelector("form")).toBeNull();

  // Make a notice: its form, in the row's place.
  await userEvent.click(screen.getByRole("button", { name: "Make a notice" }));
  let form = container.querySelector("form") as HTMLFormElement;
  expect(form.className).toBe("inspection-form");
  expect(Array.from(acts.children)).toEqual([form]);
  expect(screen.queryByRole("button", { name: "Make a notice" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Record a closing" })).toBeNull();
  expect(document.activeElement).toBe(screen.getByLabelText("Notice date"));
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(container.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Make a notice" }),
  );

  // Record a closing: its form, in the row's place.
  await userEvent.click(
    screen.getByRole("button", { name: "Record a closing" }),
  );
  form = container.querySelector("form") as HTMLFormElement;
  expect(Array.from(acts.children)).toEqual([form]);
  expect(container.querySelectorAll("form")).toHaveLength(1);
  expect(screen.queryByRole("button", { name: "Make a notice" })).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("radio", { name: "Put right" }),
  );
  await userEvent.click(within(form).getByRole("button", { name: "Cancel" }));
  expect(container.querySelector("form")).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Record a closing" }),
  );

  // Nothing was sent, and nothing asked but the violation.
  expect(fetched.seen()).toEqual([violationRoute()]);
});
