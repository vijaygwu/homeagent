// The text that is made of a PDF's reading, and what is said of its pages
// (docs/specs/m5-2-a-pdf-that-holds-text.md). Every text is made up.
import { expect, test } from "vitest";
import type { Pdf, PdfHyphen, PdfPage } from "../../api/onboarding";
import {
  begunWith,
  doubtsOf,
  lettersOf,
  pagesOfSent,
  pagesWords,
  repeatedLines,
  textOfReading,
} from "./pdf";

function page(
  number: number,
  lines: (string | { text: string; repeated: boolean })[],
  given: Partial<PdfPage> = {},
): PdfPage {
  return {
    page: number,
    lines: lines.map((one) =>
      typeof one === "string" ? { text: one, repeated: false } : one,
    ),
    state: "read",
    doubts: [],
    has_picture: false,
    raised: [],
    ...given,
  };
}
const again = (text: string) => ({ text, repeated: true });

function pdf(pages: PdfPage[], given: Partial<Pdf> = {}): Pdf {
  return {
    pages,
    hyphens: [],
    repaired: false,
    attachments: false,
    ...given,
  };
}

function hyphen(
  page: number,
  line: number,
  joined: string,
  kept: string,
  suggested: PdfHyphen["suggested"] = null,
): PdfHyphen {
  return { page, line, joined, kept, suggested };
}

const POND = pdf([
  page(1, ["Rules of the Pond", "1. Boats", "A boat is green.", again("1")]),
  page(2, [again("Rules, page 2"), "It floats.", again("- 2 -")]),
  page(3, [again("Rules,  page 3"), "2. Ducks", "One each.", again("- 3 -")]),
]);

// protects=a repeated line is left out until a person says that it stays, each kind by itself, and every other line keeps its page;
// fails_when=a line that is not marked goes, a marked one stays unasked, or a line's page is another's;
// no_claim=which lines repeat is the server's to say.
test("repeated lines are left out, and stay where a person says so", () => {
  // Each line is given as it stands.
  expect(
    repeatedLines(POND).map(({ lines, isSame }) => [
      isSame,
      ...lines.map(({ page, text }) => `${page}: ${text}`),
    ]),
  ).toEqual([
    [true, "1: 1"],
    [false, "2: Rules, page 2", "3: Rules,  page 3"],
    [false, "2: - 2 -", "3: - 3 -"],
  ]);
  const made = textOfReading(begunWith(POND));
  expect(made.text).toBe(
    "Rules of the Pond\n1. Boats\nA boat is green.\nIt floats.\n2. Ducks\nOne each.",
  );
  expect(made.pages).toEqual([1, 1, 1, 2, 3, 3]);
  const staying = { ...begunWith(POND), staying: ["Rules, page #"] };
  expect(textOfReading(staying).text).toContain(
    "green.\nRules, page 2\nIt floats.\nRules,  page 3\n2. Ducks",
  );
});

// protects=what is said of the lines that repeat is true of them: the same line with another number is another line unless its number goes up with the pages, and a page counts once;
// fails_when="Limit 3 boats" and "Limit 5 boats" are one, said to go up with the pages; a title in the header and in the footer stands on 12 of 6 pages; or a line that is kept keeps another;
// no_claim=which lines repeat is the server's to say.
test("lines are grouped as the server found them", () => {
  const six = [1, 2, 3, 4, 5, 6];
  const rules = pdf(
    six.map((at) =>
      page(at, [
        again(at === 3 ? " Pond  Rules" : "Pond Rules"),
        again(at % 2 ? "Limit 3 boats" : "Limit 5 boats"),
        `Words ${at}`,
        again(`Page ${at} of 6`),
        again(`Sheet ${at + 4}`),
        again("Pond Rules"),
      ]),
    ),
  );
  expect(
    repeatedLines(rules).map(({ lines, pages, isSame }) => [
      lines[0]?.text,
      isSame,
      lines.length,
      pages,
    ]),
  ).toEqual([
    ["Pond Rules", true, 12, six],
    ["Limit 3 boats", true, 3, [1, 3, 5]],
    ["Page 1 of 6", false, 6, six],
    ["Sheet 5", false, 6, six],
    ["Limit 5 boats", true, 3, [2, 4, 6]],
  ]);
  const name = repeatedLines(rules)[1]?.name ?? "";
  const { text } = textOfReading({ ...begunWith(rules), staying: [name] });
  expect(text.split("\n").filter((one) => one.startsWith("Limit"))).toEqual(
    Array(3).fill("Limit 3 boats"),
  );
});

