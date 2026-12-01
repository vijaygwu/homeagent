// A letter as text (docs/specs/m4-7-1-inspections.md, "The letter" and
// "A letter"): its paragraphs are divided where the text has an empty
// line, and everything in it is text, never markup.
import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { LETTER_ONE } from "../../test/inspectionViolations";
import { LetterText, paragraphsOf } from "./LetterText";

// protects=a person reads a draft and a letter as the letter was written: one paragraph of the page for each paragraph of the text, in their order, with the two lines a letter begins with kept as one paragraph of two lines;
// fails_when=a paragraph is divided at a single line break, two paragraphs are run together, a paragraph is left out or put in another order, an empty paragraph is drawn where the text has more than one empty line or begins or ends with one, or a line break inside a paragraph is lost;
// no_claim=the text is the spec's own first notice, written out in the tests' shared file; that a browser shows the kept line break as a break is the style sheet's rule, which `styles.test.ts` holds.
test("a letter's paragraphs are divided where the text has an empty line, and nowhere else", () => {
  // The nine paragraphs of the spec's first notice, written out.
  const written = [
    "Example Management\nOn behalf of Taylor Homeowners Association",
    "February 14, 2025",
    "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
    "Notice 1 about the lawn",
    "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.",
    "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
    "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    "Please put this right by February 28, 2025.",
    "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
  ];
  expect(paragraphsOf(LETTER_ONE)).toEqual(written);
  // One line break divides nothing; two or more divide once.
  expect(paragraphsOf("one\ntwo")).toEqual(["one\ntwo"]);
  expect(paragraphsOf("one\n\ntwo")).toEqual(["one", "two"]);
  expect(paragraphsOf("one\n\n\n\ntwo")).toEqual(["one", "two"]);
  expect(paragraphsOf("one\r\n\r\ntwo")).toEqual(["one", "two"]);
  // No empty paragraph at either end, and none for an empty text.
  expect(paragraphsOf("\n\none\n\n")).toEqual(["one"]);
  expect(paragraphsOf("one\n\n \n\ntwo")).toEqual(["one", "two"]);
  expect(paragraphsOf("")).toEqual([]);

  const { container } = render(<LetterText text={LETTER_ONE} />);
  const letter = container.firstElementChild as HTMLElement;
  expect(container.children).toHaveLength(1);
  expect(letter.className).toBe("inspection-letter-text");
  expect(
    Array.from(letter.children).map((paragraph) => [
      paragraph.tagName,
      paragraph.className,
      paragraph.textContent,
    ]),
  ).toEqual(
    written.map((words) => ["P", "inspection-letter-paragraph", words]),
  );
  expect(letter.children).toHaveLength(9);
  // The line break inside the first paragraph is still in its text.
  expect(letter.firstElementChild?.textContent).toBe(
    "Example Management\nOn behalf of Taylor Homeowners Association",
  );
});

// protects=inspection rule 8 as proposed, and what must hold whatever else: a letter holds what a person typed and what a document says, and all of it is shown as text and never set as HTML, so that an observation cannot put markup or a script into a page;
// fails_when=a `b` or a `script` element stands in the drawn letter, the text of a paragraph is not the characters the letter holds, or a paragraph is set through `innerHTML`;
// no_claim=one text with two kinds of markup; that no file of the page names `dangerouslySetInnerHTML` is held by `Letter.test.tsx`, which reads the sources.
test("markup in a letter is shown as text and makes no element", () => {
  const text =
    'Seen at the home: <b>weeds</b> & <script>alert("x")</script>\n\n<img src=x onerror=alert(1)>';
  const { container } = render(<LetterText text={text} />);
  const paragraphs = Array.from(container.querySelectorAll("p"));
  expect(paragraphs.map((paragraph) => paragraph.textContent)).toEqual([
    'Seen at the home: <b>weeds</b> & <script>alert("x")</script>',
    "<img src=x onerror=alert(1)>",
  ]);
  expect(container.querySelector("b")).toBeNull();
  expect(container.querySelector("script")).toBeNull();
  expect(container.querySelector("img")).toBeNull();
  // Each paragraph holds one node, a text.
  for (const paragraph of paragraphs) {
    expect(paragraph.childNodes).toHaveLength(1);
    expect(paragraph.firstChild?.nodeType).toBe(Node.TEXT_NODE);
  }
});
