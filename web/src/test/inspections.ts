// What the tests of the Inspections page share
// (docs/specs/m4-7-1-inspections.md): made-up ids, three people of the
// roles the page tells apart, a reading of the page as the server sends
// one, and what the frame hands a view. Every name is made up for this
// project, and every address is at example.com.
import { vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type {
  FrameProps,
  Inspections,
  RoundRow,
  Rule,
  RuleDocument,
} from "../pages/inspections/reading";
import { SESSION_KEY } from "../session";
import { ADMIN } from "./helpers";

export const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
export const ASSOCIATION_NAME = "Taylor Homeowners Association";
/** The page's own address, which is the rounds'. */
export const PAGE = `/associations/${ASSOCIATION_ID}/inspections`;
/** The page's one reading, as `stubFetch` names a route. */
export const READING_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/inspections`;
/** The header's one reading, which the shell asks on a page of an
 * association, and what answers it. */
export const HEADER_ROUTE = `GET /api/work/associations/${ASSOCIATION_ID}`;
export const HEADER = {
  id: ASSOCIATION_ID,
  name: ASSOCIATION_NAME,
  kind: "hoa",
  unit_count: 272,
  closed_through: "2025-02",
  open_from: "2025-03",
};

// A person of each role but the admin's, which `ADMIN` of the helpers is.
export const MANAGER: StaffUser = {
  ...ADMIN,
  id: "01960000-0000-7000-8000-000000000002",
  email: "manager@alder.example.com",
  label: "manager@alder.example.com",
  role: "manager",
};
export const ACCOUNTANT: StaffUser = {
  ...ADMIN,
  id: "01960000-0000-7000-8000-000000000003",
  email: "accountant@alder.example.com",
  label: "accountant@alder.example.com",
  role: "accountant",
};
export const READ_ONLY: StaffUser = {
  ...ADMIN,
  id: "01960000-0000-7000-8000-000000000004",
  email: "readonly@alder.example.com",
  label: "readonly@alder.example.com",
  role: "read_only",
};

export const DECLARATION_ID = "01960000-0000-7000-8000-0000000000d1";
export const RULES_ID = "01960000-0000-7000-8000-0000000000d2";
export const AMENDMENT_ID = "01960000-0000-7000-8000-0000000000d3";
export const DECLARATION_TITLE =
  "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association";
export const RULES_TITLE =
  "Rules and Regulations of Taylor Homeowners Association";
export const AMENDMENT_TITLE =
  "First Amendment to the Rules and Regulations of Taylor Homeowners Association";

/** The rule line of the lawn: a section of the declaration, as recorded. */
export const LAWN_RULE: Rule = {
  kind: "lawn",
  rule_id: "01960000-0000-7000-8000-0000000000e1",
  in_force: true,
  pickup_weekday: null,
  document: { id: DECLARATION_ID, title: DECLARATION_TITLE },
  section: {
    number: "5.8",
    heading: "Maintenance: Landscaping of a Lot",
    body: "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
    replaced_by: null,
  },
  recorded_by: "Dana Whitcombe",
  recorded_at: "2026-12-01T17:03:11.482913Z",
};

/** The rule line of trash containers, collected on Tuesday. */
export const TRASH_RULE: Rule = {
  kind: "trash_containers",
  rule_id: "01960000-0000-7000-8000-0000000000e2",
  in_force: true,
  pickup_weekday: 1,
  document: { id: RULES_ID, title: RULES_TITLE },
  section: {
    number: "3.2",
    heading: "Trash",
    body: "Trash and recycling are kept in covered bins out of sight from the street except on pickup day. Nothing may be left beside the bins, and large items must be hauled off by the resident they belong to.",
    replaced_by: null,
  },
  recorded_by: "Dana Whitcombe",
  recorded_at: "2026-12-01T17:04:00.000000Z",
};

/** The rule line of vehicles, whose section an amendment replaced: the
 * heading and the text are the amendment's. */
export const VEHICLES_RULE: Rule = {
  kind: "vehicles",
  rule_id: "01960000-0000-7000-8000-0000000000e3",
  in_force: true,
  pickup_weekday: null,
  document: { id: RULES_ID, title: RULES_TITLE },
  section: {
    number: "4.1",
    heading: "Parking",
    body: "Each home uses its own garage, driveway or assigned space before any guest space. No vehicle may be parked on grass or across a walkway, and inoperable vehicles, trailers and boats are not to be stored in the community.",
    replaced_by: { document_id: AMENDMENT_ID, title: AMENDMENT_TITLE },
  },
  recorded_by: "manager@alder.example.com",
  recorded_at: "2026-12-02T08:15:00.000000Z",
};

/** Two rounds, the latest day first, as the reading sends them. */
export const ROUND_MARCH: RoundRow = {
  id: "01960000-0000-7000-8000-0000000000f2",
  walked_on: "2025-03-12",
  photographs: 100,
  with_finding: 2,
};
export const ROUND_FEBRUARY: RoundRow = {
  id: "01960000-0000-7000-8000-0000000000f1",
  walked_on: "2025-02-12",
  photographs: 100,
  with_finding: 12,
};

/** The documents of the association with their sections, as the form
 * that records a rule line is answered. */
export const DOCUMENTS: RuleDocument[] = [
  {
    id: DECLARATION_ID,
    title: DECLARATION_TITLE,
    sections: [
      { number: "5.7", heading: "Maintenance: Common Areas" },
      { number: "5.8", heading: "Maintenance: Landscaping of a Lot" },
    ],
  },
  {
    id: RULES_ID,
    title: RULES_TITLE,
    sections: [
      { number: "3.2", heading: "Trash" },
      { number: "4.1", heading: "Parking" },
    ],
  },
];

/** The page's reading: three rule lines, two rounds and twelve violations
 * with a notice, but for what a test gives it. */
export function reading(given: Partial<Inspections> = {}): Inspections {
  return {
    uploads: true,
    rules: [LAWN_RULE, TRASH_RULE, VEHICLES_RULE],
    rounds: [ROUND_MARCH, ROUND_FEBRUARY],
    violations: { to_notice: 0, noticed: 12, closed: 2 },
    ...given,
  };
}

/**
 * What the frame hands a view, for a test that draws a view alone: the
 * association, a reading, a manager who may act, a `readAgain` that is
 * answered and a `waitingChanged`, each a `vi.fn` a test can look at, but
 * for what a test gives it.
 */
export function frameProps(given: Partial<FrameProps> = {}): FrameProps {
  return {
    associationId: ASSOCIATION_ID,
    reading: reading(),
    user: MANAGER,
    mayAct: true,
    readAgain: vi.fn(async () => true),
    waitingChanged: vi.fn(),
    ...given,
  };
}

/** Puts a person in the session the app holds, as the app does before any
 * page is drawn; null for a page drawn with nobody signed in. A test that
 * draws the frame calls it before it draws. */
export function signedInAs(user: StaffUser | null): void {
  queryClient.setQueryData(SESSION_KEY, user);
}
