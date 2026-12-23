// The one table of states (docs/specs/u3-one-set-of-words.md, U3-8 and
// U3-9): each state's words and colour are the spec's, the colour says who
// must act, and no page writes a state's words or its class.
import { expect, test } from "vitest";
import * as bank from "./pages/Bank";
import * as reports from "./pages/BoardReports";
import * as inbox from "./pages/InvoiceInbox";
import * as questionnaires from "./pages/Questionnaires";
import {
  ASSOCIATION_KIND,
  BOARD_COUNT,
  type Colour,
  NOT_FINISHED,
  pillClass,
  pillOf,
  runState,
  STATES,
  type State,
  UNPAID,
} from "./states";

/**
 * The files of the screens, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the style sheet's test describes its own. Vitest runs in `web/`.
 */
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string): string[];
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

/** A file without its comments. */
function code(path: string): string {
  return read(path)
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*\/\/.*$/gm, "");
}

// The two tables of part 2 of the spec, written out: each state by the
// value the server stores or sends, with its words and its colour.
const TABLE: Record<string, Record<string, [string, Colour]>> = {
  // A bill, on Bills and on a vendor's page.
  bill: {
    open: ["To approve", "amber"],
    approved: ["To pay", "amber"],
    paid: ["Paid", "green"],
  },
  // An invoice email, in the inbox and on the Agents page.
  email: {
    new: ["New", "blue"],
    proposed: ["To decide", "amber"],
    needs_person: ["Needs a person", "amber"],
    approved: ["Approved", "green"],
    rejected: ["Rejected", "grey"],
    recorded_by_hand: ["Recorded by hand", "green"],
    set_aside: ["Set aside", "grey"],
  },
  // An invoice email picked for a check, whose bill a person is still to enter.
  invoiceCheck: {
    to_check: ["To check", "amber"],
  },
  // A lender questionnaire, on its page and on the Agents page.
  questionnaire: {
    new: ["New", "blue"],
    drafted: ["To decide", "amber"],
    needs_person: ["Needs a person", "amber"],
    finalized: ["Finalized", "green"],
  },
  // An answer's label.
  answerLabel: {
    supported: ["Supported", "green"],
    needs_confirmation: ["Needs confirmation", "amber"],
    not_found: ["Not found", "grey"],
  },
  // A source of an answer that a person must change.
  answerSource: {
    replaced: ["Source replaced", "amber"],
    changed: ["Changed since the draft", "amber"],
  },
  // A drafted report, on its page and on the Agents page.
  report: {
    pending: ["To decide", "amber"],
    approved: ["Made as drafted", "green"],
    rejected: ["Not used", "grey"],
    needs_person: ["Needs a person", "amber"],
  },
  // A preparation of a close.
  preparation: {
    waiting: ["To decide", "amber"],
    changed: ["Out of date", "amber"],
    closed: ["Closed", "green"],
    not_used: ["Not used", "grey"],
    needs_person: ["Needs a person", "amber"],
  },
  // A step of a preparation.
  closeStep: {
    pending: ["To decide", "amber"],
    approved: ["Approved", "green"],
    rejected: ["Rejected", "grey"],
  },
  // A condition of a close.
  closeCondition: {
    holds: ["Holds", "green"],
    stops: ["Stops the close", "amber"],
  },
  // A step of a run: its word for a screen reader and the tint of its
  // result. `rejected` is a step that proposes and was sent as `flagged`.
  runStep: {
    done: ["Done", "green"],
    waiting: ["To decide", "amber"],
    flagged: ["Needs a person", "amber"],
    rejected: ["Rejected", "grey"],
  },
  // A month.
  month: {
    open: ["Open", "blue"],
    closed: ["Closed", "green"],
  },
  // A reconciliation: the two that wait, on Work and on the Bank page, and
  // the one that stands, on the Bank page (docs/specs/u6-money-pages.md),
  // which wrote "Reconciled" on green itself until the two pieces were
  // joined.
  reconciliation: {
    none: ["Not reconciled", "amber"],
    stale: ["Needs reconciling again", "amber"],
    current: ["Reconciled", "green"],
  },
  // The books of an association, in the list and in the header.
  books: {
    no_books: ["No books yet", "grey"],
    no_month_closed: ["No month closed", "grey"],
    no_month_open: ["No month open", "grey"],
  },
  // An owner's access.
  ownerAccess: {
    active: ["Active", "green"],
    disabled: ["Disabled", "grey"],
    none: ["No login", "grey"],
  },
  // A section of a document.
  section: {
    replaced: ["Replaced", "grey"],
  },
  // A vendor that is not active. "Active" went with the vendors' records
  // (docs/specs/v2-vendor-records.md): a vendor's standing says what there
  // is to say, and `vendor` holds `inactive` alone.
  vendor: {
    inactive: ["Inactive", "grey"],
  },
  // A vendor's standing, where its words are fixed.
  vendorStanding: {
    no_tax_form: ["No tax form on file", "amber"],
    // Of docs/specs/v3-insurance-required.md, and `insurance_below` after it.
    insurance_missing: ["No liability insurance on file", "amber"],
    insurance_expired: ["Insurance expired", "amber"],
    license_expired: ["License expired", "amber"],
    insurance_below: ["Insurance below what is required", "amber"],
  },
  // A certificate or a license that has run out.
  vendorRecord: {
    expired: ["Expired", "amber"],
  },
  // How a call ended, in the Audit log and in a run's trail.
  outcome: {
    executed: ["Done", "grey"],
    proposed: ["Proposed", "grey"],
    held_over_cap: ["Held: over the spend cap", "grey"],
    blocked_off: ["Refused: turned off for agents", "red"],
    denied_permission: ["Refused: not allowed", "red"],
    rejected_invalid: ["Refused: not valid", "red"],
    failed: ["Failed", "red"],
  },
  // A thing that waits past the day it is due by: a bill, a questionnaire
  // and a row of Work (docs/specs/w1-when-it-is-due.md).
  due: {
    overdue: ["Overdue", "amber"],
  },
  // A violation, in the list of an association's violations and on its
  // own pane (docs/specs/m4-7-1-inspections.md).
  violation: {
    to_notice: ["Needs a notice", "amber"],
    noticed: ["Notice made", "blue"],
    cured: ["Put right", "green"],
    withdrawn: ["Withdrawn", "grey"],
  },
  // A photograph of a round, in one of the five states the reading of the
  // photographs gave it (docs/specs/m4-7-2-photograph-reading.md).
  photograph: {
    needs_person: ["Needs a person", "amber"],
    finding_proposed: ["Finding proposed", "amber"],
    finding_recorded: ["Finding recorded", "blue"],
    nothing_found: ["Nothing found", "green"],
    not_read: ["Not read", "grey"],
  },
  // An owner's email, in one of the three states owners' emails gave it
  // (docs/specs/m4-2-1-owner-emails.md) or of the two the Owner reply
  // agent gives it (docs/specs/m4-2-2-owner-reply-agent.md).
  ownerEmail: {
    new: ["To answer", "amber"],
    drafted: ["To decide", "amber"],
    needs_person: ["Needs a person", "amber"],
    replied: ["Replied", "green"],
    set_aside: ["Set aside", "grey"],
  },
  // A question an owner asked in the portal
  // (docs/specs/m4-3-homeowner-assistant.md).
  ownerQuestion: {
    new: ["To answer", "amber"],
    to_approve: ["To decide", "amber"],
    needs_person: ["Needs a person", "amber"],
    answered: ["Answered", "green"],
    replied: ["Replied", "green"],
    closed: ["Closed", "grey"],
  },
  // A vendor's invoice, on the vendor's own page, in one of the three
  // states a vendor's own view gave it
  // (docs/specs/m3-5-a-vendors-own-view.md).
  vendorInvoice: {
    received: ["Received", "blue"],
    approved: ["Approved", "blue"],
    paid: ["Paid", "green"],
  },
  // An invoice a vendor sent, on the staff's page and, while it is no
  // bill, on the vendor's own
  // (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  vendorSubmission: {
    waiting: ["To record", "amber"],
    recorded: ["Recorded", "green"],
    returned: ["Returned", "grey"],
  },
  vendorSent: {
    sent: ["Sent", "blue"],
    returned: ["Returned", "amber"],
  },
  // What an owner asked and asked to change, on the owner's own pages
  // (docs/specs/m2-3-architectural-requests.md).
  ownQuestion: {
    looking: ["Looking for an answer", "blue"],
    with_staff: ["With the staff", "blue"],
    answered: ["Answered", "green"],
    closed: ["Closed", "grey"],
  },
  ownChange: {
    waiting: ["With the staff", "blue"],
    approved: ["Approved", "green"],
    approved_with_conditions: ["Approved with conditions", "green"],
    denied: ["Denied", "grey"],
    more_information: ["More information needed", "amber"],
    closed: ["Closed", "grey"],
  },
  architecturalRequest: {
    waiting: ["Decision needed", "amber"],
    approved: ["Approved", "green"],
    approved_with_conditions: ["Approved with conditions", "green"],
    denied: ["Denied", "grey"],
    more_information: ["More information asked for", "blue"],
    closed: ["Closed", "grey"],
  },
  // What was read of such a request, in the list and on the Agents page
  // (docs/specs/m4-8-architectural-request-agent.md).
  silenceApproves: {
    approves: ["Silence approves", "amber"],
    may_approve: ["Silence may approve: unconfirmed", "amber"],
  },
  silenceMeaning: {
    unconfirmed: ["Unconfirmed: read the sentence", "amber"],
  },
  architecturalReading: {
    needs_person: ["Needs a person", "amber"],
    read: ["Read", "green"],
    pending: ["To decide", "amber"],
    approved: ["Approved", "green"],
    rejected: ["Rejected", "grey"],
  },
  // What became of a request to read an association's documents
  // (docs/specs/m5-1-association-onboarding.md).
  sheetReading: {
    needs_person: ["Needs a person", "amber"],
    pending: ["To decide", "amber"],
    read: ["Read", "green"],
  },
  // A year of a reserve plan (docs/specs/f1-reserve-fund-planner.md).
  reserveYear: {
    below_floor: ["Below the floor", "amber"],
    below_zero: ["Below zero", "amber"],
  },
};

