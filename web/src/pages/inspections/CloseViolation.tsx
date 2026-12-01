// The form that closes a violation (docs/specs/m4-7-1-inspections.md, "A
// violation"): as put right, by a later photograph of the home that shows
// it, or as withdrawn, with why. Which photograph shows it put right is
// the person's to judge: the chosen picture stands beside the picture of
// the last sighting, so that the two are compared before the press.
//
// The form is drawn by the violation's pane, which holds the button that
// opens it, and only while it is open: it keeps nothing once it is closed.
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { dayInWords } from "../../dates";
import { keyFor } from "../../idempotency";
import { CLOSE_REASON } from "../../states";
import { Picture } from "./Picture";
import type { FrameProps, LaterPhotograph, Violation } from "./reading";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type ClosePayload = components["schemas"]["CloseViolationPayload"];
type Reason = ClosePayload["reason"];

/** What the form says where no later photograph of the home can show the
 * violation put right: that reason is then not offered. */
export const NO_LATER_PHOTOGRAPH =
  "No later photograph of this home can show it put right.";

/**
 * The later photographs of the home that can show a violation put right,
 * the latest first as the reading gives them: every one, but for trash
 * containers only those taken neither on the pickup day nor on the day
 * before it, when containers may stand out.
 */
export function photographsThatCanShowIt(
  violation: Pick<Violation, "kind" | "later_photographs">,
): LaterPhotograph[] {
  return violation.kind === "trash_containers"
    ? violation.later_photographs.filter((photograph) => !photograph.pickup_day)
    : violation.later_photographs;
}

/**
 * The form itself: a reason, and for "put right" the photograph that
 * shows it, for "withdrawn" why. The command goes out under the key of
 * the user, the command and the violation, so that a second press of an
 * unchanged form replays. A closing as put right is sent with the chosen
 * photograph and an empty note, and a closing as withdrawn with no
 * photograph and what was typed, whatever was chosen before the reason
 * was changed.
 *
 * When the violation is closed the form closes, what waits is said to
 * have changed, and the page's reading, the pane and the list are asked
 * again. When the command is refused the form stays and says why. With no
 * answer the readings are asked again before anything more can be sent.
 */
export function CloseForm({
  violation,
  userId,
  form,
  readAgain,
  waitingChanged,
  onRead,
  onClose,
}: {
  violation: Violation;
  userId: string;
  form: RefObject<HTMLFormElement | null>;
  readAgain: FrameProps["readAgain"];
  waitingChanged: FrameProps["waitingChanged"];
  /** Asks the pane's reading and the list again. */
  onRead: () => Promise<void>;
  onClose: () => void;
}) {
  const [reason, setReason] = useState<Reason | "">("");
  const [photographId, setPhotographId] = useState("");
  const [why, setWhy] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const later = photographsThatCanShowIt(violation);
  // While a proposal to close the violation that rests on the agent's
  // readings waits, "Put right" is not offered here: that closing is
  // decided by the proposal's own two buttons.
  const proposed = violation.closing_proposals.some(
    (proposal) => proposal.from_readings,
  );
  const chosen = later.find((photograph) => photograph.id === photographId);
  // The sighting the later picture is compared with: the latest, which is
  // the last as the reading orders them.
  const lastSeen = violation.sightings.at(-1);

  /** The payload the form holds; null while what its reason needs is
   * missing. */
  function payload(): ClosePayload | null {
    // A closing by hand rests on no reading of the agent's: it is the
    // person's own judgement of the photograph they chose.
    if (reason === "cured") {
      return chosen === undefined || proposed
        ? null
        : {
            violation_id: violation.id,
            reason,
            photograph_id: chosen.id,
            note: "",
            from_readings: false,
          };
    }
    if (reason === "withdrawn") {
      return why === ""
        ? null
        : {
            violation_id: violation.id,
            reason,
            photograph_id: null,
            note: why,
            from_readings: false,
          };
    }
    return null;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const held = payload();
    // No reason, no photograph or no word of why: nothing is sent.
    if (busy || held === null) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      { userId, command: "close_violation", rowId: violation.id },
      held,
    );
    const answer = await sent(
      api.POST("/api/commands/close_violation", {
        body: { idempotency_key: key, payload: held },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      waitingChanged();
      if (await readAgain()) {
        await onRead();
      }
      return;
    }
    if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer));
    } else if (await readAgain()) {
      await onRead();
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  /** One reason, as a button to choose it by. */
  function reasonChoice(value: Reason) {
    return (
      <label className="inspection-check">
        <input
          className="inspection-reason-choice"
          type="radio"
          name="inspection-close-reason"
          required
          value={value}
          checked={reason === value}
          onChange={() => {
            setReason(value);
            setMessage(null);
          }}
        />
        {CLOSE_REASON[value]}
      </label>
    );
  }

  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <div className="inspection-fields">
        <fieldset className="inspection-close-reason">
          <legend className="inspection-close-reason-name">Reason</legend>
          {/* Put right is offered only where a later photograph can show
              it, and not while a closing the agent proposed from its
              readings waits. */}
          {later.length > 0 && !proposed && reasonChoice("cured")}
          {reasonChoice("withdrawn")}
        </fieldset>
        {reason === "cured" && (
          <label>
            Photograph that shows it
            <select
              required
              value={photographId}
              onChange={(event) => {
                setPhotographId(event.target.value);
                setMessage(null);
              }}
            >
              <option value="">Choose a photograph</option>
              {/* In the reading's order: the latest first. */}
              {later.map((photograph) => (
                <option key={photograph.id} value={photograph.id}>
                  {dayInWords(photograph.walked_on)}
                </option>
              ))}
            </select>
          </label>
        )}
        {reason === "withdrawn" && (
          <label className="inspection-close-why-field">
            Why
            <textarea
              className="inspection-close-why"
              required
              rows={3}
              maxLength={300}
              value={why}
              onChange={(event) => {
                setWhy(event.target.value);
                setMessage(null);
              }}
            />
          </label>
        )}
      </div>
      {later.length === 0 && (
        <p className="inspection-note">{NO_LATER_PHOTOGRAPH}</p>
      )}
      {reason === "cured" && chosen !== undefined && lastSeen !== undefined && (
        <div className="inspection-compare">
          <figure className="inspection-compared">
            <figcaption className="inspection-compared-words">
              Last seen
            </figcaption>
            <Picture picture={lastSeen.photograph} home={violation.unit} />
          </figure>
          <figure className="inspection-compared">
            <figcaption className="inspection-compared-words">Later</figcaption>
            <Picture picture={chosen} home={violation.unit} />
          </figure>
        </div>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Close violation
        </button>
        <button type="button" disabled={busy} onClick={onClose}>
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </form>
  );
}
