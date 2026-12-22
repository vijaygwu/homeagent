// What the owner reads under the state of a request to change the outside
// of a home (docs/specs/m2-3-architectural-requests.md, "What the owner
// sees"). The owner's page and the staff's form draw it with this one
// component, so that what a person reads before they record a decision is
// what the owner then reads, word for word. The state's own pill stands
// outside it: `OWN_CHANGE` of `states.ts` has its words and its colour.
//
// The reasons, the conditions and the section are shown as text. Nothing is
// set as HTML.
import type { components } from "./api/schema";
import { REPLACED } from "./assistantAnswer";
import { dayInWords } from "./dates";

type Request = components["schemas"]["PortalArchitecturalOut"];
type Decision = NonNullable<Request["decision"]>;

export type ChangeDecisionProps = {
  /** The state as the owner has it, or the outcome as the staff record it:
   * a request of which nothing was decided waits. */
  outcome: Request["state"] | "not_decided";
  /** Who decided: null where the staff ask for more or close. */
  decided_by: Decision["decided_by"];
  decided_on: Decision["decided_on"];
  /** The conditions, the reason or what is needed. */
  text: Decision["text"];
  section: Decision["section"];
  /** The names of the association and of the management company. */
  association: string;
  company: string;
  /** Where this is a correction that is shown as one: the day the record it
   * takes the place of was made. */
  corrects_shown_on?: Request["corrects_shown_on"];
};

/** The sentence of an outcome. What was typed stands under it. */
function sentence({
  outcome,
  decided_by,
  decided_on,
  association,
  company,
}: ChangeDecisionProps): string {
  const who =
    decided_by === "board"
      ? `The board of ${association}`
      : `The architectural committee of ${association}`;
  const day = decided_on === null ? "" : dayInWords(decided_on);
  switch (outcome) {
    case "approved":
      return `${who} approved this on ${day}.`;
    case "approved_with_conditions":
      return `${who} approved this on ${day}, with these conditions:`;
    case "denied":
      return `${who} denied this on ${day}:`;
    case "more_information":
      return `The staff of ${company} need more information before this can be decided:`;
    case "closed":
      return `The staff of ${company} closed this without a decision:`;
    case "waiting":
    case "not_decided":
      return "The decision will be shown here.";
  }
}

export function ChangeDecision(props: ChangeDecisionProps) {
  const { outcome, text, section, corrects_shown_on: corrects } = props;
  const waits = outcome === "waiting" || outcome === "not_decided";
  return (
    <div className="change-decision">
      {corrects && (
        <p className="change-decision-line">
          {waits
            ? `The decision shown here on ${dayInWords(corrects)} was recorded by mistake. Your request is with the staff again.`
            : `This corrects what was shown here on ${dayInWords(corrects)}.`}
        </p>
      )}
      <p className="change-decision-line">{sentence(props)}</p>
      {text && (
        <p className="change-decision-line change-decision-words">{text}</p>
      )}
      {section && (
        <>
          <p className="change-decision-line">
            This rests on {section.title}, section {section.section_number},{" "}
            {section.heading}.
          </p>
          {section.replaced && (
            <p className="change-decision-line change-decision-replaced">
              {REPLACED}
            </p>
          )}
          {section.section_text !== "" && (
            <details>
              <summary>Read the whole section</summary>
              <div className="change-decision-words">
                {section.section_text}
              </div>
            </details>
          )}
        </>
      )}
    </div>
  );
}
