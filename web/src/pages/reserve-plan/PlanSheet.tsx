// A reserve plan, the same for a result and for a saved one
// (docs/specs/f1-reserve-fund-planner.md, "The plan"): the question and its
// answer, the years, what each option asks, how the plan as it is comes
// about, what was assumed, what happened since, and how it is worked out.
//
// Every figure is drawn as it was sent, in its place: nothing here adds,
// takes away, divides or rounds an amount, compares two of them, or looks
// for the lowest. The sentences are those of `planWords.ts`. A name, a
// title and a section's words are text and are shown as text.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { tableCents } from "../../money";
import { pillClass, RESERVE_YEAR, SECTION } from "../../states";
import { sectionAddress } from "../owner-emails/reading";
import { makerText, utcDay } from "../packetText";
import { FundLines, LevelMark, LineMark, type LineName } from "./FundLines";
import * as words from "./planWords";
import type {
  Charge,
  Plan,
  PlanReading,
  PlanYear,
  Projection,
  Since,
  Source,
} from "./types";

/** An option as the page draws it: its name, its line and its result. */
type Option = { line: LineName; name: string; projection: Projection };

/** The options that were asked for, in the order of the form. */
function optionsOf(plan: Plan): Option[] {
  const options: Option[] = [];
  if (plan.raise_dues !== null) {
    options.push({
      line: "raise_dues",
      name: words.raiseName(plan),
      projection: plan.raise_dues,
    });
  }
  if (plan.special_assessment !== null) {
    options.push({
      line: "special",
      name: words.specialName(plan),
      projection: plan.special_assessment,
    });
  }
  if (plan.wait !== null) {
    options.push({
      line: "wait",
      name: words.waitName(plan),
      projection: plan.wait,
    });
  }
  return options;
}

export function PlanSheet({
  associationId,
  plan,
  sources,
  saved,
  old = false,
}: {
  associationId: string;
  plan: Plan;
  sources: Source[];
  /** The saved plan the sheet is of, or null for a result. */
  saved: PlanReading | null;
  /** Whether the form a result was worked out from has changed since. */
  old?: boolean;
}) {
  const options = optionsOf(plan);
  return (
    <div className={old ? "plan-sheet plan-old" : "plan-sheet"}>
      {old && <p className="plan-old-note">{words.FORM.old}</p>}
      <Question plan={plan} />
      <Years plan={plan} options={options} />
      {options.length > 0 && (
        <Asks
          associationId={associationId}
          plan={plan}
          options={options}
          sources={sources}
        />
      )}
      <ComesAbout plan={plan} />
      <Assumed
        associationId={associationId}
        plan={plan}
        sources={sources}
        saved={saved}
      />
      {saved !== null && <Happened plan={plan} since={saved.since} />}
      <Part title={words.HOW}>
        <p>{words.HOW_LINES.join(" ")}</p>
        <p>{words.WHAT_IT_IS_NOT}</p>
      </Part>
    </div>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="plan-part">
      <h3 className="plan-part-title">{title}</h3>
      {children}
    </section>
  );
}

function Question({ plan }: { plan: Plan }) {
  const { answer } = plan.as_it_is;
  if (answer === null) {
    return null;
  }
  const { first, then } = words.answerWords(plan, answer);
  return (
    <section className="plan-part plan-answer">
      <h3 className="plan-question">{words.questionLine(plan, answer)}</h3>
      <p className="plan-first">{first}</p>
      <p>{then.join(" ")}</p>
      <p className="plan-quiet">{words.NOT_A_FORECAST}</p>
    </section>
  );
}

// --- Year by year -------------------------------------------------------------

/** What a year ends with, and under it its state and what it leans on. */
function Closing({ year }: { year: PlanYear }) {
  return (
    <>
      <span className="plan-figure">{tableCents(year.closing_cents)}</span>
      {year.state !== "ok" && (
        <span className={pillClass(RESERVE_YEAR[year.state])}>
          {RESERVE_YEAR[year.state].text}
        </span>
      )}
      {year.depends_on_timing && (
        <span className="plan-timing">{words.TIMING}</span>
      )}
    </>
  );
}

