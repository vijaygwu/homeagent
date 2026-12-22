// The form that adds an association
// (docs/specs/m5-1-association-onboarding.md, "The two forms"), behind a
// button on the list of the associations, for an admin. All four fields are
// asked for, and none is filled in: the server would take January for a
// month that was not sent, and three of the four can never be changed.
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor, randomKey } from "../idempotency";
import { sentForGood } from "./add-document/calls";
import { MONTH_NUMBERS, monthName } from "./calendarMonths";
import { clean, NOT_ALLOWED, NOT_SAVED } from "./owner-emails/words";
import { US_STATES } from "./usStates";

type Payload = components["schemas"]["CreateAssociationPayload"];
type Kind = Payload["kind"];

export const ADD_AN_ASSOCIATION = "Add an association";
export const CANNOT_BE_CHANGED =
  "The kind, the state and the first month cannot be changed later.";
export const NAME_TAKEN =
  "An association with this name is recorded already. Give this one another name.";
export const NOT_KNOWN_IF_ADDED =
  "The result is not known. Press Add an association again: it is not added twice. Nothing here can be changed until then. Cancel reads the list first.";
export const LIST_NOT_READ =
  "The result is not known, and the list could not be read. Press Add an association again: it is not added twice.";
/** Said once the form was closed on a result that is not known. */
export function listedWords(name: string, listed: boolean): string {
  return listed
    ? `${name} is on the list.`
    : `${name} is not on the list. Reload the page and look once more before you add it again.`;
}
/** On a hosted copy, where nothing is taken away between two visitors. */
export const STAYS_FOR_THE_NEXT =
  "This is a shared demo. What you add stays for the next visitor.";

const KIND_NAMES: Record<Kind, string> = {
  hoa: "Homeowners association",
  condo: "Condominium association",
  townhome: "Townhome association",
};

/** The longest name the server takes. */
const MOST_NAME = 200;

type Props = {
  user: StaffUser;
  /** Whether this copy is a hosted demo, which others visit too. */
  shared: boolean;
  onAdded: (added: { id: string; name: string }) => void;
  /** Reads the list again, and gives its names, or null where it could not
   * be read. */
  onReadList: () => Promise<string[] | null>;
  /** `said` is what the list told, where it was read first. */
  onCancel: (said: string | null) => void;
};

export function AddAssociation({
  user,
  shared,
  onAdded,
  onReadList,
  onCancel,
}: Props) {
  // Names this form in the key of its command: a second press of the same
  // is the same call.
  const [form] = useState(() => randomKey());
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<Kind | "">("");
  const [state, setState] = useState("");
  const [month, setMonth] = useState("");
  const [said, setSaid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // After a press with no answer: nothing can be changed until the same
  // press was sent again, since another name would be another association.
  const [unknown, setUnknown] = useState(false);
  const held = busy || unknown;
  // The keyboard's place goes to the name once it can be typed in again.
  const [toName, setToName] = useState(false);
  useEffect(() => {
    if (toName && !busy) {
      first.current?.focus();
      setToName(false);
    }
  }, [toName, busy]);
  // Held beside the state: two presses can come before the page is drawn
  // again.
  const sending = useRef(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) {
      return;
    }
    if (clean(name) === "") {
      first.current?.focus();
      return;
    }
    if (kind === "" || state === "" || month === "") {
      return;
    }
    sending.current = true;
    setBusy(true);
    setSaid(null);
    const payload: Payload = {
      name: clean(name),
      kind,
      state,
      fiscal_year_start_month: Number(month),
    };
    const key = keyFor(
      { userId: user.id, command: "create_association", rowId: form },
      payload,
    );
    const answer = await sentForGood(
      api.POST("/api/commands/create_association", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      onAdded({ id: answer.result.association_id, name: payload.name });
      return;
    }
    // What was typed stays as it was.
    setUnknown(answer.kind === "unknown");
    if (answer.kind === "unknown") {
      setSaid(NOT_KNOWN_IF_ADDED);
    } else if (answer.refused.code === "duplicate") {
      setSaid(NAME_TAKEN);
      setToName(true);
    } else {
      setSaid(answer.refused.status === 403 ? NOT_ALLOWED : NOT_SAVED);
    }
    setBusy(false);
    sending.current = false;
  }

  /** Closes the form. Where the result of a press is not known the list is
   * read first, so that a second form is not begun beside an association
   * that was added, and the page says whether it is there. */
  async function cancel() {
    if (sending.current) {
      return;
    }
    if (unknown) {
      sending.current = true;
      setBusy(true);
      const names = await onReadList();
      setBusy(false);
      sending.current = false;
      if (names === null) {
        setSaid(LIST_NOT_READ);
        return;
      }
      onCancel(listedWords(clean(name), names.includes(clean(name))));
      return;
    }
    onCancel(null);
  }

  return (
    <form className="add-association" onSubmit={submit}>
      <h2>{ADD_AN_ASSOCIATION}</h2>
      <label>
        Name
        <input
          className="add-association-field"
          ref={first}
          type="text"
          required
          maxLength={MOST_NAME}
          disabled={held}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <label>
        Kind
        <select
          className="add-association-field"
          required
          disabled={held}
          value={kind}
          onChange={(event) => setKind(event.target.value as Kind)}
        >
          <option value="">Choose one</option>
          {Object.entries(KIND_NAMES).map(([value, words]) => (
            <option key={value} value={value}>
              {words}
            </option>
          ))}
        </select>
      </label>
      <label>
        State
        <select
          className="add-association-field"
          required
          disabled={held}
          value={state}
          onChange={(event) => setState(event.target.value)}
        >
          <option value="">Choose one</option>
          {US_STATES.map((one) => (
            <option key={one.code} value={one.code}>
              {one.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        First month of the fiscal year
        <select
          className="add-association-field"
          required
          disabled={held}
          value={month}
          onChange={(event) => setMonth(event.target.value)}
        >
          <option value="">Choose one</option>
          {MONTH_NUMBERS.map((number) => (
            <option key={number} value={number}>
              {monthName(number)}
            </option>
          ))}
        </select>
      </label>
      <p className="add-association-note">{CANNOT_BE_CHANGED}</p>
      {shared && <p className="add-association-note">{STAYS_FOR_THE_NEXT}</p>}
      {said !== null && (
        <p className="error" role="alert">
          {said}
        </p>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          {ADD_AN_ASSOCIATION}
        </button>
        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={() => void cancel()}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
