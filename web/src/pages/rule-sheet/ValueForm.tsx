// The form that opens a rule's value
// (docs/specs/m5-1-association-onboarding.md, "The rule sheet"): the kind of
// value the rule may have, or a text of a person's own; and the section it
// rests on, or none. What is typed is kept by the page through a refusal, a
// failure and a new reading. It sends nothing itself.
import { type FormEvent, useEffect, useId, useRef } from "react";
import { Link } from "react-router";
import { centsOf } from "../../amounts";
import type {
  RuleGiven,
  RuleValue,
  Sheet,
  SheetRow,
  SheetSource,
  ValueKind,
} from "../../api/onboarding";
import { formatCents } from "../../money";
import { MONTH_NUMBERS, monthName } from "../calendarMonths";
import { clean } from "../owner-emails/words";
import { sentencesOf, sourceKey } from "./reading";
import {
  AMOUNT_NEEDED,
  choiceWords,
  KIND_WORDS,
  NUMBER_NEEDED,
  SENTENCE_NEEDED,
  sectionName,
  TEXT_AS,
  VALUE_NEEDED,
} from "./words";

/** The longest text of a person's own, and the server's other limits. */
const MOST_TEXT = 200;
const MOST_SECTION = 20;

const NONE = "";
const ANOTHER = "another";

/** What the form holds, as it was typed. */
export type Typed = {
  kind: ValueKind;
  /** The number, the month, the choice or the text. */
  value: string;
  /** Nothing, a sentence of the row by its key, or another section. */
  source: string;
  document: string;
  section: string;
  sentence: string;
};

function writtenOf(value: RuleValue): string {
  switch (value.kind) {
    case "cents":
      return value.number === 0 ? "0" : formatCents(value.number ?? 0);
    case "choice":
      return value.choice ?? "";
    case "text":
      return value.text ?? "";
    case "no_rule":
      return "";
    default:
      return String(value.number ?? "");
  }
}

/** What the form opens with: the row's value and its sentence, or nothing. */
export function typedOf(
  row: SheetRow,
  shown: { value: RuleValue; source: SheetSource | undefined } | null,
): Typed {
  const offered = sentencesOf(row).map(sourceKey);
  const key = shown?.source === undefined ? NONE : sourceKey(shown.source);
  return {
    kind: shown?.value.kind ?? row.kinds[0] ?? "text",
    value: shown === null ? "" : writtenOf(shown.value),
    source: offered.includes(key) ? key : NONE,
    document: "",
    section: "",
    sentence: "",
  };
}

/** What was typed as a value, or what is wrong with it. */
export function valueTyped(typed: Typed): RuleValue | string {
  const nothing = { number: null, choice: null, text: null };
  const value = clean(typed.value);
  switch (typed.kind) {
    case "no_rule":
      return { kind: "no_rule", ...nothing };
    case "choice":
      return value === ""
        ? VALUE_NEEDED
        : { kind: "choice", ...nothing, choice: value };
    case "text":
      return value === ""
        ? VALUE_NEEDED
        : { kind: "text", ...nothing, text: value };
    case "cents": {
      // `centsOf` takes no amount of nothing, and "no late fee" is one.
      const cents = /^\$?0+(\.00)?$/.test(value) ? 0 : centsOf(value);
      return cents === null
        ? AMOUNT_NEEDED
        : { kind: "cents", ...nothing, number: cents };
    }
    case "month":
      return value === ""
        ? VALUE_NEEDED
        : { kind: "month", ...nothing, number: Number(value) };
    default:
      return /^[0-9]{1,9}$/.test(value)
        ? { kind: typed.kind, ...nothing, number: Number(value) }
        : NUMBER_NEEDED;
  }
}

/** The section that was given, null for none, or what is wrong with it. */
export function sourceTyped(
  typed: Typed,
  row: SheetRow,
): RuleGiven["source"] | string {
  if (typed.source === NONE) {
    return null;
  }
  if (typed.source !== ANOTHER) {
    const source = sentencesOf(row).find(
      (one) => sourceKey(one) === typed.source,
    );
    return source === undefined
      ? SENTENCE_NEEDED
      : {
          document_id: source.document_id,
          section_number: source.section_number,
          quotation: source.quotation,
        };
  }
  const section = clean(typed.section);
  const quotation = clean(typed.sentence);
  return typed.document === "" || section === "" || quotation === ""
    ? SENTENCE_NEEDED
    : {
        document_id: typed.document,
        section_number: section,
        quotation,
      };
}

