import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema";
import { json, renderAt, stubFetch, zoneForThisTest } from "../test/helpers";
import { thingAddress } from "../things";
import { AuditLog } from "./AuditLog";
import { DownloadCsv } from "./DownloadCsv";
import { MAX_LOG_FILE_ENTRIES } from "./reportCsv";

// What the page handed over when "Download CSV" was pressed, in the place
// of a real file (docs/specs/n1-names-and-records.md): no test makes one.
const handed = vi.hoisted(() => ({
  files: [] as { name: string; bytes: Uint8Array }[],
}));
vi.mock("../download", () => ({
  saveFile: (name: string, bytes: Uint8Array) => {
    handed.files.push({ name, bytes });
  },
}));
beforeEach(() => {
  handed.files.length = 0;
});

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
  withheld: false,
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
      round_id: null,
      photograph_id: null,
      violation_id: null,
      question_id: null,
      submission_id: null,
      architectural_request_id: null,
      reserve_plan_id: null,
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
  withheld: false,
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
  ["Record a bill's due day", "record_vendor_bill_due_day"],
  ["Record a board's ratification", "record_packet_ratified"],
  ["Record a drafted board report", "log_board_report_draft"],
  ["Record a drafted questionnaire", "log_questionnaire_draft"],
  ["Record a governing document", "record_document"],
  ["Record a packet given to the board", "record_packet_given"],
  ["Record a prepared close", "log_close_preparation"],
  ["Record a vendor's insurance certificate", "record_vendor_insurance"],
  ["Record a vendor's license", "record_vendor_license"],
  ["Record a vendor's tax form", "record_vendor_tax_form"],
  ["Record an answer sheet sent", "record_answer_sheet_sent"],
  ["Record an owner's payment", "record_owner_payment"],
  ["Record the coding of an invoice email", "log_invoice_coding"],
  ["Reject a proposal", "reject_proposal"],
  ["Reverse a journal entry", "reverse_journal_entry"],
  ["Review a bank reconciliation", "review_bank_reconciliation"],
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
  expect(commands).toHaveLength(61);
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
// fails_when=a choice of Action sends its phrase or another command's name, the choices are not the 60 phrases A to Z after "All", a choice of Outcome reads as stored or sends its words, or "All" sends a value;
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
    round_id: null,
    photograph_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    reserve_plan_id: null,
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

// --- Names and records (docs/specs/n1-names-and-records.md) ---------------

type Actor = components["schemas"]["AuditActorOut"];

const DANA_ID = "01960000-0000-7000-8000-0000000000d2";
const READONLY_ID = "01960000-0000-7000-8000-0000000000d3";
const TOMAS_ID = "01960000-0000-7000-8000-0000000000d4";
const AGENT_ID = "01960000-0000-7000-8000-0000000000b1";

// The log's actors as the reading sends them: the staff by their labels,
// then the agents, then the system, which has no id.
const ACTORS: Actor[] = [
  { type: "staff", id: DANA_ID, label: "Dana Whitcombe" },
  { type: "staff", id: READONLY_ID, label: "readonly@example.com" },
  { type: "agent", id: AGENT_ID, label: "Invoice agent" },
  { type: "system", id: null, label: "system" },
];

// The two lines under the filters, word for word.
const NEVER_CHANGED =
  "Every call of a command is kept here. An entry is never changed or deleted.";
const DAYS_AND_TIMES =
  "From and To are days in UTC. A time in the table is in your own time zone, and a file holds it in UTC.";

// The thirteen columns of the log's file.
const FILE_COLUMNS = [
  "Time (UTC)",
  "Actor",
  "Actor email",
  "Action",
  "Command",
  "Outcome",
  "Association",
  "What",
  "Invoice number",
  "Amount",
  "Day",
  "Month",
  "Version",
  "Rule kind",
];

/** The name of each field of the row of the filters, in the row's order:
 * the words of its label, which stand before the field itself. */
function filterNames(): (string | null | undefined)[] {
  return [...document.querySelectorAll(".filters > label")].map(
    (label) => label.firstChild?.textContent,
  );
}

/** Put a day, or nothing, into a field of a day, as a browser's field of
 * a day hands one over: whole, or not at all. */
function setDay(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

/** The cell Actor of each row, in the rows' order. */
function actorCells(): HTMLElement[] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map(
    (row) => within(row).getAllByRole("cell")[1] as HTMLElement,
  );
}

/** What stands in the page's section, part by part, in order: each part's
 * element and class. */
function partsOfThePage(): string[] {
  const section = document.querySelector("section") as HTMLElement;
  return [...section.children].map((part) => {
    const element = part.tagName.toLowerCase();
    return part.className === "" ? element : `${element}.${part.className}`;
  });
}

/** The requests a file was asked with: those of the list that ask for the
 * most a request gives. The page's own ask for fifty. */
function fileRequests(seen: () => string[]): string[] {
  return asked(seen).list.filter((request) =>
    request.startsWith("GET /api/audit?limit=200"),
  );
}

/** Whether a request of the list asks for a file's page of entries. */
function forAFile(request: Request): boolean {
  return new URL(request.url).searchParams.get("limit") === "200";
}

/** The button that takes the log away as a file. */
function downloadButton(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Download CSV",
  }) as HTMLButtonElement;
}

/** A file's text, read from its bytes, which must be UTF-8. */
function fileText(bytes: Uint8Array): string {
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
}

/** A file's header and its rows of fields, read back from its bytes as
 * the public format note for comma-separated values reads them. */
function readFile(bytes: Uint8Array): { header: string[]; rows: string[][] } {
  const file = fileText(bytes);
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let at = 0; at < file.length; at += 1) {
    const sign = file[at];
    if (quoted) {
      if (sign === '"' && file[at + 1] === '"') {
        field += '"';
        at += 1;
      } else if (sign === '"') {
        quoted = false;
      } else {
        field += sign;
      }
    } else if (sign === '"') {
      quoted = true;
    } else if (sign === ",") {
      row.push(field);
      field = "";
    } else if (sign === "\r" && file[at + 1] === "\n") {
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
      at += 1;
    } else {
      field += sign;
    }
  }
  expect(quoted).toBe(false);
  expect([row, field]).toEqual([[], ""]);
  const [header = [], ...rest] = rows;
  for (const one of rest) {
    expect(one).toHaveLength(header.length);
  }
  return { header, rows: rest };
}

