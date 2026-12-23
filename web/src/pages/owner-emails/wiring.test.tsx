// What the staff screens gained around the Owner emails page
// (docs/specs/m4-2-1-owner-emails.md, "Work", "What the audit log names"
// and "The page"): the kind of work with its words and its address on
// Work, the thing an audit entry and a proposal name, and the three
// commands' phrases.
import { screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import type { components } from "../../api/schema";
import { COMMAND_PHRASES, commandPhrase, entryPhrase } from "../../commands";
import { json, renderAt, stubFetch } from "../../test/helpers";
import { type Thing, thingAddress, thingNames, thingText } from "../../things";
import { KIND_WORDS, KINDS, kindCount, kindOf } from "../../work";
import { addressOf, Work } from "../Work";

type Schemas = components["schemas"];
type Item = Schemas["WorkItemOut"];
type Target = Schemas["TargetOut"];
type Queue = Schemas["QueueOut"];

const EMAIL_ID = "01960000-0000-7000-8000-0000000000e1";
const OTHER_EMAIL_ID = "01960000-0000-7000-8000-0000000000e2";

function target(fields: Partial<Target> = {}): Target {
  return {
    page: "owner_email",
    association_id: null,
    period: null,
    bank_account_id: null,
    status: null,
    questionnaire_id: null,
    email_id: null,
    round_id: null,
    photograph_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    ...fields,
  };
}

function item(fields: Partial<Item> & Pick<Item, "target">): Item {
  return {
    association: null,
    date: "2025-03-05",
    title: null,
    agent: null,
    reason: null,
    period: null,
    reconciliation: null,
    count: 1,
    thing: null,
    total_cents: null,
    due: null,
    ...fields,
  };
}

function thing(fields: Partial<Thing> = {}): Thing {
  return {
    kind: "owner_email",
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

// protects=M4-2-1, "The page": the three commands of owners' emails read to a person as the spec's phrases, each in its two forms: "Add an owner's email" and "Added an owner's email", "Finalize a reply to an owner" and "Finalized a reply to an owner", "Mark an owner's email as set aside" and "Marked an owner's email as set aside";
// fails_when=a phrase differs from the spec's by a letter, the two forms are swapped, a command has no phrase and falls to its name with spaces, or an entry that was carried out reads in the form of a thing asked for;
// no_claim=the phrases alone; that the table holds every command of the product and no other is `web/src/commands.test.ts`'s.
test("the three commands read as the spec's phrases, each in its two forms", () => {
  expect(COMMAND_PHRASES.receive_owner_email).toEqual({
    proposed: "Add an owner's email",
    done: "Added an owner's email",
  });
  expect(COMMAND_PHRASES.finalize_owner_reply).toEqual({
    proposed: "Finalize a reply to an owner",
    done: "Finalized a reply to an owner",
  });
  expect(COMMAND_PHRASES.set_owner_email_aside).toEqual({
    proposed: "Mark an owner's email as set aside",
    done: "Marked an owner's email as set aside",
  });
  expect(commandPhrase("finalize_owner_reply", "proposed")).toBe(
    "Finalize a reply to an owner",
  );
  expect(entryPhrase("receive_owner_email", "executed")).toBe(
    "Added an owner's email",
  );
  expect(entryPhrase("set_owner_email_aside", "rejected_invalid")).toBe(
    "Mark an owner's email as set aside",
  );
});

// protects=M4-2-1, "Work", and work rule 3: the tenth kind of work, an owner's email that is not finished, stands after the nine with the spec's words: the heading "Owner emails to answer", "1 owner email to answer" and "N owner emails to answer"; and its item's page has an address in `addressOf`, the email's own, which is the address a thing of that page has;
// fails_when=the kind is missing from the words, stands before another kind, its heading or a count's words differ from the spec's, a count of one reads with the plural, the page `owner_email` has no address, another email's, the inbox's or one that holds an association, or a thing's address differs from a work item's for the same email;
// no_claim=the words and the two functions alone; that Work draws them is the next test's, and that the server sends an item for each email that is not finished is the server's test.
test("the tenth kind of work has the spec's words, and its page the email's own address", () => {
  expect(KINDS).toHaveLength(14);
  expect(KINDS[9]).toBe("owner_email");
  expect(kindOf("owner_email")).toBe("owner_email");
  expect(KIND_WORDS.owner_email).toEqual({
    heading: "Owner emails to answer",
    one: "owner email to answer",
    several: "owner emails to answer",
  });
  expect(kindCount("owner_email", 1)).toBe("1 owner email to answer");
  expect(kindCount("owner_email", 12)).toBe("12 owner emails to answer");
  expect(kindCount("owner_email", 0)).toBe("0 owner emails to answer");

  // The address: the email's own, and nothing else of the target.
  expect(addressOf(target({ email_id: EMAIL_ID }))).toBe(
    `/owner-emails/${EMAIL_ID}`,
  );
  expect(
    addressOf(
      target({
        email_id: OTHER_EMAIL_ID,
        association_id: "01960000-0000-7000-8000-0000000000a1",
        period: "2025-03",
        status: "open",
      }),
    ),
  ).toBe(`/owner-emails/${OTHER_EMAIL_ID}`);
  // A thing of that page is shown at the same address.
  const shownAt: Schemas["ThingTargetOut"] = {
    page: "owner_email",
    association_id: null,
    bank_account_id: null,
    document_id: null,
    email_id: EMAIL_ID,
    packet_id: null,
    period: null,
    photograph_id: null,
    questionnaire_id: null,
    round_id: null,
    vendor_id: null,
    violation_id: null,
    question_id: null,
    submission_id: null,
    architectural_request_id: null,
    reserve_plan_id: null,
  };
  expect(thingAddress(shownAt)).toBe(`/owner-emails/${EMAIL_ID}`);
  expect(thingAddress(shownAt)).toBe(addressOf(target({ email_id: EMAIL_ID })));
});

// protects=M4-2-1, "What the audit log names": a thing of the kind `owner_email` is worded as an invoice email's is: by its subject, as it was stored, and by "(no subject)" where it has none; its received day follows, in words, as every thing's day does; and its names for a file are its subject alone;
// fails_when=the kind is worded by its stored name or by nothing, an email with no subject reads empty or as a bare day, the day is left out, shown as stored or put before the subject, or the names for a file hold the day;
// no_claim=the words alone, for things written out here. That the server names an owner's email by its subject and its day, and by no character of its text, is the server's test.
test("a thing of an owner's email is its subject and its received day, and (no subject) where it has none", () => {
  expect(thingText(thing({ name: "A second dog", day: "2025-03-05" }))).toBe(
    "A second dog · Mar 5, 2025",
  );
  // No subject: the words the pages have for it, and then the day.
  expect(thingText(thing({ day: "2025-03-05" }))).toBe(
    "(no subject) · Mar 5, 2025",
  );
  // An email the server could not read holds neither.
  expect(thingText(thing())).toBe("(no subject)");
  // A proposal of the command names it by its phrase, as a thing asked
  // for, before the subject.
  expect(
    thingText(
      thing({
        command_name: "finalize_owner_reply",
        name: "A second dog",
        day: "2025-03-05",
      }),
    ),
  ).toBe("Finalize a reply to an owner · A second dog · Mar 5, 2025");
  // A subject is shown as stored, character for character.
  expect(thingText(thing({ name: "<b>Late fees</b>" }))).toBe(
    "<b>Late fees</b>",
  );
  // For a file: the names alone, and the day in a column of its own.
  expect(thingNames(thing({ name: "A second dog", day: "2025-03-05" }))).toBe(
    "A second dog",
  );
  expect(thingNames(thing({ day: "2025-03-05" }))).toBe("(no subject)");
});

// protects=M4-2-1, "Work", and work rule 9: on Work an owner's email that is not finished is a row of the card "Owner emails to answer": the link's name is the email's subject, and "(no subject)" where its title is null, and it opens the email's own address; its cell of what is to be known is empty, its day is the day it was received, in words, and it has no association;
// fails_when=the card is headed otherwise or shows another count, the link is named by a page, by an id or by nothing, leads to the invoice inbox or to another email, the second cell says "Not coded yet" or anything else, the day is shown as stored, or the row names an association;
// no_claim=the queue is stubbed with two items of the kind and no other; the page is drawn outside the shell. That following the link opens the email is a browser file's.
test("on Work an owner's email is a link named by its subject that opens the email, with an empty second cell", async () => {
  const queue: Queue = {
    scope: "all",
    association: null,
    kinds: KINDS.map((kind) => ({
      kind,
      count: kind === "owner_email" ? 12 : 0,
      items:
        kind === "owner_email"
          ? [
              item({
                title: "A second dog",
                target: target({ email_id: EMAIL_ID }),
              }),
              item({
                date: "2025-03-04",
                title: null,
                target: target({ email_id: OTHER_EMAIL_ID }),
              }),
            ]
          : [],
    })),
  };
  stubFetch({ "GET /api/work/queue": () => json(200, queue) });
  renderAt("/work?scope=all", <Work />);
  const link = await screen.findByRole("link", { name: "A second dog" });
  const card = link.closest(".table-card") as HTMLElement;
  // The card's heading with its count, which is more than its rows.
  expect(card.querySelector("caption")?.textContent).toBe(
    "Owner emails to answer 12",
  );
  expect(
    Array.from(card.querySelectorAll("tbody tr")).map((row) =>
      Array.from(row.children).map((cell) => cell.textContent),
    ),
  ).toEqual([
    ["A second dog", "", "Mar 5, 2025", ""],
    ["(no subject)", "", "Mar 4, 2025", ""],
    ["and 10 more"],
  ]);
  expect(
    within(card)
      .getAllByRole("link")
      .map((one) => [one.textContent, one.getAttribute("href")]),
  ).toEqual([
    ["A second dog", `/owner-emails/${EMAIL_ID}`],
    ["(no subject)", `/owner-emails/${OTHER_EMAIL_ID}`],
  ]);
  // The link is the row's heading, as every thing that waits is.
  expect(link.parentElement?.tagName).toBe("TH");
  expect(link.className).toBe("row-link");
});
