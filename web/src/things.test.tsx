// A thing in words, and the address it is shown at
// (docs/specs/u5-rows-that-name-the-thing.md, U5-13): what
// `web/src/things.tsx` writes for a proposal on Work and for an entry of
// the Audit log alike.
import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import type { components } from "./api/schema";
import { addressOf } from "./pages/Work";
import {
  amountInWords,
  BETWEEN,
  type Thing,
  type ThingTarget,
  ThingWords,
  thingAddress,
  thingText,
} from "./things";

type WorkTarget = components["schemas"]["TargetOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const ACCOUNT_ID = "01960000-0000-7000-8000-0000000000b1";
const PACKET_ID = "01960000-0000-7000-8000-0000000000c1";
const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000d1";
const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
const EMAIL_ID = "01960000-0000-7000-8000-0000000000e2";
const VENDOR_ID = "01960000-0000-7000-8000-0000000000f1";
const UNDER = `/associations/${ASSOCIATION_ID}`;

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

// A thing of each of the fifteen kinds, as the rule of its commands gives
// one, and the words it reads by, written out.
const OF_EVERY_KIND: [Thing, string][] = [
  [
    thing("bill", {
      name: "Gonzalez, King and Dodson",
      invoice_number: "DEMO-0001",
      amount_cents: 125_000,
    }),
    "Gonzalez, King and Dodson · DEMO-0001 · 1,250.00",
  ],
  [
    thing("bank_month", { name: "Operating account", period: "2025-01" }),
    "Operating account · January 2025",
  ],
  [
    thing("bank_line", {
      name: "Operating account",
      amount_cents: 1_250,
      day: "2025-01-31",
    }),
    "Operating account · 12.50 · Jan 31, 2025",
  ],
  [thing("named", { name: "Summit Roofing" }), "Summit Roofing"],
  [thing("month", { period: "2025-01" }), "January 2025"],
  [thing("year", { period: "2025-01" }), "Fiscal year from January 2025"],
  [
    thing("packet", { period: "2025-02", version: 3 }),
    "February 2025 · version 3",
  ],
  [thing("report", { period: "2025-01" }), "January 2025"],
  [thing("close", { period: "2025-01" }), "January 2025"],
  [
    thing("questionnaire", { name: "Larkmoor Home Loans", home: "0001" }),
    "Larkmoor Home Loans · Home 0001",
  ],
  [thing("email", { name: "Invoice DEMO-0001" }), "Invoice DEMO-0001"],
  [thing("home", { home: "0001" }), "Home 0001"],
  [
    thing("entry", { name: "Accrue the insurance", day: "2025-01-31" }),
    "Accrue the insurance · Jan 31, 2025",
  ],
  [
    thing("transfer", { amount_cents: 500_000, day: "2025-03-01" }),
    "5,000.00 · Mar 1, 2025",
  ],
  [thing("command", { command_name: "pay_vendor_bill" }), "Pay a bill"],
];

// protects=U5-13: a thing reads the same on Work and in the Audit log, since one file words it: the values that are there, in one order, joined by " · ", each written as the other pages write it;
// fails_when=a thing of one of the fifteen kinds reads otherwise than written out here, the values stand in another order, a home lacks "Home ", a version "version ", a fiscal year "Fiscal year from ", an email with no subject reads empty and not "(no subject)", an amount of zero is left out or reads empty and not "0.00", a day or a month is printed as stored, or the command a thing names is printed as stored and not as its proposed phrase;
// no_claim=the things are written by the test, one of each kind and the cases of part 2 of the spec; that the server sends such things is held by the server's tests.
test("a thing of each of the fifteen kinds reads by its values, in one order", () => {
  // One of each kind, and no kind twice.
  expect(new Set(OF_EVERY_KIND.map(([one]) => one.kind)).size).toBe(15);
  expect(OF_EVERY_KIND).toHaveLength(15);
  for (const [one, words] of OF_EVERY_KIND) {
    expect(thingText(one), one.kind).toBe(words);
  }

  // The order of the values, with every one of them there: the command,
  // the name, the home, the number, the amount, the day, the month and
  // the version.
  expect(
    thingText(
      thing("bill", {
        command_name: "record_vendor_invoice",
        name: "Gonzalez, King and Dodson",
        home: "0001",
        invoice_number: "DEMO-0001",
        amount_cents: 125_000,
        day: "2025-01-31",
        period: "2025-02",
        version: 3,
      }),
    ),
  ).toBe(
    "Record a bill · Gonzalez, King and Dodson · Home 0001 · DEMO-0001 · 1,250.00 · Jan 31, 2025 · February 2025 · version 3",
  );
  expect(BETWEEN).toBe(" · ");

  // A decision names what its proposal's command names: the command by
  // its proposed phrase, and never as stored.
  expect(
    thingText(
      thing("bill", {
        command_name: "record_vendor_invoice",
        name: "Gonzalez, King and Dodson",
        invoice_number: "DEMO-0001",
        amount_cents: 125_000,
      }),
    ),
  ).toBe("Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00");
  expect(
    thingText(
      thing("packet", {
        command_name: "make_board_packet",
        period: "2025-02",
        version: 3,
      }),
    ),
  ).toBe("Make a board packet · February 2025 · version 3");
  // A limit set on a command: the command and the cap.
  expect(
    thingText(
      thing("command", {
        command_name: "pay_vendor_bill",
        amount_cents: 50_000,
      }),
    ),
  ).toBe("Pay a bill · 500.00");
  // A name the table of phrases lacks is still no name as stored.
  expect(
    thingText(thing("command", { command_name: "archive_old_ledger" })),
  ).toBe("Archive old ledger");
  for (const name of [
    "pay_vendor_bill",
    "make_board_packet",
    "set_up_ledger",
  ]) {
    const words = thingText(thing("command", { command_name: name }));
    expect(words, name).not.toContain("_");
    expect(words, name).not.toBe(name);
  }

  // An email with no subject, with its target or without one.
  expect(thingText(thing("email"))).toBe("(no subject)");
  expect(
    thingText(
      thing("email", { target: shownAt("invoices", { email_id: EMAIL_ID }) }),
    ),
  ).toBe("(no subject)");
  // No other kind gains words for a name it lacks.
  expect(thingText(thing("named"))).toBe("");
  expect(thingText(thing("questionnaire", { home: "0001" }))).toBe("Home 0001");

  // An amount of zero is said, as "0.00".
  expect(thingText(thing("home", { home: "0001", amount_cents: 0 }))).toBe(
    "Home 0001 · 0.00",
  );
  expect(
    thingText(thing("transfer", { amount_cents: 0, day: "2025-03-01" })),
  ).toBe("0.00 · Mar 1, 2025");
  expect(amountInWords(0)).toBe("0.00");
  expect(amountInWords(5)).toBe("0.05");
  expect(amountInWords(125_000)).toBe("1,250.00");
  expect(amountInWords(3_786_486)).toBe("37,864.86");

  // A home's amount, and a month that is no fiscal year.
  expect(thingText(thing("home", { home: "0001", amount_cents: 25_000 }))).toBe(
    "Home 0001 · 250.00",
  );
  expect(thingText(thing("month", { period: "2025-12" }))).toBe(
    "December 2025",
  );
});

// protects=U5-13: the words of a thing are drawn as text: a number and an amount each in an element that does not break over two lines, and a stored name character for character, never as markup;
// fails_when=what `ThingWords` draws reads otherwise than `thingText` writes, an invoice's number or an amount stands outside a `span.nowrap` or another value inside one, or a name that holds `<b>` is drawn as an element;
// no_claim=the component is drawn alone, with no page around it; the pages that draw it are held by their own tests.
test("ThingWords draws a thing's words, with a number and an amount each in a span.nowrap", () => {
  for (const [one, words] of OF_EVERY_KIND) {
    const { container, unmount } = render(<ThingWords thing={one} />);
    expect(container.textContent, one.kind).toBe(words);
    expect(container.textContent, one.kind).toBe(thingText(one));
    unmount();
  }

  const bill = render(
    <ThingWords
      thing={thing("bill", {
        command_name: "record_vendor_invoice",
        name: "Gonzalez, King and Dodson",
        invoice_number: "DEMO-0001",
        amount_cents: 125_000,
        day: "2025-01-31",
      })}
    />,
  );
  expect(bill.container.textContent).toBe(
    "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00 · Jan 31, 2025",
  );
  // The number and the amount, each in its own element, and nothing else.
  expect(
    Array.from(bill.container.querySelectorAll("span")).map((span) => [
      span.className,
      span.textContent,
    ]),
  ).toEqual([
    ["nowrap", "DEMO-0001"],
    ["nowrap", "1,250.00"],
  ]);
  expect(bill.container.children).toHaveLength(2);
  bill.unmount();

  // An amount of zero is drawn, and does not break.
  const nothing = render(
    <ThingWords thing={thing("home", { home: "0001", amount_cents: 0 })} />,
  );
  expect(nothing.container.textContent).toBe("Home 0001 · 0.00");
  expect(nothing.container.querySelector("span.nowrap")?.textContent).toBe(
    "0.00",
  );
  nothing.unmount();

  // A thing with no number and no amount holds no element at all.
  const plain = render(
    <ThingWords thing={thing("packet", { period: "2025-02", version: 3 })} />,
  );
  expect(plain.container.children).toHaveLength(0);
  plain.unmount();

  // A stored name is shown character for character.
  const marked = render(
    <ThingWords
      thing={thing("named", {
        name: "<b>Bold</b> & Sons <script>alert(1)</script>",
      })}
    />,
  );
  expect(marked.container.textContent).toBe(
    "<b>Bold</b> & Sons <script>alert(1)</script>",
  );
  expect(marked.container.querySelector("b, script")).toBeNull();
  expect(marked.container.children).toHaveLength(0);
  marked.unmount();
  const number = render(
    <ThingWords
      thing={thing("bill", { invoice_number: "<b>7</b>", amount_cents: 100 })}
    />,
  );
  expect(number.container.textContent).toBe("<b>7</b> · 1.00");
  expect(number.container.querySelector("b")).toBeNull();
});

// protects=U5-13: a thing with a target leads to the page where the thing is shown by itself, or as the one subject of its page: one of nine addresses, each holding what its page reads and nothing more; and for the six pages a work item's target has too, the address is the one Work gives the same values, so that one place has one address;
// fails_when=one of the nine addresses is written otherwise than here, a bank account with no month gains `&period=null` or loses its account, an address holds `null` or `undefined`, or for a bank account's month, a month's trial balance, a drafted report, the close desk, a questionnaire or an email `thingAddress` gives another address than `addressOf` of `web/src/pages/Work.tsx` gives the same values;
// no_claim=the targets are written by the test; that a target holds only ids of rows the reading found is the server's test, and that each address opens its page is the browser file's.
test("thingAddress gives the nine addresses, and those of Work for the six pages they share", () => {
  const addresses: [ThingTarget, string][] = [
    [
      shownAt("bank", {
        association_id: ASSOCIATION_ID,
        bank_account_id: ACCOUNT_ID,
        period: "2025-01",
      }),
      `${UNDER}/bank?account=${ACCOUNT_ID}&period=2025-01`,
    ],
    [
      shownAt("trial-balance", {
        association_id: ASSOCIATION_ID,
        period: "2025-01",
      }),
      `${UNDER}/trial-balance?period=2025-01`,
    ],
    [
      shownAt("board-packet", {
        association_id: ASSOCIATION_ID,
        packet_id: PACKET_ID,
      }),
      `${UNDER}/board-packets/${PACKET_ID}`,
    ],
    [
      shownAt("board-reports", {
        association_id: ASSOCIATION_ID,
        period: "2025-01",
      }),
      `${UNDER}/board-packets/reports?period=2025-01`,
    ],
    [shownAt("close", { association_id: ASSOCIATION_ID }), `${UNDER}/close`],
    [
      shownAt("questionnaire", { questionnaire_id: QUESTIONNAIRE_ID }),
      `/questionnaires/${QUESTIONNAIRE_ID}`,
    ],
    [shownAt("invoices", { email_id: EMAIL_ID }), `/invoices/${EMAIL_ID}`],
    [shownAt("vendor", { vendor_id: VENDOR_ID }), `/vendors/${VENDOR_ID}`],
    [
      shownAt("document", {
        association_id: ASSOCIATION_ID,
        document_id: DOCUMENT_ID,
      }),
      `${UNDER}/documents/${DOCUMENT_ID}`,
    ],
  ];
  // The nine pages, each once.
  expect(new Set(addresses.map(([target]) => target.page)).size).toBe(9);
  expect(addresses).toHaveLength(9);
  for (const [target, address] of addresses) {
    expect(thingAddress(target), target.page).toBe(address);
    expect(thingAddress(target), target.page).not.toMatch(/null|undefined/);
  }
  // A bank account that was opened has no month: the account alone.
  expect(
    thingAddress(
      shownAt("bank", {
        association_id: ASSOCIATION_ID,
        bank_account_id: ACCOUNT_ID,
      }),
    ),
  ).toBe(`${UNDER}/bank?account=${ACCOUNT_ID}`);

  // The six pages a work item's target has too: the same values give the
  // same address on Work.
  const shared: ThingTarget["page"][] = [
    "bank",
    "trial-balance",
    "board-reports",
    "close",
    "questionnaire",
    "invoices",
  ];
  const compared = addresses.filter(([target]) => shared.includes(target.page));
  expect(compared).toHaveLength(6);
  for (const [target, address] of compared) {
    const onWork: WorkTarget = {
      page: target.page as WorkTarget["page"],
      association_id: target.association_id,
      period: target.period,
      bank_account_id: target.bank_account_id,
      status: null,
      questionnaire_id: target.questionnaire_id,
      email_id: target.email_id,
      round_id: target.round_id,
      photograph_id: target.photograph_id,
      violation_id: target.violation_id,
      question_id: target.question_id,
      submission_id: target.submission_id,
      architectural_request_id: target.architectural_request_id,
    };
    expect(addressOf(onWork), target.page).toBe(address);
    expect(addressOf(onWork), target.page).toBe(thingAddress(target));
  }
});

// --- Names and records (docs/specs/n1-names-and-records.md, N1-31) ---------

// protects=N1-31 and N1-8: an entry or a proposal of `set_staff_name` reads by the person's address and the name that call set: `thingText` and `ThingWords` write a thing's `name_set` after its name, as a value of its own, joined as the others are, and a thing that has none reads as it read;
// fails_when=the name a call set is left out, stands before the address or after the home, is joined otherwise than " · ", is put into an element that does not break as a number is, is set as markup, or a thing with `name_set` null, or with no such name at all as every thing written before this piece, reads otherwise than it did;
// no_claim=the things are written by the test; that the server sends the address as the thing's `name` and the payload's name as its `name_set` is `server/work/tests/test_things.py`'s.
test("a thing's name_set is written after its name, and a thing with none reads as it read", async () => {
  // Taken here, so that no line this file held before is changed.
  const { thingNames } = await import("./things");

  // The thing of an entry of `set_staff_name`: the address, then the name.
  const named = thing("named", {
    name: "manager1@example.com",
    name_set: "Dana Whitcombe",
  });
  expect(thingText(named)).toBe("manager1@example.com · Dana Whitcombe");
  // An entry that removed the name: the address alone.
  expect(thingText(thing("named", { name: "manager1@example.com" }))).toBe(
    "manager1@example.com",
  );
  expect(
    thingText(thing("named", { name: "manager1@example.com", name_set: null })),
  ).toBe("manager1@example.com");
  // A decision on a proposal of the command: the phrase comes first.
  expect(
    thingText(
      thing("named", {
        command_name: "set_staff_name",
        name: "manager1@example.com",
        name_set: "Dana Whitcombe",
      }),
    ),
  ).toBe(
    "Change a staff member's name · manager1@example.com · Dana Whitcombe",
  );
  // Its place among the values: after the name and before the home.
  const every = thing("bill", {
    command_name: "record_vendor_invoice",
    name: "Gonzalez, King and Dodson",
    name_set: "Dana Whitcombe",
    home: "0001",
    invoice_number: "DEMO-0001",
    amount_cents: 125_000,
    day: "2025-03-10",
    period: "2025-02",
    version: 2,
  });
  expect(thingText(every)).toBe(
    "Record a bill · Gonzalez, King and Dodson · Dana Whitcombe · Home 0001 · DEMO-0001 · 1,250.00 · Mar 10, 2025 · February 2025 · version 2",
  );
  // An email with no subject keeps its words, and the name follows them.
  expect(thingText(thing("email", { name_set: "Dana Whitcombe" }))).toBe(
    "(no subject) · Dana Whitcombe",
  );

  // Every thing that was written before the value came reads as it read:
  // each of the fifteen, with no `name_set` and with it null.
  for (const [one, words] of OF_EVERY_KIND) {
    expect(Object.hasOwn(one, "name_set"), one.kind).toBe(false);
    expect(thingText(one), one.kind).toBe(words);
    expect(thingText({ ...one, name_set: null }), one.kind).toBe(words);
  }

  // Drawn: the same text, the name as text and in no element of its own,
  // character for character.
  const marked = thing("named", {
    name: "manager1@example.com",
    name_set: "<b>Dana</b> Whitcombe",
  });
  const { container } = render(<ThingWords thing={marked} />);
  expect(container.textContent).toBe(
    "manager1@example.com · <b>Dana</b> Whitcombe",
  );
  expect(container.textContent).toBe(thingText(marked));
  expect(container.querySelector("b")).toBeNull();
  expect(container.querySelector("span.nowrap")).toBeNull();

  // The names of a thing agree with its words, whatever it holds.
  expect(thingText(named)).toBe(thingNames(named));
});

// protects=N1-31: a file holds a thing's names in one cell and its other values each in a column of its own, so `thingNames` gives the parts of a thing's words that are names, its command's phrase, its name, the name a call set and its home, written and joined as `thingText` writes them, and nothing of its number, its amount, its day, its month or its version;
// fails_when=a name is written otherwise than the page writes it, as a home without "Home " or an email with no subject as an empty text, an amount, a number, a day, a month or a version is among the names, a name is left out, or a thing with none of the four gives anything but an empty text;
// no_claim=the things are written by the test; what a file's row holds of a thing is `reportCsv.test.tsx`'s.
test("thingNames gives a thing's phrase, name, name_set and home as thingText gives them, and nothing else", async () => {
  // Taken here, so that no line this file held before is changed.
  const { thingNames } = await import("./things");

  // Every value there: the four names, in the order of the words.
  const every = thing("bill", {
    command_name: "record_vendor_invoice",
    name: "Gonzalez, King and Dodson",
    name_set: "Dana Whitcombe",
    home: "0001",
    invoice_number: "DEMO-0001",
    amount_cents: 125_000,
    day: "2025-03-10",
    period: "2025-02",
    version: 2,
  });
  expect(thingNames(every)).toBe(
    "Record a bill · Gonzalez, King and Dodson · Dana Whitcombe · Home 0001",
  );
  // The words of a thing begin with its names: they are made of the same
  // parts, so each is written once.
  expect(thingText(every).startsWith(`${thingNames(every)}${BETWEEN}`)).toBe(
    true,
  );

  // Each alone.
  expect(
    thingNames(thing("command", { command_name: "pay_vendor_bill" })),
  ).toBe("Pay a bill");
  expect(thingNames(thing("named", { name: "Summit Roofing" }))).toBe(
    "Summit Roofing",
  );
  expect(thingNames(thing("home", { home: "0001" }))).toBe("Home 0001");
  expect(thingNames(thing("email"))).toBe("(no subject)");
  expect(
    thingNames(
      thing("named", {
        name: "manager1@example.com",
        name_set: "Dana Whitcombe",
      }),
    ),
  ).toBe("manager1@example.com · Dana Whitcombe");

  // A thing with none of the four: an empty text, whatever else it holds.
  for (const one of [
    thing("month", { period: "2025-01" }),
    thing("year", { period: "2025-01" }),
    thing("packet", { period: "2025-02", version: 3 }),
    thing("transfer", { amount_cents: 500_000, day: "2025-03-01" }),
    thing("bill", { invoice_number: "DEMO-0001", amount_cents: 0 }),
  ]) {
    expect(thingNames(one), one.kind).toBe("");
  }

  // For each of the fifteen kinds: the names are the words up to the first
  // value that is no name, and hold none of the others.
  for (const [one, words] of OF_EVERY_KIND) {
    const names = thingNames(one);
    expect(words.startsWith(names), one.kind).toBe(true);
    const rest = words.slice(names.length);
    expect(
      rest === "" || names === "" || rest.startsWith(BETWEEN),
      one.kind,
    ).toBe(true);
  }
  expect(OF_EVERY_KIND.map(([one]) => [one.kind, thingNames(one)])).toEqual([
    ["bill", "Gonzalez, King and Dodson"],
    ["bank_month", "Operating account"],
    ["bank_line", "Operating account"],
    ["named", "Summit Roofing"],
    ["month", ""],
    ["year", ""],
    ["packet", ""],
    ["report", ""],
    ["close", ""],
    ["questionnaire", "Larkmoor Home Loans · Home 0001"],
    ["email", "Invoice DEMO-0001"],
    ["home", "Home 0001"],
    ["entry", "Accrue the insurance"],
    ["transfer", ""],
    ["command", "Pay a bill"],
  ]);
});

// --- Inspections by hand (docs/specs/m4-7-1-inspections.md) ----------------

// A thing of each of the four kinds inspections by hand add, as the rule of
// its commands gives one, and the words it reads by, written out.
const OF_AN_INSPECTION: [Thing, string][] = [
  [
    thing("inspection_rule", {
      rule_kind: "trash_containers",
      name: "Rules and Regulations of Taylor Homeowners Association",
    }),
    "Trash containers · Rules and Regulations of Taylor Homeowners Association",
  ],
  [thing("inspection_round", { day: "2025-02-12" }), "Feb 12, 2025"],
  [
    thing("inspection_photograph", { home: "0042", day: "2025-02-12" }),
    "Home 0042 · Feb 12, 2025",
  ],
  [
    thing("violation", { rule_kind: "lawn", home: "0042", day: "2025-02-14" }),
    "Lawn · Home 0042 · Feb 14, 2025",
  ],
];

// protects=the four kinds of thing inspections by hand add read on Work and in the Audit log by their values, as every thing does: the kind of rule by the name the one table gives it, before what the thing is called, then the document's title, the home and the day; a thing with no kind of rule, and every thing written before the value came, reads as it read; and a file's column What holds a thing's names and not its kind, which has a column of its own;
// fails_when=a kind of rule is printed as stored, as `trash_containers`, is left out, stands after the home or the day, or is joined otherwise than " · "; a round reads otherwise than by its day or a photograph than by its home and its day; a closing, which has no day, gains one; a thing of the fifteen earlier kinds reads otherwise with the kind null or absent; `thingNames` holds the kind; or the kind is drawn in an element that does not break, as a number is;
// no_claim=the things are written by the test, as the spec's table "Things" gives each command its values; that the server sends them so is `server/work/tests/test_things.py`'s.
test("a thing of an inspection reads by its kind of rule, its name, its home and its day", async () => {
  // Taken here, so that no line this file held before is changed.
  const { thingNames } = await import("./things");

  expect(new Set(OF_AN_INSPECTION.map(([one]) => one.kind)).size).toBe(4);
  for (const [one, words] of OF_AN_INSPECTION) {
    expect(thingText(one), one.kind).toBe(words);
    const { container, unmount } = render(<ThingWords thing={one} />);
    expect(container.textContent, one.kind).toBe(words);
    // Neither a kind, a home nor a day is a number or an amount.
    expect(container.children, one.kind).toHaveLength(0);
    unmount();
  }
  // Each of the six kinds, by the table's name for it.
  expect(
    (
      [
        "lawn",
        "trash_containers",
        "vehicles",
        "weeds",
        "mildew",
        "mailbox",
      ] as const
    ).map((kind) =>
      thingText(thing("violation", { rule_kind: kind, home: "0042" })),
    ),
  ).toEqual([
    "Lawn · Home 0042",
    "Trash containers · Home 0042",
    "Vehicles · Home 0042",
    "Weeds · Home 0042",
    "Mildew · Home 0042",
    "Mailbox · Home 0042",
  ]);
  // A proposal of a finding, as the second piece's agent will make one:
  // the phrase first, then the kind.
  expect(
    thingText(
      thing("violation", {
        command_name: "record_inspection_finding",
        rule_kind: "vehicles",
        home: "0042",
        day: "2025-03-12",
      }),
    ),
  ).toBe("Record a finding · Vehicles · Home 0042 · Mar 12, 2025");
  // Its place among the values, with every one of them there: after the
  // command and before the name.
  expect(
    thingText(
      thing("violation", {
        command_name: "close_violation",
        rule_kind: "lawn",
        name: "A name",
        name_set: "A name set",
        home: "0042",
        invoice_number: "DEMO-0001",
        amount_cents: 100,
        day: "2025-03-12",
        period: "2025-03",
        version: 1,
      }),
    ),
  ).toBe(
    "Close a violation · Lawn · A name · A name set · Home 0042 · DEMO-0001 · 1.00 · Mar 12, 2025 · March 2025 · version 1",
  );

  // A thing with no kind reads as it read: each of the fifteen, with the
  // value absent and with it null.
  for (const [one, words] of OF_EVERY_KIND) {
    expect(Object.hasOwn(one, "rule_kind"), one.kind).toBe(false);
    expect(thingText(one), one.kind).toBe(words);
    expect(thingText({ ...one, rule_kind: null }), one.kind).toBe(words);
  }

  // The names of a thing, for a file: what it is called and its home, and
  // not the kind of rule, which the file holds in a column of its own.
  expect(OF_AN_INSPECTION.map(([one]) => [one.kind, thingNames(one)])).toEqual([
    [
      "inspection_rule",
      "Rules and Regulations of Taylor Homeowners Association",
    ],
    ["inspection_round", ""],
    ["inspection_photograph", "Home 0042"],
    ["violation", "Home 0042"],
  ]);
});

// protects=an entry of the Audit log and a proposal on Work that name a thing of an inspection lead to the thing itself: a violation to its own address, a round to the round, a photograph to the round with that photograph open beside its list, and a rule line to the rule lines; and a thing with no target, as a photograph that was withdrawn, is given no address at all;
// fails_when=the address of a violation, a round, a photograph in its round or the rule lines is written otherwise than the spec's table of addresses writes it, a photograph's address loses its round or its photograph, a violation's is given where the target names a round as well, an address holds `null` or `undefined`, or the address is not the one the page's own file writes;
// no_claim=the targets are written by the test; that a target holds only ids of rows the reading found, and none once a photograph is withdrawn, is the server's test, and that each address opens its view is `pages/Inspections.test.tsx`'s. A thing whose target is null is drawn as text by the two pages, which their own tests hold.
test("thingAddress gives a thing of an inspection the address of the thing itself", async () => {
  // Taken here, so that no line this file held before is changed.
  const { roundAddress, rulesAddress, violationAddress } = await import(
    "./pages/inspections/reading"
  );
  const ROUND_ID = "01960000-0000-7000-8000-0000000000f1";
  const PHOTOGRAPH_ID = "01960000-0000-7000-8000-0000000000f5";
  const VIOLATION_ID = "01960000-0000-7000-8000-0000000000f3";
  const at = (fields: Partial<ThingTarget>) =>
    thingAddress(
      shownAt("inspections", { association_id: ASSOCIATION_ID, ...fields }),
    );

  // A violation.
  expect(at({ violation_id: VIOLATION_ID })).toBe(
    `${UNDER}/inspections/violations/${VIOLATION_ID}`,
  );
  // A round, and a photograph open in its round.
  expect(at({ round_id: ROUND_ID })).toBe(
    `${UNDER}/inspections/rounds/${ROUND_ID}`,
  );
  expect(at({ round_id: ROUND_ID, photograph_id: PHOTOGRAPH_ID })).toBe(
    `${UNDER}/inspections/rounds/${ROUND_ID}?photograph=${PHOTOGRAPH_ID}`,
  );
  // None of the three: the rule lines.
  expect(at({})).toBe(`${UNDER}/inspections/rules`);
  for (const fields of [
    { violation_id: VIOLATION_ID },
    { round_id: ROUND_ID },
    { round_id: ROUND_ID, photograph_id: PHOTOGRAPH_ID },
    {},
  ]) {
    expect(at(fields)).not.toMatch(/null|undefined/);
  }
  // They are the addresses the page's own file writes.
  expect(at({ violation_id: VIOLATION_ID })).toBe(
    violationAddress(ASSOCIATION_ID, VIOLATION_ID),
  );
  expect(at({ round_id: ROUND_ID, photograph_id: PHOTOGRAPH_ID })).toBe(
    roundAddress(ASSOCIATION_ID, ROUND_ID, { photograph: PHOTOGRAPH_ID }),
  );
  expect(at({})).toBe(rulesAddress(ASSOCIATION_ID));
});

// --- What vendors sent (docs/specs/m3-6-a-vendor-sends-an-invoice.md) ------

// protects=M3-6, "What the audit log names": an invoice a vendor sent is named by its vendor, its number and its amount, in the one order, and leads to its own address under the inbox's second tab, the same from the log and from Work; where a target holds no id it leads to the tab;
// fails_when=the thing is worded otherwise, its address is another's, holds `null`, or differs between Work and the log;
// no_claim=the thing is written by the test; that the server sends such things is held by the server's tests.
test("an invoice a vendor sent reads by its vendor, number and amount and leads to its own address", () => {
  const SUBMISSION_ID = "01960000-0000-7000-8000-0000000000f6";
  expect(
    thingText(
      thing("vendor_submission", {
        name: "Summit Roofing",
        invoice_number: "SR-77",
        amount_cents: 125_000,
      }),
    ),
  ).toBe("Summit Roofing · SR-77 · 1,250.00");
  const target = shownAt("vendor_submission", { submission_id: SUBMISSION_ID });
  expect(thingAddress(target)).toBe(`/invoices/from-vendors/${SUBMISSION_ID}`);
  expect(thingAddress(shownAt("vendor_submission"))).toBe(
    "/invoices/from-vendors",
  );
});

// --- Requests to change a home (docs/specs/m2-3-architectural-requests.md) --

// protects=M2-3, "Work, the count and the log": a request to change the outside of a home is named by its home and the day it was sent, and leads to its own address beside the list, the same from the log and from Work; where a target holds no id it leads to the list;
// fails_when=the thing is worded otherwise, its address is another's, holds `null`, or differs between Work and the log;
// no_claim=the thing is written by the test; that the server sends such things, and no text of a request, is held by the server's tests.
test("a request to change a home reads by its home and its day and leads to its own address", () => {
  const REQUEST_ID = "01960000-0000-7000-8000-0000000000f7";
  expect(
    thingText(
      thing("architectural_request", { home: "0101", day: "2026-12-05" }),
    ),
  ).toBe("Home 0101 · Dec 5, 2026");
  const target = shownAt("architectural_request", {
    architectural_request_id: REQUEST_ID,
  });
  const address = `/architectural-requests/${REQUEST_ID}`;
  expect(thingAddress(target)).toBe(address);
  expect(
    addressOf({ ...target, page: "architectural_request", status: null }),
  ).toBe(address);
  expect(thingAddress(shownAt("architectural_request"))).toBe(
    "/architectural-requests",
  );
});

// --- The rule sheet (docs/specs/m5-1-association-onboarding.md) -------------

// protects=M5-1, check 21: a group of an association's rules is named by the group's words, never by its key as stored, and leads to the association's rule sheet, the same from the log and from Work; a call that names no group has no name;
// fails_when=a key is shown, the address is another's or differs between Work and the log, or a group this page does not know is dropped;
// no_claim=the thing is written by the test; that the server sends no value and no sentence is held by the server's tests.
test("a group of rules reads by its words and leads to the rule sheet", () => {
  for (const [group, words] of [
    ["money", "Money owed"],
    ["meetings", "Meetings and the board"],
    ["pets_and_leasing", "Pets and leasing"],
    ["fines_and_approvals", "Fines and approvals"],
    ["upkeep", "Who looks after what"],
    ["another", "another"],
  ]) {
    expect(thingText(thing("rule_sheet", { name: group }))).toBe(words);
  }
  expect(thingText(thing("rule_sheet"))).toBe("");
  // The name of any other thing is shown as it is stored.
  expect(thingText(thing("named", { name: "money" }))).toBe("money");
  const ASSOCIATION = "01960000-0000-7000-8000-0000000000f8";
  const target = shownAt("rule_sheet", { association_id: ASSOCIATION });
  const address = `/associations/${ASSOCIATION}/rule-sheet`;
  expect(thingAddress(target)).toBe(address);
  expect(addressOf({ ...target, page: "rule_sheet", status: null })).toBe(
    address,
  );
});

// --- Reserve plans (docs/specs/f1-reserve-fund-planner.md) ------------------

// protects=F1, "Work and the Audit log": a reserve plan is named by its name, its month and its version, as text whatever the name holds, and leads to its own address under its association;
// fails_when=the thing is worded otherwise, a name that holds markup is set as markup, or its address is another's or holds `null`;
// no_claim=the thing is written by the test; that the server sends such things is held by the server's tests.
test("a reserve plan reads by its name, its month and its version and leads to its own address", () => {
  const PLAN_ID = "01960000-0000-7000-8000-0000000000f8";
  const plan = thing("reserve_plan", {
    name: "<b>The roof</b> in 2029",
    period: "2025-12",
    version: 1,
  });
  expect(thingText(plan)).toBe(
    "<b>The roof</b> in 2029 · December 2025 · version 1",
  );
  const drawn = render(<ThingWords thing={plan} />);
  expect(drawn.container.textContent).toBe(thingText(plan));
  expect(drawn.container.querySelector("b")).toBeNull();
  expect(
    thingAddress(
      shownAt("reserve-plan", {
        association_id: ASSOCIATION_ID,
        reserve_plan_id: PLAN_ID,
      }),
    ),
  ).toBe(`${UNDER}/reserve-plan/${PLAN_ID}`);
});
