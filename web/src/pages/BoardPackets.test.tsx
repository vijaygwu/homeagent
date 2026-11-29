import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  MemoryRouter,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { Associations } from "./Associations";
import { BoardPacket } from "./BoardPacket";
import { BoardPackets } from "./BoardPackets";
import sampleText from "./board-packet-v1.sample.json?raw";

type Period = components["schemas"]["PeriodOut"];
type PacketItem = components["schemas"]["BoardPacketItemOut"];
type PacketList = components["schemas"]["BoardPacketList"];
type Packet = components["schemas"]["BoardPacketOut"];
type Maker = components["schemas"]["BillActorOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/board-packets`;
const LIST_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/board-packets`;
const PERIODS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/periods`;
const COMMAND_ROUTE = "POST /api/commands/make_board_packet";
const ASSOCIATION = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };
const FIRST = "01960000-0000-7000-8000-0000000000c1";
const SECOND = "01960000-0000-7000-8000-0000000000c2";
const THIRD = "01960000-0000-7000-8000-0000000000c3";
const AUDIT_ID = "01960000-0000-7000-8000-0000000000f1";
const SAMPLE: Packet = JSON.parse(sampleText);

function staff(role: StaffUser["role"]): StaffUser {
  return { ...ADMIN, role, email: `${role}@alder.example.com` };
}

function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
    status: closed ? "closed" : "open",
    closed_at: closed ? "2025-03-04T00:05:00.000000Z" : null,
  };
}

// January and February are closed, March and April are open.
const PERIODS = [
  period("2025-01", true),
  period("2025-02", true),
  period("2025-03", false),
  period("2025-04", false),
];

const BY_MANAGER: Maker = {
  type: "staff",
  id: "01960000-0000-7000-8000-000000000002",
  email: "manager@alder.example.com",
};
const BY_AGENT: Maker = {
  type: "agent",
  id: "01960000-0000-7000-8000-000000000003",
  email: null,
};
const BY_SYSTEM: Maker = { type: "system", id: null, email: null };

function item(
  id: string,
  label: string,
  version: number,
  hasNote: boolean,
  madeBy: Maker,
  madeAt = "2025-03-05T23:59:59.999999Z",
): PacketItem {
  return {
    id,
    period: {
      label,
      first_day: `${label}-01`,
      last_day: `${label}-28`,
    },
    version,
    has_note: hasNote,
    made_at: madeAt,
    made_by: madeBy,
  };
}

// As the server lists them: the latest month first, the highest version
// first. The first was made late in the UTC day and the last at its start.
const ITEMS = [
  item(THIRD, "2025-02", 2, false, BY_AGENT),
  item(SECOND, "2025-02", 1, true, BY_MANAGER),
  item(FIRST, "2025-01", 1, false, BY_SYSTEM, "2025-02-03T00:00:00.000000Z"),
];

function list(items: PacketItem[] = ITEMS): PacketList {
  return { association: ASSOCIATION, items, drafts_to_decide: [] };
}

function executed(packetId: string, version = 1): Response {
  return json(200, {
    outcome: "executed",
    result: { board_packet_id: packetId, version },
    audit_id: AUDIT_ID,
  });
}

function refused(status: number, errorCode: string): Response {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: errorCode,
    detail: errorCode,
    audit_id: AUDIT_ID,
  });
}

/** The two reads the page makes first, each answering 200. */
function readRoutes(items: PacketItem[] = ITEMS, periods: Period[] = PERIODS) {
  return {
    [LIST_ROUTE]: () => json(200, list(items)),
    [PERIODS_ROUTE]: () => json(200, { items: periods }),
  };
}

/** Where the router is, as text, so that a test can read the address. */
function Address() {
  const location = useLocation();
  return <p data-testid="address">{location.pathname}</p>;
}

/** The page as a signed-in user sees it, with the packet page beside it. */
function renderPage(user: StaffUser = ADMIN, path = PAGE) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route
          path="/associations/:associationId/board-packets"
          element={<BoardPackets />}
        />
        <Route
          path="/associations/:associationId/board-packets/:packetId"
          element={<BoardPacket />}
        />
      </Routes>
      <Address />
    </>,
  );
}

/**
 * Wait until the read kept under `key` has come back and the page has been
 * drawn with it, so that what is on the page then is what the page makes of
 * that answer and not what it showed before.
 */
async function settled(key: string[]): Promise<void> {
  await vi.waitFor(() =>
    expect(queryClient.getQueryState(key)?.status).toBe("success"),
  );
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

function monthSelect(): HTMLSelectElement {
  return screen.getByLabelText("Month") as HTMLSelectElement;
}

function noteBox(): HTMLTextAreaElement {
  return screen.getByLabelText(
    "Manager's note (optional)",
  ) as HTMLTextAreaElement;
}

function makeButton(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Make packet",
  }) as HTMLButtonElement;
}

/** The button that opens the form, or null where the page offers none. */
function openButton(): HTMLButtonElement | null {
  return screen.queryByRole("button", {
    name: "Make a packet",
  }) as HTMLButtonElement | null;
}

/** Opens the form that makes a packet by its button, once the button is
 * there: the form waits behind it. */
async function openForm(): Promise<void> {
  await userEvent.click(
    await screen.findByRole("button", { name: "Make a packet" }),
  );
}

function rowTexts(): string[][] {
  const table = screen.getByRole("table", { name: "Board packets" });
  return Array.from(table.querySelectorAll("tbody tr")).map((row) =>
    Array.from(row.querySelectorAll("td")).map(
      (cell) => cell.textContent ?? "",
    ),
  );
}

/** What each call of the command sent: its key and its payload. */
async function sent(
  calls: Request[],
): Promise<{ key: string; payload: unknown }[]> {
  const bodies = [];
  for (const request of calls) {
    if (request.method === "POST") {
      const body = await request.clone().json();
      bodies.push({ key: body.idempotency_key, payload: body.payload });
    }
  }
  return bodies;
}

/** A packet as the packet page reads it, from the sample. */
function packet(id: string, version: number, latest: number, latestId: string) {
  return {
    ...SAMPLE,
    id,
    version,
    latest_version: latest,
    latest_id: latestId,
  };
}

