import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { components } from "../api/schema";
import { json, renderAt, stubFetch, zoneForThisTest } from "../test/helpers";
import { thingAddress } from "../things";
import { AuditLog } from "./AuditLog";

type AuditEntry = components["schemas"]["AuditEntryOut"];

// The vendor the first entry made.
const VENDOR_ID = "01960000-0000-7000-8000-0000000000f1";

const VENDOR_CREATED: AuditEntry = {
  id: "01960000-0000-7000-8000-0000000000e2",
  occurred_at: "2026-12-01T17:03:11.482913Z",
  association_id: null,
  association_name: null,
  actor_type: "staff",
  actor_id: "01960000-0000-7000-8000-000000000001",
  actor_label: "admin@alder.example.com",
  command_name: "create_vendor",
  payload: { name: "Green Lawn Co", trade: "landscaping" },
  outcome: "executed",
  proposal_id: null,
  error_code: null,
  error_detail: null,
  // The vendor the call made, by the name its payload holds, and its page.
  thing: {
    kind: "named",
    command_name: null,
    name: "Green Lawn Co",
    home: null,
    invoice_number: null,
    amount_cents: null,
    day: null,
    period: null,
    version: null,
    target: {
      page: "vendor",
      association_id: null,
      period: null,
      bank_account_id: null,
      packet_id: null,
      questionnaire_id: null,
      email_id: null,
      vendor_id: VENDOR_ID,
      document_id: null,
    },
  },
};
const UNIT_PROPOSED: AuditEntry = {
  id: "01960000-0000-7000-8000-0000000000e1",
  occurred_at: "2026-12-01T09:00:00.000000Z",
  association_id: "01960000-0000-7000-8000-0000000000a1",
  association_name: "Abbott Townhomes",
  actor_type: "agent",
  actor_id: "01960000-0000-7000-8000-0000000000b1",
  actor_label: "Intake Agent",
  command_name: "create_unit",
  payload: { label: "101" },
  outcome: "proposed",
  proposal_id: "01960000-0000-7000-8000-0000000000c1",
  error_code: null,
  error_detail: null,
  // A home is one row among many on its page: a thing with no target.
  thing: {
    kind: "home",
    command_name: null,
    name: null,
    home: "101",
    invoice_number: null,
    amount_cents: null,
    day: null,
    period: null,
    version: null,
    target: null,
  },
};

// A time reads in the zone of the run, Los Angeles, and a command as its
// phrase above its name as stored: done where the call was carried out,
// proposed where it was not.
const VENDOR_ROW = [
  "Dec 1, 2026, 9:03:11 AM PST",
  "admin@alder.example.com",
  "Added a vendor create_vendor",
  "Green Lawn Co",
  "Done",
  "Company",
];
const UNIT_ROW = [
  "Dec 1, 2026, 1:00:00 AM PST",
  "Intake Agent",
  "Add a unit create_unit",
  "Home 101",
  "Proposed",
  "Abbott Townhomes",
];

// The choices of the filter Action after "All": every command of the
// product by its proposed phrase, A to Z, and the name each choice sends.
const ACTIONS: [string, string][] = [
  ["Activate an owner's login", "activate_portal_login"],
  ["Add a bank account", "open_bank_account"],
  ["Add a lender questionnaire", "receive_lender_questionnaire"],
  ["Add a person", "create_person"],
  ["Add a staff member", "create_staff"],
  ["Add a unit", "create_unit"],
  ["Add a vendor", "create_vendor"],
  ["Add an agent", "create_agent"],
  ["Add an association", "create_association"],
  ["Adopt a budget", "adopt_budget"],
  ["Approve a bill", "approve_vendor_bill"],
  ["Approve a proposal", "approve_proposal"],
  ["Assign a staff member to an association", "assign_staff"],
  ["Bill an assessment", "bill_assessment"],
  ["Change a board seat", "set_board_seat"],
  ["Change a spend cap", "set_spend_cap"],
  ["Change a staff member's name", "set_staff_name"],
  ["Change a vendor", "update_vendor"],
  ["Change an owner's portal access", "set_portal_access"],
  ["Change what an agent may do", "set_autonomy_level"],
  ["Change who lives in a unit", "set_residency"],
  ["Change who owns a unit", "set_ownership"],
  ["Close a fiscal year", "close_fiscal_year"],
  ["Close a month", "close_period"],
  ["Finalize a lender questionnaire", "finalize_lender_questionnaire"],
  ["Import a bank statement", "import_bank_statement"],
  ["Invite an owner to the portal", "invite_owner"],
  ["Make a board packet", "make_board_packet"],
  ["Make a sign-up link for an owner", "take_portal_link"],
  ["Mark an invoice email as recorded by hand", "mark_email_recorded"],
  ["Mark an invoice email as set aside", "mark_email_set_aside"],
  ["Mark two invoice emails as different invoices", "mark_emails_different"],
  ["Match a bank statement by rule", "match_bank_statement"],
  ["Match a bank statement line", "match_bank_line"],
  ["Open the next year's months", "open_next_year"],
  ["Pay a bill", "pay_vendor_bill"],
  ["Post a journal entry", "post_journal_entry"],
  ["Receive an invoice email", "receive_invoice_email"],
  ["Reconcile a bank account", "reconcile_bank_account"],
  ["Record a bank fee or interest", "record_bank_item"],
  ["Record a bill", "record_vendor_invoice"],
  ["Record a drafted board report", "log_board_report_draft"],
  ["Record a drafted questionnaire", "log_questionnaire_draft"],
  ["Record a governing document", "record_document"],
  ["Record a prepared close", "log_close_preparation"],
  ["Record a vendor's insurance certificate", "record_vendor_insurance"],
  ["Record a vendor's license", "record_vendor_license"],
  ["Record a vendor's tax form", "record_vendor_tax_form"],
  ["Record an owner's payment", "record_owner_payment"],
  ["Record the coding of an invoice email", "log_invoice_coding"],
  ["Reject a proposal", "reject_proposal"],
  ["Reverse a journal entry", "reverse_journal_entry"],
  ["Start the books", "set_up_ledger"],
  ["Start the company", "bootstrap_company"],
  ["Transfer between funds", "transfer_between_funds"],
];

