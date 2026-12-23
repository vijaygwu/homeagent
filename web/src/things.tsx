// What a call of a command names, in words: the one place for every page
// (docs/specs/u5-rows-that-name-the-thing.md). The server sends a thing as
// a kind, a few values and a target, and no sentence; a proposal on Work
// and an entry of the Audit log are worded here, so the two read alike.
//
// The words are the values that are there, in one order, joined by " · ".
// A stored text is shown as stored, character for character, as text.
import { Fragment } from "react";
import type { components } from "./api/schema";
import { commandPhrase } from "./commands";

import { dayInWords, monthInWords } from "./dates";
import { formatCents } from "./money";
import { architecturalRequestAddress } from "./pages/architectural-requests/reading";
import {
  roundAddress,
  rulesAddress,
  violationAddress,
} from "./pages/inspections/reading";
import { ownerEmailAddress } from "./pages/owner-emails/reading";
import { ownerQuestionAddress } from "./pages/owner-questions/reading";
import { reservePlanAddress } from "./pages/reserve-plan/reading";
import { ruleSheetAddress } from "./pages/rule-sheet/reading";
import { groupWords } from "./pages/rule-sheet/words";
import { submissionAddress } from "./pages/vendor-submissions/reading";
import { RULE_KIND } from "./states";

export type Thing = components["schemas"]["ThingOut"];
export type ThingTarget = components["schemas"]["ThingTargetOut"];

/** What stands between two values of a thing. */
export const BETWEEN = " · ";

/**
 * An amount of a row that names a thing, and the total of a line of bills:
 * as `formatCents` writes it, but for nothing, which that function writes
 * as an empty text for an empty cell. A bill of no cents is still a bill,
 * and its row says "0.00".
 */
export function amountInWords(cents: number): string {
  return cents === 0 ? "0.00" : formatCents(cents);
}

/** One value of a thing in words: which value it is, and whether it is a
 * number or an amount, which is never broken over two lines. */
type Part = { value: string; text: string; whole: boolean };

function partsOf(thing: Thing): Part[] {
  const parts: Part[] = [];
  const add = (value: string, text: string, whole = false) =>
    parts.push({ value, text, whole });
  if (thing.command_name !== null) {
    // A command is named by its phrase, as a thing proposed, and never by
    // its name as stored.
    add("command_name", commandPhrase(thing.command_name, "proposed"));
  }
  // The kind of rule a rule line, a finding, a notice or a closing is of
  // (docs/specs/m4-7-1-inspections.md), by the name the one table gives
  // the kind: it says what the thing is, so it stands before what the
  // thing is called. Every other thing has none, and a thing written
  // before the value came holds no such name.
  if (thing.rule_kind !== null && thing.rule_kind !== undefined) {
    add("rule_kind", RULE_KIND[thing.rule_kind].name);
  }
  if (thing.name !== null) {
    // A group of an association's rules is sent by its key, and the rule
    // sheet's own words name it (docs/specs/m5-1-association-onboarding.md).
    add(
      "name",
      thing.kind === "rule_sheet" ? groupWords(thing.name) : thing.name,
    );
  } else if (thing.kind === "email" || thing.kind === "owner_email") {
    // The words the pages have for an email with no subject, an invoice
    // email and an owner's alike (docs/specs/m4-2-1-owner-emails.md). An
    // owner's email holds the day it was received as well, which stands
    // after its subject as every thing's day does.
    add("name", "(no subject)");
  }
  // The name a call gave a staff member, after the address that names the
  // person (docs/specs/n1-names-and-records.md). Every other thing has
  // none, and a thing written before the value came holds no such name.
  if (thing.name_set !== null && thing.name_set !== undefined) {
    add("name_set", thing.name_set);
  }
  if (thing.home !== null) {
    add("home", `Home ${thing.home}`);
  }
  if (thing.invoice_number !== null) {
    add("invoice_number", thing.invoice_number, true);
  }
  if (thing.amount_cents !== null) {
    add("amount_cents", amountInWords(thing.amount_cents), true);
  }
  if (thing.day !== null) {
    add("day", dayInWords(thing.day));
  }
  if (thing.period !== null) {
    const month = monthInWords(thing.period);
    add("period", thing.kind === "year" ? `Fiscal year from ${month}` : month);
  }
  if (thing.version !== null) {
    add("version", `version ${thing.version}`);
  }
  return parts;
}

