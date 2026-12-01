// One photograph, open beside the list of its round
// (docs/specs/m4-7-1-inspections.md, "A photograph", and
// docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages"): the
// picture, under it the home, the day walked and who added it and when;
// then what the agent made of it, with the rule lines it was read
// against, and each finding proposed on it, with the rule's own text,
// for a person to approve or reject beside the picture; then its
// findings, under the words of its state, each with its kind, what was
// seen, who recorded it and a link to its violation. A person who may act
// marks the photograph as looked at, records a finding and withdraws the
// photograph through the forms their buttons open in place.
//
// What the agent read is the agent's record, and is shown as the agent's:
// a reading that found nothing is never shown as a person's look. Who
// found nothing is said in words, and a photograph on which a finding was
// once recorded and taken back says so before anything else.
//
// The pane asks one reading, the photograph's own, afresh each time it is
// opened: a withdrawn photograph is shown to nobody, so nothing of one is
// kept once the pane is closed. The picture is drawn by `Picture` and by
// nothing else. Everything the server sends of a reading, a proposal and
// a look is shown as text.
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { PHOTOGRAPH, pillClass, RULE_KIND, VIOLATION } from "../../states";
import { Time } from "../../times";
import { ReadingOf } from "./AgentReading";
import { Decide } from "./Decide";
import { MarkLookedAt } from "./MarkLookedAt";
import { Picture } from "./Picture";
import { RecordFinding } from "./RecordFinding";
import { RuleText } from "./Rules";
import {
  type FrameProps,
  type Photograph,
  rulesAddress,
  violationAddress,
} from "./reading";
import { WithdrawPhotograph } from "./WithdrawPhotograph";

/** What the pane says, before anything else, of a photograph that holds
 * a finding that was taken back: it is never shown as one the agent read
 * clean. */
export const TAKEN_BACK = "A finding was recorded here and taken back.";

/** What stands before the sentence of a proposed finding, on a line of
 * its own: the sentence follows the rule's own text, and without these
 * words it reads as the rule's last sentence. A finding a person
 * recorded has no such line. */
export const AGENTS_OBSERVATION = "The agent's observation:";

/** What the view of a round hands the pane. */
export type PhotographPaneProps = Pick<
  FrameProps,
  "associationId" | "reading" | "user" | "mayAct" | "waitingChanged"
> & {
  /** The round the address names: a photograph of another is not shown. */
  roundId: string;
  /** The photograph the address names. */
  photographId: string;
  /** Asks the page's reading and the round's list again, and gives
   * whether the page's reading was answered. */
  readAgain: () => Promise<boolean>;
  /** Closes the pane: the address loses its photograph. */
  onClose: () => void;
};

