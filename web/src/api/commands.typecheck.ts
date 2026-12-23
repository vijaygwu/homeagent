// Type-checked by `tsc --noEmit` and never run or imported. It calls each of
// the 14 command operations of M0, the 3 ledger commands of M1 child 2,
// the 3 document commands of M1 child 3, close_period of M1 child 4, the
// 2 vendor payment commands of M1 child 6, the 7 bank commands of M1
// child 7, the 2 commands of the invoice agent, the 2 portal commands of
// M3 piece 1 and adopt_budget of M1 child 8
// (and, since M3 piece 2, make_board_packet)
// and record_document of M2 piece 1
// and the 2 year-end commands of M1 child 9
// and the 2 staff commands of the lender questionnaire agent
// and the 3 commands of the vendors' records
// and the 3 commands of the inbox's next step
// and record_vendor_bill_due_day of the due days
// and set_staff_name of names and records
// and the 4 commands of who checked and what was sent
// and the 7 commands of inspections by hand, with the endpoint that takes
// a photograph's file in the place of its command
// and the 3 commands of owners' emails
// and the 3 commands of the questions owners ask in the portal
// and the 2 commands of a vendor's portal login (M3 piece 5)
// and the 2 commands of the invoices vendors send (M3 piece 6)
// and save_reserve_plan of the reserve plans, and the 3 commands of the
// agent's track record
// once with a valid body and once with a wrong payload, and
// receive_lender_questionnaire once more with the four fields it gained. If the server's payload types and the generated schema drift
// apart, a valid call stops compiling; if the types stop being checked at
// all, a `@ts-expect-error` line finds no error and that fails too.
import { api } from "./client";

const key = "9f1c2a4e-typecheck";
const id = "01960000-0000-7000-8000-000000000001";

