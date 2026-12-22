// A reserve plan as the page draws it
// (docs/specs/f1-reserve-fund-planner.md, "The plan", criteria 29, 31, 32
// and 33).
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, test } from "vitest";
import { PlanSheet } from "./PlanSheet";
import { ASSOCIATION, example, examplePlan } from "./support";
import type { PlanReading } from "./types";

function draw(reading: PlanReading, saved = true) {
  return render(
    <MemoryRouter>
      <PlanSheet
        associationId={ASSOCIATION.id}
        plan={reading.plan}
        sources={reading.sources}
        saved={saved ? reading : null}
      />
    </MemoryRouter>,
  );
}

/** The rows of a table as the texts of their cells. */
function rowsOf(name: string): string[][] {
  return Array.from(
    screen.getByRole("table", { name }).querySelectorAll("tr"),
  ).map((row) =>
    Array.from(row.children).map((cell) => cell.textContent ?? ""),
  );
}

const THINGS = "What will be replaced";
const SINCE = "What happened since";
const ABOUT = "How the plan as it is comes about";
const PARTS = "What the homes would pay";

// protects=the founder's table of what each option asks, row by row, in the order of the form;
// fails_when=a figure stands under another option or in another row, a row is missing or reworded, or the options change places;
// no_claim=the figures are the example's file.
test("what each option asks is the founder's table", () => {
  draw(example());
  expect(rowsOf("What each asks")).toEqual([
    [
      "",
      "Raise dues from 2027",
      "A special assessment in 2029",
      "Wait until 2032",
    ],
    ["One home pays", "$9.68 more a month", "$468.16 once", "No added charge"],
    [
      "By the end of 2035, one home has paid",
      "$1,045.44 more",
      "$468.16 more",
      "No added charge",
    ],
    ["The plan counts", "$2,323.20 a year", "$9,363.20 once", "Nothing"],
    [
      "Roofing costs",
      "$95,543.50",
      "$95,543.50",
      "$118,793.84, which is $23,250.34 more",
    ],
    [
      "The lowest year ends with",
      "$5,000.42, in 2030",
      "$5,000.09, in 2030",
      "$5,562.79, in 2032",
    ],
    ["2035 ends with", "$91,734.75", "$79,764.65", "$49,777.75"],
  ]);
  const page = document.body.textContent ?? "";
  expect(page).toContain(
    "The least that keeps every year at or above $5,000.00, worked out and not advised.",
  );
  expect(page).toContain(
    "None of these is recommended. The product does not weigh them.",
  );
  // The spec's order: the table, the homes' parts, the section, that none is
  // recommended, and then the options one by one.
  const [table, parts, section, denied, first] = [
    screen.getByRole("table", { name: "What each asks" }),
    screen.getByRole("table", { name: PARTS }),
    document.querySelector("blockquote"),
    screen.getByText(/^None of these is recommended/),
    document.querySelector(".plan-option"),
  ];
  const order = [table, parts, section, denied, first];
  for (const [place, one] of order.slice(1).entries()) {
    expect(
      (order[place]?.compareDocumentPosition(one as Node) ?? 0) &
        Node.DOCUMENT_POSITION_FOLLOWING,
      `part ${place + 1}`,
    ).toBeTruthy();
  }
});

/** What stands under each option's own name. */
function optionsSaid(): string[] {
  return Array.from(document.querySelectorAll(".plan-option")).map(
    (one) => one.textContent ?? "",
  );
}