// The log's commands, the reading the filter Action is made of: its route,
// answered with every name of the list above in another order than the
// list's, and its one request as `seen()` writes it.
const HELD_ROUTE = "GET /api/audit/commands";
const HELD_ANSWER = () =>
  json(200, { items: ACTIONS.map(([, name]) => name).reverse() });

// The log's actors, the reading the filter Actor is made of
// (docs/specs/n1-names-and-records.md): its route, answered with no item,
// so that the filter holds "All" alone and the page reads as it read.
const ACTORS_ROUTE = "GET /api/audit/actors";
const NO_ACTORS = () => json(200, { items: [] });

/** The requests of the list alone, in their order, and how often the log's
 * commands were asked: the page asks them once, when it is drawn. The
 * request of the log's actors is set aside from the list's as well, and
 * `actorsAsked` counts it. */
function asked(seen: () => string[]): { list: string[]; held: number } {
  const all = seen();
  return {
    list: all.filter(
      (request) => request !== HELD_ROUTE && request !== ACTORS_ROUTE,
    ),
    held: all.filter((request) => request === HELD_ROUTE).length,
  };
}

/** How often the log's actors were asked: once, when the page is drawn,
 * as the log's commands are. */
function actorsAsked(seen: () => string[]): number {
  return seen().filter((request) => request === ACTORS_ROUTE).length;
}

function rowTexts(): string[][] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

// A command's phrase is also an option of the Action filter, so a loaded
// row is found by its table cell, not by its text alone.
function findCell(text: string) {
  return screen.findByRole("cell", { name: text });
}

function optionTexts(label: string): string[] {
  return within(screen.getByLabelText(label))
    .getAllByRole("option")
    .map((option) => option.textContent ?? "");
}

