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
import { expect, onTestFinished, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { SESSION_KEY } from "../session";
import { associationHeaderKey } from "../shell/AssociationHeader";
import { WAITING_KEY } from "../shell/waiting";
import { GIVEN_HOW, SIGNOFF_WORDS } from "../states";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "../test/helpers";
import { Associations } from "./Associations";
import { BoardPacket } from "./BoardPacket";
import { BoardPackets } from "./BoardPackets";
import sampleText from "./board-packet-v1.sample.json?raw";

type Period = components["schemas"]["PeriodOut"];
type PacketItem = components["schemas"]["BoardPacketItemOut"];
type PacketList = components["schemas"]["BoardPacketList"];
type Packet = components["schemas"]["BoardPacketOut"];
type Maker = components["schemas"]["ActorOut"];
type BankAccount = components["schemas"]["BankAccountOut"];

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

// What the list of what boards commonly review reads
// (docs/specs/b1-the-boards-monthly-list.md): the bank accounts, and the
// latest packet of the month it shows.
const BANK_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`;
const OPERATING_BANK = "01960000-0000-7000-8000-0000000000e1";
const RESERVE_BANK = "01960000-0000-7000-8000-0000000000e2";
const BANK_ACCOUNTS: BankAccount[] = [
  {
    id: OPERATING_BANK,
    name: "Operating account",
    opened_on: "2025-01-01",
    account: { code: "1000", name: "Operating cash" },
    fund: { code: "operating", name: "Operating fund" },
  },
  {
    id: RESERVE_BANK,
    name: "Reserve account",
    opened_on: "2025-01-01",
    account: { code: "1500", name: "Reserve cash" },
    fund: { code: "reserve", name: "Reserve fund" },
  },
];
/** The list's heading, of level 2, by which its section and its table are
 * named. */
const LIST_HEADING = "What boards commonly review";

function staff(role: StaffUser["role"]): StaffUser {
  const email = `${role}@alder.example.com`;
  return { ...ADMIN, role, email, label: email };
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
  label: "manager@alder.example.com",
};
const BY_AGENT: Maker = {
  type: "agent",
  id: "01960000-0000-7000-8000-000000000003",
  label: null,
};
const BY_SYSTEM: Maker = { type: "system", id: null, label: null };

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
    // Nothing is recorded of a packet until a test says so.
    deliveries: [],
    ratifications: [],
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

/** A packet of the list as the list of what boards commonly review reads
 * it: the sample's content, under the item's id, version and month. */
function packetOf(one: PacketItem): Packet {
  return {
    ...SAMPLE,
    id: one.id,
    version: one.version,
    period: { ...SAMPLE.period, ...one.period },
  };
}

/** The routes of the list's two reads: two bank accounts, and each packet
 * among the items. */
function listRoutes(items: PacketItem[]) {
  return {
    [BANK_ROUTE]: () => json(200, { items: BANK_ACCOUNTS }),
    ...Object.fromEntries(
      items.map((one) => [
        `GET /api/board-packets/${one.id}`,
        () => json(200, packetOf(one)),
      ]),
    ),
  };
}

/** The words of the page's headings of level 2, in order. */
function level2(): (string | null)[] {
  return screen
    .queryAllByRole("heading", { level: 2 })
    .map((heading) => heading.textContent);
}

/** The two reads the page makes first, each answering 200, and the reads
 * of the list of what boards commonly review, which stands last on the
 * page: two bank accounts, and for each packet among the items, that
 * packet with the sample's content. */
function readRoutes(items: PacketItem[] = ITEMS, periods: Period[] = PERIODS) {
  return {
    [LIST_ROUTE]: () => json(200, list(items)),
    [PERIODS_ROUTE]: () => json(200, { items: periods }),
    ...listRoutes(items),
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
  // The list under it has made its two reads.
  await screen.findByRole("table", { name: LIST_HEADING });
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
  // Until the button that opens the form is pressed, the headings of
  // level 2 are the list's alone.
  expect(level2()).toEqual([LIST_HEADING]);
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();

  // The table: seven columns; the month in words as a link to the packet;
  // the version; the UTC day; the maker; a note only where there is one;
  // and what was recorded of the packet as given and as ratified, which
  // is nothing here, with the words of each cell's button for a manager.
  expect(
    Array.from(table.querySelectorAll("thead th")).map(
      (cell) => cell.textContent,
    ),
  ).toEqual([
    "Month",
    "Version",
    "Made",
    "By",
    "Note",
    "Given to the board",
    "Ratified",
  ]);
  expect(rowTexts()).toEqual([
    [
      "February 2025",
      "2",
      "Mar 5, 2025",
      "An agent",
      "",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
    [
      "February 2025",
      "1",
      "Mar 5, 2025",
      "manager@alder.example.com",
      "With a note",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
    [
      "January 2025",
      "1",
      "Feb 3, 2025",
      "The system",
      "",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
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
  expect(level2()).toEqual(["Make a packet", LIST_HEADING]);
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
    // The list's reads, after the page's own: the bank accounts, and the
    // latest packet of the month it shows.
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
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
    ...listRoutes(ITEMS),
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
    ...listRoutes([]),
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
    ...listRoutes(ITEMS),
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
  // The list under it has made its two reads.
  await screen.findByRole("table", { name: LIST_HEADING });
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    // The list's reads, once the page is there.
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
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
    [BANK_ROUTE]: () => json(200, { items: BANK_ACCOUNTS }),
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
    // The page's buttons: the one that opens the form, and then the two
    // each of the three packets' rows offers, which record what was given
    // and ratified (docs/specs/r1-who-checked-and-what-was-sent.md).
    const buttons = screen.getAllByRole("button");
    expect(buttons[0], role).toBe(open);
    expect(
      buttons.map((button) => button.textContent),
      role,
    ).toEqual([
      "Make a packet",
      "Record given",
      "Record ratified",
      "Record given",
      "Record ratified",
      "Record given",
      "Record ratified",
    ]);
    expect(level2(), role).toEqual([LIST_HEADING]);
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

  // A ledger and no closed month: the line, no heading and no button but
  // the rows' six, which record what was given and ratified: "Make a
  // packet" is not among them. No ledger: its one line and no button. A
  // read-only person: neither.
  stubFetch(readRoutes(ITEMS, [period("2025-01", false)]));
  let view = renderPage(staff("manager"));
  expect(await screen.findByText("No month is closed yet.")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual([
    "Record given",
    "Record ratified",
    "Record given",
    "Record ratified",
    "Record given",
    "Record ratified",
  ]);
  expect(openButton()).toBeNull();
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
  expect(level2()).toEqual([LIST_HEADING]);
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
  expect(level2()).toEqual([LIST_HEADING]);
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
    // "January 2025" is found in the table of packets: the list's field
    // holds a choice of the same words.
    if (ledger) {
      await within(
        await screen.findByRole("table", { name: "Board packets" }),
      ).findByText("January 2025");
    } else {
      await screen.findByText("This association has no ledger yet.");
    }
    await settled(["periods", ASSOCIATION_ID]);
    expect(document.querySelector("form"), search).toBeNull();
    expect(screen.queryByLabelText("Month"), search).toBeNull();
    // With a ledger the headings of level 2 are the list's alone; with
    // none the list is not drawn, and there is none.
    expect(level2(), search).toEqual(ledger ? [LIST_HEADING] : []);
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
// fails_when=with one month the page holds no such line, the line reads another sentence, its link has another name than "Read the draft of January 2025" or leads elsewhere than the drafted reports at `?period=2025-01`, the line stands under the button or the table, or the link "Drafted reports" is gone; with two months there are not two lines in the order the list gave them, the earliest first; with none a line is drawn; a read-only person is not shown the line; or the page asks anything but its two readings and then the two reads of the list of what boards commonly review, which stands last on the page: the bank accounts and February's latest packet;
// no_claim=requests are stubbed, and the order of the months is the list's, which the server's test holds to earliest first. That a draft which is not to decide is not in the list is the server's to hold, and the look of the line is held by the style sheet's test and by a photograph.
test("a line for each month whose drafted report waits leads to that month's draft", async () => {
  // One month waits.
  const one = stubFetch({
    [LIST_ROUTE]: () =>
      json(200, { ...list(), drafts_to_decide: [waitingMonth("2025-01")] }),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    // The list of what boards commonly review stands last on the page
    // (docs/specs/b1-the-boards-monthly-list.md), and reads the bank
    // accounts and the latest packet of February.
    ...listRoutes(ITEMS),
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
  // The page's two readings, then the list's two reads, and no other.
  await listTable();
  expect(one.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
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
    ...listRoutes(ITEMS),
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
  // The page's two readings, then the list's two reads, and no other.
  await listTable();
  expect(none.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
  ]);
});

// protects=U5-17: the Board packets page lists every closed month, so that a closed month with no packet is seen: the rows stand by month, the latest first, a month's packets as they stood, the highest version first, and a month with none as one row that says so;
// fails_when=a closed month with no packet has no row, its row has more or fewer than two cells, reads anything but the month in words and "No packet yet", holds a link, or does not span the other four columns; the months stand in another order than the latest first; a month's versions are not the list's rows in the list's order; an open month has a row; the sentence "No packet yet." is shown beside a table; with no closed month and no packet the sentence is not shown or a table is; a packet whose month the page does not hold as closed is left out or stands out of its month's place; or the page asks anything but its two readings and then the bank accounts, which the list of what boards commonly review reads, last on the page, for March, a month with no packet to read;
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
    [
      "February 2025",
      "2",
      "Mar 5, 2025",
      "An agent",
      "",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
    [
      "February 2025",
      "1",
      "Mar 5, 2025",
      "manager@alder.example.com",
      "With a note",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
    [
      "January 2025",
      "1",
      "Feb 3, 2025",
      "The system",
      "",
      "Not givenRecord given",
      "Not ratifiedRecord ratified",
    ],
  ]);
  // March's row: the month as text and no link, and one cell across the
  // other six: the table gained the two columns of what was recorded of a
  // packet.
  const march = table.querySelector("tbody tr") as HTMLTableRowElement;
  expect(march.querySelectorAll("a")).toHaveLength(0);
  expect(march.querySelectorAll("th")).toHaveLength(0);
  const cells = Array.from(march.querySelectorAll("td"));
  expect(cells.map((cell) => [cell.className, cell.colSpan])).toEqual([
    ["", 1],
    ["no-packet", 6],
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
  // The page's two readings, and the list's read of the bank accounts:
  // March, the month the list shows, has no packet to read.
  await listTable();
  expect(first.seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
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

// --- What boards commonly review (docs/specs/b1-the-boards-monthly-list.md) ---

const STATEMENTS = `/associations/${ASSOCIATION_ID}/statements`;
const BANK_PAGE = `/associations/${ASSOCIATION_ID}/bank`;

// The two sentences that say what the list is and what it is not, word
// for word, and the two that stand in a cell.
const WHAT_IT_IS =
  "Things boards commonly review each month, drawn from public guidance for community associations, with where each one is in the product for the month chosen and whether that month's latest packet holds it.";
const WHAT_IT_IS_NOT =
  "This is not a statement of what any law or any association's documents ask for. A board's own counsel and documents decide that.";
const BANK_STATEMENTS =
  "Not held as a document. The lines of each statement, as they were taken in, stand under its reconciliation on the Bank page.";
const IN_PART =
  "In part The packet lists the payments made to vendors. It does not list a bank's fee or a transfer between the funds.";

/** The list's section: the region its heading names. */
function listSection(): HTMLElement {
  return screen.getByRole("region", { name: LIST_HEADING });
}

/** The list's table, once its reads have come back. */
async function listTable(): Promise<HTMLElement> {
  return screen.findByRole("table", { name: LIST_HEADING });
}

/** The field that chooses the list's month. */
function listFor(): HTMLSelectElement {
  return screen.getByLabelText("List for") as HTMLSelectElement;
}

/** The rows of the list's table, as the texts of their cells. */
function listRows(): string[][] {
  const table = screen.getByRole("table", { name: LIST_HEADING });
  return Array.from(table.querySelectorAll("tbody tr"), (row) =>
    Array.from(row.children, (cell) => cell.textContent ?? ""),
  );
}

function listColumns(): string[] {
  const table = screen.getByRole("table", { name: LIST_HEADING });
  return Array.from(
    table.querySelectorAll("thead th"),
    (cell) => cell.textContent ?? "",
  );
}

/** The line about the month's packet, above the list's table. */
function packetLine(): string {
  return listSection().querySelector(".board-list-packet")?.textContent ?? "";
}

/**
 * Every name the section gives an element, as assistive technology and a
 * query by a label read one: the whole text of each `label`, each
 * `aria-label`, and the text each `aria-labelledby` points at.
 */
function namesIn(section: HTMLElement): string[] {
  const names: string[] = [];
  for (const element of [section, ...section.querySelectorAll("*")]) {
    if (element.tagName === "LABEL") {
      names.push(element.textContent ?? "");
    }
    const label = element.getAttribute("aria-label");
    if (label !== null) {
      names.push(label);
    }
    const ids = element.getAttribute("aria-labelledby");
    if (ids !== null) {
      names.push(
        ids
          .split(/\s+/)
          .map((id) => document.getElementById(id)?.textContent ?? "")
          .join(" "),
      );
    }
  }
  return names;
}

/** Holds the section to no name with "month" in it, in any case: the
 * browser tests find the packet form's field by the label "Month", which
 * answers to every name that holds the word. */
function expectNoNameWithMonth(state: string) {
  const names = namesIn(listSection());
  expect(names.length, state).toBeGreaterThan(0);
  for (const name of names) {
    expect(name, state).not.toMatch(/month/i);
  }
  // The scan sees what it looks for.
  expect("List for the Month").toMatch(/month/i);
}

/** The eight things, in the order of the list. */
const REVIEWED = [
  "Reconciliation of the operating account",
  "Reconciliation of the reserve account",
  "Actual income and expenses against the budget",
  "The bank's statements",
  "Income and expense statement",
  "Check register",
  "General ledger",
  "Owners who are behind",
];

/** Where each of the eight is in the product, as the list words it, with
 * a bank account behind each fund. */
const IN_PRODUCT = [
  "Bank reconciliation: Operating account",
  "Bank reconciliation: Reserve account",
  "Income statement",
  BANK_STATEMENTS,
  "Income statement",
  "Check register",
  "General ledger",
  "Owners' balances by age",
];

// protects=B1-16, packet rule 2 and the rule that the list states what the product holds: on the Board packets page, under the table of packets, a section says for the latest closed month what boards commonly review, where each of the eight things is in the product, and whether the month's latest packet holds it, in the words the spec gives it and no other, and asks the bank accounts once and that packet once;
// fails_when=the section is not the last element under the page's `section`, stands above the table of packets or holds a `form`, its heading or one of its two sentences differs by a word, the field "List for" does not hold the two closed months in words, the latest first and chosen, or holds an open month, the line names the month's first packet and not its highest version or leads elsewhere, a column or a row is missing, out of order or worded otherwise, an answer differs from what the packet's content holds, a link leaves the month out or leads to another page or another bank account, the page's headings of level 2 are not the list's alone before the button is pressed or not the form's and then the list's with the form open, the packet the line names is not the packet of the month's first row of the table above it, the section asks anything but the bank accounts and that packet or asks one of them twice, a word is added to the section, the name of a law or of a state among them, or an element of the section is named with "month";
// no_claim=requests are stubbed; the packet is the sample's content: that the eight answers follow the content is held by packetHolds.test.ts.
test("the list of what boards commonly review stands last, with its words, its links and what the latest packet holds", async () => {
  const { seen } = stubFetch(readRoutes());
  renderPage(staff("manager"));
  const table = await listTable();
  const section = listSection();

  // Last under the page's section, after the table of packets, with no
  // form in it.
  const page = screen.getByRole("heading", { level: 1 })
    .parentElement as HTMLElement;
  expect(page.lastElementChild).toBe(section);
  expect([section.tagName, section.className]).toEqual([
    "SECTION",
    "board-list",
  ]);
  const packets = screen.getByRole("table", { name: "Board packets" });
  expect(section.previousElementSibling).toBe(packets.parentElement);
  expect(
    packets.compareDocumentPosition(section) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  expect(section.querySelector("form")).toBeNull();
  expect(section.querySelector("button")).toBeNull();
  expect(section.querySelector(".pill")).toBeNull();

  // Its heading, of level 2, and the page's headings of level 2: the
  // list's alone, and with the form open the form's and then the list's.
  expect(section.firstElementChild?.tagName).toBe("H2");
  expect(level2()).toEqual([LIST_HEADING]);
  // Its two sentences, word for word.
  expect(
    Array.from(
      section.querySelectorAll(":scope > p"),
      (line) => line.textContent,
    ),
  ).toEqual([
    WHAT_IT_IS,
    WHAT_IT_IS_NOT,
    "Latest packet: February 2025, version 2",
  ]);
  // The field: the closed months in words, the latest first and chosen.
  expect(
    Array.from(listFor().options, (option) => [
      option.value,
      option.textContent,
    ]),
  ).toEqual([
    ["2025-02", "February 2025"],
    ["2025-01", "January 2025"],
  ]);
  expect(listFor().value).toBe("2025-02");

  // The line about the packet: the highest version of the month, which
  // is not the first made, with a link to it. It is the packet of the
  // month's first row in the table above.
  expect(packetLine()).toBe("Latest packet: February 2025, version 2");
  const latest = within(section).getByRole("link", {
    name: "February 2025, version 2",
  });
  expect(latest.getAttribute("href")).toBe(`${PAGE}/${THIRD}`);
  const firstRow = within(packets).getAllByRole("link", {
    name: "February 2025",
  })[0];
  expect(firstRow?.getAttribute("href")).toBe(latest.getAttribute("href"));

  // The table, in a card, named by the section's heading: three columns
  // and eight rows, each cell as the spec words it.
  expect(table.parentElement?.className).toBe("table-card");
  expect(table.parentElement?.parentElement).toBe(section);
  expect(listColumns()).toEqual([
    "A board commonly reviews",
    "In the product",
    "In the packet",
  ]);
  const held = [
    "In the packet",
    "In the packet",
    "In the packet",
    "Not in the packet",
    "In the packet",
    IN_PART,
    "Not in the packet",
    "In the packet",
  ];
  expect(listRows()).toEqual(
    REVIEWED.map((reviews, at) => [reviews, IN_PRODUCT[at], held[at]]),
  );
  // Each link's address, with the month and, for a reconciliation, the
  // bank account's id.
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    [
      "Bank reconciliation: Operating account",
      `${BANK_PAGE}?account=${OPERATING_BANK}&period=2025-02`,
    ],
    [
      "Bank reconciliation: Reserve account",
      `${BANK_PAGE}?account=${RESERVE_BANK}&period=2025-02`,
    ],
    ["Income statement", `${STATEMENTS}?period=2025-02&view=income-statement`],
    ["Income statement", `${STATEMENTS}?period=2025-02&view=income-statement`],
    ["Check register", `${STATEMENTS}?period=2025-02&view=check-register`],
    ["General ledger", `${STATEMENTS}?period=2025-02&view=general-ledger`],
    [
      "Owners' balances by age",
      `${STATEMENTS}?period=2025-02&view=receivables`,
    ],
  ]);
  // No link leads out of the product.
  for (const link of within(section).getAllByRole("link")) {
    expect(link.getAttribute("href")).toMatch(/^\/associations\//);
  }

  // The section's whole text, for a month with a packet: a word that is
  // added, the name of a law or of a state among them, fails this.
  expect(section.textContent).toBe(
    [
      LIST_HEADING,
      WHAT_IT_IS,
      WHAT_IT_IS_NOT,
      "List for",
      "February 2025",
      "January 2025",
      "Latest packet: February 2025, version 2",
      "A board commonly reviews",
      "In the product",
      "In the packet",
      ...REVIEWED.flatMap((reviews, at) => [reviews, IN_PRODUCT[at], held[at]]),
    ].join(""),
  );
  // Nothing in it is named with "month", and its table and its section
  // are named by its heading.
  expectNoNameWithMonth("with a packet");
  expect(namesIn(section)).toEqual([
    LIST_HEADING,
    "List forFebruary 2025January 2025",
    LIST_HEADING,
  ]);
  expect(screen.queryByLabelText("Month")).toBeNull();

  // The page asked its own two reads, and then the bank accounts once
  // and that packet once.
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
  ]);

  // With the form open: the form's heading, and then the list's. The
  // form's field is the one the label "Month" finds.
  await openForm();
  expect(level2()).toEqual(["Make a packet", LIST_HEADING]);
  expect(screen.getAllByLabelText("Month")).toEqual([monthSelect()]);
  expect(page.lastElementChild).toBe(section);
  expectNoNameWithMonth("with the form open");
  expect(seen()).toHaveLength(4);
});

// protects=B1-16: the list is for a closed month, the one the address names or else the latest: `period` of the address chooses it, the field puts the month in the address as a new step of the history and leaves every other parameter as it is, and a packet the page holds is not asked for again;
// fails_when=`?period=2025-01` does not show January and its packet, an open month or a value that is no month shows anything but the latest closed month, a change of the field does not change the address, replaces the step of the history, takes `make` out or closes the form, the month's packet is not the one the line names, a month with no packet does not read "has no packet yet.", shows a third column or asks for a packet, or a packet that was read is read again when its month is chosen again, or a packet its own page has read is asked for again by the list a person comes to from it, as it is where the list keeps a packet under a key of its own;
// no_claim=requests are stubbed, and the history is the router's in memory.
test("the list's month is the address's, and its field puts the month in the address", async () => {
  // January has a packet of its own; March is closed too, and has none.
  const periods = [
    period("2025-01", true),
    period("2025-02", true),
    period("2025-03", true),
    period("2025-04", false),
  ];
  let fetched = stubFetch(readRoutes(ITEMS, periods));
  const first = renderFrom("/work", `${PAGE}?period=2025-01`, staff("manager"));
  await listTable();
  expect(listFor().value).toBe("2025-01");
  expect(packetLine()).toBe("Latest packet: January 2025, version 1");
  expect(
    within(listSection())
      .getByRole("link", { name: "January 2025, version 1" })
      .getAttribute("href"),
  ).toBe(`${PAGE}/${FIRST}`);
  // Every link of the list carries the month shown.
  for (const link of within(await listTable()).getAllByRole("link")) {
    expect(link.getAttribute("href")).toContain("period=2025-01");
  }
  expect(listColumns()).toHaveLength(3);
  expect(fetched.seen().slice(2)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${FIRST}`,
  ]);

  // The field: March, which has no packet. The address holds the month,
  // as a new step of the history.
  await userEvent.selectOptions(listFor(), "March 2025");
  await vi.waitFor(() => expect(place()).toBe(`${PAGE}?period=2025-03`));
  expect(listFor().value).toBe("2025-03");
  expect(packetLine()).toBe("March 2025 has no packet yet.");
  expect(
    within(
      listSection().querySelector(".board-list-packet") as HTMLElement,
    ).queryByRole("link"),
  ).toBeNull();
  // Two columns, and no request for a packet.
  expect(listColumns()).toEqual(["A board commonly reviews", "In the product"]);
  expect(listRows()).toEqual(
    REVIEWED.map((reviews, at) => [reviews, IN_PRODUCT[at]]),
  );
  expect(fetched.seen()).toHaveLength(4);
  // The section's whole text, for a month with no packet.
  expect(listSection().textContent).toBe(
    [
      LIST_HEADING,
      WHAT_IT_IS,
      WHAT_IT_IS_NOT,
      "List for",
      "March 2025",
      "February 2025",
      "January 2025",
      "March 2025 has no packet yet.",
      "A board commonly reviews",
      "In the product",
      ...REVIEWED.flatMap((reviews, at) => [reviews, IN_PRODUCT[at]]),
    ].join(""),
  );
  expectNoNameWithMonth("with no packet");
  // The sentence is another text than the table's "No packet yet."
  expect(screen.queryByText("No packet yet.")).toBeNull();

  // February: its latest packet is read, once.
  await userEvent.selectOptions(listFor(), "February 2025");
  await vi.waitFor(() =>
    expect(packetLine()).toBe("Latest packet: February 2025, version 2"),
  );
  expect(place()).toBe(`${PAGE}?period=2025-02`);
  expect(fetched.seen().slice(4)).toEqual([`GET /api/board-packets/${THIRD}`]);
  // January again: the packet the page holds is not asked for again.
  await userEvent.selectOptions(listFor(), "January 2025");
  await vi.waitFor(() =>
    expect(packetLine()).toBe("Latest packet: January 2025, version 1"),
  );
  await userEvent.selectOptions(listFor(), "February 2025");
  await vi.waitFor(() =>
    expect(packetLine()).toBe("Latest packet: February 2025, version 2"),
  );
  expect(fetched.seen()).toHaveLength(5);

  // Each change was a step of the history: one step back is January, and
  // four more lead to the page before.
  await userEvent.click(screen.getByRole("button", { name: "Go back" }));
  await vi.waitFor(() => expect(place()).toBe(`${PAGE}?period=2025-01`));
  expect(listFor().value).toBe("2025-01");
  for (const before of [
    "?period=2025-02",
    "?period=2025-03",
    "?period=2025-01",
  ]) {
    await userEvent.click(screen.getByRole("button", { name: "Go back" }));
    await vi.waitFor(() => expect(place()).toBe(`${PAGE}${before}`));
  }
  await userEvent.click(screen.getByRole("button", { name: "Go back" }));
  await vi.waitFor(() => expect(place()).toBe("/work"));
  first.unmount();
  queryClient.clear();

  // An open month and a value that is no month show the latest closed
  // month, and leave the address as it is.
  for (const search of ["?period=2025-04", "?period=soon", ""]) {
    fetched = stubFetch(readRoutes(ITEMS, periods));
    const view = renderFrom("/work", `${PAGE}${search}`, staff("read_only"));
    await listTable();
    expect(listFor().value, search).toBe("2025-03");
    expect(packetLine(), search).toBe("March 2025 has no packet yet.");
    expect(place(), search).toBe(`${PAGE}${search}`);
    view.unmount();
    queryClient.clear();
  }

  // With `make` in the address the form is open, and a change of the
  // field keeps `make` and leaves the form as it was.
  fetched = stubFetch(readRoutes(ITEMS, periods));
  const withForm = renderFrom(
    "/work",
    `${PAGE}?make=2025-01`,
    staff("manager"),
  );
  const month = (await screen.findByLabelText("Month")) as HTMLSelectElement;
  expect(month.value).toBe("2025-01");
  await listTable();
  await userEvent.type(noteBox(), "A note that stays.");
  await userEvent.selectOptions(listFor(), "February 2025");
  await vi.waitFor(() =>
    expect(place()).toBe(`${PAGE}?make=2025-01&period=2025-02`),
  );
  expect(monthSelect().value).toBe("2025-01");
  expect(noteBox().value).toBe("A note that stays.");
  expect(level2()).toEqual(["Make a packet", LIST_HEADING]);
  expect(listFor().value).toBe("2025-02");
  // The form closes: `make` leaves the address, and `period` stays.
  await userEvent.click(cancelButton());
  await vi.waitFor(() => expect(place()).toBe(`${PAGE}?period=2025-02`));
  expect(listFor().value).toBe("2025-02");
  expect(fetched.seen().filter((call) => call.startsWith("POST"))).toEqual([]);
  withForm.unmount();
  queryClient.clear();

  // A packet its own page has read is held under the key the list reads
  // it by: a person who comes from that packet to the list of its month
  // sees what it holds, and the packet is not asked for again.
  fetched = stubFetch(readRoutes(ITEMS, periods));
  renderPage(staff("manager"), `${PAGE}/${THIRD}`);
  await screen.findByText(/^Version 2 of/);
  expect(fetched.seen()).toEqual([`GET /api/board-packets/${THIRD}`]);
  await userEvent.click(screen.getByRole("link", { name: "Board packets" }));
  await listTable();
  await userEvent.selectOptions(listFor(), "February 2025");
  await vi.waitFor(() =>
    expect(packetLine()).toBe("Latest packet: February 2025, version 2"),
  );
  expect(listColumns()).toHaveLength(3);
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  expect(fetched.seen().slice(1).sort()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
  ]);
});