// protects=a person makes a packet for a closed month from the page;
// fails_when=an open month is offered, the note is lost, or a refusal is silent;
// no_claim=requests are stubbed.
test("test_packets_list_page", async () => {
  const { calls, seen } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () => executed(SECOND, 3),
    [`GET /api/board-packets/${SECOND}`]: () =>
      json(200, packet(SECOND, 3, 3, SECOND)),
  });
  renderPage(staff("manager"));

  // The heading, the link back, and the association's name.
  const table = await screen.findByRole("table", { name: "Board packets" });
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Board packets");
  // Under the heading, a line that holds the one link neither the tabs nor
  // the side navigation has. No line names the association: the header
  // above the tabs does.
  expect(heading.nextElementSibling?.className).toBe("page-links");
  expect(heading.nextElementSibling?.textContent).toBe("Drafted reports");
  expect(
    Array.from(heading.nextElementSibling?.querySelectorAll("a") ?? []).map(
      (link) => [link.textContent, link.getAttribute("href")],
    ),
  ).toEqual([["Drafted reports", `${PAGE}/reports`]]);
  // No heading of level 2 until the button that opens the form is pressed.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();

  // The table: five columns; the month in words as a link to the packet;
  // the version; the UTC day; the maker; and a note only where there is one.
  expect(
    Array.from(table.querySelectorAll("thead th")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual(["Month", "Version", "Made", "By", "Note"]);
  expect(rowTexts()).toEqual([
    ["February 2025", "2", "Mar 5, 2025", "An agent", ""],
    [
      "February 2025",
      "1",
      "Mar 5, 2025",
      "manager@alder.example.com",
      "With a note",
    ],
    ["January 2025", "1", "Feb 3, 2025", "The system", ""],
  ]);
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["February 2025", `${PAGE}/${THIRD}`],
    ["February 2025", `${PAGE}/${SECOND}`],
    ["January 2025", `${PAGE}/${FIRST}`],
  ]);

  // The form, once its button is pressed: its heading, the closed months
  // only, the latest first, in words; the note box and how much it still
  // takes.
  await openForm();
  expect(
    screen.getAllByRole("heading", { level: 2 }).map((h2) => h2.textContent),
  ).toEqual(["Make a packet"]);
  expect(
    Array.from(monthSelect().options).map((option) => [
      option.value,
      option.textContent,
    ]),
  ).toEqual([
    ["2025-02", "February 2025"],
    ["2025-01", "January 2025"],
  ]);
  expect(monthSelect().value).toBe("2025-02");
  expect(noteBox().value).toBe("");
  expect(noteBox().maxLength).toBe(5000);
  expect(screen.getByText("5,000 characters left")).toBeTruthy();
  await userEvent.type(noteBox(), "Ten chars!");
  expect(screen.getByText("4,990 characters left")).toBeTruthy();
  expect(screen.queryByText("5,000 characters left")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();

  // Submitting calls the command with the month chosen and the note as it
  // was typed, line break included, and goes to the packet.
  await userEvent.selectOptions(monthSelect(), "January 2025");
  await userEvent.clear(noteBox());
  await userEvent.type(noteBox(), "  Dues are up to date.{enter}Two lines. ");
  await userEvent.click(makeButton());
  expect(
    await screen.findByText("Version 3 of 3", undefined, { timeout: 3000 }),
  ).toBeTruthy();
  expect(address()).toBe(`${PAGE}/${SECOND}`);
  const bodies = await sent(calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    period: "2025-01",
    note: "Dues are up to date.\nTwo lines.",
  });
  expect(bodies[0]?.key).toMatch(/^[0-9a-f-]{36}$/);
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    "POST /api/commands/make_board_packet",
    `GET /api/board-packets/${SECOND}`,
  ]);
});

// Until both first reads have come back the page shows its heading, its
// link and the loading text, and no table and no form.
test("shows the loading text, and no table and no form, until both reads have come back", async () => {
  let answerList: ((response: Response) => void) | undefined;
  let answerPeriods: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerList = resolve;
      }),
    [PERIODS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerPeriods = resolve;
      }),
  });
  renderPage();

  const loading = () => {
    expect(screen.getByText("Loading packets…")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
      "Board packets",
    );
    expect(screen.getAllByRole("link").map((link) => link.textContent)).toEqual(
      ["Drafted reports"],
    );
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByLabelText("Month")).toBeNull();
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  };
  loading();
  await vi.waitFor(() => expect(answerList).toBeDefined());
  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  // The list alone has come back: still loading, with no name and no table.
  answerList?.(json(200, list()));
  await settled(["board-packets", ASSOCIATION_ID]);
  loading();
  answerPeriods?.(json(200, { items: PERIODS }));
  expect(
    await screen.findByRole("table", { name: "Board packets" }),
  ).toBeTruthy();
  expect(screen.queryByText("Loading packets…")).toBeNull();
  // The button that opens the form is there, and can be pressed.
  expect(openButton()?.disabled).toBe(false);
});

// The months alone have come back: the page is still loading.
test("is still loading while the months are known and the list is not", async () => {
  let answerList: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerList = resolve;
      }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
  });
  renderPage();
  await vi.waitFor(() => expect(answerList).toBeDefined());
  await settled(["periods", ASSOCIATION_ID]);
  expect(screen.getByText("Loading packets…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByLabelText("Month")).toBeNull();
  // Nor is the button that opens the form.
  expect(openButton()).toBeNull();
  expect(screen.queryByText("No such association.")).toBeNull();
  answerList?.(json(200, list([])));
  // January and February are closed and have no packet: a row for each,
  // the latest first, and not the sentence of a page with nothing to list.
  expect(
    await screen.findByRole("table", { name: "Board packets" }),
  ).toBeTruthy();
  expect(rowTexts()).toEqual([
    ["February 2025", "No packet yet"],
    ["January 2025", "No packet yet"],
  ]);
  expect(screen.queryByText("No packet yet.")).toBeNull();
  await openForm();
  expect(monthSelect().value).toBe("2025-02");
});

// A failed read is said as a failure, with a button that reads both again.
// It wins over a read that is still on its way.
test("says when a read failed, and reads both again", async () => {
  let listFails = true;
  let periodsFail = false;
  let holdPeriods = true;
  let answerPeriods: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [LIST_ROUTE]: () =>
      listFails ? json(500, { detail: "Server error" }) : json(200, list()),
    [PERIODS_ROUTE]: () => {
      if (holdPeriods) {
        return new Promise<Response>((resolve) => {
          answerPeriods = resolve;
        });
      }
      return periodsFail
        ? json(500, { detail: "Server error" })
        : json(200, { items: PERIODS });
    },
  });
  renderPage();

  // The list has failed and the months are still on their way: the failure
  // is shown, and the button cannot be pressed.
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the packets. Read again");
  expect(screen.queryByText("Loading packets…")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByLabelText("Month")).toBeNull();
  // Nor is the button that opens the form.
  expect(openButton()).toBeNull();
  const again = () =>
    screen.getByRole("button", { name: "Read again" }) as HTMLButtonElement;
  expect(again().disabled).toBe(true);
  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  await vi.waitFor(() => expect(again().disabled).toBe(false));
  expect(seen()).toHaveLength(2);

  // Read again: both reads are repeated. Now the months fail.
  listFails = false;
  holdPeriods = false;
  periodsFail = true;
  await userEvent.click(again());
  await vi.waitFor(() => expect(seen()).toHaveLength(4));
  await vi.waitFor(() => expect(again().disabled).toBe(false));
  expect(screen.getByRole("alert").textContent).toBe(
    "Could not load the packets. Read again",
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByLabelText("Month")).toBeNull();
  expect(openButton()).toBeNull();

  // Read again: both answer, and the page is there.
  periodsFail = false;
  await userEvent.click(again());
  expect(
    await screen.findByRole("table", { name: "Board packets" }),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
  ]);
});

// A request that never gets an answer is a failed read as well.
test("says when the list could not be reached", async () => {
  stubFetch({
    [LIST_ROUTE]: () => Promise.reject(new TypeError("Failed to fetch")),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
  });
  renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the packets. Read again");
  expect(screen.queryByText("No such association.")).toBeNull();
});