// While the first page is on its way, the page says so.
test("shows a loading state until the first page arrives", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderAt("/audit", <AuditLog />);

  expect(screen.getByText("Loading activity…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();

  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(screen.getByText("Loading activity…")).toBeTruthy();
  answer?.(json(200, { items: [VENDOR_CREATED], next_cursor: null }));
  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();
  expect(screen.queryByText("Loading activity…")).toBeNull();
});

// A company with no entries gets a message, not an empty table.
test("shows the empty state when there is no activity", async () => {
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(200, { items: [], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await screen.findByText("No activity yet")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

// A server error is shown as an error, never as an empty log.
test("shows the error state when the request fails", async () => {
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(500, { detail: "Server error" }),
  });
  renderAt("/audit", <AuditLog />);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the audit log.");
  expect(screen.queryByText("No activity yet")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// Rows show time, actor, action, outcome and association; an entry with no
// association reads "Company". Of the five filters, Outcome and Action offer
// every outcome and command.
test("renders the loaded rows and the five filters", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Time", "Actor", "Action", "What", "Outcome", "Association"]);
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  // 50 rows per page, newest first as the server sends them, no filter yet;
  // and the log's commands, asked once.
  expect(asked(seen).list).toEqual(["GET /api/audit?limit=50"]);
  expect(asked(seen).held).toBe(1);

  expect(optionTexts("Outcome")).toEqual([
    "All",
    "Done",
    "Proposed",
    "Held: over the spend cap",
    "Refused: turned off for agents",
    "Refused: not allowed",
    "Refused: not valid",
    "Failed",
  ]);
  const commands = optionTexts("Action");
  expect(commands).toHaveLength(56);
  expect(commands[0]).toBe("All");
  // Every command of the product by its proposed phrase, A to Z.
  expect(commands.slice(1)).toEqual(ACTIONS.map(([phrase]) => phrase));
});

// Choosing a filter asks the server again with that query parameter, and
// choosing "All" drops it.
test("changing a filter refetches with that query parameter", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("command_name") === "create_unit") {
        return json(200, { items: [UNIT_PROPOSED], next_cursor: null });
      }
      if (query.get("outcome") === "failed") {
        return json(200, { items: [], next_cursor: null });
      }
      return json(200, {
        items: [VENDOR_CREATED, UNIT_PROPOSED],
        next_cursor: null,
      });
    },
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();

  await user.selectOptions(screen.getByLabelText("Outcome"), "failed");
  expect(await screen.findByText("No activity yet")).toBeTruthy();
  // The filters stay on screen when nothing matches, so they can be changed.
  await user.selectOptions(screen.getByLabelText("Outcome"), "");
  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();

  await user.selectOptions(screen.getByLabelText("Action"), "create_unit");
  await vi.waitFor(() => expect(rowTexts()).toEqual([UNIT_ROW]));

  await user.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(5));
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&outcome=failed",
    // "All" again: no outcome parameter, and the log is fetched afresh.
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=proposed&command_name=create_unit",
  ]);
  // The log's commands were asked once, whatever was chosen.
  expect(asked(seen).held).toBe(1);
});

// Load more appends the next page, keeping the filter, until none is left.
test("Load more appends the next page", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) =>
      new URL(request.url).searchParams.get("cursor") === "cursor-after-vendor"
        ? json(200, { items: [UNIT_PROPOSED], next_cursor: null })
        : json(200, {
            items: [VENDOR_CREATED],
            next_cursor: "cursor-after-vendor",
          }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();
  expect(rowTexts()).toEqual([VENDOR_ROW]);

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));

  expect(await findCell("Add a unit create_unit")).toBeTruthy();
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&cursor=cursor-after-vendor",
  ]);
  // The log's commands were asked once, and not again for the next page.
  expect(asked(seen).held).toBe(1);
});

/** An entry of the log as the server sends one, with what a test gives it. */
function entry(
  given: Partial<AuditEntry> & Pick<AuditEntry, "id">,
): AuditEntry {
  return { ...VENDOR_CREATED, ...given };
}

// One entry of each of the seven ways a call ends, each of another command.
const ENDINGS: {
  outcome: AuditEntry["outcome"];
  command: string;
  phrase: string;
  words: string;
  pill: string;
}[] = [
  {
    outcome: "executed",
    command: "make_board_packet",
    phrase: "Made a board packet",
    words: "Done",
    pill: "pill grey",
  },
  {
    outcome: "proposed",
    command: "record_vendor_invoice",
    phrase: "Record a bill",
    words: "Proposed",
    pill: "pill grey",
  },
  {
    outcome: "held_over_cap",
    command: "pay_vendor_bill",
    phrase: "Pay a bill",
    words: "Held: over the spend cap",
    pill: "pill grey",
  },
  {
    outcome: "blocked_off",
    command: "close_period",
    phrase: "Close a month",
    words: "Refused: turned off for agents",
    pill: "pill red",
  },
  {
    outcome: "denied_permission",
    command: "finalize_lender_questionnaire",
    phrase: "Finalize a lender questionnaire",
    words: "Refused: not allowed",
    pill: "pill red",
  },
  {
    outcome: "rejected_invalid",
    command: "approve_vendor_bill",
    phrase: "Approve a bill",
    words: "Refused: not valid",
    pill: "pill red",
  },
  {
    outcome: "failed",
    command: "reconcile_bank_account",
    phrase: "Reconcile a bank account",
    words: "Failed",
    pill: "pill red",
  },
];

