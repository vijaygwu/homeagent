// What insurance the company's vendors must carry
// (docs/specs/v3-insurance-required.md, "The screens"): the card on the
// page of the vendors, above the table, for every staff member. It says
// what is required, who set it, and how many of the active vendors have
// enough, and an admin sets it here.
//
// The card asks for itself, each time the page is opened and after a
// requirement is set on it. The table under it asks apart, and stands while
// the card loads and where it fails. The counts are the server's: the page
// adds nothing up. The product suggests no amount and gives no advice.
//
// The field of an amount is here for the form of a certificate too, on a
// vendor's page.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { centsOf } from "../amounts";
import { api, type StaffUser } from "../api/client";
import type { components, paths } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents, requiredMoney } from "../money";
import { SESSION_KEY } from "../session";
import { AMOUNT_NOT_READ } from "./billRefusals";
import { makerText, utcDay } from "./packetText";

type Reading =
  paths["/api/liability-requirement"]["get"]["responses"][200]["content"]["application/json"];
type Requirement = NonNullable<Reading["requirement"]>;
type Counts = NonNullable<Reading["counts"]>;
type Payload =
  components["schemas"]["Command_set_liability_requirement_Body"]["payload"];

const COMMAND = "set_liability_requirement";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const NOT_KNOWN = "The result is not known. The page has been read again.";
const UNCHANGED = "That is what is required now.";
const EVERY_VENDOR = "A certificate from every vendor";
const NONE_REQUIRED = "No certificate is required";
const TOTAL_BELOW = "The total is less than the amount for each occurrence.";

/** The most an amount of insurance may be, in cents: the server's limit. */
const MOST_CENTS = 100_000_000_000;
const TOO_LARGE = `The most is ${requiredMoney(MOST_CENTS)}.`;

/** What is wrong with a text typed as an amount of insurance; null for an
 * amount, and for an empty field, since each amount may be left out. */
export function amountProblem(text: string): string | null {
  if (text.trim() === "") {
    return null;
  }
  const cents = centsOf(text);
  if (cents === null) {
    return AMOUNT_NOT_READ;
  }
  return cents > MOST_CENTS ? TOO_LARGE : null;
}

type AmountFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** Whether the form was sent, so that what is wrong is said at once. */
  tried: boolean;
  /** Told when the field is left. */
  onLeave?: () => void;
};

/** A field for an amount that may be left empty. What is wrong with it is
 * said beside it once the person has left it, and not at each letter. */
export function AmountField({
  label,
  value,
  onChange,
  tried,
  onLeave,
}: AmountFieldProps) {
  const [left, setLeft] = useState(false);
  const id = useId();
  const problem = left || tried ? amountProblem(value) : null;
  return (
    <div className="insurance-field">
      <label>
        {label}
        <input
          className="vendor-field"
          type="text"
          inputMode="decimal"
          value={value}
          aria-invalid={problem !== null}
          aria-describedby={problem === null ? undefined : id}
          onChange={(event) => onChange(event.target.value)}
          onBlur={() => {
            setLeft(true);
            onLeave?.();
          }}
        />
      </label>
      {problem !== null && (
        <p className="insurance-problem" id={id}>
          {problem}
        </p>
      )}
    </div>
  );
}

/** What is required, as a sentence. An amount that is not asked for is left
 * out of it. */
function requiredText(requirement: Requirement): string {
  if (!requirement.certificate_required) {
    return `${NONE_REQUIRED}.`;
  }
  const amounts = [
    requirement.least_each_cents === null
      ? null
      : `${requiredMoney(requirement.least_each_cents)} for each occurrence`,
    requirement.least_total_cents === null
      ? null
      : `${requiredMoney(requirement.least_total_cents)} in total`,
  ].filter((part) => part !== null);
  const least =
    amounts.length === 0 ? "" : ` of at least ${amounts.join(" and ")}`;
  return `Every vendor must have general liability insurance${least}.`;
}

