// The day to decide by, of a request that waits
// (docs/specs/m2-3-architectural-requests.md, "The day to decide by"): the
// day that stands, with who recorded it and when, or that none is recorded
// and where to find the limit; and the one field a person records it with.
//
// Nothing here works a day out: a person reads the limit and counts, or the
// card "Found in the documents" proposes one. A day that has passed is
// marked and says nothing of what was decided.
import { type FormEvent, type ReactNode, useEffect, useRef } from "react";
import { dayInWords } from "../../dates";
import { dueState, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { today } from "../../today";
import type { Detail } from "./reading";
import { NO_DAY_RECORDED } from "./words";

type Props = {
  request: Detail;
  /** Whether the person may record a day. */
  mayAct: boolean;
  /** Whether a proposed day waits, which the card above asks about: the
   * form then opens only when it is asked for. */
  proposed: boolean;
  /** Whether the form that changes a day is open. */
  open: boolean;
  onOpen: (open: boolean) => void;
  /** What the field holds, which the pane keeps. */
  day: string;
  onDay: (day: string) => void;
  /** Nothing may be sent just now. */
  blocked: boolean;
  onRecord: () => void;
  /** Leads to what the documents say. */
  toDocuments: (words: string) => ReactNode;
  /** What the last press here came to. */
  notice: ReactNode;
};

export function DecideBy({
  request,
  mayAct,
  proposed,
  open,
  onOpen,
  day,
  onDay,
  blocked,
  onRecord,
  toDocuments,
  notice,
}: Props) {
  const field = useRef<HTMLInputElement>(null);
  const change = useRef<HTMLButtonElement>(null);
  const record = request.decide_by_record;
  // A request with no day has the form at once, one field and one press,
  // unless a proposed day waits: the page has one form for a day.
  const hasForm = mayAct && (open || (record === null && !proposed));
  // The keyboard's place goes to the field when a person opens the form,
  // and to the button when it closes.
  const hadForm = useRef(false);
  useEffect(() => {
    if (open) {
      field.current?.focus();
    } else if (hadForm.current && !hasForm) {
      change.current?.focus();
    }
    hadForm.current = hasForm;
  }, [open, hasForm]);

  const mark = dueState(record?.day, today(), true);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (day === "") {
      field.current?.focus();
      return;
    }
    onRecord();
  }

  return (
    <section className="architectural-part architectural-day">
      <h3 className="architectural-title">Decide by</h3>
      {record === null ? (
        <>
          <p className="architectural-line">{NO_DAY_RECORDED}</p>
          <p className="architectural-line">
            {toDocuments("Find the time limit")}
          </p>
        </>
      ) : (
        <>
          <p className="architectural-line">
            <span className="architectural-day-stands">
              {dayInWords(record.day)}
            </span>{" "}
            {mark !== null && (
              <span className={pillClass(mark)}>{mark.text}</span>
            )}
          </p>
          <p className="architectural-by">
            Recorded by {record.by}
            {BETWEEN}
            <Time value={record.at} />
          </p>
        </>
      )}
      {hasForm && (
        <form className="architectural-day-form" onSubmit={submit}>
          <label>
            Day to decide by
            <input
              ref={field}
              type="date"
              required
              readOnly={blocked}
              value={day}
              onChange={(event) => onDay(event.target.value)}
            />
          </label>
          <button type="submit" disabled={blocked}>
            Record the day
          </button>
          {(record !== null || proposed) && (
            <button
              type="button"
              className="quiet"
              disabled={blocked}
              onClick={() => onOpen(false)}
            >
              Cancel
            </button>
          )}
        </form>
      )}
      {mayAct && !hasForm && record !== null && (
        <button
          type="button"
          className="architectural-change"
          ref={change}
          onClick={() => onOpen(true)}
        >
          Change the day
        </button>
      )}
      {notice}
    </section>
  );
}