// protects=U3-5 and U3-13: an entry of the log names its command by a phrase that says what happened, done only where the call was carried out, keeps the name as stored small under it, and says how the call ended in words whose colour is red where something went wrong and quiet where nothing did;
// fails_when=the done phrase is shown for a call that was proposed, held, refused or failed, the proposed phrase for one that was carried out, the name as stored is taken off or stands outside `span.command-name`, an outcome is printed as stored, a refusal or a failure is drawn grey, or "Done", "Proposed" or "Held" is drawn red;
// no_claim=the entries are stubbed, one of each outcome; what the log of the world holds is the browser file's. A pill's colours themselves are the style sheet's test's.
test("an entry reads its phrase by how the call ended, with its name under it and its outcome in words", async () => {
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, {
        items: ENDINGS.map(({ outcome, command }, place) =>
          entry({
            id: `01960000-0000-7000-8000-00000000e10${place}`,
            command_name: command,
            outcome,
          }),
        ),
        next_cursor: null,
      }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Made a board packet make_board_packet");

  const [, ...rows] = screen.getAllByRole("row");
  expect(rows).toHaveLength(7);
  for (const [place, ending] of ENDINGS.entries()) {
    const [, , action, , outcome] = within(
      rows[place] as HTMLElement,
    ).getAllByRole("cell");
    // Two lines: the phrase, and the name as stored in its own element.
    const name = action?.querySelector("span.command-name");
    expect(name?.textContent, ending.outcome).toBe(ending.command);
    expect(action?.querySelectorAll("span.command-name")).toHaveLength(1);
    expect(
      action?.querySelector("span.command-phrase")?.textContent,
      ending.outcome,
    ).toBe(ending.phrase);
    expect(action?.textContent, ending.outcome).toBe(
      `${ending.phrase} ${ending.command}`,
    );
    // The outcome: its words in a pill of its colour, and nothing stored.
    const pill = outcome?.querySelector(".pill");
    expect(pill?.textContent, ending.outcome).toBe(ending.words);
    expect(pill?.className, ending.outcome).toBe(ending.pill);
    expect(outcome?.textContent, ending.outcome).toBe(ending.words);
  }
  // Outside the names as stored, the table holds no underscore.
  const table = screen.getByRole("table").cloneNode(true) as HTMLElement;
  for (const name of table.querySelectorAll("span.command-name")) {
    name.remove();
  }
  expect(table.textContent).not.toContain("_");
});

// protects=U3-5 and U3-11: the filter Action offers in words every command the log's commands name, here every command of the product, and the two filters ask the server with the values they always sent, so that the request of a choice is the one of today;
// fails_when=a choice of Action sends its phrase or another command's name, the choices are not the 54 phrases A to Z after "All", a choice of Outcome reads as stored or sends its words, or "All" sends a value;
// no_claim=the reading of the log's commands is stubbed with every name of the table, so the choices here are the table's: that the filter holds what the log holds, and no more, is the test of the filter below. The server's own reading of the two parameters is the server's tests'.
test("the choices of Action and of Outcome read in words and send the stored values", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Added a vendor create_vendor");

  // Each choice's value is the command's name as stored.
  const action = screen.getByLabelText("Action") as HTMLSelectElement;
  expect(
    [...action.options].map((option) => [option.textContent, option.value]),
  ).toEqual([["All", ""], ...ACTIONS]);
  const outcome = screen.getByLabelText("Outcome") as HTMLSelectElement;
  expect(
    [...outcome.options].map((option) => [option.textContent, option.value]),
  ).toEqual([
    ["All", ""],
    ["Done", "executed"],
    ["Proposed", "proposed"],
    ["Held: over the spend cap", "held_over_cap"],
    ["Refused: turned off for agents", "blocked_off"],
    ["Refused: not allowed", "denied_permission"],
    ["Refused: not valid", "rejected_invalid"],
    ["Failed", "failed"],
  ]);

  // Chosen by their words, they ask with the stored values.
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "Add a unit" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(2));
  await user.selectOptions(
    outcome,
    within(outcome).getByRole("option", { name: "Failed" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(3));
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "Make a board packet" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(4));
  await user.selectOptions(
    outcome,
    within(outcome).getByRole("option", { name: "Refused: not allowed" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(5));
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "All" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(6));
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=failed&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=failed&command_name=make_board_packet",
    "GET /api/audit?limit=50&outcome=denied_permission&command_name=make_board_packet",
    "GET /api/audit?limit=50&outcome=denied_permission",
  ]);
  // The log's commands were asked once, whatever was chosen.
  expect(asked(seen).held).toBe(1);
});