// protects=what is said of an amount: that one was the least and was found, or that it was asked for, under its own option and no other;
// fails_when=an amount that was found is said to have been asked for, the line of the least stands under an amount that was typed, under waiting, or where none was found, or is missing where one was;
// no_claim=what the least is is the server's.
test("the least is said under the option it is of, and only where it was found", () => {
  const least = "The least that keeps every year at or above $5,000.00";
  const { unmount } = draw(example());
  let [raise, special, wait] = optionsSaid();
  expect(raise).toContain(least);
  expect(raise).toContain(
    "$2,322.00 is the least that was found, and $2,323.20 is counted",
  );
  expect(special).toContain(least);
  expect(special).toContain("$9,363.10 is the least that was found");
  expect(wait).not.toContain(least);
  expect(document.body.textContent).not.toContain("was asked for");
  unmount();

  const typed = example();
  if (typed.plan.raise_dues) {
    typed.plan.raise_dues.worked_out = false;
  }
  draw(typed);
  [raise, special, wait] = optionsSaid();
  expect(raise).not.toContain("least");
  expect(raise).toContain("$2,322.00 was asked for, and $2,323.20 is counted");
  expect(special).toContain(least);
});

// protects=criterion 29: the page works out no figure: each is drawn as it was sent, in its place, though they do not agree with one another;
// fails_when=the page adds up a year, takes the books from the plan, adds what waiting costs, finds the lowest year itself, or multiplies a home's part;
// no_claim=figures no server sends.
test("figures that do not agree are each drawn as they were sent", () => {
  const reading = example();
  const { plan } = reading;
  const [first] = plan.as_it_is.years;
  const { raise_dues: raise, wait } = plan;
  if (!first || !raise || !wait || !raise.parts) {
    throw new Error("the example lacks a part");
  }
  Object.assign(first, {
    opening_cents: 101,
    interest_cents: 202,
    contribution_cents: 303,
    work: [{ component: 1, cents: 404 }],
    work_cents: 505,
    closing_cents: 606,
    before_dues_cents: -707,
  });
  raise.lowest = { year: 2033, cents: 808 };
  raise.counted_cents = 909;
  raise.parts = [
    {
      homes: 3,
      assessment_cents: 111,
      part_cents: 222,
      through_last_year_cents: 333,
    },
  ];
  Object.assign(wait, {
    cost_after_cents: 444,
    more_cents: 555,
    by_cost_change_cents: 666,
    by_waiting_cents: 777,
  });
  reading.since = {
    closed_through: "2026-12",
    balance_cents: 888,
    years: [
      {
        year: 2026,
        came_in_cents: 11,
        interest_cents: 22,
        spent_cents: 33,
        closing_cents: 44,
        closing_less_plan_cents: -5_500,
      },
    ],
  };
  draw(reading);

  expect(rowsOf(ABOUT)[1]).toEqual([
    "2026",
    "1.01",
    "2.02",
    "3.03",
    "5.05Painting 4.04",
    "6.06",
    "(7.07)",
  ]);
  expect(rowsOf("Year by year")[1]?.slice(0, 2)).toEqual(["2026", "6.06"]);
  const asks = rowsOf("What each asks");
  expect(asks[1]?.[1]).toBe("$2.22 more a month");
  expect(asks[2]?.[1]).toBe("$3.33 more");
  expect(asks[3]?.[1]).toBe("$9.09 a year");
  expect(asks[4]?.[3]).toBe("$4.44, which is $5.55 more");
  expect(asks[5]?.[1]).toBe("$8.08, in 2033");
  const page = document.body.textContent ?? "";
  expect(page).toContain(
    "Roofing then costs $4.44, which is $5.55 more: $6.66 by the yearly rise in costs and $7.77 that was entered.",
  );
  expect(page).toContain(
    "$2,322.00 is the least that was found, and $9.09 is counted, which is what the homes' parts add up to.",
  );
  expect(page).toContain(
    "The books are closed through December 2026. The reserve fund then held $8.88.",
  );
  expect(rowsOf(PARTS)[1]).toEqual(["3", "1.11", "2.22", "3.33", "468.16"]);
  expect(rowsOf(SINCE).slice(1)).toEqual([
    ["2026", "The books", "0.11", "0.22", "0.33", "0.44", "(55.00)"],
    ["The plan", "3.03", "2.02", "5.05", "6.06", ""],
  ]);
});