// When the list answers 404 there is no such association, whatever the
// months answer.
test.each([
  ["answer 200", () => json(200, { items: PERIODS })],
  ["answer 404", () => json(404, { detail: "not found" })],
  ["fail", () => json(500, { detail: "Server error" })],
  ["never answer", () => new Promise<Response>(() => {})],
])(
  "says there is no such association when the list answers 404 and the months %s",
  async (_name, periods) => {
    stubFetch({
      [LIST_ROUTE]: () => json(404, { detail: "not found" }),
      [PERIODS_ROUTE]: periods,
    });
    renderPage();

    const said = await screen.findByText("No such association.");
    // Under the heading and the link, and nothing else.
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading.textContent).toBe("Board packets");
    expect(heading.nextElementSibling?.className).toBe("page-links");
    expect(heading.nextElementSibling?.textContent).toBe("Drafted reports");
    expect(heading.nextElementSibling?.nextElementSibling).toBe(said);
    expect(said.nextElementSibling).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText("Loading packets…")).toBeNull();
  },
);

// With no packet the table is replaced by a line, and with no closed month
// the form is.
test("says when there is no packet yet and when no month is closed yet", async () => {
  stubFetch(
    readRoutes([], [period("2025-01", false), period("2025-02", false)]),
  );
  renderPage(staff("accountant"));

  expect(await screen.findByText("No packet yet.")).toBeTruthy();
  expect(screen.getByText("No month is closed yet.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByLabelText("Month")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  // With no closed month there is no heading of level 2 either: the line
  // stands where the button would.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
});

// An association with no ledger: its name, one line, and neither of the
// two lines above.
test("says the association has no ledger when the months answer 404", async () => {
  stubFetch({
    [LIST_ROUTE]: () => json(200, list([])),
    [PERIODS_ROUTE]: () => json(404, { detail: "not found" }),
  });
  renderPage();

  const said = await screen.findByText("This association has no ledger yet.");
  // The one line stands under the line of links: no line names the
  // association.
  expect(said.previousElementSibling?.className).toBe("page-links");
  expect(said.previousElementSibling?.textContent).toBe("Drafted reports");
  expect(said.nextElementSibling).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(screen.queryByText("No packet yet.")).toBeNull();
  expect(screen.queryByText("No month is closed yet.")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

// A read-only user reads the table and is shown no form and no line about
// the months.
test("a read-only user sees the packets and no form", async () => {
  for (const periods of [PERIODS, [period("2025-01", false)]]) {
    stubFetch(readRoutes(ITEMS, periods));
    const page = renderPage(staff("read_only"));
    expect(
      await screen.findByRole("table", { name: "Board packets" }),
    ).toBeTruthy();
    expect(rowTexts()).toHaveLength(3);
    expect(screen.queryByRole("heading", { name: "Make a packet" })).toBeNull();
    expect(screen.queryByLabelText("Month")).toBeNull();
    expect(screen.queryByLabelText("Manager's note (optional)")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText("No month is closed yet.")).toBeNull();
    page.unmount();
    queryClient.clear();
  }
});

// Each of the three roles that may make a packet is shown the form.
test.each(["admin", "accountant", "manager"] as const)(
  "shows the form to a user of the role %s",
  async (role) => {
    stubFetch(readRoutes());
    renderPage(staff(role));
    await openForm();
    expect(await screen.findByLabelText("Month")).toBeTruthy();
    expect(makeButton().disabled).toBe(false);
  },
);

// The page trims the note, takes every NUL character out of it, and sends
// null when nothing is left.
test.each([
  ["an empty note", "", null],
  ["a note of spaces only", "   \n \t ", null],
  ["a note of a NUL character and spaces", " \u0000 \u0000", null],
  [
    "a note with a NUL character in it",
    " Dues\u0000 are\u0000 up.\u0000 ",
    "Dues are up.",
  ],
  [
    "a note with white space inside",
    "First.\n\n  Second.",
    "First.\n\n  Second.",
  ],
])("sends %s as it should be sent", async (_name, typed, note) => {
  const { calls } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () => refused(409, "period_open"),
  });
  renderPage();
  await openForm();
  await screen.findByLabelText("Month");
  fireEvent.change(noteBox(), { target: { value: typed } });
  await userEvent.click(makeButton());
  await screen.findByRole("alert");
  expect((await sent(calls))[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    period: "2025-02",
    note,
  });
});

// Each refusal shows its message, and the form stays as it was.
test.each([
  [
    "period_open",
    () => refused(409, "period_open"),
    "That month is not closed.",
  ],
  ["a 403", () => refused(403, "forbidden"), "Your role cannot do this."],
  [
    "a 403 with no body",
    () => new Response(null, { status: 403 }),
    "Your role cannot do this.",
  ],
  [
    "another refusal",
    () => refused(409, "not_set_up"),
    "The packet could not be made: not_set_up",
  ],
  [
    "a 422",
    () => refused(422, "validation_error"),
    "The packet could not be made: validation_error",
  ],
  [
    "a 500 with internal_error",
    () =>
      json(500, {
        outcome: "failed",
        error_code: "internal_error",
        detail: "internal error",
        audit_id: AUDIT_ID,
      }),
    "The packet could not be made: internal_error",
  ],
  [
    "a 400 with no code",
    () => json(400, { detail: "Bad request" }),
    "The packet could not be made.",
  ],
  [
    "a 413 that is not JSON",
    () => new Response("<h1>Too large</h1>", { status: 413 }),
    "The packet could not be made.",
  ],
])("shows the message of %s", async (_name, answer, message) => {
  const { calls } = stubFetch({ ...readRoutes(), [COMMAND_ROUTE]: answer });
  renderPage(staff("manager"));
  await openForm();
  await screen.findByLabelText("Month");
  await userEvent.type(noteBox(), "A note.");
  await userEvent.click(makeButton());

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(message);
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  // Still on the list, with the form as it was and ready to be sent again.
  expect(address()).toBe(PAGE);
  expect(noteBox().value).toBe("A note.");
  expect(noteBox().disabled).toBe(false);
  expect(monthSelect().disabled).toBe(false);
  expect(makeButton().disabled).toBe(false);
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  expect(screen.queryByText("The result is not known.")).toBeNull();
  expect(await sent(calls)).toHaveLength(1);
});

// While a call is on its way the button cannot be pressed, and the month
// and the note cannot be changed.
test("the button is disabled while a call is on its way", async () => {
  let answer: ((response: Response) => void) | undefined;
  const { calls } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage();
  await openForm();
  await screen.findByLabelText("Month");
  expect(makeButton().disabled).toBe(false);
  await userEvent.click(makeButton());
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(makeButton().disabled).toBe(true);
  expect(monthSelect().disabled).toBe(true);
  expect(noteBox().disabled).toBe(true);
  // A second press while it is on its way sends nothing.
  await userEvent.click(makeButton());
  fireEvent.submit(makeButton().closest("form") as HTMLFormElement);
  expect(await sent(calls)).toHaveLength(1);

  answer?.(refused(409, "period_open"));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(makeButton().disabled).toBe(false);
  expect(monthSelect().disabled).toBe(false);
  expect(noteBox().disabled).toBe(false);
});

// The note box takes 5,000 characters and not a 5,001st, and says how many
// it still takes.
test("the note box takes 5,000 characters and no more", async () => {
  const { calls } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () => refused(409, "period_open"),
  });
  renderPage();
  await openForm();
  await screen.findByLabelText("Month");
  expect(screen.getByText("5,000 characters left")).toBeTruthy();
  fireEvent.change(noteBox(), { target: { value: "x".repeat(4998) } });
  expect(screen.getByText("2 characters left")).toBeTruthy();
  await userEvent.type(noteBox(), "y");
  expect(screen.getByText("1 character left")).toBeTruthy();
  expect(noteBox().value).toHaveLength(4999);
  // The 5,000th is taken and the 5,001st is not, typed or pasted.
  await userEvent.type(noteBox(), "zz");
  expect(noteBox().value).toHaveLength(5000);
  expect(noteBox().value.endsWith("xyz")).toBe(true);
  expect(screen.getByText("0 characters left")).toBeTruthy();
  fireEvent.change(noteBox(), { target: { value: "w".repeat(5001) } });
  expect(noteBox().value).toBe("w".repeat(5000));
  expect(screen.getByText("0 characters left")).toBeTruthy();
  await userEvent.click(makeButton());
  await screen.findByRole("alert");
  expect((await sent(calls))[0]?.payload).toEqual({
    association_id: ASSOCIATION_ID,
    period: "2025-02",
    note: "w".repeat(5000),
  });
});

// protects=a press whose answer was lost can only be tried again as the same call, so it never becomes two packets while the page stays open, and a deliberate second press makes the next version;
// fails_when="Try again" sends a new key or another payload, the month or the note can be changed before an answer, or two answered presses share a key;
// no_claim=requests are stubbed; the pinned key lives as long as the page, so not across a reload.
test("test_packet_form_keys", async () => {
  // In turn: no answer at all; a 502 with no code; a refusal; no answer;
  // the packet is made; and, for a press that is meant, the next version.
  const answers: (() => Response | Promise<Response>)[] = [
    () => Promise.reject(new TypeError("Failed to fetch")),
    () => new Response("<html>Bad Gateway</html>", { status: 502 }),
    () => refused(409, "period_open"),
    () => Promise.reject(new TypeError("Failed to fetch")),
    () => executed(THIRD, 2),
    () => executed(SECOND, 3),
  ];
  let next = 0;
  const { calls } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () => {
      const answer = answers[next];
      next += 1;
      if (!answer) {
        throw new Error("one call too many");
      }
      return answer();
    },
    [`GET /api/board-packets/${THIRD}`]: () =>
      json(200, packet(THIRD, 2, 2, THIRD)),
    [`GET /api/board-packets/${SECOND}`]: () =>
      json(200, packet(SECOND, 3, 3, SECOND)),
  });
  renderPage(staff("accountant"));
  await openForm();
  await screen.findByLabelText("Month");
  await userEvent.selectOptions(monthSelect(), "January 2025");
  await userEvent.type(noteBox(), "Once only.");
  const tryAgain = () =>
    screen.getByRole("button", { name: "Try again" }) as HTMLButtonElement;
  const notKnown = async (note = "Once only.") => {
    await vi.waitFor(() =>
      expect(screen.getByRole("alert").textContent).toBe(
        "The result is not known.",
      ),
    );
    await vi.waitFor(() => expect(tryAgain().disabled).toBe(false));
    // In place of "Make packet"; the month and the note cannot be changed.
    expect(screen.queryByRole("button", { name: "Make packet" })).toBeNull();
    // The two buttons: "Try again", and "Cancel", which cannot be pressed
    // while a result is not known.
    expect(
      screen
        .getAllByRole("button")
        .map((one) => [one.textContent, (one as HTMLButtonElement).disabled]),
    ).toEqual([
      ["Try again", false],
      ["Cancel", true],
    ]);
    expect(monthSelect().disabled).toBe(true);
    expect(noteBox().disabled).toBe(true);
    expect(monthSelect().value).toBe("2025-01");
    expect(noteBox().value).toBe(note);
    expect(address()).toBe(PAGE);
  };

  // 1. No answer: the result is not known.
  await userEvent.click(makeButton());
  await notKnown();
  // 2. Try again gets a 502 with no code: still not known.
  await userEvent.click(tryAgain());
  await vi.waitFor(() => expect(next).toBe(2));
  await notKnown();
  // 3. Try again is refused: the form is back, with the refusal's message.
  await userEvent.click(tryAgain());
  await vi.waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "That month is not closed.",
    ),
  );
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  expect(screen.queryByText("The result is not known.")).toBeNull();
  expect(makeButton().disabled).toBe(false);
  expect(monthSelect().disabled).toBe(false);
  expect(noteBox().disabled).toBe(false);
  let bodies = await sent(calls);
  expect(bodies).toHaveLength(3);
  // The three went out as one call: the same payload under the same key.
  const payload = {
    association_id: ASSOCIATION_ID,
    period: "2025-01",
    note: "Once only.",
  };
  expect(bodies.map((body) => body.payload)).toEqual([
    payload,
    payload,
    payload,
  ]);
  expect(new Set(bodies.map((body) => body.key)).size).toBe(1);

  // 4. A new press, with the note changed, is a new call under a new key.
  await userEvent.type(noteBox(), " Twice.");
  await userEvent.click(makeButton());
  await notKnown("Once only. Twice.");
  // 5. Try again answers `executed`: the page goes to the packet.
  await userEvent.click(tryAgain());
  expect(
    await screen.findByText("Version 2 of 2", undefined, { timeout: 3000 }),
  ).toBeTruthy();
  expect(address()).toBe(`${PAGE}/${THIRD}`);
  bodies = await sent(calls);
  expect(bodies).toHaveLength(5);
  const second = { ...payload, note: "Once only. Twice." };
  expect(bodies.slice(3).map((body) => body.payload)).toEqual([second, second]);
  expect(bodies[3]?.key).toBe(bodies[4]?.key);
  expect(bodies[3]?.key).not.toBe(bodies[0]?.key);

  // 6. Back on the list, the same month and the same note are sent again
  // on purpose. Both this press and the last were answered `executed`:
  // they are two calls, under two different keys, and make two versions.
  await userEvent.click(screen.getByRole("link", { name: "Board packets" }));
  await openForm();
  await screen.findByLabelText("Month");
  expect(noteBox().value).toBe("");
  await userEvent.selectOptions(monthSelect(), "January 2025");
  await userEvent.type(noteBox(), "Once only. Twice.");
  await userEvent.click(makeButton());
  expect(
    await screen.findByText("Version 3 of 3", undefined, { timeout: 3000 }),
  ).toBeTruthy();
  expect(address()).toBe(`${PAGE}/${SECOND}`);
  bodies = await sent(calls);
  expect(bodies).toHaveLength(6);
  expect(bodies[5]?.payload).toEqual(second);
  expect(bodies[5]?.key).toMatch(/^[0-9a-f-]{36}$/);
  expect(bodies[5]?.key).not.toBe(bodies[4]?.key);
  expect(new Set(bodies.map((body) => body.key)).size).toBe(3);
});

