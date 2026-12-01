// One letter (docs/specs/m4-7-1-inspections.md, "A letter", criteria 21,
// 22 and 24 as far as a page test reaches): the stored notice's letter as
// text, its photograph under it, the button that prints, what stands in
// the place of a letter that is not there, and who sees what.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { StaffUser } from "../../api/client";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  frameProps,
  MANAGER,
  READ_ONLY,
  READING_ROUTE,
  reading,
  signedInAs,
} from "../../test/inspections";
import {
  LETTER_ONE,
  NOTICE_ONE,
  NOTICE_TWO,
  PICTURE_FEBRUARY,
  PICTURE_MARCH,
  SIGHTING_FEBRUARY,
  SIGHTING_MARCH,
  VIOLATION_ID,
  violation,
  violationPage,
  violationRoute,
} from "../../test/inspectionViolations";
import { Inspections } from "../Inspections";
import closeSource from "./CloseViolation.tsx?raw";
import { Letter } from "./Letter";
import letterSource from "./Letter.tsx?raw";
import letterTextSource from "./LetterText.tsx?raw";
import noticeSource from "./MakeNotice.tsx?raw";
import paneSource from "./ViolationPane.tsx?raw";
import violationsSource from "./Violations.tsx?raw";

/** A violation with two sightings and two notices: the first notice was
 * made of the photograph of February, the second of March's. */
function noticedTwice() {
  return violation({
    status: "noticed",
    sightings: [SIGHTING_FEBRUARY, SIGHTING_MARCH],
    notices: [NOTICE_ONE, NOTICE_TWO],
  });
}

/** The address of a letter. */
function letterPage(number: string, id: string = VIOLATION_ID): string {
  return `${violationPage(id)}/notices/${number}`;
}

/** The view alone, as the frame draws it for a number of the address. */
function drawLetter(number: string, id: string = VIOLATION_ID) {
  return renderAt(
    letterPage(number, id),
    <Letter {...frameProps()} violationId={id} number={number} />,
  );
}

/** The paragraphs of the drawn letter, as their texts. */
function paragraphs(): (string | null)[] {
  return Array.from(document.querySelectorAll(".inspection-letter-text p")).map(
    (paragraph) => paragraph.textContent,
  );
}

// protects=M4-7-1, "A letter", and inspection rule 8 as proposed: a notice is the letter as it was made. The page of a letter shows the stored letter of the notice the address names, paragraph by paragraph as text, with that notice's own photograph under it and the button Print, and it asks the violation's reading and nothing else: no letter is made again for the page;
// fails_when=the page asks the draft's reading or any other, a paragraph of the stored letter is missing, changed, run together with another or out of order, the photograph is the latest sighting's and not the notice's, it is drawn by another element than the one `Picture` draws or has another alternative text, the photograph stands before the text, the button is missing or named otherwise, or the view draws a title or links of its own;
// no_claim=the reading is stubbed with a violation of two notices; the letter is the spec's own first notice, written out; jsdom decodes no picture and prints nothing.
test("a letter is the stored notice's text, paragraph by paragraph, with its photograph under it and the button Print", async () => {
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, noticedTwice()),
  });
  const { container } = drawLetter("1");
  await screen.findByText("Notice 1 about the lawn");

  expect(paragraphs()).toEqual([
    "Example Management\nOn behalf of Taylor Homeowners Association",
    "February 14, 2025",
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
    "Notice 1 about the lawn",
    "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.",
    "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    "Please put this right by February 28, 2025.",
    "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
  ]);

  // The notice's own photograph, of February, though the violation was
  // last seen in March: one picture, drawn by the page's one element.
  const pictures = container.querySelectorAll("img");
  expect(pictures).toHaveLength(1);
  const picture = pictures[0] as HTMLImageElement;
  expect(picture.className).toBe("inspection-picture");
  expect(picture.getAttribute("src")).toBe(
    `/api/inspection-photographs/${PICTURE_FEBRUARY.id}/image`,
  );
  expect(picture.getAttribute("alt")).toBe(
    "Photograph of 0042, 961 Ashlee Grove, taken on Feb 12, 2025",
  );
  expect([
    picture.getAttribute("width"),
    picture.getAttribute("height"),
  ]).toEqual(["800", "600"]);

  // The sheet holds the text and then the photograph, and nothing else.
  const sheet = container.querySelector(".inspection-letter") as HTMLElement;
  expect(Array.from(sheet.children).map((child) => child.className)).toEqual([
    "inspection-letter-text",
    "inspection-letter-picture",
  ]);
  expect(sheet.querySelector(".inspection-letter-picture img")).toBe(picture);
  // The button stands before the sheet, outside it.
  const print = screen.getByRole("button", { name: "Print" });
  expect(print.className).toBe("inspection-letter-print");
  expect(sheet.contains(print)).toBe(false);
  expect(print.nextElementSibling).toBe(sheet);
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual(["Print"]);
  // The view draws no title, no heading and no link of its own.
  expect(container.querySelector("h1, h2, h3, nav, a")).toBeNull();

  // The violation's reading, once, and no draft.
  expect(fetched.seen()).toEqual([violationRoute()]);
});