// protects=what a year says: its state as an amber pill, what it leans on in plain words, and what a year below zero means;
// fails_when=a state has no pill or another colour, a year below zero stands without its parentheses, or the note is there with no year below zero;
// no_claim=nothing of how it looks.
test("a year shows its state and what it leans on", () => {
  const { unmount } = draw(example());
  const table = screen.getByRole("table", { name: "Year by year" });
  const pills = Array.from(table.querySelectorAll(".pill"));
  expect(pills.map((pill) => [pill.textContent, pill.className])).toEqual([
    ["Below zero", "pill amber"],
  ]);
  const year = within(table).getByRole("row", { name: /^2030/ });
  expect(year.children[1]?.textContent).toBe("(4,503.56)Below zero");
  expect(
    within(table).getByRole("row", { name: /^2029/ }).children[1]?.textContent,
  ).toBe(
    "9,451.85Holds only if the work is paid after enough of the year's money is in.",
  );
  const note =
    "A fund cannot be below zero. A year shown so means that some of the work could not be paid for.";
  expect(screen.getByText(note)).toBeTruthy();
  unmount();

  const calm = example();
  for (const one of calm.plan.as_it_is.years) {
    one.state = "ok";
  }
  const [low] = calm.plan.as_it_is.years;
  if (low) {
    low.state = "below_floor";
  }
  draw(calm);
  expect(screen.queryByText(note)).toBeNull();
  expect(screen.getByText("Below the floor").className).toBe("pill amber");
});

// protects=a year with no work in it shows a dash where the work's cost stands, as every table of the money pages writes a zero;
// fails_when=the zero is written as 0.00 or left empty, or the dash stands in another column;
// no_claim=the example's 2026 alone, which is the only year read here.
test("a year with no work shows a dash for it", () => {
  const reading = example();
  expect(reading.plan.as_it_is.years[0]?.work_cents).toBe(0);
  draw(reading);
  expect(rowsOf(ABOUT)[1]?.[4]).toBe("\u2013");
});

const TEN_YEARS = Array.from({ length: 10 }, (_, place) => `${2026 + place}`);

function chart(size: "large" | "small"): Element {
  const found = document.querySelector(`.plan-lines-${size}`);
  if (found === null) {
    throw new Error(`there is no ${size} drawing`);
  }
  return found;
}

function yearsUnder(size: "large" | "small"): (string | null)[] {
  return Array.from(chart(size).querySelectorAll("text")).map(
    (one) => one.textContent,
  );
}

/** The corners of a line as numbers: "M1 2L3 4" is [[1, 2], [3, 4]]. */
function cornersOf(size: "large" | "small", line: string): number[][] {
  const path = chart(size).querySelector(`.plan-line-${line}`);
  return (path?.getAttribute("d") ?? "")
    .slice(1)
    .split("L")
    .map((corner) => corner.split(" ").map(Number));
}

/** How far down the line at zero or at the floor lies. */
function levelOf(size: "large" | "small", name: string): number {
  const path = chart(size).querySelector(`.plan-level-${name}`);
  return Number(/^M\S+ ([\d.]+)H/.exec(path?.getAttribute("d") ?? "")?.[1]);
}