// protects=U3-17: a time of the log is the reader's own, to the second, since many entries share a minute, in an element that keeps the value the server sent and says the exact UTC value to a pointer;
// fails_when=a time is written in UTC on its face, loses its seconds or its zone's name, stands in no `time` element, its `datetime` is not the value sent, or its title holds the reader's time and not the UTC value;
// no_claim=two zones are tried, the run's and UTC; a browser's own zone and its names are the browser file's.
test("a time of the log is the reader's, to the second, with the UTC value as its title", async () => {
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  const first = renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");

  function times(): [string | null, string | null, string | null][] {
    return [...document.querySelectorAll("table.audit tbody time")].map(
      (time) => [
        time.textContent,
        time.getAttribute("datetime"),
        time.getAttribute("title"),
      ],
    );
  }
  expect(times()).toEqual([
    [
      "Dec 1, 2026, 9:03:11 AM PST",
      "2026-12-01T17:03:11.482913Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 1, 2026, 1:00:00 AM PST",
      "2026-12-01T09:00:00.000000Z",
      "2026-12-01 09:00:00 UTC",
    ],
  ]);
  first.unmount();

  // Drawn again for a reader in UTC: the other text, and the same title.
  zoneForThisTest("UTC");
  renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  expect(times()).toEqual([
    [
      "Dec 1, 2026, 5:03:11 PM UTC",
      "2026-12-01T17:03:11.482913Z",
      "2026-12-01 17:03:11 UTC",
    ],
    [
      "Dec 1, 2026, 9:00:00 AM UTC",
      "2026-12-01T09:00:00.000000Z",
      "2026-12-01 09:00:00 UTC",
    ],
  ]);
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

type Thing = NonNullable<AuditEntry["thing"]>;
type ThingTarget = NonNullable<Thing["target"]>;

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PACKET_ID = "01960000-0000-7000-8000-0000000000d1";
const OPERATING_ID = "01960000-0000-7000-8000-0000000000b1";
const RESERVE_ID = "01960000-0000-7000-8000-0000000000b2";

/** A thing as the server sends one: null for what it has not. */
function thing(kind: Thing["kind"], fields: Partial<Thing> = {}): Thing {
  return {
    kind,
    command_name: null,
    name: null,
    home: null,
    invoice_number: null,
    amount_cents: null,
    day: null,
    period: null,
    version: null,
    target: null,
    ...fields,
  };
}

/** A thing's target as the server sends one: null for what it has not. */
function shownAt(
  page: ThingTarget["page"],
  fields: Partial<ThingTarget> = {},
): ThingTarget {
  return {
    page,
    association_id: null,
    period: null,
    bank_account_id: null,
    packet_id: null,
    questionnaire_id: null,
    email_id: null,
    vendor_id: null,
    document_id: null,
    ...fields,
  };
}

/** The cell of What of each row, in the rows' order. */
function whatCells(): HTMLElement[] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map(
    (row) => within(row).getAllByRole("cell")[3] as HTMLElement,
  );
}

// protects=U5-18: an entry of the log names what its command touched, in the column What: the words of its thing, as a link to the thing where it has a page of its own, as text where it has none, and nothing where the entry names nothing;
// fails_when=the table has another six headings or another order, a thing with a target is text or its link leads elsewhere than to the address of that target, a thing with no target is a link, to the audit log or anywhere, an entry with no thing shows a word, the words are not those `web/src/things.tsx` writes, a command a thing names is printed as stored, or a name that holds markup is drawn as markup;
// no_claim=the entries are stubbed: a packet that was made, an approval of a bill to record, a refused call that names nothing and a vendor whose name holds markup. That the server sends these things is held by the server's tests, and the log of the world by the browser file.
test("the column What holds an entry's thing: a link with a target, text with none, and nothing with no thing", async () => {
  const made = entry({
    id: "01960000-0000-7000-8000-00000000e201",
    command_name: "make_board_packet",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    thing: thing("packet", {
      period: "2025-02",
      version: 3,
      target: shownAt("board-packet", {
        association_id: ASSOCIATION_ID,
        packet_id: PACKET_ID,
      }),
    }),
  });
  // An approval names what its proposal's command names; a bill has no
  // page of its own, so the words are text.
  const approved = entry({
    id: "01960000-0000-7000-8000-00000000e202",
    command_name: "approve_proposal",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    thing: thing("bill", {
      command_name: "record_vendor_invoice",
      name: "Gonzalez, King and Dodson",
      invoice_number: "DEMO-0001",
      amount_cents: 125_000,
    }),
  });
  const refused = entry({
    id: "01960000-0000-7000-8000-00000000e203",
    command_name: "update_vendor",
    outcome: "rejected_invalid",
    error_code: "validation_error",
    thing: null,
  });
  const marked = entry({
    id: "01960000-0000-7000-8000-00000000e204",
    command_name: "create_vendor",
    thing: thing("named", {
      name: "<b>Bold</b> & Sons <script>alert(1)</script>",
      target: shownAt("vendor", { vendor_id: VENDOR_ID }),
    }),
  });
  const marks = entry({
    id: "01960000-0000-7000-8000-00000000e205",
    command_name: "post_journal_entry",
    thing: thing("entry", { name: "<i>Accrual</i>", day: "2025-01-31" }),
  });
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, {
        items: [made, approved, refused, marked, marks],
        next_cursor: null,
      }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Made a board packet make_board_packet");

  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Time", "Actor", "Action", "What", "Outcome", "Association"]);
  const [packet, bill, nothing, vendor, journal] = whatCells();
  expect(whatCells()).toHaveLength(5);

  // A thing with a target: its words are the link, of the class of a
  // row's link, to the address of that target, and the whole of the cell.
  expect(packet?.textContent).toBe("February 2025 · version 3");
  const toPacket = screen.getByRole("link", {
    name: "February 2025 · version 3",
  });
  expect(toPacket.parentElement).toBe(packet);
  expect(toPacket.className).toBe("row-link");
  expect(toPacket.getAttribute("href")).toBe(
    `/associations/${ASSOCIATION_ID}/board-packets/${PACKET_ID}`,
  );
  expect(toPacket.getAttribute("href")).toBe(
    thingAddress(made.thing?.target as ThingTarget),
  );

  // A thing with no target: the same words as text, and no link in the
  // cell. The command it names is written as its phrase.
  expect(bill?.textContent).toBe(
    "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00",
  );
  expect(bill?.querySelector("a")).toBeNull();
  expect(
    Array.from(bill?.querySelectorAll("span.nowrap") ?? []).map(
      (span) => span.textContent,
    ),
  ).toEqual(["DEMO-0001", "1,250.00"]);
  expect(journal?.querySelector("a")).toBeNull();

  // No thing: an empty cell.
  expect(nothing?.textContent).toBe("");
  expect(nothing?.children).toHaveLength(0);

  // A name that holds markup is shown as its characters, in a link and as
  // text alike.
  expect(vendor?.textContent).toBe(
    "<b>Bold</b> & Sons <script>alert(1)</script>",
  );
  expect(vendor?.querySelector("a")?.getAttribute("href")).toBe(
    `/vendors/${VENDOR_ID}`,
  );
  expect(vendor?.querySelector("a")?.children).toHaveLength(0);
  expect(journal?.textContent).toBe("<i>Accrual</i> · Jan 31, 2025");
  const table = screen.getByRole("table");
  expect(table.querySelector("b, i, script")).toBeNull();

  // The page's only links are the three things that have a page.
  expect(
    screen.getAllByRole("link").map((link) => link.getAttribute("href")),
  ).toEqual([
    `/associations/${ASSOCIATION_ID}/board-packets/${PACKET_ID}`,
    `/vendors/${VENDOR_ID}`,
  ]);
  // Outside the names as stored, the table holds no underscore: the
  // command a thing names is not printed as stored.
  const copy = table.cloneNode(true) as HTMLElement;
  for (const name of copy.querySelectorAll("span.command-name")) {
    name.remove();
  }
  expect(copy.textContent).not.toContain("_");
});

// protects=U5-18: rows that were alike are told apart where they touched different things: a run of entries of one command by one actor for one association reads apart by each entry's thing, and two entries of one thing read alike, since the same thing was acted on twice;
// fails_when=two of six entries of `match_bank_statement` of six statements read alike in What or lead to one address, as when a thing is drawn by its account alone or its month alone, two entries written in one second are given one thing, or two entries of one statement are given two texts or two addresses;
// no_claim=the entries are stubbed: three months of two bank accounts of one association, matched by the system, and a seventh entry of the first statement. No reading folds entries: seven rows are drawn.
test("six entries of one command read apart by their things, and two of one thing alike", async () => {
  const statements: [string, string, string][] = [
    ["Operating account", OPERATING_ID, "2025-03"],
    ["Reserve account", RESERVE_ID, "2025-03"],
    ["Operating account", OPERATING_ID, "2025-02"],
    ["Reserve account", RESERVE_ID, "2025-02"],
    ["Operating account", OPERATING_ID, "2025-01"],
    ["Reserve account", RESERVE_ID, "2025-01"],
  ];
  const matched = ([name, account, period]: [string, string, string]) =>
    thing("bank_month", {
      name,
      period,
      target: shownAt("bank", {
        association_id: ASSOCIATION_ID,
        bank_account_id: account,
        period,
      }),
    });
  const entries = statements.map((statement, place) =>
    entry({
      id: `01960000-0000-7000-8000-00000000e30${place}`,
      // The first two were written in one second.
      occurred_at:
        place < 2
          ? "2026-12-01T17:03:11.000000Z"
          : `2026-12-01T17:0${place}:00.000000Z`,
      actor_type: "system",
      actor_id: null,
      actor_label: "system",
      command_name: "match_bank_statement",
      association_id: ASSOCIATION_ID,
      association_name: "Boone Townhomes",
      thing: matched(statement),
    }),
  );
  // The first statement, matched a second time: another entry of one thing.
  const again = entry({
    ...entries[0],
    id: "01960000-0000-7000-8000-00000000e309",
    occurred_at: "2026-12-01T16:00:00.000000Z",
  });
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [...entries, again], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  await screen.findByRole("link", { name: "Reserve account · January 2025" });

  const cells = whatCells();
  expect(cells).toHaveLength(7);
  const texts = cells.map((cell) => cell.textContent);
  const addresses = cells.map((cell) =>
    cell.querySelector("a")?.getAttribute("href"),
  );
  expect(texts.slice(0, 6)).toEqual([
    "Operating account · March 2025",
    "Reserve account · March 2025",
    "Operating account · February 2025",
    "Reserve account · February 2025",
    "Operating account · January 2025",
    "Reserve account · January 2025",
  ]);
  expect(addresses.slice(0, 6)).toEqual(
    statements.map(
      ([, account, period]) =>
        `/associations/${ASSOCIATION_ID}/bank?account=${account}&period=${period}`,
    ),
  );
  // Six statements: six texts and six addresses, the two of one second
  // among them.
  expect(new Set(texts.slice(0, 6)).size).toBe(6);
  expect(new Set(addresses.slice(0, 6)).size).toBe(6);
  expect(texts[0]).not.toBe(texts[1]);
  expect(addresses[0]).not.toBe(addresses[1]);
  // Every other cell of the six rows reads alike, but for the time: the
  // thing is what tells them apart.
  const others = rowTexts()
    .slice(0, 6)
    .map((row) => [row[1], row[2], row[4], row[5]].join("|"));
  expect(new Set(others).size).toBe(1);
  // Two entries of one statement: one text and one address, twice.
  expect(texts[6]).toBe(texts[0]);
  expect(addresses[6]).toBe(addresses[0]);
  expect(new Set(texts).size).toBe(6);
  expect(new Set(addresses).size).toBe(6);
});

/** The choices of the filter Action: each one's words and the value it
 * sends. */
function actionChoices(): (string | null)[][] {
  const action = screen.getByLabelText("Action") as HTMLSelectElement;
  return [...action.options].map((option) => [
    option.textContent,
    option.value,
  ]);
}

// protects=U5-19: the filter Action holds what the log holds: "All", and one choice for each command the log's commands name, by its proposed phrase, A to Z, which the page asks once when it is drawn;
// fails_when=a command with no entry is offered, as when the filter is left with every command of the table of phrases, a command that was sent is missing, the choices stand in the order they were sent or by their names, a choice sends its phrase or another name, a name the table of phrases lacks is dropped, printed as stored or sends something else than itself, or the reading is asked again when a filter changes or more is loaded;
// no_claim=the reading is stubbed with three names and then with a name no command has; that it gives the names the company's log holds is the server's test, and the choices of the world's log the browser file's.
test("the filter Action holds the commands the log holds, asked once", async () => {
  const { queryClient } = await import("../api/client");
  const { seen } = stubFetch({
    // Sent by the order of the names, which is not the order of the phrases.
    [HELD_ROUTE]: () =>
      json(200, {
        items: ["bootstrap_company", "create_unit", "make_board_packet"],
      }),
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("command_name") === "create_unit") {
        return json(200, { items: [UNIT_PROPOSED], next_cursor: null });
      }
      return query.get("cursor") === "cursor-after-vendor"
        ? json(200, { items: [UNIT_PROPOSED], next_cursor: null })
        : json(200, {
            items: [VENDOR_CREATED],
            next_cursor: "cursor-after-vendor",
          });
    },
  });
  const first = renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Added a vendor create_vendor");

  // "All", and the three by their phrases A to Z, and no other.
  await vi.waitFor(() => expect(actionChoices()).toHaveLength(4));
  expect(actionChoices()).toEqual([
    ["All", ""],
    ["Add a unit", "create_unit"],
    ["Make a board packet", "make_board_packet"],
    ["Start the company", "bootstrap_company"],
  ]);

  // More is loaded, a choice is made and taken back: the list is asked
  // each time, with the name as stored, and the log's commands not again.
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await findCell("Add a unit create_unit");
  const action = screen.getByLabelText("Action");
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "Add a unit" }),
  );
  await vi.waitFor(() => expect(rowTexts()).toEqual([UNIT_ROW]));
  await user.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(4));
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "All" }),
  );
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(5));
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&cursor=cursor-after-vendor",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=proposed&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=proposed",
  ]);
  expect(asked(seen).held).toBe(1);
  expect(actionChoices()).toHaveLength(4);
  first.unmount();
  queryClient.clear();

  // Every name of the table, sent by the order of the names: the choices
  // are the phrases A to Z, as the list of this file writes them.
  stubFetch({
    [HELD_ROUTE]: () =>
      json(200, { items: ACTIONS.map(([, name]) => name).sort() }),
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED], next_cursor: null }),
  });
  const second = renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await vi.waitFor(() =>
    expect(actionChoices()).toHaveLength(ACTIONS.length + 1),
  );
  expect(actionChoices()).toEqual([["All", ""], ...ACTIONS]);
  expect(ACTIONS.map(([, name]) => name).sort()).not.toEqual(
    ACTIONS.map(([, name]) => name),
  );
  second.unmount();
  queryClient.clear();

  // A name the table of phrases lacks: written with a space for each
  // underscore and a capital first letter, in its place among the phrases,
  // and it sends itself.
  const third = stubFetch({
    [HELD_ROUTE]: () =>
      json(200, { items: ["create_unit", "archive_old_ledger"] }),
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await vi.waitFor(() => expect(actionChoices()).toHaveLength(3));
  expect(actionChoices()).toEqual([
    ["All", ""],
    ["Add a unit", "create_unit"],
    ["Archive old ledger", "archive_old_ledger"],
  ]);
  const unknown = screen.getByLabelText("Action");
  await user.selectOptions(
    unknown,
    within(unknown).getByRole("option", { name: "Archive old ledger" }),
  );
  await vi.waitFor(() => expect(asked(third.seen).list).toHaveLength(2));
  expect(asked(third.seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=archive_old_ledger",
  ]);
  expect(asked(third.seen).held).toBe(1);
});