// protects=N1-27: the row of the filters holds Outcome, Action, Actor, From and To in that order; Actor holds "All" and then the actors the log's reading sent, in its order, by their labels; a choice asks the list with the actor's type and id, the system's with its type alone, a day in From or To with that day, and an emptied field with neither; the parameters stand in one order, so that a request with none of the three new filters is the request the page always sent; and the actors are asked once;
// fails_when=a filter is missing or stands elsewhere in the row, the actors are put in another order or shown by anything but their labels, a choice sends the actor's label, an id with no type or an id for the system, a day is sent under another name or still sent after its field was emptied, a text that is no day is sent, a new parameter stands before `command_name` or after `cursor`, a filter is dropped when more is loaded, or the actors are asked again when a filter changes or more is loaded;
// no_claim=the readings are stubbed, and a day is put into its field whole, as a browser's field of a day gives one; what the server keeps under each parameter is the server's tests', and the actors of the world's log the browser file's.
test("the five filters stand in one row, and an actor or a day chosen asks the list with it", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: () => json(200, { items: ACTORS }),
    "GET /api/audit": (request) =>
      new URL(request.url).searchParams.get("cursor") === null
        ? json(200, {
            items: [VENDOR_CREATED],
            next_cursor: "cursor-after-vendor",
          })
        : json(200, { items: [UNIT_PROPOSED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Added a vendor create_vendor");

  expect(filterNames()).toEqual(["Outcome", "Action", "Actor", "From", "To"]);
  const actor = screen.getByLabelText("Actor") as HTMLSelectElement;
  await vi.waitFor(() => expect(actor.options).toHaveLength(5));
  expect(optionTexts("Actor")).toEqual([
    "All",
    "Dana Whitcombe",
    "readonly@example.com",
    "Invoice agent",
    "system",
  ]);
  const from = screen.getByLabelText("From") as HTMLInputElement;
  const to = screen.getByLabelText("To") as HTMLInputElement;
  expect([from.type, to.type]).toEqual(["date", "date"]);
  expect([from.value, to.value]).toEqual(["", ""]);

  const choose = (name: string) =>
    user.selectOptions(actor, within(actor).getByRole("option", { name }));
  const requests = (count: number) =>
    vi.waitFor(() => expect(asked(seen).list).toHaveLength(count));

  // An actor: a staff member and an agent by type and id, the system by
  // its type alone, and "All" by nothing.
  await choose("Dana Whitcombe");
  await requests(2);
  await choose("system");
  await requests(3);
  await choose("Invoice agent");
  await requests(4);
  await choose("All");
  await requests(5);

  // A day in From, one in To, and each field emptied again.
  setDay("From", "2026-11-01");
  await requests(6);
  setDay("To", "2026-11-30");
  await requests(7);
  setDay("From", "");
  await requests(8);
  setDay("To", "");
  await requests(9);

  // A text that is no day, as a year of five digits is none, is not sent:
  // the field holds it and the list is not asked.
  setDay("From", "12026-01-01");
  expect(from.value).toBe("12026-01-01");
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(asked(seen).list).toHaveLength(9);
  setDay("From", "");

  // All five at once, and then more loaded under them.
  await user.selectOptions(screen.getByLabelText("Outcome"), "executed");
  await requests(10);
  await user.selectOptions(screen.getByLabelText("Action"), "create_vendor");
  await requests(11);
  await choose("Dana Whitcombe");
  await requests(12);
  setDay("From", "2026-11-01");
  await requests(13);
  setDay("To", "2026-11-30");
  await requests(14);
  await findCell("Added a vendor create_vendor");
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await requests(15);
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));

  const dana = `actor_type=staff&actor_id=${DANA_ID}`;
  const all = `GET /api/audit?limit=50&outcome=executed&command_name=create_vendor&${dana}&from_day=2026-11-01&to_day=2026-11-30`;
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    `GET /api/audit?limit=50&${dana}`,
    "GET /api/audit?limit=50&actor_type=system",
    `GET /api/audit?limit=50&actor_type=agent&actor_id=${AGENT_ID}`,
    // "All" again: the request the page always sent.
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&from_day=2026-11-01",
    "GET /api/audit?limit=50&from_day=2026-11-01&to_day=2026-11-30",
    "GET /api/audit?limit=50&to_day=2026-11-30",
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&outcome=executed",
    "GET /api/audit?limit=50&outcome=executed&command_name=create_vendor",
    `GET /api/audit?limit=50&outcome=executed&command_name=create_vendor&${dana}`,
    `GET /api/audit?limit=50&outcome=executed&command_name=create_vendor&${dana}&from_day=2026-11-01`,
    all,
    `${all}&cursor=cursor-after-vendor`,
  ]);
  // The actors and the commands were each asked once, whatever was chosen
  // and loaded, and the choices stayed.
  expect(actorsAsked(seen)).toBe(1);
  expect(asked(seen).held).toBe(1);
  expect(actor.options).toHaveLength(5);
});

// protects=N1-27: the log works without the reading of its actors: answered 500, the filter Actor holds "All" alone, nothing is said of it, the list is drawn and the other filters ask as they did;
// fails_when=a failed reading of the log's actors is shown as a failed log or as an alert of its own, hides the table, leaves the filter with a choice, or is asked a second time; or the list waits for it;
// no_claim=the answer is stubbed, a 500; a reading that fails on a real server is not tried, and the reading on its way is the same state of the page, which the filter Action's own test holds for the commands.
test("with the log's actors not read, Actor holds All alone and the log is drawn", async () => {
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: () => json(500, { detail: "Server error" }),
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await vi.waitFor(() => expect(actorsAsked(seen)).toBe(1));
  // Long enough for the failed reading to have been drawn, had it been.
  await new Promise((resolve) => setTimeout(resolve, 25));

  expect(optionTexts("Actor")).toEqual(["All"]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(document.body.textContent).not.toContain("Could not load");
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  // The filter Action has its choices all the same.
  await vi.waitFor(() =>
    expect(optionTexts("Action")).toHaveLength(ACTIONS.length + 1),
  );

  await userEvent.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(asked(seen).list).toHaveLength(2));
  expect(asked(seen).list).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&outcome=proposed",
  ]);
  expect(actorsAsked(seen)).toBe(1);
});