// protects=B1-16 and packet rule 2: the list never says of a packet what was not read in it: of a packet whose content version it has no rule for it says so and shows no answer, and it says where a fund has no bank account behind its cash;
// fails_when=a packet of `content_version` 2 is read by the rule of version 1, so that the third column is drawn, the sentence for such a packet is missing or worded otherwise or still links to the packet as its latest, a fund with no bank account gets a link, no sentence or another fund's, or the reserve reconciliation reads "In the packet" for a packet that holds the operating account alone;
// no_claim=requests are stubbed; the packets are copies of the sample altered here.
test("the list says nothing of a packet of a form it does not know, and says where a fund has no bank account", async () => {
  // A packet of content version 2.
  stubFetch({
    ...readRoutes(),
    [`GET /api/board-packets/${THIRD}`]: () =>
      json(200, { ...packetOf(ITEMS[0] as PacketItem), content_version: 2 }),
  });
  const first = renderPage(staff("accountant"));
  await listTable();
  expect(packetLine()).toBe(
    "The latest packet of February 2025 is of a form this page does not know, so the list does not say what it holds.",
  );
  expect(listColumns()).toEqual(["A board commonly reviews", "In the product"]);
  expect(listRows()).toEqual(
    REVIEWED.map((reviews, at) => [reviews, IN_PRODUCT[at]]),
  );
  expect(listSection().textContent).not.toContain("In the packet");
  expect(listSection().textContent).not.toContain("In part");
  expectNoNameWithMonth("a form the page does not know");
  first.unmount();
  queryClient.clear();

  // No bank account behind the reserve fund's cash, and a packet that
  // holds the operating account alone.
  const one = packetOf(ITEMS[0] as PacketItem);
  stubFetch({
    ...readRoutes(),
    [BANK_ROUTE]: () => json(200, { items: BANK_ACCOUNTS.slice(0, 1) }),
    [`GET /api/board-packets/${THIRD}`]: () =>
      json(200, {
        ...one,
        content: {
          ...one.content,
          bank_accounts: one.content.bank_accounts.filter(
            (account) => account.fund.code === "operating",
          ),
        },
      }),
  });
  const second = renderPage(staff("accountant"));
  const table = await listTable();
  expect(listRows().slice(0, 2)).toEqual([
    [
      "Reconciliation of the operating account",
      "Bank reconciliation: Operating account",
      "In the packet",
    ],
    [
      "Reconciliation of the reserve account",
      "No bank account is opened for the reserve fund.",
      "Not in the packet",
    ],
  ]);
  expect(
    within(table)
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual([
    "Bank reconciliation: Operating account",
    "Income statement",
    "Income statement",
    "Check register",
    "General ledger",
    "Owners' balances by age",
  ]);
  second.unmount();
  queryClient.clear();

  // No bank account at all: both sentences.
  stubFetch({ ...readRoutes(), [BANK_ROUTE]: () => json(200, { items: [] }) });
  renderPage(staff("accountant"));
  await listTable();
  expect(
    listRows()
      .slice(0, 2)
      .map((row) => row[1]),
  ).toEqual([
    "No bank account is opened for the operating fund.",
    "No bank account is opened for the reserve fund.",
  ]);
});

// protects=B1-16: while one of the list's reads is on its way the section says so, and when one failed it says so with a button of its own that reads again; in both the rest of the page, the title, the link, the button "Make a packet", the form and the table of packets, is as it is;
// fails_when=while the bank accounts or the packet are on their way the section shows a table, an answer or nothing at all, a read that failed, or one answered 404, is shown as a list with no answer, the failure is no alert, is said twice or in other words, its button is named "Try again" or does not read again, or the failure or the wait takes the title, the link, the button "Make a packet", the form or the table of packets off the page;
// no_claim=requests are stubbed.
test("the list says when it loads and when a read failed, and the page above it stays", async () => {
  // The page above the list, as it is in every state of the list.
  const above = (state: string) => {
    expect(screen.getByRole("heading", { level: 1 }).textContent, state).toBe(
      "Board packets",
    );
    expect(document.querySelector(".page-links")?.textContent, state).toBe(
      "Drafted reports",
    );
    expect(rowTexts(), state).toHaveLength(3);
    expect(listSection().querySelector("h2")?.textContent, state).toBe(
      LIST_HEADING,
    );
    expect(listFor().value, state).toBe("2025-02");
  };

  // The bank accounts are on their way, and then the packet.
  let answerBank: ((response: Response) => void) | undefined;
  let answerPacket: ((response: Response) => void) | undefined;
  stubFetch({
    ...readRoutes(),
    [BANK_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerBank = resolve;
      }),
    [`GET /api/board-packets/${THIRD}`]: () =>
      new Promise<Response>((resolve) => {
        answerPacket = resolve;
      }),
  });
  const first = renderPage(staff("manager"));
  await vi.waitFor(() => expect(answerBank).toBeDefined());
  await vi.waitFor(() => expect(answerPacket).toBeDefined());
  const loading = (state: string) => {
    expect(
      within(listSection()).getByText("Loading the list…"),
      state,
    ).toBeTruthy();
    expect(
      screen.queryByRole("table", { name: LIST_HEADING }),
      state,
    ).toBeNull();
    expect(listSection().querySelector(".board-list-packet"), state).toBeNull();
    expect(screen.queryByRole("alert"), state).toBeNull();
    expect(openButton(), state).not.toBeNull();
    above(state);
    expectNoNameWithMonth(state);
  };
  loading("both on their way");
  answerBank?.(json(200, { items: BANK_ACCOUNTS }));
  await settled(["bank-accounts", ASSOCIATION_ID]);
  loading("the packet on its way");
  // The form opens above a list that is still loading.
  await openForm();
  expect(level2()).toEqual(["Make a packet", LIST_HEADING]);
  expect(within(listSection()).getByText("Loading the list…")).toBeTruthy();
  answerPacket?.(json(200, packetOf(ITEMS[0] as PacketItem)));
  await listTable();
  expect(within(listSection()).queryByText("Loading the list…")).toBeNull();
  expect(monthSelect().value).toBe("2025-02");
  first.unmount();
  queryClient.clear();

  // A read that failed: the bank accounts, the packet, and each of the
  // two answered 404.
  const failures: [string, Record<string, () => Response>][] = [
    ["the bank accounts failed", { [BANK_ROUTE]: () => json(500, {}) }],
    [
      "the packet failed",
      { [`GET /api/board-packets/${THIRD}`]: () => json(500, {}) },
    ],
    [
      "the bank accounts answered 404",
      { [BANK_ROUTE]: () => json(404, { detail: "not found" }) },
    ],
    [
      "the packet answered 404",
      {
        [`GET /api/board-packets/${THIRD}`]: () =>
          json(404, { detail: "not found" }),
      },
    ],
  ];
  for (const [state, failing] of failures) {
    let fails = true;
    const { seen } = stubFetch({
      ...Object.fromEntries(
        Object.entries(readRoutes()).map(([route, answer]) => [
          route,
          () => (fails && failing[route] ? failing[route]() : answer()),
        ]),
      ),
    });
    const view = renderPage(staff("manager"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent, state).toBe(
      "Could not load the list. Read the list again",
    );
    expect(screen.getAllByRole("alert"), state).toHaveLength(1);
    expect(listSection().contains(alert), state).toBe(true);
    expect(
      screen.queryByRole("table", { name: LIST_HEADING }),
      state,
    ).toBeNull();
    expect(listSection().querySelector(".board-list-packet"), state).toBeNull();
    // The button is the list's own, and not a second "Try again". Between
    // it and "Make a packet" stand the two buttons of each of the three
    // packets' rows.
    expect(
      screen.getAllByRole("button").map((button) => button.textContent),
      state,
    ).toEqual([
      "Make a packet",
      "Record given",
      "Record ratified",
      "Record given",
      "Record ratified",
      "Record given",
      "Record ratified",
      "Read the list again",
    ]);
    expect(
      screen.queryByRole("button", { name: "Try again" }),
      state,
    ).toBeNull();
    above(state);
    expectNoNameWithMonth(state);
    // The form opens and closes above a list that failed, as it does.
    await openForm();
    expect(level2(), state).toEqual(["Make a packet", LIST_HEADING]);
    expect(
      screen.queryByRole("button", { name: "Try again" }),
      state,
    ).toBeNull();
    expect(screen.getAllByLabelText("Month"), state).toEqual([monthSelect()]);
    await userEvent.click(cancelButton());

    // "Read the list again" reads again: the list is there.
    const asked = seen().length;
    fails = false;
    await userEvent.click(
      screen.getByRole("button", { name: "Read the list again" }),
    );
    await listTable();
    expect(screen.queryByRole("alert"), state).toBeNull();
    expect(packetLine(), state).toBe("Latest packet: February 2025, version 2");
    // What was read again is the list's, and not the page's own two.
    expect(seen().slice(asked).sort(), state).toEqual([
      `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
      `GET /api/board-packets/${THIRD}`,
    ]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=B1-16: the list is drawn where the association has a closed month, to every role, and nowhere else: not while the page loads, when the page's own read failed, for no such association, with no ledger and with no closed month;
// fails_when=the section is drawn, or one of its two reads is asked, while the page loads, with neither of its two reads back or with one of them back and the other on its way, after a read of the page failed, where the list of packets answers 404, for an association with no ledger or with no closed month; or a read-only person, a manager, an accountant or an admin is not shown it;
// no_claim=requests are stubbed: a request with no route fails the test, so that a read of the list where it is not drawn would be seen.
test("the list is drawn where a month is closed, to every role, and nowhere else", async () => {
  const noList = (state: string) => {
    expect(document.querySelector(".board-list"), state).toBeNull();
    expect(screen.queryByText(LIST_HEADING), state).toBeNull();
    expect(screen.queryByLabelText("List for"), state).toBeNull();
  };
  // The page's own two reads and no other: a read of the list would have
  // no route.
  const states: [
    string,
    () => Response | Promise<Response>,
    () => Response | Promise<Response>,
    string,
  ][] = [
    [
      "loading",
      () => new Promise<Response>(() => {}),
      () => new Promise<Response>(() => {}),
      "Loading packets…",
    ],
    [
      "loading, with the months known and the packets on their way",
      () => new Promise<Response>(() => {}),
      () => json(200, { items: PERIODS }),
      "Loading packets…",
    ],
    [
      "loading, with the packets known and the months on their way",
      () => json(200, list()),
      () => new Promise<Response>(() => {}),
      "Loading packets…",
    ],
    [
      "a failed read",
      () => json(500, { detail: "Server error" }),
      () => json(200, { items: PERIODS }),
      "Could not load the packets.",
    ],
    [
      "no such association",
      () => json(404, { detail: "not found" }),
      () => json(200, { items: PERIODS }),
      "No such association.",
    ],
    [
      "no ledger",
      () => json(200, list([])),
      () => json(404, { detail: "not found" }),
      "This association has no ledger yet.",
    ],
    [
      "no closed month",
      () => json(200, list([])),
      () => json(200, { items: [period("2025-01", false)] }),
      "No month is closed yet.",
    ],
  ];
  for (const [state, packets, months, words] of states) {
    const { seen } = stubFetch({
      [LIST_ROUTE]: packets,
      [PERIODS_ROUTE]: months,
    });
    const view = renderPage(staff("manager"));
    expect(
      await screen.findByText(words, { exact: false }),
      state,
    ).toBeTruthy();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    noList(state);
    expect(seen(), state).toHaveLength(2);
    view.unmount();
    queryClient.clear();
  }

  // Every role sees it, a read-only person among them.
  for (const role of ["admin", "manager", "accountant", "read_only"] as const) {
    stubFetch(readRoutes());
    const view = renderPage(staff(role));
    const table = await listTable();
    expect(table.querySelectorAll("tbody tr"), role).toHaveLength(8);
    expect(packetLine(), role).toBe("Latest packet: February 2025, version 2");
    expect(listFor().value, role).toBe("2025-02");
    view.unmount();
    queryClient.clear();
  }
});

// --- Names and records (docs/specs/n1-names-and-records.md) -----------------

// protects=N1-42, the packets' list: the column By shows a staff member by the label the answer sends, the name where the person has one, "A staff member" where the answer holds no label for a staff member, and an agent and the system by their kind, and no cell of the list holds an email address beside a name;
// fails_when=the column reads the maker's `email`, which the answer no longer holds, so that every staff member reads "A staff member"; a staff member with no label reads as nothing; a name is set as HTML; or the page writes an address beside the label;
// no_claim=requests are stubbed: that the server sends the label of the day the list is read is the server tests'.
test("the column By shows a maker by the label the answer sends", async () => {
  stubFetch(
    readRoutes([
      item(THIRD, "2025-02", 3, false, {
        type: "staff",
        id: "01960000-0000-7000-8000-000000000002",
        label: "Dana Whitcombe",
      }),
      item(SECOND, "2025-02", 2, false, {
        type: "staff",
        id: "01960000-0000-7000-8000-000000000004",
        label: null,
      }),
      item(FIRST, "2025-02", 1, true, {
        type: "staff",
        id: "01960000-0000-7000-8000-000000000005",
        label: "<b>Tomas</b> Villaseca",
      }),
      item(
        "01960000-0000-7000-8000-0000000000c4",
        "2025-01",
        2,
        false,
        BY_AGENT,
      ),
      item(
        "01960000-0000-7000-8000-0000000000c5",
        "2025-01",
        1,
        false,
        BY_SYSTEM,
      ),
    ]),
  );
  renderPage(staff("manager"));
  const table = await screen.findByRole("table", { name: "Board packets" });
  await screen.findByRole("table", { name: LIST_HEADING });
  expect(rowTexts().map((row) => row[3])).toEqual([
    "Dana Whitcombe",
    "A staff member",
    "<b>Tomas</b> Villaseca",
    "An agent",
    "The system",
  ]);
  // A name is text, and no address stands in the table.
  expect(table.querySelector("b")).toBeNull();
  expect(table.textContent).not.toContain("@");
});

// --- Who checked and what was sent (docs/specs/r1-who-checked-and-what-was-sent.md) ---

type Delivery = components["schemas"]["PacketDeliveryOut"];
type Ratification = components["schemas"]["PacketRatificationOut"];

const GIVEN_ROUTE = "POST /api/commands/record_packet_given";
const RATIFIED_ROUTE = "POST /api/commands/record_packet_ratified";
const HEADER_ROUTE = `GET /api/work/associations/${ASSOCIATION_ID}`;
const DELIVERY_A = "01960000-0000-7000-8000-0000000000d1";
const DELIVERY_B = "01960000-0000-7000-8000-0000000000d2";
const DELIVERY_C = "01960000-0000-7000-8000-0000000000d3";
const RATIFICATION_A = "01960000-0000-7000-8000-0000000000d4";
const RATIFICATION_B = "01960000-0000-7000-8000-0000000000d5";

// The sentence that says what a record is, word for word.
const A_PERSONS_WORD =
  "What stands under Given to the board and under Ratified is what the person named recorded here. The product sent nothing to the board.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const BEFORE_MADE = "That day is before the packet was made.";
const NOT_KNOWN_READ = "The result is not known. The list has been read again.";

const FOUR_ROLES = ["admin", "manager", "accountant", "read_only"] as const;

// Who recorded: a person with a name, and one with none, whose label is
// the address the answer sends.
const DANA: Maker = {
  type: "staff",
  id: "01960000-0000-7000-8000-000000000002",
  label: "Dana Whitcombe",
};
const NO_NAME: Maker = {
  type: "staff",
  id: "01960000-0000-7000-8000-000000000006",
  label: "accountant@alder.example.com",
};

function delivery(
  id: string,
  givenOn: string,
  method: Delivery["method"],
  givenTo: string,
  recordedAt: string,
  recordedBy: Maker = DANA,
): Delivery {
  return {
    id,
    given_on: givenOn,
    method,
    given_to: givenTo,
    recorded_by: recordedBy,
    recorded_at: recordedAt,
  };
}

function ratification(
  id: string,
  ratifiedOn: string,
  recordedAt: string,
  recordedBy: Maker = DANA,
): Ratification {
  return {
    id,
    ratified_on: ratifiedOn,
    recorded_by: recordedBy,
    recorded_at: recordedAt,
  };
}

// February's latest packet, version 2, was given twice and its review
// ratified twice. In each list the row recorded last is first, as the
// server lists them: it stands, whatever the days are. The record that
// stands was recorded late in a UTC day and the earlier one at the start
// of one, each on another day than the day it names, and the earlier
// delivery's text holds markup. Version 1 has neither record, and
// January's packet was given and not ratified: its one delivery, which
// stands, holds markup too.
const WITH_RECORDS: PacketItem[] = [
  {
    ...(ITEMS[0] as PacketItem),
    deliveries: [
      delivery(
        DELIVERY_B,
        "2025-03-12",
        "meeting",
        "The five directors",
        "2025-03-14T23:59:59.999999Z",
      ),
      delivery(
        DELIVERY_A,
        "2025-03-20",
        "email",
        "<b>The board</b>",
        "2025-03-13T00:00:00.000000Z",
        NO_NAME,
      ),
    ],
    ratifications: [
      ratification(RATIFICATION_B, "2025-04-02", "2025-04-03T23:59:59.999999Z"),
      ratification(
        RATIFICATION_A,
        "2025-04-09",
        "2025-04-02T00:00:00.000000Z",
        NO_NAME,
      ),
    ],
  },
  ITEMS[1] as PacketItem,
  {
    ...(ITEMS[2] as PacketItem),
    deliveries: [
      delivery(
        DELIVERY_C,
        "2025-02-04",
        "paper",
        "Board <i>members</i>",
        "2025-02-05T12:00:00.000000Z",
      ),
    ],
  },
];

// What the cells of version 2 hold, part by part.
const GIVEN_STANDS = [
  ["signoff-day", "Mar 12, 2025"],
  ["signoff-how", "At a meeting, to The five directors"],
  ["signoff-by", "Recorded by Dana Whitcombe on Mar 14, 2025"],
];
const GIVEN_EARLIER = [
  "Earlier record: Mar 20, 2025 · By email, to <b>The board</b> · Recorded by accountant@alder.example.com on Mar 13, 2025",
];
const RATIFIED_STANDS = [
  ["signoff-day", "Apr 2, 2025"],
  ["signoff-by", "Recorded by Dana Whitcombe on Apr 3, 2025"],
];
const RATIFIED_EARLIER = [
  "Earlier record: Apr 9, 2025 · Recorded by accountant@alder.example.com on Apr 2, 2025",
];

/** A command of a record that was carried out. */
function recordedAs(resultKey: string, id: string): Response {
  return json(200, {
    outcome: "executed",
    result: { [resultKey]: id },
    audit_id: AUDIT_ID,
  });
}

/** The table of the packets. */
function packetsTable(): HTMLElement {
  return screen.getByRole("table", { name: "Board packets" });
}

/** The card the table of the packets stands in. */
function card(): HTMLElement {
  return packetsTable().parentElement as HTMLElement;
}

/** An element as its tag and its class. */
function tagAndClass(element: Element): string {
  return element.className === ""
    ? element.tagName
    : `${element.tagName}.${element.className}`;
}

/** The cells of one row of the table's body, counted from 0. */
function cellsOf(row: number): HTMLTableCellElement[] {
  const rows = packetsTable().querySelectorAll("tbody tr");
  return Array.from((rows[row] as HTMLElement).querySelectorAll("td"));
}

/** What a cell of a record holds, part by part: the plain words of no
 * record, the lines of the record that stands with the class of each, the
 * lines of the earlier records, and the cell's buttons with their names. */
function recordIn(cell: HTMLElement | undefined) {
  const held = cell as HTMLElement;
  return {
    none: Array.from(
      held.querySelectorAll(":scope > p.signoff-none"),
      (line) => line.textContent,
    ),
    stands: Array.from(
      held.querySelectorAll(":scope > div.signoff-record > p"),
      (line) => [line.className, line.textContent],
    ),
    earlier: Array.from(
      held.querySelectorAll(":scope > p.signoff-earlier"),
      (line) => line.textContent,
    ),
    buttons: Array.from(held.querySelectorAll("button"), (button) => [
      button.textContent,
      button.getAttribute("aria-label"),
    ]),
  };
}

/** The buttons the rows of the table offer, in order. */
function rowButtons(): HTMLButtonElement[] {
  return within(packetsTable()).queryAllByRole("button") as HTMLButtonElement[];
}

/** A row's button, by the name that says which packet it is for. */
function rowButton(name: string): HTMLButtonElement {
  return within(packetsTable()).getByRole("button", {
    name,
  }) as HTMLButtonElement;
}

/** The form of a record, or null while none is open. */
function recordForm(): HTMLFormElement | null {
  return document.querySelector("form.signoff-form");
}

/** The two buttons of the form of a record. */
function recordButton(): HTMLButtonElement {
  return within(recordForm() as HTMLFormElement).getByRole("button", {
    name: "Record",
  }) as HTMLButtonElement;
}

function recordCancel(): HTMLButtonElement {
  return within(recordForm() as HTMLFormElement).getByRole("button", {
    name: "Cancel",
  }) as HTMLButtonElement;
}

function givenOn(): HTMLInputElement {
  return screen.getByLabelText("Given on") as HTMLInputElement;
}

function how(): HTMLSelectElement {
  return screen.getByLabelText("How") as HTMLSelectElement;
}

function givenTo(): HTMLInputElement {
  return screen.getByLabelText("Given to") as HTMLInputElement;
}

function meetingDay(): HTMLInputElement {
  return screen.getByLabelText("Day of the meeting") as HTMLInputElement;
}

/** The line that follows a record that was made, or null. */
function recordedLine(): HTMLElement | null {
  return card().querySelector("p.signoff-message");
}

/** Every name the page gives an element outside the list's section,
 * gathered as `namesIn` gathers them. */
function namesOutsideTheList(): string[] {
  const page = screen.getByRole("heading", { level: 1 })
    .parentElement as HTMLElement;
  return Array.from(page.children)
    .filter((child) => !child.classList.contains("board-list"))
    .flatMap((child) => namesIn(child as HTMLElement));
}

/** The words of every button and of every heading of the page. */
function buttonsAndHeadings(): string[] {
  return [
    ...screen.getAllByRole("button"),
    ...screen.getAllByRole("heading"),
  ].map((element) => element.textContent ?? "");
}

// What a test types into the form of a record, and reads back from it.
const TYPED = {
  given: ["2025-03-12", "paper", "The five directors"],
  ratified: ["2025-04-02"],
} as const;

/** Opens the form of a record of February's latest packet and fills it. */
async function fillRecord(kind: "given" | "ratified"): Promise<void> {
  if (kind === "ratified") {
    await userEvent.click(
      rowButton("Record ratified, February 2025, version 2"),
    );
    fireEvent.change(meetingDay(), { target: { value: TYPED.ratified[0] } });
    return;
  }
  await userEvent.click(rowButton("Record given, February 2025, version 2"));
  fireEvent.change(givenOn(), { target: { value: TYPED.given[0] } });
  await userEvent.selectOptions(how(), "On paper");
  fireEvent.change(givenTo(), { target: { value: TYPED.given[2] } });
}

/** What the open form of a record holds in its fields. */
function typedInRecord(kind: "given" | "ratified"): string[] {
  return kind === "ratified"
    ? [meetingDay().value]
    : [givenOn().value, how().value, givenTo().value];
}

// protects=R1-26: the Board packets page says what was given and ratified of each packet, in the page's order: seven columns for every role, the record that stands in lines of its own, each earlier one in a quiet line, plain words where there is none, and a text a person typed shown as text;
// fails_when=for one of the four roles a column is missing, misnamed or in another place; a packet with no record does not read "Not given" and "Not ratified"; the record shown is not the list's first; a line of the record is missing, out of order, or words the day, the way, to whom or who recorded otherwise; an earlier record is left out, does not begin "Earlier record:", or stands above the record that stands; a `given_to` that holds markup is set as HTML; a cell of either column holds a pill; a closed month with no packet has more than two cells or its second does not span six; a row holds another link than its packet's; a read-only person is offered a button; or the page's parts stand in another order than its title, its line of links, the lines of the drafts that wait, the button, the table's card and the list, last;
// no_claim=requests are stubbed; which row stands is the server's order, held by the server's test. How the cells look, and that they widen nothing, is the browser file's and a photograph's.
test("the table says what was given and ratified of each packet, for every role, in the page's order", async () => {
  // March is closed too, and has no packet; January's drafted report waits.
  const periods = [
    period("2025-01", true),
    period("2025-02", true),
    period("2025-03", true),
    period("2025-04", false),
  ];
  for (const role of FOUR_ROLES) {
    stubFetch({
      ...readRoutes(WITH_RECORDS, periods),
      [LIST_ROUTE]: () =>
        json(200, {
          ...list(WITH_RECORDS),
          drafts_to_decide: [waitingMonth("2025-01")],
        }),
    });
    const view = renderPage(staff(role));
    const table = await screen.findByRole("table", { name: "Board packets" });
    await listTable();
    const mayRecord = role !== "read_only";
    const given = (words: string) =>
      mayRecord ? [["Record given", `Record given, ${words}`]] : [];
    const ratified = (words: string) =>
      mayRecord ? [["Record ratified", `Record ratified, ${words}`]] : [];

    // The seven columns, each a column's header.
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
      role,
    ).toEqual([
      "Month",
      "Version",
      "Made",
      "By",
      "Note",
      "Given to the board",
      "Ratified",
    ]);

    // March, closed and with no packet: two cells, the second across six.
    expect(
      cellsOf(0).map((cell) => [cell.textContent, cell.colSpan]),
      role,
    ).toEqual([
      ["March 2025", 1],
      ["No packet yet", 6],
    ]);

    // February, version 2: the record that stands, in lines of its own,
    // and under it the earlier one in one line.
    expect(cellsOf(1), role).toHaveLength(7);
    expect(recordIn(cellsOf(1)[5]), role).toEqual({
      none: [],
      stands: GIVEN_STANDS,
      earlier: GIVEN_EARLIER,
      buttons: given("February 2025, version 2"),
    });
    expect(recordIn(cellsOf(1)[6]), role).toEqual({
      none: [],
      stands: RATIFIED_STANDS,
      earlier: RATIFIED_EARLIER,
      buttons: ratified("February 2025, version 2"),
    });
    // In a cell the record stands first, then the earlier ones, then the
    // button: the cell's whole text, in order.
    expect(cellsOf(1)[5]?.textContent, role).toBe(
      [
        ...GIVEN_STANDS.map(([, words]) => words),
        ...GIVEN_EARLIER,
        ...given("February 2025, version 2").map(([words]) => words),
      ].join(""),
    );
    expect(cellsOf(1)[6]?.textContent, role).toBe(
      [
        ...RATIFIED_STANDS.map(([, words]) => words),
        ...RATIFIED_EARLIER,
        ...ratified("February 2025, version 2").map(([words]) => words),
      ].join(""),
    );

    // February, version 1: nothing is recorded.
    expect(recordIn(cellsOf(2)[5]), role).toEqual({
      none: ["Not given"],
      stands: [],
      earlier: [],
      buttons: given("February 2025, version 1"),
    });
    expect(recordIn(cellsOf(2)[6]), role).toEqual({
      none: ["Not ratified"],
      stands: [],
      earlier: [],
      buttons: ratified("February 2025, version 1"),
    });

    // January: given on paper, and not ratified.
    expect(recordIn(cellsOf(3)[5]), role).toEqual({
      none: [],
      stands: [
        ["signoff-day", "Feb 4, 2025"],
        ["signoff-how", "On paper, to Board <i>members</i>"],
        ["signoff-by", "Recorded by Dana Whitcombe on Feb 5, 2025"],
      ],
      earlier: [],
      buttons: given("January 2025, version 1"),
    });
    expect(recordIn(cellsOf(3)[6]).none, role).toEqual(["Not ratified"]);

    // A text a person typed is text, in the record that stands and in an
    // earlier one: the markup is read, and is no element.
    expect(table.querySelector("b"), role).toBeNull();
    expect(table.querySelector("i"), role).toBeNull();
    // No state of either column is a pill.
    expect(table.querySelector(".pill"), role).toBeNull();
    for (const row of [1, 2, 3]) {
      for (const cell of cellsOf(row).slice(5)) {
        expect(cell.className, role).toBe("signoff-cell");
      }
    }
    // A row's one link is its packet.
    expect(
      within(table)
        .getAllByRole("link")
        .map((link) => [link.textContent, link.getAttribute("href")]),
      role,
    ).toEqual([
      ["February 2025", `${PAGE}/${THIRD}`],
      ["February 2025", `${PAGE}/${SECOND}`],
      ["January 2025", `${PAGE}/${FIRST}`],
    ]);

    // The page, from the top: its title, its line of links, the line of
    // the draft that waits, the button for a person who may make a
    // packet, the table's card, and the list, which is the last.
    const page = screen.getByRole("heading", { level: 1 })
      .parentElement as HTMLElement;
    expect(Array.from(page.children).map(tagAndClass), role).toEqual([
      "H1",
      "P.page-links",
      "P.waiting-note",
      ...(mayRecord ? ["P.packet-open"] : []),
      "DIV.table-card",
      "SECTION.board-list",
    ]);
    expect(page.lastElementChild, role).toBe(listSection());
    // In the card: the table, and under it the line on what a record is.
    expect(Array.from(card().children).map(tagAndClass), role).toEqual([
      "TABLE.packets",
      "P.signoff-note",
    ]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=R1-26 and monthly list rule 6: nothing this piece adds to the Board packets page is named with the word "month", in any case, so that the label "Month" still finds the packet form's field alone;
// fails_when=one of the two new headers holds the word; a button's words or a heading of the page holds it, with the forms shut or with one of the three open; a name the page gives an element outside the list's section, a `label`'s text, an `aria-label` or the text an `aria-labelledby` points at, holds it with the forms shut or with a form of a record open, a row's button named "this month's packet" among them; or with the packet's form open more or fewer than one name holds it, that form's field;
// no_claim=requests are stubbed. The browser file holds the label "Month" to what it finds in a browser.
test("nothing the records add is named with the word the packet form's field is found by", async () => {
  stubFetch(readRoutes(WITH_RECORDS));
  renderPage(staff("manager"));
  await listTable();
  const withMonth = (names: string[]) =>
    names.filter((name) => /month/i.test(name));

  // The seven headers: the first holds the word, as it did, and neither
  // new one does.
  expect(
    within(packetsTable())
      .getAllByRole("columnheader")
      .map((header) => [
        header.textContent,
        /month/i.test(header.textContent ?? ""),
      ]),
  ).toEqual([
    ["Month", true],
    ["Version", false],
    ["Made", false],
    ["By", false],
    ["Note", false],
    ["Given to the board", false],
    ["Ratified", false],
  ]);

  // With the forms shut: no button, no heading and no name holds it. The
  // names are the table's and the rows' six.
  expect(withMonth(buttonsAndHeadings())).toEqual([]);
  expect(withMonth(namesOutsideTheList())).toEqual([]);
  expect(namesOutsideTheList()).toEqual([
    "Board packets",
    "Record given, February 2025, version 2",
    "Record ratified, February 2025, version 2",
    "Record given, February 2025, version 1",
    "Record ratified, February 2025, version 1",
    "Record given, January 2025, version 1",
    "Record ratified, January 2025, version 1",
  ]);
  expect(screen.queryByLabelText("Month")).toBeNull();

  // With the form "Given to the board" open.
  await userEvent.click(rowButton("Record given, February 2025, version 2"));
  expect(recordForm()).not.toBeNull();
  expect(withMonth(buttonsAndHeadings())).toEqual([]);
  expect(namesOutsideTheList().slice(7)).toEqual([
    "Given on",
    "HowBy emailAt a meetingThrough the portalOn paper",
    "Given to",
  ]);
  expect(withMonth(namesOutsideTheList())).toEqual([]);
  expect(screen.queryByLabelText("Month")).toBeNull();
  expect(recordForm()?.textContent).not.toMatch(/month/i);
  await userEvent.click(recordCancel());

  // With the form "Ratified by the board" open.
  await userEvent.click(rowButton("Record ratified, February 2025, version 2"));
  expect(recordForm()).not.toBeNull();
  expect(withMonth(buttonsAndHeadings())).toEqual([]);
  expect(namesOutsideTheList().slice(7)).toEqual(["Day of the meeting"]);
  expect(withMonth(namesOutsideTheList())).toEqual([]);
  expect(screen.queryByLabelText("Month")).toBeNull();
  expect(recordForm()?.textContent).not.toMatch(/month/i);
  await userEvent.click(recordCancel());

  // With the packet's form open: no button and no heading holds it, and
  // one name does, that form's field.
  await openForm();
  expect(withMonth(buttonsAndHeadings())).toEqual([]);
  expect(withMonth(namesOutsideTheList())).toEqual([
    "MonthFebruary 2025January 2025",
  ]);
  expect(screen.getAllByLabelText("Month")).toEqual([monthSelect()]);
  // The line on what a record is holds no such word either.
  expect(card().querySelector("p.signoff-note")?.textContent).not.toMatch(
    /month/i,
  );
});

// protects=R1-39: the Board packets page says that a record is a person's word: one sentence, in the table's card and under the table, for each of the four roles, with records and with none, above an open form; and each entry that is shown, the one that stands and each earlier one, says who recorded it and on which UTC day, whatever the reader's zone;
// fails_when=the sentence is missing for a role, with records or with none, differs by a word, does not say that the product sent nothing to the board, stands outside the table's card, above the table or under an open form, is drawn twice, has a pill's class or the role of an alert, or holds the word "month"; or an entry does not read "Recorded by", the label and "on" the UTC day of its `recorded_at`: it shows the day the person gave, the day of the reader's zone for a time late or early in the UTC day, or leaves the entry's own day out;
// no_claim=requests are stubbed; that `recorded_at` is the time the row was stored is the server's test. Nothing proves a record: the page says whose word it is.
test("the page says that a record is a person's word, and each entry says who recorded it and on which day", async () => {
  // A reader west of UTC, for whom the start of a UTC day is the day
  // before, and one east of it, for whom its end is the day after.
  for (const zone of ["America/Los_Angeles", "Asia/Kolkata"]) {
    zoneForThisTest(zone);
    for (const role of FOUR_ROLES) {
      for (const items of [WITH_RECORDS, ITEMS]) {
        const state = `${zone}, ${role}, ${items === ITEMS ? "no record" : "records"}`;
        stubFetch(readRoutes(items));
        const view = renderPage(staff(role));
        await screen.findByRole("table", { name: "Board packets" });
        // One line, a `p`, in the table's card and under the table.
        const notes = document.querySelectorAll(".signoff-note");
        expect(notes, state).toHaveLength(1);
        const note = notes[0] as HTMLElement;
        expect(note.tagName, state).toBe("P");
        expect(note.textContent, state).toBe(A_PERSONS_WORD);
        expect(note.textContent, state).toContain(
          "The product sent nothing to the board.",
        );
        expect(note.parentElement, state).toBe(card());
        expect(note.previousElementSibling, state).toBe(packetsTable());
        // Plain words: no pill's class, no alert, and no word the packet
        // form's field is found by.
        expect(note.className, state).toBe("signoff-note");
        expect(note.getAttribute("role"), state).toBeNull();
        expect(screen.queryByRole("alert"), state).toBeNull();
        expect(note.textContent, state).not.toMatch(/month/i);
        if (items === WITH_RECORDS) {
          // Every entry that is shown: who recorded it, and the UTC day of
          // the time its own row was stored, which is not the day it
          // names.
          const lines = Array.from(
            packetsTable().querySelectorAll(".signoff-by, .signoff-earlier"),
            (line) => line.textContent ?? "",
          );
          expect(
            lines.map((line) => line.slice(line.indexOf("Recorded by"))),
            state,
          ).toEqual([
            // Recorded 2025-03-14 at 23:59:59 UTC, given on Mar 12.
            "Recorded by Dana Whitcombe on Mar 14, 2025",
            // Recorded 2025-03-13 at 00:00:00 UTC, given on Mar 20.
            "Recorded by accountant@alder.example.com on Mar 13, 2025",
            // Recorded 2025-04-03 at 23:59:59 UTC, ratified on Apr 2.
            "Recorded by Dana Whitcombe on Apr 3, 2025",
            // Recorded 2025-04-02 at 00:00:00 UTC, ratified on Apr 9.
            "Recorded by accountant@alder.example.com on Apr 2, 2025",
            // Recorded 2025-02-05, given on Feb 4.
            "Recorded by Dana Whitcombe on Feb 5, 2025",
          ]);
        }
        view.unmount();
        queryClient.clear();
      }
    }
  }

  // Above an open form: the form stands under the line.
  stubFetch(readRoutes(WITH_RECORDS));
  renderPage(staff("admin"));
  await listTable();
  await userEvent.click(rowButton("Record given, January 2025, version 1"));
  const note = card().querySelector("p.signoff-note") as HTMLElement;
  expect(note.textContent).toBe(A_PERSONS_WORD);
  expect(note.previousElementSibling).toBe(packetsTable());
  expect(note.nextElementSibling).toBe(recordForm());
  expect(document.querySelectorAll(".signoff-note")).toHaveLength(1);
});

// protects=R1-27 and look rule 14: a row's two buttons open the form of a record in the table's card, one form of the page at a time: no form is open at first, each button is named for its packet, each form stands under the table and its line with a heading of level 2 and the keyboard's place in its first field, and when it closes the keyboard's place is on the row's button;
// fails_when=a form is open when the page opens; one of the three roles is not offered a row's two buttons, or a read-only person is; two buttons of the table have one name, or a button's words are not the two it shows; a form opens above the table, above the line or outside the card, has no heading of level 2, another heading than its own, or does not name its packet; the keyboard's place is not in the first field once a form is open or not on the row's button once it is closed; a day does not start empty; while a form of a record is open "Make a packet" is not drawn, has moved or can be pressed, a row's button can be pressed, or the table's card has moved; "Cancel" sends something or keeps what was typed; or a row's button is drawn while the packet's form is open;
// no_claim=requests are stubbed. The Escape key closes nothing. That the form's own box stands inside a small window is the browser file's.
test("a row's two buttons open the form of a record in the table's card, one form at a time", async () => {
  // No form at first, and the rows' buttons by role.
  for (const role of FOUR_ROLES) {
    stubFetch(readRoutes());
    const view = renderPage(staff(role));
    await screen.findByRole("table", { name: "Board packets" });
    await listTable();
    expect(document.querySelector("form"), role).toBeNull();
    const offered = rowButtons().map((button) => [
      button.textContent,
      button.getAttribute("aria-label"),
      button.getAttribute("type"),
      button.disabled,
    ]);
    if (role === "read_only") {
      expect(offered, role).toEqual([]);
    } else {
      expect(offered, role).toEqual(
        [
          ["Record given", "Record given, February 2025, version 2"],
          ["Record ratified", "Record ratified, February 2025, version 2"],
          ["Record given", "Record given, February 2025, version 1"],
          ["Record ratified", "Record ratified, February 2025, version 1"],
          ["Record given", "Record given, January 2025, version 1"],
          ["Record ratified", "Record ratified, January 2025, version 1"],
        ].map((button) => [...button, "button", false]),
      );
      // No two buttons of the table have one name.
      expect(
        new Set(rowButtons().map((button) => button.getAttribute("aria-label")))
          .size,
        role,
      ).toBe(6);
      // A row's button has no pill's class.
      for (const button of rowButtons()) {
        expect(button.className, role).toBe("primary");
      }
    }
    view.unmount();
    queryClient.clear();
  }

  const { calls } = stubFetch(readRoutes());
  renderPage(staff("accountant"));
  await listTable();
  const open = openButton() as HTMLButtonElement;
  const theCard = card();
  const aboveTheCard = theCard.previousElementSibling as HTMLElement;
  expect(aboveTheCard.className).toBe("packet-open");

  // "Record given" of February's version 1: the form "Given to the
  // board", in the table's card, under the table and its line.
  const given = "Record given, February 2025, version 1";
  await userEvent.click(rowButton(given));
  const form = recordForm() as HTMLFormElement;
  expect(Array.from(card().children).map(tagAndClass)).toEqual([
    "TABLE.packets",
    "P.signoff-note",
    "FORM.signoff-form",
  ]);
  // The list of what boards commonly review is still the page's last.
  expect(
    screen.getByRole("heading", { level: 1 }).parentElement?.lastElementChild,
  ).toBe(listSection());
  // Its heading, of level 2 and its one heading, and under it the packet.
  // The heading is found by its role and its level: the column's header
  // has its words.
  expect(
    within(form)
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([["H2", "Given to the board"]]);
  expect(
    screen.getByRole("heading", { level: 2, name: "Given to the board" }),
  ).toBe(form.querySelector("h2"));
  expect(
    within(packetsTable()).getByRole("columnheader", {
      name: "Given to the board",
    }).tagName,
  ).toBe("TH");
  expect(form.querySelector("h2")?.nextElementSibling?.tagName).toBe("P");
  expect(form.querySelector("h2")?.nextElementSibling?.textContent).toBe(
    "February 2025, version 1",
  );
  expect(level2()).toEqual(["Given to the board", LIST_HEADING]);
  // The keyboard's place is in the first field, and the fields are the
  // three: a day that starts empty, the four ways, and to whom.
  expect(document.activeElement).toBe(givenOn());
  expect(
    Array.from(form.querySelectorAll("label"), (label) =>
      Array.from(label.childNodes, (node) =>
        node.nodeType === Node.TEXT_NODE ? node.textContent : "",
      ).join(""),
    ),
  ).toEqual(["Given on", "How", "Given to"]);
  expect([givenOn().type, givenOn().required, givenOn().value]).toEqual([
    "date",
    true,
    "",
  ]);
  expect(
    Array.from(how().options, (option) => [option.value, option.textContent]),
  ).toEqual([
    ["email", "By email"],
    ["meeting", "At a meeting"],
    ["portal", "Through the portal"],
    ["paper", "On paper"],
  ]);
  expect(how().value).toBe("email");
  expect([
    givenTo().type,
    givenTo().required,
    givenTo().maxLength,
    givenTo().value,
  ]).toEqual(["text", true, 200, ""]);
  expect(
    Array.from(form.querySelectorAll("button"), (button) => [
      button.textContent,
      button.getAttribute("type"),
      button.disabled,
    ]),
  ).toEqual([
    ["Record", "submit", false],
    ["Cancel", "button", false],
  ]);
  expect(screen.queryByRole("alert")).toBeNull();

  // While it is open: "Make a packet" is where it was and cannot be
  // pressed, no row's button can, and the table's card has not moved.
  expect(openButton()).toBe(open);
  expect(open.disabled).toBe(true);
  expect(aboveTheCard.contains(open)).toBe(true);
  expect(card()).toBe(theCard);
  expect(theCard.previousElementSibling).toBe(aboveTheCard);
  expect(rowButtons().map((button) => button.disabled)).toEqual(
    Array(6).fill(true),
  );
  await userEvent.click(open);
  await userEvent.click(rowButton("Record ratified, January 2025, version 1"));
  expect(document.querySelectorAll("form")).toHaveLength(1);
  expect(recordForm()).toBe(form);

  // "Cancel": nothing is sent, the form is gone, and the keyboard's place
  // is on the row's button that opened it.
  fireEvent.change(givenOn(), { target: { value: "2025-03-12" } });
  fireEvent.change(givenTo(), { target: { value: "Dropped." } });
  await userEvent.click(recordCancel());
  expect(recordForm()).toBeNull();
  expect(document.querySelector("form")).toBeNull();
  expect(await sent(calls)).toEqual([]);
  expect(document.activeElement).toBe(rowButton(given));
  expect(open.disabled).toBe(false);
  expect(rowButtons().map((button) => button.disabled)).toEqual(
    Array(6).fill(false),
  );
  expect(level2()).toEqual([LIST_HEADING]);
  // Opened again it is empty.
  await userEvent.click(rowButton(given));
  expect([givenOn().value, how().value, givenTo().value]).toEqual([
    "",
    "email",
    "",
  ]);
  await userEvent.click(recordCancel());

  // "Record ratified" of January: the form "Ratified by the board", with
  // its one field, a day that starts empty.
  const ratified = "Record ratified, January 2025, version 1";
  await userEvent.click(rowButton(ratified));
  const second = recordForm() as HTMLFormElement;
  expect(Array.from(card().children).map(tagAndClass)).toEqual([
    "TABLE.packets",
    "P.signoff-note",
    "FORM.signoff-form",
  ]);
  expect(
    within(second)
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([["H2", "Ratified by the board"]]);
  expect(second.querySelector("h2")?.nextElementSibling?.textContent).toBe(
    "January 2025, version 1",
  );
  expect(level2()).toEqual(["Ratified by the board", LIST_HEADING]);
  expect(document.activeElement).toBe(meetingDay());
  expect(
    Array.from(second.querySelectorAll("input, select, textarea"), (field) =>
      field.getAttribute("type"),
    ),
  ).toEqual(["date"]);
  expect([meetingDay().required, meetingDay().value]).toEqual([true, ""]);
  expect(
    Array.from(second.querySelectorAll("button"), (button) => [
      button.textContent,
      button.getAttribute("type"),
    ]),
  ).toEqual([
    ["Record", "submit"],
    ["Cancel", "button"],
  ]);
  expect(open.disabled).toBe(true);
  await userEvent.click(recordCancel());
  expect(recordForm()).toBeNull();
  expect(document.activeElement).toBe(rowButton(ratified));
  expect(await sent(calls)).toEqual([]);

  // While the form that makes a packet is open no row's button is drawn,
  // and the line on what a record is stays.
  await openForm();
  expect(rowButtons()).toEqual([]);
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual(["Make packet", "Cancel"]);
  expect(Array.from(card().children).map(tagAndClass)).toEqual([
    "TABLE.packets",
    "P.signoff-note",
  ]);
  expect(rowTexts()[0]?.slice(5)).toEqual(["Not given", "Not ratified"]);
  await userEvent.click(cancelButton());
  expect(rowButtons()).toHaveLength(6);
});

// protects=R1-27: recording that a packet was given sends the one command with the packet, the day, the way and to whom, and nothing else, under a key of the user, the command and the packet, so that a second press of an unchanged form records nothing twice; when it is carried out the form closes, the list's reading alone is asked again and the page says so;
// fails_when=a required field left empty sends something; the payload holds another name, the reader's day, an untrimmed text or a NUL character; both buttons are not disabled while the call is on its way, or a second press then sends a second call; a second press of an unchanged form goes out under another key, or a changed form under the same one; once the command is carried out the form stays, the page asks anything but the list's reading again, a packet among it, the line "Recorded." is not shown in the card, the cell does not show the record, or the keyboard's place is not on the row's button;
// no_claim=requests are stubbed. The key's memory lives as long as the document, so not across a reload. That the server stores the row and refuses a day before the packet was made is the server's test.
test("recording that a packet was given sends the one command under one key and reads the list alone again", async () => {
  let current = ITEMS;
  let answer: ((response: Response) => void) | undefined;
  let asked = 0;
  const { calls, seen } = stubFetch({
    ...readRoutes(),
    [LIST_ROUTE]: () => json(200, list(current)),
    [GIVEN_ROUTE]: () => {
      asked += 1;
      if (asked === 1) {
        // The first call is held, and then refused.
        return new Promise<Response>((resolve) => {
          answer = resolve;
        });
      }
      if (asked === 2) {
        return refused(422, "validation_error");
      }
      // The third is carried out: the list then holds the record.
      current = [
        {
          ...(ITEMS[0] as PacketItem),
          deliveries: [
            delivery(
              DELIVERY_A,
              "2025-03-12",
              "meeting",
              "The six directors",
              "2025-03-14T23:59:59.999999Z",
              BY_MANAGER,
            ),
          ],
        },
        ...ITEMS.slice(1),
      ];
      return recordedAs("delivery_id", DELIVERY_A);
    },
  });
  renderPage(staff("manager"));
  await listTable();
  const name = "Record given, February 2025, version 2";
  await userEvent.click(rowButton(name));
  const form = recordForm() as HTMLFormElement;

  // A required field left empty sends nothing: no field, the day alone,
  // and a text of spaces and a NUL character alone.
  await userEvent.click(recordButton());
  fireEvent.submit(form);
  fireEvent.change(givenOn(), { target: { value: "2025-03-12" } });
  fireEvent.submit(form);
  fireEvent.change(givenTo(), {
    target: { value: `  ${String.fromCharCode(0)} ` },
  });
  fireEvent.submit(form);
  expect(await sent(calls)).toEqual([]);
  expect(asked).toBe(0);

  // The three fields, the text with a space before and after it and a
  // NUL character inside it.
  await userEvent.selectOptions(how(), "At a meeting");
  fireEvent.change(givenTo(), {
    target: { value: `  The five${String.fromCharCode(0)} directors ` },
  });
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(answer).toBeDefined());
  // While it is on its way both buttons are disabled, and a second press
  // sends nothing.
  expect(recordButton().disabled).toBe(true);
  expect(recordCancel().disabled).toBe(true);
  await userEvent.click(recordButton());
  fireEvent.submit(form);
  await userEvent.click(recordCancel());
  expect(recordForm()).toBe(form);
  expect(await sent(calls)).toHaveLength(1);
  answer?.(refused(409, "not_found"));
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_SAVED);
  expect(recordButton().disabled).toBe(false);
  expect(recordCancel().disabled).toBe(false);

  // The same press again, of an unchanged form: the same call, under the
  // same key.
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(asked).toBe(2));
  await vi.waitFor(() => expect(recordButton().disabled).toBe(false));
  let bodies = await sent(calls);
  expect(bodies).toHaveLength(2);
  const payload = {
    board_packet_id: THIRD,
    given_on: "2025-03-12",
    method: "meeting",
    given_to: "The five directors",
  };
  expect(bodies.map((body) => body.payload)).toEqual([payload, payload]);
  expect(bodies[0]?.key).toMatch(/^[0-9a-f-]{36}$/);
  expect(bodies[1]?.key).toBe(bodies[0]?.key);
  // Nothing was read again for a refusal, and the form is as it was.
  expect(seen().filter((request) => request.startsWith("GET"))).toHaveLength(4);
  expect([givenOn().value, how().value, givenTo().value]).toEqual([
    "2025-03-12",
    "meeting",
    `  The five${String.fromCharCode(0)} directors `,
  ]);
  expect(recordedLine()).toBeNull();

  // A changed form is a new call under a new key. It is carried out: the
  // form closes, the list alone is read again, and the page says so.
  fireEvent.change(givenTo(), { target: { value: "The six directors" } });
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(recordedLine()).not.toBeNull());
  expect(recordedLine()?.textContent).toBe("Recorded.");
  expect(recordedLine()?.getAttribute("role")).toBe("status");
  expect(recordForm()).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(Array.from(card().children).map(tagAndClass)).toEqual([
    "TABLE.packets",
    "P.signoff-note",
    "P.signoff-message",
  ]);
  bodies = await sent(calls);
  expect(bodies).toHaveLength(3);
  expect(bodies[2]?.payload).toEqual({
    ...payload,
    given_to: "The six directors",
  });
  expect(bodies[2]?.key).toMatch(/^[0-9a-f-]{36}$/);
  expect(bodies[2]?.key).not.toBe(bodies[0]?.key);
  // The key is the one of the user, the command and that packet: the page
  // made it for exactly that payload, so asking for it again gives the
  // same one. A key made for no packet, or for another's, is not it.
  expect(bodies[2]?.key).toBe(
    keyFor(
      {
        userId: staff("manager").id,
        command: "record_packet_given",
        rowId: THIRD,
      },
      { ...payload, given_to: "The six directors" },
    ),
  );
  // The cell shows the record the list now holds.
  expect(recordIn(cellsOf(0)[5])).toEqual({
    none: [],
    stands: [
      ["signoff-day", "Mar 12, 2025"],
      ["signoff-how", "At a meeting, to The six directors"],
      ["signoff-by", "Recorded by manager@alder.example.com on Mar 14, 2025"],
    ],
    earlier: [],
    buttons: [["Record given", name]],
  });
  // The keyboard's place is on the row's button, which can be pressed.
  expect(document.activeElement).toBe(rowButton(name));
  expect(rowButtons().map((button) => button.disabled)).toEqual(
    Array(6).fill(false),
  );
  expect(openButton()?.disabled).toBe(false);
  // The page's two readings, the list's two reads, the three calls, and
  // then the list's reading alone: no packet is read again.
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
    "POST /api/commands/record_packet_given",
    "POST /api/commands/record_packet_given",
    "POST /api/commands/record_packet_given",
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
  ]);
  // The line goes when a form is opened again.
  await userEvent.click(rowButton(name));
  expect(recordedLine()).toBeNull();
});

// protects=R1-27: recording that a board's review of a packet was ratified sends the one command with the packet and the day of the meeting, and nothing else; when it is carried out the form closes, the list's reading alone is asked again and the page says so;
// fails_when=an empty day sends something; the payload holds another name than the packet and the day, or another packet than the row's; once the command is carried out the form stays, anything but the list's reading is asked again, the line "Recorded." is not shown, or the cell does not show the record;
// no_claim=requests are stubbed. A ratification's day is not held against the day the packet was given, by the spec's known limits.
test("recording a board's ratification sends the one command and reads the list alone again", async () => {
  let current = ITEMS;
  const { calls, seen } = stubFetch({
    ...readRoutes(),
    [LIST_ROUTE]: () => json(200, list(current)),
    [RATIFIED_ROUTE]: () => {
      current = [
        ...ITEMS.slice(0, 2),
        {
          ...(ITEMS[2] as PacketItem),
          ratifications: [
            ratification(
              RATIFICATION_A,
              "2025-02-20",
              "2025-02-21T23:59:59.999999Z",
              BY_MANAGER,
            ),
          ],
        },
      ];
      return recordedAs("ratification_id", RATIFICATION_A);
    },
  });
  renderPage(staff("admin"));
  await listTable();
  const name = "Record ratified, January 2025, version 1";
  await userEvent.click(rowButton(name));
  const form = recordForm() as HTMLFormElement;

  // An empty day sends nothing.
  await userEvent.click(recordButton());
  fireEvent.submit(form);
  expect(await sent(calls)).toEqual([]);

  fireEvent.change(meetingDay(), { target: { value: "2025-02-20" } });
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(recordedLine()).not.toBeNull());
  expect(recordedLine()?.textContent).toBe("Recorded.");
  expect(recordForm()).toBeNull();
  const bodies = await sent(calls);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]?.payload).toEqual({
    board_packet_id: FIRST,
    ratified_on: "2025-02-20",
  });
  expect(bodies[0]?.key).toMatch(/^[0-9a-f-]{36}$/);
  expect(recordIn(cellsOf(2)[6])).toEqual({
    none: [],
    stands: [
      ["signoff-day", "Feb 20, 2025"],
      ["signoff-by", "Recorded by manager@alder.example.com on Feb 21, 2025"],
    ],
    earlier: [],
    buttons: [["Record ratified", name]],
  });
  expect(document.activeElement).toBe(rowButton(name));
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/bank-accounts`,
    `GET /api/board-packets/${THIRD}`,
    "POST /api/commands/record_packet_ratified",
    `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
  ]);
});

// protects=R1-27: a command of a record that is not carried out says why in the page's words, and the form stays as it was: a 403, a day before the packet was made, and any other refusal;
// fails_when=a refusal is silent or said twice, a 403 or a day before the packet was made reads as any other refusal, the words differ from the spec's, the form closes or loses what was typed, a button stays disabled, the list is read again for a refusal, or the page says "Recorded.";
// no_claim=requests are stubbed: which answer the server gives a call is the server's test.
test.each([
  ["a 403", "given", () => refused(403, "forbidden"), NOT_ALLOWED],
  [
    "a 403 with no body",
    "ratified",
    () => new Response(null, { status: 403 }),
    NOT_ALLOWED,
  ],
  [
    "a day before the packet was made",
    "given",
    () => refused(409, "given_before_made"),
    BEFORE_MADE,
  ],
  [
    "a day of a meeting before the packet was made",
    "ratified",
    () => refused(409, "ratified_before_made"),
    BEFORE_MADE,
  ],
  ["another refusal", "given", () => refused(409, "not_found"), NOT_SAVED],
  ["a 422", "ratified", () => refused(422, "validation_error"), NOT_SAVED],
  [
    "a 500 with internal_error",
    "given",
    () =>
      json(500, {
        outcome: "failed",
        error_code: "internal_error",
        detail: "internal error",
        audit_id: AUDIT_ID,
      }),
    NOT_SAVED,
  ],
  [
    "a 400 with no code",
    "ratified",
    () => json(400, { detail: "Bad request" }),
    NOT_SAVED,
  ],
] as const)(
  "a record that is refused by %s says why, and the form stays",
  async (_name, kind, answer, words) => {
    const { calls, seen } = stubFetch({
      ...readRoutes(),
      [kind === "given" ? GIVEN_ROUTE : RATIFIED_ROUTE]: answer,
    });
    renderPage(staff("manager"));
    await listTable();
    await fillRecord(kind);
    await userEvent.click(recordButton());

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(words);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    // The alert stands in the form, which is as it was and can be sent
    // again.
    expect(recordForm()?.contains(alert)).toBe(true);
    await vi.waitFor(() => expect(recordButton().disabled).toBe(false));
    expect(recordCancel().disabled).toBe(false);
    expect(typedInRecord(kind)).toEqual(TYPED[kind]);
    expect(recordedLine()).toBeNull();
    expect(await sent(calls)).toHaveLength(1);
    // The list was not read again.
    expect(seen().filter((request) => request.startsWith("GET"))).toHaveLength(
      4,
    );
  },
);

// protects=R1-27: with no answer the result of a record's command is not known: the list is read again, the page says so, and the form stays, so that the same press goes out as the same call;
// fails_when=a call with no answer, or an answer of a gateway that says nothing of the command, is said to be saved or refused, the list is not read again, the words differ from the spec's, the form closes or loses what was typed, a button stays disabled, or the press that follows goes out under another key;
// no_claim=requests are stubbed. What the server stored is not known to the page: the list that was read again shows it.
test.each([
  [
    "a request that fails",
    () => Promise.reject(new TypeError("Failed to fetch")),
  ],
  [
    "a 502 with no code",
    () => new Response("<html>Bad Gateway</html>", { status: 502 }),
  ],
])(
  "after %s the list is read again, and the form stays",
  async (_name, noAnswer) => {
    let asked = 0;
    const { calls, seen } = stubFetch({
      ...readRoutes(),
      [GIVEN_ROUTE]: () => {
        asked += 1;
        return asked === 1 ? noAnswer() : recordedAs("delivery_id", DELIVERY_A);
      },
    });
    renderPage(staff("accountant"));
    await listTable();
    await fillRecord("given");
    await userEvent.click(recordButton());

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(NOT_KNOWN_READ);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(recordForm()?.contains(alert)).toBe(true);
    await vi.waitFor(() => expect(recordButton().disabled).toBe(false));
    expect(recordCancel().disabled).toBe(false);
    expect(typedInRecord("given")).toEqual(TYPED.given);
    expect(recordedLine()).toBeNull();
    // The list was read again, and nothing else was.
    expect(seen().slice(4)).toEqual([
      "POST /api/commands/record_packet_given",
      `GET /api/associations/${ASSOCIATION_ID}/board-packets`,
    ]);
    // The same press again is the same call, under the same key.
    await userEvent.click(recordButton());
    await vi.waitFor(() => expect(recordedLine()).not.toBeNull());
    const bodies = await sent(calls);
    expect(bodies).toHaveLength(2);
    expect(bodies[1]?.payload).toEqual(bodies[0]?.payload);
    expect(bodies[1]?.key).toBe(bodies[0]?.key);
  },
);

// protects=R1-27: where the reading after no answer fails too, the page shows its own failure in the place of its content, as it did for any reading in error, and nothing of a record: no form and no line;
// fails_when=after a call with no answer and a list that cannot be read again the page still shows the table, the form or a line of a record, says that the list has been read again, shows another failure than "Could not load the packets." with "Read again", or the form is open again once the page was read again;
// no_claim=requests are stubbed. How the page treats a reading in error is as it was: this test holds that the records do not change it.
test("where the list cannot be read again after no answer, the page shows its own failure and no form", async () => {
  let listFails = false;
  const { calls } = stubFetch({
    ...readRoutes(),
    [LIST_ROUTE]: () =>
      listFails ? json(500, { detail: "Server error" }) : json(200, list()),
    [RATIFIED_ROUTE]: () => {
      listFails = true;
      return Promise.reject(new TypeError("Failed to fetch"));
    },
  });
  renderPage(staff("manager"));
  await listTable();
  await fillRecord("ratified");
  await userEvent.click(recordButton());

  // The page's own failure, in the place of its content.
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the packets. Read again");
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  expect(screen.queryByRole("table")).toBeNull();
  expect(document.querySelector("form")).toBeNull();
  expect(document.querySelector(".signoff-note")).toBeNull();
  expect(document.querySelector(".signoff-message")).toBeNull();
  expect(document.body.textContent).not.toContain("The result is not known");
  expect(
    screen.getAllByRole("button").map((button) => button.textContent),
  ).toEqual(["Read again"]);
  expect(await sent(calls)).toHaveLength(1);

  // Read again: the page is there, with no form and no line of a record.
  listFails = false;
  await userEvent.click(screen.getByRole("button", { name: "Read again" }));
  await screen.findByRole("table", { name: "Board packets" });
  await listTable();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(document.querySelector("form")).toBeNull();
  expect(recordedLine()).toBeNull();
  expect(rowButtons().map((button) => button.disabled)).toEqual(
    Array(6).fill(false),
  );
  expect(openButton()?.disabled).toBe(false);
});

// protects=R1-31: nothing that waits changes when a packet is recorded as given or as ratified: neither is a kind of work, so the page does not say that what waits has changed, the shell does not ask its count again, and the header above the tabs does not ask its reading again;
// fails_when=after a delivery or a ratification was carried out from the page the key of the shell's count is invalidated, the app asks `/api/work/waiting` a second time, the key of the association's header is invalidated, or the header's reading is asked a second time;
// no_claim=requests are stubbed; the app is drawn whole, with its shell and the header, so that a count asked again would be seen. That making a packet does say that what waits has changed is held by the test of U5-21 above.
test("recording a packet as given and as ratified changes nothing that waits", async () => {
  let current = ITEMS;
  const said = vi.spyOn(queryClient, "invalidateQueries");
  onTestFinished(() => said.mockRestore());
  const { seenAll } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, staff("manager")),
    [HEADER_ROUTE]: () =>
      json(200, {
        id: ASSOCIATION_ID,
        name: "Abbott Townhomes",
        kind: "townhome",
        unit_count: 84,
        closed_through: "2025-02",
        open_from: "2025-03",
      }),
    ...readRoutes(),
    [LIST_ROUTE]: () => json(200, list(current)),
    [GIVEN_ROUTE]: () => {
      current = [
        {
          ...(ITEMS[0] as PacketItem),
          deliveries: [
            delivery(
              DELIVERY_A,
              TYPED.given[0],
              TYPED.given[1],
              TYPED.given[2],
              "2025-03-14T23:59:59.999999Z",
              BY_MANAGER,
            ),
          ],
        },
        ...ITEMS.slice(1),
      ];
      return recordedAs("delivery_id", DELIVERY_A);
    },
    [RATIFIED_ROUTE]: () => {
      current = [
        {
          ...(current[0] as PacketItem),
          ratifications: [
            ratification(
              RATIFICATION_A,
              TYPED.ratified[0],
              "2025-04-03T23:59:59.999999Z",
              BY_MANAGER,
            ),
          ],
        },
        ...ITEMS.slice(1),
      ];
      return recordedAs("ratification_id", RATIFICATION_A);
    },
  });
  renderAt(PAGE, <App />);
  await listTable();
  // The shell has asked its count once, and the header its reading once.
  const waiting = () =>
    seenAll().filter((request) => request.includes("/api/work/waiting"));
  const header = () => seenAll().filter((request) => request === HEADER_ROUTE);
  await vi.waitFor(() => expect(waiting()).toHaveLength(1));
  await vi.waitFor(() => expect(header()).toHaveLength(1));
  await vi.waitFor(() =>
    expect(queryClient.getQueryState(WAITING_KEY)?.status).toBe("success"),
  );

  // A delivery, and then a ratification, each carried out.
  await fillRecord("given");
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(recordedLine()).not.toBeNull());
  expect(cellsOf(0)[5]?.textContent).toContain(
    "On paper, to The five directors",
  );
  await fillRecord("ratified");
  expect(recordedLine()).toBeNull();
  await userEvent.click(recordButton());
  await vi.waitFor(() => expect(recordedLine()).not.toBeNull());
  expect(cellsOf(0)[6]?.textContent).toContain("Apr 2, 2025");
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });

  // Both were sent, and nothing that waits was asked again.
  expect(seenAll().filter((request) => request.startsWith("POST"))).toEqual([
    "POST /api/commands/record_packet_given",
    "POST /api/commands/record_packet_ratified",
  ]);
  expect(waiting()).toHaveLength(1);
  expect(header()).toHaveLength(1);
  expect(seenAll().indexOf(waiting()[0] as string)).toBeLessThan(
    seenAll().indexOf("POST /api/commands/record_packet_given"),
  );
  expect(queryClient.getQueryState(WAITING_KEY)?.isInvalidated).toBe(false);
  expect(
    queryClient.getQueryState(associationHeaderKey(ASSOCIATION_ID))
      ?.isInvalidated,
  ).toBe(false);
  // The page said nothing of either key.
  const keys = said.mock.calls.map(([filters]) =>
    JSON.stringify(filters?.queryKey),
  );
  expect(keys).not.toContain(JSON.stringify(WAITING_KEY));
  expect(keys).not.toContain(
    JSON.stringify(associationHeaderKey(ASSOCIATION_ID)),
  );
});

// protects=R1-32, as far as this file shows it: the page reads the words of a record in the one table of `web/src/states.ts`, `SIGNOFF_WORDS` and `GIVEN_HOW`, and writes none of them itself;
// fails_when=the page writes "Not given", "Not ratified", "Earlier record" or a way a packet was given as a text of its own, so that a word changed in the table does not change on the page;
// no_claim=the table's own words are held by `states.test.ts`, with the scan of the pages' sources; this test changes the table for its own length and puts it back.
test("the words of a record are the one table's, and the page writes none of them", async () => {
  const words = { ...SIGNOFF_WORDS };
  const ways = { ...GIVEN_HOW };
  onTestFinished(() => {
    Object.assign(SIGNOFF_WORDS, words);
    Object.assign(GIVEN_HOW, ways);
  });
  SIGNOFF_WORDS.not_given = "Nobody recorded a delivery";
  SIGNOFF_WORDS.not_ratified = "Nobody recorded a ratification";
  SIGNOFF_WORDS.earlier = "Put right since";
  GIVEN_HOW.meeting = "Across a table";
  GIVEN_HOW.email = "By post";

  stubFetch(readRoutes(WITH_RECORDS));
  renderPage(staff("read_only"));
  await screen.findByRole("table", { name: "Board packets" });
  expect(recordIn(cellsOf(0)[5])).toEqual({
    none: [],
    stands: [
      ["signoff-day", "Mar 12, 2025"],
      ["signoff-how", "Across a table, to The five directors"],
      ["signoff-by", "Recorded by Dana Whitcombe on Mar 14, 2025"],
    ],
    earlier: [
      "Put right since: Mar 20, 2025 · By post, to <b>The board</b> · Recorded by accountant@alder.example.com on Mar 13, 2025",
    ],
    buttons: [],
  });
  expect(recordIn(cellsOf(1)[5]).none).toEqual(["Nobody recorded a delivery"]);
  expect(recordIn(cellsOf(1)[6]).none).toEqual([
    "Nobody recorded a ratification",
  ]);
  expect(packetsTable().textContent).not.toContain("Not given");
  expect(packetsTable().textContent).not.toContain("Not ratified");
  expect(packetsTable().textContent).not.toContain("Earlier record");
});
