// One photograph, open beside the list of its round
// (docs/specs/m4-7-1-inspections.md, "A photograph"): the picture, under
// it the home, the day walked and who added it and when, then its
// findings, each with its kind, what was seen, who recorded it and a link
// to its violation. A person who may act records a finding and withdraws
// the photograph through the forms their buttons open in place.
//
// The pane asks one reading, the photograph's own, afresh each time it is
// opened: a withdrawn photograph is shown to nobody, so nothing of one is
// kept once the pane is closed. The picture is drawn by `Picture` and by
// nothing else.
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { PHOTOGRAPH, pillClass, RULE_KIND, VIOLATION } from "../../states";
import { Time } from "../../times";
import { Picture } from "./Picture";
import { RecordFinding } from "./RecordFinding";
import {
  type FrameProps,
  type Photograph,
  rulesAddress,
  violationAddress,
} from "./reading";
import { WithdrawPhotograph } from "./WithdrawPhotograph";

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
  // taken back: a finding can be recorded for these and for no other.
  const offered = shown.rules.filter(
    (rule) =>
      !shown.findings.some(
        (finding) => finding.kind === rule.kind && !finding.taken_back,
      ),
  );

  /** The page's reading, the round's list, and then this photograph. */
  async function readAllAgain(): Promise<boolean> {
    const answered = await readAgain();
    await photograph.refetch();
    return answered;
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

      <h3 className="inspection-photograph-part">Findings</h3>
      {shown.findings.length === 0 ? (
        // No finding at all: the words of a photograph nobody recorded
        // one on.
        <p className={pillClass(PHOTOGRAPH.no_finding)}>
          {PHOTOGRAPH.no_finding.text}
        </p>
      ) : (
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
