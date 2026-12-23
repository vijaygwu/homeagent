// The form of a reserve plan (docs/specs/f1-reserve-fund-planner.md, "The
// form"): the closed month it starts from, what will be replaced, what is
// assumed and what to compare. "Work it out" asks for the plan, which
// stands under the form; "Save this plan" saves what was worked out, under
// a name.
//
// What was typed stays as it was typed through a refusal and a failure. A
// refusal stands beside the field it is about, and the keyboard's place
// goes there. No box is filled by the page: a figure the books hold stands
// beside its box, and goes into it by a press.
import { useQuery } from "@tanstack/react-query";
import {
  type FormEvent,
  type HTMLAttributes,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { Link } from "react-router";
import type { StaffUser } from "../../api/client";
import { monthInWords } from "../../dates";
import { figureCents } from "../../money";
import {
  type Refusal,
  readOnFile,
  readStart,
  savePlan,
  workOut,
} from "./calls";
import { PlanSheet } from "./PlanSheet";
import * as words from "./planWords";
import { reservePlanAddress, startKey } from "./reading";
import {
  bodyOf,
  clean,
  emptyForm,
  emptyThing,
  FIELD,
  fieldOf,
  type HowMuch,
  lastYears,
  lengthProblem,
  MAX_NAME,
  MAX_THING,
  MAX_THINGS,
  type Problem,
  placeOf,
  sectionValue,
  type Typed,
  type TypedThing,
  thingField,
  typedFrom,
  wholeYears,
  withChosen,
} from "./typed";
import type {
  PlanReading,
  PlanYearRef,
  WorkOutAnswer,
  WorkOutBody,
} from "./types";

const { FORM } = words;

type Props = {
  associationId: string;
  user: StaffUser;
  /** The closed months, the newest first: at least one. */
  closed: string[];
  /** The saved plan the form starts from, or null for an empty form. */
  from: PlanReading | null;
  onSaved: (planId: string) => void;
  onCancel: () => void;
};

/** What was worked out, and of what. */
type Result = { sent: string; body: WorkOutBody; answer: WorkOutAnswer };

/** A refusal or a failure of the last press, and of what was sent. `late`
 * is one that came after the form had changed: it is said by itself, and
 * neither marks a field nor moves the keyboard. */
type Refused = {
  sent: string;
  problem: Problem | null;
  message: string | null;
  late: boolean;
};

/** A save that did nothing, or of which nothing is known. */
type NotSaved = { of: string; text: string; unknown: boolean };

function focusOn(id: string) {
  document.getElementById(id)?.focus();
}

export function PlanForm({
  associationId,
  user,
  closed,
  from,
  onSaved,
  onCancel,
}: Props) {
  const [typed, setTyped] = useState<Typed>(() =>
    from === null ? emptyForm() : typedFrom(from.plan.inputs),
  );
  const [period, setPeriod] = useState(closed[0] ?? "");
  const [name, setName] = useState("");
  // Whether "Work it out" was pressed: what is wrong is said from then on.
  const [pressed, setPressed] = useState(false);
  const [working, setWorking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [refused, setRefused] = useState<Refused | null>(null);
  const [notSaved, setNotSaved] = useState<NotSaved | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  // The field a press asked the keyboard to go to, once it is drawn.
  const goTo = useRef<string | null>(FIELD.period);
  const nextKey = useRef(typed.things.length);

  useEffect(() => {
    if (goTo.current !== null) {
      focusOn(goTo.current);
      goTo.current = null;
    }
  });

  const reading = useQuery({
    queryKey: startKey(associationId, period),
    queryFn: () => readStart(associationId, period),
  });
  const onFile = useQuery({
    queryKey: ["reserve-plan-on-file", associationId],
    queryFn: () => readOnFile(associationId),
  });

  const read = reading.data === "not_set_up" ? undefined : reading.data;
  const start = read?.start ?? null;
  const years = read?.years ?? [];
  const now = bodyOf(typed, period);
  const holds = now.body === null ? null : JSON.stringify(now.body);
  // What the form holds when an answer comes, which can be more than it held
  // when the button was pressed.
  const holdsNow = useRef(holds);
  holdsNow.current = holds;
  // A refusal is of what was sent: it goes once the form holds another plan.
  const standing = refused !== null && refused.sent === holds ? refused : null;
  const earlier = refused?.late === true && standing === null ? refused : null;
  const problems = [
    ...(pressed ? (now.problems ?? []) : []),
    ...(standing?.problem ? [standing.problem] : []),
  ];
  const problemOf = (field: string) =>
    problems.find((one) => one.field === field)?.text ?? null;
  const fresh = result !== null && result.sent === holds;
  const savedName = clean(name);
  const nameProblem = lengthProblem(name, MAX_NAME);
  const ready = fresh && savedName !== "" && nameProblem === null;
  const busy = working || saving;
  // What a press of the save button would save: another name is another plan.
  const wouldSave = JSON.stringify([savedName, holds]);

  const change = (part: Partial<Typed>) =>
    setTyped((before) => ({ ...before, ...part }));
  const changeThing = (key: number, part: Partial<TypedThing>) =>
    setTyped((before) => ({
      ...before,
      things: before.things.map((thing) =>
        thing.key === key ? { ...thing, ...part } : thing,
      ),
    }));

  /** What the words of a refusal need: the thing it is about, as sent. */
  function factsOf(refusal: Refusal, body: WorkOutBody): words.RefusalFacts {
    const place = placeOf(refusal.about) ?? body.question;
    return {
      name: body.components[place]?.name ?? "",
      billedCents: start?.year_billed_cents ?? null,
    };
  }

  async function work(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setPressed(true);
    if (now.body === null) {
      focusOn(now.problems[0]?.field ?? "");
      return;
    }
    const { body } = now;
    const sent = JSON.stringify(body);
    setRefused(null);
    // That it is not known whether a plan was saved stays true.
    setNotSaved((last) => (last?.unknown ? last : null));
    setWorking(true);
    const outcome = await workOut(associationId, body);
    setWorking(false);
    const late = holdsNow.current !== sent;
    if (outcome.kind === "done") {
      setResult({ sent, body, answer: outcome.result });
      return;
    }
    if (outcome.kind === "unknown") {
      setRefused({ sent, problem: null, message: words.NO_ANSWER, late });
      return;
    }
    const { refusal } = outcome;
    const field = fieldOf(refusal.code, refusal.about);
    const text = words.refusalWords(refusal.code, factsOf(refusal, body));
    if (field !== null && text !== null) {
      if (!late) {
        goTo.current = field;
      }
      setRefused({ sent, problem: { field, text }, message: null, late });
      return;
    }
    setRefused({
      sent,
      problem: null,
      message:
        text ??
        (refusal.status === 422 ? words.NOT_TAKEN : words.NOT_WORKED_OUT),
      late,
    });
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy || !ready || result === null) {
      return;
    }
    setNotSaved(null);
    setSaving(true);
    // What was worked out is what is sent, and not what the form is read to
    // hold a second time.
    const outcome = await savePlan(user, associationId, savedName, result.body);
    setSaving(false);
    if (outcome.kind === "done") {
      onSaved(outcome.result.reserve_plan_id);
      return;
    }
    const unknown = outcome.kind === "unknown";
    setNotSaved({
      of: JSON.stringify([savedName, result.sent]),
      text: unknown
        ? words.SAVE_UNKNOWN
        : words.saveRefusalWords(
            outcome.refusal,
            factsOf(outcome.refusal, result.body),
          ),
      unknown,
    });
  }

  /** What is said of the last save: of the same plan as it was said, and of
   * another only that the last one may have been saved. */
  function saveNotice() {
    if (notSaved === null) {
      return null;
    }
    if (notSaved.of === wouldSave) {
      return (
        <p className="error" role="alert">
          {notSaved.text}
        </p>
      );
    }
    return notSaved.unknown ? (
      <p className="error" role="alert">
        {words.SAVE_UNKNOWN_CHANGED}{" "}
        <Link
          to={reservePlanAddress(associationId)}
          // The form stays as it is: the list opens beside it.
          target="_blank"
        >
          {words.LOOK_IN_LIST}
        </Link>
      </p>
    ) : null;
  }

  function addThing() {
    const key = nextKey.current;
    nextKey.current += 1;
    goTo.current = thingField(typed.things.length, "name");
    change({ things: [...typed.things, emptyThing(key)] });
  }

  function removeThing(key: number) {
    goTo.current = "plan-add-thing";
    change({
      things: typed.things.filter((thing) => thing.key !== key),
      // The question is asked again, and not moved to another thing.
      ...(typed.question === key ? { question: null } : {}),
    });
  }

  // The sections a saved plan named stay in the choice, though an amendment
  // has replaced one or another study is now the newest.
  const named = from?.sources ?? [];
  const studySections = onFile.data?.study?.sections ?? [];
  const rules = onFile.data?.rules ?? [];
  const whole = wholeYears(years, typed.lastYear);
  const [firstYear] = years;

  return (
    <div className="plan-make">
      <form className="plan-form" noValidate onSubmit={work}>
        <h2>{FORM.heading}</h2>
        {stands()}
        {replaced()}
        {assumed()}
        {compare()}
        {standing?.message && (
          <p className="error" role="alert">
            {standing.message}
          </p>
        )}
        {earlier !== null && (
          <p className="error" role="alert">
            {words.ofEarlierForm(
              earlier.problem?.text ?? earlier.message ?? "",
            )}
          </p>
        )}
        {/* A button that waits is not switched off: that would take the
            keyboard's place from it. A press of it does nothing. */}
        <div className="form-buttons">
          <button type="submit" aria-disabled={busy}>
            {working ? FORM.working : FORM.workOut}
          </button>
          <button
            type="button"
            aria-disabled={saving}
            onClick={() => {
              if (!saving) {
                onCancel();
              }
            }}
          >
            {words.CANCEL}
          </button>
        </div>
      </form>
      <form className="plan-save" noValidate onSubmit={save}>
        <p className="plan-state" role="status">
          {result === null ? "" : fresh ? FORM.workedOut : FORM.changed}
        </p>
        {saveNotice()}
        <TextField
          id="plan-name"
          label={FORM.name}
          value={name}
          problem={nameProblem}
          wide
          onChange={setName}
        />
        <button type="submit" disabled={!ready} aria-disabled={busy}>
          {saving ? FORM.saving : FORM.save}
        </button>
      </form>
      {result !== null && (
        <PlanSheet
          associationId={associationId}
          plan={result.answer.plan}
          sources={result.answer.sources}
          saved={null}
          old={!fresh}
        />
      )}
    </div>
  );

  function stands() {
    return (
      <fieldset className="plan-fields">
        <legend>{FORM.stands}</legend>
        <SelectField
          id={FIELD.period}
          label={FORM.month}
          value={period}
          problem={problemOf(FIELD.period)}
          onChange={setPeriod}
        >
          {closed.map((month) => (
            <option key={month} value={month}>
              {monthInWords(month)}
            </option>
          ))}
        </SelectField>
        {start !== null ? (
          <>
            <p>{words.standsLine(start)}</p>
            <p>{words.booksLine(start)}</p>
          </>
        ) : reading.isFetching ? (
          <p className="plan-quiet">{words.LOADING_START}</p>
        ) : (
          <p className="error" role="alert">
            {words.START_FAILED}{" "}
            <button type="button" onClick={() => reading.refetch()}>
              {words.TRY_AGAIN}
            </button>
          </p>
        )}
        <YearField
          id={FIELD.lastYear}
          label={FORM.lastYear}
          value={typed.lastYear}
          years={lastYears(years)}
          problem={problemOf(FIELD.lastYear)}
          onChange={(lastYear) => change({ lastYear })}
        />
      </fieldset>
    );
  }

  function replaced() {
    return (
      <fieldset className="plan-fields">
        <legend>{FORM.replaced}</legend>
        <div className="plan-beside">
          <div className="plan-things-typed">
            {typed.things.map((thing, place) => row(thing, place))}
            <button
              type="button"
              id="plan-add-thing"
              disabled={typed.things.length >= MAX_THINGS}
              onClick={addThing}
            >
              {FORM.add}
            </button>
          </div>
          <section className="plan-study" aria-label={FORM.onFile}>
            <h3>{FORM.onFile}</h3>
            {study()}
          </section>
        </div>
      </fieldset>
    );
  }

  function study() {
    if (onFile.data === undefined) {
      return onFile.isFetching ? (
        <p className="plan-quiet">{FORM.onFileLoading}</p>
      ) : (
        <p className="error" role="alert">
          {FORM.onFileFailed}{" "}
          <button type="button" onClick={() => onFile.refetch()}>
            {words.TRY_AGAIN}
          </button>
        </p>
      );
    }
    if (onFile.data.study === null) {
      return <p className="plan-quiet">{FORM.noStudy}</p>;
    }
    // The document's own words, as text, with nothing added to them.
    return (
      <>
        <p className="plan-study-title">{onFile.data.study.title}</p>
        {studySections.map((section) => (
          <div key={section.section_number}>
            <h4>
              {section.section_number}. {section.heading}
            </h4>
            <p className="plan-section-words">{section.body}</p>
          </div>
        ))}
      </>
    );
  }

  function row(thing: TypedThing, place: number) {
    const id = (field: Parameters<typeof thingField>[1]) =>
      thingField(place, field);
    const set = (part: Partial<TypedThing>) => changeThing(thing.key, part);
    return (
      <fieldset className="plan-thing" key={thing.key}>
        <legend>{words.thingLegend(place)}</legend>
        <TextField
          id={id("name")}
          label={FORM.what}
          value={thing.name}
          problem={
            lengthProblem(thing.name, MAX_THING) ?? problemOf(id("name"))
          }
          onChange={(name) => set({ name })}
        />
        <div className="plan-pair">
          <TextField
            id={id("cost")}
            label={FORM.cost}
            inputMode="decimal"
            value={thing.cost}
            problem={problemOf(id("cost"))}
            onChange={(cost) => set({ cost })}
          />
          <TextField
            id={id("costYear")}
            label={FORM.costYear}
            inputMode="numeric"
            value={thing.costYear}
            problem={problemOf(id("costYear"))}
            onChange={(costYear) => set({ costYear })}
          />
          <TextField
            id={id("dueYear")}
            label={FORM.dueYear}
            inputMode="numeric"
            value={thing.dueYear}
            problem={problemOf(id("dueYear"))}
            onChange={(dueYear) => set({ dueYear })}
          />
          <TextField
            id={id("again")}
            label={FORM.again}
            inputMode="numeric"
            value={thing.again}
            problem={problemOf(id("again"))}
            onChange={(again) => set({ again })}
          />
        </div>
        <SelectField
          id={id("source")}
          label={FORM.source}
          value={thing.source}
          problem={problemOf(id("source"))}
          // Another section says another thing of its dollars, or nothing:
          // what was chosen of the one before is not carried over to it.
          onChange={(source) => set({ source, saysYear: "" })}
        >
          <option value="">{FORM.noSource}</option>
          {withChosen(studySections, named, thing.source).map((section) => {
            const value = sectionValue(
              section.document_id,
              section.section_number,
            );
            return (
              <option key={value} value={value}>
                {words.sectionWords(section)}
              </option>
            );
          })}
        </SelectField>
        {thing.source !== "" && (
          <Choice
            id={id("says")}
            legend={FORM.whichYear}
            value={thing.saysYear}
            choices={[
              ["yes", FORM.saysSo],
              ["no", FORM.doesNotSay],
            ]}
            problem={problemOf(id("says"))}
            onChange={(saysYear) => set({ saysYear })}
          />
        )}
        {typed.things.length > 1 && (
          <button
            type="button"
            aria-label={words.removeLabel(place, thing.name)}
            onClick={() => removeThing(thing.key)}
          >
            {FORM.remove}
          </button>
        )}
      </fieldset>
    );
  }

  function assumed() {
    const budget = read?.budget ?? null;
    return (
      <fieldset className="plan-fields">
        <legend>{FORM.assumed}</legend>
        <TextField
          id={FIELD.contribution}
          label={FORM.contribution}
          inputMode="decimal"
          value={typed.contribution}
          problem={problemOf(FIELD.contribution)}
          onChange={(contribution) => change({ contribution })}
        />
        {budget !== null && firstYear !== undefined && (
          <p className="plan-budget">
            {words.budgetLine(firstYear, budget.contribution_cents)}{" "}
            <button
              type="button"
              onClick={() =>
                change({ contribution: figureCents(budget.contribution_cents) })
              }
            >
              {FORM.useThis}
            </button>
          </p>
        )}
        <div className="plan-pair">
          <TextField
            id={FIELD.contributionChange}
            label={FORM.contributionChange}
            inputMode="decimal"
            value={typed.contributionChange}
            problem={problemOf(FIELD.contributionChange)}
            onChange={(contributionChange) => change({ contributionChange })}
          />
          <TextField
            id={FIELD.interest}
            label={FORM.interest}
            inputMode="decimal"
            value={typed.interest}
            problem={problemOf(FIELD.interest)}
            onChange={(interest) => change({ interest })}
          />
          <TextField
            id={FIELD.costChange}
            label={FORM.costChange}
            inputMode="decimal"
            value={typed.costChange}
            problem={problemOf(FIELD.costChange)}
            onChange={(costChange) => change({ costChange })}
          />
        </div>
        <p>{FORM.noRates}</p>
        <TextField
          id={FIELD.floor}
          label={FORM.floor}
          inputMode="decimal"
          help={FORM.floorHelp}
          value={typed.floor}
          problem={problemOf(FIELD.floor)}
          onChange={(floor) => change({ floor })}
        />
      </fieldset>
    );
  }

  function compare() {
    const { raise, special, wait } = typed;
    return (
      <fieldset className="plan-fields">
        <legend>{FORM.compare}</legend>
        <SelectField
          id={FIELD.question}
          label={FORM.question}
          value={String(typed.question ?? "")}
          problem={problemOf(FIELD.question)}
          onChange={(key) => change({ question: Number(key) })}
        >
          {typed.question === null && <option value="">{FORM.choose}</option>}
          {typed.things.map((thing, place) => (
            <option key={thing.key} value={thing.key}>
              {thing.name.trim() === ""
                ? words.thingLegend(place)
                : thing.name.trim()}
            </option>
          ))}
        </SelectField>
        <Option
          label={FORM.raise}
          on={raise.on}
          onChange={(on) => change({ raise: { ...raise, on } })}
        >
          <YearField
            id={FIELD.raiseFrom}
            label={FORM.raiseFrom}
            value={raise.from}
            years={whole}
            problem={problemOf(FIELD.raiseFrom)}
            onChange={(from) => change({ raise: { ...raise, from } })}
          />
          <Amount
            howId={FIELD.raiseHow}
            amountId={FIELD.raiseAmount}
            label={FORM.raiseAmount}
            how={raise.how}
            amount={raise.amount}
            problemOf={problemOf}
            onChange={(part) => change({ raise: { ...raise, ...part } })}
          />
        </Option>
        <Option
          label={FORM.special}
          on={special.on}
          onChange={(on) => change({ special: { ...special, on } })}
        >
          <YearField
            id={FIELD.specialYear}
            label={FORM.specialYear}
            value={special.year}
            years={whole}
            problem={problemOf(FIELD.specialYear)}
            onChange={(year) => change({ special: { ...special, year } })}
          />
          <Amount
            howId={FIELD.specialHow}
            amountId={FIELD.specialAmount}
            label={FORM.specialAmount}
            how={special.how}
            amount={special.amount}
            problemOf={problemOf}
            onChange={(part) => change({ special: { ...special, ...part } })}
          />
          <p>
            {FORM.lookFor}{" "}
            <Link
              to={`/associations/${associationId}/documents?${new URLSearchParams({ q: "special assessment" })}`}
              // The form stays as it is: the documents open beside it.
              target="_blank"
            >
              {FORM.look}
            </Link>
          </p>
          <SelectField
            id={FIELD.specialSection}
            label={FORM.specialSection}
            value={special.section}
            problem={problemOf(FIELD.specialSection)}
            onChange={(section) => change({ special: { ...special, section } })}
          >
            <option value="">{FORM.noSource}</option>
            {withChosen(rules, named, special.section).map((section) => {
              const value = sectionValue(
                section.document_id,
                section.section_number,
              );
              return (
                <option key={value} value={value}>
                  {words.sectionWords(section)}
                </option>
              );
            })}
          </SelectField>
        </Option>
        <Option
          label={FORM.wait}
          on={wait.on}
          onChange={(on) => change({ wait: { ...wait, on } })}
        >
          <YearField
            id={FIELD.waitUntil}
            label={FORM.waitUntil}
            value={wait.until}
            years={whole}
            problem={problemOf(FIELD.waitUntil)}
            onChange={(until) => change({ wait: { ...wait, until } })}
          />
          <TextField
            id={FIELD.waitAdded}
            label={FORM.waitAdded}
            inputMode="decimal"
            help={FORM.waitHelp}
            value={wait.added}
            problem={problemOf(FIELD.waitAdded)}
            onChange={(added) => change({ wait: { ...wait, added } })}
          />
        </Option>
      </fieldset>
    );
  }
}

// --- Fields ---------------------------------------------------------------------

type FieldProps = {
  id: string;
  label: string;
  value: string;
  help?: string;
  problem?: string | null;
  onChange: (value: string) => void;
};

/** What a field is described by: its help and what is wrong with it. */
function describedBy(id: string, help?: string, problem?: string | null) {
  const ids = [
    ...(help === undefined ? [] : [`${id}-help`]),
    ...(problem ? [`${id}-problem`] : []),
  ];
  return ids.length === 0 ? undefined : ids.join(" ");
}

function Notes({
  id,
  help,
  problem,
}: Pick<FieldProps, "id" | "help" | "problem">) {
  return (
    <>
      {help !== undefined && (
        <p className="plan-quiet" id={`${id}-help`}>
          {help}
        </p>
      )}
      {problem && (
        <p className="error plan-problem" id={`${id}-problem`}>
          {problem}
        </p>
      )}
    </>
  );
}

function TextField({
  id,
  label,
  value,
  help,
  problem,
  wide = false,
  onChange,
  ...input
}: FieldProps & {
  /** Whether the box is as wide as a long name needs. */
  wide?: boolean;
  inputMode?: HTMLAttributes<HTMLInputElement>["inputMode"];
}) {
  return (
    <div className={wide ? "plan-field plan-wide" : "plan-field"}>
      <label htmlFor={id}>{label}</label>
      <input
        {...input}
        id={id}
        className="plan-box"
        type="text"
        autoComplete="off"
        value={value}
        aria-invalid={problem ? true : undefined}
        aria-describedby={describedBy(id, help, problem)}
        onChange={(event) => onChange(event.target.value)}
      />
      <Notes id={id} help={help} problem={problem} />
    </div>
  );
}

function SelectField({
  id,
  label,
  value,
  help,
  problem,
  onChange,
  children,
}: FieldProps & { children: ReactNode }) {
  return (
    <div className="plan-field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        className="plan-box"
        value={value}
        aria-invalid={problem ? true : undefined}
        aria-describedby={describedBy(id, help, problem)}
        onChange={(event) => onChange(event.target.value)}
      >
        {children}
      </select>
      <Notes id={id} help={help} problem={problem} />
    </div>
  );
}

/** A choice of the plan's years. A year that was chosen and is no longer
 * offered, as after another month was chosen, stays the choice. */
function YearField({
  years,
  ...field
}: FieldProps & { years: readonly PlanYearRef[] }) {
  const offered = years.some((year) => String(year.year) === field.value);
  return (
    <SelectField {...field}>
      <option value="">{FORM.choose}</option>
      {years.map((year) => (
        <option key={year.year} value={year.year}>
          {words.rowName(year)}
        </option>
      ))}
      {field.value !== "" && !offered && (
        <option value={field.value}>{field.value}</option>
      )}
    </SelectField>
  );
}

/** A choice of a few, none of them chosen at first. */
function Choice<Value extends string>({
  id,
  legend,
  value,
  choices,
  problem,
  onChange,
}: {
  id: string;
  legend: string;
  value: Value | "";
  choices: readonly (readonly [Value, string])[];
  problem: string | null;
  onChange: (value: Value) => void;
}) {
  return (
    <fieldset
      className="plan-choice"
      aria-describedby={describedBy(id, undefined, problem)}
    >
      <legend>{legend}</legend>
      {choices.map(([one, label], place) => (
        <label className="plan-pick" key={one}>
          <input
            type="radio"
            className="plan-tick"
            // The first is where the keyboard goes when none is chosen.
            id={place === 0 ? id : `${id}-${one}`}
            name={id}
            value={one}
            checked={value === one}
            onChange={() => onChange(one)}
          />
          {label}
        </label>
      ))}
      <Notes id={id} problem={problem} />
    </fieldset>
  );
}

/** An option of the plan behind its box. */
function Option({
  label,
  on,
  onChange,
  children,
}: {
  label: string;
  on: boolean;
  onChange: (on: boolean) => void;
  children: ReactNode;
}) {
  return (
    <div className="plan-option-typed">
      <label className="plan-pick">
        <input
          type="checkbox"
          className="plan-tick"
          checked={on}
          onChange={(event) => onChange(event.target.checked)}
        />
        {label}
      </label>
      {on && <div className="plan-option-fields">{children}</div>}
    </div>
  );
}

/** The least that does it, or an amount. */
function Amount({
  howId,
  amountId,
  label,
  how,
  amount,
  problemOf,
  onChange,
}: {
  howId: string;
  amountId: string;
  label: string;
  how: HowMuch;
  amount: string;
  problemOf: (field: string) => string | null;
  onChange: (part: { how?: HowMuch; amount?: string }) => void;
}) {
  return (
    <>
      <Choice
        id={howId}
        legend={FORM.howMuch}
        value={how}
        choices={[
          ["least", FORM.least],
          ["amount", FORM.amount],
        ]}
        problem={problemOf(howId)}
        onChange={(chosen) => onChange({ how: chosen })}
      />
      {how === "amount" && (
        <TextField
          id={amountId}
          label={label}
          inputMode="decimal"
          value={amount}
          problem={problemOf(amountId)}
          onChange={(typed) => onChange({ amount: typed })}
        />
      )}
    </>
  );
}
