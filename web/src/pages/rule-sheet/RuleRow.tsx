// One rule of the sheet (docs/specs/m5-1-association-onboarding.md, "The
// rule sheet"): its value, the sentence it was read from with a link to the
// section, who recorded it, and its earlier values. Under what needs a
// person it stands with every answer, and marks none as the likely one.
//
// A sentence, a title and a person's own value are data: each is shown as
// text, and nothing here sets HTML. The page sends what is pressed.
//
// In a wide window a row of a group is three columns: the name with the value
// under it, the sentence with its source, and what is pressed. The columns
// stand in that order in the document, so a small window and a screen reader
// have them one after another.
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { RuleGiven, SheetRow, SheetSource } from "../../api/onboarding";
import { sectionAddress } from "../owner-emails/reading";
import type { Shown } from "./reading";
import {
  answerStands,
  recordedStands,
  sourceKey,
  waitsUnconfirmed,
} from "./reading";
import {
  ANOTHER_SENTENCE,
  andMore,
  CHANGE,
  CHANGED_BY_AMENDMENT,
  confirmedWords,
  disagreeWords,
  HISTORY,
  NOT_CHECKED,
  NOT_CONFIRMED,
  NOT_SENT_YET,
  NOTHING_FOUND,
  NOTHING_RECORDED,
  notRecordedWords,
  otherwiseWords,
  READ_TWO_WAYS,
  RECORD_A_VALUE,
  ruleLabel,
  SECTION_REPLACED,
  sectionName,
  settledWords,
  standsBeside,
  TAKE_BACK,
  THIS_ONE_STANDS,
  TYPED_IS_KEPT,
  valueWords,
} from "./words";

/** The sentence a value was read from, and where it stands. */
export function Quoted({
  source,
  associationId,
  more,
}: {
  source: SheetSource;
  associationId: string;
  /** How many other sentences say the same. */
  more?: ReactNode;
}) {
  return (
    <div className="rule-sheet-quoted">
      <blockquote className="rule-sheet-quotation">
        {source.quotation}
      </blockquote>
      <p className="rule-sheet-source">
        <Link
          className="rule-sheet-link"
          to={sectionAddress(
            associationId,
            source.document_id,
            source.section_number,
          )}
          title={source.title}
        >
          {`${sectionName(source)}, ${source.heading}`}
        </Link>
        {more !== undefined && <> {more}</>}
      </p>
      {source.amendment && (
        <p className="rule-sheet-note">{CHANGED_BY_AMENDMENT}</p>
      )}
      {source.replaced && (
        <p className="rule-sheet-caution">{SECTION_REPLACED}</p>
      )}
    </div>
  );
}

type Props = {
  row: SheetRow;
  associationId: string;
  /** What a row of a group shows. */
  shown: Shown | null;
  /** A value the person changed and has not sent. */
  held: RuleGiven | null;
  /** Whether the head of the group says that no rule of it is confirmed. */
  saidAbove: boolean;
  /** A value the person changed that no press of its group will send. */
  lost: RuleGiven | null;
  /** The reading a value can be recorded from, or null where there is none. */
  requestId: string | null;
  /** Whether something was typed in the form and neither kept nor sent. */
  typed: boolean;
  mayAct: boolean;
  blocked: boolean;
  /** The form, while it is open. */
  form: ReactNode;
  notice: ReactNode;
  onOpen: () => void;
  onTakeBack: () => void;
  onStands: (rule: RuleGiven) => void;
};

