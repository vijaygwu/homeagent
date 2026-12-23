// The words of a kind of work (docs/specs/u4-what-waits-first.md, U4-12, and
// what U4-31 and U4-37 hold of this file and of the generated schema): the
// table is the spec's, a count carries its noun, and the file writes no
// colour, names no other origin and sets no HTML.
//
// This is a test of the screens: the `web` service has the repository at
// `/repo`, so the generated schema is read from the disk, as text.
import { expect, test } from "vitest";
import { KIND_WORDS, KINDS, type Kind, kindCount, kindOf } from "./work";
import workWordsSource from "./work.ts?raw";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");

// The table of part 2 of the spec with the seven headings of Work, written
// out here and not taken from the file, and the eighth, which inspections
// by hand gave it (docs/specs/m4-7-1-inspections.md).
const TABLE: [Kind, string, string, string][] = [
  [
    "proposal",
    "Proposals to decide",
    "proposal to decide",
    "proposals to decide",
  ],
  [
    "invoice_email",
    "Invoice emails for a person",
    "invoice email for a person",
    "invoice emails for a person",
  ],
  [
    "bill_to_approve",
    "Bills to approve",
    "bill to approve",
    "bills to approve",
  ],
  ["bill_to_pay", "Bills to pay", "bill to pay", "bills to pay"],
  [
    "bank_to_reconcile",
    "Bank accounts to reconcile",
    "bank account to reconcile",
    "bank accounts to reconcile",
  ],
  [
    "month_to_close",
    "Months ready to close",
    "month ready to close",
    "months ready to close",
  ],
  ["packet_to_make", "Packets to make", "packet to make", "packets to make"],
  [
    "violation_to_notice",
    "Violations that need a notice",
    "violation needs a notice",
    "violations need a notice",
  ],
  // The ninth, which the reading of the photographs gave it
  // (docs/specs/m4-7-2-photograph-reading.md).
  [
    "photograph_to_look_at",
    "Photographs that need a person",
    "photograph needs a person",
    "photographs need a person",
  ],
  // The tenth, which owners' emails gave it
  // (docs/specs/m4-2-1-owner-emails.md).
  [
    "owner_email",
    "Owner emails to answer",
    "owner email to answer",
    "owner emails to answer",
  ],
  // The eleventh, which the questions owners ask in the portal gave it
  // (docs/specs/m4-3-homeowner-assistant.md).
  [
    "owner_question",
    "Owner questions to answer",
    "owner question to answer",
    "owner questions to answer",
  ],
  // The twelfth, which the invoices vendors send from their portal gave it
  // (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  [
    "vendor_submission",
    "Vendor invoices to record",
    "vendor invoice to record",
    "vendor invoices to record",
  ],
  // The thirteenth, which the requests to change the outside of a home gave
  // it (docs/specs/m2-3-architectural-requests.md).
  [
    "architectural_request",
    "Architectural requests to decide",
    "architectural request to decide",
    "architectural requests to decide",
  ],
  // The fourteenth, which the check of what the Invoice agent read gave it
  // (docs/specs/a1-agent-track-record.md).
  ["bill_to_check", "Bills to check", "bill to check", "bills to check"],
];

// protects=U4-12: a kind of work reads the same on Today and on Work: its card's heading, and a count of its items with its noun, in the singular for one;
// fails_when=the table lacks a kind or holds another, a heading or a count's words differ from the spec's, the kinds stand in another order than the queue gives them, a count of one reads with the plural or any other number with the singular, or a value that is no kind is read as one;
// no_claim=the words alone; that the two pages draw them is held by the pages' own tests. That no kind is left out is also the type check's, which refuses a table that lacks a key.
test("the words of the fourteen kinds are the spec's, and a count carries its noun", () => {
  expect(KINDS).toEqual(TABLE.map(([kind]) => kind));
  expect(Object.keys(KIND_WORDS)).toEqual(TABLE.map(([kind]) => kind));
  expect(KIND_WORDS).toEqual(
    Object.fromEntries(
      TABLE.map(([kind, heading, one, several]) => [
        kind,
        { heading, one, several },
      ]),
    ),
  );
  for (const [kind, , one, several] of TABLE) {
    expect(kindCount(kind, 1)).toBe(`1 ${one}`);
    for (const count of [0, 2, 3, 11, 21, 24, 101, 1000]) {
      expect(kindCount(kind, count), `${kind} ${count}`).toBe(
        `${count} ${several}`,
      );
    }
    // The plural is not the singular with a letter more at its end only:
    // the two are written out, and differ.
    expect(one).not.toBe(several);
  }
  expect(kindCount("bill_to_approve", 1)).toBe("1 bill to approve");
  expect(kindCount("bill_to_pay", 24)).toBe("24 bills to pay");
  expect(kindCount("invoice_email", 2)).toBe("2 invoice emails for a person");
  expect(kindCount("month_to_close", 1)).toBe("1 month ready to close");
  expect(kindCount("photograph_to_look_at", 1)).toBe(
    "1 photograph needs a person",
  );
  expect(kindCount("photograph_to_look_at", 3)).toBe(
    "3 photographs need a person",
  );

  // The kind an address names.
  for (const [kind] of TABLE) {
    expect(kindOf(kind)).toBe(kind);
  }
  for (const not of [null, "", "bills", "Bill_to_pay", "bill_to_pay ", "all"]) {
    expect(kindOf(not), String(not)).toBeUndefined();
  }
});

