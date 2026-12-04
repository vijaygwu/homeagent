// One violation, open beside the list of the violations
// (docs/specs/m4-7-1-inspections.md, "A violation", and
// docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages"): the
// kind and the home as its heading, its state, the rule as a letter would
// read it now, its sightings with the picture of the latest under them,
// its notices, each with the way to its letter, and its closing where it
// has one. A person who may act makes a notice or records a closing while
// the violation is not closed, each through a form its button opens in
// place.
//
// While a proposal to close it waits, the pane shows it for a person to
// approve or reject: for one that rests on the agent's readings, the
// sentence that says so and the picture of the last sighting beside the
// later one. Where a proposed finding of the violation's kind waits on a
// later photograph of the home, the pane says which, with the way to it,
// and a cure is offered for rejection alone: that finding is decided
// first.
//
// While a proposal of its next notice waits
// (docs/specs/s3-a-violation-followed.md, "What a person sees"), the pane
// shows it under the proposed closings, with the letter as it would be
// made, for a person to approve or reject, also where the violation is
// closed: a proposal that waits must be decided somewhere.
//
// The pane asks one reading, the violation's own, which the view of a
// letter asks too. Everything a person typed or a proposal holds, an
// observation, a note and a letter, is shown as text.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { CLOSE_REASON, pillClass, RULE_KIND, VIOLATION } from "../../states";
import { Time } from "../../times";
import { CloseForm } from "./CloseViolation";
import { Decide } from "./Decide";
import { useKeyboardPlace } from "./forms";
import { LetterText } from "./LetterText";
import { NoticeForm } from "./MakeNotice";
import { Picture } from "./Picture";
import { RuleText } from "./Rules";
import {
  type FrameProps,
  letterAddress,
  type ProposedClosing,
  type ProposedNotice,
  roundAddress,
  type Violation,
} from "./reading";
import { NO_LONGER, refusalWords } from "./refusals";

/** What the pane says of a proposal to close the violation that rests on
 * the agent's readings of the home's later photographs. */
export const PROPOSED_FROM_READINGS =
  "The Inspection agent read the later photograph and found nothing of this kind. It proposes closing this as put right.";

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
 * and **Record a closing**, and in their place the form of the one that
 * was pressed. One form is open at a time. The keyboard's place goes to a
 * form's first field when it opens and to its own button when it closes.
 * The second button has words of its own, so that the pane's link
 * **Close**, which leads back to the list, is the one thing of that name
 * (inspection rule 17).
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
        Record a closing
      </button>
    </div>
  );
}

/**
 * One proposal to close the violation that waits, under its heading: for
 * one that rests on the agent's readings, the sentence that says so; for
 * any other, its reason, its note and who proposed it; the picture of the
 * last sighting and the photograph the proposal names side by side under
 * "Last seen" and "Later", where it names one; and **Approve** and
 * **Reject** for a person who may act. A cure is not offered for approval
 * while a proposed finding of the violation's kind waits on a later
 * photograph.
 */
function ProposedClosingOf({
  violation,
  proposal,
  userId,
  mayAct,
  readAgain,
  onDecided,
}: {
  violation: Violation;
  proposal: ProposedClosing;
  userId: string;
  mayAct: boolean;
  readAgain: () => Promise<boolean>;
  onDecided: () => Promise<void>;
}) {
  // The sighting the later picture is compared with: the latest, which is
  // the last as the reading orders them.
  const lastSeen = violation.sightings.at(-1);
  return (
    <>
      <h3 className="inspection-violation-part">Proposed closing</h3>
      <div className="inspection-proposed-closing">
        {proposal.from_readings ? (
          <p className="inspection-proposed-words">{PROPOSED_FROM_READINGS}</p>
        ) : (
          <>
            <p className="inspection-closing-reason">
              {CLOSE_REASON[proposal.reason]}
            </p>
            {proposal.note !== "" && (
              <p className="inspection-closing-note">{proposal.note}</p>
            )}
            <p className="inspection-closing-by">
              Proposed by {proposal.proposed_by}
            </p>
          </>
        )}
        {proposal.photograph !== null && lastSeen !== undefined && (
          <div className="inspection-compare inspection-compare-proposed">
            <figure className="inspection-compared">
              <figcaption className="inspection-compared-words">
                Last seen
              </figcaption>
              <Picture picture={lastSeen.photograph} home={violation.unit} />
            </figure>
            <figure className="inspection-compared">
              <figcaption className="inspection-compared-words">
                Later
              </figcaption>
              <Picture picture={proposal.photograph} home={violation.unit} />
            </figure>
          </div>
        )}
        {mayAct && (
          <Decide
            userId={userId}
            proposalId={proposal.proposal_id}
            // A cure waits for the finding proposed on a later photograph
            // to be decided: until then it can only be rejected.
            mayApprove={
              !(
                proposal.reason === "cured" &&
                violation.finding_waits_on !== null
              )
            }
            readAgain={readAgain}
            onDecided={onDecided}
          />
        )}
      </div>
    </>
  );
}

