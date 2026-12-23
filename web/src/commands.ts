// A plain phrase for every command: the one table
// (docs/specs/u3-one-set-of-words.md). A page names a command to a person
// by its phrase here and never by its name in the code. Only the Audit log
// shows the name as stored, small, under the phrase.
//
// The table is keyed by the names the generated schema holds under
// `/api/commands/` and by the six names that are written outside the
// action layer, so that `tsc` refuses a table with a command missing or
// with a name no command has. `web/src/commands.test.ts` holds the same
// against `web/openapi.json` and against the server's own files.
import type { paths } from "./api/schema";

/** The name of every command the action layer registers: what follows
 * `/api/commands/` in the generated paths. */
type Registered =
  Extract<
    keyof paths,
    `/api/commands/${string}`
  > extends `/api/commands/${infer Name}`
    ? Name
    : never;

/**
 * The six names that are written to the audit log outside the action
 * layer: the two of the bootstrap (`server/accounts/bootstrap.py`), the
 * two of an owner's login (`server/portal/logins.py`) and the two of a
 * vendor's login (`server/vendorportal/logins.py`).
 */
export const OUTSIDE_THE_ACTION_LAYER = [
  "bootstrap_company",
  "create_staff",
  "take_portal_link",
  "activate_portal_login",
  "take_vendor_link",
  "activate_vendor_login",
] as const;

export type CommandName =
  | Registered
  | (typeof OUTSIDE_THE_ACTION_LAYER)[number];

/** The two phrases of a command: one for a thing proposed or asked for,
 * and one for a thing done. */
export type Phrases = { proposed: string; done: string };
export type PhraseForm = keyof Phrases;

