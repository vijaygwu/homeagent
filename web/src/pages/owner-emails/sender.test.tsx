// The sender's line of an owner's email, drawn with places to break
// (docs/specs/c2-a-second-round-of-repairs.md, R2): `senderLine` gives the
// text it was handed with a `<wbr />` after every `@` and before every `.`
// that a character other than white space follows, and adds and removes no
// character.
import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import emailPaneSource from "./EmailPane.tsx?raw";
import ownerEmailsSource from "./OwnerEmails.tsx?raw";
import { senderLine } from "./sender";
import senderSource from "./sender.tsx?raw";

/** The sign that stands, in this file's table, where a break is wanted. No
 * text of the table holds it. */
const BREAK = "|";

/** A text of the table without its signs, and the places of the signs:
 * for each, how many characters of the text stand before it. */
function wanted(marked: string): { text: string; breaks: number[] } {
  const breaks: number[] = [];
  let text = "";
  for (const character of marked) {
    if (character === BREAK) {
      breaks.push(text.length);
    } else {
      text += character;
    }
  }
  return { text, breaks };
}

/** The line as a page draws it, in an element of its own: the element's
 * text, the places of its `<wbr>`, each as the number of characters before
 * it, and the elements in it that are no `<wbr>`. */
function drawn(text: string): {
  text: string;
  breaks: number[];
  others: number;
} {
  const { container, unmount } = render(<span>{senderLine(text)}</span>);
  const line = container.querySelector("span") as HTMLElement;
  const breaks: number[] = [];
  let before = 0;
  for (const node of Array.from(line.childNodes)) {
    if (node.nodeType === Node.TEXT_NODE) {
      before += (node.textContent ?? "").length;
    } else if ((node as Element).tagName === "WBR") {
      breaks.push(before);
    }
  }
  const found = {
    text: line.textContent ?? "",
    breaks,
    others: line.querySelectorAll(":not(wbr)").length,
  };
  unmount();
  return found;
}

// Each text with the sign where a break is wanted, and nowhere else.
const TABLE: [what: string, marked: string][] = [
  [
    "a name and an address in angle brackets",
    "Imogen Vale <imogen|.vale@|owners|.example|.com>",
  ],
  ["a bare address", "imogen|.vale@|owners|.example|.com"],
  ["a text with no @ and no .", "Imogen Vale"],
  ["a . before a space", "I. Vale <ivale@|example|.com>"],
  ["a . before a line break and before a tab", "one.\ntwo.\tthree"],
  ["a . at the text's end", "The office of the association."],
  ["a . at the text's start", ".vale@|example|.com"],
  ["two . one after the other", "imogen|.|.vale"],
  ["an @ before a .: one place, not two", "imogen@|.example"],
  ["an @ at the text's end", "imogen@|"],
  ["two @", "a@|b@|c"],
  [
    "a text that holds a tag",
    "<img src=x onerror=alert(1)> <b>vale</b>@|example|.com",
  ],
  ["no text at all", ""],
];

// protects=C2-4: the sender's line gains a place to break after every `@` and before every `.` that is not the text's first character and that a character other than white space follows, and no other; the element's text is the text it was handed, character for character; and a text that holds a tag stays text;
// fails_when=a break is missing, one too many or in another place for one of the texts written out here, a character is added, dropped or changed, or a tag in the text becomes an element;
// no_claim=the places are read from the elements jsdom is given, which lays nothing out: where a browser then breaks a line is the browser file's (C2-5 and C2-6). The table is these thirteen texts and no proof for every text.
test("the sender's line breaks after every @ and before every . that a character follows, and keeps its text", () => {
  for (const [what, marked] of TABLE) {
    const { text, breaks } = wanted(marked);
    const found = drawn(text);
    expect(found.text, what).toBe(text);
    expect(found.breaks, what).toEqual(breaks);
    // Nothing but places to break is put among the characters.
    expect(found.others, what).toBe(0);
  }
  // The table holds what it is said to hold: a text with a break, and one
  // with none.
  expect(wanted("a@|b").breaks).toEqual([2]);
  expect(TABLE.some(([, marked]) => !marked.includes(BREAK))).toBe(true);
});

// protects=R2.1: a text with no `@` and no `.` that a character follows is given back as it is, the same text and no list of parts;
// fails_when=such a text comes back wrapped, in a list or in an element;
// no_claim=four texts.
test("a text with no place to break is given back as it is", () => {
  for (const text of [
    "Imogen Vale",
    "The office of the association.",
    "I. Vale",
    "",
  ]) {
    expect(senderLine(text), text).toBe(text);
  }
});

// protects=R2.2 and owner email rule 7: the list's cell and the pane's From draw the sender's line by `senderLine`, the two places of the page that show it, and the file that makes the breaks sets no HTML;
// fails_when=the list's span or the pane's `dd` under From holds the sender's line as one text again, `senderLine` is called in a third place of the two files, or `sender.tsx` comes to write a way of parsing a text as markup;
// no_claim=the three sources are read as text: that the page then draws a break is the browser file's, which measures a sender's line in the list and in the pane.
test("the list and the pane draw the sender's line by senderLine, and sender.tsx sets no HTML", () => {
  expect(ownerEmailsSource).toMatch(
    /<span className="owner-email-from">\s*\{senderLine\(row\.from_address\)\}\s*<\/span>/,
  );
  expect(emailPaneSource).toMatch(
    /<dt>From<\/dt>(?:\s*\{\/\*[^*]*\*\/\})?\s*<dd>\{senderLine\(shown\.from_address\)\}<\/dd>/,
  );
  for (const source of [ownerEmailsSource, emailPaneSource]) {
    expect(source.match(/senderLine\(/g)).toHaveLength(1);
    expect(source).toMatch(/import \{ senderLine \} from "\.\/sender";/);
  }
  expect(
    senderSource.match(
      /dangerouslySetInnerHTML|innerHTML|outerHTML|insertAdjacentHTML|DOMParser|createContextualFragment/g,
    ),
  ).toBeNull();
});