/**
 * One proposal of the violation's next notice that waits, under its
 * heading: who proposed it, with the notice's number and its two days in
 * words; the letter as it would be made for those days as things stand,
 * as text, under "The letter"; the picture that letter is made with,
 * under "Last seen"; and **Approve** and **Reject** for a person who may
 * act.
 *
 * Where the reading says that the command would refuse the approval, the
 * refusal's words stand above the buttons, under them that the proposal
 * can only be rejected, and **Approve** is not offered: a person approves
 * the letter they read, and a letter that would be another by then can
 * only be rejected. Where the command would make no notice at all, the
 * reading holds no number, no letter and no picture, and the sentence
 * says "a notice".
 */
function ProposedNoticeOf({
  violation,
  proposal,
  userId,
  mayAct,
  readAgain,
  onDecided,
}: {
  violation: Violation;
  proposal: ProposedNotice;
  userId: string;
  mayAct: boolean;
  readAgain: () => Promise<boolean>;
  onDecided: () => Promise<void>;
}) {
  return (
    <>
      <h3 className="inspection-violation-part">Proposed notice</h3>
      <div className="inspection-proposed-notice">
        <p className="inspection-proposed-words">
          Proposed by {proposal.proposed_by}:{" "}
          {proposal.number === null ? "a notice" : `notice ${proposal.number}`},
          dated {dayInWords(proposal.notice_date)}, to put right by{" "}
          {dayInWords(proposal.cure_by)}.
        </p>
        {proposal.letter !== null && (
          <figure className="inspection-compared">
            <figcaption className="inspection-compared-words">
              The letter
            </figcaption>
            <LetterText text={proposal.letter} />
          </figure>
        )}
        {proposal.photograph !== null && (
          <figure className="inspection-compared">
            <figcaption className="inspection-compared-words">
              Last seen
            </figcaption>
            <Picture picture={proposal.photograph} home={violation.unit} />
          </figure>
        )}
        {proposal.refusal !== null && (
          <>
            {/* What the command would say of an approval, in the page's own
                words: the reading's code is one the command refuses with. */}
            <p className="inspection-proposed-words">
              {refusalWords({ status: 409, code: proposal.refusal })}
            </p>
            <p className="inspection-proposed-words">{NO_LONGER}</p>
          </>
        )}
        {mayAct && (
          <Decide
            // The buttons begin anew when the reading comes to say that the
            // command would refuse, or no longer says so: what an earlier
            // press was answered is then the reading's to say, once.
            key={proposal.refusal === null ? "to-decide" : "to-reject"}
            userId={userId}
            proposalId={proposal.proposal_id}
            mayApprove={proposal.refusal === null}
            readAgain={readAgain}
            onDecided={onDecided}
          />
        )}
      </div>
    </>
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

  /** The page's reading and then the pane and the list: after a call of
   * a proposal's two buttons that had no answer. It gives whether the
   * page's reading was answered. */
  async function readAllAgain(): Promise<boolean> {
    const answered = await readAgain();
    if (answered) {
      await readBoth();
    }
    return answered;
  }

  /** Once a proposal was approved or rejected: what waits has changed,
   * and the readings are asked again. */
  async function decided(): Promise<void> {
    waitingChanged();
    await readAllAgain();
  }
  // The later photograph of the home on which a proposed finding of this
  // kind waits, to be decided first; none once the violation is closed.
  const waitsOn = held.closing === null ? held.finding_waits_on : null;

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

      {/* A proposed finding of this kind on a later photograph of the
          home is decided first: the pane says which, with the way to it. */}
      {waitsOn !== null && (
        <p className="inspection-violation-waits">
          A proposed finding of this kind waits on the photograph of{" "}
          <Link
            to={roundAddress(associationId, waitsOn.round_id, {
              photograph: waitsOn.id,
            })}
          >
            {dayInWords(waitsOn.walked_on)}
          </Link>
          . Decide it first.
        </p>
      )}
      {/* The proposals to close the violation that wait, whoever made
          them, in the reading's order. */}
      {held.closing === null &&
        held.closing_proposals.map((proposal) => (
          <ProposedClosingOf
            key={proposal.proposal_id}
            violation={held}
            proposal={proposal}
            userId={user?.id ?? ""}
            mayAct={mayAct}
            readAgain={readAllAgain}
            onDecided={decided}
          />
        ))}
      {/* The proposals of the next notice that wait, whoever made them, in
          the reading's order: also where the violation is closed, since a
          proposal that waits must be decided somewhere. */}
      {held.notice_proposals.map((proposal) => (
        <ProposedNoticeOf
          key={proposal.proposal_id}
          violation={held}
          proposal={proposal}
          userId={user?.id ?? ""}
          mayAct={mayAct}
          readAgain={readAllAgain}
          onDecided={decided}
        />
      ))}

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