// protects=what the drawing says, in both sizes: more money stands higher, each line is its own option's closings, and zero and the floor lie at their amounts, all by one scale, with each year's name under its own points;
// fails_when=the drawing is upside down, a line is another option's, the floor lies at zero, or a year stands under another's point;
// no_claim=the places are read from the picture's numbers: how it looks is judged by eye.
test.each(["large", "small"] as const)(
  "the %s drawing puts each amount at its height",
  (size) => {
    const { plan } = example();
    draw(example());
    const zero = levelOf(size, "zero");
    // One scale: the height of a cent, from the first closing.
    const [first] = plan.as_it_is.years;
    const [start] = cornersOf(size, "as_it_is");
    const cent = (zero - (start?.[1] ?? 0)) / (first?.closing_cents ?? 1);
    expect(cent).toBeGreaterThan(0);
    for (const [line, years] of [
      ["as_it_is", plan.as_it_is.years],
      ["raise_dues", plan.raise_dues?.years ?? []],
      ["special", plan.special_assessment?.years ?? []],
      ["wait", plan.wait?.years ?? []],
    ] as const) {
      const corners = cornersOf(size, line);
      expect(corners, line).toHaveLength(10);
      for (const [place, year] of years.entries()) {
        const off =
          (corners[place]?.[1] ?? 0) - (zero - year.closing_cents * cent);
        expect(Math.abs(off), `${line} ${year.year}`).toBeLessThan(0.3);
      }
    }
    const floor = plan.inputs.floor_cents ?? 0;
    expect(levelOf(size, "floor")).toBeLessThan(zero - 1);
    expect(
      Math.abs(levelOf(size, "floor") - (zero - floor * cent)),
    ).toBeLessThan(0.3);
    expect(
      Array.from(chart(size).querySelectorAll("text")).map((one) =>
        Number(one.getAttribute("x")),
      ),
    ).toEqual(cornersOf(size, "as_it_is").map(([across]) => across));
  },
);

// protects=the years under the drawing: every one where they have room, and every second or fifth where they do not, the first among them;
// fails_when=years are drawn over one another, or are left out where they fit;
// no_claim=the room a year needs is a figure of the drawing's file, held here by the widest digit.
test.each([
  [10, 1, 1],
  [15, 1, 2],
  [30, 2, 5],
])("of %i years each %ith and each %ith is named", (count, large, small) => {
  const reading = example();
  const [first] = reading.plan.as_it_is.years;
  if (!first) {
    throw new Error("the example has no year");
  }
  const years = Array.from({ length: count }, (_, place) => ({
    ...first,
    year: 2026 + place,
    first_month: `${2026 + place}-01`,
    last_month: `${2026 + place}-12`,
  }));
  reading.plan.as_it_is.years = years;
  draw(reading);
  const every = (step: number) =>
    years.filter((_, at) => at % step === 0).map((one) => String(one.year));
  expect(yearsUnder("large")).toEqual(every(large));
  expect(yearsUnder("small")).toEqual(every(small));
});

// protects=criterion 32: the drawing is hidden from assistive technology and holds no text but its years; each line has a mark of its own that the table's heading carries; and every closing it shows stands in the table;
// fails_when=a drawing is read out or holds an amount or another text, two lines have one class or one shape, a heading carries another line's mark, or a line is drawn for an option that has no years;
// no_claim=how the lines look is judged by eye from the photograph: jsdom draws nothing.
test("the drawing is hidden, and the table holds what it shows", () => {
  const { container } = draw(example());
  const drawings = Array.from(container.querySelectorAll("svg"));
  expect(drawings.length).toBeGreaterThan(5);
  for (const drawing of drawings) {
    expect(drawing.getAttribute("aria-hidden")).toBe("true");
    expect(drawing.querySelector("title, desc")).toBeNull();
    if (!drawing.matches(".plan-lines")) {
      expect(drawing.textContent).toBe("");
    }
  }
  expect(yearsUnder("large")).toEqual(TEN_YEARS);
  expect(yearsUnder("small")).toEqual(TEN_YEARS);
  const drawn = chart("large");
  const names = ["as_it_is", "raise_dues", "special", "wait"];
  const shapes = names.map((name) => {
    expect(drawn.querySelectorAll(`.plan-line-${name}`)).toHaveLength(1);
    const points = drawn.querySelectorAll(`.plan-point-${name}`);
    expect(points).toHaveLength(10);
    const [point] = Array.from(points);
    return `${point?.tagName} ${(point?.getAttribute("d") ?? "").replace(/[^A-Z]/g, "")}`;
  });
  expect(new Set(shapes).size).toBe(4);
  expect(drawn.querySelectorAll(".plan-level")).toHaveLength(2);
  const headings = within(
    screen.getByRole("table", { name: "Year by year" }),
  ).getAllByRole("columnheader");
  expect(
    headings
      .slice(1)
      .map((heading, place) =>
        heading.querySelector(`.plan-line-${names[place]}`)
          ? "its own"
          : "none",
      ),
  ).toEqual(["its own", "its own", "its own", "its own"]);
  // The floor and zero are named beside their marks.
  expect(screen.getByText("The floor, $5,000.00")).toBeTruthy();
});