// After a packet is made, every cached answer about the association's
// packets is gone: a packet opened before is read afresh when it is opened
// again, and shows the newer version at once.
test("a packet opened before is read afresh after a newer version is made", async () => {
  let made = false;
  let holdFirst: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [LIST_ROUTE]: () =>
      json(
        200,
        list(
          made
            ? [
                item(SECOND, "2025-02", 2, false, BY_MANAGER),
                item(FIRST, "2025-02", 1, true, BY_MANAGER),
              ]
            : [item(FIRST, "2025-02", 1, true, BY_MANAGER)],
        ),
      ),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [COMMAND_ROUTE]: () => {
      made = true;
      return executed(SECOND, 2);
    },
    [`GET /api/board-packets/${FIRST}`]: () => {
      if (!made) {
        return json(200, packet(FIRST, 1, 1, FIRST));
      }
      return new Promise<Response>((resolve) => {
        holdFirst = resolve;
      });
    },
    [`GET /api/board-packets/${SECOND}`]: () =>
      json(200, packet(SECOND, 2, 2, SECOND)),
  });
  renderPage(ADMIN, `${PAGE}/${FIRST}`);

  // The first version, while it is the only one.
  expect(await screen.findByText("Version 1 of 1")).toBeTruthy();
  expect(
    screen.queryByText("A newer version of this packet exists."),
  ).toBeNull();
  // To the list, and a second version of the same month is made.
  await userEvent.click(screen.getByRole("link", { name: "Board packets" }));
  await openForm();
  expect(await screen.findByLabelText("Month")).toBeTruthy();
  // February's one packet, and January, which is closed and has none.
  expect(rowTexts()).toHaveLength(2);
  expect(rowTexts()[1]).toEqual(["January 2025", "No packet yet"]);
  await userEvent.click(makeButton());
  expect(await screen.findByText("Version 2 of 2")).toBeTruthy();
  // Back to the list, which is read afresh and now holds both, above
  // January's row.
  await userEvent.click(screen.getByRole("link", { name: "Board packets" }));
  await vi.waitFor(() => expect(rowTexts()).toHaveLength(3));
  expect(rowTexts()[2]).toEqual(["January 2025", "No packet yet"]);
  expect(screen.queryByText("Loading packets…")).toBeNull();
  // The first version is opened again. What was read before is not shown:
  // not for a moment does the page say "of 1".
  await userEvent.click(
    within(screen.getByRole("table", { name: "Board packets" })).getAllByRole(
      "link",
    )[1] as HTMLElement,
  );
  expect(address()).toBe(`${PAGE}/${FIRST}`);
  expect(screen.getByText("Loading packet…")).toBeTruthy();
  expect(screen.queryByText("Version 1 of 1")).toBeNull();
  await vi.waitFor(() => expect(holdFirst).toBeDefined());
  expect(screen.queryByText("Version 1 of 1")).toBeNull();
  holdFirst?.(json(200, packet(FIRST, 1, 2, SECOND)));
  expect(await screen.findByText("Version 1 of 2")).toBeTruthy();
  expect(screen.queryByText("Version 1 of 1")).toBeNull();
  expect(
    screen
      .getByRole("link", { name: "Open the latest version" })
      .getAttribute("href"),
  ).toBe(`${PAGE}/${SECOND}`);
  expect(
    seen().filter((request) => request.endsWith(`/board-packets/${FIRST}`)),
  ).toHaveLength(2);
});

