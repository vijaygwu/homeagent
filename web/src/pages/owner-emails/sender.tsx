// The sender's line of an owner's email, drawn with places to break
// (docs/specs/c2-a-second-round-of-repairs.md, R2). The line is the email's
// own, a name and an address as a rule, and is shown whole: whose record an
// address is on is said under it, so a person reads every character of it.
// An address has no space, and a browser that may break it nowhere breaks
// it anywhere, which leaves a bracket or a letter on a line alone. So the
// line is given a place to break after every `@` and before every `.` that
// a character other than white space follows, where a person breaks an
// address as well.
//
// A place to break is a `<wbr />` among the text's own characters. Nothing
// is added to the text and nothing is taken from it: the element's text is
// the text that was handed in. The text is data and stays text: React
// writes each part as text, and nothing here parses it or sets it as
// markup.
import type { ReactNode } from "react";

/** Whether a character is white space, or there is none. */
function isSpaceOrNothing(character: string | undefined): boolean {
  return character === undefined || /\s/.test(character);
}

/**
 * The places of a text where a line may break, each as the number of
 * characters before it, in order and each once: after every `@`, and
 * before every `.` that is not the text's first character and is followed
 * by a character that is not white space.
 */
function breakPlaces(text: string): number[] {
  const places = new Set<number>();
  for (let at = 0; at < text.length; at += 1) {
    if (text[at] === "@") {
      places.add(at + 1);
    } else if (text[at] === "." && at > 0 && !isSpaceOrNothing(text[at + 1])) {
      places.add(at);
    }
  }
  return [...places].sort((one, other) => one - other);
}

/**
 * A sender's line as a page draws it: the text with a `<wbr />` at each of
 * its places to break. A text with no such place is given back as it is.
 */
export function senderLine(text: string): ReactNode {
  const places = breakPlaces(text);
  if (places.length === 0) {
    return text;
  }
  const parts: ReactNode[] = [];
  let from = 0;
  for (const place of places) {
    parts.push(text.slice(from, place));
    // A place is a number of characters, which no other place shares.
    parts.push(<wbr key={place} />);
    from = place;
  }
  parts.push(text.slice(from));
  return parts;
}
