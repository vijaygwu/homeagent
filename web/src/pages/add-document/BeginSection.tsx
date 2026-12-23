// Begins a section at a line of a text
// (docs/specs/m5-1-association-onboarding.md, "The two forms"): the person
// chooses the line and gives the number and the heading. It makes a section
// of text that stands in none, and splits one that is a section already.
// Nothing is sent.
import { useEffect, useId, useRef, useState } from "react";
import { beginningOf } from "./draft";

/** How much of a line a choice shows. */
const LINE_SHOWN = 80;

type Props = {
  text: string;
  /** What the button that does it says. */
  label: string;
  /** Where the choice starts, from 0. A section is split under its first
   * line, and text in no section can begin one at its own. */
  from: number;
  /** The line that is chosen first, where it is not the first there is: one
   * that looks like a title, which is offered as the heading. */
  chosen?: number | null;
  onBegin: (at: number, given: { number: string; heading: string }) => void;
  onCancel: () => void;
};

/** What a line says of the section it begins. A title with no number is a
 * heading whole. */
function givenBy(line: string, isTitle: boolean) {
  const found = beginningOf(line);
  return isTitle && found.number === "" ? { ...found, heading: line } : found;
}

export function BeginSection({
  text,
  label,
  from,
  chosen = null,
  onBegin,
  onCancel,
}: Props) {
  const name = useId();
  const first = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const lines = text
    .split("\n")
    .map((line, at) => ({ line: line.trim(), at }))
    .filter(({ line, at }) => line !== "" && at >= from);
  const start = lines.find((one) => one.at === chosen) ?? lines[0];
  const [at, setAt] = useState(start?.at ?? 0);
  const [given, setGiven] = useState(() =>
    givenBy(start?.line ?? "", start?.at === chosen),
  );

  function choose(to: number) {
    setAt(to);
    // The line's own number and heading, where it has them.
    setGiven(
      givenBy(lines.find((one) => one.at === to)?.line ?? "", to === chosen),
    );
  }

  return (
    <div className="add-document-begin">
      <label htmlFor={`${name}-line`}>It begins at the line</label>
      <select
        className="add-document-field"
        id={`${name}-line`}
        ref={first}
        value={at}
        onChange={(event) => choose(Number(event.target.value))}
      >
        {lines.map((one) => (
          <option key={one.at} value={one.at}>
            {one.line.length > LINE_SHOWN
              ? `${one.line.slice(0, LINE_SHOWN)}…`
              : one.line}
          </option>
        ))}
      </select>
      <label htmlFor={`${name}-number`}>Its number</label>
      <input
        className="add-document-field"
        id={`${name}-number`}
        type="text"
        value={given.number}
        onChange={(event) => setGiven({ ...given, number: event.target.value })}
      />
      <label htmlFor={`${name}-heading`}>Its heading</label>
      <input
        className="add-document-field"
        id={`${name}-heading`}
        type="text"
        value={given.heading}
        onChange={(event) =>
          setGiven({ ...given, heading: event.target.value })
        }
      />
      <div className="form-buttons">
        <button type="button" onClick={() => onBegin(at, given)}>
          {label}
        </button>
        <button type="button" className="quiet" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
