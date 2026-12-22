// The form that records what was decided, or a correction of what was
// recorded (docs/specs/m2-3-architectural-requests.md, "The form"): what was
// decided, and then the fields that go with that answer and no other. It
// sends nothing: "Continue" leads to what the owner will read.
//
// What is filled in is the pane's, so that it outlives this form.
import {
  type FormEvent,
  type ReactNode,
  type RefObject,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  type DecidedBy,
  hasText,
  isDecision,
  MAX_TEXT_LENGTH,
  type Outcome,
  type Values,
} from "./reading";
import {
  ANSWER,
  DECIDED_BY,
  READ_IN_THE_PORTAL,
  SECTION_NEEDED,
  sectionName,
  TEXT_LABEL,
  WAITS_AGAIN,
} from "./words";

const ANSWERS = Object.keys(ANSWER) as Outcome[];

type Props = {
  correction: boolean;
  /** Whether the keyboard starts at the text, which was filled in. */
  atText: boolean;
  values: Values;
  onValues: (values: Values) => void;
  /** The line that names the chosen section, where a choice puts the
   * keyboard. */
  sectionLine: RefObject<HTMLParagraphElement | null>;
  blocked: boolean;
  onContinue: () => void;
  onCancel: () => void;
  toDocuments: (words: string) => ReactNode;
  notice: ReactNode;
};

export function DecisionForm({
  correction,
  atText,
  values,
  onValues,
  sectionLine,
  blocked,
  onContinue,
  onCancel,
  toDocuments,
  notice,
}: Props) {
  const first = useRef<HTMLSelectElement>(null);
  const words = useRef<HTMLTextAreaElement>(null);
  // Continue was pressed with no section chosen.
  const [needsSection, setNeedsSection] = useState(false);
  // Where the keyboard starts is settled as the form is drawn first.
  const start = useRef(atText);
  useEffect(() => {
    ((start.current ? words.current : null) ?? first.current)?.focus();
  }, []);
  const { outcome, section } = values;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (outcome === "") {
      first.current?.focus();
      return;
    }
    if (isDecision(outcome) && section === null) {
      setNeedsSection(true);
      sectionLine.current?.focus();
      return;
    }
    if (hasText(outcome) && values.text.trim() === "") {
      words.current?.focus();
      return;
    }
    onContinue();
  }

  return (
    <form className="architectural-part architectural-form" onSubmit={submit}>
      <h3 className="architectural-title">
        {correction ? "Correct this" : "Record what was decided"}
      </h3>
      <label>
        What was decided?
        <select
          className="architectural-field"
          ref={first}
          required
          disabled={blocked}
          value={outcome}
          onChange={(event) =>
            onValues({ ...values, outcome: event.target.value as Outcome | "" })
          }
        >
          <option value="">Choose one</option>
          {ANSWERS.filter((one) => correction || one !== "not_decided").map(
            (one) => (
              <option key={one} value={one}>
                {ANSWER[one]}
              </option>
            ),
          )}
        </select>
      </label>
      {outcome !== "" && isDecision(outcome) && (
        <>
          <div className="architectural-pair">
            <label>
              Decided by
              <select
                className="architectural-field"
                required
                disabled={blocked}
                value={values.decidedBy}
                onChange={(event) =>
                  onValues({
                    ...values,
                    decidedBy: event.target.value as DecidedBy | "",
                  })
                }
              >
                <option value="">Choose one</option>
                {(Object.keys(DECIDED_BY) as DecidedBy[]).map((one) => (
                  <option key={one} value={one}>
                    {DECIDED_BY[one]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Decided on
              <input
                className="architectural-field"
                type="date"
                required
                readOnly={blocked}
                value={values.decidedOn}
                onChange={(event) =>
                  onValues({ ...values, decidedOn: event.target.value })
                }
              />
            </label>
          </div>
          <div className="architectural-section">
            <p className="architectural-section-name">Section</p>
            <p className="architectural-line" ref={sectionLine} tabIndex={-1}>
              {section === null ? (
                <>Choose one from {toDocuments("What the documents say")}.</>
              ) : (
                sectionName(section)
              )}
            </p>
            {needsSection && section === null && (
              <p className="error" role="alert">
                {SECTION_NEEDED}
              </p>
            )}
          </div>
        </>
      )}
      {outcome !== "" && hasText(outcome) && (
        <>
          <p className="architectural-by" id="architectural-note">
            {READ_IN_THE_PORTAL}
          </p>
          <label>
            {TEXT_LABEL[outcome]}
            <textarea
              className="architectural-field"
              ref={words}
              rows={5}
              required
              maxLength={MAX_TEXT_LENGTH}
              aria-describedby="architectural-note"
              readOnly={blocked}
              value={values.text}
              onChange={(event) =>
                onValues({ ...values, text: event.target.value })
              }
            />
          </label>
        </>
      )}
      {outcome === "not_decided" && (
        <p className="architectural-by">{WAITS_AGAIN}</p>
      )}
      {notice}
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          Continue
        </button>
        <button
          type="button"
          className="quiet"
          disabled={blocked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
