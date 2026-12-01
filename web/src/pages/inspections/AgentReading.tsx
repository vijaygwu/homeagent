// The agent's reading of a photograph, in words
// (docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages"): what
// a round's list writes under a home and what a photograph's pane writes
// above its findings. A reading is the agent's record that it looked, kept
// apart from any person's word: it is shown as the agent's, and never as a
// person's look.
//
// How a reading ended is worded by the one table, `READING` of
// `web/src/states.ts`, which also says whether the digits the model read
// are shown: no line here writes how one ended by its name. The reason a
// reading holds, the digits the model read and the model's name are text
// the server stored, and are shown as text.
import { NUMBER_READ, READING, RULE_KIND, showsNumberRead } from "../../states";
import type { PhotographReading, RoundReading, RuleKind } from "./reading";

/** What every reading's line begins with. */
export const READ_BY = "Read by the Inspection agent";

/**
 * A reading in words, each part a block of its own: "Read by the
 * Inspection agent:" and what the table says of how it ended; under it
 * the stored reason of a reading that handed the photograph to a person;
 * and, where the number read is why, "Number read:" and the digits.
 */
export function ReadingWords({ reading }: { reading: RoundReading }) {
  return (
    <>
      <span className="inspection-reading-words">
        {READ_BY}: {READING[reading.disposition]}
      </span>
      {reading.reason !== null && (
        <span className="inspection-reading-reason">{reading.reason}</span>
      )}
      {showsNumberRead(reading.disposition) && reading.number_seen !== null && (
        <span className="inspection-reading-number">
          {NUMBER_READ} {reading.number_seen}
        </span>
      )}
    </>
  );
}

/** The sentence a pane writes of a kind whose rule line or words are not
 * the ones a reading was held against. */
function changedSince(kind: RuleKind): string {
  return `The rule for ${RULE_KIND[kind].name} has changed since.`;
}

/** The sentence a pane writes of a kind in force that a reading has no
 * row for. */
function recordedAfter(kind: RuleKind): string {
  return `The rule for ${RULE_KIND[kind].name} was recorded after this was read.`;
}

/**
 * A photograph's reading, as its pane shows it above the findings: the
 * reading in words; the model's name under it, small; "Read against:"
 * and, for each kind the reading was held against, the kind's name,
 * "section" and the section's number, with the sentence that the rule has
 * changed since where the line or its words are not the ones that stand;
 * and for each kind in force that the reading has no row for, the
 * sentence that its rule was recorded after this was read.
 */
export function ReadingOf({ reading }: { reading: PhotographReading }) {
  return (
    <div className="inspection-reading">
      <p className="inspection-reading-line">
        <ReadingWords reading={reading} />
      </p>
      <p className="inspection-reading-model">{reading.model}</p>
      {reading.rules.length > 0 && (
        <>
          <p className="inspection-reading-against">Read against:</p>
          <ul className="inspection-reading-rules">
            {/* In the reading's order: the order of the kinds. */}
            {reading.rules.map((rule) => (
              <li key={rule.kind} className="inspection-reading-rule">
                {RULE_KIND[rule.kind].name}, section {rule.section_number}
                {!rule.stands && (
                  <span className="inspection-reading-changed">
                    {changedSince(rule.kind)}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {reading.recorded_after.map((kind) => (
        <p key={kind} className="inspection-reading-changed">
          {recordedAfter(kind)}
        </p>
      ))}
    </div>
  );
}
