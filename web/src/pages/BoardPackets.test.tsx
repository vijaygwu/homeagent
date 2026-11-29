import { act, fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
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
  return { association: ASSOCIATION, items };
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
  expect(
    screen.getAllByRole("heading", { level: 2 }).map((h2) => h2.textContent),
  ).toEqual(["Make a packet"]);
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

  // The form: the closed months only, the latest first, in words; the
  // note box and how much it still takes.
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
  expect(makeButton().disabled).toBe(false);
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
  expect(screen.queryByText("No such association.")).toBeNull();
  answerList?.(json(200, list([])));
  expect(await screen.findByText("No packet yet.")).toBeTruthy();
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
  expect(
    screen.getAllByRole("heading", { level: 2 }).map((h2) => h2.textContent),
  ).toEqual(["Make a packet"]);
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
    expect(screen.getAllByRole("button")).toHaveLength(1);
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
  expect(await screen.findByLabelText("Month")).toBeTruthy();
  expect(rowTexts()).toHaveLength(1);
  await userEvent.click(makeButton());
  expect(await screen.findByText("Version 2 of 2")).toBeTruthy();
  // Back to the list, which is read afresh and now holds both.
  await userEvent.click(screen.getByRole("link", { name: "Board packets" }));
  await vi.waitFor(() => expect(rowTexts()).toHaveLength(2));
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