// Each row of the associations page links to that association's packets,
// last in its "Ledger" cell, and the app routes both addresses to the two
// pages.
test("each association row links to its packets, which the app shows at their routes", async () => {
  // A row's one link to a page is its name. Reached by the header's link
  // from the packets of an association, or from a packet or the drafted
  // reports, which have the packets' tab, the name leads to the packets.
  stubFetch({
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          associationRow({
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            unit_count: 84,
          }),
        ],
      }),
  });
  const page = renderAt("/associations?tab=board-packets", <Associations />);
  const row = (await screen.findByText("Abbott Townhomes")).closest("tr");
  expect(row).not.toBeNull();
  // The name is the row's one link, and leads to the packets.
  expect(
    within(row as HTMLElement)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Abbott Townhomes", PAGE]]);
  expect(
    screen.getByText("Choose an association to open its Board packets page."),
  ).toBeTruthy();
  page.unmount();

  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    ...readRoutes(),
    [`GET /api/board-packets/${FIRST}`]: () => json(200, SAMPLE),
  });
  const list = renderAt(PAGE, <App />);
  expect(
    await screen.findByRole("heading", { name: "Board packets" }),
  ).toBeTruthy();
  await openForm();
  expect(await screen.findByLabelText("Month")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  list.unmount();
  renderAt(`${PAGE}/${FIRST}`, <App />);
  expect(
    await screen.findByRole("heading", { level: 1, name: "Abbott Townhomes" }),
  ).toBeTruthy();
  expect(screen.getByText("Version 1 of 2")).toBeTruthy();
  // The company's name on the cover is the one GET /api/me gave.
  expect(screen.getByText(ADMIN.company.name)).toBeTruthy();
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

/** Where the router is, with what follows the path, and a way back, so
 * that a test can read the address and take the browser's Back. */
function Place() {
  const location = useLocation();
  const navigate = useNavigate();
  return (
    <>
      <p data-testid="place">
        {location.pathname}
        {location.search}
      </p>
      <button type="button" onClick={() => navigate(-1)}>
        Go back
      </button>
    </>
  );
}

/** The page as a signed-in user sees it, reached from another page, so
 * that the history holds a page before it. */
function renderFrom(before: string, path: string, user: StaffUser = ADMIN) {
  queryClient.setQueryData(SESSION_KEY, user);
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[before, path]} initialIndex={1}>
        <Routes>
          <Route
            path="/associations/:associationId/board-packets"
            element={<BoardPackets />}
          />
          <Route
            path="/associations/:associationId/board-packets/:packetId"
            element={<BoardPacket />}
          />
          <Route path="/work" element={<p>The work</p>} />
        </Routes>
        <Place />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function place(): string {
  return screen.getByTestId("place").textContent ?? "";
}

function cancelButton(): HTMLButtonElement {
  return screen.getByRole("button", { name: "Cancel" }) as HTMLButtonElement;
}

// protects=U4-25: the form that makes a packet waits behind a button and opens in the button's place: the page holds no heading of level 2 and no field until the button is pressed, the keyboard's place goes to Month when the form opens and to the button when it closes, and "Cancel" sends nothing;
// fails_when=for one of the three roles the form, its heading or a field is drawn when the page opens, the button does not stand above the table, the page offers the button with no closed month, with no ledger or to a read-only person, the pressed button is still drawn beside the form, the form does not start on the latest closed month, the keyboard's place is not in Month once the form is open or not on the button once it is closed, "Cancel" sends the command or keeps what was typed, or "Cancel" can be pressed while a call is on its way or its result is not known;
// no_claim=requests are stubbed. The Escape key closes nothing, by the spec's known limits.
test("the form that makes a packet waits behind its button", async () => {
  for (const role of ["admin", "accountant", "manager"] as const) {
    stubFetch(readRoutes());
    const view = renderPage(staff(role));
    const table = await screen.findByRole("table", { name: "Board packets" });
    // The button, above the table, and no heading of level 2 and no field.
    const open = openButton() as HTMLButtonElement;
    expect(open, role).not.toBeNull();
    expect(open.getAttribute("type")).toBe("button");
    expect(screen.getAllByRole("button"), role).toEqual([open]);
    expect(screen.queryByRole("heading", { level: 2 }), role).toBeNull();
    expect(document.querySelector("form"), role).toBeNull();
    expect(screen.queryByLabelText("Month"), role).toBeNull();
    expect(screen.queryByLabelText("Manager's note (optional)")).toBeNull();
    expect(
      screen.getByRole("heading", { level: 1 }).nextElementSibling?.className,
    ).toBe("page-links");
    expect(
      open.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
      role,
    ).toBeTruthy();
    expect(
      document.querySelector(".page-links")?.compareDocumentPosition(open) ?? 0,
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    view.unmount();
    queryClient.clear();
  }

  // A ledger and no closed month: the line, no heading and no button. No
  // ledger: its one line and no button. A read-only person: neither.
  stubFetch(readRoutes(ITEMS, [period("2025-01", false)]));
  let view = renderPage(staff("manager"));
  expect(await screen.findByText("No month is closed yet.")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  view.unmount();
  queryClient.clear();
  stubFetch({
    [LIST_ROUTE]: () => json(200, list([])),
    [PERIODS_ROUTE]: () => json(404, { detail: "not found" }),
  });
  view = renderPage(staff("manager"));
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  view.unmount();
  queryClient.clear();
  stubFetch(readRoutes());
  view = renderPage(staff("read_only"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("No month is closed yet.")).toBeNull();
  view.unmount();
  queryClient.clear();

  // Pressed: the form stands in the button's place, above the table, with
  // the keyboard's place in Month, on the latest closed month.
  let answer: ((response: Response) => void) | undefined;
  const { calls, seen } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderPage(staff("accountant"));
  await openForm();
  expect(openButton()).toBeNull();
  const form = document.querySelector("form.packet-form") as HTMLFormElement;
  const table = screen.getByRole("table", { name: "Board packets" });
  expect(
    form.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(form.previousElementSibling?.className).toBe("page-links");
  expect(
    within(form)
      .getAllByRole("heading", { level: 2 })
      .map((h2) => h2.textContent),
  ).toEqual(["Make a packet"]);
  expect(document.activeElement).toBe(monthSelect());
  expect(monthSelect().value).toBe("2025-02");
  // The form's own button, and after it "Cancel".
  expect(
    Array.from(form.querySelectorAll("button")).map((one) => [
      one.textContent,
      one.getAttribute("type"),
    ]),
  ).toEqual([
    ["Make packet", "submit"],
    ["Cancel", "button"],
  ]);

  // "Cancel": the form closes, nothing is sent, and the keyboard's place
  // is on the button that opened it.
  await userEvent.type(noteBox(), "A note that is dropped.");
  await userEvent.click(cancelButton());
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(openButton()).not.toBeNull();
  expect(document.activeElement).toBe(openButton());
  expect(await sent(calls)).toEqual([]);
  expect(seen().filter((call) => call.startsWith("POST"))).toEqual([]);
  expect(address()).toBe(PAGE);
  // Opened again it is empty, on the latest closed month.
  await openForm();
  expect(noteBox().value).toBe("");
  expect(monthSelect().value).toBe("2025-02");
  expect(document.activeElement).toBe(monthSelect());

  // "Cancel" is disabled while a call is on its way, and while its result
  // is not known.
  expect(cancelButton().disabled).toBe(false);
  await userEvent.click(makeButton());
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(cancelButton().disabled).toBe(true);
  await userEvent.click(cancelButton());
  expect(document.querySelector("form")).not.toBeNull();
  // An answer that says nothing of the command: the result is not known.
  answer?.(new Response("Bad gateway", { status: 502 }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known.",
  );
  expect(cancelButton().disabled).toBe(true);
  await userEvent.click(cancelButton());
  expect(document.querySelector("form")).not.toBeNull();
  expect(await sent(calls)).toHaveLength(1);
});

// protects=U4-26: the form says which version it would make, so that a person who makes a packet of a month that has one knows it: the month in words, the highest version of it in the list, and the next number;
// fails_when=the sentence is missing for a month that has a packet, is shown for a month with none, names another version than the month's highest, as the number of the list's rows or of the month's rows, does not change when another month is chosen, or stands elsewhere than between the line of the characters left and the form's button;
// no_claim=the lists are stubbed. The version is worked out from the list as the page read it: the command numbers the version, and a packet another person made since is not seen.
test("the form says which version of the month it would make", async () => {
  // March is closed too, and has no packet.
  const periods = [
    period("2025-01", true),
    period("2025-02", true),
    period("2025-03", true),
    period("2025-04", false),
  ];
  stubFetch(readRoutes(ITEMS, periods));
  const first = renderPage(staff("manager"));
  await openForm();
  const sentence = () =>
    document.querySelector(".packet-version")?.textContent ?? null;

  // The latest closed month has no packet: nothing of a version.
  expect(monthSelect().value).toBe("2025-03");
  expect(sentence()).toBeNull();
  expect(document.querySelector("form")?.textContent).not.toMatch(/version/i);

  // February has versions 1 and 2, January one packet.
  await userEvent.selectOptions(monthSelect(), "February 2025");
  expect(sentence()).toBe(
    "February 2025 already has version 2. This makes version 3.",
  );
  await userEvent.selectOptions(monthSelect(), "January 2025");
  expect(sentence()).toBe(
    "January 2025 already has version 1. This makes version 2.",
  );
  // Between the line of the characters left and the form's buttons.
  const line = document.querySelector(".packet-version") as HTMLElement;
  expect(line.tagName).toBe("P");
  expect(line.previousElementSibling?.className).toBe("characters-left");
  expect(line.nextElementSibling?.contains(makeButton())).toBe(true);
  await userEvent.selectOptions(monthSelect(), "March 2025");
  expect(sentence()).toBeNull();
  first.unmount();
  queryClient.clear();

  // The month's highest version, and not a number of rows: a list in
  // which February has versions 5 and 1 alone.
  stubFetch(
    readRoutes(
      [
        item(THIRD, "2025-02", 5, false, BY_AGENT),
        item(SECOND, "2025-02", 1, true, BY_MANAGER),
        item(FIRST, "2025-01", 1, false, BY_SYSTEM),
      ],
      PERIODS,
    ),
  );
  renderPage(staff("admin"));
  await openForm();
  expect(monthSelect().value).toBe("2025-02");
  expect(sentence()).toBe(
    "February 2025 already has version 5. This makes version 6.",
  );
});

// protects=U4-27: a packet to make on Work opens the form on its month: with `make` in the address the form is open on that month, and a form that closes takes `make` out of the address, leaves the rest and adds no step of history;
// fails_when=`?make=` of a closed month does not open the form on that month with the keyboard's place in Month, "Cancel" leaves `make` in the address, takes another parameter out with it or adds a step of history, so that Back leads to the address with `make`; or the form opens for an open month, for a value that is no month, for a read-only person or for an association with no ledger, or such a value is taken out of the address with no button pressed;
// no_claim=requests are stubbed, and the history is the router's in memory; that Back leads to Work in a browser is held by the browser test.
test("with make in the address the form opens on that month, and closing it takes make out", async () => {
  stubFetch(readRoutes());
  const first = renderFrom("/work", `${PAGE}?make=2025-01`, staff("manager"));
  // Open on January, with no button pressed, and the keyboard in Month.
  const month = (await screen.findByLabelText("Month")) as HTMLSelectElement;
  expect(month.value).toBe("2025-01");
  await vi.waitFor(() => expect(document.activeElement).toBe(month));
  expect(openButton()).toBeNull();
  expect(document.querySelector(".packet-version")?.textContent).toBe(
    "January 2025 already has version 1. This makes version 2.",
  );
  expect(place()).toBe(`${PAGE}?make=2025-01`);

  // "Cancel": the address holds no `make`, and Back leads to the page
  // before, not to the address with `make`.
  await userEvent.click(cancelButton());
  await vi.waitFor(() => expect(place()).toBe(PAGE));
  expect(document.querySelector("form")).toBeNull();
  expect(openButton()).not.toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Go back" }));
  await vi.waitFor(() => expect(place()).toBe("/work"));
  first.unmount();
  queryClient.clear();

  // The rest of the address is left as it is.
  stubFetch(readRoutes());
  const second = renderFrom(
    "/work",
    `${PAGE}?make=2025-01&period=2025-02`,
    staff("admin"),
  );
  expect(
    ((await screen.findByLabelText("Month")) as HTMLSelectElement).value,
  ).toBe("2025-01");
  await userEvent.click(cancelButton());
  await vi.waitFor(() => expect(place()).toBe(`${PAGE}?period=2025-02`));
  second.unmount();
  queryClient.clear();

  // Each of these leaves the form closed, with no button pressed, and the
  // address as it was: an open month, a value that is no month, a
  // read-only person, and an association with no ledger.
  const ignored: [string, StaffUser, boolean][] = [
    ["?make=2025-03", staff("manager"), true],
    ["?make=soon", staff("manager"), true],
    ["?make=2025-01", staff("read_only"), true],
    ["?make=2025-01", staff("manager"), false],
  ];
  for (const [search, user, ledger] of ignored) {
    stubFetch(
      ledger
        ? readRoutes()
        : {
            [LIST_ROUTE]: () => json(200, list([])),
            [PERIODS_ROUTE]: () => json(404, { detail: "not found" }),
          },
    );
    const view = renderFrom("/work", `${PAGE}${search}`, user);
    await screen.findByText(
      ledger ? "January 2025" : "This association has no ledger yet.",
    );
    await settled(["periods", ASSOCIATION_ID]);
    expect(document.querySelector("form"), search).toBeNull();
    expect(screen.queryByLabelText("Month"), search).toBeNull();
    expect(screen.queryByRole("heading", { level: 2 }), search).toBeNull();
    expect(place(), search).toBe(`${PAGE}${search}`);
    view.unmount();
    queryClient.clear();
  }

  // A value the page ignores stays until a form that was opened by the
  // button closes and takes it out.
  stubFetch(readRoutes());
  renderFrom("/work", `${PAGE}?make=soon`, staff("accountant"));
  await openForm();
  expect(monthSelect().value).toBe("2025-02");
  expect(place()).toBe(`${PAGE}?make=soon`);
  await userEvent.click(cancelButton());
  await vi.waitFor(() => expect(place()).toBe(PAGE));
  await userEvent.click(screen.getByRole("button", { name: "Go back" }));
  await vi.waitFor(() => expect(place()).toBe("/work"));
});

/** A month as the list writes one of `drafts_to_decide`. */
function waitingMonth(label: string): PacketList["drafts_to_decide"][number] {
  return { label, first_day: `${label}-01`, last_day: `${label}-28` };
}

/** The lines of the drafts that wait, as the page draws them. */
function waitingNotes(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>("p.waiting-note"));
}

// protects=U5-17: the Board packets page says that a drafted report waits for a decision, and leads to that month's draft: one line for each month of `drafts_to_decide`, under the line of links and above the button and the table;
// fails_when=with one month the page holds no such line, the line reads another sentence, its link has another name than "Read the draft of January 2025" or leads elsewhere than the drafted reports at `?period=2025-01`, the line stands under the button or the table, or the link "Drafted reports" is gone; with two months there are not two lines in the order the list gave them, the earliest first; with none a line is drawn; a read-only person is not shown the line; or the page asks anything but its two readings;
// no_claim=requests are stubbed, and the order of the months is the list's, which the server's test holds to earliest first. That a draft which is not to decide is not in the list is the server's to hold, and the look of the line is held by the style sheet's test and by a photograph.
test("a line for each month whose drafted report waits leads to that month's draft", async () => {
  // One month waits.
  const one = stubFetch({
    [LIST_ROUTE]: () =>
      json(200, { ...list(), drafts_to_decide: [waitingMonth("2025-01")] }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
  });
  let view = renderPage(staff("manager"));
  let table = await screen.findByRole("table", { name: "Board packets" });
  expect(waitingNotes().map((note) => note.textContent)).toEqual([
    "A drafted report waits for a decision. Read the draft of January 2025",
  ]);
  let note = waitingNotes()[0] as HTMLElement;
  expect(
    within(note)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Read the draft of January 2025", `${PAGE}/reports?period=2025-01`],
  ]);
  // Under the line of links, which still holds its one link, and above the
  // button and the table.
  expect(note.previousElementSibling?.className).toBe("page-links");
  expect(note.previousElementSibling?.textContent).toBe("Drafted reports");
  const open = openButton() as HTMLButtonElement;
  expect(
    note.compareDocumentPosition(open) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(
    note.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  // The form opens under the line, which stays.
  await openForm();
  const form = document.querySelector("form.packet-form") as HTMLFormElement;
  expect(form.previousElementSibling).toBe(note);
  expect(waitingNotes()).toHaveLength(1);
  // The two readings, and no other.
  expect(one.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
  ]);
  view.unmount();
  queryClient.clear();

  // Two months wait: two lines, in the order the list gave them, the
  // earliest first. A read-only person is shown them too: a line is no
  // button.
  stubFetch({
    [LIST_ROUTE]: () =>
      json(200, {
        ...list(),
        drafts_to_decide: [waitingMonth("2025-01"), waitingMonth("2025-02")],
      }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
  });
  view = renderPage(staff("read_only"));
  table = await screen.findByRole("table", { name: "Board packets" });
  expect(waitingNotes().map((line) => line.textContent)).toEqual([
    "A drafted report waits for a decision. Read the draft of January 2025",
    "A drafted report waits for a decision. Read the draft of February 2025",
  ]);
  expect(
    waitingNotes().map((line) => line.querySelector("a")?.getAttribute("href")),
  ).toEqual([
    `${PAGE}/reports?period=2025-01`,
    `${PAGE}/reports?period=2025-02`,
  ]);
  note = waitingNotes()[1] as HTMLElement;
  expect(
    note.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  view.unmount();
  queryClient.clear();

  // No month waits: no such line, and no such sentence anywhere.
  const none = stubFetch(readRoutes());
  renderPage(staff("manager"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(waitingNotes()).toEqual([]);
  expect(document.body.textContent).not.toContain("A drafted report waits");
  expect(document.body.textContent).not.toContain("Read the draft of");
  expect(none.seen()).toHaveLength(2);
});

// protects=U5-17: the Board packets page lists every closed month, so that a closed month with no packet is seen: the rows stand by month, the latest first, a month's packets as they stood, the highest version first, and a month with none as one row that says so;
// fails_when=a closed month with no packet has no row, its row has more or fewer than two cells, reads anything but the month in words and "No packet yet", holds a link, or does not span the other four columns; the months stand in another order than the latest first; a month's versions are not the list's rows in the list's order; an open month has a row; the sentence "No packet yet." is shown beside a table; with no closed month and no packet the sentence is not shown or a table is; a packet whose month the page does not hold as closed is left out or stands out of its month's place; or the page asks anything but its two readings;
// no_claim=requests are stubbed; the months are those the page has read for its form, and nothing more is asked for them. That the form and its sentence of the version are as they were is held by the tests of U4-25 and U4-26 above, which pass as they stood.
test("the table lists every closed month, the latest first, and says where a month has no packet", async () => {
  // Three closed months, packets of two of them and two versions of one.
  const three = [
    period("2025-01", true),
    period("2025-02", true),
    period("2025-03", true),
    period("2025-04", false),
  ];
  const first = stubFetch(readRoutes(ITEMS, three));
  let view = renderPage(staff("manager"));
  let table = await screen.findByRole("table", { name: "Board packets" });
  expect(rowTexts()).toEqual([
    ["March 2025", "No packet yet"],
    ["February 2025", "2", "Mar 5, 2025", "An agent", ""],
    [
      "February 2025",
      "1",
      "Mar 5, 2025",
      "manager@alder.example.com",
      "With a note",
    ],
    ["January 2025", "1", "Feb 3, 2025", "The system", ""],
  ]);
  // March's row: the month as text and no link, and one cell across the
  // other four.
  const march = table.querySelector("tbody tr") as HTMLTableRowElement;
  expect(march.querySelectorAll("a")).toHaveLength(0);
  expect(march.querySelectorAll("th")).toHaveLength(0);
  const cells = Array.from(march.querySelectorAll("td"));
  expect(cells.map((cell) => [cell.className, cell.colSpan])).toEqual([
    ["", 1],
    ["no-packet", 4],
  ]);
  // The packets' links are the three they were, in the rows they were.
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["February 2025", `${PAGE}/${THIRD}`],
    ["February 2025", `${PAGE}/${SECOND}`],
    ["January 2025", `${PAGE}/${FIRST}`],
  ]);
  // April is open: it has no row. And the sentence of a page with nothing
  // to list is not shown beside the table.
  expect(table.textContent).not.toContain("April 2025");
  expect(screen.queryByText("No packet yet.")).toBeNull();
  expect(first.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
  ]);
  view.unmount();
  queryClient.clear();

  // The month with no packet stands in its place, between two that have
  // one, and a read-only person is shown its row as well.
  stubFetch(
    readRoutes(
      [
        item(THIRD, "2025-03", 1, false, BY_AGENT),
        item(FIRST, "2025-01", 1, false, BY_SYSTEM),
      ],
      three,
    ),
  );
  view = renderPage(staff("read_only"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(rowTexts().map((row) => row.slice(0, 2))).toEqual([
    ["March 2025", "1"],
    ["February 2025", "No packet yet"],
    ["January 2025", "1"],
  ]);
  view.unmount();
  queryClient.clear();

  // Closed months and no packet at all: the table, a row for each month,
  // and not the sentence.
  stubFetch(readRoutes([], three));
  view = renderPage(staff("accountant"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(rowTexts()).toEqual([
    ["March 2025", "No packet yet"],
    ["February 2025", "No packet yet"],
    ["January 2025", "No packet yet"],
  ]);
  expect(screen.queryByText("No packet yet.")).toBeNull();
  view.unmount();
  queryClient.clear();

  // No closed month and no packet: the sentence, as before, and no table.
  stubFetch(readRoutes([], [period("2025-01", false)]));
  view = renderPage(staff("accountant"));
  expect((await screen.findByText("No packet yet.")).className).toBe("status");
  expect(screen.queryByRole("table")).toBeNull();
  view.unmount();
  queryClient.clear();

  // A packet of a month the page does not hold as closed is still a row,
  // in its month's place: February's two, between March and January.
  stubFetch(
    readRoutes(ITEMS, [
      period("2025-01", true),
      period("2025-02", false),
      period("2025-03", true),
    ]),
  );
  view = renderPage(staff("manager"));
  table = await screen.findByRole("table", { name: "Board packets" });
  expect(rowTexts().map((row) => row.slice(0, 2))).toEqual([
    ["March 2025", "No packet yet"],
    ["February 2025", "2"],
    ["February 2025", "1"],
    ["January 2025", "1"],
  ]);
  view.unmount();
  queryClient.clear();

  // And with no month held as closed at all, every packet is a row.
  stubFetch(readRoutes(ITEMS, [period("2025-01", false)]));
  renderPage(staff("read_only"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(rowTexts().map((row) => row.slice(0, 2))).toEqual([
    ["February 2025", "2"],
    ["February 2025", "1"],
    ["January 2025", "1"],
  ]);
});

// protects=U5-21: the count beside the side links follows a packet that was made: the page says that what waits has changed once its command was carried out, and at no other time;
// fails_when=after a packet is made the key of the shell's count is not invalidated; or it is invalidated by a form that was cancelled, by a command that was refused, or by a call whose result is not known; or the page itself asks the count;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here; that the shell then asks its reading once more is held by the shell's own test.
test("making a packet says that what waits has changed, and a refusal and a cancel do not", async () => {
  let answer: () => Response = () => refused(409, "period_open");
  const { calls, seenAll } = stubFetch({
    ...readRoutes(),
    [COMMAND_ROUTE]: () => answer(),
    [`GET /api/board-packets/${SECOND}`]: () =>
      json(200, packet(SECOND, 3, 3, SECOND)),
  });
  renderPage(staff("manager"));
  queryClient.setQueryData(WAITING_KEY, {
    work: 3,
    invoice_emails: 0,
    questionnaires: 0,
  });
  const stale = () => queryClient.getQueryState(WAITING_KEY)?.isInvalidated;

  // A form that is opened and cancelled: nothing is sent and nothing is
  // said of what waits.
  await openForm();
  await userEvent.type(noteBox(), "A note that is dropped.");
  await userEvent.click(cancelButton());
  expect(document.querySelector("form")).toBeNull();
  expect(await sent(calls)).toEqual([]);
  expect(stale()).toBe(false);

  // A command that was refused.
  await openForm();
  await userEvent.click(makeButton());
  expect((await screen.findByRole("alert")).textContent).toBe(
    "That month is not closed.",
  );
  expect(await sent(calls)).toHaveLength(1);
  expect(stale()).toBe(false);

  // A call whose result is not known: not yet.
  answer = () => new Response("Bad gateway", { status: 502 });
  await userEvent.click(makeButton());
  await screen.findByRole("button", { name: "Try again" });
  expect(await sent(calls)).toHaveLength(2);
  expect(stale()).toBe(false);

  // The same call again, and this time it is carried out: what waits has
  // changed.
  answer = () => executed(SECOND, 3);
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await vi.waitFor(() => expect(address()).toBe(`${PAGE}/${SECOND}`));
  expect(await sent(calls)).toHaveLength(3);
  expect(stale()).toBe(true);
  // The page asked nothing for the count: with no shell drawn the key has
  // nobody to ask for it.
  expect(
    seenAll().filter((request) => request.includes("/api/work/waiting")),
  ).toEqual([]);
});