// protects=the number of the address chooses the notice: the second notice's letter and its own photograph are shown under its number, and an address that names a number the violation has no notice of, or anything that is no number of a notice, says so in the letter's place and shows no letter of another notice;
// fails_when=the second number shows the first notice, a number with a zero before it, a number with a sign, a word or a number past the last shows a letter, the sentence is worded otherwise, or a button or a picture stands beside it;
// no_claim=the number is handed to the view as the frame hands it, a text; that the frame reads it from the path is `reading.test.ts`'s.
test("the number of the address chooses the notice, and a number the violation has no notice of says so", async () => {
  stubFetch({ [violationRoute()]: () => json(200, noticedTwice()) });
  const second = drawLetter("2");
  await screen.findByText("Notice 2 about the lawn");
  expect(paragraphs()).toEqual([
    "Example Management\nOn behalf of Taylor Homeowners Association",
    "March 14, 2025",
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
    "Notice 2 about the lawn",
    "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill.",
    "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    "Please put this right by March 28, 2025.",
    "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
  ]);
  const picture = second.container.querySelector("img") as HTMLImageElement;
  expect(picture.getAttribute("src")).toBe(
    `/api/inspection-photographs/${PICTURE_MARCH.id}/image`,
  );
  expect(picture.getAttribute("alt")).toBe(
    "Photograph of 0042, 961 Ashlee Grove, taken on Mar 12, 2025",
  );
  second.unmount();

  for (const number of ["3", "0", "01", "+1", "1.0", "one", " 1", ""]) {
    const drawn = drawLetter(number);
    const none = await screen.findByText("This violation has no such notice.");
    expect(none.className, number).toBe("status");
    expect(drawn.container.textContent, number).toBe(
      "This violation has no such notice.",
    );
    expect(drawn.container.querySelector("img, button"), number).toBeNull();
    drawn.unmount();
  }
});

// protects=an address of a letter whose violation the reading does not hold, an id of no violation, an address with no id, or a violation of another association than the address names, shows that the violation was not found and no letter; and a reading that failed says so and can be asked again;
// fails_when=a 404 or a 422 is shown as a failure to load, a violation of another association is shown under this one's address, the sentence is worded otherwise, a failure is shown as a letter that is not there, or "Try again" does not ask again;
// no_claim=the answers are stubbed; that the server answers 404 for another company's violation is the server's tests'.
test("a letter of a violation that is not found says so, and a failed reading can be asked again", async () => {
  let answer: () => Response = () => json(404, { detail: "Not found" });
  const fetched = stubFetch({ [violationRoute()]: () => answer() });
  const missing = drawLetter("1");
  const none = await screen.findByText("This violation was not found.");
  expect(none.className).toBe("status");
  expect(missing.container.textContent).toBe("This violation was not found.");
  missing.unmount();
  const { queryClient } = await import("../../api/client");
  queryClient.clear();

  // An address whose id is no id at all.
  answer = () => json(422, { detail: [] });
  const noId = drawLetter("1");
  await screen.findByText("This violation was not found.");
  noId.unmount();
  queryClient.clear();

  // A violation of another association is not shown under this address.
  answer = () =>
    json(200, {
      ...noticedTwice(),
      association_id: "01960000-0000-7000-8000-0000000000a2",
    });
  const other = drawLetter("1");
  await screen.findByText("This violation was not found.");
  expect(other.container.querySelector(".inspection-letter")).toBeNull();
  other.unmount();
  queryClient.clear();

  // A failure is a failure, and is asked again by its button.
  answer = () => json(500, { detail: "Server error" });
  drawLetter("1");
  const failure = await screen.findByRole("alert");
  expect(failure.textContent).toBe("Could not load the letter. Try again");
  expect(screen.queryByText("This violation was not found.")).toBeNull();
  answer = () => json(200, noticedTwice());
  const before = fetched.seen().length;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText("Notice 1 about the lawn");
  expect(fetched.seen()).toHaveLength(before + 1);
  expect(screen.queryByRole("alert")).toBeNull();
});

// protects=the product sends nothing: a person prints the letter, and the button Print calls the window's own print, once for a press, as a board packet's page does;
// fails_when=the button does nothing, calls print when the page is drawn, calls it twice, or sends a request;
// no_claim=`window.print` is replaced by a spy: jsdom prints nothing. What paper then holds is the style sheet's block for paper, which `styles.test.ts` holds as text, and a browser file, which is a later step.
test("the Print button calls the window's print", async () => {
  const print = vi.fn();
  vi.stubGlobal("print", print);
  const fetched = stubFetch({
    [violationRoute()]: () => json(200, noticedTwice()),
  });
  drawLetter("1");
  const button = await screen.findByRole("button", { name: "Print" });
  expect(print).not.toHaveBeenCalled();
  await userEvent.click(button);
  expect(print).toHaveBeenCalledTimes(1);
  expect(print).toHaveBeenCalledWith();
  expect(fetched.seen()).toEqual([violationRoute()]);
});