export function PhotographPane({
  associationId,
  reading,
  user,
  mayAct,
  waitingChanged,
  roundId,
  photographId,
  readAgain,
  onClose,
}: PhotographPaneProps) {
  const photograph = useQuery({
    queryKey: ["inspection-photograph", photographId],
    // Nothing of a photograph is kept once its pane is closed.
    gcTime: 0,
    queryFn: async (): Promise<Photograph | null> => {
      const { data, response } = await api.GET(
        "/api/inspection-photographs/{photograph_id}",
        { params: { path: { photograph_id: photographId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: the photograph was withdrawn, is no photograph
        // of the company, or the address holds no id at all.
        return null;
      }
      throw new Error(`GET inspection photograph answered ${response.status}`);
    },
  });

  if (photograph.isPending) {
    return <p className="status">Loading the photograph…</p>;
  }
  // A reading that failed is shown as that, also where an earlier one was
  // answered: the pane is asked again after a command.
  if (photograph.isError) {
    return (
      <p className="error" role="alert">
        Could not load the photograph.{" "}
        <button type="button" onClick={() => photograph.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  const shown = photograph.data;
  if (shown === null || shown.round.id !== roundId) {
    return (
      <p className="status">
        This photograph was withdrawn or is not in this round.
      </p>
    );
  }

  // The rule lines in force whose kind holds no finding here that was not
  // taken back, and on which no proposed finding of that kind waits: a
  // finding can be recorded by hand for these and for no other. A kind
  // whose proposal waits is decided first, by its two buttons.
  const offered = shown.rules.filter(
    (rule) =>
      !shown.findings.some(
        (finding) => finding.kind === rule.kind && !finding.taken_back,
      ) && !shown.proposals.some((proposal) => proposal.kind === rule.kind),
  );
  const state = PHOTOGRAPH[shown.state];
  // Whether a finding of the photograph was taken back.
  const takenBack = shown.findings.some((finding) => finding.taken_back);
  // Who rejected a proposed finding here: each person once, in the order
  // the reading gives the rejections.
  const rejectedBy = [
    ...new Set(shown.rejected.map((rejection) => rejection.rejected_by)),
  ];

  /** The page's reading, the round's list, and then this photograph. */
  async function readAllAgain(): Promise<boolean> {
    const answered = await readAgain();
    await photograph.refetch();
    return answered;
  }

  /** Once a proposal was approved or rejected: the readings are asked
   * again, and what waits has changed. */
  async function decided(): Promise<void> {
    await readAllAgain();
    waitingChanged();
  }

  /** Once the photograph was withdrawn: the pane closes first, so that
   * the withdrawn photograph is not asked for again, and then the page's
   * reading and the round's list are. */
  async function withdrawn(): Promise<void> {
    onClose();
    await readAgain();
  }

  return (
    <div className="inspection-photograph">
      <Picture
        picture={{
          id: shown.id,
          width: shown.width,
          height: shown.height,
          walked_on: shown.round.walked_on,
        }}
        home={shown.unit}
      />
      <h3 className="inspection-photograph-home">
        {shown.unit.label}, {shown.unit.street}
      </h3>
      <p className="inspection-photograph-fact">
        Walked on {dayInWords(shown.round.walked_on)}
      </p>
      <p className="inspection-photograph-fact">
        Added by {shown.added_by} on <Time value={shown.added_at} />
      </p>

      {/* Before the agent's reading: that something was once found here. */}
      {takenBack && <p className="inspection-photograph-said">{TAKEN_BACK}</p>}
      {/* What the agent made of the photograph, and what it was read
          against. */}
      {shown.reading !== null && <ReadingOf reading={shown.reading} />}
      {/* Each finding proposed on it that waits: its kind, the text of
          that kind's rule, what the proposer saw, under words that say
          whose sentence it is, in the type of "Read against:", and the two
          buttons for a person who may record. */}
      {shown.proposals.map((proposal) => {
        const rule = shown.rules.find((one) => one.kind === proposal.kind);
        return (
          <div key={proposal.proposal_id} className="inspection-proposal">
            <p className="inspection-finding-kind">
              {RULE_KIND[proposal.kind].name}
            </p>
            {rule !== undefined && (
              <RuleText associationId={associationId} rule={rule} />
            )}
            <p className="inspection-reading-against">{AGENTS_OBSERVATION}</p>
            <p className="inspection-finding-seen">{proposal.observation}</p>
            <p className="inspection-finding-by">
              Proposed by {proposal.proposed_by}
            </p>
            {mayAct && (
              <Decide
                userId={user?.id ?? ""}
                proposalId={proposal.proposal_id}
                readAgain={readAllAgain}
                onDecided={decided}
              />
            )}
          </div>
        );
      })}
      {mayAct &&
        shown.look === null &&
        (shown.state === "needs_person" || shown.state === "not_read") && (
          <MarkLookedAt
            userId={user?.id ?? ""}
            photographId={shown.id}
            readAgain={readAllAgain}
            waitingChanged={waitingChanged}
          />
        )}

      <h3 className="inspection-photograph-part">Findings</h3>
      {/* The words of the photograph's state, and under them who found
          nothing: a person who looked, and a person who rejected a
          proposed finding. */}
      <p className="inspection-photograph-state">
        <span className={pillClass(state)}>{state.text}</span>
      </p>
      {shown.look !== null && (
        <>
          <p className="inspection-photograph-said">
            Looked at by {shown.look.by}
          </p>
          {shown.look.note !== "" && (
            <p className="inspection-look-note">{shown.look.note}</p>
          )}
        </>
      )}
      {rejectedBy.map((label) => (
        <p key={label} className="inspection-photograph-said">
          A proposed finding was rejected by {label}
        </p>
      ))}
      {shown.findings.length > 0 && (
        <ul className="inspection-findings">
          {shown.findings.map((finding) => (
            <li key={finding.id} className="inspection-finding">
              <p className="inspection-finding-kind">
                {RULE_KIND[finding.kind].name}
                {/* A finding that was taken back stays, and says so. */}
                {finding.taken_back && (
                  <>
                    {" "}
                    <span className={pillClass(VIOLATION.withdrawn)}>
                      {VIOLATION.withdrawn.text}
                    </span>
                  </>
                )}
              </p>
              <p className="inspection-finding-seen">{finding.observation}</p>
              <p className="inspection-finding-by">
                Recorded by {finding.recorded_by}
              </p>
              <p className="inspection-finding-violation">
                <Link
                  to={violationAddress(associationId, finding.violation_id)}
                >
                  Violation
                </Link>
              </p>
            </li>
          ))}
        </ul>
      )}

      {shown.rules.length === 0 && (
        <p className="inspection-note">
          No rule is recorded for this association. A finding needs one.{" "}
          <Link to={rulesAddress(associationId)}>Rules</Link>
        </p>
      )}
      {mayAct && offered.length > 0 && (
        <RecordFinding
          associationId={associationId}
          userId={user?.id ?? ""}
          photograph={shown}
          offered={offered}
          readAgain={readAllAgain}
          waitingChanged={waitingChanged}
        />
      )}
      {mayAct && reading.uploads && shown.may_withdraw && (
        <WithdrawPhotograph
          userId={user?.id ?? ""}
          photographId={shown.id}
          readAgain={readAllAgain}
          onWithdrawn={withdrawn}
        />
      )}
    </div>
  );
}
