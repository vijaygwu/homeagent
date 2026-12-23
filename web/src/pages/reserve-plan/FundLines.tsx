// The drawing of the years (docs/specs/f1-reserve-fund-planner.md, "The
// drawing"): a line for what the fund holds at the end of each year, one for
// the plan as it is and one for each option, with a line at zero and one at
// the floor. Under it stand the years, as many as have room, and no
// amount. It is hidden from assistive technology: all it shows stands in the
// table under it, whose headings carry the same marks.
//
// Each line has a colour of its own, a dash of its own and a point of its
// own shape, so that it reads without colour: the last stands open, since its
// colour is the nearest to another's. None has the colour of a state, green,
// amber or red, which would weigh one option against another.
//
// What is divided here is a place in the picture and never an amount.
import { yearMark } from "./planWords";
import type { Plan, Projection } from "./types";

export type LineName = "as_it_is" | "raise_dues" | "special" | "wait";

/** A size the drawing is made in. The style sheet shows one of the two: the
 * small one is as high as it is because a point is as large in it as in the
 * other. */
type Size = {
  name: "large" | "small";
  width: number;
  height: number;
  /** Room at either side: half a year's name. */
  side: number;
};
const SIZES: readonly Size[] = [
  { name: "large", width: 720, height: 262, side: 26 },
  { name: "small", width: 360, height: 300, side: 22 },
];
/** Room for a point at the top and at the foot. */
const ROOM = 10;
/** Room for the years under the lines. */
const FOOT = 22;
/** How wide a letter of a year is at most, and the space between two years. */
const LETTER = 7;
const SPACE = 4;

/** Every how many years one is named: each, every second or every fifth. */
function stepOf(apart: number, letters: number): number {
  const wide = letters * LETTER + SPACE;
  return [1, 2].find((step) => step * apart >= wide) ?? 5;
}

/** A line's point, at a place. */
function Point({ name, x, y }: { name: LineName; x: number; y: number }) {
  const className = `plan-point plan-point-${name}`;
  switch (name) {
    case "as_it_is":
      return <circle className={className} cx={x} cy={y} r={4} />;
    case "raise_dues":
      return (
        <rect className={className} x={x - 4} y={y - 4} width={8} height={8} />
      );
    case "special":
      return (
        <path
          className={className}
          d={`M${x} ${y - 5}L${x + 5} ${y + 4}L${x - 5} ${y + 4}Z`}
        />
      );
    case "wait":
      return (
        <path
          className={className}
          d={`M${x} ${y - 5.5}L${x + 5.5} ${y}L${x} ${y + 5.5}L${x - 5.5} ${y}Z`}
        />
      );
  }
}

/** The mark of a line, as a heading of the table carries it. */
export function LineMark({ name }: { name: LineName }) {
  return (
    <svg
      className="plan-mark"
      width="44"
      height="14"
      viewBox="0 0 44 14"
      aria-hidden="true"
      focusable="false"
    >
      <path className={`plan-line plan-line-${name}`} d="M1 7H43" />
      <Point name={name} x={22} y={7} />
    </svg>
  );
}

/** The mark of the line at zero or at the floor. */
export function LevelMark({ name }: { name: "zero" | "floor" }) {
  return (
    <svg
      className="plan-mark"
      width="44"
      height="14"
      viewBox="0 0 44 14"
      aria-hidden="true"
      focusable="false"
    >
      <path className={`plan-level plan-level-${name}`} d="M1 7H43" />
    </svg>
  );
}

export function FundLines({ plan }: { plan: Plan }) {
  return SIZES.map((size) => (
    <Drawing key={size.name} plan={plan} size={size} />
  ));
}

function Drawing({ plan, size }: { plan: Plan; size: Size }) {
  const { width, side } = size;
  const foot = size.height - FOOT;
  const lines: { name: LineName; projection: Projection | null }[] = [
    { name: "as_it_is", projection: plan.as_it_is },
    { name: "raise_dues", projection: plan.raise_dues },
    { name: "special", projection: plan.special_assessment },
    { name: "wait", projection: plan.wait },
  ];
  const floor = plan.inputs.floor_cents;
  const levels = [
    0,
    ...(floor === null ? [] : [floor]),
    ...lines.flatMap(
      ({ projection }) =>
        projection?.years.map((year) => year.closing_cents) ?? [],
    ),
  ];
  const top = Math.max(...levels);
  const bottom = Math.min(...levels);
  // Every level alike would divide by nothing: the lines then lie flat.
  const height = top - bottom || 1;
  const steps = Math.max(plan.as_it_is.years.length - 1, 1);

  const apart = (width - 2 * side) / steps;
  const across = (place: number) => side + place * apart;
  const down = (level: number) =>
    ROOM + ((top - level) / height) * (foot - 2 * ROOM);
  const at = (value: number) => value.toFixed(1);
  const marks = plan.as_it_is.years.map(yearMark);
  const step = stepOf(apart, Math.max(...marks.map((mark) => mark.length)));

  return (
    <svg
      className={`plan-lines plan-lines-${size.name}`}
      viewBox={`0 0 ${width} ${size.height}`}
      aria-hidden="true"
      focusable="false"
    >
      {plan.as_it_is.years.map((year, place) => (
        <path
          key={year.year}
          className="plan-year-line"
          d={`M${at(across(place))} ${ROOM}V${foot - ROOM}`}
        />
      ))}
      {marks.map(
        (mark, place) =>
          place % step === 0 && (
            <text
              key={mark}
              className="plan-year-mark"
              x={at(across(place))}
              y={size.height - 5}
            >
              {mark}
            </text>
          ),
      )}
      <path
        className="plan-level plan-level-zero"
        d={`M${side} ${at(down(0))}H${width - side}`}
      />
      {floor !== null && (
        <path
          className="plan-level plan-level-floor"
          d={`M${side} ${at(down(floor))}H${width - side}`}
        />
      )}
      {lines.map(({ name, projection }) => {
        if (projection === null || projection.years.length === 0) {
          return null;
        }
        const points = projection.years.map((year, place) => ({
          year: year.year,
          x: Number(at(across(place))),
          y: Number(at(down(year.closing_cents))),
        }));
        return (
          <g key={name}>
            <path
              className={`plan-line plan-line-${name}`}
              d={points
                .map(({ x, y }, place) => `${place === 0 ? "M" : "L"}${x} ${y}`)
                .join("")}
            />
            {points.map(({ year, x, y }) => (
              <Point key={year} name={name} x={x} y={y} />
            ))}
          </g>
        );
      })}
    </svg>
  );
}