export function RuleRow(props: Props) {
  const { row, form, notice } = props;
  return (
    <li className="rule-sheet-row" id={`rule-${row.rule}`} tabIndex={-1}>
      {row.place === "person" ? (
        <OfPerson {...props} />
      ) : (
        <OfGroup {...props} />
      )}
      {row.history.length > 0 && (
        <details className="rule-sheet-history">
          <summary className="rule-sheet-summary">{HISTORY}</summary>
          <ul>
            {row.history.map((one) => (
              <li key={one.id}>
                {valueWords(row.rule, one.value)}. {confirmedWords(one)}
              </li>
            ))}
          </ul>
        </details>
      )}
      {props.lost !== null && (
        <>
          <p className="rule-sheet-caution">
            {notRecordedWords(row.rule, props.lost.value)}
          </p>
          {props.mayAct && !form && (
            <div className="form-buttons">
              <TakeBack {...props} />
            </div>
          )}
        </>
      )}
      {props.typed && props.mayAct && !form && (
        <p className="rule-sheet-caution">{TYPED_IS_KEPT}</p>
      )}
      {notice}
      {form}
    </li>
  );
}

function Name({ row }: Props) {
  return <h3 className="rule-sheet-rule">{ruleLabel(row.rule)}</h3>;
}

function OpenButton({
  words,
  props,
}: {
  words: string;
  props: Props;
}): ReactNode {
  return (
    props.mayAct &&
    !props.form && (
      <button
        type="button"
        className="quiet"
        disabled={props.blocked}
        onClick={props.onOpen}
        aria-label={`${words}: ${ruleLabel(props.row.rule)}`}
      >
        {words}
      </button>
    )
  );
}

function TakeBack({ row, blocked, onTakeBack }: Props) {
  return (
    <button
      type="button"
      className="quiet"
      disabled={blocked}
      onClick={onTakeBack}
      aria-label={`${TAKE_BACK}: ${ruleLabel(row.rule)}`}
    >
      {TAKE_BACK}
    </button>
  );
}

function OfGroup(props: Props) {
  const { row, associationId, shown, held, mayAct } = props;
  const unconfirmed = !props.saidAbove && waitsUnconfirmed(shown, held);
  const { standing, settled } = row;
  const [source] = shown?.sources ?? [];
  // Every sentence of what was settled stays in view.
  const settledSources =
    settled === null
      ? []
      : eachOnce([...row.answers.flatMap((one) => one.sources), ...row.open]);
  return (
    <div className="rule-sheet-columns">
      <div className="rule-sheet-lead">
        <Name {...props} />
        {held !== null ? (
          <>
            <p className="rule-sheet-value">
              {valueWords(row.rule, held.value)}
            </p>
            <p className="rule-sheet-caution">{NOT_SENT_YET}</p>
            {shown !== null && (
              <p className="rule-sheet-note">
                Read as {valueWords(row.rule, shown.value)}
              </p>
            )}
          </>
        ) : shown === null ? (
          <p className="rule-sheet-note">{NOTHING_RECORDED}</p>
        ) : (
          <p className="rule-sheet-value">
            {valueWords(row.rule, shown.value)}
          </p>
        )}
      </div>
      <div className="rule-sheet-middle">
        {source !== undefined && (
          <Quoted
            source={source}
            associationId={associationId}
            more={
              (shown?.sources.length ?? 0) > 1
                ? andMore(shown?.sources ?? [])
                : undefined
            }
          />
        )}
        {unconfirmed && <p className="rule-sheet-note">{NOT_CONFIRMED}</p>}
        {standing !== null && (
          <p className="rule-sheet-note">
            {shown?.is === "standing"
              ? confirmedWords(standing)
              : standsBeside(row.rule, standing)}
          </p>
        )}
        {settled !== null && (
          <div className="rule-sheet-settled">
            <p className="rule-sheet-note">{settledWords(settled)}</p>
            {settledSources.map((one) => (
              <Quoted
                key={`${one.document_id} ${one.section_number} ${one.quotation}`}
                source={one}
                associationId={associationId}
              />
            ))}
          </div>
        )}
      </div>
      {mayAct && (
        <div className="form-buttons">
          <OpenButton
            words={shown === null ? RECORD_A_VALUE : CHANGE}
            props={props}
          />
          {held !== null && !props.form && <TakeBack {...props} />}
        </div>
      )}
    </div>
  );
}

function eachOnce(sources: readonly SheetSource[]): SheetSource[] {
  return [...new Map(sources.map((one) => [sourceKey(one), one])).values()];
}

