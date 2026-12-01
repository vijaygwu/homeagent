// A letter to the owner of a home, as text
// (docs/specs/m4-7-1-inspections.md, "The letter" and "A letter"): the
// draft the form that makes a notice shows under its fields, and the
// letter of a notice as it was made, are drawn by this one component, so
// that a person reads the draft as the letter then reads.
//
// A letter is one text whose paragraphs are divided by an empty line. It
// holds what a person typed, an observation, and what a document says, a
// section's text: each paragraph is given to the page as text, and nothing
// of a letter is ever set as HTML.

/**
 * The paragraphs of a letter, in their order: what stands between two
 * empty lines. A line break inside a paragraph stays in it, as the two
 * lines a letter begins with are one paragraph. A text with nothing but
 * white space between two empty lines gives no paragraph for it.
 */
export function paragraphsOf(text: string): string[] {
  return text
    .split(/(?:\r?\n){2,}/)
    .filter((paragraph) => paragraph.trim() !== "");
}

/**
 * A letter, drawn: one paragraph of the page for each paragraph of the
 * text. The style sheet keeps a line break inside a paragraph.
 */
export function LetterText({ text }: { text: string }) {
  return (
    <div className="inspection-letter-text">
      {/* A paragraph is told by its place in the letter, which is never
          put in another order. */}
      {Array.from(paragraphsOf(text).entries(), ([place, paragraph]) => (
        <p key={place} className="inspection-letter-paragraph">
          {paragraph}
        </p>
      ))}
    </div>
  );
}