/** The words of a thing: its values in their order, joined by " · ". */
export function thingText(thing: Thing): string {
  return partsOf(thing)
    .map((part) => part.text)
    .join(BETWEEN);
}

// The values of a thing that are names: what it is called, and not a
// number, an amount, a day, a month or a version.
const NAMES: readonly string[] = ["command_name", "name", "name_set", "home"];

/**
 * The words of a thing's names alone, for a file
 * (docs/specs/n1-names-and-records.md): the parts of what `thingText`
 * gives that are its command's phrase, its name, the name a call set and
 * its home, joined as that function joins them, and an empty text for a
 * thing that has none of the four. A file holds the other values each in a
 * column of its own, as data.
 */
export function thingNames(thing: Thing): string {
  return partsOf(thing)
    .filter((part) => NAMES.includes(part.value))
    .map((part) => part.text)
    .join(BETWEEN);
}

/** The words of a thing, drawn: the same text, with a number and an amount
 * each in an element that does not break. */
export function ThingWords({ thing }: { thing: Thing }) {
  const parts = partsOf(thing);
  return (
    <>
      {parts.map((part, place) => (
        // A thing holds each of its values once, so the value's name is
        // its key.
        <Fragment key={part.value}>
          {place > 0 && BETWEEN}
          {part.whole ? <span className="nowrap">{part.text}</span> : part.text}
        </Fragment>
      ))}
    </>
  );
}

/**
 * The address at which a thing is shown by itself, or as the one subject
 * of its page, which holds what that page reads and nothing more. For the
 * pages a work item's target has too, an owner's email's among them, it
 * is the address `addressOf` of `pages/Work.tsx` gives the same values; a
 * test holds the two together.
 */
export function thingAddress(target: ThingTarget): string {
  const association = `/associations/${target.association_id}`;
  switch (target.page) {
    case "bank":
      return target.period === null
        ? `${association}/bank?account=${target.bank_account_id}`
        : `${association}/bank?account=${target.bank_account_id}&period=${target.period}`;
    case "trial-balance":
      return `${association}/trial-balance?period=${target.period}`;
    case "board-packet":
      return `${association}/board-packets/${target.packet_id}`;
    case "board-reports":
      return `${association}/board-packets/reports?period=${target.period}`;
    case "close":
      return `${association}/close`;
    case "questionnaire":
      return `/questionnaires/${target.questionnaire_id}`;
    case "invoices":
      return `/invoices/${target.email_id}`;
    case "vendor":
      return `/vendors/${target.vendor_id}`;
    case "document":
      return `${association}/documents/${target.document_id}`;
    case "inspections": {
      // A violation; a round, with a photograph open in it where the
      // target names one; and with none of the three ids the rule lines
      // (docs/specs/m4-7-1-inspections.md). The addresses are written in
      // the page's own file.
      const associationId = String(target.association_id);
      if (target.violation_id !== null) {
        return violationAddress(associationId, target.violation_id);
      }
      if (target.round_id !== null) {
        return roundAddress(associationId, target.round_id, {
          photograph: target.photograph_id,
        });
      }
      return rulesAddress(associationId);
    }
    case "owner_email":
      // An owner's email's own address, which the page's own file writes
      // (docs/specs/m4-2-1-owner-emails.md).
      return ownerEmailAddress(target.email_id);
    case "owner_question":
      // An owner's question's own address, which the page's own file writes
      // (docs/specs/m4-3-homeowner-assistant.md).
      return ownerQuestionAddress(target.question_id);
    case "vendor_submission":
      // The own address of an invoice a vendor sent, which the page's own
      // file writes (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
      return submissionAddress(target.submission_id);
    case "architectural_request":
      // An architectural request's own address, which the page's own file
      // writes (docs/specs/m2-3-architectural-requests.md).
      return architecturalRequestAddress(target.architectural_request_id);
    case "rule_sheet":
      // The association's rule sheet, whose address the page's own file
      // writes (docs/specs/m5-1-association-onboarding.md).
      return ruleSheetAddress(String(target.association_id));
    case "reserve-plan":
      // A saved reserve plan's own address, which the page's own file
      // writes (docs/specs/f1-reserve-fund-planner.md).
      return reservePlanAddress(
        String(target.association_id),
        target.reserve_plan_id,
      );
  }
}
