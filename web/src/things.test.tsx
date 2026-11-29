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
    };
    expect(addressOf(onWork), target.page).toBe(address);
    expect(addressOf(onWork), target.page).toBe(thingAddress(target));
  }
});