// protects=U5-19: the log works without the filter's reading: while it is on its way, and when it fails, Action holds "All" alone, the list is drawn and nothing is said of it; and a choice of Outcome made before the reading came stays chosen when it comes, with the list asked once for it;
// fails_when=a failed reading of the log's commands is shown as a failed log or as an alert of its own, hides the table, or leaves the filter with choices; the list waits for the reading; the choices come and reset the Outcome a person chose, or the list is asked again when they come;
// no_claim=the two answers are stubbed, a 500 and one held back by the test; a reading that fails on a real server is not tried.
test("the log is drawn without the filter's reading, and a choice of Outcome outlasts its coming", async () => {
  const { queryClient } = await import("../api/client");
  // Answered 500: "All" alone, no alert, and the list.
  const failed = stubFetch({
    [HELD_ROUTE]: () => json(500, { detail: "Server error" }),
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  const first = renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await vi.waitFor(() => expect(asked(failed.seen).held).toBe(1));
  // Long enough for the failed reading to have been drawn, had it been.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(actionChoices()).toEqual([["All", ""]]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(document.body.textContent).not.toContain("Could not load");
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  // The filter Outcome works as it did.
  await userEvent.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(asked(failed.seen).list).toHaveLength(2));
  expect(asked(failed.seen)).toEqual({
    list: [
      "GET /api/audit?limit=50",
      "GET /api/audit?limit=50&outcome=proposed",
    ],
    held: 1,
  });
  first.unmount();
  queryClient.clear();

  // On its way: "All" alone, the list drawn, and a choice of Outcome made
  // meanwhile.
  let answer: ((response: Response) => void) | undefined;
  const slow = stubFetch({
    [HELD_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) =>
      new URL(request.url).searchParams.get("outcome") === "proposed"
        ? json(200, { items: [UNIT_PROPOSED], next_cursor: null })
        : json(200, {
            items: [VENDOR_CREATED, UNIT_PROPOSED],
            next_cursor: null,
          }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(actionChoices()).toEqual([["All", ""]]);
  expect(screen.queryByRole("alert")).toBeNull();
  const outcome = screen.getByLabelText("Outcome") as HTMLSelectElement;
  await userEvent.selectOptions(outcome, "proposed");
  await vi.waitFor(() => expect(rowTexts()).toEqual([UNIT_ROW]));
  expect(outcome.value).toBe("proposed");

  // The reading comes: the choices are there, the Outcome is as chosen,
  // and the list was asked once for that choice.
  answer?.(json(200, { items: ["create_unit", "create_vendor"] }));
  await vi.waitFor(() => expect(actionChoices()).toHaveLength(3));
  expect(actionChoices()).toEqual([
    ["All", ""],
    ["Add a unit", "create_unit"],
    ["Add a vendor", "create_vendor"],
  ]);
  expect(outcome.value).toBe("proposed");
  expect((screen.getByLabelText("Action") as HTMLSelectElement).value).toBe("");
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(rowTexts()).toEqual([UNIT_ROW]);
  expect(asked(slow.seen)).toEqual({
    list: [
      "GET /api/audit?limit=50",
      "GET /api/audit?limit=50&outcome=proposed",
    ],
    held: 1,
  });
});