// protects=N1-28: the row of the filters follows the page's title directly, as on `main`, and the two lines follow that row, in their order and word for word, whatever the list holds: with entries, with none, while it loads and when it failed; with entries the row of the button follows the two lines and the table's card follows that row;
// fails_when=a line is put between the title and the filters, a line is dropped, reworded or put after the other, the lines are drawn only once the list has come, the row of the button stands above the lines or under the table, or the row of the button is drawn while the list loads, when it failed or with no entry;
// no_claim=the four states are stubbed. What the style sheet makes of `h1 + .filters` is the style sheet's test's, and the real page's order the browser file's.
test("the filters follow the title, and the two lines follow the filters whatever the list holds", async () => {
  const { queryClient } = await import("../api/client");
  const lines = () =>
    [...document.querySelectorAll("p.log-note")].map(
      (line) => line.textContent,
    );
  const afterTheTitle = () =>
    screen.getByRole("heading", { level: 1, name: "Audit log" })
      .nextElementSibling?.className;
  const HEAD = ["h1", "div.filters", "p.log-note", "p.log-note"];

  // With entries: then the row of the button, then the table's card.
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  const withEntries = renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  expect(afterTheTitle()).toBe("filters");
  expect(lines()).toEqual([NEVER_CHANGED, DAYS_AND_TIMES]);
  expect(partsOfThePage()).toEqual([
    ...HEAD,
    "div.table-tools",
    "div.table-card",
  ]);
  withEntries.unmount();
  queryClient.clear();

  // With no entry: the lines, the words for an empty log, and no button.
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(200, { items: [], next_cursor: null }),
  });
  const empty = renderAt("/audit", <AuditLog />);
  await screen.findByText("No activity yet");
  expect(afterTheTitle()).toBe("filters");
  expect(lines()).toEqual([NEVER_CHANGED, DAYS_AND_TIMES]);
  expect(partsOfThePage()).toEqual([...HEAD, "p.status"]);
  expect(screen.queryByRole("button", { name: "Download CSV" })).toBeNull();
  empty.unmount();
  queryClient.clear();

  // While the list loads: the lines are there before the list is.
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => new Promise<Response>(() => {}),
  });
  const loading = renderAt("/audit", <AuditLog />);
  expect(screen.getByText("Loading activity…")).toBeTruthy();
  expect(afterTheTitle()).toBe("filters");
  expect(lines()).toEqual([NEVER_CHANGED, DAYS_AND_TIMES]);
  expect(partsOfThePage()).toEqual([...HEAD, "p.status"]);
  expect(screen.queryByRole("button", { name: "Download CSV" })).toBeNull();
  loading.unmount();
  queryClient.clear();

  // When it failed: the lines, and the failure after them.
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(500, { detail: "Server error" }),
  });
  renderAt("/audit", <AuditLog />);
  await screen.findByRole("alert");
  expect(afterTheTitle()).toBe("filters");
  expect(lines()).toEqual([NEVER_CHANGED, DAYS_AND_TIMES]);
  expect(partsOfThePage()).toEqual([...HEAD, "p.error"]);
  expect(screen.queryByRole("button", { name: "Download CSV" })).toBeNull();
});

// protects=N1-29: the cell Actor of a staff member who has a name holds the label and, under it, the email address in a `span.actor-email`; a person with no name, whose label is the address, is shown by it once; an agent, the system and an entry that holds no address at all read as they read; two people whose names look alike read apart by their addresses; and an address is shown as text;
// fails_when=the address is left out of the cell of a person with a name, is drawn a second time under the label of a person with no name, is drawn for an agent or the system, stands outside `span.actor-email` or in another cell, the label is taken from the address, or an address that holds markup is set as markup;
// no_claim=the entries are stubbed, the one with a look-alike letter among them; that the server sends an address for a staff member and for no other actor is the server's tests'. How the second line looks, small and quiet, is the style sheet's test's and the photographs'.
test("a named person's row holds the address under the name, and every other actor reads on one line", async () => {
  const named = entry({
    id: "01960000-0000-7000-8000-00000000e401",
    actor_id: DANA_ID,
    actor_label: "Dana Whitcombe",
    actor_email: "manager1@example.com",
  });
  const unnamed = entry({
    id: "01960000-0000-7000-8000-00000000e402",
    actor_id: READONLY_ID,
    actor_label: "readonly@example.com",
    actor_email: "readonly@example.com",
  });
  const agent: AuditEntry = {
    ...UNIT_PROPOSED,
    id: "01960000-0000-7000-8000-00000000e403",
    actor_email: null,
  };
  const system = entry({
    id: "01960000-0000-7000-8000-00000000e404",
    actor_type: "system",
    actor_id: null,
    actor_label: "system",
    actor_email: null,
  });
  // An entry as every test wrote one before this piece: no address at all.
  const before = VENDOR_CREATED;
  expect("actor_email" in before).toBe(false);
  // The same name to the eye, its first "a" a letter of another script.
  const alikeLabel = `D${String.fromCodePoint(0x430)}na Whitcombe`;
  const alike = entry({
    id: "01960000-0000-7000-8000-00000000e405",
    actor_id: TOMAS_ID,
    actor_label: alikeLabel,
    actor_email: "manager2@example.com",
  });
  const marked = entry({
    id: "01960000-0000-7000-8000-00000000e406",
    actor_label: "Pat <i>Lee</i>",
    actor_email: "<b>pat</b>@example.com",
  });
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, {
        items: [named, unnamed, agent, system, before, alike, marked],
        next_cursor: null,
      }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Add a unit create_unit");

  const cells = actorCells();
  expect(cells).toHaveLength(7);
  const [
    namedCell,
    unnamedCell,
    agentCell,
    systemCell,
    beforeCell,
    alikeCell,
    markedCell,
  ] = cells;
  const under = (cell: HTMLElement | undefined) =>
    cell?.querySelector("span.actor-email")?.textContent;

  // A person with a name: the label first, as text, then the address in
  // its own element, the cell's one child.
  expect(namedCell?.firstChild?.textContent).toBe("Dana Whitcombe");
  expect(under(namedCell)).toBe("manager1@example.com");
  expect(namedCell?.children).toHaveLength(1);
  expect(namedCell?.textContent).toBe("Dana Whitcombe manager1@example.com");

  // A person with no name: the address once, and no second line.
  expect(unnamedCell?.textContent).toBe("readonly@example.com");
  expect(unnamedCell?.children).toHaveLength(0);

  // An agent, the system, and an entry with no address at all: the label
  // alone, as they read before.
  expect(agentCell?.textContent).toBe("Intake Agent");
  expect(systemCell?.textContent).toBe("system");
  expect(beforeCell?.textContent).toBe("admin@alder.example.com");
  for (const cell of [agentCell, systemCell, beforeCell]) {
    expect(cell?.children).toHaveLength(0);
  }

  // Two labels alike to the eye are two texts, and read apart by the
  // addresses under them.
  expect(alikeCell?.firstChild?.textContent).toBe(alikeLabel);
  expect(alikeLabel).not.toBe("Dana Whitcombe");
  expect(alikeLabel).toHaveLength("Dana Whitcombe".length);
  expect(under(alikeCell)).toBe("manager2@example.com");
  expect(under(alikeCell)).not.toBe(under(namedCell));

  // A label and an address that hold markup are shown as their characters.
  expect(markedCell?.textContent).toBe("Pat <i>Lee</i> <b>pat</b>@example.com");
  expect(under(markedCell)).toBe("<b>pat</b>@example.com");
  expect(markedCell?.querySelector("b, i")).toBeNull();

  // Three addresses on the page, each in the cell Actor of its row.
  const addresses = [...document.querySelectorAll("span.actor-email")];
  expect(addresses).toHaveLength(3);
  for (const address of addresses) {
    expect(cells).toContain(address.parentElement);
  }
});