export async function commandBodiesTypeCheck() {
  // create_association. The server defaults fiscal_year_start_month to 1,
  // but openapi-typescript types a field that has a default as required, so
  // the screens always send it.
  const association = await api.POST("/api/commands/create_association", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Abbott Townhomes",
        kind: "townhome",
        state: "TX",
        fiscal_year_start_month: 1,
      },
    },
  });
  // The 200 body is typed with the command's own result.
  const associationId: string | undefined =
    association.data?.result.association_id;
  // Every other status shares one error body.
  const errorCode: string | undefined = association.error?.error_code;
  await api.POST("/api/commands/create_association", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Abbott Townhomes",
        // @ts-expect-error kind is hoa, condo or townhome
        kind: "coop",
        state: "TX",
        fiscal_year_start_month: 1,
      },
    },
  });

  // create_unit
  await api.POST("/api/commands/create_unit", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        label: "101",
        street: "101 Abbott Way",
        city: "Springfield",
        postal_code: "00000",
      },
    },
  });
  await api.POST("/api/commands/create_unit", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error label is text
        label: 101,
        street: "101 Abbott Way",
        city: "Springfield",
        postal_code: "00000",
      },
    },
  });

  // create_person
  await api.POST("/api/commands/create_person", {
    body: {
      idempotency_key: key,
      payload: { full_name: "Pat Example", email: null },
    },
  });
  await api.POST("/api/commands/create_person", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error full_name is required text
        full_name: null,
      },
    },
  });

  // set_ownership
  await api.POST("/api/commands/set_ownership", {
    body: {
      idempotency_key: key,
      payload: { unit_id: id, person_ids: [id], start_date: "2026-01-01" },
    },
  });
  await api.POST("/api/commands/set_ownership", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        // @ts-expect-error person_ids is a list of ids
        person_ids: id,
        start_date: "2026-01-01",
      },
    },
  });

  // set_residency
  await api.POST("/api/commands/set_residency", {
    body: {
      idempotency_key: key,
      payload: { unit_id: id, person_ids: [], start_date: "2026-01-01" },
    },
  });
  await api.POST("/api/commands/set_residency", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        person_ids: [],
        // @ts-expect-error start_date is a YYYY-MM-DD string
        start_date: 20260101,
      },
    },
  });

  // set_board_seat
  await api.POST("/api/commands/set_board_seat", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        person_id: id,
        title: "treasurer",
        start_date: "2026-01-01",
      },
    },
  });
  await api.POST("/api/commands/set_board_seat", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        person_id: id,
        // @ts-expect-error title is one of the five board titles
        title: "chair",
        start_date: "2026-01-01",
      },
    },
  });

  // create_vendor
  const vendor = await api.POST("/api/commands/create_vendor", {
    body: {
      idempotency_key: key,
      payload: { name: "Green Lawn Co", trade: "landscaping" },
    },
  });
  const vendorId: string | undefined = vendor.data?.result.vendor_id;
  await api.POST("/api/commands/create_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        name: "Green Lawn Co",
        // @ts-expect-error trade is one of the 12 trades
        trade: "baking",
      },
    },
  });

  // update_vendor
  await api.POST("/api/commands/update_vendor", {
    body: {
      idempotency_key: key,
      payload: { vendor_id: id, is_active: false },
    },
  });
  await api.POST("/api/commands/update_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        // @ts-expect-error is_active is a boolean
        is_active: "no",
      },
    },
  });

  // assign_staff
  await api.POST("/api/commands/assign_staff", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, staff_user_id: id, assigned: true },
    },
  });
  await api.POST("/api/commands/assign_staff", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        staff_user_id: id,
        // @ts-expect-error assigned is a boolean
        assigned: "yes",
      },
    },
  });

  // create_agent
  await api.POST("/api/commands/create_agent", {
    body: { idempotency_key: key, payload: { name: "Intake Agent" } },
  });
  await api.POST("/api/commands/create_agent", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error name is text
        name: 7,
      },
    },
  });

  // set_autonomy_level
  await api.POST("/api/commands/set_autonomy_level", {
    body: {
      idempotency_key: key,
      payload: { command_name: "create_unit", level: "suggest" },
    },
  });
  await api.POST("/api/commands/set_autonomy_level", {
    body: {
      idempotency_key: key,
      payload: {
        command_name: "create_unit",
        // @ts-expect-error level is off, suggest or auto
        level: "full",
      },
    },
  });

  // set_spend_cap
  await api.POST("/api/commands/set_spend_cap", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, command_name: "pay_bill", cap_cents: 0 },
    },
  });
  await api.POST("/api/commands/set_spend_cap", {
    body: {
      idempotency_key: key,
      payload: {
        command_name: "pay_bill",
        // @ts-expect-error cap_cents is integer cents
        cap_cents: "100.00",
      },
    },
  });

  // approve_proposal
  const approval = await api.POST("/api/commands/approve_proposal", {
    body: { idempotency_key: key, payload: { proposal_id: id } },
  });
  const approved: "approved" | undefined = approval.data?.result.status;
  await api.POST("/api/commands/approve_proposal", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error proposal_id is an id string
        proposal_id: 42,
      },
    },
  });

  // reject_proposal
  await api.POST("/api/commands/reject_proposal", {
    body: {
      idempotency_key: key,
      payload: { proposal_id: id, reason: "Not this quarter" },
    },
  });
  await api.POST("/api/commands/reject_proposal", {
    body: {
      idempotency_key: key,
      payload: {
        proposal_id: id,
        // @ts-expect-error reason is text
        reason: 5,
      },
    },
  });

  // set_up_ledger. A period is a string written YYYY-MM, and the opening
  // amounts are integer cents.
  const ledger = await api.POST("/api/commands/set_up_ledger", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        first_period: "2025-01",
        opening_operating_cash_cents: 100000,
        opening_reserve_cash_cents: 200000,
      },
    },
  });
  // With both opening amounts zero there is no opening entry.
  const openingEntryId: string | null | undefined =
    ledger.data?.result.opening_entry_id;
  await api.POST("/api/commands/set_up_ledger", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error first_period is a string written YYYY-MM
        first_period: 202501,
        opening_operating_cash_cents: 100000,
        opening_reserve_cash_cents: 200000,
      },
    },
  });

  // post_journal_entry. A line carries a side and a positive amount, never
  // a sign.
  const posted = await api.POST("/api/commands/post_journal_entry", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        entry_date: "2025-01-15",
        memo: "Landscaping, paid from operating cash",
        lines: [
          { account_id: id, side: "debit", amount_cents: 5000 },
          { account_id: id, side: "credit", amount_cents: 5000 },
        ],
      },
    },
  });
  const entryId: string | undefined = posted.data?.result.entry_id;
  await api.POST("/api/commands/post_journal_entry", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        entry_date: "2025-01-15",
        memo: "Landscaping, paid from operating cash",
        lines: [
          { account_id: id, side: "debit", amount_cents: 5000 },
          // @ts-expect-error side is debit or credit
          { account_id: id, side: "left", amount_cents: 5000 },
        ],
      },
    },
  });

  // reverse_journal_entry
  await api.POST("/api/commands/reverse_journal_entry", {
    body: {
      idempotency_key: key,
      payload: {
        entry_id: id,
        entry_date: "2025-01-16",
        memo: "Posted in error",
      },
    },
  });
  await api.POST("/api/commands/reverse_journal_entry", {
    body: {
      idempotency_key: key,
      // @ts-expect-error memo is required
      payload: { entry_id: id, entry_date: "2025-01-16" },
    },
  });

  // bill_assessment. The period label is a year, a year and a month, or a
  // year and a quarter; both amounts are integer cents.
  const billed = await api.POST("/api/commands/bill_assessment", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        period_label: "2025-01",
        due_date: "2025-01-01",
        amount_cents: 34700,
        reserve_cents: 8675,
      },
    },
  });
  const appliedCents: number | undefined = billed.data?.result.applied_cents;
  await api.POST("/api/commands/bill_assessment", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        period_label: "2025-01",
        due_date: "2025-01-01",
        // @ts-expect-error amount_cents is integer cents
        amount_cents: "347.00",
        reserve_cents: 8675,
      },
    },
  });

  // record_owner_payment. The reference may be null.
  const paid = await api.POST("/api/commands/record_owner_payment", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        received_date: "2025-01-10",
        amount_cents: 45000,
        method: "check",
        reference: null,
      },
    },
  });
  const prepaidCents: number | undefined = paid.data?.result.prepaid_cents;
  await api.POST("/api/commands/record_owner_payment", {
    body: {
      idempotency_key: key,
      payload: {
        unit_id: id,
        received_date: "2025-01-10",
        amount_cents: 45000,
        // @ts-expect-error method is ach, check or card
        method: "cash",
        reference: null,
      },
    },
  });

  // record_vendor_invoice
  const invoiced = await api.POST("/api/commands/record_vendor_invoice", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        vendor_id: id,
        invoice_number: "LS-2025-001",
        invoice_date: "2025-01-20",
        amount_cents: 12500,
        expense_account_id: id,
        description: "January mowing",
      },
    },
  });
  const billId: string | undefined = invoiced.data?.result.bill_id;
  await api.POST("/api/commands/record_vendor_invoice", {
    body: {
      idempotency_key: key,
      // @ts-expect-error expense_account_id is required
      payload: {
        association_id: id,
        vendor_id: id,
        invoice_number: "LS-2025-001",
        invoice_date: "2025-01-20",
        amount_cents: 12500,
        description: "January mowing",
      },
    },
  });

  // close_period. The period is a month written YYYY-MM.
  const closed = await api.POST("/api/commands/close_period", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        period: "2025-01",
      },
    },
  });
  const closingDebitCents: number | undefined =
    closed.data?.result.closing_debit_cents;
  await api.POST("/api/commands/close_period", {
    body: {
      idempotency_key: key,
      // @ts-expect-error period is required
      payload: {
        association_id: id,
      },
    },
  });

  // approve_vendor_bill. The date may be left out: the database then dates
  // the approval.
  const billApproved = await api.POST("/api/commands/approve_vendor_bill", {
    body: {
      idempotency_key: key,
      payload: {
        bill_id: id,
      },
    },
  });
  const approvedOn: string | undefined = billApproved.data?.result.approved_on;
  await api.POST("/api/commands/approve_vendor_bill", {
    body: {
      idempotency_key: key,
      payload: {
        bill_id: id,
        // @ts-expect-error approved_on is a date written YYYY-MM-DD, or null
        approved_on: 20250201,
      },
    },
  });

  // pay_vendor_bill. A check carries its number and no reference.
  const billPaid = await api.POST("/api/commands/pay_vendor_bill", {
    body: {
      idempotency_key: key,
      payload: {
        bill_id: id,
        paid_date: "2025-02-05",
        amount_cents: 12500,
        method: "check",
        check_number: 1001,
      },
    },
  });
  const paymentId: string | undefined = billPaid.data?.result.payment_id;
  await api.POST("/api/commands/pay_vendor_bill", {
    body: {
      idempotency_key: key,
      payload: {
        bill_id: id,
        paid_date: "2025-02-05",
        amount_cents: 12500,
        // @ts-expect-error method is check or ach
        method: "card",
        check_number: 1001,
      },
    },
  });

  // open_bank_account. The account is one of the two cash accounts.
  const opened = await api.POST("/api/commands/open_bank_account", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        account_role: "operating_cash",
        name: "Operating account",
        opened_on: "2025-01-01",
        opening_balance_cents: 14157600,
      },
    },
  });
  const bankAccountId: string | undefined = opened.data?.result.bank_account_id;
  await api.POST("/api/commands/open_bank_account", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error account_role is operating_cash or reserve_cash
        account_role: "expense_bank_fees",
        name: "Operating account",
        opened_on: "2025-01-01",
        opening_balance_cents: 14157600,
      },
    },
  });

  // import_bank_statement. A line has a kind, a direction and an amount.
  const imported = await api.POST("/api/commands/import_bank_statement", {
    body: {
      idempotency_key: key,
      payload: {
        bank_account_id: id,
        period: "2025-01",
        opening_balance_cents: 10000000,
        closing_balance_cents: 10030000,
        lines: [
          {
            posted_date: "2025-01-11",
            kind: "deposit",
            direction: "in",
            amount_cents: 30000,
            reference: "DEP-check-2025-01-10",
            description: "Deposit of check payments received 2025-01-10",
          },
        ],
      },
    },
  });
  const lineCount: number | undefined = imported.data?.result.line_count;
  await api.POST("/api/commands/import_bank_statement", {
    body: {
      idempotency_key: key,
      payload: {
        bank_account_id: id,
        period: "2025-01",
        opening_balance_cents: 10000000,
        closing_balance_cents: 10030000,
        lines: [
          {
            posted_date: "2025-01-11",
            // @ts-expect-error kind is one of the six kinds of bank line
            kind: "wire",
            direction: "in",
            amount_cents: 30000,
            reference: "DEP-check-2025-01-10",
            description: "Deposit of check payments received 2025-01-10",
          },
        ],
      },
    },
  });

  // match_bank_statement
  const matchedStatement = await api.POST(
    "/api/commands/match_bank_statement",
    {
      body: {
        idempotency_key: key,
        payload: {
          statement_id: id,
        },
      },
    },
  );
  const unmatched: number | undefined = matchedStatement.data?.result.unmatched;
  await api.POST("/api/commands/match_bank_statement", {
    body: {
      idempotency_key: key,
      // @ts-expect-error statement_id is required
      payload: {},
    },
  });

  // match_bank_line. The journal lines are a list of ids.
  const matchedLine = await api.POST("/api/commands/match_bank_line", {
    body: {
      idempotency_key: key,
      payload: {
        bank_line_id: id,
        journal_line_ids: [id],
      },
    },
  });
  const matched: number | undefined = matchedLine.data?.result.matched;
  await api.POST("/api/commands/match_bank_line", {
    body: {
      idempotency_key: key,
      payload: {
        bank_line_id: id,
        // @ts-expect-error journal_line_ids is a list of ids
        journal_line_ids: id,
      },
    },
  });

  // record_bank_item
  const recorded = await api.POST("/api/commands/record_bank_item", {
    body: {
      idempotency_key: key,
      payload: {
        bank_line_id: id,
      },
    },
  });
  const bankItemEntryId: string | undefined = recorded.data?.result.entry_id;
  await api.POST("/api/commands/record_bank_item", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error bank_line_id is an id written as a string
        bank_line_id: 56,
      },
    },
  });

  // transfer_between_funds. The amount is cents, above zero.
  const transferred = await api.POST("/api/commands/transfer_between_funds", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        transfer_date: "2025-01-25",
        amount_cents: 2359600,
      },
    },
  });
  const transferEntryId: string | undefined = transferred.data?.result.entry_id;
  await api.POST("/api/commands/transfer_between_funds", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        transfer_date: "2025-01-25",
        // @ts-expect-error amount_cents is a number of cents
        amount_cents: "23596.00",
      },
    },
  });

  // reconcile_bank_account. The result holds the four figures of rule 9.
  const reconciled = await api.POST("/api/commands/reconcile_bank_account", {
    body: {
      idempotency_key: key,
      payload: {
        statement_id: id,
      },
    },
  });
  const inTransitCents: number | undefined =
    reconciled.data?.result.deposits_in_transit_cents;
  await api.POST("/api/commands/reconcile_bank_account", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error the payload names a statement, not a bank account
        bank_account_id: id,
      },
    },
  });

  // receive_invoice_email. The result names the email that was taken in.
  const received = await api.POST("/api/commands/receive_invoice_email", {
    body: {
      idempotency_key: key,
      payload: {
        source_key: "mailbox:42",
        received_date: "2025-03-10",
        from_address: "Greenway Lawn Care <greenway-billing@example.com>",
        subject: "Invoice GW-1001",
        body: "Bill to: Abbott Townhomes",
      },
    },
  });
  const emailId: string | undefined = received.data?.result.email_id;
  await api.POST("/api/commands/receive_invoice_email", {
    body: {
      idempotency_key: key,
      payload: {
        source_key: "mailbox:42",
        received_date: "2025-03-10",
        from_address: "Greenway Lawn Care <greenway-billing@example.com>",
        subject: "Invoice GW-1001",
        // @ts-expect-error the body is text, not a list of lines
        body: ["Bill to: Abbott Townhomes"],
      },
    },
  });

  // log_invoice_coding. No staff role may call it; its body is typed all
  // the same, and a count of tokens is a number.
  const logged = await api.POST("/api/commands/log_invoice_coding", {
    body: {
      idempotency_key: key,
      payload: {
        email_id: id,
        agent_id: id,
        outcome: "needs_person",
        disposition: "declined",
        reason: "no association is named",
        model: "stand-in",
        prompt_version: "stand-in",
        input_tokens: 0,
        output_tokens: 0,
        cache_read_tokens: 0,
        cache_write_tokens: 0,
      },
    },
  });
  const codingId: string | undefined = logged.data?.result.coding_id;
  await api.POST("/api/commands/log_invoice_coding", {
    body: {
      idempotency_key: key,
      payload: {
        email_id: id,
        agent_id: id,
        outcome: "needs_person",
        // @ts-expect-error a disposition is one of the seven
        disposition: "guessed",
        reason: "no association is named",
        model: "stand-in",
        prompt_version: "stand-in",
        input_tokens: 0,
        output_tokens: 0,
        cache_read_tokens: 0,
        cache_write_tokens: 0,
      },
    },
  });

  // invite_owner. The result names the invite and holds no link.
  const invited = await api.POST("/api/commands/invite_owner", {
    body: {
      idempotency_key: key,
      payload: {
        person_id: id,
      },
    },
  });
  const inviteKind: "new" | "reset" | undefined = invited.data?.result.kind;
  await api.POST("/api/commands/invite_owner", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error the payload names a person, not an email
        email: "owner@example.com",
      },
    },
  });

  // set_portal_access. `active` is a boolean.
  const accessSet = await api.POST("/api/commands/set_portal_access", {
    body: {
      idempotency_key: key,
      payload: {
        person_id: id,
        active: false,
      },
    },
  });
  const accessActive: boolean | undefined = accessSet.data?.result.active;
  await api.POST("/api/commands/set_portal_access", {
    body: {
      idempotency_key: key,
      payload: {
        person_id: id,
        // @ts-expect-error active is a boolean, not a word
        active: "false",
      },
    },
  });

  // invite_vendor. The result names the invite and holds no link.
  const vendorInvited = await api.POST("/api/commands/invite_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
      },
    },
  });
  const vendorInviteKind: "new" | "reset" | undefined =
    vendorInvited.data?.result.kind;
  await api.POST("/api/commands/invite_vendor", {
    body: {
      idempotency_key: key,
      payload: {
        // @ts-expect-error the payload names a vendor, not an email
        email: "vendor@example.com",
      },
    },
  });

  // set_vendor_portal_access. `active` is a boolean.
  const vendorAccessSet = await api.POST(
    "/api/commands/set_vendor_portal_access",
    {
      body: {
        idempotency_key: key,
        payload: {
          vendor_id: id,
          active: false,
        },
      },
    },
  );
  const vendorAccessActive: boolean | undefined =
    vendorAccessSet.data?.result.active;
  await api.POST("/api/commands/set_vendor_portal_access", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        // @ts-expect-error active is a boolean, not a word
        active: "false",
      },
    },
  });

  // submit_vendor_invoice: carried out for a login of a vendor, by the
  // vendor portal's own endpoint. No page calls this operation.
  await api.POST("/api/commands/submit_vendor_invoice", {
    body: {
      idempotency_key: key,
      payload: {
        login_id: id,
        association_name: "Abbott Townhomes",
        invoice_number: "GW-1002",
        invoice_date: "2025-03-10",
        amount_cents: 125000,
        description: "Mowing of the common areas",
      },
    },
  });
  await api.POST("/api/commands/submit_vendor_invoice", {
    body: {
      idempotency_key: key,
      payload: {
        login_id: id,
        association_name: "Abbott Townhomes",
        invoice_number: "GW-1002",
        invoice_date: "2025-03-10",
        // @ts-expect-error an amount is whole cents, not a text
        amount_cents: "1,250.00",
        description: "Mowing of the common areas",
      },
    },
  });

  // return_vendor_submission: the submission and the reason its vendor
  // reads.
  await api.POST("/api/commands/return_vendor_submission", {
    body: {
      idempotency_key: key,
      payload: { submission_id: id, reason: "It names another association." },
    },
  });
  await api.POST("/api/commands/return_vendor_submission", {
    body: {
      idempotency_key: key,
      // @ts-expect-error reason is required
      payload: { submission_id: id },
    },
  });

  // adopt_budget. A fiscal year is named by its first month, and each
  // account has an amount for each of its twelve months.
  const adopted = await api.POST("/api/commands/adopt_budget", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        first_month: "2025-01",
        adopted_on: "2025-01-01",
        lines: [
          {
            account_id: id,
            monthly_cents: [
              7078800, 7078800, 7078800, 7078800, 7078800, 7078800, 7078800,
              7078800, 7078800, 7078800, 7078800, 7078800,
            ],
          },
        ],
      },
    },
  });
  const budgetId: string | undefined = adopted.data?.result.budget_id;
  await api.POST("/api/commands/adopt_budget", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        first_month: "2025-01",
        adopted_on: "2025-01-01",
        lines: [
          {
            account_id: id,
            // @ts-expect-error monthly_cents is a list of twelve amounts
            monthly_cents: 7078800,
          },
        ],
      },
    },
  });

  // make_board_packet. A packet is made for a month, with a note or none;
  // the result names the packet and its version, and holds no content.
  const packetMade = await api.POST("/api/commands/make_board_packet", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        period: "2025-02",
        note: null,
      },
    },
  });
  const packetVersion: number | undefined = packetMade.data?.result.version;
  await api.POST("/api/commands/make_board_packet", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        period: "2025-02",
        // @ts-expect-error a note is text or null, not a list of lines
        note: ["Dues are up to date."],
      },
    },
  });

  // record_document. A document is recorded whole, as numbered sections; an
  // amendment names the document it amends, and no other kind does.
  const recordedDocument = await api.POST("/api/commands/record_document", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        kind: "amendment",
        title: "First Amendment to Declaration of Abbott Townhomes",
        effective_date: "2023-01-01",
        amends_document_id: id,
        sections: [
          {
            number: "4.3",
            heading: "Assessments: Late Fees",
            body: "Section 4.3 of the Declaration is replaced in full.",
          },
        ],
      },
    },
  });
  const documentId: string | undefined =
    recordedDocument.data?.result.document_id;
  const sectionCount: number | undefined =
    recordedDocument.data?.result.section_count;
  await api.POST("/api/commands/record_document", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error kind is one of the six kinds of document
        kind: "policy",
        title: "Declaration of Abbott Townhomes",
        effective_date: "2020-01-01",
        amends_document_id: null,
        sections: [
          {
            number: "1.1",
            heading: "Definitions: Terms",
            body: "What the words mean.",
          },
        ],
      },
    },
  });

  // open_next_year, of M1 child 9. The caller names the month it expects
  // to be the first new one.
  const yearOpened = await api.POST("/api/commands/open_next_year", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, first_period: "2026-01" },
    },
  });
  const periodsCreated: number | undefined =
    yearOpened.data?.result.periods_created;
  await api.POST("/api/commands/open_next_year", {
    body: {
      idempotency_key: key,
      // @ts-expect-error first_period is required
      payload: { association_id: id },
    },
  });

  // close_fiscal_year, of M1 child 9. A fiscal year is named by its first
  // month, and the closing entry's id is null when the year had nothing
  // to close.
  const yearClosed = await api.POST("/api/commands/close_fiscal_year", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, fiscal_year: "2025-01" },
    },
  });
  const closingEntryId: string | null | undefined =
    yearClosed.data?.result.closing_entry_id;
  const firstFundNetCents: number | undefined =
    yearClosed.data?.result.funds[0]?.net_cents;
  await api.POST("/api/commands/close_fiscal_year", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error fiscal_year is a month written YYYY-MM
        fiscal_year: 2025,
      },
    },
  });

  // receive_lender_questionnaire. A lender's questions for one home, as a
  // list of texts.
  const receivedQuestionnaire = await api.POST(
    "/api/commands/receive_lender_questionnaire",
    {
      body: {
        idempotency_key: key,
        payload: {
          association_id: id,
          unit_id: id,
          lender_name: "Larkmoor Home Loans",
          received_date: "2025-03-10",
          questions: ["How many units are in the project?"],
        },
      },
    },
  );
  const questionnaireId: string | undefined =
    receivedQuestionnaire.data?.result.questionnaire_id;
  await api.POST("/api/commands/receive_lender_questionnaire", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        unit_id: id,
        lender_name: "Larkmoor Home Loans",
        received_date: "2025-03-10",
        // @ts-expect-error questions is a list of texts
        questions: "How many units are in the project?",
      },
    },
  });
  // The four it gained (docs/specs/w1-when-it-is-due.md): the day the
  // lender asks for the answers by, and the lender's contact. Each is
  // optional: the calls above send none of them.
  await api.POST("/api/commands/receive_lender_questionnaire", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        unit_id: id,
        lender_name: "Tessway Mortgage",
        received_date: "2025-03-12",
        questions: ["How many units are in the project?"],
        return_by: "2025-03-26",
        contact_name: "Marlow Quince",
        contact_email: "marlow.quince@example.com",
        contact_phone: "555-0147",
      },
    },
  });

  // finalize_lender_questionnaire. An answer has one of three labels, and
  // a source is a section of a document or a figure of the data sheet.
  const finalizedQuestionnaire = await api.POST(
    "/api/commands/finalize_lender_questionnaire",
    {
      body: {
        idempotency_key: key,
        payload: {
          questionnaire_id: id,
          as_of: "2025-02",
          answers: [
            {
              question: 1,
              label: "supported",
              answer: "The project has 272 units.",
              value: "272",
              sources: [
                { kind: "figure", figure: "units_total", value: "272" },
                { kind: "section", document_id: id, section: "2.1" },
              ],
            },
            {
              question: 2,
              label: "not_found",
              answer: "Nothing on file answers this question.",
              value: null,
              sources: [],
            },
          ],
        },
      },
    },
  );
  const answerSheetId: string | undefined =
    finalizedQuestionnaire.data?.result.answer_sheet_id;
  await api.POST("/api/commands/finalize_lender_questionnaire", {
    body: {
      idempotency_key: key,
      payload: {
        questionnaire_id: id,
        as_of: "2025-02",
        answers: [
          {
            question: 1,
            // @ts-expect-error label is one of the three labels
            label: "confirmed",
            answer: "The project has 272 units.",
            value: "272",
            sources: [],
          },
        ],
      },
    },
  });

  // record_vendor_tax_form. The payload holds the day the form was
  // received and one of the seven classifications, and no field of text:
  // no taxpayer number can be put into it.
  const taxForm = await api.POST("/api/commands/record_vendor_tax_form", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        received_on: "2024-10-11",
        tax_classification: "limited_liability_company",
      },
    },
  });
  const taxFormId: string | undefined = taxForm.data?.result.tax_form_id;
  await api.POST("/api/commands/record_vendor_tax_form", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        received_on: "2024-10-11",
        // @ts-expect-error tax_classification is one of the seven
        tax_classification: "llc",
      },
    },
  });

  // record_vendor_insurance. The kind of cover is one of two.
  const certificate = await api.POST("/api/commands/record_vendor_insurance", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        kind: "general_liability",
        carrier: "Alderwick Casualty Mutual",
        policy_number: "DEMO-GL-000001",
        expires_on: "2031-06-01",
      },
    },
  });
  const certificateId: string | undefined =
    certificate.data?.result.certificate_id;
  await api.POST("/api/commands/record_vendor_insurance", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        // @ts-expect-error kind is one of the two kinds of cover
        kind: "umbrella",
        carrier: "Alderwick Casualty Mutual",
        policy_number: "DEMO-GL-000001",
        expires_on: "2031-06-01",
      },
    },
  });

  // set_liability_requirement. Each amount may be null, and none is left out.
  const required = await api.POST("/api/commands/set_liability_requirement", {
    body: {
      idempotency_key: key,
      payload: {
        certificate_required: true,
        least_each_cents: 100_000_000,
        least_total_cents: null,
      },
    },
  });
  const requirementId: string | undefined =
    required.data?.result.requirement_id;

  // record_insurance_certificate. Both kinds of cover go in one call.
  const both = await api.POST("/api/commands/record_insurance_certificate", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        insured_name: "Harris Group",
        also_insured: ["Alder Management"],
        covers: [
          {
            kind: "general_liability",
            carrier: "Alderwick Casualty Mutual",
            policy_number: "DEMO-GL-000001",
            begins_on: "2026-06-01",
            expires_on: "2031-06-01",
            each_occurrence_cents: 100_000_000,
            total_cents: 200_000_000,
          },
          {
            // @ts-expect-error kind is one of the two kinds of cover
            kind: "umbrella",
            carrier: "Alderwick Casualty Mutual",
            policy_number: "DEMO-WC-000001",
            begins_on: "2026-06-01",
            expires_on: "2031-06-01",
            each_occurrence_cents: null,
            total_cents: null,
          },
        ],
      },
    },
  });
  const certificateIds: string[] | undefined =
    both.data?.result.certificate_ids;

  // record_vendor_license.
  const license = await api.POST("/api/commands/record_vendor_license", {
    body: {
      idempotency_key: key,
      payload: {
        vendor_id: id,
        license_number: "DEMO-LIC-000001",
        issued_by: "Demo licensing board",
        expires_on: "2031-06-01",
      },
    },
  });
  const licenseId: string | undefined = license.data?.result.license_id;
  await api.POST("/api/commands/record_vendor_license", {
    body: {
      idempotency_key: key,
      // @ts-expect-error issued_by is required
      payload: {
        vendor_id: id,
        license_number: "DEMO-LIC-000001",
        expires_on: "2031-06-01",
      },
    },
  });

  // mark_email_recorded: the email, and no bill. The command names the
  // bill that stands under the email's key.
  const byHand = await api.POST("/api/commands/mark_email_recorded", {
    body: { idempotency_key: key, payload: { email_id: id } },
  });
  const handlingId: string | undefined = byHand.data?.result.handling_id;
  const recordedBillId: string | undefined = byHand.data?.result.bill_id;
  await api.POST("/api/commands/mark_email_recorded", {
    body: {
      idempotency_key: key,
      // @ts-expect-error email_id is required
      payload: {},
    },
  });

  // mark_email_set_aside. The note has a default of null, and the screens
  // always send it: the few words for `other`, and null otherwise.
  const setAside = await api.POST("/api/commands/mark_email_set_aside", {
    body: {
      idempotency_key: key,
      payload: { email_id: id, reason: "other", note: "A newsletter" },
    },
  });
  const setAsideId: string | undefined = setAside.data?.result.handling_id;
  await api.POST("/api/commands/mark_email_set_aside", {
    body: {
      idempotency_key: key,
      // @ts-expect-error a reason is one of the four
      payload: { email_id: id, reason: "spam", note: null },
    },
  });

  // mark_emails_different.
  const different = await api.POST("/api/commands/mark_emails_different", {
    body: {
      idempotency_key: key,
      payload: { email_id: id, other_email_id: id },
    },
  });
  const differentId: string | undefined =
    different.data?.result.different_invoices_id;
  await api.POST("/api/commands/mark_emails_different", {
    body: {
      idempotency_key: key,
      // @ts-expect-error other_email_id is required
      payload: { email_id: id },
    },
  });

  // record_vendor_bill_due_day. A bill and the day it is due.
  const dueDay = await api.POST("/api/commands/record_vendor_bill_due_day", {
    body: {
      idempotency_key: key,
      payload: { bill_id: id, due_date: "2025-03-25" },
    },
  });
  const dueDayId: string | undefined = dueDay.data?.result.due_day_id;
  await api.POST("/api/commands/record_vendor_bill_due_day", {
    body: {
      idempotency_key: key,
      // @ts-expect-error due_date is required
      payload: { bill_id: id },
    },
  });

  // set_staff_name. Both keys are required: a call says what it means, a
  // name or null for a removal.
  const named = await api.POST("/api/commands/set_staff_name", {
    body: {
      idempotency_key: key,
      payload: { staff_user_id: id, name: "Dana Whitcombe" },
    },
  });
  const nameSet: string | null | undefined = named.data?.result.name;
  await api.POST("/api/commands/set_staff_name", {
    body: {
      idempotency_key: key,
      // @ts-expect-error name is required, and is a text or null
      payload: { staff_user_id: id },
    },
  });

  // review_bank_reconciliation, of who checked and what was sent: the
  // reconciliation and nothing else.
  const reviewed = await api.POST("/api/commands/review_bank_reconciliation", {
    body: { idempotency_key: key, payload: { reconciliation_id: id } },
  });
  const reviewId: string | undefined = reviewed.data?.result.review_id;
  await api.POST("/api/commands/review_bank_reconciliation", {
    body: {
      idempotency_key: key,
      // @ts-expect-error a review names a reconciliation, not a statement
      payload: { statement_id: id },
    },
  });

  // record_packet_given: the packet, the day, one of four ways and to
  // whom.
  const given = await api.POST("/api/commands/record_packet_given", {
    body: {
      idempotency_key: key,
      payload: {
        board_packet_id: id,
        given_on: "2025-03-10",
        method: "meeting",
        given_to: "The five directors",
      },
    },
  });
  const packetDeliveryId: string | undefined = given.data?.result.delivery_id;
  await api.POST("/api/commands/record_packet_given", {
    body: {
      idempotency_key: key,
      payload: {
        board_packet_id: id,
        given_on: "2025-03-10",
        // @ts-expect-error method is email, meeting, portal or paper
        method: "fax",
        given_to: "The five directors",
      },
    },
  });

  // record_packet_ratified: the packet and the day of the meeting.
  const ratified = await api.POST("/api/commands/record_packet_ratified", {
    body: {
      idempotency_key: key,
      payload: { board_packet_id: id, ratified_on: "2025-03-20" },
    },
  });
  const ratificationId: string | undefined =
    ratified.data?.result.ratification_id;
  await api.POST("/api/commands/record_packet_ratified", {
    body: {
      idempotency_key: key,
      // @ts-expect-error ratified_on is required
      payload: { board_packet_id: id },
    },
  });

  // record_answer_sheet_sent: the sheet, the day, one of four ways and to
  // whom.
  const sent = await api.POST("/api/commands/record_answer_sheet_sent", {
    body: {
      idempotency_key: key,
      payload: {
        answer_sheet_id: id,
        sent_on: "2025-03-10",
        method: "lender_portal",
        sent_to: "Larkmoor Home Loans",
      },
    },
  });
  const sheetDeliveryId: string | undefined = sent.data?.result.delivery_id;
  await api.POST("/api/commands/record_answer_sheet_sent", {
    body: {
      idempotency_key: key,
      payload: {
        answer_sheet_id: id,
        sent_on: "2025-03-10",
        // @ts-expect-error method is email, lender_portal, fax or mail
        method: "meeting",
        sent_to: "Larkmoor Home Loans",
      },
    },
  });

  // record_inspection_rule, of inspections by hand: one section of one
  // document as the rule of one kind. The pickup weekday has a default of
  // null, and the screens always send it: a number for trash containers,
  // and null otherwise.
  const ruleLine = await api.POST("/api/commands/record_inspection_rule", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        kind: "trash_containers",
        document_id: id,
        section_number: "4.2",
        pickup_weekday: 1,
        in_force: true,
      },
    },
  });
  const ruleId: string | undefined = ruleLine.data?.result.rule_id;
  await api.POST("/api/commands/record_inspection_rule", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        // @ts-expect-error kind is one of the six kinds of rule
        kind: "fences",
        document_id: id,
        section_number: "4.2",
        pickup_weekday: null,
        in_force: true,
      },
    },
  });

  // start_inspection_round: the association and the day it was walked.
  const round = await api.POST("/api/commands/start_inspection_round", {
    body: {
      idempotency_key: key,
      payload: { association_id: id, walked_on: "2025-02-12" },
    },
  });
  const roundId: string | undefined = round.data?.result.round_id;
  await api.POST("/api/commands/start_inspection_round", {
    body: {
      idempotency_key: key,
      // @ts-expect-error walked_on is required
      payload: { association_id: id },
    },
  });

  // add_inspection_photograph: the bytes are named by their SHA-256 and
  // their count, and never stand in the payload. The page does not call
  // this operation: it sends a file to the endpoint below.
  const added = await api.POST("/api/commands/add_inspection_photograph", {
    body: {
      idempotency_key: key,
      payload: {
        round_id: id,
        unit_id: id,
        sha256:
          "0000000000000000000000000000000000000000000000000000000000000000",
        byte_count: 1,
      },
    },
  });
  const addedPhotographId: string | undefined =
    added.data?.result.photograph_id;
  await api.POST("/api/commands/add_inspection_photograph", {
    body: {
      idempotency_key: key,
      payload: {
        round_id: id,
        unit_id: id,
        sha256:
          "0000000000000000000000000000000000000000000000000000000000000000",
        // @ts-expect-error byte_count is a number
        byte_count: "1",
      },
    },
  });

  // The endpoint that takes a file: a round, a home and the file as text,
  // with no `payload` object. It answers as the command does.
  const uploaded = await api.POST("/api/inspection-photographs", {
    body: {
      idempotency_key: key,
      round_id: id,
      unit_id: id,
      image_base64: "iVBORw0KGgo=",
    },
  });
  const uploadedWidth: number | undefined = uploaded.data?.result.width;
  const uploadErrorCode: string | undefined = uploaded.error?.error_code;
  await api.POST("/api/inspection-photographs", {
    // @ts-expect-error image_base64 is required
    body: { idempotency_key: key, round_id: id, unit_id: id },
  });

  // withdraw_inspection_photograph: the photograph and why.
  const withdrawn = await api.POST(
    "/api/commands/withdraw_inspection_photograph",
    {
      body: {
        idempotency_key: key,
        payload: { photograph_id: id, why: "Added to the wrong home" },
      },
    },
  );
  const withdrawalId: string | undefined = withdrawn.data?.result.withdrawal_id;
  await api.POST("/api/commands/withdraw_inspection_photograph", {
    body: {
      idempotency_key: key,
      // @ts-expect-error why is required
      payload: { photograph_id: id },
    },
  });

  // record_inspection_finding: the photograph, one of the six kinds and
  // what is seen.
  const finding = await api.POST("/api/commands/record_inspection_finding", {
    body: {
      idempotency_key: key,
      payload: {
        photograph_id: id,
        kind: "lawn",
        observation: "The front lawn has not been mowed.",
      },
    },
  });
  const findingViolationId: string | undefined =
    finding.data?.result.violation_id;
  const findingOpened: boolean | undefined = finding.data?.result.opened;
  await api.POST("/api/commands/record_inspection_finding", {
    body: {
      idempotency_key: key,
      payload: {
        photograph_id: id,
        // @ts-expect-error kind is one of the six kinds of rule
        kind: "paint",
        observation: "The front lawn has not been mowed.",
      },
    },
  });

  // make_violation_notice: the violation, the two days and the digest of
  // the draft the person read. The digest has a default of null, and the
  // screens always send the draft's.
  const notice = await api.POST("/api/commands/make_violation_notice", {
    body: {
      idempotency_key: key,
      payload: {
        violation_id: id,
        notice_date: "2025-02-14",
        cure_by: "2025-02-28",
        letter_sha256:
          "0000000000000000000000000000000000000000000000000000000000000000",
      },
    },
  });
  const noticeNumber: number | undefined = notice.data?.result.number;
  await api.POST("/api/commands/make_violation_notice", {
    body: {
      idempotency_key: key,
      // @ts-expect-error cure_by is required
      payload: { violation_id: id, notice_date: "2025-02-14" },
    },
  });

  // close_violation: the violation, one of two reasons, the photograph
  // that shows it put right, or null, and a note. The note has a default
  // of an empty text, and the screens always send it. `from_readings` has
  // a default of false: it is true only in a proposal the agent's runner
  // makes, and the form that closes a violation by hand always sends
  // false, which the server leaves out of what it stores.
  const closing = await api.POST("/api/commands/close_violation", {
    body: {
      idempotency_key: key,
      payload: {
        violation_id: id,
        reason: "cured",
        photograph_id: id,
        note: "",
        from_readings: false,
      },
    },
  });
  const closingId: string | undefined = closing.data?.result.closing_id;
  await api.POST("/api/commands/close_violation", {
    body: {
      idempotency_key: key,
      payload: {
        violation_id: id,
        // @ts-expect-error reason is cured or withdrawn
        reason: "paid",
        photograph_id: null,
        note: "Recorded by mistake",
        from_readings: false,
      },
    },
  });

  // record_photograph_looked_at: the photograph and a note, which may be
  // empty and which the screens always send.
  const look = await api.POST("/api/commands/record_photograph_looked_at", {
    body: {
      idempotency_key: key,
      payload: { photograph_id: id, note: "" },
    },
  });
  const lookId: string | undefined = look.data?.result.look_id;
  await api.POST("/api/commands/record_photograph_looked_at", {
    body: {
      idempotency_key: key,
      // @ts-expect-error photograph_id is required
      payload: { note: "Nothing more to record." },
    },
  });

  // receive_owner_email: an owner's email as it came, under a key of the
  // source's own. The subject may be empty, and the screens always send
  // it.
  const ownerEmail = await api.POST("/api/commands/receive_owner_email", {
    body: {
      idempotency_key: key,
      payload: {
        source_key: "form:9f1c2a4e-typecheck",
        received_date: "2025-03-10",
        from_address: "Dana Whitcombe <dana.whitcombe@example.com>",
        subject: "",
        body: "May I keep a second dog?",
      },
    },
  });
  const ownerEmailId: string | undefined = ownerEmail.data?.result.email_id;
  await api.POST("/api/commands/receive_owner_email", {
    body: {
      idempotency_key: key,
      // @ts-expect-error body is required
      payload: {
        source_key: "form:9f1c2a4e-typecheck",
        received_date: "2025-03-10",
        from_address: "dana.whitcombe@example.com",
        subject: "A second dog",
      },
    },
  });

  // finalize_owner_reply: the email, the association whose documents the
  // reply may cite, the home whose account it may cite, or null, the
  // parts, each an answer with a section or a figure it rests on, and the
  // digest of the letter the person read. The home and a part's point
  // each have a default of null, and the screens always send them.
  const ownerReply = await api.POST("/api/commands/finalize_owner_reply", {
    body: {
      idempotency_key: key,
      payload: {
        email_id: id,
        association_id: id,
        unit_id: null,
        parts: [
          {
            point: "A second dog",
            answer: "An owner may keep two pets.",
            sources: [
              { kind: "section", document_id: id, section: "7.2" },
              { kind: "figure", figure: "owed", value: "$125.00" },
            ],
          },
          { point: null, answer: "Thank you for writing.", sources: [] },
        ],
        letter_sha256:
          "0000000000000000000000000000000000000000000000000000000000000000",
      },
    },
  });
  const ownerReplyId: string | undefined = ownerReply.data?.result.reply_id;
  const ownerLetterSha256: string | undefined =
    ownerReply.data?.result.letter_sha256;
  await api.POST("/api/commands/finalize_owner_reply", {
    body: {
      idempotency_key: key,
      payload: {
        email_id: id,
        association_id: id,
        unit_id: null,
        parts: [
          {
            point: null,
            answer: "An owner may keep two pets.",
            // @ts-expect-error a source is a section or a figure
            sources: [{ kind: "page", document_id: id, section: "7.2" }],
          },
        ],
        letter_sha256:
          "0000000000000000000000000000000000000000000000000000000000000000",
      },
    },
  });

  // set_owner_email_aside. The note has a default of null, and the
  // screens always send it: the few words for `other`, and null
  // otherwise.
  const ownerAside = await api.POST("/api/commands/set_owner_email_aside", {
    body: {
      idempotency_key: key,
      payload: { email_id: id, reason: "other", note: "Asked by phone" },
    },
  });
  const ownerAsideId: string | undefined = ownerAside.data?.result.handling_id;
  await api.POST("/api/commands/set_owner_email_aside", {
    body: {
      idempotency_key: key,
      // @ts-expect-error a reason is one of the five
      payload: { email_id: id, reason: "spam", note: null },
    },
  });

  // ask_owner_question: the login that asks, the home and the text. Only
  // the portal's own endpoint sends it: no staff role holds it.
  const asked = await api.POST("/api/commands/ask_owner_question", {
    body: {
      idempotency_key: key,
      payload: {
        portal_user_id: id,
        unit_id: id,
        text: "May I keep a second cat?",
      },
    },
  });
  const askedQuestionId: string | undefined = asked.data?.result.question_id;
  await api.POST("/api/commands/ask_owner_question", {
    body: {
      idempotency_key: key,
      // @ts-expect-error text is required
      payload: { portal_user_id: id, unit_id: id },
    },
  });

  // reply_to_owner_question: the question and the reply.
  const repliedTo = await api.POST("/api/commands/reply_to_owner_question", {
    body: {
      idempotency_key: key,
      payload: { question_id: id, reply: "Yes, two cats are allowed." },
    },
  });
  const questionReplyId: string | undefined =
    repliedTo.data?.result.handling_id;
  await api.POST("/api/commands/reply_to_owner_question", {
    body: {
      idempotency_key: key,
      // @ts-expect-error reply is required
      payload: { question_id: id },
    },
  });

  // close_owner_question: the question alone.
  const closedOne = await api.POST("/api/commands/close_owner_question", {
    body: { idempotency_key: key, payload: { question_id: id } },
  });
  const questionClosingId: string | undefined =
    closedOne.data?.result.handling_id;
  await api.POST("/api/commands/close_owner_question", {
    body: {
      idempotency_key: key,
      // @ts-expect-error question_id is required
      payload: {},
    },
  });

  // submit_architectural_request: the login that asks, the home, the kind,
  // the text and the earlier request it follows, or null. Only the portal's
  // own endpoint sends it: no staff role holds it.
  const change = await api.POST("/api/commands/submit_architectural_request", {
    body: {
      idempotency_key: key,
      payload: {
        portal_user_id: id,
        unit_id: id,
        kind: "fence",
        text: "A cedar fence at the back.",
        follows_id: null,
      },
    },
  });
  const changeRequestId: string | undefined = change.data?.result.request_id;
  await api.POST("/api/commands/submit_architectural_request", {
    body: {
      idempotency_key: key,
      payload: {
        portal_user_id: id,
        unit_id: id,
        // @ts-expect-error a kind is one of the seven
        kind: "pool",
        text: "A pool.",
        follows_id: null,
      },
    },
  });

  // record_architectural_decide_by_day: the request and the day.
  const decideBy = await api.POST(
    "/api/commands/record_architectural_decide_by_day",
    {
      body: {
        idempotency_key: key,
        payload: { request_id: id, day: "2025-04-30" },
      },
    },
  );
  const decideById: string | undefined = decideBy.data?.result.decide_by_id;
  await api.POST("/api/commands/record_architectural_decide_by_day", {
    body: {
      idempotency_key: key,
      // @ts-expect-error day is required
      payload: { request_id: id },
    },
  });

  // decide_architectural_request: the request, the record it takes the place
  // of or null, what was decided, and the fields that go with it.
  const decided = await api.POST("/api/commands/decide_architectural_request", {
    body: {
      idempotency_key: key,
      payload: {
        request_id: id,
        replaces_id: null,
        outcome: "denied",
        decided_by: "board",
        decided_on: "2025-04-02",
        document_id: id,
        section_number: "7.1",
        text: "The fence is too high.",
      },
    },
  });
  const decisionId: string | undefined = decided.data?.result.decision_id;
  await api.POST("/api/commands/decide_architectural_request", {
    body: {
      idempotency_key: key,
      // @ts-expect-error replaces_id is required
      payload: { request_id: id, outcome: "closed", text: "Sent twice." },
    },
  });

  // save_reserve_plan: the month, the name, the assumptions, the things to be
  // replaced and the three options, each of which can be null.
  const reservePlan = await api.POST("/api/commands/save_reserve_plan", {
    body: {
      idempotency_key: key,
      payload: {
        association_id: id,
        period: "2025-12",
        name: "The roof in 2029",
        last_year: 2035,
        floor_cents: null,
        contribution_yearly_cents: 1_443_600,
        contribution_change_bps: 0,
        interest_bps: 150,
        cost_change_bps: 600,
        components: [
          {
            name: "Roofing",
            cost_cents: 6_735_440,
            cost_year: 2023,
            due_year: 2029,
            every_years: null,
            document_id: null,
            section_number: null,
            source_gives_cost_year: null,
          },
        ],
        question: 0,
        raise_dues: { from_year: 2027, yearly_cents: null },
        special_assessment: null,
        wait: null,
      },
    },
  });
  const reservePlanId: string | undefined =
    reservePlan.data?.result.reserve_plan_id;
  await api.POST("/api/commands/save_reserve_plan", {
    body: {
      idempotency_key: key,
      // @ts-expect-error the rates and the rest have no default
      payload: { association_id: id, period: "2025-12", name: "No rates" },
    },
  });

  // The three commands of the agent's track record: a check with a bill or
  // with none, a ruling and a mistake.
  const checkedBill = await api.POST("/api/commands/check_invoice_coding", {
    body: {
      idempotency_key: key,
      payload: {
        email_id: id,
        not_a_bill: false,
        bill: {
          association_id: id,
          vendor_id: id,
          invoice_number: "GW-1002",
          invoice_date: "2025-03-10",
          amount_cents: 105000,
          expense_account_id: id,
        },
      },
    },
  });
  const checkId: string | undefined = checkedBill.data?.result.check_id;
  await api.POST("/api/commands/check_invoice_coding", {
    body: {
      idempotency_key: key,
      // @ts-expect-error bill is required, and null where there is none
      payload: { email_id: id, not_a_bill: true },
    },
  });

  const ruled = await api.POST("/api/commands/settle_invoice_check", {
    body: {
      idempotency_key: key,
      payload: { check_id: id, verdict: "agent_wrong" },
    },
  });
  const rulingId: string | undefined = ruled.data?.result.ruling_id;
  await api.POST("/api/commands/settle_invoice_check", {
    body: {
      idempotency_key: key,
      // @ts-expect-error a verdict is one of the two
      payload: { check_id: id, verdict: "both_right" },
    },
  });

  const reported = await api.POST("/api/commands/report_invoice_mistake", {
    body: {
      idempotency_key: key,
      payload: { email_id: id, fields: ["amount"], note: null },
    },
  });
  const mistakeId: string | undefined = reported.data?.result.mistake_id;
  await api.POST("/api/commands/report_invoice_mistake", {
    body: {
      idempotency_key: key,
      // @ts-expect-error a field is one of the seven
      payload: { email_id: id, fields: ["colour"], note: null },
    },
  });

  return {
    associationId,
    errorCode,
    vendorId,
    approved,
    openingEntryId,
    entryId,
    appliedCents,
    prepaidCents,
    billId,
    closingDebitCents,
    approvedOn,
    paymentId,
    bankAccountId,
    lineCount,
    unmatched,
    matched,
    bankItemEntryId,
    transferEntryId,
    inTransitCents,
    emailId,
    codingId,
    inviteKind,
    accessActive,
    vendorInviteKind,
    vendorAccessActive,
    budgetId,
    packetVersion,
    documentId,
    sectionCount,
    periodsCreated,
    closingEntryId,
    firstFundNetCents,
    questionnaireId,
    answerSheetId,
    taxFormId,
    requirementId,
    certificateIds,
    certificateId,
    licenseId,
    handlingId,
    recordedBillId,
    setAsideId,
    differentId,
    dueDayId,
    nameSet,
    reviewId,
    packetDeliveryId,
    ratificationId,
    sheetDeliveryId,
    ruleId,
    roundId,
    addedPhotographId,
    uploadedWidth,
    uploadErrorCode,
    withdrawalId,
    findingViolationId,
    findingOpened,
    noticeNumber,
    closingId,
    lookId,
    ownerEmailId,
    ownerReplyId,
    ownerLetterSha256,
    ownerAsideId,
    askedQuestionId,
    questionReplyId,
    questionClosingId,
    changeRequestId,
    decideById,
    decisionId,
    reservePlanId,
    checkId,
    rulingId,
    mistakeId,
  };
}
