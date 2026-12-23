// What the tests of the Reserve plan page share: the worked example, a
// start to plan from, the documents on file, a stubbed server and the page
// at its two routes with the address beside it. It is no test and no part
// of the page. Every name and figure here is made up.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, Route, Routes, useLocation } from "react-router";
import { queryClient, type StaffUser } from "../../api/client";
import { SESSION_KEY } from "../../session";
import { json, renderAt, stubFetch } from "../../test/helpers";
import type { Stubs } from "../owner-emails/support";
import { ReservePlan } from "./ReservePlan";
import type { Plan, PlanReading, PlanYearRef, StartReading } from "./types";

export { ROLES, staff } from "../owner-emails/support";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: { cwd(): string; getBuiltinModule(name: "node:fs"): FileSystem };
};

/** The worked example of the spec, as the server's own tests hold it: the
 * two halves of the piece are held to one file. Each call reads it anew,
 * so that a test can change what it was given. Vitest runs in `web/`. */
export function example(): PlanReading {
  return JSON.parse(
    node.process
      .getBuiltinModule("node:fs")
      .readFileSync(
        `${node.process.cwd()}/../server/reserves/tests/plan_example.json`,
        "utf8",
      ),
  );
}

export function examplePlan(change: (plan: Plan) => void = () => {}): Plan {
  const { plan } = example();
  change(plan);
  return plan;
}

const EXAMPLE = example();
export const ASSOCIATION = EXAMPLE.association;
export const PLAN_ID = EXAMPLE.id;
export const LIST_PAGE = `/associations/${ASSOCIATION.id}/reserve-plan`;
export const PLAN_PAGE = `${LIST_PAGE}/${PLAN_ID}`;

export const START_PATH = `/api/associations/${ASSOCIATION.id}/reserve-plan-start`;
export const START = `GET ${START_PATH}`;
export const PLANS = `GET /api/associations/${ASSOCIATION.id}/reserve-plans`;
export const PLAN = `GET /api/reserve-plans/${PLAN_ID}`;
export const WORK_OUT = `POST /api/associations/${ASSOCIATION.id}/reserve-plans/work-out`;
export const SAVE = "POST /api/commands/save_reserve_plan";
const DOCUMENTS = `GET /api/associations/${ASSOCIATION.id}/documents`;

/** Whole calendar years. */
export function wholeYearsFrom(first: number, count: number): PlanYearRef[] {
  return Array.from({ length: count }, (_, place) => ({
    year: first + place,
    first_month: `${first + place}-01`,
    last_month: `${first + place}-12`,
    months: 12,
  }));
}

export function startReading(given: Partial<StartReading> = {}): StartReading {
  return {
    closed: ["2025-12", "2025-11"],
    start: EXAMPLE.plan.start,
    budget: { first_month: "2026-01", contribution_cents: 1_443_600 },
    years: wholeYearsFrom(2026, 30),
    ...given,
  };
}

const STUDY_ID = "00000000-0000-4000-8000-0000000000d1";
const RULES_ID = "00000000-0000-4000-8000-0000000000d2";
const OLD_STUDY_ID = "00000000-0000-4000-8000-0000000000d3";

function listedDocument(id: string, kind: string, day: string) {
  return {
    id,
    kind,
    title: kind === "reserve_study" ? "The study" : "The declaration",
    effective_date: day,
    recorded_at: `${day}T00:00:00.000000Z`,
    amends_document_id: null,
    amended_by: [],
  };
}

/** A document's own reading, with the example's sections of it and one an
 * amendment has replaced. */
function documentBody(id: string, kind: string) {
  const sections = EXAMPLE.sources
    .filter((source) => source.document_id === id)
    .map((source) => ({
      number: source.section_number,
      heading: source.heading,
      body: source.body,
      replaced_by: null as unknown,
    }));
  return {
    id,
    kind,
    title: kind === "reserve_study" ? "The study" : "The declaration",
    association_id: ASSOCIATION.id,
    effective_date: "2023-01-01",
    amends_document_id: null,
    amended_by: [],
    sections: [
      ...sections,
      {
        number: "9",
        heading: "Out of force",
        body: "An old text.",
        replaced_by: { document_id: RULES_ID, number: "1" },
      },
    ],
  };
}