// protects=what must hold whatever else, and inspection rule 8 as proposed: a letter, an observation and a note are shown as text and never set as HTML: a stored letter whose text holds markup and a script is read back character for character and makes no element, and no file of the violations or of a letter names a way to set HTML;
// fails_when=a `b` or a `script` element stands in the page of a letter, a paragraph's text is not the letter's characters, or one of the six files names `dangerouslySetInnerHTML`, `innerHTML` or `outerHTML`, in code or in a comment;
// no_claim=one letter with two kinds of markup, drawn by jsdom, which runs no script either way; the sources are read as text.
test("a letter that holds markup is read back as text, and no file of the views sets HTML", async () => {
  const letter = [
    "Example Management",
    "On February 12, 2025, this was seen at the home: <b>weeds</b> stand above the sill.<script>window.owned = true</script>",
    "Please put this right by <i>February 28, 2025</i>.",
  ].join("\n\n");
  stubFetch({
    [violationRoute()]: () =>
      json(
        200,
        violation({
          status: "noticed",
          notices: [{ ...NOTICE_ONE, letter }],
        }),
      ),
  });
  const { container } = drawLetter("1");
  await screen.findByText("Example Management");
  expect(paragraphs()).toEqual([
    "Example Management",
    "On February 12, 2025, this was seen at the home: <b>weeds</b> stand above the sill.<script>window.owned = true</script>",
    "Please put this right by <i>February 28, 2025</i>.",
  ]);
  expect(container.querySelector("b, i, script")).toBeNull();
  expect((window as unknown as { owned?: boolean }).owned).toBeUndefined();

  const sources = {
    "Violations.tsx": violationsSource,
    "ViolationPane.tsx": paneSource,
    "MakeNotice.tsx": noticeSource,
    "CloseViolation.tsx": closeSource,
    "Letter.tsx": letterSource,
    "LetterText.tsx": letterTextSource,
  };
  for (const [name, source] of Object.entries(sources)) {
    expect(source.length, name).toBeGreaterThan(500);
    expect(source, name).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|outerHTML/,
    );
  }
  // The scan sees what it looks for.
  expect("<p dangerouslySetInnerHTML={{ __html: letter }} />").toMatch(
    /dangerouslySetInnerHTML|innerHTML|outerHTML/,
  );
});

/** The page at a letter's address, as a person of a role or as nobody:
 * the view is drawn by the frame, which asks the page's reading. */
function drawAs(user: StaffUser | null) {
  signedInAs(user);
  return renderAt(letterPage("1"), <Inspections />);
}

// protects=M4-7-1 criteria 21 and 22, and criterion 24 as far as a page test reaches: the address of a letter opens the letter in the app's Inspections page with Violations marked, in the section the style sheet's rules for paper name; and every role, a read-only member and an accountant among them, and a page drawn with nobody signed in, sees the letter and its photograph and is offered the button Print and no other;
// fails_when=the letter's address draws another view, marks another link or none, the section lacks the class `inspections-letter`, so that the rules for paper would not find the page, a role is not shown the letter or the photograph, a role is not offered Print, or any role is offered another button;
// no_claim=who is signed in is put in the session the app holds; a page test sees no paper: that the title, the links, the header of the association and the button are not printed is held as the style sheet's text by `styles.test.ts`, and in a browser by a later step.
test.each([
  ["an admin", ADMIN],
  ["a manager", MANAGER],
  ["an accountant", ACCOUNTANT],
  ["a read-only member", READ_ONLY],
  ["nobody", null],
] as const)(
  "%s sees a letter at its address, under Violations, with the button Print and no other",
  async (_who, user) => {
    const fetched = stubFetch({
      [READING_ROUTE]: () => json(200, reading()),
      [violationRoute()]: () => json(200, noticedTwice()),
    });
    const { container } = drawAs(user);
    await screen.findByText("Notice 1 about the lawn");
    expect(paragraphs()).toHaveLength(9);
    expect(paragraphs().join("\n\n")).toBe(LETTER_ONE);
    expect(container.querySelectorAll("img")).toHaveLength(1);

    const section = container.querySelector("section") as HTMLElement;
    expect(section.className).toBe("inspections-page inspections-letter");
    const views = screen.getByRole("navigation", { name: "Inspections" });
    expect(
      within(views)
        .getAllByRole("link")
        .map((link) => [link.textContent, link.getAttribute("aria-current")]),
    ).toEqual([
      ["Rounds", null],
      ["Violations", "page"],
      ["Rules", null],
    ]);
    // The letter stands in the section, after its title and its links.
    expect(
      Array.from(section.children).map((child) => [
        child.tagName,
        child.className,
      ]),
    ).toEqual([
      ["H1", ""],
      ["NAV", "inspection-views"],
      ["BUTTON", "inspection-letter-print"],
      ["DIV", "inspection-letter"],
    ]);
    expect(
      screen.getAllByRole("button").map((button) => button.textContent),
    ).toEqual(["Print"]);
    expect(fetched.seen()).toEqual([
      `GET /api/associations/${ASSOCIATION_ID}/inspections`,
      violationRoute(),
    ]);
  },
);