// protects=U4-31: the file of the kinds' words holds words and nothing else: it writes no colour and no style, names no other origin and sets no HTML, as the pages that read it do;
// fails_when=the source holds an inline style, a colour, an address of another host, a way to set HTML, the class of a pill, or builds a calendar object;
// no_claim=the source is read as text, with no floor on its length: a table of words may be short.
test("work.ts writes no colour, names no other origin and sets no HTML", () => {
  const source = workWordsSource;
  expect(source).toContain("KIND_WORDS");
  expect(source.match(/\bstyle\s*=/g)).toBeNull();
  expect(source.match(/#[0-9a-f]{3,8}\b/gi)).toBeNull();
  expect(source.match(/\b(rgba?|hsla?)\s*\(/gi)).toBeNull();
  expect(source.match(/\b(fill|stroke|color)\s*=/g)).toBeNull();
  expect(source.match(/https?:|\/\/[a-z0-9.-]+\.[a-z]{2,}/gi)).toBeNull();
  expect(
    source.match(/dangerouslySetInnerHTML|innerHTML|outerHTML/g),
  ).toBeNull();
  expect(
    source.match(/<img\b|<link\b|<script\b|<iframe\b|@import|url\(/g),
  ).toBeNull();
  // It holds words and no state: no class of a pill, and no calendar
  // object.
  expect(source.match(/\bpill\b|className/g)).toBeNull();
  expect(source.match(/\bDate\b|Intl\./g)).toBeNull();
});

type Schema = {
  components: {
    schemas: Record<
      string,
      { properties: Record<string, unknown>; required?: string[] }
    >;
  };
  paths: Record<
    string,
    { get?: { parameters?: { name: string; schema: unknown }[] } }
  >;
};

/** Every value a schema allows, whatever `anyOf` it is wrapped in. */
function valuesOf(schema: unknown): unknown[] {
  if (typeof schema !== "object" || schema === null) {
    return [];
  }
  const node = schema as { enum?: unknown[]; anyOf?: unknown[]; type?: string };
  return [
    ...(node.enum ?? []),
    ...(node.anyOf ?? []).flatMap(valuesOf),
    ...(node.type === "null" ? [null] : []),
  ];
}

// protects=U4-37: what the three readings send is what the pages are built on: an item holds a count and neither an invoice number nor an amount, a target holds an email's id and may name the close desk, the board holds its totals, and `waiting` is a value of the two lists' parameter and of no answer;
// fails_when=the generated schema's `WorkItemOut` lacks `count` or holds `invoice_number` or `amount_cents`, its date may not be null, `TargetOut` lacks `email_id` or the page `close`, `BoardOut` lacks `totals`, the parameter `status` of a list does not take `waiting`, or the `status` of an email or a questionnaire in an answer does;
// no_claim=`web/openapi.json` as it is committed, read as text; that it is the generated one is the gate's own comparison, and that the server answers by it is held by the server's tests.
test("the generated schema holds the shapes this piece sends", () => {
  const schema = JSON.parse(
    files.readFileSync(`${node.process.cwd()}/openapi.json`, "utf8"),
  ) as Schema;
  const of = (name: string) => {
    const found = schema.components.schemas[name];
    if (found === undefined) {
      throw new Error(`the schema has no ${name}`);
    }
    return found;
  };
  expect(Object.keys(of("WorkItemOut").properties).sort()).toEqual([
    "agent",
    "association",
    "count",
    "date",
    "due",
    "period",
    "reason",
    "reconciliation",
    "target",
    "thing",
    "title",
    "total_cents",
  ]);
  expect(of("WorkItemOut").required).toContain("count");
  expect(valuesOf(of("WorkItemOut").properties.date)).toContain(null);
  expect(Object.keys(of("TargetOut").properties).sort()).toEqual([
    "architectural_request_id",
    "association_id",
    "bank_account_id",
    "email_id",
    "page",
    "period",
    "photograph_id",
    "question_id",
    "questionnaire_id",
    "round_id",
    "status",
    "submission_id",
    "violation_id",
  ]);
  expect(valuesOf(of("TargetOut").properties.page)).toEqual([
    "invoices",
    "audit",
    "bills",
    "bank",
    "trial-balance",
    "board-packets",
    "questionnaire",
    "board-reports",
    "close",
    "inspections",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "rule_sheet",
    "track_record",
  ]);
  expect(Object.keys(of("BoardOut").properties).sort()).toEqual([
    "items",
    "scope",
    "totals",
    "unplaced",
  ]);
  expect(of("BoardOut").required).toContain("totals");

  // `waiting` is a value of the parameter of each list.
  const asked = (path: string) => {
    const status = schema.paths[path]?.get?.parameters?.find(
      (parameter) => parameter.name === "status",
    );
    return valuesOf(status?.schema);
  };
  expect(asked("/api/invoice-emails")).toEqual([
    "new",
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "recorded_by_hand",
    "set_aside",
    "waiting",
    null,
  ]);
  expect(asked("/api/lender-questionnaires")).toEqual([
    "new",
    "drafted",
    "needs_person",
    "finalized",
    "waiting",
    null,
  ]);
  // And of no answer: a questionnaire keeps the states it had, and an
  // email its five and then the two of what a person did with it
  // (docs/specs/i2-a-next-step-in-the-inbox.md), in that order.
  for (const name of ["InvoiceEmailOut", "InvoiceEmailDetailOut"]) {
    expect(valuesOf(of(name).properties.status), name).toEqual([
      "new",
      "proposed",
      "needs_person",
      "approved",
      "rejected",
      "recorded_by_hand",
      "set_aside",
    ]);
  }
  for (const name of ["QuestionnaireItemOut", "QuestionnaireDetailOut"]) {
    expect(valuesOf(of(name).properties.status), name).toEqual([
      "new",
      "drafted",
      "needs_person",
      "finalized",
    ]);
  }
});