// A phrase begins with a capital letter, ends with no full stop, holds no
// underscore and names no object: "Make a board packet", not which month.
export const COMMAND_PHRASES: Record<CommandName, Phrases> = {
  add_inspection_photograph: {
    proposed: "Add an inspection photograph",
    done: "Added an inspection photograph",
  },
  adopt_budget: { proposed: "Adopt a budget", done: "Adopted a budget" },
  approve_proposal: {
    proposed: "Approve a proposal",
    done: "Approved a proposal",
  },
  approve_vendor_bill: { proposed: "Approve a bill", done: "Approved a bill" },
  ask_for_a_person: {
    proposed: "Ask for a person after an answer",
    done: "Asked for a person after an answer",
  },
  ask_owner_question: {
    proposed: "Ask the staff a question in the portal",
    done: "Asked the staff a question in the portal",
  },
  assign_staff: {
    proposed: "Assign a staff member to an association",
    done: "Assigned a staff member to an association",
  },
  bill_assessment: {
    proposed: "Bill an assessment",
    done: "Billed an assessment",
  },
  close_fiscal_year: {
    proposed: "Close a fiscal year",
    done: "Closed a fiscal year",
  },
  close_owner_question: {
    proposed: "Close an owner's question without a reply",
    done: "Closed an owner's question without a reply",
  },
  close_period: { proposed: "Close a month", done: "Closed a month" },
  check_invoice_coding: {
    proposed: "Check the agent's bill",
    done: "Checked the agent's bill",
  },
  close_violation: {
    proposed: "Close a violation",
    done: "Closed a violation",
  },
  create_agent: { proposed: "Add an agent", done: "Added an agent" },
  create_association: {
    proposed: "Add an association",
    done: "Added an association",
  },
  create_person: { proposed: "Add a person", done: "Added a person" },
  create_unit: { proposed: "Add a unit", done: "Added a unit" },
  create_vendor: { proposed: "Add a vendor", done: "Added a vendor" },
  decide_architectural_request: {
    proposed: "Record a decision on an architectural request",
    done: "Recorded a decision on an architectural request",
  },
  finalize_lender_questionnaire: {
    proposed: "Finalize a lender questionnaire",
    done: "Finalized a lender questionnaire",
  },
  finalize_owner_reply: {
    proposed: "Finalize a reply to an owner",
    done: "Finalized a reply to an owner",
  },
  import_bank_statement: {
    proposed: "Import a bank statement",
    done: "Imported a bank statement",
  },
  invite_owner: {
    proposed: "Invite an owner to the portal",
    done: "Invited an owner to the portal",
  },
  invite_vendor: {
    proposed: "Invite a vendor to the portal",
    done: "Invited a vendor to the portal",
  },
  log_architectural_reading: {
    proposed: "Record the reading of an architectural request",
    done: "Recorded the reading of an architectural request",
  },
  log_assistant_reading: {
    proposed: "Record the reading of an owner's question",
    done: "Recorded the reading of an owner's question",
  },
  log_board_report_draft: {
    proposed: "Record a drafted board report",
    done: "Recorded a drafted board report",
  },
  log_close_preparation: {
    proposed: "Record a prepared close",
    done: "Recorded a prepared close",
  },
  log_closing_proposal: {
    proposed: "Record a proposed closing",
    done: "Recorded a proposed closing",
  },
  log_invoice_coding: {
    proposed: "Record the coding of an invoice email",
    done: "Recorded the coding of an invoice email",
  },
  log_owner_reply_draft: {
    proposed: "Record a drafted reply to an owner",
    done: "Recorded a drafted reply to an owner",
  },
  log_photograph_reading: {
    proposed: "Record the reading of a photograph",
    done: "Recorded the reading of a photograph",
  },
  log_questionnaire_draft: {
    proposed: "Record a drafted questionnaire",
    done: "Recorded a drafted questionnaire",
  },
  log_sheet_reading: {
    proposed: "Record the reading of an association's documents",
    done: "Recorded the reading of an association's documents",
  },
  make_board_packet: {
    proposed: "Make a board packet",
    done: "Made a board packet",
  },
  make_violation_notice: {
    proposed: "Make a violation notice",
    done: "Made a violation notice",
  },
  mark_email_recorded: {
    proposed: "Mark an invoice email as recorded by hand",
    done: "Marked an invoice email as recorded by hand",
  },
  mark_email_set_aside: {
    proposed: "Mark an invoice email as set aside",
    done: "Marked an invoice email as set aside",
  },
  mark_emails_different: {
    proposed: "Mark two invoice emails as different invoices",
    done: "Marked two invoice emails as different invoices",
  },
  match_bank_line: {
    proposed: "Match a bank statement line",
    done: "Matched a bank statement line",
  },
  match_bank_statement: {
    proposed: "Match a bank statement by rule",
    done: "Matched a bank statement by rule",
  },
  open_bank_account: {
    proposed: "Add a bank account",
    done: "Added a bank account",
  },
  open_next_year: {
    proposed: "Open the next year's months",
    done: "Opened the next year's months",
  },
  pay_vendor_bill: { proposed: "Pay a bill", done: "Paid a bill" },
  post_assistant_answer: {
    proposed: "Post an answer to an owner's question",
    done: "Posted an answer to an owner's question",
  },
  post_journal_entry: {
    proposed: "Post a journal entry",
    done: "Posted a journal entry",
  },
  receive_invoice_email: {
    proposed: "Receive an invoice email",
    done: "Received an invoice email",
  },
  receive_lender_questionnaire: {
    proposed: "Add a lender questionnaire",
    done: "Added a lender questionnaire",
  },
  receive_owner_email: {
    proposed: "Add an owner's email",
    done: "Added an owner's email",
  },
  reconcile_bank_account: {
    proposed: "Reconcile a bank account",
    done: "Reconciled a bank account",
  },
  record_architectural_decide_by_day: {
    proposed: "Record the day to decide an architectural request by",
    done: "Recorded the day to decide an architectural request by",
  },
  record_answer_sheet_sent: {
    proposed: "Record an answer sheet sent",
    done: "Recorded an answer sheet sent",
  },
  record_association_rules: {
    proposed: "Record an association's rules",
    done: "Recorded an association's rules",
  },
  record_bank_item: {
    proposed: "Record a bank fee or interest",
    done: "Recorded a bank fee or interest",
  },
  record_document: {
    proposed: "Record a governing document",
    done: "Recorded a governing document",
  },
  record_inspection_finding: {
    proposed: "Record a finding",
    done: "Recorded a finding",
  },
  record_inspection_rule: {
    proposed: "Record an inspection rule",
    done: "Recorded an inspection rule",
  },
  record_insurance_certificate: {
    proposed: "Record an insurance certificate",
    done: "Recorded an insurance certificate",
  },
  record_owner_payment: {
    proposed: "Record an owner's payment",
    done: "Recorded an owner's payment",
  },
  record_packet_given: {
    proposed: "Record a packet given to the board",
    done: "Recorded a packet given to the board",
  },
  record_packet_ratified: {
    proposed: "Record a board's ratification",
    done: "Recorded a board's ratification",
  },
  record_photograph_looked_at: {
    proposed: "Mark a photograph as looked at",
    done: "Marked a photograph as looked at",
  },
  record_vendor_bill_due_day: {
    proposed: "Record a bill's due day",
    done: "Recorded a bill's due day",
  },
  record_vendor_insurance: {
    proposed: "Record a vendor's insurance certificate",
    done: "Recorded a vendor's insurance certificate",
  },
  record_vendor_invoice: { proposed: "Record a bill", done: "Recorded a bill" },
  record_vendor_license: {
    proposed: "Record a vendor's license",
    done: "Recorded a vendor's license",
  },
  record_vendor_tax_form: {
    proposed: "Record a vendor's tax form",
    done: "Recorded a vendor's tax form",
  },
  reject_proposal: {
    proposed: "Reject a proposal",
    done: "Rejected a proposal",
  },
  request_sheet_reading: {
    proposed: "Ask for an association's documents to be read",
    done: "Asked for an association's documents to be read",
  },
  report_invoice_mistake: {
    proposed: "Report a mistake in a bill",
    done: "Reported a mistake in a bill",
  },
  return_vendor_submission: {
    proposed: "Return an invoice to a vendor",
    done: "Returned an invoice to a vendor",
  },
  reverse_journal_entry: {
    proposed: "Reverse a journal entry",
    done: "Reversed a journal entry",
  },
  reply_to_owner_question: {
    proposed: "Reply to an owner's question",
    done: "Replied to an owner's question",
  },
  review_bank_reconciliation: {
    proposed: "Review a bank reconciliation",
    done: "Reviewed a bank reconciliation",
  },
  save_reserve_plan: {
    proposed: "Save a reserve plan",
    done: "Saved a reserve plan",
  },
  set_autonomy_level: {
    proposed: "Change what an agent may do",
    done: "Changed what an agent may do",
  },
  set_board_seat: {
    proposed: "Change a board seat",
    done: "Changed a board seat",
  },
  // "Set" is said alike of a thing asked for and of a thing done, so the
  // form for a thing asked for says that it is to be done.
  set_liability_requirement: {
    proposed: "Change what insurance is required",
    done: "Set what insurance is required",
  },
  set_owner_email_aside: {
    proposed: "Mark an owner's email as set aside",
    done: "Marked an owner's email as set aside",
  },
  set_ownership: {
    proposed: "Change who owns a unit",
    done: "Changed who owns a unit",
  },
  set_portal_access: {
    proposed: "Change an owner's portal access",
    done: "Changed an owner's portal access",
  },
  set_residency: {
    proposed: "Change who lives in a unit",
    done: "Changed who lives in a unit",
  },
  set_spend_cap: {
    proposed: "Change a spend cap",
    done: "Changed a spend cap",
  },
  set_staff_name: {
    proposed: "Change a staff member's name",
    done: "Changed a staff member's name",
  },
  set_up_ledger: { proposed: "Start the books", done: "Started the books" },
  set_vendor_portal_access: {
    proposed: "Change a vendor's portal access",
    done: "Changed a vendor's portal access",
  },
  settle_invoice_check: {
    proposed: "Settle a check",
    done: "Settled a check",
  },
  start_inspection_round: {
    proposed: "Start an inspection round",
    done: "Started an inspection round",
  },
  submit_architectural_request: {
    proposed: "Ask to change a home in the portal",
    done: "Asked to change a home in the portal",
  },
  submit_vendor_invoice: {
    proposed: "Send an invoice in the vendor portal",
    done: "Sent an invoice in the vendor portal",
  },
  transfer_between_funds: {
    proposed: "Transfer between funds",
    done: "Transferred between funds",
  },
  update_vendor: { proposed: "Change a vendor", done: "Changed a vendor" },
  withdraw_inspection_photograph: {
    proposed: "Withdraw an inspection photograph",
    done: "Withdrew an inspection photograph",
  },
  bootstrap_company: {
    proposed: "Start the company",
    done: "Started the company",
  },
  create_staff: {
    proposed: "Add a staff member",
    done: "Added a staff member",
  },
  take_portal_link: {
    proposed: "Make a sign-up link for an owner",
    done: "Made a sign-up link for an owner",
  },
  activate_portal_login: {
    proposed: "Activate an owner's login",
    done: "Activated an owner's login",
  },
  take_vendor_link: {
    proposed: "Make a sign-up link for a vendor",
    done: "Made a sign-up link for a vendor",
  },
  activate_vendor_login: {
    proposed: "Activate a vendor's login",
    done: "Activated a vendor's login",
  },
};

/** Every name of the table, in the table's order. */
export const COMMAND_NAMES = Object.keys(COMMAND_PHRASES) as CommandName[];

function isCommandName(name: string): name is CommandName {
  return Object.hasOwn(COMMAND_PHRASES, name);
}

/**
 * A command's phrase in one of its two forms. A name the table does not
 * hold is written with a space for each underscore and a capital first
 * letter, so that a page never fails and never prints a name as stored;
 * the tests hold that no command of the product comes to that.
 */
export function commandPhrase(name: string, form: PhraseForm): string {
  if (isCommandName(name)) {
    return COMMAND_PHRASES[name][form];
  }
  const words = name.replaceAll("_", " ");
  return `${words.slice(0, 1).toUpperCase()}${words.slice(1)}`;
}

/**
 * The phrase an entry of the audit log is read by: the done form where the
 * call was carried out, and the proposed form for every other outcome,
 * since nothing was done.
 */
export function entryPhrase(name: string, outcome: string): string {
  return commandPhrase(name, outcome === "executed" ? "done" : "proposed");
}