// protects=an option for which no amount was found: it is said why, no line is drawn for it, and its cells are empty and not another option's;
// fails_when=a figure stands under it, a line is drawn, or the reason is left out;
// no_claim=when none is found is the server's.
test("an option with no amount says why and draws nothing", () => {
  const reading = example();
  const raise = reading.plan.raise_dues;
  if (!raise) {
    throw new Error("the example has no raise");
  }
  Object.assign(raise, {
    years: [],
    lowest: null,
    answer: null,
    none: "too_late",
    asked_cents: null,
    counted_cents: null,
    parts: null,
  });
  const { container } = draw(reading);
  const asks = rowsOf("What each asks");
  expect(asks.slice(1).map((row) => row[1])).toEqual([
    "None was found",
    "",
    "",
    "",
    "",
    "",
  ]);
  expect(asks[1]?.[2]).toBe("$468.16 once");
  expect(rowsOf("Year by year")[1]?.[2]).toBe("");
  expect(
    container.querySelector(".plan-lines .plan-line-raise_dues"),
  ).toBeNull();
  // The reason alone: nothing is called the least where none was found.
  expect(optionsSaid()[0]).toBe(
    "Raise dues from 2027No raise from 2027 does it: the fund is below the floor before that.",
  );
  expect(rowsOf(PARTS)[1]).toEqual(["20", "365.00", "468.16"]);
});

// protects=criterion 15: what one home would pay, for homes billed alike and not, over fifty lines, and the sentence for each case in which it was not worked out;
// fails_when=a part is made up where none was sent, a case has another's sentence, or one amount is said for homes that pay different ones;
// no_claim=the parts are the server's.
test("the homes' parts, and why there are none", () => {
  const parts = (count: number) =>
    Array.from({ length: count }, (_, place) => ({
      homes: 1,
      assessment_cents: 30_000 + place,
      part_cents: 41_667 + place,
      through_last_year_cents: 41_667 + place,
    }));
  const drawn = (count: number) => {
    const reading = example();
    reading.plan.raise_dues = null;
    const special = reading.plan.special_assessment;
    if (special) {
      special.parts = parts(count);
    }
    return draw(reading);
  };
  let view = drawn(2);
  expect(rowsOf("What each asks")[1]?.[1]).toBe("$416.67 to $416.68 once");
  expect(rowsOf(PARTS)).toHaveLength(3);
  view.unmount();
  view = drawn(51);
  expect(rowsOf(PARTS).slice(1)).toEqual([
    ["1", "300.00", "416.67"],
    ["1", "300.50", "417.17"],
  ]);
  expect(
    screen.getByText(
      "The homes are billed 51 different amounts. The least and the most are shown.",
    ),
  ).toBeTruthy();
  view.unmount();

  for (const [latest, sentence] of [
    [
      "2025-12",
      "What one home would pay was not worked out: not every home was billed for December 2025.",
    ],
    [
      null,
      "What one home would pay was not worked out: the books hold no bill to the homes by December 31, 2025.",
    ],
  ] as const) {
    const reading = example();
    reading.plan.start.latest_bill = latest;
    reading.plan.start.bills = null;
    for (const charge of [
      reading.plan.raise_dues,
      reading.plan.special_assessment,
    ]) {
      if (charge) {
        charge.parts = null;
      }
    }
    view = draw(reading);
    expect(screen.getByText(sentence)).toBeTruthy();
    expect(screen.queryByRole("table", { name: PARTS })).toBeNull();
    expect(rowsOf("What each asks")[1]?.slice(1, 3)).toEqual([
      "Not worked out",
      "Not worked out",
    ]);
    view.unmount();
  }
});

