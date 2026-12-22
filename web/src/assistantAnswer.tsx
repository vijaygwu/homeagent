// An answer of the homeowner assistant, drawn from its stored parts
// (docs/specs/m4-3-homeowner-assistant.md, "What the owner sees"): the
// owner's page and the staff's draw it with this one component, so that a
// person approves what the owner will read.
//
// Everything here is the documents' own text or the account's own figures,
// shown as text. Nothing is set as HTML.
import type { components } from "./api/schema";
import { dayInWords } from "./dates";

type Schemas = components["schemas"];
export type AnswerPart =
  | Schemas["AnswerSectionPartOut"]
  | Schemas["AnswerFiguresPartOut"];

/** What a quoted section says whose place an amendment has taken since. */
export const REPLACED = "An amendment has replaced this section since.";

/** A section: where the words stand, the words, and the whole section to
 * open. */
function Section({ part }: { part: Schemas["AnswerSectionPartOut"] }) {
  return (
    <div className="assistant-answer-part">
      <p>
        {part.title}, section {part.section_number}, {part.heading}, says:
      </p>
      <blockquote className="assistant-answer-words">
        {part.quotation}
      </blockquote>
      {part.replaced && <p className="assistant-answer-replaced">{REPLACED}</p>}
      {part.section_text !== "" && (
        <details>
          <summary>Read the whole section</summary>
          <div className="assistant-answer-words">{part.section_text}</div>
        </details>
      )}
    </div>
  );
}

export function AssistantAnswer({
  parts,
  asOf,
}: {
  parts: AnswerPart[];
  /** The day the figures are of, or null where it is not known. */
  asOf: string | null;
}) {
  return (
    <div className="assistant-answer">
      {parts.map((part) =>
        part.kind === "section" ? (
          <Section
            key={`${part.title} ${part.section_number} ${part.quotation}`}
            part={part}
          />
        ) : (
          <div
            className="assistant-answer-part"
            key={part.figures.map((figure) => figure.name).join(" ")}
          >
            {part.figures.map((figure) => (
              <p key={figure.name}>
                {figure.text}: {figure.value}
              </p>
            ))}
            {asOf !== null && (
              <p className="assistant-answer-day">as of {dayInWords(asOf)}</p>
            )}
          </div>
        ),
      )}
    </div>
  );
}
