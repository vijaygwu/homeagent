// What a packet holds, by its content
// (docs/specs/b1-the-boards-monthly-list.md, B1-15): the one rule the list
// of what boards commonly review reads a packet by.
import { expect, test } from "vitest";
import type { components } from "../api/schema";
import sampleText from "./board-packet-v1.sample.json?raw";
import { type Held, packetHolds, THINGS } from "./packetHolds";

type Packet = components["schemas"]["BoardPacketOut"];

/** The sample packet, read afresh, so that a test may alter its own. */
function sample(): Packet {
  return JSON.parse(sampleText);
}

/** The eight answers for a packet, in the order of the list; null where
 * the rule answers nothing. */
function answers(packet: Packet): Held[] | null {
  const holds = packetHolds(packet.content_version, packet.content);
  return holds === null ? null : THINGS.map((thing) => holds[thing]);
}

// protects=B1-15 and packet rule 2: what the list says a packet holds is read from the packet's own content, by one rule for the content version: the reconciliation of each fund's account where the packet holds that fund's bank account, the budget where the income statement has one, the two statements it always holds, the check register in part, and never the bank's statements or the general ledger; and of a version the rule does not know it says nothing;
// fails_when=for the sample packet the eight answers are not in, in, in, not, in, in part, not, in, in that order; the reserve reconciliation reads "in" for a packet that holds the operating account alone, or the operating one for a packet that holds the reserve account alone; actual against budget reads "in" where `budget` is null, or the income and expense statement then reads "not"; the check register reads "in" or "not" with no payment or with three; the general ledger or the bank's statements read "in"; a packet of `content_version` 2 is read by the rule of version 1; or the rule changes the content it reads;
// no_claim=the content of `board-packet-v1.sample.json` and copies of it altered here; that the page shows these answers is held by BoardPackets.test.tsx.
test("what a packet holds is read from its content, and nothing is said of a version with no rule", () => {
  // The eight things, in the order the page shows them.
  expect(THINGS).toEqual([
    "operating-reconciliation",
    "reserve-reconciliation",
    "budget",
    "bank-statements",
    "income-statement",
    "check-register",
    "general-ledger",
    "owners-behind",
  ]);
  const whole = sample();
  expect(whole.content_version).toBe(1);
  expect(whole.content.bank_accounts.map((item) => item.fund.code)).toEqual([
    "operating",
    "reserve",
  ]);
  expect(whole.content.income_statement.budget).not.toBeNull();
  expect(whole.content.payments).toHaveLength(3);
  expect(answers(whole)).toEqual([
    "in",
    "in",
    "in",
    "not",
    "in",
    "part",
    "not",
    "in",
  ]);
  // The rule reads the content and changes none.
  expect(whole).toEqual(sample());

  // The operating account alone: the reserve reconciliation is not in the
  // packet. And the reserve account alone: the operating one is not.
  const operating = sample();
  operating.content.bank_accounts = operating.content.bank_accounts.filter(
    (item) => item.fund.code === "operating",
  );
  expect(operating.content.bank_accounts).toHaveLength(1);
  expect(answers(operating)).toEqual([
    "in",
    "not",
    "in",
    "not",
    "in",
    "part",
    "not",
    "in",
  ]);
  const reserve = sample();
  reserve.content.bank_accounts = reserve.content.bank_accounts.filter(
    (item) => item.fund.code === "reserve",
  );
  expect(answers(reserve)?.slice(0, 2)).toEqual(["not", "in"]);
  const neither = sample();
  neither.content.bank_accounts = [];
  expect(answers(neither)?.slice(0, 2)).toEqual(["not", "not"]);

  // No budget was adopted: actual against budget is not in the packet,
  // and the income and expense statement still is.
  const unplanned = sample();
  unplanned.content.income_statement.budget = null;
  expect(answers(unplanned)).toEqual([
    "in",
    "in",
    "not",
    "not",
    "in",
    "part",
    "not",
    "in",
  ]);

  // No payment in the month: the check register still reads in part.
  const unpaid = sample();
  unpaid.content.payments = [];
  expect(answers(unpaid)?.[5]).toBe("part");
  expect(answers(unpaid)).toEqual(answers(whole));

  // A content version the rule does not know: nothing is said.
  for (const version of [2, 0, 3, 1.5]) {
    expect(
      answers({ ...sample(), content_version: version }),
      `${version}`,
    ).toBeNull();
    expect(packetHolds(version, sample().content), `${version}`).toBeNull();
  }
});