/** A stubbed server: the example's plan, its start and its documents, and
 * whatever a test puts in their place. */
export function stub(routes: Stubs = {}) {
  return stubFetch({
    [START]: () => json(200, startReading()),
    [PLANS]: () => json(200, { items: [] }),
    [PLAN]: () => json(200, example()),
    [DOCUMENTS]: () =>
      json(200, {
        items: [
          listedDocument(OLD_STUDY_ID, "reserve_study", "2015-01-01"),
          listedDocument(STUDY_ID, "reserve_study", "2023-01-01"),
          listedDocument(RULES_ID, "declaration", "2001-01-01"),
        ],
      }),
    [`GET /api/documents/${STUDY_ID}`]: () =>
      json(200, documentBody(STUDY_ID, "reserve_study")),
    [`GET /api/documents/${RULES_ID}`]: () =>
      json(200, documentBody(RULES_ID, "declaration")),
    [WORK_OUT]: () =>
      json(200, { plan: examplePlan(), sources: EXAMPLE.sources }),
    ...routes,
  });
}

function Address() {
  return (
    <>
      <p data-testid="address">{useLocation().pathname}</p>
      <Link to="/elsewhere">Elsewhere</Link>
    </>
  );
}

/** An answer that comes when the test says so. */
export function held(answer: () => Response) {
  let open = () => {};
  const opened = new Promise<void>((resolve) => {
    open = resolve;
  });
  return { answer: () => opened.then(answer), open: () => open() };
}

export function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

export function renderPage(user: StaffUser | null, path = LIST_PAGE) {
  queryClient.setQueryData(SESSION_KEY, user);
  const page = "/associations/:associationId/reserve-plan";
  return renderAt(
    path,
    <>
      <Routes>
        <Route path={page} element={<ReservePlan />} />
        <Route path={`${page}/:planId`} element={<ReservePlan />} />
      </Routes>
      <Address />
    </>,
  );
}

// --- The form ------------------------------------------------------------------

export function button(name: string): HTMLButtonElement {
  return screen.getByRole("button", { name }) as HTMLButtonElement;
}

/** The part of the form under a legend: a thing's row, or a choice. */
export function part(name: string): HTMLElement {
  return screen.getByRole("group", { name });
}

export function field(name: string, inside?: HTMLElement): HTMLInputElement {
  return within(inside ?? document.body).getByLabelText(name, {
    selector: "input, select",
  }) as HTMLInputElement;
}

export async function type(
  name: string,
  value: string,
  inside?: HTMLElement,
): Promise<void> {
  const box = field(name, inside);
  await userEvent.clear(box);
  if (value !== "") {
    await userEvent.type(box, value);
  }
}

/** Opens the empty form of the list's page, with its choices read. */
export async function openForm() {
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a plan" }),
  );
  await screen.findByRole("option", { name: "2035" });
  await screen.findByRole("option", { name: /^Section 2, Roofing/ });
}

/** Fills in a plan of one thing, with no option. */
export async function fillIn() {
  await userEvent.selectOptions(field("The last year to show"), "2035");
  const thing = part("Thing 1");
  await type("What", "Roofing", thing);
  await type("Cost", "67,354.40", thing);
  await type("In dollars of", "2023", thing);
  await type("Year", "2029", thing);
  await type("Billed for reserves in a whole year", "14,436.00");
  await type("Yearly change in it, percent", "0");
  await type("Interest the bank pays in a year, percent", "1.5");
  await type("Yearly rise in costs, percent", "6");
}

/** What `fillIn` is sent as. */
export const FILLED_IN = {
  period: "2025-12",
  last_year: 2035,
  floor_cents: null,
  contribution_yearly_cents: 1_443_600,
  contribution_change_bps: 0,
  interest_bps: 150,
  cost_change_bps: 600,
  components: [
    {
      name: "Roofing",
      cost_cents: 6_735_440,
      cost_year: 2023,
      due_year: 2029,
      every_years: null,
      document_id: null,
      section_number: null,
      source_gives_cost_year: null,
    },
  ],
  question: 0,
  raise_dues: null,
  special_assessment: null,
  wait: null,
};