function countsText(counts: Counts): string {
  return `Of ${counts.active} active vendors: ${counts.enough} with enough, ${counts.below} below, ${counts.none_on_file} with none on file, ${counts.not_recorded} with an amount not recorded.`;
}

/** An amount as the form's field holds it; empty where none is asked. */
function typedAmount(cents: number | null | undefined): string {
  return cents === null || cents === undefined ? "" : formatCents(cents);
}

type Sent =
  | { kind: "done" }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed, so the result is not known.
  | { kind: "unknown" };

async function postRequirement(key: string, payload: Payload): Promise<Sent> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/set_liability_requirement",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "done" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

function refusalText(status: number, errorCode: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  return errorCode === "unchanged" ? UNCHANGED : NOT_SAVED;
}

type FormProps = {
  /** The requirement that stood when the form was opened, whose choice and
   * amounts the form opens with; null where none is set, and then the form
   * opens with nothing chosen. */
  opened: Requirement | null;
  busy: boolean;
  onSend: (payload: Payload) => void;
  onCancel: () => void;
};

function RequirementForm({ opened, busy, onSend, onCancel }: FormProps) {
  const [required, setRequired] = useState<boolean | null>(
    opened?.certificate_required ?? null,
  );
  const [each, setEach] = useState(typedAmount(opened?.least_each_cents));
  const [total, setTotal] = useState(typedAmount(opened?.least_total_cents));
  const [tried, setTried] = useState(false);
  // Whether an amount is being typed: that the two do not fit each other is
  // said once the field is left or the form is sent, and not at each digit.
  const [typing, setTyping] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const name = useId();
  // The keyboard's place is in the form's first field as it opens (look
  // rule 14): the choice that is made, or the first of the two.
  useEffect(() => {
    const field =
      form.current?.querySelector<HTMLElement>("input:checked") ??
      form.current?.querySelector<HTMLElement>("input");
    field?.focus();
  }, []);

  const wrong = amountProblem(each) !== null || amountProblem(total) !== null;
  const leastEach = centsOf(each);
  const leastTotal = centsOf(total);
  const totalBelow =
    !wrong &&
    leastEach !== null &&
    leastTotal !== null &&
    leastTotal < leastEach;

  function submit(event: FormEvent) {
    event.preventDefault();
    setTried(true);
    if (busy || required === null) {
      return;
    }
    if (!required) {
      // The amounts typed for the other choice are not sent.
      onSend({
        certificate_required: false,
        least_each_cents: null,
        least_total_cents: null,
      });
    } else if (!wrong && !totalBelow) {
      onSend({
        certificate_required: true,
        least_each_cents: leastEach,
        least_total_cents: leastTotal,
      });
    }
  }

  return (
    <form className="insurance-form" ref={form} onSubmit={submit}>
      <fieldset className="insurance-choice">
        <legend>What is required</legend>
        {[
          { words: EVERY_VENDOR, value: true },
          { words: NONE_REQUIRED, value: false },
        ].map((choice) => (
          <label className="insurance-tick" key={choice.words}>
            <input
              type="radio"
              name={name}
              required
              checked={required === choice.value}
              onChange={() => setRequired(choice.value)}
            />
            {choice.words}
          </label>
        ))}
      </fieldset>
      {required === true && (
        <>
          <div className="record-fields">
            <AmountField
              label="Least amount for each occurrence (optional)"
              value={each}
              onChange={(value) => {
                setEach(value);
                setTyping(true);
              }}
              onLeave={() => setTyping(false)}
              tried={tried}
            />
            <AmountField
              label="Least amount in total (optional)"
              value={total}
              onChange={(value) => {
                setTotal(value);
                setTyping(true);
              }}
              onLeave={() => setTyping(false)}
              tried={tried}
            />
          </div>
          {totalBelow && (tried || !typing) && (
            <p className="insurance-problem">{TOTAL_BELOW}</p>
          )}
          <p className="insurance-note">
            The product suggests no amounts. Ask whoever advises you on
            insurance.
          </p>
        </>
      )}
      <div className="form-buttons">
        <button type="submit" className="primary" disabled={busy}>
          Set what is required
        </button>
        <button type="button" disabled={busy} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function InsuranceRequired() {
  const queryClient = useQueryClient();
  const user = queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null;
  const reading = useQuery({
    queryKey: ["liability-requirement"],
    queryFn: async (): Promise<Reading> => {
      const { data, response } = await api.GET("/api/liability-requirement");
      if (!data) {
        throw new Error(
          `GET /api/liability-requirement answered ${response.status}`,
        );
      }
      return data;
    },
  });
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  // The keyboard's place goes back to the button that opened the form once
  // the form is closed (look rule 14).
  const opener = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (!open && wasOpen.current) {
      opener.current?.focus();
    }
    wasOpen.current = open;
  }, [open]);

  const held = reading.data;
  const requirement = held?.requirement ?? null;
  // The server decides; this only chooses who is offered the button.
  const maySet = user?.role === "admin";

  async function send(payload: Payload) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The key belongs to the requirement that stands: a retry reuses it, and
    // the same amounts set again after somebody changed them are another call.
    const key = keyFor(
      {
        userId: user?.id ?? "",
        command: COMMAND,
        rowId: requirement?.set_at ?? "none",
      },
      payload,
    );
    const sent = await postRequirement(key, payload);
    if (sent.kind === "done") {
      // The form closes once the card is read, so that "Change" never opens
      // with the amounts that were just replaced.
      await readAgain();
      setOpen(false);
    } else if (sent.kind === "refused") {
      setMessage(refusalText(sent.status, sent.errorCode));
      // Somebody else may have set it: what the page holds is then old.
      if (sent.errorCode === "unchanged") {
        await readAgain();
      }
    } else {
      // It may have been set.
      await readAgain();
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  /** Reads the card again and, since the vendors' standings follow from what
   * is required, has the table read again too. The card alone is waited
   * for. */
  function readAgain() {
    const read = reading.refetch();
    void queryClient.invalidateQueries({ queryKey: ["vendors"] });
    return read;
  }

  return (
    <section
      className="insurance-required"
      aria-labelledby="insurance-required-heading"
    >
      <h2 className="vendor-heading" id="insurance-required-heading">
        What is required
      </h2>
      {content()}
      {/* An open form stands whatever becomes of a later reading, so that
          what was typed is kept. */}
      {open ? (
        <RequirementForm
          opened={requirement}
          busy={busy}
          onSend={send}
          onCancel={() => {
            setOpen(false);
            setMessage(null);
          }}
        />
      ) : (
        maySet &&
        held !== undefined &&
        !reading.isError && (
          <p>
            <button
              type="button"
              ref={opener}
              onClick={() => {
                setMessage(null);
                setOpen(true);
              }}
            >
              {requirement === null ? "Set what is required" : "Change"}
            </button>
          </p>
        )
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </section>
  );

  function content() {
    if (reading.isError) {
      return (
        <p className="error" role="alert">
          What is required could not be loaded.
        </p>
      );
    }
    if (held === undefined) {
      return <p className="insurance-note">Loading what is required…</p>;
    }
    if (requirement === null) {
      return (
        <p>No insurance requirement is set. No vendor is held to an amount.</p>
      );
    }
    return (
      <>
        <p>{requiredText(requirement)}</p>
        {/* The label is text, as the server sent it: never set as HTML. */}
        <p className="insurance-note">
          {`Set by ${makerText(requirement.set_by)} on ${dayInWords(utcDay(requirement.set_at))}.`}
        </p>
        {held.counts !== null && (
          <>
            <p>{countsText(held.counts)}</p>
            <p className="insurance-note">
              This counts amounts alone, and not whether the cover is in force.
            </p>
          </>
        )}
      </>
    );
  }
}
