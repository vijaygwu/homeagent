// What the tests of a round of the Inspections page share
// (docs/specs/m4-7-1-inspections.md, "A round" and "A photograph"): three
// made-up homes, a round's list and a photograph as the server sends
// them, the answers of a command, and a way to draw the view alone and to
// read the address it is at. Every name is made up for this project, and
// a picture is a few bytes written out here: no file of a real place.
import { act, screen, waitFor } from "@testing-library/react";
import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router";
import { expect } from "vitest";
import { Round } from "../pages/inspections/Round";
import type {
  FrameProps,
  Home,
  Photograph,
  PhotographFinding,
  RoundPhotograph,
  RoundPhotographs,
} from "../pages/inspections/reading";
import { json, renderAt } from "./helpers";
import {
  ASSOCIATION_ID,
  frameProps,
  LAWN_RULE,
  PAGE,
  ROUND_FEBRUARY,
  TRASH_RULE,
  VEHICLES_RULE,
} from "./inspections";

/** The round the tests draw: the one of February, walked on a Wednesday. */
export const ROUND_ID = ROUND_FEBRUARY.id;
/** The round's own address, and its list as `stubFetch` names a route. */
export const ROUND_PAGE = `${PAGE}/rounds/${ROUND_ID}`;
export const LIST_ROUTE = `GET /api/inspection-rounds/${ROUND_ID}/photographs`;
/** The association's homes, for the form that adds a photograph. */
export const HOMES_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/inspection-homes`;
/** The endpoint that takes a file, and the two commands of the pane. */
export const ADD_ROUTE = "POST /api/inspection-photographs";
export const FINDING_ROUTE = "POST /api/commands/record_inspection_finding";
export const WITHDRAW_ROUTE =
  "POST /api/commands/withdraw_inspection_photograph";

export const HOME_0042: Home = {
  id: "01960000-0000-7000-8000-000000000142",
  label: "0042",
  street: "961 Ashlee Grove",
};
export const HOME_0043: Home = {
  id: "01960000-0000-7000-8000-000000000143",
  label: "0043",
  street: "14 Birch Hollow",
};
export const HOME_0044: Home = {
  id: "01960000-0000-7000-8000-000000000144",
  label: "0044",
  street: "7 Cedar Row",
};
export const HOMES: Home[] = [HOME_0042, HOME_0043, HOME_0044];

export const PHOTOGRAPH_0042 = "01960000-0000-7000-8000-000000000242";
export const PHOTOGRAPH_0043 = "01960000-0000-7000-8000-000000000243";
export const PHOTOGRAPH_0044 = "01960000-0000-7000-8000-000000000244";
export const VIOLATION_LAWN = "01960000-0000-7000-8000-000000000442";
export const VIOLATION_VEHICLES = "01960000-0000-7000-8000-000000000444";

export const LAWN_SEEN =
  "The front lawn has not been mowed and weeds stand above the door's sill.";
export const TRAILER_SEEN = "A trailer stands on the driveway.";

/** The row of a home whose photograph holds a finding of the lawn. */
export const ROW_0042: RoundPhotograph = {
  id: PHOTOGRAPH_0042,
  unit: HOME_0042,
  state: "finding_recorded",
  findings: [
    {
      id: "01960000-0000-7000-8000-000000000342",
      kind: "lawn",
      observation: LAWN_SEEN,
      violation_id: VIOLATION_LAWN,
      taken_back: false,
    },
  ],
  reading: null,
  looked_at: false,
};

/** The row of a home whose photograph holds no finding, and that neither
 * the agent nor a person has looked at. */
export const ROW_0043: RoundPhotograph = {
  id: PHOTOGRAPH_0043,
  unit: HOME_0043,
  state: "not_read",
  findings: [],
  reading: null,
  looked_at: false,
};

/** The row of a home whose one finding was taken back and that nobody
 * has looked at since: it needs a person, and still shows the finding. */
export const ROW_0044: RoundPhotograph = {
  id: PHOTOGRAPH_0044,
  unit: HOME_0044,
  state: "needs_person",
  findings: [
    {
      id: "01960000-0000-7000-8000-000000000344",
      kind: "vehicles",
      observation: TRAILER_SEEN,
      violation_id: VIOLATION_VEHICLES,
      taken_back: true,
    },
  ],
  reading: null,
  looked_at: false,
};

/** The three states of a photograph that is not finished: what the list
 * is asked for under `unfinished`, the choice it opens on. */
export const UNFINISHED: RoundPhotograph["state"][] = [
  "needs_person",
  "finding_proposed",
  "not_read",
];

/** A round's list as the server sends one: the round of February with
 * the rows given, and no more to load, but for what a test gives it. */
export function photographs(
  items: RoundPhotograph[],
  given: Partial<RoundPhotographs> = {},
): RoundPhotographs {
  return {
    round: {
      id: ROUND_ID,
      association_id: ASSOCIATION_ID,
      walked_on: ROUND_FEBRUARY.walked_on,
    },
    counts: {
      all: 3,
      finding_proposed: 0,
      finding_recorded: 1,
      needs_person: 1,
      nothing_found: 0,
      not_read: 1,
    },
    not_read_against: [],
    items,
    next_cursor: null,
    ...given,
  };
}

/** The list as the server answers it under a choice of the filter: the
 * rows that are not finished under `unfinished`, the rows of a state
 * under that state, and every row where the request names none. */
export function listed(request: Request, rows: RoundPhotograph[]): Response {
  const state = new URL(request.url).searchParams.get("state");
  return json(
    200,
    photographs(
      state === null
        ? rows
        : rows.filter((row) =>
            state === "unfinished"
              ? UNFINISHED.includes(row.state)
              : row.state === state,
          ),
    ),
  );
}

/** A finding as a photograph's own reading sends one. */
export function finding(
  given: Partial<PhotographFinding> = {},
): PhotographFinding {
  return {
    id: "01960000-0000-7000-8000-000000000342",
    kind: "lawn",
    observation: LAWN_SEEN,
    violation_id: VIOLATION_LAWN,
    taken_back: false,
    recorded_by: "Dana Whitcombe",
    recorded_at: "2026-12-01T17:20:00.000000Z",
    ...given,
  };
}

/** A photograph as its own reading sends it: the one of home 0043 in the
 * round of February, 800 by 600, not read by the agent and not looked at
 * by a person, with no proposal and no finding, the three rule lines in
 * force, no open violation, and free to be withdrawn, but for what a
 * test gives it. */
export function photograph(given: Partial<Photograph> = {}): Photograph {
  return {
    id: PHOTOGRAPH_0043,
    round: {
      id: ROUND_ID,
      association_id: ASSOCIATION_ID,
      walked_on: ROUND_FEBRUARY.walked_on,
    },
    unit: HOME_0043,
    width: 800,
    height: 600,
    byte_count: 31234,
    added_by: "Dana Whitcombe",
    added_at: "2026-12-01T17:05:09.000000Z",
    state: "not_read",
    reading: null,
    proposals: [],
    rejected: [],
    look: null,
    findings: [],
    rules: [LAWN_RULE, TRASH_RULE, VEHICLES_RULE],
    open_violations: [],
    may_withdraw: true,
    ...given,
  };
}

/** The route of a photograph's own reading. */
export function photographRoute(id: string): string {
  return `GET /api/inspection-photographs/${id}`;
}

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

/** A call that no answer came to. */
export function lost(): Promise<Response> {
  return Promise.reject(new TypeError("Failed to fetch"));
}

/** The bodies of the calls sent so far that are no reading, in order. */
export function sentBodies<Body>(calls: Request[]): Promise<Body[]> {
  return Promise.all(
    calls
      .filter((request) => request.method === "POST")
      .map((request) => request.clone().json() as Promise<Body>),
  );
}

/** Waits until so many calls that are no reading were sent. */
export async function waitForBodies(calls: Request[], count: number) {
  await waitFor(() =>
    expect(calls.filter((request) => request.method === "POST")).toHaveLength(
      count,
    ),
  );
}

/** Where the router is, as text, so that a test can read the address. */
function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

// The router's own way back, kept while a view is drawn.
const router: { back: () => void } = { back: () => {} };

/** Keeps the router's way back for `goBack`. It draws nothing, so that a
 * test that reads the page's buttons and links reads none of its own. */
function Navigation() {
  const navigate = useNavigate();
  useEffect(() => {
    router.back = () => navigate(-1);
  }, [navigate]);
  return null;
}

/** The address the router is at. */
export function address(): string | null {
  return screen.getByTestId("address").textContent;
}

/** Goes one address back, as the browser's Back does. */
export async function goBack(): Promise<void> {
  await act(async () => {
    router.back();
  });
}

/**
 * The view of the round alone, at an address, as the frame would draw it
 * for a manager who may act, but for what a test hands it. It gives what
 * the view was handed, so that a test can look at `readAgain` and
 * `waitingChanged`.
 */
export function drawRound(
  path: string = ROUND_PAGE,
  given: Partial<FrameProps> = {},
): FrameProps {
  const props = frameProps(given);
  renderAt(
    path,
    <>
      <Round {...props} roundId={ROUND_ID} />
      <Address />
      <Navigation />
    </>,
  );
  return props;
}
