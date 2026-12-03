// What the tests of the violations and of a letter of the Inspections page
// share (docs/specs/m4-7-1-inspections.md, "Violations", "A violation" and
// "A letter"): made-up homes, the rows of a list and a violation as the
// server sends them, the spec's own letter, the answers of a command, and
// a way to read the address a page is at and to go one step back. Every
// name is made up for this project, and no picture is a file: a
// photograph is an id, a size and a day.
import { waitFor } from "@testing-library/react";
import { useLocation, useNavigate } from "react-router";
import { expect } from "vitest";
import type {
  Closing,
  Home,
  LaterPhotograph,
  Notice,
  NoticeDraft,
  PictureOf,
  Sighting,
  Violation,
  ViolationRow,
  Violations,
} from "../pages/inspections/reading";
import { json } from "./helpers";
import {
  ASSOCIATION_ID,
  LAWN_RULE,
  PAGE,
  ROUND_FEBRUARY,
  ROUND_MARCH,
} from "./inspections";

/** The address of the list, and the list's reading as `stubFetch` names a
 * route. */
export const VIOLATIONS_PAGE = `${PAGE}/violations`;
export const LIST_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/violations`;
/** The list's reading as a page asks it: under a choice of the filter,
 * fifty to a page, and from a cursor where one is given. */
export function listRequest(status: string, cursor?: string): string {
  return `${LIST_ROUTE}?status=${status}&limit=50${
    cursor === undefined ? "" : `&cursor=${cursor}`
  }`;
}
/** The two commands of a violation's pane. */
export const NOTICE_ROUTE = "POST /api/commands/make_violation_notice";
export const CLOSE_ROUTE = "POST /api/commands/close_violation";

export const VIOLATION_ID = "01960000-0000-7000-8000-000000000c01";
export const SECOND_VIOLATION_ID = "01960000-0000-7000-8000-000000000c02";
/** One violation's own address, and its reading and its draft's as
 * routes. */
export function violationPage(id: string = VIOLATION_ID): string {
  return `${VIOLATIONS_PAGE}/${id}`;
}
export function violationRoute(id: string = VIOLATION_ID): string {
  return `GET /api/violations/${id}`;
}
export function draftRoute(id: string = VIOLATION_ID): string {
  return `GET /api/violations/${id}/notice-draft`;
}
/** The draft's reading as a page asks it for two days. */
export function draftRequest(noticeDate: string, cureBy: string): string {
  return `${draftRoute()}?notice_date=${noticeDate}&cure_by=${cureBy}`;
}

export const HOME_0042: Home = {
  id: "01960000-0000-7000-8000-000000000b42",
  label: "0042",
  street: "961 Ashlee Grove",
};
export const HOME_0007: Home = {
  id: "01960000-0000-7000-8000-000000000b07",
  label: "0007",
  street: "12 Quarry Bend",
};
export const HOME_0119: Home = {
  id: "01960000-0000-7000-8000-000000000b19",
  label: "0119",
  street: "3 Linden Close",
};

/** The photograph of home 0042 in the round of February, and in March. */
export const PICTURE_FEBRUARY: PictureOf = {
  id: "01960000-0000-7000-8000-000000000a01",
  round_id: ROUND_FEBRUARY.id,
  walked_on: "2025-02-12",
  width: 800,
  height: 600,
};
export const PICTURE_MARCH: PictureOf = {
  id: "01960000-0000-7000-8000-000000000a02",
  round_id: ROUND_MARCH.id,
  walked_on: "2025-03-12",
  width: 800,
  height: 600,
};
/** A round walked in April, and the home's photograph of it. */
export const ROUND_APRIL_ID = "01960000-0000-7000-8000-0000000000f4";
export const PICTURE_APRIL: PictureOf = {
  id: "01960000-0000-7000-8000-000000000a03",
  round_id: ROUND_APRIL_ID,
  walked_on: "2025-04-07",
  width: 640,
  height: 480,
};

export const LAWN_SEEN =
  "The front lawn has not been mowed and weeds stand above the door's sill.";
export const LAWN_SEEN_AGAIN =
  "Grass and weeds still stand above the door's sill.";

export const SIGHTING_FEBRUARY: Sighting = {
  finding_id: "01960000-0000-7000-8000-000000000d01",
  photograph: PICTURE_FEBRUARY,
  observation: LAWN_SEEN,
  recorded_by: "Dana Whitcombe",
  recorded_at: "2026-12-01T17:03:11.482913Z",
};
export const SIGHTING_MARCH: Sighting = {
  finding_id: "01960000-0000-7000-8000-000000000d02",
  photograph: PICTURE_MARCH,
  observation: LAWN_SEEN_AGAIN,
  recorded_by: "manager@alder.example.com",
  recorded_at: "2026-12-02T08:15:00.000000Z",
};

/** The first notice's letter, character for character as the spec writes
 * it under "The letter". */
export const LETTER_ONE = [
  "Example Management\nOn behalf of Taylor Homeowners Association",
  "February 14, 2025",
  "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
  "Notice 1 about the lawn",
  "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.",
  "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
  "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
  "Please put this right by February 28, 2025.",
  "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
].join("\n\n");

/** The second notice's letter, with the spec's four differences: its
 * date, its number, its day to put it right by and one more sentence. */
export const LETTER_TWO = [
  "Example Management\nOn behalf of Taylor Homeowners Association",
  "March 14, 2025",
  "To the owner of 0042, 961 Ashlee Grove, Springfield 32003",
  "Notice 2 about the lawn",
  "On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill.",
  "Declaration of Covenants, Conditions and Restrictions of Taylor Homeowners Association, section 5.8, Maintenance: Landscaping of a Lot, says:",
  "Under this Declaration, the landscaping of a lot is maintained by the owner of the home. The duty covers lawns, plants and trees on the lot itself.",
  "Please put this right by March 28, 2025.",
  "If you have put it right already, or if you believe this notice is a mistake, contact Example Management.",
].join("\n\n");

export const NOTICE_ONE: Notice = {
  id: "01960000-0000-7000-8000-000000000e01",
  number: 1,
  notice_date: "2025-02-14",
  cure_by: "2025-02-28",
  letter: LETTER_ONE,
  photograph: PICTURE_FEBRUARY,
  made_by: "Dana Whitcombe",
  made_at: "2026-12-01T17:10:00.000000Z",
};
export const NOTICE_TWO: Notice = {
  id: "01960000-0000-7000-8000-000000000e02",
  number: 2,
  notice_date: "2025-03-14",
  cure_by: "2025-03-28",
  letter: LETTER_TWO,
  photograph: PICTURE_MARCH,
  made_by: "manager@alder.example.com",
  made_at: "2026-12-02T08:20:00.000000Z",
};

/** A later photograph of the home, as a violation's reading sends one. */
export function later(
  picture: PictureOf,
  given: Partial<LaterPhotograph> = {},
): LaterPhotograph {
  return { ...picture, pickup_day: false, ...given };
}

/** A closing as put right, by the photograph of April, and one as
 * withdrawn, with why. */
export const CLOSING_CURED: Closing = {
  reason: "cured",
  photograph: PICTURE_APRIL,
  note: "",
  closed_by: "Dana Whitcombe",
  at: "2026-12-03T18:30:00.000000Z",
};
export const CLOSING_WITHDRAWN: Closing = {
  reason: "withdrawn",
  photograph: null,
  note: "The picture shows the neighbour's lawn.",
  closed_by: "manager@alder.example.com",
  at: "2026-12-03T18:45:10.000000Z",
};

/**
 * One violation as its reading sends it: the lawn of home 0042, seen in
 * February, with no notice and nothing later, no proposal to close it
 * that waits, no proposed finding that waits on a later photograph and
 * no proposed notice that waits, but for what a test gives it.
 */
export function violation(given: Partial<Violation> = {}): Violation {
  return {
    id: VIOLATION_ID,
    association_id: ASSOCIATION_ID,
    unit: HOME_0042,
    kind: "lawn",
    status: "to_notice",
    rule: LAWN_RULE,
    sightings: [SIGHTING_FEBRUARY],
    notices: [],
    closing: null,
    later_photographs: [],
    closing_proposals: [],
    finding_waits_on: null,
    notice_proposals: [],
    ...given,
  };
}

/** A row of the list: the lawn of home 0042, seen once in February, with
 * no notice, but for what a test gives it. */
export function row(given: Partial<ViolationRow> = {}): ViolationRow {
  return {
    id: VIOLATION_ID,
    unit: HOME_0042,
    kind: "lawn",
    status: "to_notice",
    first_seen: "2025-02-12",
    last_seen: "2025-02-12",
    sightings: 1,
    notice: null,
    closed: null,
    ...given,
  };
}

/** A page of the list. */
export function listed(
  items: ViolationRow[],
  nextCursor: string | null = null,
): Violations {
  return { items, next_cursor: nextCursor };
}

/** The draft of the first notice, for February 14 and 28, 2025. */
export const DRAFT_ONE: NoticeDraft = {
  number: 1,
  letter: LETTER_ONE,
  letter_sha256:
    "1f0c3a5e7b9d2468ace013579bdf02468ace13579bdf0246a8c1e3f507192b3d",
  photograph_id: PICTURE_FEBRUARY.id,
};

/** A command that was carried out, with its result. */
export function carriedOut(result: unknown): Response {
  return json(200, {
    outcome: "executed",
    result,
    audit_id: "01960000-0000-7000-8000-00000000aaa1",
  });
}

/** A call that was refused with a code. */
export function refused(status: number, code: string): Response {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: "",
    audit_id: "01960000-0000-7000-8000-00000000aaa2",
  });
}

/** A call whose answer never came. */
export function lost(): Promise<Response> {
  return Promise.reject(new TypeError("Failed to fetch"));
}

/** The bodies of the commands sent so far, in order. */
export function sentBodies<Body>(calls: Request[]): Promise<Body[]> {
  return Promise.all(
    calls
      .filter((request) => request.method === "POST")
      .map((request) => request.clone().json() as Promise<Body>),
  );
}

/** Waits until so many commands were sent. */
export async function waitForBodies(calls: Request[], count: number) {
  await waitFor(() =>
    expect(calls.filter((request) => request.method === "POST")).toHaveLength(
      count,
    ),
  );
}

/** A little while, for a test that holds that nothing more was sent. */
export function aMoment(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 25));
}

/** Where the router is, as text, so that a test can read the address. */
export function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

/** One step back in the history, as the browser's Back is. */
export function Back() {
  const navigate = useNavigate();
  return (
    <button type="button" data-testid="back" onClick={() => navigate(-1)}>
      Back
    </button>
  );
}

/** The rows of a table's body, as the texts of their cells. */
export function rowsOf(table: HTMLElement): (string | null)[][] {
  return Array.from(table.querySelectorAll("tbody tr")).map((one) =>
    Array.from(one.children).map((cell) => cell.textContent),
  );
}