type Props = {
  row: SheetRow;
  label: string;
  documents: Sheet["documents"];
  addressOf: (documentId: string) => string;
  typed: Typed;
  onType: (typed: Typed) => void;
  /** What is wrong with what was typed, once it was sent. */
  wrong: string | null;
  submit: string;
  blocked: boolean;
  onSubmit: () => void;
  onCancel: () => void;
};

export function ValueForm({
  row,
  label,
  documents,
  addressOf,
  typed,
  onType,
  wrong,
  submit,
  blocked,
  onSubmit,
  onCancel,
}: Props) {
  const name = useId();
  const first = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const change = (given: Partial<Typed>) => onType({ ...typed, ...given });
  const sentences = sentencesOf(row);

  function send(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return (
    <form className="rule-sheet-form" aria-label={label} onSubmit={send}>
      <label>
        Kind of value
        <select
          ref={first}
          className="rule-sheet-field"
          value={typed.kind}
          onChange={(event) =>
            change({ kind: event.target.value as ValueKind, value: "" })
          }
        >
          {[...row.kinds, "text" as const].map((kind) => (
            <option key={kind} value={kind}>
              {KIND_WORDS[kind]}
            </option>
          ))}
        </select>
      </label>
      {typed.kind !== "no_rule" && value()}
      <label>
        The section it rests on
        <select
          className="rule-sheet-field"
          value={typed.source}
          onChange={(event) => change({ source: event.target.value })}
        >
          <option value={NONE}>None</option>
          {sentences.map((source) => (
            <option key={sourceKey(source)} value={sourceKey(source)}>
              {`${sectionName(source)}: ${source.quotation}`}
            </option>
          ))}
          {documents.length > 0 && (
            <option value={ANOTHER}>Another section</option>
          )}
        </select>
      </label>
      {typed.source === ANOTHER && another()}
      {wrong !== null && (
        <p className="error" role="alert">
          {wrong}
        </p>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={blocked}>
          {submit}
        </button>
        <button
          type="button"
          className="quiet"
          disabled={blocked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
    </form>
  );

  function value() {
    const id = `${name}-value`;
    const given = {
      id,
      className: "rule-sheet-field",
      value: typed.value,
      onChange: (event: { target: { value: string } }) =>
        change({ value: event.target.value }),
    };
    return (
      <>
        <label htmlFor={id}>{typed.kind === "text" ? TEXT_AS : "Value"}</label>
        {typed.kind === "month" || typed.kind === "choice" ? (
          <select {...given}>
            <option value="">Choose one</option>
            {typed.kind === "month"
              ? MONTH_NUMBERS.map((month) => (
                  <option key={month} value={month}>
                    {monthName(month)}
                  </option>
                ))
              : row.choices.map((choice) => (
                  <option key={choice} value={choice}>
                    {choiceWords(choice)}
                  </option>
                ))}
          </select>
        ) : (
          <input
            {...given}
            type="text"
            inputMode={
              typed.kind === "text"
                ? "text"
                : typed.kind === "cents"
                  ? "decimal"
                  : "numeric"
            }
            maxLength={MOST_TEXT}
          />
        )}
      </>
    );
  }

  function another() {
    return (
      <>
        <label>
          Document
          <select
            className="rule-sheet-field"
            value={typed.document}
            onChange={(event) => change({ document: event.target.value })}
          >
            <option value="">Choose one</option>
            {documents.map((one) => (
              <option key={one.id} value={one.id}>
                {one.title}
              </option>
            ))}
          </select>
        </label>
        {typed.document !== "" && (
          <Link
            className="rule-sheet-link"
            to={addressOf(typed.document)}
            target="_blank"
          >
            Open it in another tab
          </Link>
        )}
        <label>
          Section number
          <input
            className="rule-sheet-field"
            type="text"
            maxLength={MOST_SECTION}
            value={typed.section}
            onChange={(event) => change({ section: event.target.value })}
          />
        </label>
        <label>
          The sentence, copied whole
          <textarea
            className="rule-sheet-field"
            rows={3}
            value={typed.sentence}
            onChange={(event) => change({ sentence: event.target.value })}
          />
        </label>
      </>
    );
  }
}
