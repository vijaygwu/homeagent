// One violation, open beside the list of the violations
// (docs/specs/m4-7-1-inspections.md, "A violation"): the kind and the home
// as its heading, its state, the rule as a letter would read it now, its
// sightings with the picture of the latest under them, its notices, each
// with the way to its letter, and its closing where it has one. A person
// who may act makes a notice or closes the violation while it is not
// closed, each through a form its button opens in place.
//
// The pane asks one reading, the violation's own, which the view of a
// letter asks too. Everything a person typed, an observation and a
// closing's note, is shown as text.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { CLOSE_REASON, pillClass, RULE_KIND, VIOLATION } from "../../states";
import { Time } from "../../times";
import { CloseForm } from "./CloseViolation";
import { useKeyboardPlace } from "./forms";
import { NoticeForm } from "./MakeNotice";
import { Picture } from "./Picture";
import { RuleText } from "./Rules";
import {
  type FrameProps,
  letterAddress,
  roundAddress,
  type Violation,
} from "./reading";

/** What stands in the place of a violation the reading does not hold. */
export const VIOLATION_NOT_FOUND = "This violation was not found.";

/**
 * The reading of one violation, for the pane and for a letter: the
 * violation, or null where no violation of the company has that id, where
 * the address holds no id at all, and where the violation is another
 * association's than the address names. Any other answer is a failure.
 */
export function useViolation(associationId: string, violationId: string) {
  return useQuery({
    queryKey: ["violation", associationId, violationId],
    queryFn: async (): Promise<Violation | null> => {
      const { data, response } = await api.GET(
        "/api/violations/{violation_id}",
        { params: { path: { violation_id: violationId } } },
      );
      if (data) {
        // A violation is not shown under another association's address.
        return data.association_id === associationId ? data : null;
      }
      if (response.status === 404 || response.status === 422) {
        return null;
      }
      throw new Error(`GET violation answered ${response.status}`);
    },
  });
}

/** What the pane is handed: what the frame hands every view, the
 * violation the address names, and a way to ask the list again. */
export type ViolationPaneProps = FrameProps & {
  violationId: string;
  /** Asks the list of the violations again, after a command. */
  listAgain: () => Promise<void>;
};

/**
 * The two buttons of a violation that is not closed, **Make a notice**
 * and **Close**, and in their place the form of the one that was pressed.
 * One form is open at a time. The keyboard's place goes to a form's first
 * field when it opens and to its own button when it closes.
 */
function Acts({
  violation,
  userId,
  readAgain,
  waitingChanged,
  onRead,
}: {
  violation: Violation;
  userId: string;
  readAgain: FrameProps["readAgain"];
  waitingChanged: FrameProps["waitingChanged"];
  onRead: () => Promise<void>;
}) {
  const [open, setOpen] = useState<"notice" | "close" | null>(null);
  const notice = useKeyboardPlace(open === "notice");
  const closing = useKeyboardPlace(open === "close");

  if (open === "notice") {
    return (
      <NoticeForm
        violationId={violation.id}
        userId={userId}
        form={notice.form}
        readAgain={readAgain}
        waitingChanged={waitingChanged}
        onRead={onRead}
        onClose={() => setOpen(null)}
      />
    );
  }
  if (open === "close") {
    return (
      <CloseForm
        violation={violation}
        userId={userId}
        form={closing.form}
        readAgain={readAgain}
        waitingChanged={waitingChanged}
        onRead={onRead}
        onClose={() => setOpen(null)}
      />
    );
  }
  return (
    <div className="inspection-tools">
      <button
        type="button"
        ref={notice.opener}
        onClick={() => setOpen("notice")}
      >
        Make a notice
      </button>
      <button
        type="button"
        ref={closing.opener}
        onClick={() => setOpen("close")}
      >
        Close
      </button>
    </div>
  );
}

