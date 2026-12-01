// The rule lines of an association (docs/specs/m4-7-1-inspections.md,
// "Rules"): for each of the three kinds a card with the kind's name, the
// product's words for it and the line that stands, or that none is
// recorded. A rule is the cited section's own text, in that association's
// own wording: the words under a kind's name say what the kind is about
// and are no rule, and the view says so. A person who may act records a
// line through the form its button opens in place.
//
// The cards are the page's reading, which the frame hands the view and
// asks again after the command. The form asks one reading of its own when
// it opens: the association's documents with their sections.
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import {
  RULE_KIND,
  RULE_WITHDRAWN,
  WEEKDAY,
  weekdayInWords,
} from "../../states";
import { Time } from "../../times";
import { useKeyboardPlace } from "./forms";
import {
  documentAddress,
  type FrameProps,
  type Rule,
  type RuleDocument,
  type RuleKind,
} from "./reading";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type RulePayload = components["schemas"]["RecordInspectionRulePayload"];

// The three kinds, in the order of the one table of their words, which is
// the order the reading gives the lines in.
const KINDS = Object.keys(RULE_KIND) as RuleKind[];

// The seven days, by the number a rule line stores for each, Monday first.
const WEEKDAYS = Object.keys(WEEKDAY).map(Number);

/**
 * A rule as a person holds a picture to it: the title of the document the
 * line cites, as a link to that document, the section's number and
 * heading, where an amendment stands in the section's place "Replaced by"
 * and the amendment's title, and the section's text. The heading and the
 * text are the ones the server's one rule of a rule's text gives: the
 * amendment's where one replaced the section. Every part is text, shown
 * as it was recorded.
 */
export function RuleText({
  associationId,
  rule,
}: {
  associationId: string;
  rule: Rule;
}) {
  const { document: cited, section } = rule;
  return (
    <div className="inspection-rule-text">
      <p className="inspection-rule-source">
        <Link to={documentAddress(associationId, cited.id)}>{cited.title}</Link>
        , section {section.number}, {section.heading}
      </p>
      {section.replaced_by !== null && (
        <p className="inspection-rule-replaced">
          Replaced by{" "}
          <Link
            to={documentAddress(associationId, section.replaced_by.document_id)}
          >
            {section.replaced_by.title}
          </Link>
        </p>
      )}
      <p className="inspection-rule-body">{section.body}</p>
    </div>
  );
}

/** The card of one kind: its name, the product's words, and the line that
 * stands or that there is none. */
function KindCard({
  associationId,
  kind,
  rule,
}: {
  associationId: string;
  kind: RuleKind;
  rule: Rule | undefined;
}) {
  const headingId = `inspection-rule-${kind}`;
  // The day trash is collected, in words; nothing for a kind that has
  // none, and for a number that is no day of the week.
  const collectedOn = weekdayInWords(rule?.pickup_weekday);
  return (
    <section className="inspection-rule" aria-labelledby={headingId}>
      <h2 id={headingId}>{RULE_KIND[kind].name}</h2>
      <p className="inspection-rule-words">{RULE_KIND[kind].words}</p>
      {rule === undefined ? (
        <p className="inspection-rule-none">No rule recorded.</p>
      ) : (
        <>
          {/* A line that was withdrawn is still the line that stands: it
              is shown, and said to be withdrawn. */}
          {!rule.in_force && (
            <p className="inspection-rule-withdrawn">{RULE_WITHDRAWN}</p>
          )}
          <RuleText associationId={associationId} rule={rule} />
          {collectedOn !== "" && (
            <p className="inspection-rule-pickup">Collected on {collectedOn}</p>
          )}
          <p className="inspection-rule-recorded">
            Recorded by {rule.recorded_by} on <Time value={rule.recorded_at} />
          </p>
        </>
      )}
    </section>
  );
}

/**
 * The button **Record a rule** and, in its place while it is open, the
 * form: a kind, a document of the association, a section of that
 * document, for trash containers alone the day they are collected, and
 * whether the line is in force, which is ticked. The form starts with
 * nothing chosen. The command goes out under the key of the user, the
 * command and the association, so that a second press of an unchanged
 * form replays.
 */
function RecordRule({ associationId, user, readAgain }: FrameProps) {
  const [open, setOpen] = useState(false);
  const { form, opener } = useKeyboardPlace(open);

  if (!open) {
    return (
      <div className="inspection-tools">
        <button type="button" ref={opener} onClick={() => setOpen(true)}>
          Record a rule
        </button>
      </div>
    );
  }
  return (
    <RuleForm
      associationId={associationId}
      userId={user?.id ?? ""}
      form={form}
      readAgain={readAgain}
      onClose={() => setOpen(false)}
    />
  );
}