// protects=a broken word is written as the document writes it, or as a person says, with the sign that follows it, over the end of a page too, and no other sign is changed;
// fails_when=a word is put together on a guess, a letter goes or comes twice, or a header stands in the middle of a word;
// no_claim=which way is right is the server's to suggest and the person's to say.
test("a broken word is put together only where that is said", () => {
  const broken = pdf(
    [
      page(1, ["Each assess-", "ment, once due, is a thirty-", again("1")]),
      page(2, [again("Rules"), "day matter of self-govern-", "ment"]),
    ],
    {
      hyphens: [
        hyphen(1, 1, "assessment", "assess-ment", "joined"),
        hyphen(1, 2, "thirtyday", "thirty-day", "kept"),
        hyphen(2, 2, "self-government", "self-govern-ment"),
      ],
    },
  );
  const begun = begunWith(broken);
  expect(begun.words).toEqual(["joined", "kept", null]);
  expect(textOfReading(begun)).toEqual({
    text: "Each assessment,\nonce due, is a thirty-day\nmatter of self-govern-\nment",
    pages: [1, 1, 2, 2],
  });
  // The last line held the half of a word and nothing else: it is gone.
  expect(textOfReading({ ...begun, words: [null, null, "joined"] })).toEqual({
    text: "Each assess-\nment, once due, is a thirty-\nday matter of self-government",
    pages: [1, 1, 2],
  });
  // A header that a person keeps does not come between the two halves.
  expect(textOfReading({ ...begun, staying: ["#", "Rules"] }).text).toBe(
    "Each assessment,\nonce due, is a thirty-day\n1\nRules\nmatter of self-govern-\nment",
  );
  // Two numbers stay apart until a person says how they are written.
  const days = pdf([page(1, ["within 10-", "15 days."])], {
    hyphens: [hyphen(1, 1, "1015", "10-15")],
  });
  expect(textOfReading(begunWith(days)).text).toBe("within 10-\n15 days.");
  expect(textOfReading({ ...begunWith(days), words: ["kept"] }).text).toBe(
    "within 10-15\ndays.",
  );
});

// protects=a word that is broken over three lines is put together whole;
// fails_when=a part of it is lost or stands twice;
// no_claim=none.
test("a word that is broken twice is put together from its end", () => {
  const twice = pdf([page(1, ["the counter-", "signa-", "ture of all"])], {
    hyphens: [
      hyphen(1, 1, "countersigna", "counter-signa", "joined"),
      hyphen(1, 2, "signature", "signa-ture", "joined"),
    ],
  });
  expect(textOfReading(begunWith(twice)).text).toBe(
    "the countersignature\nof all",
  );
});

// protects=the pages are of the text that came from the PDF, and of no other;
// fails_when=a text that was changed by hand still has pages, or the empty lines that are not sent move them;
// no_claim=none.
test("the pages go with the text as it came and with no other", () => {
  const made = { text: "\n\n1. Boats\nGreen.", pages: [1, 1, 2, 3] };
  expect(pagesOfSent(made, made.text)).toEqual([2, 3]);
  expect(pagesOfSent(made, `${made.text} `)).toEqual([]);
  expect(pagesOfSent(null, "1. Boats")).toEqual([]);
});

// protects=every page to look at is named, each with why, in plain words and by its number;
// fails_when=a page is not named, is called empty, or a file that was repaired or has attachments is given as a whole one;
// no_claim=what the marks are worth is the server's tests'.
test("each page to look at is named with why", () => {
  expect(pagesWords([1])).toBe("Page 1");
  expect(pagesWords([52, 4, 40, 41, 42, 43])).toBe("Pages 4, 40 to 43 and 52");
  expect(pagesWords([1, 2])).toBe("Pages 1 and 2");
  expect(lettersOf(page(1, ["Two words", again("header")]))).toBe(8);
  expect(doubtsOf(POND)).toEqual([]);
  const said = doubtsOf(
    pdf(
      [
        page(1, ["Few words"], { state: "little" }),
        page(2, [""], { state: "none" }),
        page(3, [""], { state: "none", has_picture: true }),
        page(4, [], { state: "failed" }),
        page(5, ["\uFFFD"], { state: "unreadable" }),
        page(6, ["ok"], { doubts: ["picture_text", "columns_or_table"] }),
        page(7, ["ok"], { doubts: ["picture_text", "not_read_parts"] }),
        page(8, ["a"], { state: "little", has_picture: true }),
        page(9, ["ok", "within 10 1 days"], {
          doubts: ["signs_not_read", "raised_number", "may_be_missing"],
          raised: [2],
        }),
        page(10, ["ok"], { doubts: ["drawn_later"] }),
      ],
      { repaired: true, attachments: true },
    ),
  );
  expect(said).toEqual([
    "This file is damaged. 10 pages were found. Check that the PDF has as many.",
    "Page 4 could not be read.",
    "Page 2 gave no text.",
    "Page 3 gave no text and holds a picture.",
    "Page 1 gave little: 8 letters.",
    "Page 8 gave little: 1 letter. It holds a picture.",
    "Page 5 gave letters that make no words.",
    "Pages 6 and 7 are pictures with text added by a scanner's software. Letters and numbers can be wrong. Compare every amount and number of days.",
    "Page 6 seems to hold columns or a table. Its words may be in the wrong order.",
    "Page 10 has words that were drawn after the rest of their line. They can stand below it, or at the end of the page. Look where they belong.",
    "Page 7 has notes or filled-in fields that are not in this text.",
    "Page 9 holds signs that could not be read. Each is shown as \uFFFD. One can stand for a number.",
    "Page 9 has a small raised number, as of a note, right behind another number. A space was put between the two.",
    "Page 9 is drawn in a way that code reads only in part. Something may be missing or wrong. Compare every line.",
    'Page 9, line 2: "within 10 1 days"',
    "Other files are attached to this PDF. They were not read.",
  ]);
  const many = Array.from({ length: 6 }, (_, at) =>
    page(at + 1, ["Few"], { state: "little" }),
  );
  expect(doubtsOf(pdf(many))).toEqual([
    "Pages 1 to 6 gave little: under 200 letters each.",
  ]);
});
