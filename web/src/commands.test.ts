// The table of the commands' phrases (docs/specs/u3-one-set-of-words.md,
// U3-1 and U3-3): it holds every command the product has and no other, and
// its phrases are the spec's.
//
// This is a test of the screens and not of the server: the `web` service
// has the whole repository at `/repo`, so the generated schema and the
// server's own files are read from the disk, as text.
import { expect, test } from "vitest";
import {
  COMMAND_NAMES,
  COMMAND_PHRASES,
  commandPhrase,
  entryPhrase,
  OUTSIDE_THE_ACTION_LAYER,
} from "./commands";

/**
 * The files of the repository, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the style sheet's test describes its own. Vitest runs in `web/`.
 */
type Entry = { name: string; isDirectory(): boolean };
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { withFileTypes: true }): Entry[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
const WEB = node.process.cwd();

function read(path: string): string {
  return files.readFileSync(`${WEB}/${path}`, "utf8");
}

/**
 * Every `.py` file under a folder, by its path from `web/`, outside every
 * folder named `tests` or `migrations` and every folder whose name begins
 * with a full stop or two underscores.
 */
function pythonFilesUnder(folder: string): string[] {
  return files
    .readdirSync(`${WEB}/${folder}`, { withFileTypes: true })
    .flatMap((entry) => {
      const path = `${folder}/${entry.name}`;
      if (entry.isDirectory()) {
        return /^(tests|migrations|\..*|__.*)$/.test(entry.name)
          ? []
          : pythonFilesUnder(path);
      }
      return entry.name.endsWith(".py") ? [path] : [];
    });
}

/** A Python file without the lines that are comments. */
function python(path: string): string {
  return read(path).replace(/^\s*#.*$/gm, "");
}

/**
 * The calls of `_audit` in a Python file, each as the text between its
 * brackets, and how many times the function is defined.
 */
function auditCalls(path: string): { defined: number; calls: string[] } {
  const text = python(path);
  const calls: string[] = [];
  let defined = 0;
  for (const found of text.matchAll(/(def\s+)?(?<![A-Za-z0-9_])_audit\(/g)) {
    if (found[1] !== undefined) {
      defined += 1;
      continue;
    }
    // From the opening bracket to the one that closes it.
    const start = found.index + found[0].length;
    let depth = 1;
    let end = start;
    while (depth > 0 && end < text.length) {
      const character = text[end];
      depth += character === "(" ? 1 : character === ")" ? -1 : 0;
      end += 1;
    }
    calls.push(text.slice(start, end - 1));
  }
  return { defined, calls };
}

/** The name a call of `_audit` writes: its `command_name=`, or else the
 * first text of its arguments. Undefined where the name is no plain text. */
function nameOf(call: string): string | undefined {
  const named = /command_name\s*=\s*"([^"]*)"/.exec(call);
  if (named !== null) {
    return named[1];
  }
  // The second argument, where the arguments stand in order.
  return /^[^,"]*,\s*"([^"]*)"/.exec(call)?.[1];
}

// The table of part 1 of the spec, written out: a name, its phrase for a
// thing proposed or asked for, and its phrase for a thing done.
const TABLE: [string, string, string][] = [
  [
    "add_inspection_photograph",
    "Add an inspection photograph",
    "Added an inspection photograph",
  ],
  ["adopt_budget", "Adopt a budget", "Adopted a budget"],
  ["approve_proposal", "Approve a proposal", "Approved a proposal"],
  ["approve_vendor_bill", "Approve a bill", "Approved a bill"],
  // The six commands of the questions owners ask in the portal
  // (docs/specs/m4-3-homeowner-assistant.md): these two, the one that closes
  // a question, the one that records what the assistant read, the one that
  // posts an answer and the one that replies to a question.
  [
    "ask_for_a_person",
    "Ask for a person after an answer",
    "Asked for a person after an answer",
  ],
  [
    "ask_owner_question",
    "Ask the staff a question in the portal",
    "Asked the staff a question in the portal",
  ],
  [
    "assign_staff",
    "Assign a staff member to an association",
    "Assigned a staff member to an association",
  ],
  ["bill_assessment", "Bill an assessment", "Billed an assessment"],
  ["close_fiscal_year", "Close a fiscal year", "Closed a fiscal year"],
  [
    "close_owner_question",
    "Close an owner's question without a reply",
    "Closed an owner's question without a reply",
  ],
  ["close_period", "Close a month", "Closed a month"],
  [
    "check_invoice_coding",
    "Check the agent's bill",
    "Checked the agent's bill",
  ],
  ["close_violation", "Close a violation", "Closed a violation"],
  ["create_agent", "Add an agent", "Added an agent"],
  ["create_association", "Add an association", "Added an association"],
  ["create_person", "Add a person", "Added a person"],
  ["create_unit", "Add a unit", "Added a unit"],
  ["create_vendor", "Add a vendor", "Added a vendor"],
  // The three commands of architectural requests
  // (docs/specs/m2-3-architectural-requests.md): this one, the one that
  // records a day and the one by which the portal sends a request.
  [
    "decide_architectural_request",
    "Record a decision on an architectural request",
    "Recorded a decision on an architectural request",
  ],
  [
    "finalize_lender_questionnaire",
    "Finalize a lender questionnaire",
    "Finalized a lender questionnaire",
  ],
  // The three commands of owners' emails
  // (docs/specs/m4-2-1-owner-emails.md, "The page"): this one, the one
  // that adds an email and the one that sets one aside.
  [
    "finalize_owner_reply",
    "Finalize a reply to an owner",
    "Finalized a reply to an owner",
  ],
  [
    "import_bank_statement",
    "Import a bank statement",
    "Imported a bank statement",
  ],
  [
    "invite_owner",
    "Invite an owner to the portal",
    "Invited an owner to the portal",
  ],
  // The two commands of a vendor's login
  // (docs/specs/m3-5-a-vendors-own-view.md, "Words for the audit log"):
  // this one and the one that changes a vendor's access.
  [
    "invite_vendor",
    "Invite a vendor to the portal",
    "Invited a vendor to the portal",
  ],
  [
    "log_architectural_reading",
    "Record the reading of an architectural request",
    "Recorded the reading of an architectural request",
  ],
  [
    "log_assistant_reading",
    "Record the reading of an owner's question",
    "Recorded the reading of an owner's question",
  ],
  [
    "log_board_report_draft",
    "Record a drafted board report",
    "Recorded a drafted board report",
  ],
  [
    "log_close_preparation",
    "Record a prepared close",
    "Recorded a prepared close",
  ],
  // The three commands of the reading of the photographs
  // (docs/specs/m4-7-2-photograph-reading.md, "Commands"): this one, the
  // reading's and the look's.
  [
    "log_closing_proposal",
    "Record a proposed closing",
    "Recorded a proposed closing",
  ],
  [
    "log_invoice_coding",
    "Record the coding of an invoice email",
    "Recorded the coding of an invoice email",
  ],
  // The record of what the Owner reply agent made of an owner's email
  // (docs/specs/m4-2-2-owner-reply-agent.md).
  [
    "log_owner_reply_draft",
    "Record a drafted reply to an owner",
    "Recorded a drafted reply to an owner",
  ],
  [
    "log_photograph_reading",
    "Record the reading of a photograph",
    "Recorded the reading of a photograph",
  ],
  [
    "log_questionnaire_draft",
    "Record a drafted questionnaire",
    "Recorded a drafted questionnaire",
  ],
  // The three of the rule sheet (docs/specs/m5-1-association-onboarding.md):
  // this one, the one that records rules and the one that asks for a reading.
  [
    "log_sheet_reading",
    "Record the reading of an association's documents",
    "Recorded the reading of an association's documents",
  ],
  ["make_board_packet", "Make a board packet", "Made a board packet"],
  [
    "make_violation_notice",
    "Make a violation notice",
    "Made a violation notice",
  ],
  [
    "mark_email_recorded",
    "Mark an invoice email as recorded by hand",
    "Marked an invoice email as recorded by hand",
  ],
  [
    "mark_email_set_aside",
    "Mark an invoice email as set aside",
    "Marked an invoice email as set aside",
  ],
  [
    "mark_emails_different",
    "Mark two invoice emails as different invoices",
    "Marked two invoice emails as different invoices",
  ],
  [
    "match_bank_line",
    "Match a bank statement line",
    "Matched a bank statement line",
  ],
  [
    "match_bank_statement",
    "Match a bank statement by rule",
    "Matched a bank statement by rule",
  ],
  ["open_bank_account", "Add a bank account", "Added a bank account"],
  [
    "open_next_year",
    "Open the next year's months",
    "Opened the next year's months",
  ],
  ["pay_vendor_bill", "Pay a bill", "Paid a bill"],
  [
    "post_assistant_answer",
    "Post an answer to an owner's question",
    "Posted an answer to an owner's question",
  ],
  ["post_journal_entry", "Post a journal entry", "Posted a journal entry"],
  [
    "receive_invoice_email",
    "Receive an invoice email",
    "Received an invoice email",
  ],
  [
    "receive_lender_questionnaire",
    "Add a lender questionnaire",
    "Added a lender questionnaire",
  ],
  ["receive_owner_email", "Add an owner's email", "Added an owner's email"],
  [
    "reconcile_bank_account",
    "Reconcile a bank account",
    "Reconciled a bank account",
  ],
  [
    "record_architectural_decide_by_day",
    "Record the day to decide an architectural request by",
    "Recorded the day to decide an architectural request by",
  ],
  [
    "record_answer_sheet_sent",
    "Record an answer sheet sent",
    "Recorded an answer sheet sent",
  ],
  [
    "record_association_rules",
    "Record an association's rules",
    "Recorded an association's rules",
  ],
  [
    "record_bank_item",
    "Record a bank fee or interest",
    "Recorded a bank fee or interest",
  ],
  [
    "record_document",
    "Record a governing document",
    "Recorded a governing document",
  ],
  ["record_inspection_finding", "Record a finding", "Recorded a finding"],
  [
    "record_inspection_rule",
    "Record an inspection rule",
    "Recorded an inspection rule",
  ],
  // The two of the insurance a vendor must carry
  // (docs/specs/v3-insurance-required.md): this one and the one that sets
  // what is required.
  [
    "record_insurance_certificate",
    "Record an insurance certificate",
    "Recorded an insurance certificate",
  ],
  [
    "record_owner_payment",
    "Record an owner's payment",
    "Recorded an owner's payment",
  ],
  [
    "record_packet_given",
    "Record a packet given to the board",
    "Recorded a packet given to the board",
  ],
  [
    "record_packet_ratified",
    "Record a board's ratification",
    "Recorded a board's ratification",
  ],
  [
    "record_photograph_looked_at",
    "Mark a photograph as looked at",
    "Marked a photograph as looked at",
  ],
  [
    "record_vendor_bill_due_day",
    "Record a bill's due day",
    "Recorded a bill's due day",
  ],
  [
    "record_vendor_insurance",
    "Record a vendor's insurance certificate",
    "Recorded a vendor's insurance certificate",
  ],
  ["record_vendor_invoice", "Record a bill", "Recorded a bill"],
  [
    "record_vendor_license",
    "Record a vendor's license",
    "Recorded a vendor's license",
  ],
  [
    "record_vendor_tax_form",
    "Record a vendor's tax form",
    "Recorded a vendor's tax form",
  ],
  ["reject_proposal", "Reject a proposal", "Rejected a proposal"],
  [
    "request_sheet_reading",
    "Ask for an association's documents to be read",
    "Asked for an association's documents to be read",
  ],
  // The two of the invoices vendors send
  // (docs/specs/m3-6-a-vendor-sends-an-invoice.md): this one and the one that
  // sends an invoice, which is a vendor's own.
  [
    "report_invoice_mistake",
    "Report a mistake in a bill",
    "Reported a mistake in a bill",
  ],
  [
    "return_vendor_submission",
    "Return an invoice to a vendor",
    "Returned an invoice to a vendor",
  ],
  [
    "reverse_journal_entry",
    "Reverse a journal entry",
    "Reversed a journal entry",
  ],
  [
    "reply_to_owner_question",
    "Reply to an owner's question",
    "Replied to an owner's question",
  ],
  [
    "review_bank_reconciliation",
    "Review a bank reconciliation",
    "Reviewed a bank reconciliation",
  ],
  // The one command of the reserve plans
  // (docs/specs/f1-reserve-fund-planner.md).
  ["save_reserve_plan", "Save a reserve plan", "Saved a reserve plan"],
  [
    "set_autonomy_level",
    "Change what an agent may do",
    "Changed what an agent may do",
  ],
  ["set_board_seat", "Change a board seat", "Changed a board seat"],
  [
    "set_liability_requirement",
    "Change what insurance is required",
    "Set what insurance is required",
  ],
  [
    "set_owner_email_aside",
    "Mark an owner's email as set aside",
    "Marked an owner's email as set aside",
  ],
  ["set_ownership", "Change who owns a unit", "Changed who owns a unit"],
  [
    "set_portal_access",
    "Change an owner's portal access",
    "Changed an owner's portal access",
  ],
  [
    "set_residency",
    "Change who lives in a unit",
    "Changed who lives in a unit",
  ],
  ["set_spend_cap", "Change a spend cap", "Changed a spend cap"],
  [
    "set_staff_name",
    "Change a staff member's name",
    "Changed a staff member's name",
  ],
  ["set_up_ledger", "Start the books", "Started the books"],
  [
    "set_vendor_portal_access",
    "Change a vendor's portal access",
    "Changed a vendor's portal access",
  ],
  ["settle_invoice_check", "Settle a check", "Settled a check"],
  [
    "start_inspection_round",
    "Start an inspection round",
    "Started an inspection round",
  ],
  [
    "submit_architectural_request",
    "Ask to change a home in the portal",
    "Asked to change a home in the portal",
  ],
  [
    "submit_vendor_invoice",
    "Send an invoice in the vendor portal",
    "Sent an invoice in the vendor portal",
  ],
  [
    "transfer_between_funds",
    "Transfer between funds",
    "Transferred between funds",
  ],
  ["update_vendor", "Change a vendor", "Changed a vendor"],
  [
    "withdraw_inspection_photograph",
    "Withdraw an inspection photograph",
    "Withdrew an inspection photograph",
  ],
  ["bootstrap_company", "Start the company", "Started the company"],
  ["create_staff", "Add a staff member", "Added a staff member"],
  [
    "take_portal_link",
    "Make a sign-up link for an owner",
    "Made a sign-up link for an owner",
  ],
  [
    "activate_portal_login",
    "Activate an owner's login",
    "Activated an owner's login",
  ],
  // The two a vendor's login writes outside the action layer.
  [
    "take_vendor_link",
    "Make a sign-up link for a vendor",
    "Made a sign-up link for a vendor",
  ],
  [
    "activate_vendor_login",
    "Activate a vendor's login",
    "Activated a vendor's login",
  ],
];

// protects=every command a person can meet on a screen has a phrase: the table's names are exactly the commands the action layer registers, read from the generated schema, and the six names the server writes to the audit log outside it, read from the server's own files, so that a seventh cannot be written unseen;
// fails_when=a command is left out of the table, the table holds a name no command has, one of the six names of the bootstrap, of an owner's login and of a vendor's login is left out, a third call of `_audit` is added to one of the three files or a call names a name the table lacks, the fourth file, which refuses a pasted document before it is read, writes another name than that command's, or another file of the server comes to write an audit entry of its own;
// no_claim=the server's files are read as text: a name handed to `_audit` in a variable fails here and is not followed, and an entry written by another spelling than `AuditEntry.objects.create` is not seen. `test_spend`, registered only under `HA_TESTING`, is in no schema and has no phrase.
test("the table holds every command of the product, and no other", () => {
  const schema = JSON.parse(read("openapi.json")) as {
    paths: Record<string, unknown>;
  };
  const registered = Object.keys(schema.paths)
    .filter((path) => path.startsWith("/api/commands/"))
    .map((path) => path.slice("/api/commands/".length));
  expect(registered).toHaveLength(93);
  for (const name of registered) {
    expect(name).toMatch(/^[a-z]+(_[a-z]+)*$/);
  }

  // The six names written outside the action layer, from the three files
  // that write them: one definition of `_audit` and two calls in each.
  const outside: string[] = [];
  for (const path of [
    "../server/accounts/bootstrap.py",
    "../server/portal/logins.py",
    "../server/vendorportal/logins.py",
  ]) {
    const { defined, calls } = auditCalls(path);
    expect(defined, path).toBe(1);
    expect(calls, path).toHaveLength(2);
    for (const call of calls) {
      const name = nameOf(call);
      expect(name, `${path}: _audit(${call})`).toBeDefined();
      outside.push(name ?? "");
    }
  }
  expect(outside).toEqual([
    "bootstrap_company",
    "create_staff",
    "take_portal_link",
    "activate_portal_login",
    "take_vendor_link",
    "activate_vendor_login",
  ]);
  expect([...OUTSIDE_THE_ACTION_LAYER]).toEqual(outside);
  for (const name of outside) {
    expect(Object.hasOwn(COMMAND_PHRASES, name), name).toBe(true);
    // None of the six is a command of the action layer too.
    expect(registered).not.toContain(name);
  }

  // The table: those 93 and those six, none missing and none more.
  expect([...COMMAND_NAMES].sort()).toEqual([...registered, ...outside].sort());
  expect(COMMAND_NAMES).toHaveLength(99);

  // A fourth file writes outside the action layer, and has no name of its
  // own: a copy that takes in no document refuses one before its text is
  // read, since the action layer would keep it, and logs the attempt under
  // the command's name.
  const refusal = python("../server/homeagent/middleware.py");
  expect(
    [...refusal.matchAll(/command_name\s*=\s*"([^"]*)"/g)].map((one) => one[1]),
  ).toEqual(["record_document"]);
  expect(registered).toContain("record_document");

  // No other file of the server writes an audit entry: the action layer's
  // own, the approval's second entry, and the four files above.
  const all = pythonFilesUnder("../server");
  expect(all.length).toBeGreaterThan(100);
  const writers = all.filter((path) =>
    python(path).includes("AuditEntry.objects.create"),
  );
  expect(writers.sort()).toEqual([
    "../server/accounts/bootstrap.py",
    "../server/actions/commands/approve_proposal.py",
    "../server/actions/execute.py",
    "../server/homeagent/middleware.py",
    "../server/portal/logins.py",
    "../server/vendorportal/logins.py",
  ]);
});

// protects=a command reads to a person as the spec's table gives it, in one of two forms, and never as its name in the code;
// fails_when=a phrase differs from the spec's by a letter, begins with a small letter, ends with a full stop, holds an underscore or is longer than 60 characters, a command's two phrases are the same, two commands share a phrase, the function gives the wrong form, or a name the table lacks is printed as stored;
// no_claim=whether a phrase is the best word for its command is the spec's to say, and is not weighed here.
test("the phrases are the spec's, each of a form, and no two alike", () => {
  expect(
    COMMAND_NAMES.map((name) => [
      name,
      COMMAND_PHRASES[name].proposed,
      COMMAND_PHRASES[name].done,
    ]),
  ).toEqual(TABLE);
  expect(TABLE).toHaveLength(99);

  for (const [name, proposed, done] of TABLE) {
    for (const phrase of [proposed, done]) {
      expect(phrase, name).toMatch(/^[A-Z]/);
      expect(phrase, name).not.toMatch(/\.$/);
      expect(phrase, name).not.toContain("_");
      expect(phrase.length, name).toBeLessThanOrEqual(60);
      expect(phrase, name).toBe(phrase.trim());
    }
    expect(proposed, name).not.toBe(done);
    // The function gives each form.
    expect(commandPhrase(name, "proposed")).toBe(proposed);
    expect(commandPhrase(name, "done")).toBe(done);
    // An entry that was carried out reads as done, and every other as
    // proposed, since nothing was done.
    expect(entryPhrase(name, "executed")).toBe(done);
    for (const outcome of [
      "proposed",
      "held_over_cap",
      "blocked_off",
      "denied_permission",
      "rejected_invalid",
      "failed",
    ]) {
      expect(entryPhrase(name, outcome), `${name} ${outcome}`).toBe(proposed);
    }
  }
  // No two commands share a phrase of either form, or one across the two.
  const proposed = TABLE.map(([, phrase]) => phrase);
  const done = TABLE.map(([, , phrase]) => phrase);
  expect(new Set(proposed).size).toBe(99);
  expect(new Set(done).size).toBe(99);
  expect(new Set([...proposed, ...done]).size).toBe(198);

  // A name the table does not hold is never printed as stored.
  expect(commandPhrase("some_new_thing", "proposed")).toBe("Some new thing");
  expect(commandPhrase("some_new_thing", "done")).toBe("Some new thing");
  expect(entryPhrase("some_new_thing", "executed")).toBe("Some new thing");
  // A name every object has is no command of the table.
  expect(commandPhrase("toString", "done")).toBe("ToString");
  expect(commandPhrase("constructor", "proposed")).toBe("Constructor");
});