// protects=N1-42: where the answers hold a name, the Audit log shows it: the column Actor by the entry's label, with the address under it, and the column What for a thing whose name is a person's by that label; and an entry that set a name reads the person's address and the name the call set;
// fails_when=the page shows the actor's address where the label stands, puts a label together itself, drops the name a thing holds, or leaves `name_set` out of the words of an entry of `set_staff_name`;
// no_claim=the entries are stubbed. That the server sends the label under these names is the server's tests', and the same for the other pages their own tests'.
test("the columns Actor and What show a person by the label the answer holds", async () => {
  const assigned = entry({
    id: "01960000-0000-7000-8000-00000000e411",
    actor_label: "Morgan Ellery",
    actor_email: "admin@example.com",
    command_name: "assign_staff",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    thing: thing("named", { name: "Dana Whitcombe" }),
  });
  const renamed = entry({
    id: "01960000-0000-7000-8000-00000000e412",
    actor_type: "system",
    actor_id: null,
    actor_label: "system",
    actor_email: null,
    command_name: "set_staff_name",
    thing: thing("named", {
      name: "manager1@example.com",
      name_set: "Dana Whitcombe",
    }),
  });
  const removed = entry({
    id: "01960000-0000-7000-8000-00000000e413",
    actor_label: "Morgan Ellery",
    actor_email: "admin@example.com",
    command_name: "set_staff_name",
    thing: thing("named", { name: "manager1@example.com", name_set: null }),
  });
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () =>
      json(200, { items: [assigned, renamed, removed], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell("Assigned a staff member to an association assign_staff");

  expect(rowTexts().map((row) => row.slice(1, 4))).toEqual([
    [
      "Morgan Ellery admin@example.com",
      "Assigned a staff member to an association assign_staff",
      "Dana Whitcombe",
    ],
    [
      "system",
      "Changed a staff member's name set_staff_name",
      "manager1@example.com · Dana Whitcombe",
    ],
    [
      "Morgan Ellery admin@example.com",
      "Changed a staff member's name set_staff_name",
      "manager1@example.com",
    ],
  ]);
  // None of the three things has a page of its own: a person is one row
  // among many on the Staff page.
  expect(screen.queryAllByRole("link")).toHaveLength(0);
});

// Five entries of five kinds, newest first, as a file's test needs them: a
// person with a name, a person with none, an agent, the system, and a call
// that was refused and names nothing.
const FILE_ENTRIES: AuditEntry[] = [
  entry({
    id: "01960000-0000-7000-8000-00000000e501",
    occurred_at: "2026-12-01T17:03:11.482913Z",
    actor_id: DANA_ID,
    actor_label: "Dana Whitcombe",
    actor_email: "manager1@example.com",
    command_name: "approve_proposal",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    thing: thing("bill", {
      command_name: "record_vendor_invoice",
      name: "Gonzalez, King and Dodson",
      invoice_number: "DEMO-0001",
      amount_cents: 125_000,
    }),
  }),
  entry({
    id: "01960000-0000-7000-8000-00000000e502",
    occurred_at: "2026-12-01T17:03:10.000001Z",
    actor_id: READONLY_ID,
    actor_label: "readonly@example.com",
    actor_email: "readonly@example.com",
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
  }),
  {
    ...UNIT_PROPOSED,
    id: "01960000-0000-7000-8000-00000000e503",
    actor_email: null,
  },
  entry({
    id: "01960000-0000-7000-8000-00000000e504",
    occurred_at: "2026-11-30T23:59:59.999999Z",
    actor_type: "system",
    actor_id: null,
    actor_label: "system",
    actor_email: null,
    command_name: "post_journal_entry",
    thing: thing("entry", { name: "Accrual", day: "2025-01-31" }),
  }),
  entry({
    id: "01960000-0000-7000-8000-00000000e505",
    occurred_at: "2026-11-30T08:00:00.000000Z",
    actor_id: DANA_ID,
    actor_label: "Dana Whitcombe",
    actor_email: "manager1@example.com",
    command_name: "update_vendor",
    outcome: "rejected_invalid",
    error_code: "validation_error",
    thing: null,
  }),
];

/** The five entries, answered two, two and one by the cursor, whatever a
 * request's other parameters are. */
function twoTwoAndOne(request: Request): Response {
  const cursor = new URL(request.url).searchParams.get("cursor");
  if (cursor === null) {
    return json(200, {
      items: FILE_ENTRIES.slice(0, 2),
      next_cursor: "after-two",
    });
  }
  if (cursor === "after-two") {
    return json(200, {
      items: FILE_ENTRIES.slice(2, 4),
      next_cursor: "after-four",
    });
  }
  return json(200, { items: FILE_ENTRIES.slice(4), next_cursor: null });
}

// protects=N1-30: the file equals the list: a press on "Download CSV" asks the list's own reading with the most a request gives, page after page by the cursor, each request sent when the one before was answered, and hands over one file whose header is the thirteen columns and whose rows are, entry for entry and in order, the rows the page lists when everything is loaded, also when the page itself has loaded only its first page;
// fails_when=the file is made of the rows the page has loaded, the requests of a file ask for fifty or are sent at once and not one after another, a page of the answers is left out or written twice, the rows are put in another order, as by the actor, a column is left out or added, as the actor's email, a field is not the text of the page's cell, the address of a person with no name is left empty, or a second press makes another file than the first;
// no_claim=the answers are stubbed: five entries of five kinds, by the cursor. The page's rows are read from what the page drew, so a wrong word of the page would be a wrong word of the file too: the page's own words are held by its other tests. The world's log and its bytes are the browser file's.
test("a file holds every entry the list has, entry for entry as the page lists them", async () => {
  // A request of a file is answered only when the test says so.
  const waiting: (() => void)[] = [];
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) =>
      forAFile(request)
        ? new Promise<Response>((resolve) => {
            waiting.push(() => resolve(twoTwoAndOne(request)));
          })
        : twoTwoAndOne(request),
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Approved a proposal approve_proposal");
  expect(rowTexts()).toHaveLength(2);

  // The page holds two rows of the five. A press asks for all of them,
  // one request after another.
  await user.click(downloadButton());
  for (const sent of [1, 2, 3]) {
    await vi.waitFor(() => expect(waiting).toHaveLength(sent));
    // Long enough for the next request to have been sent, had it been.
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(fileRequests(seen)).toHaveLength(sent);
    expect(handed.files).toHaveLength(0);
    waiting[sent - 1]?.();
  }
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  expect(fileRequests(seen)).toEqual([
    "GET /api/audit?limit=200",
    "GET /api/audit?limit=200&cursor=after-two",
    "GET /api/audit?limit=200&cursor=after-four",
  ]);
  expect(handed.files[0]?.name).toBe("audit-log.csv");
  // The press changed nothing else: the page still lists its two rows.
  expect(rowTexts()).toHaveLength(2);
  const first = readFile(handed.files[0]?.bytes as Uint8Array);
  expect(first.header).toEqual(FILE_COLUMNS);
  expect(first.rows).toHaveLength(5);

  // Everything loaded: five rows. The file's rows are those rows.
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await findCell("Add a unit create_unit");
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await findCell("Change a vendor update_vendor");
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  const [, ...pageRows] = screen.getAllByRole("row");
  expect(pageRows).toHaveLength(5);
  for (const [place, line] of first.rows.entries()) {
    const [time, actor, action, what, outcome, association] = within(
      pageRows[place] as HTMLElement,
    ).getAllByRole("cell");
    const given = FILE_ENTRIES[place] as AuditEntry;
    // The time is the text the page shows over a time.
    expect(line[0], given.id).toBe(
      time?.querySelector("time")?.getAttribute("title"),
    );
    expect(line[0], given.id).toMatch(
      /^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC$/,
    );
    // The actor's label, and the address: the text under the label, the
    // label itself for a person with no name, and nothing for an agent
    // and for the system.
    expect(line[1], given.id).toBe(actor?.firstChild?.textContent);
    const under = actor?.querySelector("span.actor-email")?.textContent;
    expect(line[2], given.id).toBe(
      under ?? (given.actor_type === "staff" ? actor?.textContent : ""),
    );
    // The phrase, the name as stored, the outcome's words, the association.
    expect(line[3], given.id).toBe(
      action?.querySelector("span.command-phrase")?.textContent,
    );
    expect(line[4], given.id).toBe(
      action?.querySelector("span.command-name")?.textContent,
    );
    expect(line[5], given.id).toBe(outcome?.textContent);
    expect(line[6], given.id).toBe(association?.textContent);
    // The thing's names are the first of the words of What, and its other
    // values stand each in a column of its own, as the thing holds them.
    expect(what?.textContent?.startsWith(line[7] ?? "?"), given.id).toBe(true);
  }
  expect(first.rows.map((line) => line.slice(7))).toEqual([
    [
      "Record a bill · Gonzalez, King and Dodson",
      "DEMO-0001",
      "1250.00",
      "",
      "",
      "",
      "",
    ],
    ["", "", "", "", "2025-02", "3", ""],
    ["Home 101", "", "", "", "", "", ""],
    ["Accrual", "", "", "2025-01-31", "", "", ""],
    ["", "", "", "", "", "", ""],
  ]);
  expect(first.rows.map((line) => line.slice(1, 3))).toEqual([
    ["Dana Whitcombe", "manager1@example.com"],
    ["readonly@example.com", "readonly@example.com"],
    ["Intake Agent", ""],
    ["system", ""],
    ["Dana Whitcombe", "manager1@example.com"],
  ]);

  // A second press, with everything loaded, makes the same file.
  await user.click(downloadButton());
  for (const sent of [4, 5, 6]) {
    await vi.waitFor(() => expect(waiting).toHaveLength(sent));
    waiting[sent - 1]?.();
  }
  await vi.waitFor(() => expect(handed.files).toHaveLength(2));
  expect(fileText(handed.files[1]?.bytes as Uint8Array)).toBe(
    fileText(handed.files[0]?.bytes as Uint8Array),
  );
  expect(fileRequests(seen)).toHaveLength(6);
});

/** Two hundred entries as the text of one answer, with a cursor or with
 * none: the most a request of a file is given. */
function fullAnswer(nextCursor: string | null): string {
  const items = Array.from({ length: 200 }, (_, place) =>
    entry({
      id: `01960000-0000-7000-8000-0000000${String(10_000 + place)}`,
      payload: {},
      thing: null,
    }),
  );
  return JSON.stringify({ items, next_cursor: nextCursor });
}

/** An answer of 200 whose body is a text made once. */
function answered(body: string): Response {
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

// protects=N1-32: a file holds at most 10,000 entries, a whole number of requests of 200: where the filters select more, the page asks fifty times and no more, hands nothing over and says so, with the number in its words; and where the fiftieth answer holds no cursor, a file of 10,000 rows is handed over;
// fails_when=the page goes on asking past the fiftieth request, hands over a file of the first 10,000 entries when more are selected, says nothing or says that the file could not be made, writes another number than the constant's, or refuses a log of exactly 10,000 entries;
// no_claim=the answers are stubbed, the same 200 entries each time: that the server gives at most 200 for a request and a cursor while more are left is the server's tests'. How long fifty requests take on a real log is the build's measurement and no test's.
test("past 10,000 entries no file is made and the page says so, and exactly 10,000 are handed over", {
  // A hundred requests of 200 entries each: more than a test's five seconds
  // on a busy machine.
  timeout: 60_000,
}, async () => {
  expect(MAX_LOG_FILE_ENTRIES).toBe(10_000);
  expect(MAX_LOG_FILE_ENTRIES % 200).toBe(0);
  const withMore = fullAnswer("more");
  const theLast = fullAnswer(null);
  // Which request of a press is answered with no cursor: none, at first.
  let last = Number.POSITIVE_INFINITY;
  let ofThisPress = 0;
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) => {
      if (!forAFile(request)) {
        return json(200, { items: [VENDOR_CREATED], next_cursor: null });
      }
      ofThisPress += 1;
      return answered(ofThisPress === last ? theLast : withMore);
    },
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Added a vendor create_vendor");

  // More than the limit: fifty requests, the line, and no file.
  await user.click(downloadButton());
  const alert = await screen.findByRole("alert", {}, { timeout: 20_000 });
  expect(alert.textContent).toBe(
    "These filters select more than 10,000 entries, and a file holds no more. Choose an actor or days, and download again.",
  );
  expect(alert.closest("div.table-tools")).not.toBeNull();
  // Long enough for a fifty-first request to have been sent, had it been.
  await new Promise((resolve) => setTimeout(resolve, 50));
  expect(fileRequests(seen)).toHaveLength(50);
  expect(fileRequests(seen)[0]).toBe("GET /api/audit?limit=200");
  expect(new Set(fileRequests(seen).slice(1))).toEqual(
    new Set(["GET /api/audit?limit=200&cursor=more"]),
  );
  expect(handed.files).toHaveLength(0);
  expect(screen.queryByText("Making the file…")).toBeNull();
  // The button can be pressed again.
  expect(downloadButton().disabled).toBe(false);

  // Exactly the limit: the fiftieth answer holds no cursor, and the file
  // holds its 10,000 rows.
  last = 50;
  ofThisPress = 0;
  await user.click(downloadButton());
  await vi.waitFor(() => expect(handed.files).toHaveLength(1), {
    timeout: 20_000,
  });
  expect(fileRequests(seen)).toHaveLength(100);
  expect(screen.queryByRole("alert")).toBeNull();
  const file = fileText(handed.files[0]?.bytes as Uint8Array);
  // A header and 10,000 rows, each ended by a line end.
  expect(file.split("\r\n")).toHaveLength(10_002);
  expect(file.endsWith("\r\n")).toBe(true);
  expect(downloadButton().disabled).toBe(false);
});

// protects=N1-32: while the entries are asked for the button is disabled and the row says that the file is being made; where a request fails, and where an entry holds a time that is no time, the row says in `b1`'s words that the file could not be made and nothing is handed over; and after each ending the button can be pressed again;
// fails_when=the button can be pressed while a file is being made, the row says nothing meanwhile, a failed request or a time that is no time is skipped and a file handed over without it, the failure is said in other words than `DownloadCsv`'s, the line of a failure stays after a file was made, or the button stays disabled after a failure;
// no_claim=the answers are stubbed: a second request answered 500, and one entry whose time is the word "yesterday". A writer that refuses a cell, as a day of another form, takes the same way through the page and is not tried here; `csv.ts` has its own tests.
test("a file that cannot be made is said so, in the words of a table's file, and the button is there again", async () => {
  // What the next press of a file is answered with.
  let answers: ((request: Request) => Response | Promise<Response>)[] = [];
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) => {
      if (!forAFile(request)) {
        return json(200, { items: [VENDOR_CREATED], next_cursor: null });
      }
      const answer = answers.shift();
      if (answer === undefined) {
        throw new Error("a request of a file the test did not expect");
      }
      return answer(request);
    },
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Added a vendor create_vendor");
  expect(screen.queryByText("Making the file…")).toBeNull();

  // The second request fails. While the first is out: the button is
  // disabled and the row says what it does.
  let release: (() => void) | undefined;
  answers = [
    () =>
      new Promise<Response>((resolve) => {
        release = () =>
          resolve(json(200, { items: [VENDOR_CREATED], next_cursor: "more" }));
      }),
    () => json(500, { detail: "Server error" }),
  ];
  await user.click(downloadButton());
  await vi.waitFor(() => expect(release).toBeDefined());
  expect(downloadButton().disabled).toBe(true);
  const making = screen.getByText("Making the file…");
  expect(making.closest("div.table-tools")).not.toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  release?.();
  const failed = await screen.findByRole("alert");
  expect(failed.textContent).toBe("Could not make the file.");
  expect(failed.closest("div.table-tools")).not.toBeNull();
  expect(screen.queryByText("Making the file…")).toBeNull();
  expect(handed.files).toHaveLength(0);
  expect(fileRequests(seen)).toEqual([
    "GET /api/audit?limit=200",
    "GET /api/audit?limit=200&cursor=more",
  ]);
  expect(downloadButton().disabled).toBe(false);

  // An entry whose time is no time: the same words, and nothing handed
  // over.
  answers = [
    () =>
      json(200, {
        items: [
          VENDOR_CREATED,
          entry({
            id: "01960000-0000-7000-8000-00000000e601",
            occurred_at: "yesterday",
          }),
        ],
        next_cursor: null,
      }),
  ];
  await user.click(downloadButton());
  await vi.waitFor(() => expect(fileRequests(seen)).toHaveLength(3));
  await vi.waitFor(() => expect(downloadButton().disabled).toBe(false));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not make the file.",
  );
  expect(handed.files).toHaveLength(0);

  // The words are those of the button of a table's file.
  const other = renderAt(
    "/",
    <DownloadCsv
      name="a-table.csv"
      table={() => {
        throw new RangeError("a cell the writer refuses");
      }}
    />,
  );
  await user.click(within(other.container).getByRole("button"));
  expect(within(other.container).getByRole("alert").textContent).toBe(
    "Could not make the file.",
  );
  other.unmount();

  // A press that ends well: one file, and the line of the failure is gone.
  answers = [() => json(200, { items: [VENDOR_CREATED], next_cursor: null })];
  await user.click(downloadButton());
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText("Making the file…")).toBeNull();
  expect(downloadButton().disabled).toBe(false);
  expect(readFile(handed.files[0]?.bytes as Uint8Array).rows).toHaveLength(1);
});