// protects=criterion 33: each cost shows its basis and a link named the source of the cost, and the special assessment's section stands whole beside the option, with nothing said of it whatever it holds;
// fails_when=a basis is missing, a link is named otherwise or leads elsewhere, the section is cut, or the page's own words differ by what a section says;
// no_claim=nothing reads a section: that is the sources' own test.
test("a cost shows its basis and its source, and a section its own words", () => {
  const reading = example();
  const { unmount } = draw(reading);
  const things = rowsOf(THINGS);
  expect(things[1]).toEqual([
    "Roofing",
    "67,354.40Taken as dollars of 2023; the study does not say.Source of the cost",
    "2029The year is the one asked about. The source of the cost may give another.",
    "No",
  ]);
  const [link] = screen.getAllByRole("link", { name: "Source of the cost" });
  expect(link?.getAttribute("href")).toContain(
    reading.plan.inputs.components[0]?.document_id ?? "none",
  );
  const section = reading.sources.at(-1);
  const quoted = document.querySelector("blockquote");
  expect(quoted?.textContent).toBe(section?.body);
  expect(section?.body).toContain("5 percent");
  const own = () =>
    (document.body.textContent ?? "").replace(
      document.querySelector("blockquote")?.textContent ?? "",
      "",
    );
  const before = own();
  unmount();
  if (section) {
    section.body = "The Board may ask the owners.";
  }
  draw(reading);
  expect(own()).toBe(before);
});

// protects=criterion 31: a name that holds markup is text wherever the plan names the thing;
// fails_when=a name is read as HTML;
// no_claim=the plan's own name, the log and Work are other tests'.
test("a name that holds markup is drawn as text", () => {
  const reading = example();
  const name = "<img src=x onerror=alert(1)><b>Roof</b>";
  const [roof] = reading.plan.inputs.components;
  if (roof) {
    roof.name = name;
  }
  const { container } = draw(reading);
  expect(
    screen.getByText(`Can the fund pay for ${name} in 2029?`),
  ).toBeTruthy();
  expect(container.querySelector("img, b")).toBeNull();
});

// protects=a result says nothing of what happened since or of who saved it, and a saved plan says both, with the sentence for no closed year;
// fails_when=a result shows either, or a saved plan lacks one;
// no_claim=nothing.
test("only a saved plan says who saved it and what happened since", () => {
  const { unmount } = draw(example(), false);
  expect(screen.queryByRole("heading", { name: SINCE })).toBeNull();
  expect(document.body.textContent).not.toContain("Saved by");
  unmount();
  draw(example());
  expect(document.body.textContent).toContain(
    "Saved by Tomas Villaseca on Dec 22, 2026.",
  );
  expect(screen.getByText("No year of this plan is closed yet.")).toBeTruthy();
});

// protects=a thing due after the last year is named as not counted, and an option that was not asked for leaves no trace;
// fails_when=it is left unsaid, or a column stands for an option nobody asked for;
// no_claim=nothing.
test("what is not counted is named, and what was not asked for is not drawn", () => {
  const reading = example();
  reading.plan = examplePlan((plan) => {
    plan.as_it_is.not_counted = [1, 2];
    plan.raise_dues = null;
    plan.special_assessment = null;
    plan.wait = null;
  });
  draw(reading);
  expect(
    screen.getByText(
      "Not counted, since they are due after 2035: Painting and Paving.",
    ),
  ).toBeTruthy();
  expect(rowsOf("Year by year")[0]).toEqual(["Year", "The plan as it is"]);
  expect(screen.queryByRole("heading", { name: "What each asks" })).toBeNull();
});
