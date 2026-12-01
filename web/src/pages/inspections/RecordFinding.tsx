// The button **Record a finding** and its form, in the pane of a
// photograph (docs/specs/m4-7-1-inspections.md, "A photograph"): a person
// says what is seen on the photograph, of one kind of rule. The pane
// draws it for a person who may act, while a kind in force holds no
// finding on the photograph that was not taken back.
//
// Under the chosen kind stands the text of its rule as the photograph's
// reading gives it, so that the person holds the picture to the rule's
// own words: a finding needs a rule in force, and the rule is the cited
// section's text.
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { dayInWords } from "../../dates";
import { keyFor } from "../../idempotency";
import { RULE_KIND, weekdayInWords } from "../../states";
import { useKeyboardPlace } from "./forms";
import { RuleText } from "./Rules";
import type { Photograph, Rule } from "./reading";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";
import { weekdayOf } from "./weekday";

type FindingPayload = components["schemas"]["RecordInspectionFindingPayload"];

// The most characters of what is seen, and the least is one.
const MOST_CHARACTERS = 300;

/** What the button and its form are handed by the pane. */
type Props = {
  associationId: string;
  /** Who is signed in; an empty text where nobody is. */
  userId: string;
  /** The photograph the finding is recorded on, as its reading gave it. */
  photograph: Photograph;
  /** The rule lines in force whose kind holds no finding on the
   * photograph that was not taken back: the kinds the form offers. */
  offered: Rule[];
  /** Asks the page's reading, the round's list and the photograph again,
   * and gives whether the page's reading was answered. */
  readAgain: () => Promise<boolean>;
  /** Says that what waits has changed. */
  waitingChanged: () => void;
};

/**
 * The button and, in its place while it is open, the form. The keyboard's
 * place goes to the form's first field when it opens and to the button
 * when it closes, on Cancel and once the finding was recorded.
 */
export function RecordFinding(props: Props) {
  const [open, setOpen] = useState(false);
  const { form, opener } = useKeyboardPlace(open);

  if (!open) {
    return (
      <div className="inspection-tools">
        <button type="button" ref={opener} onClick={() => setOpen(true)}>
          Record a finding
        </button>
      </div>
    );
  }
  return <FindingForm {...props} form={form} onClose={() => setOpen(false)} />;
}

/**
 * The form itself, drawn only while it is open, so that it keeps nothing
 * once it is closed: **Kind**, the kinds offered and no other; under the
 * chosen kind the text of its rule, for trash containers the weekday they
 * are collected on beside the weekday the round was walked on, and, where
 * the home has an open violation of that kind, that the finding is added
 * to it; **What is seen**; **Record** and **Cancel**.
 *
 * The command goes out under the key of the user, the command and the
 * photograph with the number of findings it holds, so that a second press
 * of an unchanged form replays, and the same sentence typed again after a
 * finding was taken back is a new call.
 */
function FindingForm({
  associationId,
  userId,
  photograph,
  offered,
  readAgain,
  waitingChanged,
  form,
  onClose,
}: Props & {
  form: RefObject<HTMLFormElement | null>;
  onClose: () => void;
}) {
  const [kind, setKind] = useState("");
  const [seen, setSeen] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  // The rule of the chosen kind; none while no kind is chosen, and once
  // the kind is no longer offered.
  const chosen = offered.find((rule) => rule.kind === kind);
  // The home's violation of that kind that is not closed, if it has one.
  const standing =
    chosen === undefined
      ? undefined
      : photograph.open_violations.find(
          (violation) => violation.kind === chosen.kind,
        );
  // The weekday the containers are collected on and the weekday the round
  // was walked on, in words; an empty text for one that is not known.
  const collectedOn = weekdayInWords(chosen?.pickup_weekday);
  const walkedOn = weekdayInWords(weekdayOf(photograph.round.walked_on));

  async function submit(event: FormEvent) {
    event.preventDefault();
    // A form with no kind or with nothing seen sends nothing.
    if (busy || chosen === undefined || seen === "") {
      return;
    }
    const payload: FindingPayload = {
      photograph_id: photograph.id,
      kind: chosen.kind,
      observation: seen,
    };
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      {
        userId,
        command: "record_inspection_finding",
        // The photograph with the number of findings it holds: a finding
        // that was taken back stays, so the next one is another row.
        rowId: `${photograph.id}:${photograph.findings.length}`,
      },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/record_inspection_finding", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      await readAgain();
      waitingChanged();
      return;
    }
    if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer));
    } else if (await readAgain()) {
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <div className="inspection-fields">
        <label>
          Kind
          <select
            required
            value={chosen === undefined ? "" : chosen.kind}
            onChange={(event) => setKind(event.target.value)}
          >
            <option value="">Choose a kind</option>
            {offered.map((rule) => (
              <option key={rule.kind} value={rule.kind}>
                {RULE_KIND[rule.kind].name}
              </option>
            ))}
          </select>
        </label>
      </div>
      {chosen !== undefined && (
        <RuleText associationId={associationId} rule={chosen} />
      )}
      {chosen?.kind === "trash_containers" &&
        collectedOn !== "" &&
        walkedOn !== "" && (
          <p className="inspection-finding-pickup">
            Collected on {collectedOn}. This round was walked on a {walkedOn}.
          </p>
        )}
      {standing !== undefined && (
        <p className="inspection-finding-open">
          This home has an open violation for this kind, first seen on{" "}
          {dayInWords(standing.first_seen)}. The finding is added to it.
        </p>
      )}
      <label className="inspection-sentence">
        What is seen
        <textarea
          required
          maxLength={MOST_CHARACTERS}
          rows={3}
          value={seen}
          onChange={(event) => setSeen(event.target.value)}
        />
      </label>
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Record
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