function Years({ plan, options }: { plan: Plan; options: Option[] }) {
  const columns: Option[] = [
    { line: "as_it_is", name: words.AS_IT_IS, projection: plan.as_it_is },
    ...options,
  ];
  const belowZero = columns.some(({ projection }) =>
    projection.years.some((year) => year.state === "below_zero"),
  );
  const floor = plan.inputs.floor_cents;
  return (
    <Part title={words.YEAR_BY_YEAR}>
      <p>{words.YEARS_NOTE}</p>
      <FundLines plan={plan} />
      <ul className="plan-levels">
        <li>
          <LevelMark name="zero" /> {words.ZERO_LINE}
        </li>
        {floor !== null && (
          <li>
            <LevelMark name="floor" /> {words.floorLine(floor)}
          </li>
        )}
      </ul>
      <div className="table-card plan-table">
        <table className="plan-years" aria-label={words.YEAR_BY_YEAR}>
          <thead>
            <tr>
              <th scope="col">{words.YEAR}</th>
              {columns.map((column) => (
                <th scope="col" className="number" key={column.line}>
                  <LineMark name={column.line} />
                  <span className="plan-column">{column.name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {plan.as_it_is.years.map((row) => (
              <tr key={row.year}>
                <th scope="row" className="row-heading">
                  {words.rowName(row)}
                </th>
                {columns.map(({ line, projection }) => {
                  // An option for which no amount was found has no years:
                  // its cells stay empty, and why stands under the table of
                  // what each asks.
                  const year = projection.years.find(
                    (one) => one.year === row.year,
                  );
                  return (
                    <td className="number" key={line}>
                      {year !== undefined && <Closing year={year} />}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {belowZero && <p>{words.BELOW_ZERO_NOTE}</p>}
    </Part>
  );
}

// --- What each asks -----------------------------------------------------------

/** The rows of the table for one option, in the order of `asksRows`. */
function asksOf(plan: Plan, line: LineName): ReactNode[] {
  const cost = (projection: Projection): string => {
    // What the thing costs in the year the answer is about, as sent.
    const { answer } = projection;
    const entry = projection.years
      .find((year) => year.year === answer?.year)
      ?.work.find((one) => one.component === answer?.component);
    return entry === undefined ? "" : words.dollars(entry.cents);
  };
  const ends = (projection: Projection): string => {
    const last = projection.years.at(-1);
    return last === undefined ? "" : words.endsWords(last.closing_cents);
  };
  const { raise_dues: raise, special_assessment: special, wait } = plan;
  if (line === "raise_dues" && raise !== null) {
    return [
      words.raiseForAHome(plan, raise),
      words.throughLastYear(raise),
      raise.counted_cents === null
        ? ""
        : words.raiseCounted(plan, raise.counted_cents),
      cost(raise),
      words.lowestWords(plan, raise),
      ends(raise),
    ];
  }
  if (line === "special" && special !== null) {
    return [
      words.specialForAHome(special),
      words.throughLastYear(special),
      special.counted_cents === null
        ? ""
        : words.specialCounted(special.counted_cents),
      cost(special),
      words.lowestWords(plan, special),
      ends(special),
    ];
  }
  if (line === "wait" && wait !== null) {
    return [
      words.NO_CHARGE,
      words.NO_CHARGE,
      words.NOTHING_ADDED,
      words.waitCosts(wait),
      words.lowestWords(plan, wait),
      ends(wait),
    ];
  }
  return [];
}

function asksRows(plan: Plan): string[] {
  return [
    words.ONE_HOME,
    words.byTheEnd(plan),
    words.COUNTED,
    words.thingCosts(plan),
    words.LOWEST,
    words.lastYearEnds(plan),
  ];
}

/** The charge of an option that has one. */
function chargeOf(plan: Plan, line: LineName): Charge | null {
  return line === "raise_dues"
    ? plan.raise_dues
    : line === "special"
      ? plan.special_assessment
      : null;
}

function Asks({
  associationId,
  plan,
  options,
  sources,
}: {
  associationId: string;
  plan: Plan;
  options: Option[];
  sources: Source[];
}) {
  const rows = asksRows(plan);
  const columns = options.map((option) => ({
    ...option,
    none: chargeOf(plan, option.line)?.none ?? null,
    cells: asksOf(plan, option.line),
  }));
  const chosen = plan.inputs.special_assessment;
  const section =
    chosen === null
      ? undefined
      : sources.find(
          (one) =>
            one.document_id === chosen.document_id &&
            one.section_number === chosen.section_number,
        );
  return (
    <Part title={words.ASKS}>
      <div className="table-card plan-table">
        <table className="plan-asks" aria-label={words.ASKS}>
          <thead>
            <tr>
              <td />
              {columns.map((column) => (
                <th scope="col" key={column.line}>
                  <LineMark name={column.line} />
                  <span className="plan-column">{column.name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, place) => (
              <tr key={row}>
                <th scope="row" className="row-heading">
                  {row}
                </th>
                {columns.map((column) => (
                  <td className="plan-ask" key={column.line}>
                    {column.none === null
                      ? column.cells[place]
                      : place === 0
                        ? words.NONE_FOUND
                        : ""}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Parts plan={plan} />
      {section !== undefined && (
        <div className="plan-section">
          <p>
            <Link
              to={sectionAddress(
                associationId,
                section.document_id,
                section.section_number,
              )}
            >
              {words.sectionLead(section)}
            </Link>{" "}
            <Replaced source={section} />
          </p>
          <blockquote className="plan-section-words">{section.body}</blockquote>
        </div>
      )}
      <p>{words.NOT_WEIGHED}</p>
      {options.map(({ line, name, projection }) => (
        <OptionWords
          key={line}
          plan={plan}
          line={line}
          name={name}
          projection={projection}
        />
      ))}
    </Part>
  );
}

/** What is said of one option under the table: why no amount was found or
 * that none is needed, its own answer, what waiting adds, and that its
 * amount is the least where that was asked for and found. */
function OptionWords({
  plan,
  line,
  name,
  projection,
}: {
  plan: Plan;
  line: LineName;
  name: string;
  projection: Projection;
}) {
  const charge = chargeOf(plan, line);
  const said: string[] = [];
  if (charge !== null && charge.none !== null) {
    said.push(
      words.noneWords(
        plan,
        line === "raise_dues" ? "raise_dues" : "special_assessment",
        charge.none,
      ),
    );
  }
  if (charge?.worked_out === true && charge.asked_cents === 0) {
    said.push(words.nothingMore(plan));
  }
  if (projection.answer !== null) {
    const { first, then } = words.answerWords(plan, projection.answer);
    said.push(first, ...then);
  }
  if (line === "wait" && plan.wait !== null) {
    said.push(words.waitSplit(plan, plan.wait));
  }
  const counted = charge === null ? null : words.countedLine(name, charge);
  const least = charge?.worked_out === true && charge.none === null;
  return (
    <div className="plan-option">
      <h4>{name}</h4>
      <p>{said.join(" ")}</p>
      {least && <p>{words.leastLine(plan)}</p>}
      {counted !== null && <p>{counted}</p>}
    </div>
  );
}

function Replaced({ source }: { source: Source }) {
  return source.replaced ? (
    <span className={pillClass(SECTION.replaced)}>{SECTION.replaced.text}</span>
  ) : null;
}

/** The homes' parts: a line for the homes that are billed alike. */
function Parts({ plan }: { plan: Plan }) {
  const raise = plan.raise_dues?.none === null ? plan.raise_dues : null;
  const special =
    plan.special_assessment?.none === null ? plan.special_assessment : null;
  if (raise === null && special === null) {
    return null;
  }
  const without = words.noPartsLine(plan.start);
  const lines = (raise ?? special)?.parts ?? null;
  if (without !== null || lines === null) {
    return without === null ? null : <p>{without}</p>;
  }
  const many = lines.length > words.MOST_LINES;
  // The lines come in the order of what is billed, the least first.
  const drawn = lines
    .map((line, place) => ({ line, place }))
    .filter(({ place }) => !many || place === 0 || place === lines.length - 1);
  return (
    <>
      <h4>{words.PARTS}</h4>
      {many && <p>{words.manyAmounts(lines.length)}</p>}
      <div className="table-card plan-table">
        <table className="plan-parts" aria-label={words.PARTS}>
          <thead>
            <tr>
              <th scope="col" className="number plan-long">
                {words.HOMES}
              </th>
              <th scope="col" className="number plan-long">
                {words.billedFor(plan.start)}
              </th>
              {raise !== null && (
                <>
                  <th scope="col" className="number plan-long">
                    {words.partOfRaise(plan)}
                  </th>
                  <th scope="col" className="number plan-long">
                    {words.raiseThrough(plan)}
                  </th>
                </>
              )}
              {special !== null && (
                <th scope="col" className="number plan-long">
                  {words.PART_OF_SPECIAL}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {drawn.map(({ line, place }) => {
              const ofRaise = raise?.parts?.[place];
              const ofSpecial = special?.parts?.[place];
              return (
                <tr key={place}>
                  <td className="number">{line.homes}</td>
                  <td className="number">
                    {tableCents(line.assessment_cents)}
                  </td>
                  {raise !== null && (
                    <>
                      <td className="number">
                        {ofRaise && tableCents(ofRaise.part_cents)}
                      </td>
                      <td className="number">
                        {ofRaise && tableCents(ofRaise.through_last_year_cents)}
                      </td>
                    </>
                  )}
                  {special !== null && (
                    <td className="number">
                      {ofSpecial && tableCents(ofSpecial.part_cents)}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="plan-quiet">{words.PARTS_NOTE}</p>
    </>
  );
}

// --- How the plan as it is comes about ----------------------------------------

function ComesAbout({ plan }: { plan: Plan }) {
  const notCounted = words.notCounted(plan);
  return (
    <Part title={words.COMES_ABOUT}>
      <div className="table-card plan-table">
        <table className="plan-about" aria-label={words.COMES_ABOUT}>
          <thead>
            <tr>
              <th scope="col">{words.YEAR}</th>
              {Object.values(words.COLUMNS).map((column) => (
                <th scope="col" className="number" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {plan.as_it_is.years.map((year) => (
              <tr key={year.year}>
                <th scope="row" className="row-heading">
                  {words.rowName(year)}
                </th>
                <td className="number">{tableCents(year.opening_cents)}</td>
                <td className="number">{tableCents(year.interest_cents)}</td>
                <td className="number">
                  {tableCents(year.contribution_cents)}
                </td>
                <td className="number">
                  <span className="plan-figure">
                    {tableCents(year.work_cents)}
                  </span>
                  {year.work.map((one) => (
                    <span className="plan-work" key={one.component}>
                      {words.nameOf(plan, one.component)}{" "}
                      <span className="nowrap">{tableCents(one.cents)}</span>
                    </span>
                  ))}
                </td>
                <td className="number">{tableCents(year.closing_cents)}</td>
                <td className="number">{tableCents(year.before_dues_cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {notCounted !== null && <p>{notCounted}</p>}
    </Part>
  );
}

// --- What was assumed ---------------------------------------------------------

function Assumed({
  associationId,
  plan,
  sources,
  saved,
}: {
  associationId: string;
  plan: Plan;
  sources: Source[];
  saved: PlanReading | null;
}) {
  const { inputs, start } = plan;
  const labels = words.ASSUMED_LABELS;
  const facts: [string, string][] = [
    [labels.start, words.standsLine(start)],
    [labels.contribution, words.dollars(inputs.contribution_yearly_cents)],
    [labels.change, words.percentWords(inputs.contribution_change_bps)],
    [labels.interest, words.percentWords(inputs.interest_bps)],
    [labels.costs, words.percentWords(inputs.cost_change_bps)],
    [
      labels.floor,
      inputs.floor_cents === null
        ? words.NO_FLOOR
        : words.dollars(inputs.floor_cents),
    ],
    [labels.last, words.yearName(plan, inputs.last_year)],
  ];
  if (inputs.raise_dues !== null) {
    facts.push([words.raiseName(plan), words.raiseAssumed(plan)]);
  }
  if (inputs.special_assessment !== null) {
    facts.push([words.specialName(plan), words.specialAssumed(plan)]);
  }
  if (inputs.wait !== null) {
    facts.push([words.waitName(plan), words.waitAssumed(plan)]);
  }
  return (
    <Part title={words.ASSUMED}>
      <dl className="plan-facts">
        {facts.map(([label, value]) => (
          <div className="plan-fact" key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="table-card plan-table">
        <table className="plan-things" aria-label={words.THINGS}>
          <thead>
            <tr>
              {words.THING_COLUMNS.map((column) => (
                <th scope="col" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {inputs.components.map((component, place) => {
              const source = sources.find(
                (one) =>
                  one.document_id === component.document_id &&
                  one.section_number === component.section_number,
              );
              return (
                // No two things of a plan have one name.
                <tr key={component.name}>
                  <th scope="row" className="row-heading">
                    {component.name}
                  </th>
                  <td>
                    <span className="plan-figure">
                      {tableCents(component.cost_cents)}
                    </span>
                    <span className="plan-basis">
                      {words.basisWords(component, source?.kind ?? null)}
                    </span>
                    {component.document_id !== null &&
                      component.section_number !== null && (
                        <Link
                          className="plan-source"
                          to={sectionAddress(
                            associationId,
                            component.document_id,
                            component.section_number,
                          )}
                        >
                          {words.SOURCE_LINK}
                        </Link>
                      )}
                    {source !== undefined && <Replaced source={source} />}
                  </td>
                  <td>
                    <span className="plan-figure">
                      {words.yearName(plan, component.due_year)}
                    </span>
                    {place === inputs.question && (
                      <span className="plan-basis">{words.YEAR_ASKED}</span>
                    )}
                  </td>
                  <td>
                    {component.every_years === null
                      ? words.ONCE
                      : words.everyYears(component.every_years)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {saved !== null && (
        <p>{words.savedBy(makerText(saved.made_by), utcDay(saved.made_at))}</p>
      )}
    </Part>
  );
}

// --- What happened since ------------------------------------------------------

function Happened({ plan, since }: { plan: Plan; since: Since }) {
  return (
    <Part title={words.SINCE}>
      <p>{words.closedLine(since)}</p>
      {since.years.length === 0 ? (
        <p>{words.NO_YEAR_CLOSED}</p>
      ) : (
        <div className="table-card plan-table">
          <table className="plan-since" aria-label={words.SINCE}>
            <thead>
              <tr>
                <th scope="col">{words.YEAR}</th>
                {words.SINCE_COLUMNS.map((column, place) => (
                  <th
                    scope="col"
                    className={place === 0 ? undefined : "number"}
                    key={column}
                  >
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            {since.years.map((year) => {
              const planned = plan.as_it_is.years.find(
                (one) => one.year === year.year,
              );
              return (
                <tbody key={year.year}>
                  <tr>
                    <th
                      scope="rowgroup"
                      className="row-heading"
                      rowSpan={planned === undefined ? 1 : 2}
                    >
                      {words.yearName(plan, year.year)}
                    </th>
                    <td>{words.THE_BOOKS}</td>
                    <td className="number">{tableCents(year.came_in_cents)}</td>
                    <td className="number">
                      {tableCents(year.interest_cents)}
                    </td>
                    <td className="number">{tableCents(year.spent_cents)}</td>
                    <td className="number">{tableCents(year.closing_cents)}</td>
                    <td className="number">
                      {tableCents(year.closing_less_plan_cents)}
                    </td>
                  </tr>
                  {planned !== undefined && (
                    <tr>
                      <td>{words.THE_PLAN}</td>
                      <td className="number">
                        {tableCents(planned.contribution_cents)}
                      </td>
                      <td className="number">
                        {tableCents(planned.interest_cents)}
                      </td>
                      <td className="number">
                        {tableCents(planned.work_cents)}
                      </td>
                      <td className="number">
                        {tableCents(planned.closing_cents)}
                      </td>
                      <td />
                    </tr>
                  )}
                </tbody>
              );
            })}
          </table>
        </div>
      )}
    </Part>
  );
}