/** Every state of the table: where it stands, its words and its colour. */
function everyState(): { place: string; state: State }[] {
  return Object.entries(STATES).flatMap(([thing, states]) =>
    Object.entries(states as Record<string, State>).map(([stored, state]) => ({
      place: `${thing}.${stored}`,
      state,
    })),
  );
}

// protects=U3-8: a state has one name and one colour on every page, the ones the spec's two tables give it, and the colour says who must act: amber where a person must, blue where nothing is for a person yet, green where a thing is done, grey where there is nothing to do, a proposal a person rejected among them, and red where a call failed or was refused;
// fails_when=a state's words or colour differ from the spec's, a state is left out or one more stands in the table, "To decide" or "Needs a person" is drawn anything but amber, "Rejected" or "Not used" is drawn anything but grey, a refusal or a failure is not red or anything else is, a colour is not one of the five, or a word the table fixes begins with a small letter;
// no_claim=the table is held to the spec's as written out here, and since docs/specs/v2-vendor-records.md to that spec's too: a vendor that is not active, the standings whose words are fixed, five since docs/specs/v3-insurance-required.md, and a record that has run out; whether amber is the right colour for a thing is the spec's to say. A standing and a record that carry the server's number of days stand in no table: the two functions that give them are held by the test of the vendors' records below. That each page shows what the table holds is the pages' own tests'.
test("the table of states is the spec's, and its colours say who must act", () => {
  expect(
    Object.fromEntries(
      Object.entries(STATES).map(([thing, states]) => [
        thing,
        Object.fromEntries(
          Object.entries(states as Record<string, State>).map(
            ([stored, state]) => [stored, [state.text, state.colour]],
          ),
        ),
      ]),
    ),
  ).toEqual(TABLE);
  // A state holds its words and its colour and nothing else.
  for (const { place, state } of everyState()) {
    expect(Object.keys(state).sort(), place).toEqual(["colour", "text"]);
  }
  const all = everyState();
  expect(all).toHaveLength(122);

  for (const { place, state } of all) {
    // A colour is one of five.
    expect(["amber", "blue", "green", "grey", "red"], place).toContain(
      state.colour,
    );
    // Every state whose words the table fixes begins with a capital letter
    // and is no stored value.
    expect(state.text, place).toMatch(/^[A-Z]/);
    expect(state.text, place).not.toContain("_");
    expect(state.text, place).toBe(state.text.trim());
    // The two states that wait for a person, by name, are amber.
    if (state.text === "To decide" || state.text === "Needs a person") {
      expect(state.colour, place).toBe("amber");
    }
    // A proposal a person rejected is grey: nothing went wrong.
    if (state.text === "Rejected" || state.text === "Not used") {
      expect(state.colour, place).toBe("grey");
    }
    // Red is for what went wrong, and for nothing else.
    const wentWrong =
      place.startsWith("outcome.") &&
      (state.text.startsWith("Refused") || state.text === "Failed");
    expect(state.colour === "red", place).toBe(wentWrong);
  }
  // Each of those words stands where the spec puts it.
  const placesOf = (text: string) =>
    all.filter(({ state }) => state.text === text).map(({ place }) => place);
  expect(placesOf("To decide")).toEqual([
    "email.proposed",
    "questionnaire.drafted",
    "report.pending",
    "preparation.waiting",
    "closeStep.pending",
    "runStep.waiting",
    "ownerEmail.drafted",
    "ownerQuestion.to_approve",
    "architecturalReading.pending",
    "sheetReading.pending",
  ]);
  expect(placesOf("Needs a person")).toEqual([
    "email.needs_person",
    "questionnaire.needs_person",
    "report.needs_person",
    "preparation.needs_person",
    "runStep.flagged",
    "photograph.needs_person",
    "ownerEmail.needs_person",
    "ownerQuestion.needs_person",
    "architecturalReading.needs_person",
    "sheetReading.needs_person",
  ]);
  expect(placesOf("Rejected")).toEqual([
    "email.rejected",
    "closeStep.rejected",
    "runStep.rejected",
    "architecturalReading.rejected",
  ]);
  expect(placesOf("Not used")).toEqual([
    "report.rejected",
    "preparation.not_used",
  ]);
  expect(
    all.filter(({ state }) => state.colour === "red").map(({ place }) => place),
  ).toEqual([
    "outcome.blocked_off",
    "outcome.denied_permission",
    "outcome.rejected_invalid",
    "outcome.failed",
  ]);
  // Nothing a call's entry says is "To decide": an entry is no state.
  expect(
    Object.values(STATES.outcome).map((state) => state.text),
  ).not.toContain("To decide");
  // Nothing of the old words is left.
  for (const gone of ["Waiting", "Drafted", "Waiting for a person"]) {
    expect(placesOf(gone), gone).toEqual([]);
  }
  expect(placesOf("Proposed")).toEqual(["outcome.proposed"]);
  expect(placesOf("Approved")).toEqual([
    "email.approved",
    "closeStep.approved",
    "vendorInvoice.approved",
    "ownChange.approved",
    "architecturalRequest.approved",
    "architecturalReading.approved",
  ]);

  // What is no state of one thing: the bills that are open or approved,
  // and the dollars of them, have a word and no pill.
  expect(UNPAID).toBe("Unpaid");
  // Nor is this one: the emails and the questionnaires that are new, to
  // decide or in need of a person (docs/specs/u4-what-waits-first.md).
  expect(NOT_FINISHED).toBe("Not finished");
  // A count of Today and the kind of an association have a colour here,
  // and words that are not the table's: a count, and the kind as it came.
  expect(BOARD_COUNT).toEqual({
    waiting: "amber",
    clear: "green",
    no_books: "grey",
  });
  expect(ASSOCIATION_KIND).toBe("grey");
});

// protects=a pill's class is made in one place from a state's colour, and a run's state on the Agents page is the state of the thing it worked on, by the same table;
// fails_when=a pill's class is not `pill` and its colour, a run of a kind reads another kind's words, or a state a kind does not have is printed in a colour or fails the page;
// no_claim=the twenty-one pairs are drawn on the Agents page by that page's own test.
test("a pill's class is its colour's, and a run's state is its thing's", () => {
  expect(
    (["amber", "blue", "green", "grey", "red"] as const).map(pillOf),
  ).toEqual(["pill amber", "pill blue", "pill green", "pill grey", "pill red"]);
  expect(pillClass(STATES.bill.open)).toBe("pill amber");
  expect(pillClass(STATES.outcome.failed)).toBe("pill red");

  const pairs: [Parameters<typeof runState>[0], string, string, Colour][] = [
    ["invoice_coding", "proposed", "To decide", "amber"],
    ["invoice_coding", "needs_person", "Needs a person", "amber"],
    ["invoice_coding", "approved", "Approved", "green"],
    ["invoice_coding", "rejected", "Rejected", "grey"],
    ["invoice_coding", "recorded_by_hand", "Recorded by hand", "green"],
    ["invoice_coding", "set_aside", "Set aside", "grey"],
    ["questionnaire_draft", "drafted", "To decide", "amber"],
    ["questionnaire_draft", "needs_person", "Needs a person", "amber"],
    ["questionnaire_draft", "finalized", "Finalized", "green"],
    ["board_report_draft", "pending", "To decide", "amber"],
    ["board_report_draft", "approved", "Made as drafted", "green"],
    ["board_report_draft", "rejected", "Not used", "grey"],
    ["board_report_draft", "needs_person", "Needs a person", "amber"],
    ["architectural_reading", "needs_person", "Needs a person", "amber"],
    ["architectural_reading", "read", "Read", "green"],
    ["architectural_reading", "pending", "To decide", "amber"],
    ["architectural_reading", "approved", "Approved", "green"],
    ["architectural_reading", "rejected", "Rejected", "grey"],
    ["sheet_reading", "needs_person", "Needs a person", "amber"],
    ["sheet_reading", "pending", "To decide", "amber"],
    ["sheet_reading", "read", "Read", "green"],
  ];
  for (const [kind, outcome, text, colour] of pairs) {
    expect(runState(kind, outcome), `${kind} ${outcome}`).toEqual({
      text,
      colour,
    });
  }
  // A state the kind's table does not hold is shown as it came, quietly.
  expect(runState("questionnaire_draft", "approved")).toEqual({
    text: "approved",
    colour: "grey",
  });
  expect(runState("invoice_coding", "toString")).toEqual({
    text: "toString",
    colour: "grey",
  });
});