/** The form itself, drawn only while it is open: it asks the documents
 * when it opens and keeps nothing once it is closed. */
function RuleForm({
  associationId,
  userId,
  form,
  readAgain,
  onClose,
}: {
  associationId: string;
  userId: string;
  form: ReturnType<typeof useKeyboardPlace>["form"];
  readAgain: FrameProps["readAgain"];
  onClose: () => void;
}) {
  const [kind, setKind] = useState<RuleKind | "">("");
  const [documentId, setDocumentId] = useState("");
  const [sectionNumber, setSectionNumber] = useState("");
  const [weekday, setWeekday] = useState("");
  const [inForce, setInForce] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const documents = useQuery({
    queryKey: ["inspection-documents", associationId],
    queryFn: async (): Promise<RuleDocument[]> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/inspection-documents",
        { params: { path: { association_id: associationId } } },
      );
      if (!data) {
        throw new Error(`GET inspection documents answered ${response.status}`);
      }
      return data.items;
    },
  });
  const chosen = (documents.data ?? []).find((one) => one.id === documentId);
  const collected = kind === "trash_containers";

  /** The payload the form holds; null while a field it needs is empty.
   * The day trash is collected is sent for trash containers alone. */
  function payload(): RulePayload | null {
    if (kind === "" || documentId === "" || sectionNumber === "") {
      return null;
    }
    if (collected && weekday === "") {
      return null;
    }
    return {
      association_id: associationId,
      kind,
      document_id: documentId,
      section_number: sectionNumber,
      pickup_weekday: collected ? Number(weekday) : null,
      in_force: inForce,
    };
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const held = payload();
    // A field left empty sends nothing.
    if (busy || held === null) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      { userId, command: "record_inspection_rule", rowId: associationId },
      held,
    );
    const answer = await sent(
      api.POST("/api/commands/record_inspection_rule", {
        body: { idempotency_key: key, payload: held },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      await readAgain();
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
            value={kind}
            onChange={(event) =>
              setKind(KINDS.find((one) => one === event.target.value) ?? "")
            }
          >
            <option value="">Choose a kind</option>
            {KINDS.map((one) => (
              <option key={one} value={one}>
                {RULE_KIND[one].name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Document
          <select
            required
            value={documentId}
            onChange={(event) => {
              setDocumentId(event.target.value);
              // A section belongs to one document.
              setSectionNumber("");
            }}
          >
            <option value="">
              {documents.isPending ? "Loading…" : "Choose a document"}
            </option>
            {(documents.data ?? []).map((one) => (
              <option key={one.id} value={one.id}>
                {one.title}
              </option>
            ))}
          </select>
        </label>
        <label>
          Section
          <select
            required
            value={sectionNumber}
            disabled={chosen === undefined}
            onChange={(event) => setSectionNumber(event.target.value)}
          >
            <option value="">Choose a section</option>
            {(chosen?.sections ?? []).map((section) => (
              <option key={section.number} value={section.number}>
                {section.number} {section.heading}
              </option>
            ))}
          </select>
        </label>
        {collected && (
          <label>
            Pickup day
            <select
              required
              value={weekday}
              onChange={(event) => setWeekday(event.target.value)}
            >
              <option value="">Choose a day</option>
              {WEEKDAYS.map((number) => (
                <option key={number} value={String(number)}>
                  {weekdayInWords(number)}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="inspection-check">
          <input
            type="checkbox"
            checked={inForce}
            onChange={(event) => setInForce(event.target.checked)}
          />
          In force
        </label>
      </div>
      {documents.isError && (
        <p className="error" role="alert">
          Could not load the documents.{" "}
          <button type="button" onClick={() => documents.refetch()}>
            Try again
          </button>
        </p>
      )}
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

export function Rules(props: FrameProps) {
  const { associationId, reading, mayAct } = props;
  return (
    <>
      {mayAct && <RecordRule {...props} />}
      {KINDS.map((kind) => (
        <KindCard
          key={kind}
          associationId={associationId}
          kind={kind}
          rule={reading.rules.find((rule) => rule.kind === kind)}
        />
      ))}
      <p className="inspection-note">
        A finding can be recorded only for a kind whose rule is in force. The
        rule is the section's own text. The words under a kind's name say what
        the kind is about and are not a rule.
      </p>
    </>
  );
}