function OfPerson(props: Props) {
  const { row, associationId, requestId, mayAct, blocked, onStands } = props;
  const { state, standing, answers } = row;
  const [read] = answers;
  // A sentence in doubt may be the very one a value rests on. It is in view
  // with that value already, and is no other sentence.
  const inDoubt = new Set(row.open.map(sourceKey));
  const inView = new Set(
    answers.flatMap(({ sources }) => sources.slice(0, 1)).map(sourceKey),
  );
  const open = eachOnce(row.open).filter((one) => !inView.has(sourceKey(one)));
  const stands = (rule: RuleGiven | null, of: string) =>
    mayAct &&
    rule !== null && (
      <button
        type="button"
        disabled={blocked}
        onClick={() => onStands(rule)}
        aria-label={`${THIS_ONE_STANDS}: ${of}`}
      >
        {THIS_ONE_STANDS}
      </button>
    );
  const inOpen = open.map((one) => (
    <Quoted
      key={`${one.document_id} ${one.section_number} ${one.quotation}`}
      source={one}
      associationId={associationId}
    />
  ));
  const recordsOne = mayAct && (
    <div className="form-buttons">
      <OpenButton words={RECORD_A_VALUE} props={props} />
    </div>
  );
  if (state === "nothing_found" && answers.length === 0) {
    return (
      <div className="rule-sheet-columns">
        <div className="rule-sheet-lead">
          <Name {...props} />
        </div>
        <div className="rule-sheet-middle">
          <p className="rule-sheet-line">
            {open.length > 0 ? NOT_CHECKED : NOTHING_FOUND}
          </p>
          {standing !== null && (
            <p className="rule-sheet-note">
              {standsBeside(row.rule, standing)}
            </p>
          )}
          {inOpen}
        </div>
        {recordsOne}
      </div>
    );
  }
  return (
    <>
      <Name {...props} />
      {state === "two_answers" && (
        <p className="rule-sheet-line">{disagreeWords(row.rule, answers)}</p>
      )}
      {state === "recorded_otherwise" &&
        standing !== null &&
        read !== undefined && (
          <p className="rule-sheet-line">
            {otherwiseWords(row.rule, standing, read.value)}
          </p>
        )}
      {state === "nothing_found" && (
        <p className="rule-sheet-line">
          {open.length > 0 ? NOT_CHECKED : NOTHING_FOUND}
        </p>
      )}
      {state === "recorded_otherwise" && standing !== null ? (
        <div className="rule-sheet-answer rule-sheet-columns">
          <p className="rule-sheet-value">
            {valueWords(row.rule, standing.value)}
          </p>
          <div className="rule-sheet-middle">
            {standing.source !== null && (
              <Quoted source={standing.source} associationId={associationId} />
            )}
          </div>
          {stands(recordedStands(row), valueWords(row.rule, standing.value))}
        </div>
      ) : (
        standing !== null && (
          <p className="rule-sheet-note">{standsBeside(row.rule, standing)}</p>
        )
      )}
      {answers.map((answer) => {
        const value = valueWords(row.rule, answer.value);
        const [source] = answer.sources;
        return (
          <div className="rule-sheet-answer rule-sheet-columns" key={value}>
            <p className="rule-sheet-value">{value}</p>
            <div className="rule-sheet-middle">
              {source !== undefined && (
                <Quoted
                  source={source}
                  associationId={associationId}
                  more={
                    answer.sources.length > 1
                      ? andMore(answer.sources)
                      : undefined
                  }
                />
              )}
              {source !== undefined && inDoubt.has(sourceKey(source)) && (
                <p className="rule-sheet-line">{READ_TWO_WAYS}</p>
              )}
            </div>
            {stands(
              requestId === null ? null : answerStands(row, answer, requestId),
              value,
            )}
          </div>
        );
      })}
      {open.length > 0 && state !== "nothing_found" && (
        <p className="rule-sheet-line">{ANOTHER_SENTENCE}</p>
      )}
      {inOpen}
      {recordsOne}
    </>
  );
}