export function ViolationPane({
  associationId,
  violationId,
  user,
  mayAct,
  readAgain,
  waitingChanged,
  listAgain,
}: ViolationPaneProps) {
  const violation = useViolation(associationId, violationId);

  if (violation.isPending) {
    return <p className="status">Loading the violation…</p>;
  }
  // A reading that failed is shown as that, also where an earlier one was
  // answered: the pane is asked again after a command, and what it then
  // shows must not be what stood before.
  if (violation.isError) {
    return (
      <p className="error" role="alert">
        Could not load the violation.{" "}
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
  const state = VIOLATION[held.status];
  // The latest sighting is the last, as the reading orders them.
  const latest = held.sightings.at(-1);

  /** The pane and the list, asked again after a command. */
  async function readBoth() {
    await Promise.all([violation.refetch(), listAgain()]);
  }

  return (
    <div className="inspection-violation">
      <h2 className="inspection-violation-heading">
        {RULE_KIND[held.kind].name}, {held.unit.label}, {held.unit.street}
      </h2>
      <p className="inspection-violation-state">
        <span className={pillClass(state)}>{state.text}</span>
      </p>
      {held.rule !== null && (
        <RuleText associationId={associationId} rule={held.rule} />
      )}

      <h3 className="inspection-violation-part">Sightings</h3>
      <ol className="inspection-sightings">
        {/* In the reading's order: by the day of the round, then as they
            were recorded. */}
        {held.sightings.map((sighting) => (
          <li key={sighting.finding_id} className="inspection-sighting">
            <span className="inspection-sighting-day">
              {dayInWords(sighting.photograph.walked_on)}
            </span>
            <span className="inspection-sighting-observation">
              {sighting.observation}
            </span>
            <span className="inspection-sighting-by">
              Recorded by {sighting.recorded_by}
            </span>{" "}
            <Link
              to={roundAddress(associationId, sighting.photograph.round_id, {
                photograph: sighting.photograph.id,
              })}
            >
              Photograph
            </Link>
          </li>
        ))}
      </ol>
      {latest !== undefined && (
        <div className="inspection-violation-picture">
          <Picture picture={latest.photograph} home={held.unit} />
        </div>
      )}

      {held.notices.length > 0 && (
        <>
          <h3 className="inspection-violation-part">Notices</h3>
          <ol className="inspection-notices">
            {/* In the reading's order: by their numbers. */}
            {held.notices.map((notice) => (
              <li key={notice.id} className="inspection-notice">
                <span className="inspection-notice-line">
                  Notice {notice.number}, dated {dayInWords(notice.notice_date)}
                  , to put right by {dayInWords(notice.cure_by)}
                </span>{" "}
                <Link to={letterAddress(associationId, held.id, notice.number)}>
                  Open letter
                </Link>
              </li>
            ))}
          </ol>
        </>
      )}

      {held.closing !== null && (
        <>
          <h3 className="inspection-violation-part">Closing</h3>
          <div className="inspection-closing">
            <p className="inspection-closing-reason">
              {CLOSE_REASON[held.closing.reason]}
            </p>
            {held.closing.note !== "" && (
              <p className="inspection-closing-note">{held.closing.note}</p>
            )}
            <p className="inspection-closing-by">
              Closed by {held.closing.closed_by} on{" "}
              <Time value={held.closing.at} />
            </p>
            {held.closing.photograph !== null && (
              <p className="inspection-closing-photograph">
                <Link
                  to={roundAddress(
                    associationId,
                    held.closing.photograph.round_id,
                    { photograph: held.closing.photograph.id },
                  )}
                >
                  Photograph that shows it
                </Link>
              </p>
            )}
          </div>
        </>
      )}

      {/* The server decides who may carry a command out; this only chooses
          who is offered a button, and a closed violation offers none. */}
      {mayAct && held.closing === null && (
        <div className="inspection-violation-acts">
          <Acts
            violation={held}
            userId={user?.id ?? ""}
            readAgain={readAgain}
            waitingChanged={waitingChanged}
            onRead={readBoth}
          />
        </div>
      )}
    </div>
  );
}