// protects=N1-32: nothing is sent after the page is left: where a person leaves while the entries are asked for, the request that is out is the last, and no file is handed over;
// fails_when=the requests go on after the page is taken away, as when the next page is asked for whatever became of the page, or a file is handed over to a person who has left;
// no_claim=the page is taken away by the test, as a route that changes takes it away, while the second request is out; the answer comes after that, with a cursor. A browser that is closed is not tried.
test("a file's requests stop when the page is left, and nothing is handed over", async () => {
  let answerSecond: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": (request) => {
      const query = new URL(request.url).searchParams;
      if (!forAFile(request)) {
        return json(200, { items: [VENDOR_CREATED], next_cursor: null });
      }
      if (query.get("cursor") === null) {
        return json(200, { items: [VENDOR_CREATED], next_cursor: "second" });
      }
      return new Promise<Response>((resolve) => {
        answerSecond = resolve;
      });
    },
  });
  const page = renderAt("/audit", <AuditLog />);
  await findCell("Added a vendor create_vendor");
  await userEvent.click(downloadButton());
  await vi.waitFor(() => expect(answerSecond).toBeDefined());
  expect(fileRequests(seen)).toHaveLength(2);

  // The page is left; then the request that was out is answered, with a
  // cursor to a third page.
  page.unmount();
  answerSecond?.(json(200, { items: [UNIT_PROPOSED], next_cursor: "third" }));
  // Long enough for a third request and a file, had either been made.
  await new Promise((resolve) => setTimeout(resolve, 50));
  expect(fileRequests(seen)).toEqual([
    "GET /api/audit?limit=200",
    "GET /api/audit?limit=200&cursor=second",
  ]);
  expect(handed.files).toHaveLength(0);
});

