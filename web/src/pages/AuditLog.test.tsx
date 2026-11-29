import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { components } from "../api/schema";
import { json, renderAt, stubFetch, zoneForThisTest } from "../test/helpers";
import { AuditLog } from "./AuditLog";

type AuditEntry = components["schemas"]["AuditEntryOut"];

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
};

// A time reads in the zone of the run, Los Angeles, and a command as its
// phrase above its name as stored: done where the call was carried out,
// proposed where it was not.
const VENDOR_ROW = [
  "Dec 1, 2026, 9:03:11 AM PST",
  "admin@alder.example.com",
  "Added a vendor create_vendor",
  "Done",
  "Company",
];
const UNIT_ROW = [
  "Dec 1, 2026, 1:00:00 AM PST",
  "Intake Agent",
  "Add a unit create_unit",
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
    "GET /api/audit": () => json(500, { detail: "Server error" }),
  });
  renderAt("/audit", <AuditLog />);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the audit log.");
  expect(screen.queryByText("No activity yet")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// Rows show time, actor, action, outcome and association; an entry with no
// association reads "Company". The filters offer every outcome and command.
test("renders the loaded rows and the two filters", async () => {
  const { seen } = stubFetch({
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await findCell("Added a vendor create_vendor")).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Time", "Actor", "Action", "Outcome", "Association"]);
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  // 50 rows per page, newest first as the server sends them, no filter yet.
  expect(seen()).toEqual(["GET /api/audit?limit=50"]);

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
  expect(commands).toHaveLength(52);
  expect(commands[0]).toBe("All");
  // Every command of the product by its proposed phrase, A to Z.
  expect(commands.slice(1)).toEqual(ACTIONS.map(([phrase]) => phrase));
});

// Choosing a filter asks the server again with that query parameter, and
// choosing "All" drops it.
test("changing a filter refetches with that query parameter", async () => {
  const { seen } = stubFetch({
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
  await vi.waitFor(() => expect(seen()).toHaveLength(5));
  expect(seen()).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&outcome=failed",
    // "All" again: no outcome parameter, and the log is fetched afresh.
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=proposed&command_name=create_unit",
  ]);
});

// Load more appends the next page, keeping the filter, until none is left.
test("Load more appends the next page", async () => {
  const { seen } = stubFetch({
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
  expect(seen()).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&cursor=cursor-after-vendor",
  ]);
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
    const [, , action, outcome] = within(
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

// protects=U3-5 and U3-11: the filter Action offers every command of the product in words, and the two filters ask the server with the values they always sent, so that the request of a choice is the one of today;
// fails_when=a choice of Action sends its phrase or another command's name, the choices are not the 51 phrases A to Z after "All", a choice of Outcome reads as stored or sends its words, or "All" sends a value;
// no_claim=the list is the table's and not what the log holds: a choice can find nothing. The server's own reading of the two parameters is the server's tests'.
test("the choices of Action and of Outcome read in words and send the stored values", async () => {
  const { seen } = stubFetch({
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
  await vi.waitFor(() => expect(seen()).toHaveLength(2));
  await user.selectOptions(
    outcome,
    within(outcome).getByRole("option", { name: "Failed" }),
  );
  await vi.waitFor(() => expect(seen()).toHaveLength(3));
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "Make a board packet" }),
  );
  await vi.waitFor(() => expect(seen()).toHaveLength(4));
  await user.selectOptions(
    outcome,
    within(outcome).getByRole("option", { name: "Refused: not allowed" }),
  );
  await vi.waitFor(() => expect(seen()).toHaveLength(5));
  await user.selectOptions(
    action,
    within(action).getByRole("option", { name: "All" }),
  );
  await vi.waitFor(() => expect(seen()).toHaveLength(6));
  expect(seen()).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=failed&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=failed&command_name=make_board_packet",
    "GET /api/audit?limit=50&outcome=denied_permission&command_name=make_board_packet",
    "GET /api/audit?limit=50&outcome=denied_permission",
  ]);
});

// protects=U3-17: a time of the log is the reader's own, to the second, since many entries share a minute, in an element that keeps the value the server sent and says the exact UTC value to a pointer;
// fails_when=a time is written in UTC on its face, loses its seconds or its zone's name, stands in no `time` element, its `datetime` is not the value sent, or its title holds the reader's time and not the UTC value;
// no_claim=two zones are tried, the run's and UTC; a browser's own zone and its names are the browser file's.
test("a time of the log is the reader's, to the second, with the UTC value as its title", async () => {
  stubFetch({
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
