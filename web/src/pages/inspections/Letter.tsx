// One letter: a notice of a violation, as it was made
// (docs/specs/m4-7-1-inspections.md, "A letter"). The frame draws this
// view at
// `/associations/:id/inspections/violations/:violationId/notices/:number`
// and hands it what `LetterProps` holds.
//
// The letter and its photograph are the stored notice's, read from the
// violation's own reading: the letter is shown as it was made, and is
// never made again for the page. The product sends nothing: a person
// prints the letter, and on paper it and its photograph stand alone, which
// the style sheet's block for paper holds.
import { LetterText } from "./LetterText";
import { Picture } from "./Picture";
import type { FrameProps } from "./reading";
import { useViolation, VIOLATION_NOT_FOUND } from "./ViolationPane";

/** What the frame hands the view of a letter: what every view is handed,
 * the violation the address names, and the notice's number as the address
 * writes it, which is a text and need not be a number. */
export type LetterProps = FrameProps & { violationId: string; number: string };

/** What stands in the place of a letter the violation has no notice of. */
export const NO_SUCH_NOTICE = "This violation has no such notice.";

export function Letter({ associationId, violationId, number }: LetterProps) {
  const violation = useViolation(associationId, violationId);

  if (violation.isPending) {
    return <p className="status">Loading the letter…</p>;
  }
  if (violation.isError) {
    return (
      <p className="error" role="alert">
        Could not load the letter.{" "}
        <button type="button" onClick={() => violation.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  const held = violation.data;
  if (held === null) {
    return <p className="status">{VIOLATION_NOT_FOUND}</p>;
  }
  // The notice of the number the address writes, as a text: an address
  // that writes anything else names none.
  const notice = held.notices.find((one) => String(one.number) === number);
  if (notice === undefined) {
    return <p className="status">{NO_SUCH_NOTICE}</p>;
  }
  return (
    <>
      <button
        type="button"
        className="inspection-letter-print"
        onClick={() => window.print()}
      >
        Print
      </button>
      <div className="inspection-letter">
        <LetterText text={notice.letter} />
        <div className="inspection-letter-picture">
          <Picture picture={notice.photograph} home={held.unit} />
        </div>
      </div>
    </>
  );
}