// protects=N1-33: a file holds no payload, no id, no proposal, no target and no error's detail; its row is `div.table-tools`, with the words of `DownloadCsv`'s button; a press sends nothing but GETs of the list; and its name is `audit-log.csv`, with the days of the filters in it where they are set;
// fails_when=the payload or a value of it is written into a column, an id of the entry, of its actor, of its association, of its proposal or of its thing's target is in the bytes, an error's code or detail is, the button reads other words than a table's button, a press posts something or asks another reading, or the name holds no day, the wrong day or a day of today;
// no_claim=the entry is stubbed, with a payload that holds the word `quokka`. That taking a file writes no row and no audit entry on the server follows from the requests being GETs of a reading the server's tests hold to read; no server is asked here.
test("a file holds no payload and no id, is named by the filters' days, and a press asks nothing but the list", async () => {
  const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000c9";
  const refused = entry({
    id: "01960000-0000-7000-8000-00000000e701",
    actor_id: DANA_ID,
    actor_label: "Dana Whitcombe",
    actor_email: "manager1@example.com",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    command_name: "update_vendor",
    payload: { memo: "quokka", vendor_id: VENDOR_ID },
    outcome: "failed",
    proposal_id: PROPOSAL_ID,
    error_code: "wombat_code",
    error_detail: "numbat detail",
    thing: thing("named", {
      name: "Green Lawn Co",
      target: shownAt("vendor", { vendor_id: VENDOR_ID }),
    }),
  });
  const { seen, calls } = stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(200, { items: [refused], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await findCell("Change a vendor update_vendor");

  // The row and its button: the class and the words of a table's button.
  const button = downloadButton();
  expect(button.parentElement?.className).toBe("table-tools");
  const other = renderAt(
    "/",
    <DownloadCsv
      name="a-table.csv"
      table={() => ({ columns: [], rows: [] })}
    />,
  );
  const theirs = within(other.container).getByRole("button");
  expect(button.textContent).toBe(theirs.textContent);
  expect(theirs.parentElement?.className).toBe("table-tools");
  other.unmount();

  // A press: GETs of the list and nothing else.
  const before = seen().length;
  await user.click(button);
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  expect(seen().slice(before)).toEqual(["GET /api/audit?limit=200"]);
  expect(calls.slice(before).map((request) => request.method)).toEqual(["GET"]);
  expect(handed.files[0]?.name).toBe("audit-log.csv");

  // What the file holds, and what it does not.
  const text = fileText(handed.files[0]?.bytes as Uint8Array);
  const { header, rows } = readFile(handed.files[0]?.bytes as Uint8Array);
  expect(header).toEqual(FILE_COLUMNS);
  expect(rows).toEqual([
    [
      "2026-12-01 17:03:11 UTC",
      "Dana Whitcombe",
      "manager1@example.com",
      "Change a vendor",
      "update_vendor",
      "Failed",
      "Abbott Townhomes",
      "Green Lawn Co",
      "",
      "",
      "",
      "",
      "",
      "",
    ],
  ]);
  for (const absent of [
    "quokka",
    "memo",
    "payload",
    "wombat",
    "numbat",
    refused.id,
    DANA_ID,
    ASSOCIATION_ID,
    PROPOSAL_ID,
    VENDOR_ID,
    "01960000",
  ]) {
    expect(text.includes(absent), absent).toBe(false);
  }

  // The name, by the days the filters hold: a first day, both, and a last
  // day alone.
  setDay("From", "2026-11-01");
  await vi.waitFor(() =>
    expect(asked(seen).list.at(-1)).toBe(
      "GET /api/audit?limit=50&from_day=2026-11-01",
    ),
  );
  await findCell("Change a vendor update_vendor");
  await user.click(downloadButton());
  await vi.waitFor(() => expect(handed.files).toHaveLength(2));
  setDay("To", "2026-11-30");
  await vi.waitFor(() =>
    expect(asked(seen).list.at(-1)).toBe(
      "GET /api/audit?limit=50&from_day=2026-11-01&to_day=2026-11-30",
    ),
  );
  await findCell("Change a vendor update_vendor");
  await user.click(downloadButton());
  await vi.waitFor(() => expect(handed.files).toHaveLength(3));
  setDay("From", "");
  await vi.waitFor(() =>
    expect(asked(seen).list.at(-1)).toBe(
      "GET /api/audit?limit=50&to_day=2026-11-30",
    ),
  );
  await findCell("Change a vendor update_vendor");
  await user.click(downloadButton());
  await vi.waitFor(() => expect(handed.files).toHaveLength(4));
  expect(handed.files.map((file) => file.name)).toEqual([
    "audit-log.csv",
    "audit-log-from-2026-11-01.csv",
    "audit-log-2026-11-01-to-2026-11-30.csv",
    "audit-log-to-2026-11-30.csv",
  ]);
  // Each file was asked for with the filters as they stood.
  expect(fileRequests(seen)).toEqual([
    "GET /api/audit?limit=200",
    "GET /api/audit?limit=200&from_day=2026-11-01",
    "GET /api/audit?limit=200&from_day=2026-11-01&to_day=2026-11-30",
    "GET /api/audit?limit=200&to_day=2026-11-30",
  ]);
});

// protects=criterion 16 of docs/specs/m4-8-architectural-request-agent.md: the page shows the entry of an architectural request's reading, and nothing of what the reading quotes or of the markup in it, though the entry's payload holds each quotation;
// fails_when=a quotation of the payload stands in the page's text or in an attribute, its markup is drawn as an element, or the entry is left out or under another phrase;
// no_claim=the entry is stubbed. The payload keeps the quotations, as every command's keeps what it was sent; a person who asks the server for the list, and not the page, reads them there.
test("the entry of an architectural request's reading shows no quotation", async () => {
  const quotation = (word: string) =>
    `The committee shall decide <b>${word}</b> within sixty (60) days.`;
  const source = (word: string) => ({
    document_id: "01960000-0000-7000-8000-0000000000d1",
    section_number: "7.1",
    quotation: quotation(word),
  });
  const words = ["quokka", "numbat", "bilby", "potoroo"];
  const [limit = "", silence = "", asked = "", upkeep = ""] = words;
  const read: AuditEntry = {
    ...VENDOR_CREATED,
    command_name: "log_architectural_reading",
    payload: {
      outcome: "read",
      limit: { source: source(limit), days: 60, withheld: null },
      silence: { source: source(silence), means: "approved" },
      asked: [{ source: source(asked), things: ["drawings"] }],
      upkeep: { source: source(upkeep), who: "association" },
    },
    thing: null,
  };
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(200, { items: [read], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  const cell = await findCell(
    "Recorded the reading of an architectural request log_architectural_reading",
  );
  expect(cell).toBeTruthy();
  const drawn = document.body.innerHTML;
  for (const word of [...words, "sixty (60) days"]) {
    expect(JSON.stringify(read.payload)).toContain(word);
    expect(drawn).not.toContain(word);
  }
  expect(document.body.querySelector("b")).toBeNull();
});

// protects=criterion 20 of docs/specs/v3-insurance-required.md: the log reads the two commands by their phrases, names the vendor whose certificate was recorded, as a link to its page, and names no thing for what the company requires; a try that was refused says that nothing was set;
// fails_when=a phrase differs from the spec's, the vendor is missing or is no link, a requirement names a thing, or a refused try reads as done;
// no_claim=the entries are stubbed. That the server names the vendor and nothing else is the server's test's.
test("the two commands of a vendor's insurance read as their phrases", async () => {
  const items = [
    entry({
      id: "01960000-0000-7000-8000-00000000e301",
      command_name: "record_insurance_certificate",
      thing: thing("named", {
        name: "Harris Group",
        target: shownAt("vendor", { vendor_id: VENDOR_ID }),
      }),
    }),
    entry({
      id: "01960000-0000-7000-8000-00000000e302",
      command_name: "set_liability_requirement",
      thing: null,
    }),
    entry({
      id: "01960000-0000-7000-8000-00000000e303",
      command_name: "set_liability_requirement",
      outcome: "denied_permission",
      thing: null,
    }),
  ];
  stubFetch({
    [HELD_ROUTE]: HELD_ANSWER,
    [ACTORS_ROUTE]: NO_ACTORS,
    "GET /api/audit": () => json(200, { items, next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  await findCell(
    "Recorded an insurance certificate record_insurance_certificate",
  );
  expect(rowTexts().map((cells) => cells[2])).toEqual([
    "Recorded an insurance certificate record_insurance_certificate",
    "Set what insurance is required set_liability_requirement",
    "Change what insurance is required set_liability_requirement",
  ]);
  const [certificate, set, refused] = whatCells();
  expect(certificate?.textContent).toBe("Harris Group");
  expect(certificate?.querySelector("a")?.getAttribute("href")).toBe(
    `/vendors/${VENDOR_ID}`,
  );
  for (const cell of [set, refused]) {
    expect(cell?.textContent).toBe("");
    expect(cell?.children).toHaveLength(0);
  }
});

// --- A bill that is still to be checked (docs/specs/a1-agent-track-record.md)

// protects=the blind check in the Audit log: an entry of a bill that a person is still to check stands in its place with its time, its actor, its action and its outcome, and says "Shown after the check" for what it touched and for the association, on the page and in the file; and once it is checked the entry reads as any other;
// fails_when=the entry is left out, reads "Company", which would be a guess, has an empty cell for what it touched, leads anywhere, or the file says otherwise than the page;
// no_claim=that the server withholds the payload, the association and the thing is `server/audit/tests/`'s: the page draws none of a thing that came by mistake, and has no place where it draws a payload.
test("an entry of a bill to check says that it is shown after the check, on the page and in the file", async () => {
  const words = "Shown after the check";
  const covered: AuditEntry = {
    ...UNIT_PROPOSED,
    command_name: "record_vendor_invoice",
    association_id: null,
    association_name: null,
    payload: null,
    thing: null,
    withheld: true,
  };
  // The worst case: a server that says it withholds and sends the thing.
  const leaking: AuditEntry = {
    ...VENDOR_CREATED,
    association_name: "Abbott Townhomes",
    withheld: true,
  };
  let items = [covered, leaking, UNIT_PROPOSED];
  stubFetch({
    "GET /api/audit": () => json(200, { items, next_cursor: null }),
    "GET /api/audit/commands": () => json(200, { items: [] }),
    "GET /api/audit/actors": () => json(200, { items: [] }),
  });
  renderAt("/audit", <AuditLog />);
  await screen.findByText("Record a bill");
  const rows = () =>
    within(screen.getByRole("table"))
      .getAllByRole("row")
      .slice(1)
      .map((row) =>
        within(row)
          .getAllByRole("cell")
          .map((cell) => cell.textContent),
      );
  expect(rows()).toEqual([
    [
      UNIT_ROW[0],
      "Intake Agent",
      "Record a bill record_vendor_invoice",
      words,
      "Proposed",
      words,
    ],
    [VENDOR_ROW[0], VENDOR_ROW[1], VENDOR_ROW[2], words, "Done", words],
    UNIT_ROW,
  ]);
  const table = screen.getByRole("table");
  expect(within(table).queryAllByRole("link")).toEqual([]);
  expect(table.textContent).not.toContain("Green Lawn Co");

  await userEvent.click(screen.getByRole("button", { name: "Download CSV" }));
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  const file = new TextDecoder().decode(handed.files[0]?.bytes);
  const lines = file.split("\r\n");
  expect(lines[1]).toMatch(
    /,Record a bill,record_vendor_invoice,Proposed,Shown after the check,Shown after the check,,,,,,$/,
  );
  expect(lines[2]).toMatch(
    /,Shown after the check,Shown after the check,,,,,,$/,
  );
  expect(file).not.toContain("Green Lawn Co");
  expect(lines[3]).toContain("Abbott Townhomes");

  // Checked: the entry reads as it did before there were checks.
  items = [
    { ...covered, association_name: "Abbott Townhomes", withheld: false },
  ];
  await userEvent.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(rows()[0]?.[5]).toBe("Abbott Townhomes"));
  expect(rows()[0]?.[3]).toBe("");
});