/** The pages and the shell's files that are no test, by their paths. */
function pagesAndShell(): string[] {
  return ["src/pages", "src/shell"].flatMap((folder) =>
    files
      .readdirSync(`${WEB}/${folder}`)
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\./.test(name))
      .map((name) => `${folder}/${name}`),
  );
}

// protects=U3-9: a state's words and its class stand in one place: no page and nothing of the shell writes the class of a pill of a colour, the three agents' pages export no table of their own for the Agents page to take, and the Bank page and the Statements page (docs/specs/u6-money-pages.md), which were left out of this test until the two pieces were joined, take a month's state and a reconciliation's from the table and keep no copy;
// fails_when=a page, the Bank page and the Statements page among them, writes `pill blue`, `pill green`, `pill amber`, `pill grey` or `pill red` again, a page declares a table of states of its own or writes the table's words in a text of its own, `InvoiceInbox.tsx`, `Questionnaires.tsx` or `BoardReports.tsx` exports `STATUS_TEXT`, `STATUS_PILL`, `STATE_TEXT`, `STATE_PILL` or `LABEL_TEXT` again, `KIND_TEXT` of the drafted reports is gone, the Bank page exports or holds `RECONCILIATION_TEXT` again, or one of the two pages writes "Open", "Closed", "Reconciled" or "Not reconciled" itself;
// no_claim=the sources are read as text, without their comments: a class or a word put together another way would not be seen. That the two pages show "Closed" on green, "Open" on blue and the three states of a reconciliation is held by `pills.test.tsx` and by the pages' own tests.
test("no page writes a pill's class or a state's words, and the pages export no table of states", () => {
  const sources = pagesAndShell();
  expect(sources.length).toBeGreaterThan(20);
  // Every page is read, the two of the money pages among them.
  for (const name of ["Bank.tsx", "Statements.tsx"]) {
    expect(sources).toContain(`src/pages/${name}`);
  }

  // No class of a pill of a colour, in any file.
  const pillOfAColour = /pill (blue|green|amber|grey|red)\b/;
  const writers = sources.filter((path) => pillOfAColour.test(read(path)));
  expect(writers).toEqual([]);
  // The scan sees what it looks for: the two lines the money pages wrote
  // before they were joined.
  for (const written of [
    '? "period-status pill green"',
    '<p className="reconciliation-state pill amber">',
  ]) {
    expect(pillOfAColour.test(written), written).toBe(true);
  }

  // No table of states of a page's own, and none of the table's words
  // that wait for a person written as a text of a page.
  const tables =
    /\b(STATUS_TEXT|STATUS_PILL|STATE_TEXT|STATE_PILL|LABEL_TEXT|LABEL_PILL)\b/;
  expect(sources.filter((path) => tables.test(code(path)))).toEqual([]);
  const words =
    /"(To decide|To check|Needs a person|To approve|To pay|Unpaid|Not finished|Source replaced|Changed since the draft|Made as drafted|Not used|Out of date|Stops the close|Needs reconciling again|Not reconciled|Reconciled|Recorded by hand|Refused: [a-z ]+|Held: [a-z ]+|No tax form on file|No liability insurance on file|Insurance expired|License expired|Insurance below what is required|In good standing|Overdue|Carried out as proposed|Carried out after a change|Stopped: a person was needed|Then recorded by hand|Then set aside|Read only|No name set|Not reviewed|Not given|Not ratified|Not sent|Earlier record)"/;
  expect(sources.filter((path) => words.test(code(path)))).toEqual([]);

  // The exports that went, and the one that stays.
  for (const [name, page] of Object.entries({
    InvoiceInbox: inbox,
    Questionnaires: questionnaires,
    BoardReports: reports,
  })) {
    for (const gone of [
      "STATUS_TEXT",
      "STATUS_PILL",
      "STATE_TEXT",
      "STATE_PILL",
      "LABEL_TEXT",
    ]) {
      expect(Object.keys(page), `${name} exports ${gone}`).not.toContain(gone);
      expect(
        read(`src/pages/${name}.tsx`),
        `${name} holds ${gone}`,
      ).not.toMatch(new RegExp(`\\b${gone}\\b`));
    }
  }
  // The kinds of a report's statements are no states, and stay.
  expect(reports.KIND_TEXT).toEqual({
    cash: "Cash",
    result: "Result",
    over_budget: "Over budget",
    owners: "Owners",
    bills_waiting: "Bills waiting",
  });

  // The Bank page keeps no copy of a reconciliation's words: it went when
  // the two pieces were joined, and the page takes the three states of a
  // reconciliation, as both money pages take a month's state, from the
  // table.
  expect(Object.keys(bank)).not.toContain("RECONCILIATION_TEXT");
  expect(read("src/pages/Bank.tsx")).not.toMatch(/\bRECONCILIATION_TEXT\b/);
  expect(code("src/pages/Bank.tsx")).toMatch(/\bRECONCILIATION\b/);
  for (const page of ["src/pages/Bank.tsx", "src/pages/Statements.tsx"]) {
    expect(code(page), page).toMatch(/\bMONTH\b/);
    // Neither writes a month's or a reconciliation's words itself, as a
    // text between two tags or as a text of the code.
    expect(code(page), page).not.toMatch(
      />\s*(Open|Closed|Reconciled|Not reconciled|Needs reconciling again)\s*</,
    );
    expect(code(page), page).not.toMatch(/"(Open|Closed)"/);
  }
  // The Work page takes those words from the table, and no longer from
  // the Bank page.
  expect(code("src/pages/Work.tsx")).not.toMatch(/from "\.\/Bank"/);
  expect(code("src/pages/Work.tsx")).toMatch(/\bRECONCILIATION\b/);
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-30) ----------

// protects=V2-30: a vendor's standing and the state of a certificate or a license have one name and one colour on every page, which the pages ask of this file: the three standings whose words are fixed, the two that expire soon with the number of days the server sent, an amber pill for each, none for good standing; "Expired" and "Expires within" for a row, and plain words for the three states that ask nothing of a person;
// fails_when=a standing or a row's state has other words or another colour, the number of days is written here and not taken from the answer, good standing or a row in force is given a pill, "Active" is a state of a vendor again, or a page writes one of the standing's words as a text of its own;
// no_claim=the words are held to the spec's as written out here. That each page shows what these functions give is the pages' own tests' and `pills.test.tsx`'s.
test("a standing and a record's state are the table's, with the server's number of days", async () => {
  // Taken here, so that no line this file held before is changed.
  const {
    IN_GOOD_STANDING,
    recordState,
    standingState,
    VENDOR,
    VENDOR_RECORD,
    VENDOR_RECORD_WORDS,
    VENDOR_STANDING,
  } = await import("./states");
  const standing = (state: string, soon_days = 30) =>
    standingState({ state, soon_days } as Parameters<typeof standingState>[0]);

  // A vendor has one state of its own: "Inactive", grey.
  expect(VENDOR).toEqual({ inactive: { text: "Inactive", colour: "grey" } });
  expect(Object.keys(VENDOR)).toEqual(["inactive"]);
  // The three standings whose words are fixed are the table's own.
  expect(standing("no_tax_form")).toBe(VENDOR_STANDING.no_tax_form);
  expect(standing("insurance_expired")).toBe(VENDOR_STANDING.insurance_expired);
  expect(standing("license_expired")).toBe(VENDOR_STANDING.license_expired);
  expect(
    ["no_tax_form", "insurance_expired", "license_expired"].map((state) => [
      standing(state)?.text,
      standing(state)?.colour,
    ]),
  ).toEqual([
    ["No tax form on file", "amber"],
    ["Insurance expired", "amber"],
    ["License expired", "amber"],
  ]);
  // The two that expire soon carry the number handed in: 30 and 45.
  expect(standing("insurance_expiring", 30)).toEqual({
    text: "Insurance expires within 30 days",
    colour: "amber",
  });
  expect(standing("insurance_expiring", 45)).toEqual({
    text: "Insurance expires within 45 days",
    colour: "amber",
  });
  expect(standing("license_expiring", 30)).toEqual({
    text: "License expires within 30 days",
    colour: "amber",
  });
  expect(standing("license_expiring", 45)).toEqual({
    text: "License expires within 45 days",
    colour: "amber",
  });
  // Good standing has no pill, and neither has an answer with no
  // standing, or a state this file does not know.
  expect(standing("good")).toBeNull();
  expect(standingState(null)).toBeNull();
  expect(standingState(undefined)).toBeNull();
  expect(standing("something_new")).toBeNull();
  expect(IN_GOOD_STANDING).toBe("In good standing");

  // A row: "Expired" from the table, "Expires within" with the number
  // handed in, and none for the three that are plain words.
  expect(recordState("expired", 30)).toBe(VENDOR_RECORD.expired);
  expect(recordState("expired", 45)).toEqual({
    text: "Expired",
    colour: "amber",
  });
  expect(recordState("expiring", 45)).toEqual({
    text: "Expires within 45 days",
    colour: "amber",
  });
  expect(recordState("expiring", 30)).toEqual({
    text: "Expires within 30 days",
    colour: "amber",
  });
  for (const state of ["in_force", "replaced", "on_file", null, undefined]) {
    expect(recordState(state, 30), String(state)).toBeNull();
  }
  expect(VENDOR_RECORD_WORDS).toEqual({
    in_force: "In force",
    replaced: "Replaced",
    on_file: "On file",
  });
  // Every state these give that asks a person to act is amber.
  for (const state of [
    ...Object.values(VENDOR_STANDING),
    ...Object.values(VENDOR_RECORD),
  ]) {
    expect(state.colour).toBe("amber");
  }

  // No page writes one of the standing's words as a text of its own, in
  // quotation marks or between two tags: each asks this file.
  const sources = pagesAndShell();
  for (const page of ["Vendors.tsx", "Vendor.tsx", "Bills.tsx"]) {
    expect(sources).toContain(`src/pages/${page}`);
  }
  const written =
    /No tax form on file|No liability insurance on file|Insurance expired|License expired|Insurance below what is required|In good standing|Insurance expires within|License expires within|Expires within/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  // The scan sees what it looks for.
  expect(
    written.test('<span className="pill amber">Insurance expired</span>'),
  ).toBe(true);
  expect(written.test('const WORDS = "In good standing";')).toBe(true);
  // The three pages do ask this file for a standing.
  for (const page of ["Vendors.tsx", "Vendor.tsx", "Bills.tsx"]) {
    expect(code(`src/pages/${page}`), page).toMatch(/\bstandingState\b/);
  }
  expect(code("src/pages/Vendor.tsx")).toMatch(/\brecordState\b/);
  expect(code("src/pages/Vendor.tsx")).toMatch(/\bIN_GOOD_STANDING\b/);
});

// --- Names and records (docs/specs/n1-names-and-records.md, N1-38) ----------

// protects=N1-38: the words of an agent's card, of a staff member's role and of a person with no name stand in this file and nowhere else: the seven labels of a count by the count's name, the first of them the table's own "To decide", the four roles by the role as stored, and "No name set"; none of them is a state of one thing, so the table of states holds what it held;
// fails_when=a label of a count, a role's word or "No name set" differs from the spec's by a letter, a count or a role is missing or one more is there, "To decide" is written a second time and not taken from the table, one of the three is put into `STATES` and so gets a pill, or a page or the shell writes one of the new words as a text of its own, in quotation marks or between two tags;
// no_claim=the sources are read as text, without their comments: a word put together from parts would not be seen. That the Agents page and the Staff page show these words is their own tests'.
test("the words of a card's counts, of a role and of no name are this file's, and no states", async () => {
  // Taken here, so that no line this file held before is changed.
  const { AGENT_RECORD, NO_NAME, STAFF_ROLE } = await import("./states");

  // The seven labels, in the order of a card, by the names of the counts.
  expect(Object.entries(AGENT_RECORD)).toEqual([
    ["waiting", "To decide"],
    ["as_proposed", "Carried out as proposed"],
    ["changed", "Carried out after a change"],
    ["rejected", "Rejected"],
    ["needs_person", "Stopped: a person was needed"],
    ["then_by_hand", "Then recorded by hand"],
    ["then_set_aside", "Then set aside"],
  ]);
  // The first is the text of "To decide" of the table itself: the words of
  // an email and of a questionnaire that an agent proposed.
  expect(AGENT_RECORD.waiting).toBe(STATES.email.proposed.text);
  expect(AGENT_RECORD.waiting).toBe(STATES.questionnaire.drafted.text);
  // "To decide" is written once in the file, in the table's own constant.
  expect(code("src/states.ts").match(/"To decide"/g)).toHaveLength(1);

  // The four roles, by the role as stored, and the words for no name.
  expect(Object.entries(STAFF_ROLE)).toEqual([
    ["admin", "Admin"],
    ["manager", "Manager"],
    ["accountant", "Accountant"],
    ["read_only", "Read only"],
  ]);
  expect(NO_NAME).toBe("No name set");

  // They are plain words: a text each, with no colour, and none of the
  // three is a table of `STATES`, which holds the nineteen it held, the
  // one that when a thing is due gave it, `due`, and the two of the
  // inspections, `violation` and `photograph`.
  for (const words of [
    ...Object.values(AGENT_RECORD),
    ...Object.values(STAFF_ROLE),
    NO_NAME,
  ]) {
    expect(typeof words).toBe("string");
  }
  expect(Object.keys(STATES)).toEqual([
    "bill",
    "email",
    "invoiceCheck",
    "questionnaire",
    "answerLabel",
    "answerSource",
    "report",
    "preparation",
    "closeStep",
    "closeCondition",
    "runStep",
    "month",
    "reconciliation",
    "books",
    "ownerAccess",
    "section",
    "vendor",
    "vendorStanding",
    "vendorRecord",
    "outcome",
    "due",
    "violation",
    "photograph",
    "ownerEmail",
    "ownerQuestion",
    "vendorInvoice",
    "vendorSubmission",
    "vendorSent",
    "ownQuestion",
    "ownChange",
    "architecturalRequest",
    "silenceApproves",
    "silenceMeaning",
    "architecturalReading",
    "sheetReading",
    "reserveYear",
  ]);
  const tables: unknown[] = Object.values(STATES);
  for (const words of [AGENT_RECORD, STAFF_ROLE]) {
    expect(tables).not.toContain(words);
  }

  // No page and nothing of the shell writes one of the new words as a
  // text of its own, in quotation marks or between two tags: each asks
  // this file. "To decide" and "Rejected" are states' words too, and the
  // scan of the test above holds the first.
  const sources = pagesAndShell();
  for (const page of ["Staff.tsx", "AgentRuns.tsx"]) {
    expect(sources).toContain(`src/pages/${page}`);
  }
  const written =
    /Carried out as proposed|Carried out after a change|Stopped: a person was needed|Then recorded by hand|Then set aside|Read only|No name set/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  // The scan sees what it looks for.
  expect(written.test("<td>Read only</td>")).toBe(true);
  expect(written.test('const NONE = "No name set";')).toBe(true);
  expect(written.test('label: "Then set aside",')).toBe(true);
  // The Staff page does ask this file for a role's words and for the
  // words of no name.
  expect(code("src/pages/Staff.tsx")).toMatch(/\bSTAFF_ROLE\b/);
  expect(code("src/pages/Staff.tsx")).toMatch(/\bNO_NAME\b/);
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-28) ----------------

// protects=W1-28: what is overdue has one name and one colour, "Overdue" on amber, in the one table, and one rule: a thing that still waits whose day is before the day handed in. A thing due on that day is not overdue, and neither is a thing that does not wait, a thing with no day, or a text that is no day. The pages ask this file for the state and for its class and write neither;
// fails_when=`dueState` gives the mark on the day itself or before it, for a paid bill or a finalized questionnaire, for a null day or for a text that is no day; the state has other words or another colour, or stands in the table beside a second state; or a page writes "Overdue" as a text of its own, or the class of a pill of a colour;
// no_claim=the day handed in is the reader's own, which `today()` gives: this test hands fixed days in, and `web/src/dueDay.test.tsx` holds what two zones do to the mark. That each page draws what this gives is the pages' own tests' and `pills.test.tsx`'s.
test("what is overdue is one state of the table, and a thing due on the day is not overdue", async () => {
  // Taken here, so that no line this file held before is changed.
  const { DUE, dueState } = await import("./states");

  // One state, amber: a person must act.
  expect(DUE).toEqual({ overdue: { text: "Overdue", colour: "amber" } });
  expect(Object.keys(DUE)).toEqual(["overdue"]);
  expect(STATES.due).toBe(DUE);
  expect(pillClass(DUE.overdue)).toBe("pill amber");

  // A thing that waits, one day past its day and long past it.
  expect(dueState("2026-12-14", "2026-12-15", true)).toBe(DUE.overdue);
  expect(dueState("2025-03-04", "2026-12-15", true)).toBe(DUE.overdue);
  // Across a month's and a year's end, and across a leap day.
  expect(dueState("2026-11-30", "2026-12-01", true)).toBe(DUE.overdue);
  expect(dueState("2025-12-31", "2026-01-01", true)).toBe(DUE.overdue);
  expect(dueState("2024-02-28", "2024-02-29", true)).toBe(DUE.overdue);
  // On the day itself, and before it: none.
  expect(dueState("2026-12-15", "2026-12-15", true)).toBeNull();
  expect(dueState("2026-12-16", "2026-12-15", true)).toBeNull();
  expect(dueState("2027-01-01", "2026-12-15", true)).toBeNull();
  expect(dueState("2024-02-29", "2024-02-29", true)).toBeNull();
  // A thing that does not wait, whatever its day.
  expect(dueState("2026-12-14", "2026-12-15", false)).toBeNull();
  expect(dueState("2025-03-04", "2026-12-15", false)).toBeNull();
  expect(dueState("2026-12-15", "2026-12-15", false)).toBeNull();
  // No day, and a text that is no day, on either side.
  expect(dueState(null, "2026-12-15", true)).toBeNull();
  expect(dueState(undefined, "2026-12-15", true)).toBeNull();
  for (const text of [
    "",
    "2026-12",
    "2026-13-01",
    "2026-12-32",
    "2026-12-14T00:00:00",
    "Dec 14, 2026",
  ]) {
    expect(dueState(text, "2026-12-15", true), text).toBeNull();
    expect(dueState("2026-12-14", text, true), text).toBeNull();
  }

  // No page and nothing of the shell writes the word as a text of its
  // own, between two tags or in quotation marks, and none writes the
  // class of a pill of a colour: each asks this file.
  const sources = pagesAndShell();
  for (const page of [
    "Bills.tsx",
    "Questionnaires.tsx",
    "Work.tsx",
    "InvoiceInbox.tsx",
    "InvoiceInboxNextStep.tsx",
  ]) {
    expect(sources).toContain(`src/pages/${page}`);
  }
  const written = /\bOverdue\b/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  const pillOfAColour = /pill (blue|green|amber|grey|red)\b/;
  expect(sources.filter((path) => pillOfAColour.test(read(path)))).toEqual([]);
  // The scans see what they look for.
  expect(written.test('<span className="pill amber">Overdue</span>')).toBe(
    true,
  );
  expect(written.test('const WORDS = "Overdue";')).toBe(true);
  expect(pillOfAColour.test('<span className="pill red">')).toBe(true);
  // The name of a component that draws the mark is no such word.
  expect(written.test("<OverdueMark day={day} />")).toBe(false);
  // The three pages that draw the mark do ask this file for it.
  for (const page of ["Bills.tsx", "Questionnaires.tsx", "Work.tsx"]) {
    expect(code(`src/pages/${page}`), page).toMatch(/\bdueState\b/);
    expect(code(`src/pages/${page}`), page).toMatch(/\bpillClass\b/);
  }
});

// --- Who checked and what was sent (docs/specs/r1-who-checked-and-what-was-sent.md, R1-32) ---

// protects=R1-32: the words of who checked and what was sent stand in this file and nowhere else: "Not reviewed", "Not given", "Not ratified", "Not sent" and "Earlier record", the four ways a packet is given and the four ways a sheet is sent, each by the value the server stores; none of them is a state of one thing, so none has a colour and the table of states holds what it held;
// fails_when=one of the thirteen words differs from the spec's by a letter, a way is missing or one more is there, a way stands under another stored value, one of the three constants is put into `STATES` and so gets a pill, a word is given a colour, or one of the three pages writes "Not reviewed", "Not given", "Not ratified", "Not sent" or "Earlier record" as a text of its own, in quotation marks or between two tags;
// no_claim=the words are held to the spec's as written out here, and the pages' sources are read as text without their comments: a word put together another way would not be seen. That each page shows what these hold, as plain words with no pill, is the pages' own tests' and `pills.test.tsx`'s.
test("the words of who checked and what was sent are this file's, plain words and no states", async () => {
  // Taken here, so that no line this file held before is changed.
  const { GIVEN_HOW, SENT_HOW, SIGNOFF_WORDS } = await import("./states");

  expect(SIGNOFF_WORDS).toEqual({
    not_reviewed: "Not reviewed",
    not_given: "Not given",
    not_ratified: "Not ratified",
    not_sent: "Not sent",
    earlier: "Earlier record",
  });
  // The ways, by the value the server stores, in the order a form lists
  // them.
  expect(Object.entries(GIVEN_HOW)).toEqual([
    ["email", "By email"],
    ["meeting", "At a meeting"],
    ["portal", "Through the portal"],
    ["paper", "On paper"],
  ]);
  expect(Object.entries(SENT_HOW)).toEqual([
    ["email", "By email"],
    ["lender_portal", "Through the lender's portal"],
    ["fax", "By fax"],
    ["mail", "By mail"],
  ]);
  // Each is words and nothing else: no colour, so no pill.
  for (const words of [SIGNOFF_WORDS, GIVEN_HOW, SENT_HOW]) {
    for (const [stored, text] of Object.entries(words)) {
      expect(typeof text, stored).toBe("string");
      expect(text, stored).toMatch(/^[A-Z]/);
    }
  }

  // The table of states is as it was: none of the three is a table of
  // it, and none of the thirteen words is a state's.
  expect(Object.keys(STATES)).not.toContain("signoff");
  expect(Object.values(STATES)).not.toContain(SIGNOFF_WORDS);
  expect(Object.values(STATES)).not.toContain(GIVEN_HOW);
  expect(Object.values(STATES)).not.toContain(SENT_HOW);
  const ofTheTable = everyState().map(({ state }) => state.text);
  expect(ofTheTable).toHaveLength(122);
  for (const text of [
    ...Object.values(SIGNOFF_WORDS),
    ...Object.values(GIVEN_HOW),
    ...Object.values(SENT_HOW),
  ]) {
    expect(ofTheTable, text).not.toContain(text);
  }

  // No page writes one of the five as a text of its own, in quotation
  // marks or between two tags: each asks this file.
  const sources = pagesAndShell();
  const pages = ["Bank.tsx", "BoardPackets.tsx", "Questionnaires.tsx"];
  for (const page of pages) {
    expect(sources).toContain(`src/pages/${page}`);
  }
  const written = /Not reviewed|Not given|Not ratified|Not sent|Earlier record/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  // The scan sees what it looks for.
  expect(written.test('<p className="review-line">Not reviewed</p>')).toBe(
    true,
  );
  expect(written.test('const NONE = "Not given";')).toBe(true);
  expect(written.test("<p>Earlier record: {facts}</p>")).toBe(true);
  // The three pages do ask this file for the words.
  for (const page of pages) {
    expect(code(`src/pages/${page}`), page).toMatch(/\bSIGNOFF_WORDS\b/);
  }
  expect(code("src/pages/BoardPackets.tsx")).toMatch(/\bGIVEN_HOW\b/);
  expect(code("src/pages/Questionnaires.tsx")).toMatch(/\bSENT_HOW\b/);
});

// --- Inspections by hand (docs/specs/m4-7-1-inspections.md) ----------------

/** The files of the Inspections page that are no test: the frame, and the
 * files it is divided into. */
function inspectionSources(): string[] {
  return [
    "src/pages/Inspections.tsx",
    ...files
      .readdirSync(`${WEB}/src/pages/inspections`)
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\./.test(name))
      .map((name) => `src/pages/inspections/${name}`),
  ];
}

// protects=the words of inspections by hand stand in this file and nowhere else: the six kinds of rule with the name a page shows for each and the product's words, which say what a kind is about and state no rule; a violation's four states and a photograph's five, each with the colour that says who must act; the two reasons a violation is closed for and the word of a rule line that was withdrawn, which are the words of the states a closing leaves; and the seven days of a week by the number a rule line stores, Monday for 0 to Sunday for 6;
// fails_when=a kind's name or the product's words differ from the spec's table by a letter, a kind is missing or one more is there, a violation that waits for a notice is anything but amber or one with a notice anything but blue, "Put right" is not green or "Withdrawn" not grey, a photograph that needs a person or holds a proposed finding is anything but amber, one nobody has read is drawn as if a person must act or as a verdict on the home, a reason's word is written a second time and can drift from its state's, a weekday stands under another number or Sunday under 0, a number that is no day is given a day's name, one of the plain words is put into `STATES` and so gets a pill, or a file of the page writes a state's words, a kind's name or the class of a pill of a colour itself;
// no_claim=the words are held to the spec's as written out here, and the page's sources are read as text, without their comments: a word put together another way would not be seen. Whether amber is the right colour for a violation that needs a notice is the spec's to say. That each view shows what the table holds is the views' own tests'.
test("the kinds of rule, a violation's and a photograph's states, the reasons of a closing and the weekdays are this file's", async () => {
  // Taken here, so that no line this file held before is changed.
  const {
    CLOSE_REASON,
    PHOTOGRAPH,
    RULE_KIND,
    RULE_WITHDRAWN,
    VIOLATION,
    VIOLATIONS_CLOSED,
    VIOLATIONS_OPEN,
    WEEKDAY,
    weekdayInWords,
  } = await import("./states");

  // The two words of the violations' filter that stand for two states
  // each: plain words of this file, with no pill, that the view takes
  // from here and does not write.
  expect(VIOLATIONS_OPEN).toBe("Open");
  expect(VIOLATIONS_CLOSED).toBe("Closed");
  const violations = code("src/pages/inspections/Violations.tsx");
  expect(violations).toMatch(/\bVIOLATIONS_OPEN\b/);
  expect(violations).toMatch(/\bVIOLATIONS_CLOSED\b/);
  expect(violations).not.toMatch(/"Open"|"Closed"/);

  // The six kinds, in the server's order, with the specs' words: the
  // three of inspections by hand, and after them the three of
  // docs/specs/m4-7-3-three-more-kinds.md.
  expect(Object.entries(RULE_KIND)).toEqual([
    [
      "lawn",
      {
        name: "Lawn",
        words:
          "The lawn and the planting of a home, where the owner keeps them.",
      },
    ],
    [
      "trash_containers",
      {
        name: "Trash containers",
        words:
          "Trash and recycling containers, bags and bulky items, and when they may be out.",
      },
    ],
    [
      "vehicles",
      {
        name: "Vehicles",
        words: "Where a vehicle may stand, and what may not be kept at a home.",
      },
    ],
    [
      "weeds",
      {
        name: "Weeds",
        words:
          "Weeds in the walk and the driveway of a home, where the owner keeps them.",
      },
    ],
    [
      "mildew",
      {
        name: "Mildew",
        words:
          "Mildew and stains on the outside walls of a home, where the owner keeps them.",
      },
    ],
    [
      "mailbox",
      {
        name: "Mailbox",
        words: "A home's mailbox and its post.",
      },
    ],
  ]);
  // A kind holds its name and its words and nothing else: no colour, so
  // no pill.
  for (const [kind, words] of Object.entries(RULE_KIND)) {
    expect(Object.keys(words).sort(), kind).toEqual(["name", "words"]);
  }

  // The two tables of states are the one table's, with their colours.
  expect(STATES.violation).toBe(VIOLATION);
  expect(STATES.photograph).toBe(PHOTOGRAPH);
  expect(Object.entries(VIOLATION)).toEqual([
    ["to_notice", { text: "Needs a notice", colour: "amber" }],
    ["noticed", { text: "Notice made", colour: "blue" }],
    ["cured", { text: "Put right", colour: "green" }],
    ["withdrawn", { text: "Withdrawn", colour: "grey" }],
  ]);
  expect(Object.entries(PHOTOGRAPH)).toEqual([
    ["needs_person", { text: "Needs a person", colour: "amber" }],
    ["finding_proposed", { text: "Finding proposed", colour: "amber" }],
    ["finding_recorded", { text: "Finding recorded", colour: "blue" }],
    ["nothing_found", { text: "Nothing found", colour: "green" }],
    ["not_read", { text: "Not read", colour: "grey" }],
  ]);
  expect(pillClass(VIOLATION.to_notice)).toBe("pill amber");
  expect(pillClass(PHOTOGRAPH.needs_person)).toBe("pill amber");
  expect(pillClass(PHOTOGRAPH.finding_proposed)).toBe("pill amber");
  expect(pillClass(PHOTOGRAPH.nothing_found)).toBe("pill green");
  expect(pillClass(PHOTOGRAPH.not_read)).toBe("pill grey");

  // The reasons of a closing, and a rule line that was withdrawn: plain
  // words, each the word of the state it leaves, written once.
  expect(Object.entries(CLOSE_REASON)).toEqual([
    ["cured", "Put right"],
    ["withdrawn", "Withdrawn"],
  ]);
  expect(CLOSE_REASON.cured).toBe(VIOLATION.cured.text);
  expect(CLOSE_REASON.withdrawn).toBe(VIOLATION.withdrawn.text);
  expect(RULE_WITHDRAWN).toBe("Withdrawn");
  expect(code("src/states.ts").match(/"Withdrawn"/g)).toHaveLength(1);
  expect(code("src/states.ts").match(/"Put right"/g)).toHaveLength(1);

  // The seven days, Monday first.
  expect(Object.entries(WEEKDAY)).toEqual([
    ["0", "Monday"],
    ["1", "Tuesday"],
    ["2", "Wednesday"],
    ["3", "Thursday"],
    ["4", "Friday"],
    ["5", "Saturday"],
    ["6", "Sunday"],
  ]);
  expect([0, 1, 2, 3, 4, 5, 6].map(weekdayInWords)).toEqual(
    Object.values(WEEKDAY),
  );
  for (const none of [null, undefined, -1, 7, 9, 1.5, Number.NaN]) {
    expect(weekdayInWords(none), String(none)).toBe("");
  }

  // None of the plain words is a table of `STATES`.
  const tables: unknown[] = Object.values(STATES);
  for (const words of [RULE_KIND, CLOSE_REASON, WEEKDAY]) {
    expect(tables).not.toContain(words);
  }

  // No file of the page writes one of these words as a text of its own,
  // in quotation marks or between two tags, and none writes the class of
  // a pill of a colour: each asks this file. The words of a refusal that
  // hold "put right" inside a sentence are no state's words.
  const sources = inspectionSources();
  for (const name of [
    "Inspections.tsx",
    "inspections/Rounds.tsx",
    "inspections/Rules.tsx",
    "inspections/Round.tsx",
    "inspections/Violations.tsx",
    "inspections/Letter.tsx",
  ]) {
    expect(sources).toContain(`src/pages/${name}`);
  }
  const written =
    /["'`>]\s*(Needs a notice|Notice made|Put right|Withdrawn|Needs a person|Finding proposed|Finding recorded|Nothing found|Not read|Not finished|Lawn|Trash containers|Vehicles|Weeds|Mildew|Mailbox|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*["'`<]/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  const pillOfAColour = /pill (blue|green|amber|grey|red)\b/;
  expect(sources.filter((path) => pillOfAColour.test(read(path)))).toEqual([]);
  // The scans see what they look for.
  expect(written.test('<span className="state">Withdrawn</span>')).toBe(true);
  expect(written.test('const DAY = "Tuesday";')).toBe(true);
  expect(written.test("<option>Trash containers</option>")).toBe(true);
  expect(written.test("<option>Weeds</option>")).toBe(true);
  expect(written.test('const KIND = "Mildew";')).toBe(true);
  expect(written.test("<h2>Mailbox</h2>")).toBe(true);
  expect(
    written.test(
      '"This photograph was used to close a violation of this kind as put right."',
    ),
  ).toBe(false);
  // The view of the rules does ask this file for a kind's words, for the
  // word of a withdrawn line and for a weekday.
  const rules = code("src/pages/inspections/Rules.tsx");
  expect(rules).toMatch(/\bRULE_KIND\b/);
  expect(rules).toMatch(/\bRULE_WITHDRAWN\b/);
  expect(rules).toMatch(/\bweekdayInWords\b/);
});

// protects=M4-7-2, "Reading and the pages": what a page shows for the agent's reading of a photograph, after "Read by the Inspection agent:", stands in this file and nowhere else: "nothing found." for a reading that found nothing, "something found." for one that proposed, and "handed to a person." for each of the ten ways a reading stops; the digits a reading read are shown, after "Number read:", only where the number is why it stopped; the words are plain words with no pill; and no page writes how a reading ended by its name;
// fails_when=a way a reading ends has other words than the spec's by a letter, one is missing or one more is there, a reading that stopped is worded as one that found nothing, the digits are shown for another way of stopping or not for a wrong number, the words are put into `STATES` and so get a pill, or a file that draws a reading writes one of the twelve names, one of the three sentences or the words before the digits itself;
// no_claim=the words are held to the spec's as written out here, and the sources are read as text, without their comments. That the twelve names are the server's is the type check's, which refuses a table that lacks a key. That a row and a pane show what the table holds is `RoundReadings.test.tsx`'s and `PhotographReading.test.tsx`'s.
test("the words of a reading are this file's: three sentences for twelve ways it ends, and the digits only for a wrong number", async () => {
  const { NUMBER_READ, READING, showsNumberRead } = await import("./states");
  const HANDED = "handed to a person.";
  expect(Object.entries(READING)).toEqual([
    ["read_nothing", "nothing found."],
    ["read_findings", "something found."],
    ["declined", HANDED],
    ["no_number", HANDED],
    ["wrong_number", HANDED],
    ["invalid_answer", HANDED],
    ["refused", HANDED],
    ["truncated", HANDED],
    ["unparsed", HANDED],
    ["too_large", HANDED],
    ["rejected_picture", HANDED],
    ["blocked", HANDED],
  ]);
  // Each ends a sentence that begins "Read by the Inspection agent:": a
  // small letter first, a full stop last.
  for (const [name, words] of Object.entries(READING)) {
    expect(words, name).toMatch(/^[a-z].*\.$/);
    expect(words, name).not.toContain("_");
  }
  // Plain words: no table of `STATES`, and so no pill.
  expect(Object.values(STATES) as unknown[]).not.toContain(READING);

  // The digits, for a number that is not the home's and for nothing else.
  expect(NUMBER_READ).toBe("Number read:");
  const names = Object.keys(READING) as (keyof typeof READING)[];
  expect(names.filter(showsNumberRead)).toEqual(["wrong_number"]);

  // The files that draw a reading ask this file: none writes a name, a
  // sentence or the words before the digits.
  const drawn = [
    "src/pages/inspections/AgentReading.tsx",
    "src/pages/inspections/Round.tsx",
    "src/pages/inspections/PhotographPane.tsx",
  ];
  const named = new RegExp(`["'\`](${names.join("|")})["'\`]`);
  const worded =
    /nothing found\.|something found\.|handed to a person\.|Number read/;
  for (const path of drawn) {
    expect(inspectionSources()).toContain(path);
    expect(named.test(code(path)), `${path} names a way`).toBe(false);
  }
  expect(inspectionSources().filter((path) => worded.test(code(path)))).toEqual(
    [],
  );
  const reading = code("src/pages/inspections/AgentReading.tsx");
  expect(reading).toMatch(/\bREADING\[/);
  expect(reading).toMatch(/\bshowsNumberRead\(/);
  expect(reading).toMatch(/\bNUMBER_READ\b/);
  // The scans see what they look for.
  expect(named.test('reading.disposition === "wrong_number"')).toBe(true);
  expect(named.test("answer.kind === 'refused'")).toBe(true);
  expect(named.test('"read"')).toBe(false);
  expect(worded.test("<span>Number read: 0042</span>")).toBe(true);
  expect(worded.test('": nothing found."')).toBe(true);
  expect(
    worded.test(
      '"The Inspection agent read the later photograph and found nothing of this kind."',
    ),
  ).toBe(false);
});

// protects=M4-7-2, "The Agents page", and look rule 5: what a run of a photograph's reading has come to is its photograph's state, by the one table of a photograph's states and no table of a run's own: for each of the five states the very state the round's page shows, its words and its colour;
// fails_when=the table of runs holds a copy of a photograph's five states, or other words or another colour for one of them, a run of a reading reads another kind's words, or a state the table does not hold is printed in a colour or fails the page;
// no_claim=that the Agents page draws a run with this state is that page's own test's.
test("a reading's run has come to its photograph's state, by the photograph's own table", async () => {
  // Taken here, so that no line this file held before is changed.
  const { PHOTOGRAPH } = await import("./states");
  const states: [keyof typeof PHOTOGRAPH, string, Colour][] = [
    ["needs_person", "Needs a person", "amber"],
    ["finding_proposed", "Finding proposed", "amber"],
    ["finding_recorded", "Finding recorded", "blue"],
    ["nothing_found", "Nothing found", "green"],
    ["not_read", "Not read", "grey"],
  ];
  expect(states.map(([state]) => state)).toEqual(Object.keys(PHOTOGRAPH));
  for (const [state, text, colour] of states) {
    const shown = runState("photograph_reading", state);
    expect(shown, state).toEqual({ text, colour });
    // The very state of the photograph's table, and no copy of it.
    expect(shown, state).toBe(PHOTOGRAPH[state]);
  }
  // A state the table does not hold is shown as it came, quietly, and
  // another kind's word for a run that waits is none of a reading's.
  expect(runState("photograph_reading", "proposed")).toEqual({
    text: "proposed",
    colour: "grey",
  });
  expect(runState("photograph_reading", "toString")).toEqual({
    text: "toString",
    colour: "grey",
  });
  // The words of the five states are written once in the file.
  for (const [, text] of states.slice(1)) {
    expect(
      code("src/states.ts").match(new RegExp(`"${text}"`, "g")),
      text,
    ).toHaveLength(1);
  }
});

// protects=M4-7-2, "The Agents page": the words of the Inspection agent's card and of the two tasks of a reading stand in this file and nowhere else: "Photographs read", "Nothing found", "Handed to a person", "Findings proposed" and "Closings proposed" by the name of what each counts, the second the photograph's state's own words, and "Read the photograph" and "Propose a finding" by the task's name; none is a state of one thing, so the table of states holds what it held and the seven labels every card has are as they were;
// fails_when=one of the five words or of the two tasks' differs from the spec's by a letter, one is missing or one more is there, "Nothing found" is written a second time and not taken from the photograph's table, the card's words are put among the seven of every card or into `STATES` and so get a pill, or a page or the shell writes one of them as a text of its own, in quotation marks or between two tags;
// no_claim=the sources are read as text, without their comments: a word put together from parts would not be seen. That the Agents page shows these words is its own test's.
test("the words of the Inspection agent's card and of a reading's two tasks are this file's", async () => {
  const { AGENT_RECORD, INSPECTION_RECORD, PHOTOGRAPH, READING_TASK } =
    await import("./states");

  // The five words of the card, in the card's order.
  expect(Object.entries(INSPECTION_RECORD)).toEqual([
    ["read", "Photographs read"],
    ["nothing_found", "Nothing found"],
    ["needs_person", "Handed to a person"],
    ["findings", "Findings proposed"],
    ["closings", "Closings proposed"],
  ]);
  // The second is the photograph's state's own.
  expect(INSPECTION_RECORD.nothing_found).toBe(PHOTOGRAPH.nothing_found.text);
  expect(code("src/states.ts").match(/"Nothing found"/g)).toHaveLength(1);
  // The two tasks, by their names.
  expect(Object.entries(READING_TASK)).toEqual([
    ["read_photograph", "Read the photograph"],
    ["propose_finding", "Propose a finding"],
  ]);

  // What waits, what was approved and what was rejected keep the words
  // every card has: the card's table holds none of its own for them, and
  // the seven are as they were.
  expect(Object.keys(AGENT_RECORD)).toHaveLength(7);
  const every: string[] = Object.values(AGENT_RECORD);
  for (const words of Object.values(INSPECTION_RECORD)) {
    expect(every).not.toContain(words);
  }
  // Plain words, and no table of `STATES`.
  const tables: unknown[] = Object.values(STATES);
  for (const words of [INSPECTION_RECORD, READING_TASK]) {
    expect(tables).not.toContain(words);
    for (const text of Object.values(words)) {
      expect(typeof text).toBe("string");
    }
  }

  // No page and nothing of the shell writes one of the words itself: the
  // Agents page asks this file.
  const sources = [
    ...pagesAndShell(),
    ...files
      .readdirSync(`${WEB}/src/pages/inspections`)
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\./.test(name))
      .map((name) => `src/pages/inspections/${name}`),
  ];
  expect(sources).toContain("src/pages/AgentRuns.tsx");
  // "Nothing found." with its full stop is a sentence of the Documents
  // page's search, and no count's label.
  const written =
    /Photographs read|Nothing found(?!\.)|Handed to a person|Findings proposed|Closings proposed|Read the photograph|Propose a finding/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  expect(written.test('<p className="status">Nothing found.</p>')).toBe(false);
  const agents = code("src/pages/AgentRuns.tsx");
  expect(agents).toMatch(/\bINSPECTION_RECORD\.read\b/);
  expect(agents).toMatch(/\bREADING_TASK\.read_photograph\b/);
  expect(agents).toMatch(/\bREADING_TASK\.propose_finding\b/);
  // The scan sees what it looks for.
  expect(written.test("<dt>Photographs read</dt>")).toBe(true);
  expect(written.test('text: "Propose a finding"')).toBe(true);
});

// --- Three more kinds (docs/specs/m4-7-3-three-more-kinds.md) --------------

/**
 * The kinds of rule as the server's own file writes them: the names of
 * `RULE_KINDS` of `server/inspections/kinds.py`, in the tuple's order,
 * each as the text its constant holds. The `web` service has the whole
 * repository at `/repo`, so the file is read from the disk, as text, as
 * `commands.test.ts` reads the server's files.
 */
function serverRuleKinds(): string[] {
  const text = read("../server/inspections/kinds.py");
  // A constant and the text it holds, as `LAWN = "lawn"`.
  const constants = new Map<string, string>();
  for (const found of text.matchAll(/^([A-Z_]+) = "([a-z_]+)"$/gm)) {
    constants.set(String(found[1]), String(found[2]));
  }
  const tuple = /^RULE_KINDS = \(([^)]*)\)$/m.exec(text);
  return (tuple?.[1] ?? "")
    .split(",")
    .map((name) => name.trim())
    .filter((name) => name !== "")
    .map((name) => constants.get(name) ?? `no constant ${name}`);
}

/** The kinds of a rule line as the generated schema writes them, in the
 * schema's order: `web/openapi.json` as it is committed, read as text. */
function schemaRuleKinds(): unknown {
  const schema = JSON.parse(read("openapi.json")) as {
    components: {
      schemas: Record<
        string,
        { properties?: Record<string, { enum?: unknown }> } | undefined
      >;
    };
  };
  return schema.components.schemas.InspectionRuleOut?.properties?.kind?.enum;
}

// protects=M4-7-3 criterion 3, the screens' side, and the last sentence of "The pages": the one table of the kinds' words writes the six kinds of rule in the order every list of them has, which is the order of `RULE_KINDS` of the server's own file and of a rule line's kind in the generated schema, the three of this piece after the three it had, each with the name and the product's words of the spec's table; and beside the Inspections page two more files show a kind's name, the words of a thing and the Agents page, and each takes it from this table: no page, nothing of the shell and neither of the two writes a kind's name itself;
// fails_when=the table writes `mildew` before `weeds` or any kind out of the server's order, lacks a kind the server has or holds one it has not, the server's tuple or the schema's list is brought to another order or another length without the table, a name or a sentence of a new kind differs from the spec's table by a letter, or a page, a file of the shell, a file of the Inspections page or `things.tsx` writes "Weeds", "Mildew", "Mailbox" or one of the three earlier names as a text of its own, in quotation marks or between two tags;
// no_claim=the server's file and the schema are read as text, as they are committed: that the schema is the generated one is the gate's own comparison, and that the server's five other lists are `RULE_KINDS` is the server's tests'. That the table lacks no kind of the schema is the type check's too, which refuses a table without a key. The sources are read without their comments: a name put together from parts would not be seen. That each view shows what the table holds is the views' own tests'.
test("the six kinds of rule are the server's and the schema's, in their order, with the spec's words, and no other file writes a kind's name", async () => {
  const { RULE_KIND } = await import("./states");
  const SIX = [
    "lawn",
    "trash_containers",
    "vehicles",
    "weeds",
    "mildew",
    "mailbox",
  ];

  // The table, the server's tuple and the schema's list: one order.
  expect(Object.keys(RULE_KIND)).toEqual(SIX);
  expect(serverRuleKinds()).toEqual(SIX);
  expect(schemaRuleKinds()).toEqual(SIX);
  expect(Object.keys(RULE_KIND)).toEqual(serverRuleKinds());
  expect(Object.keys(RULE_KIND)).toEqual(schemaRuleKinds());

  // The spec's table of "The six kinds", written out: the three new kinds
  // stand after the three the table had, in this order.
  expect(Object.entries(RULE_KIND).slice(3)).toEqual([
    [
      "weeds",
      {
        name: "Weeds",
        words:
          "Weeds in the walk and the driveway of a home, where the owner keeps them.",
      },
    ],
    [
      "mildew",
      {
        name: "Mildew",
        words:
          "Mildew and stains on the outside walls of a home, where the owner keeps them.",
      },
    ],
    ["mailbox", { name: "Mailbox", words: "A home's mailbox and its post." }],
  ]);

  // No page, nothing of the shell, no file of the Inspections page and not
  // the words of a thing write a kind's name as a text of their own.
  const sources = [
    ...new Set([...pagesAndShell(), ...inspectionSources(), "src/things.tsx"]),
  ];
  for (const path of [
    "src/pages/AgentRuns.tsx",
    "src/pages/Work.tsx",
    "src/pages/AuditLog.tsx",
    "src/pages/inspections/Rules.tsx",
    "src/pages/inspections/RecordFinding.tsx",
  ]) {
    expect(sources).toContain(path);
  }
  const names = Object.values(RULE_KIND).map((kind) => kind.name);
  expect(names).toEqual([
    "Lawn",
    "Trash containers",
    "Vehicles",
    "Weeds",
    "Mildew",
    "Mailbox",
  ]);
  const written = new RegExp(`["'\`>]\\s*(${names.join("|")})\\s*["'\`<]`);
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  // The scan sees what it looks for, and does not take a word of a
  // sentence for a name.
  expect(written.test("<td>Mildew</td>")).toBe(true);
  expect(written.test('add("rule_kind", "Mailbox");')).toBe(true);
  expect(written.test("return `Weeds`;")).toBe(true);
  expect(written.test('"Weeds stand in the joints of the driveway."')).toBe(
    false,
  );
  // The two files outside the Inspections page that show a kind's name
  // ask this table for it.
  expect(code("src/things.tsx")).toMatch(/\bRULE_KIND\b/);
  expect(code("src/pages/AgentRuns.tsx")).toMatch(/\bRULE_KIND\b/);
});

// --- The Owner reply agent (docs/specs/m4-2-2-owner-reply-agent.md) ---------

// protects=M4-2-2, "The Agents page", and look rule 5: what a run of a drafted reply has come to is its email's status, by the one table of an owner's email's states and no table of a run's own: for each of the four statuses a run can have the very state the owners' emails' page shows; the five tasks of a drafted reply and the one label the agent's card has of its own, "Then replied to by hand", stand in this file and nowhere else, none a state of one thing, so the table of states holds what it held and the seven labels every card has are as they were;
// fails_when=the table of runs holds a copy of an owner's email's states, or other words or another colour for one of them, a run of a drafted reply reads another kind's words, a state the table does not hold is printed in a colour or fails the page, one of the five tasks' words or the card's label differs by a letter, one is missing or one more is there, the card's label is put among the seven of every card or the bill's word is changed for it, one of the two is put into `STATES` and so gets a pill, or a page, a file of the owners' emails' page or the shell writes one of them as a text of its own;
// no_claim=the sources are read as text, without their comments: a word put together from parts would not be seen. That the Agents page draws these words is its own tests'.
test("a drafted reply's run has come to its email's status, and its tasks' words and its card's own label are this file's", async () => {
  // Taken here, so that no line this file held before is changed.
  const { AGENT_RECORD, OWNER_EMAIL, OWNER_REPLY_RECORD, REPLY_TASK } =
    await import("./states");

  // The four statuses a drafted reply's run can have, with the words and
  // the colour the spec's table gives an owner's email.
  const states: [keyof typeof OWNER_EMAIL, string, Colour][] = [
    ["drafted", "To decide", "amber"],
    ["needs_person", "Needs a person", "amber"],
    ["replied", "Replied", "green"],
    ["set_aside", "Set aside", "grey"],
  ];
  expect(states.map(([state]) => state)).toEqual(
    Object.keys(OWNER_EMAIL).filter((state) => state !== "new"),
  );
  for (const [state, text, colour] of states) {
    const shown = runState("owner_reply_draft", state);
    expect(shown, state).toEqual({ text, colour });
    // The very state of the email's table, and no copy of it.
    expect(shown, state).toBe(OWNER_EMAIL[state]);
  }
  // A state the table does not hold is shown as it came, quietly, and
  // another kind's word for a run that waits is none of a drafted reply's.
  expect(runState("owner_reply_draft", "proposed")).toEqual({
    text: "proposed",
    colour: "grey",
  });
  expect(runState("owner_reply_draft", "toString")).toEqual({
    text: "toString",
    colour: "grey",
  });
  // Twice in the file: an owner's email's state, and that of a question
  // asked in the portal, each once.
  expect(code("src/states.ts").match(/"Replied"/g)).toHaveLength(2);

  // The five tasks, by their names, in a run's order.
  expect(Object.entries(REPLY_TASK)).toEqual([
    ["read_documents", "Read the documents"],
    ["read_account", "Read the home's account"],
    ["draft_reply", "Draft the reply"],
    ["propose_reply", "Propose the reply"],
    ["finalize_reply", "Finish the email"],
  ]);
  // The card's one label of its own. The seven every card has are as they
  // were, the bill's word among them.
  expect(Object.entries(OWNER_REPLY_RECORD)).toEqual([
    ["then_by_hand", "Then replied to by hand"],
  ]);
  expect(Object.keys(AGENT_RECORD)).toHaveLength(7);
  expect(AGENT_RECORD.then_by_hand).toBe("Then recorded by hand");
  expect(Object.values(AGENT_RECORD)).not.toContain(
    OWNER_REPLY_RECORD.then_by_hand,
  );
  // Plain words, and no table of `STATES`.
  const tables: unknown[] = Object.values(STATES);
  for (const words of [OWNER_REPLY_RECORD, REPLY_TASK]) {
    expect(tables).not.toContain(words);
    for (const text of Object.values(words)) {
      expect(typeof text).toBe("string");
    }
  }

  // No page, no file of the owners' emails' page and nothing of the shell
  // writes one of the words itself: the Agents page asks this file.
  const sources = [
    ...pagesAndShell(),
    ...files
      .readdirSync(`${WEB}/src/pages/owner-emails`)
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\./.test(name))
      .map((name) => `src/pages/owner-emails/${name}`),
  ];
  expect(sources).toContain("src/pages/AgentRuns.tsx");
  expect(sources).toContain("src/pages/owner-emails/words.ts");
  const written =
    /Then replied to by hand|Read the documents|Read the home's account|Draft the reply|Propose the reply|Finish the email/;
  expect(sources.filter((path) => written.test(code(path)))).toEqual([]);
  const agents = code("src/pages/AgentRuns.tsx");
  expect(agents).toMatch(/\bOWNER_REPLY_RECORD\b/);
  for (const task of Object.keys(REPLY_TASK)) {
    expect(agents, task).toMatch(new RegExp(`\\bREPLY_TASK\\.${task}\\b`));
  }
  // The scan sees what it looks for.
  expect(written.test("<dt>Then replied to by hand</dt>")).toBe(true);
  expect(written.test('text: "Finish the email"')).toBe(true);
});

// --- The insurance a vendor must carry (docs/specs/v3-insurance-required.md, criterion 12) ---

// protects=criterion 12: no standing the server can send is shown as nothing: each name of the generated schema's state, read from `web/openapi.json`, in every place it stands, has words and the amber colour in `standingState`, and only `good` has none; and the two of the insurance a vendor must carry read as the spec has them;
// fails_when=a state is added to the server and exported with no words here, a state but `good` gives no pill or one of another colour, two states read alike, the two shapes of a standing name other states, or one of the two new states has other words;
// no_claim=the names are the exported file's: that it is the server's own is held by `make check`, and that `StandingState` is the rule's `STANDINGS` by a test of the server's.
test("every standing of the schema but good has words of its own", async () => {
  const { standingState, VENDOR_STANDING } = await import("./states");
  type Standing = NonNullable<Parameters<typeof standingState>[0]>;
  const schema = JSON.parse(read("openapi.json")) as {
    components: {
      schemas: Record<
        string,
        { properties?: { state?: { enum?: string[] } } } | undefined
      >;
    };
  };
  const statesOf = (name: string) =>
    schema.components.schemas[name]?.properties?.state?.enum ?? [];
  const names = statesOf("VendorStandingOut");
  expect(names).toEqual(statesOf("VendorStandingDetailOut"));
  expect(names).toContain("good");
  expect(names).toContain("insurance_missing");
  expect(names).toContain("insurance_below");

  const texts: string[] = [];
  for (const state of names) {
    const shown = standingState({ state, soon_days: 30 } as Standing);
    if (state === "good") {
      expect(shown).toBeNull();
      continue;
    }
    expect(shown?.colour, state).toBe("amber");
    expect(shown?.text ?? "", state).toMatch(/^[A-Z][a-z]/);
    texts.push(shown?.text ?? "");
  }
  expect(new Set(texts).size).toBe(names.length - 1);

  expect(VENDOR_STANDING.insurance_missing).toEqual({
    text: "No liability insurance on file",
    colour: "amber",
  });
  expect(VENDOR_STANDING.insurance_below).toEqual({
    text: "Insurance below what is required",
    colour: "amber",
  });
});
