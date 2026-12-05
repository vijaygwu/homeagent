import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { actorCell, inPattern, labelOf } from "../e2e/zz-names-file";

// The owners' emails, answered by hand, in a real browser, against the
// real server (docs/specs/m4-2-1-owner-emails.md, "The browser file", and
// acceptance criterion 19).
//
// It runs alone, by `playwright.owner-emails.config.ts`, after every file
// under `e2e/`, after the close desk's own file and the Inspection agent's
// own, and after `scripts/check_owner_emails.sh` has loaded the world's
// owners' emails: seventeen emails, four of them replied to and one set
// aside by the made-up company, and twelve that wait. The files that run
// before it meet a company with no owner's email. One browser file runs
// after it, the invoice inbox's own, which opens no owner's email.
//
// As the manager the world assigns the association of the home the
// question on what is owed is about, in the order of the spec's six
// parts, one test each. Three of them change rows that can never be
// changed back: an email is finished once, and an email that was taken in
// is kept for good.
//
// - Part 2 finalizes a reply to the email that asks what is owed and
//   nothing else. That email is then replied.
// - Part 4 sets the complaint aside, as "Other", with a note.
// - Part 5 adds one email, from the address of an owner of exactly one
//   home, which is of `assoc-002`. That email then waits.
//
// So the file leaves eighteen emails: five replied, two set aside and
// eleven that wait, which is what the one browser file after it meets.
// Every other email of the world is as the load left it: parts 1, 3 and 6
// read, and send nothing. Like the other browser files that issue
// commands, this one passes once for each database `make check` builds,
// and its tests rest on each other in the order they are written.
//
// What a page must say is worked out from the world's own files, which the
// `e2e` service sees at /repo, and from the words the spec writes out,
// apart from the product: the emails, the replies and the setting aside
// from owner-emails.jsonl; people, homes, associations and staff from
// world.json; a cited section's title and heading from documents.jsonl;
// the section that states the late fee from the answer key,
// document-facts.jsonl; and a home's figures from events.jsonl, through
// the day replay-report.json says the association's events were replayed
// through. Two things are the stack's own and are read from what it
// answers: the day a home's figures are of, which is the database's, and
// the moment a person finalized a reply or set an email aside. No name of
// the world is written here.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const LOOK_DIR = "/repo/var/look";
const WIDE = { width: 1440, height: 960 };
const TELEPHONE = { width: 390, height: 844 };

// The three photographs this file writes, numbered after the Inspection
// agent's last, in the order they are taken: the list as it opens, an open
// email with the reply's form, and a replied email.
const THE_LIST = "106-owner-emails-list";
const THE_REPLY_FORM = "107-owner-email-reply-form";
const A_REPLIED_EMAIL = "108-owner-email-replied";
const NAMES = [THE_LIST, THE_REPLY_FORM, A_REPLIED_EMAIL];

// The photographs this run has taken, by name.
const taken: string[] = [];

// The page's words, as the spec writes them out ("The page"). The words
// the spec left to the builder stand here as a person reads them on the
// page: the name of the list's choice, of a part of a reply, of the search
// and of the figures.
const TITLE = "Owner emails";
const SENDS_NOTHING =
  "The product sends nothing. A reply here is a letter for you to send.";
const COPY_THE_LETTER =
  "The product sends nothing. Copy this letter and send it yourself.";
const MADE_UP_ONLY =
  "Use made-up text only. What you add is kept for good and is read by everyone who signs in here.";
const CHOOSE_THE_HOME =
  "Choose the home this is about before you add a figure.";
const NO_FIGURE = "A reply to this address can hold no figure of an account.";
const NOT_FINISHED = "Not finished";
const TO_ANSWER = "To answer";
const REPLIED = "Replied";
const SET_ASIDE = "Set aside";
const CHOICES = [NOT_FINISHED, REPLIED, SET_ASIDE, "All"];
const NO_HOME = "No home";
const ADD_AN_EMAIL = "Add an owner's email";
const WRITE_A_REPLY = "Write a reply";
const ADD_A_SECTION = "Add a section";
const ADD_A_FIGURE = "Add a figure of the account";
const REVIEW = "Review the letter";
const FINALIZE = "Finalize the reply";

// Why an email was set aside, by the reason as stored, in the order the
// form offers the five.
const REASON = {
  no_reply_needed: "No reply needed",
  not_for_us: "Not for us",
  answered_another_way: "Answered another way",
  duplicate: "A duplicate",
  other: "Other",
};

// The three commands of the piece: the name as stored, and the two
// phrases a person reads (`web/src/commands.ts`).
const RECEIVE = {
  name: "receive_owner_email",
  proposed: "Add an owner's email",
  done: "Added an owner's email",
};
const FINALIZE_REPLY = {
  name: "finalize_owner_reply",
  proposed: "Finalize a reply to an owner",
  done: "Finalized a reply to an owner",
};
const SET_EMAIL_ASIDE = {
  name: "set_owner_email_aside",
  proposed: "Mark an owner's email as set aside",
  done: "Marked an owner's email as set aside",
};

// The six figures of a home's sheet, in the sheet's order ("The home's
// sheet"), and what stands for a payment or a charge a home has none of.
const OWED = "Amount owed";
const PAID_AHEAD = "Amount paid ahead";
const LATEST_PAYMENT = "Latest payment received";
const LATEST_PAYMENT_DAY = "Day of the latest payment";
const LATEST_CHARGE = "Latest charge";
const LATEST_CHARGE_DAY = "Day the latest charge was due";
const NONE = "none";

// The fact whose section the reply of part 2 cites, and what is typed
// into the search to find it: the fact's name in words.
const FACT = "late_fee";
const SEARCH = FACT.replace("_", " ");

// The association an owner of one home of which sends the email part 5
// adds.
const SECOND_ASSOCIATION = "assoc-002";

// What this file types: made-up sentences, written for it. The second
// answer holds a line break, which a letter keeps.
const FIRST_ANSWER =
  "Here is where your account stands today, and what the governing documents say about a late fee.";
const CHANGED_ANSWER =
  "Here is where your account stands as of today.\nThe section named below is where the governing documents state the late fee.";
const NOTE = "Talked through with the owner by telephone. Nothing is sent.";
const ADDED_DAY = "2025-03-17";
const ADDED_SUBJECT = "Hours of the pool in spring";
const ADDED_MESSAGE =
  "Hello,\n\nFrom which day on is the pool open in the morning?\n\nThank you";

// A time of day as a page writes it for a reader in Los Angeles.
const A_TIME =
  "[A-Z][a-z]{2} [0-9]{1,2}, [0-9]{4}, [0-9]{1,2}:[0-9]{2} (?:AM|PM) P[SD]T";

// An id, as it stands in an address.
const ID = /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/g;

// What the page sends for the letter of a reply, which is a reading, and
// for each of the three commands, each answered 200.
const LETTER_READ = "POST /api/owner-emails/{id}/letter 200";
const sentFor = (command: { name: string }) =>
  `POST /api/commands/${command.name} 200`;

// Every photograph is taken in the zone of Los Angeles, as the look's are
// (look rule 10): a replied email shows the time it was finalized.
test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

// --- The world's files -------------------------------------------------------

type World = {
  associations: { key: string; name: string }[];
  units: { key: string; association: string; label: string }[];
  persons: { key: string; full_name: string; email: string }[];
  ownerships: { unit: string; persons: string[]; start_date: string }[];
  staff: { key: string; email: string; role: string }[];
  staff_assignments: { association: string; staff: string }[];
};

type Ask = { fact?: string; figure?: string; nothing?: boolean };

/** An email of owner-emails.jsonl, with the world's own reading of it. */
type EmailLine = {
  type: "email";
  key: string;
  received_date: string;
  from_address: string;
  subject: string;
  body: string;
  sender: string | null;
  homes: string[];
  asks: Ask[];
};

/** A section a reply cites: its document's key and its own number. */
type Cited = { document: string; section: string };

type ReplyLine = {
  type: "reply";
  email: string;
  association: string;
  staff: string;
  parts: { answer: string; sources: Cited[] }[];
};

type AsideLine = {
  type: "set_aside";
  email: string;
  reason: string;
  staff: string;
};

type DocumentLine = {
  key: string;
  title: string;
  sections: { number: string; heading: string }[];
};

type KeyLine = {
  association: string;
  facts: Record<string, { sources: Cited[] }>;
};

type MoneyEvent = {
  type: string;
  date: string;
  due_date?: string;
  unit?: string;
  amount_cents?: number;
};

/** The one item of a list: anything else is not the world this file was
 * written for. */
function only<Item>(items: Item[], what: string): Item {
  if (items.length !== 1) {
    throw new Error(`the world's files hold ${items.length} ${what}, not one`);
  }
  return items[0] as Item;
}

/** The lines of a file beside the world, one object a line. */
function linesOf<Line>(name: string): Line[] {
  return readFileSync(`${WORLD_DIR}/${name}`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as Line);
}

let heldWorld: World | undefined;

/** world.json, read once. */
function world(): World {
  heldWorld ??= JSON.parse(
    readFileSync(`${WORLD_DIR}/world.json`, "utf8"),
  ) as World;
  return heldWorld;
}

type Mail = { emails: EmailLine[]; replies: ReplyLine[]; asides: AsideLine[] };

let heldMail: Mail | undefined;

/** The lines of owner-emails.jsonl by their type, each in the file's
 * order. */
function mail(): Mail {
  if (heldMail === undefined) {
    const lines = linesOf<EmailLine | ReplyLine | AsideLine>(
      "owner-emails.jsonl",
    );
    heldMail = {
      emails: lines.filter((line): line is EmailLine => line.type === "email"),
      replies: lines.filter((line): line is ReplyLine => line.type === "reply"),
      asides: lines.filter(
        (line): line is AsideLine => line.type === "set_aside",
      ),
    };
  }
  return heldMail;
}

/** The email a reply's line or a setting aside's line names. */
function emailOf(key: string): EmailLine {
  return only(
    mail().emails.filter((line) => line.key === key),
    `emails ${key}`,
  );
}

/** The emails this file reads and the three it changes, each found by
 * what the world's file says of it and never by its key. */
type Chosen = {
  /** The emails no line of the file finishes, in the file's order. */
  waiting: EmailLine[];
  /** Those a line of the file replies to, and the one it sets aside. */
  replied: EmailLine[];
  setAside: EmailLine[];
  /** Asks what is owed and nothing else: part 2 replies to it. */
  owed: EmailLine;
  /** Asks whether a payment arrived: part 6 opens it and sends nothing. */
  payment: EmailLine;
  /** From an owner of two homes or more, and from the address that is on
   * no record: part 3 opens both and sends nothing. */
  severalHomes: EmailLine;
  noRecord: EmailLine;
  /** The complaint: part 4 sets it aside. */
  complaint: EmailLine;
};

function choose(): Chosen {
  const { emails, replies, asides } = mail();
  const repliedTo = new Set(replies.map((line) => line.email));
  const putAside = new Set(asides.map((line) => line.email));
  const waiting = emails.filter(
    (line) => !repliedTo.has(line.key) && !putAside.has(line.key),
  );
  const asksOnly = (figure: string) =>
    only(
      waiting.filter(
        (line) => line.asks.length === 1 && line.asks[0]?.figure === figure,
      ),
      `emails that ask for the figure ${figure} and nothing else`,
    );
  // The emails that ask nothing stand in the file in the order of the
  // spec's table: a broken light, a complaint, and thanks. The thanks is
  // the one the file sets aside, so the complaint is the second of the two
  // that wait.
  const askNothing = waiting.filter((line) =>
    line.asks.some((ask) => ask.nothing === true),
  );
  if (askNothing.length !== 2) {
    throw new Error(
      `${askNothing.length} emails that ask nothing wait in the world's file, not two`,
    );
  }
  return {
    waiting,
    replied: emails.filter((line) => repliedTo.has(line.key)),
    setAside: emails.filter((line) => putAside.has(line.key)),
    owed: asksOnly("owed"),
    payment: asksOnly("latest_payment"),
    severalHomes: only(
      waiting.filter((line) => line.homes.length > 1),
      "emails of an owner of several homes",
    ),
    noRecord: only(
      waiting.filter((line) => line.sender === null),
      "emails of an address on no record",
    ),
    complaint: askNothing[1] as EmailLine,
  };
}

/** Emails in the order a list shows them, newest first: the load took
 * them in in the file's order, so the last of the file stands first. */
function newestFirst(lines: EmailLine[]): EmailLine[] {
  const place = new Map(mail().emails.map((line, index) => [line.key, index]));
  return [...lines].sort(
    (one, other) => (place.get(other.key) ?? 0) - (place.get(one.key) ?? 0),
  );
}

/** A home, as a page names it. */
type Home = {
  key: string;
  label: string;
  association: string;
  associationName: string;
};

function homeOf(unitKey: string): Home {
  const held = world();
  const unit = only(
    held.units.filter((one) => one.key === unitKey),
    `units ${unitKey}`,
  );
  const association = only(
    held.associations.filter((one) => one.key === unit.association),
    `associations ${unit.association}`,
  );
  return {
    key: unit.key,
    label: unit.label,
    association: association.key,
    associationName: association.name,
  };
}

/** Whose record an address is on: how many people have it, the name where
 * one person has it, and the homes at least one of them owns, in the
 * order of the association's name and then of the label. */
type Sender = { people: number; name: string | null; homes: Home[] };

/**
 * The spec's rule of who sent an email ("Who sent it"), written out here
 * again, on purpose, over world.json: the people are the persons whose
 * address is the sender's, and the homes the distinct units at least one
 * of them owns. Every ownership of the world began with its books and
 * none has ended, so a home that is owned is owned today.
 */
function senderOf(personKey: string | null): Sender {
  if (personKey === null) {
    return { people: 0, name: null, homes: [] };
  }
  const held = world();
  const person = only(
    held.persons.filter((one) => one.key === personKey),
    `persons ${personKey}`,
  );
  const address = person.email.toLowerCase();
  const people = held.persons.filter(
    (one) => one.email.toLowerCase() === address,
  );
  const keys = new Set(people.map((one) => one.key));
  const units = new Set(
    held.ownerships
      .filter((one) => one.persons.some((owner) => keys.has(owner)))
      .map((one) => one.unit),
  );
  const before = (first: string, second: string) =>
    first < second ? -1 : first > second ? 1 : 0;
  return {
    people: people.length,
    name: people.length === 1 ? person.full_name : null,
    homes: [...units]
      .map(homeOf)
      .sort(
        (one, other) =>
          before(one.associationName, other.associationName) ||
          before(one.label, other.label),
      ),
  };
}

/** The sentence that says whose record an address is on, one of the
 * spec's seven ("The list", the column From). */
function recordWords(sender: Sender): string {
  if (sender.people === 0) {
    return "On no owner's record";
  }
  const one = sender.name !== null;
  const whose = one
    ? `On the record of ${sender.name}`
    : `On the records of ${sender.people} people`;
  const [home] = sender.homes;
  if (home === undefined) {
    return `${whose}, who ${one ? "owns" : "own"} no home today`;
  }
  if (sender.homes.length === 1) {
    return `${whose}, ${one ? "owner of" : "who own"} home ${home.label}, ${home.associationName}`;
  }
  return `${whose}, ${one ? "owner of" : "who own"} ${sender.homes.length} homes`;
}

/** The sentence for an email of the world's file, by its `sender` and its
 * `homes`: where the address is on one record, the homes the rule gives
 * are the ones the file's line names. */
function recordOf(line: EmailLine): string {
  const sender = senderOf(line.sender);
  if (sender.people <= 1) {
    expect(
      sender.homes.map((home) => home.key).sort(),
      `the homes of the sender of ${line.key}`,
    ).toEqual([...line.homes].sort());
  }
  return recordWords(sender);
}

/** The first person, by key, who owns exactly one home, a home of that
 * association: the sender of the email part 5 adds. */
function ownerOfOneHome(associationKey: string): {
  key: string;
  email: string;
} {
  const held = world();
  const owned = new Map<string, string[]>();
  for (const ownership of held.ownerships) {
    for (const person of ownership.persons) {
      owned.set(person, [...(owned.get(person) ?? []), ownership.unit]);
    }
  }
  const homes = new Set(
    held.units
      .filter((one) => one.association === associationKey)
      .map((one) => one.key),
  );
  const [first] = held.persons
    .filter((one) => {
      const units = owned.get(one.key) ?? [];
      return units.length === 1 && homes.has(units[0] ?? "");
    })
    .sort((one, other) => (one.key < other.key ? -1 : 1));
  if (first === undefined) {
    throw new Error(`nobody owns exactly one home, of ${associationKey}`);
  }
  return { key: first.key, email: first.email };
}

/** The address a staff member of the world signs in with. */
function emailOfStaff(staffKey: string): string {
  return only(
    world().staff.filter((one) => one.key === staffKey),
    `staff members ${staffKey}`,
  ).email;
}

/** The address of the manager the world assigns an association. */
function managerOf(associationKey: string): string {
  const held = world();
  const assigned = only(
    held.staff_assignments.filter((one) => one.association === associationKey),
    `staff assigned to ${associationKey}`,
  );
  const member = only(
    held.staff.filter((one) => one.key === assigned.staff),
    `staff members ${assigned.staff}`,
  );
  if (member.role !== "manager") {
    throw new Error(`${member.key} is a ${member.role}, not a manager`);
  }
  return member.email;
}

/** The home the question on what is owed is about: its sender's one. */
function homeOfTheQuestion(): Home {
  const line = choose().owed;
  return homeOf(only(line.homes, `homes of the sender of ${line.key}`));
}

/** Who this file signs in as: the manager the world assigns the
 * association of that home. */
function manager(): string {
  return managerOf(homeOfTheQuestion().association);
}

/** The id the load gave an association, from id-map.json. */
function associationId(key: string): string {
  const ids: { associations: Record<string, string> } = JSON.parse(
    readFileSync(`${WORLD_DIR}/id-map.json`, "utf8"),
  );
  const id = ids.associations[key];
  if (id === undefined) {
    throw new Error(`id-map.json holds no association ${key}`);
  }
  return id;
}

let heldDocuments: DocumentLine[] | undefined;

/** The title of a cited section's document and the section's own
 * heading, from documents.jsonl. */
function titlesOf(source: Cited): { title: string; heading: string } {
  heldDocuments ??= linesOf<DocumentLine>("documents.jsonl");
  const document = only(
    heldDocuments.filter((one) => one.key === source.document),
    `documents ${source.document}`,
  );
  const section = only(
    document.sections.filter((one) => one.number === source.section),
    `sections ${source.section} of ${source.document}`,
  );
  return { title: document.title, heading: section.heading };
}

/**
 * What a section a reply cites is called, in a list of sources and as the
 * name of its link under a letter: the document's title, "section" and
 * the number, and the section's heading.
 */
function sectionWords(source: Cited): string {
  const { title, heading } = titlesOf(source);
  return `${title}, section ${source.section}, ${heading}`;
}

/** The line of a letter for a section ("The letter"). */
function sectionLine(source: Cited): string {
  return `Source: ${sectionWords(source)}.`;
}

/** The letter of a reply of the world's file: for each part its answer
 * and a line for each of its sources, and a blank line between two
 * parts. A reply of the world cites sections alone. */
function letterOf(reply: ReplyLine): string {
  return reply.parts
    .map((part) => [part.answer, ...part.sources.map(sectionLine)].join("\n"))
    .join("\n\n");
}

/** The one source the answer key gives a fact in an association. */
function sourceOf(fact: string, associationKey: string): Cited {
  const line = only(
    linesOf<KeyLine>("document-facts.jsonl").filter(
      (one) => one.association === associationKey,
    ),
    `lines of the answer key for ${associationKey}`,
  );
  return only(
    line.facts[fact]?.sources ?? [],
    `sources of ${fact} in ${associationKey}`,
  );
}

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** A day as a letter and a figure write it: "2025-03-08" is "March 8,
 * 2025". The calendar is this file's own. */
function dayOfALetter(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${MONTHS[Number(month) - 1]} ${Number(date)}, ${year}`;
}

/** A day in words, as the pages write it: "2025-03-08" is "Mar 8, 2025". */
function dayInWords(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${(MONTHS[Number(month) - 1] ?? "").slice(0, 3)} ${Number(date)}, ${year}`;
}

/** Cents that are not below zero as a figure writes an amount:
 * "$1,234.56", by string arithmetic of the file's own. */
function dollars(cents: number): string {
  const digits = String(cents).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `$${whole}.${digits.slice(-2)}`;
}

/** The latest day an association's events were replayed through: the
 * books the stack holds end there. */
function replayedThrough(associationKey: string): string {
  const runs: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const latest = runs
    .filter((run) => run.association === associationKey)
    .map((run) => run.through)
    .sort()
    .at(-1);
  if (latest === undefined) {
    throw new Error(`${associationKey} has no run in replay-report.json`);
  }
  return latest;
}

/** A charge or a payment of a home: its day and its amount. */
type Item = { day: string; cents: number };

/** A home's sheet as the world's files give it. */
type Sheet = {
  /** The six figures as a list shows them, "{text}: {value}", in the
   * sheet's order. */
  lines: string[];
  /** The three the reply of part 2 cites, as a source reads. */
  owed: string;
  latestPayment: string;
  latestPaymentDay: string;
  /** The days of the newest payment, of every other payment and of the
   * newest charge, as written in the file. */
  paymentDay: string | undefined;
  otherPaymentDays: string[];
  chargeDay: string | undefined;
};

/**
 * The six figures of a home ("The home's sheet"), worked out from
 * events.jsonl apart from the product, as the portal's browser file works
 * out a balance: the home's assessments and payments dated on or before
 * the day its association was replayed through. What is owed is the
 * assessments less the payments over all of them, and the newest payment
 * and the newest charge are looked for from the owner's first day on. A
 * charge's day is the day it was due, a payment's the day it was
 * received. Days are written YYYY-MM-DD, so they compare as text.
 */
function sheetOf(unitKey: string): Sheet {
  const home = homeOf(unitKey);
  const through = replayedThrough(home.association);
  const since = only(
    world().ownerships.filter((one) => one.unit === unitKey),
    `ownerships of ${unitKey}`,
  ).start_date;
  const charges: Item[] = [];
  const payments: Item[] = [];
  const lines = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8").split("\n");
  for (const line of lines) {
    // An event of the home has its key in the line.
    if (!line.includes(`"${unitKey}"`)) {
      continue;
    }
    const event: MoneyEvent = JSON.parse(line);
    if (event.unit !== unitKey || event.date > through) {
      continue;
    }
    if (event.type === "assessment_due") {
      charges.push({
        day: event.due_date ?? event.date,
        cents: event.amount_cents ?? 0,
      });
    } else if (event.type === "payment_received") {
      payments.push({ day: event.date, cents: event.amount_cents ?? 0 });
    }
  }
  const sum = (items: Item[]) =>
    items.reduce((total, one) => total + one.cents, 0);
  const balance = sum(charges) - sum(payments);
  /** The newest item from the owner's first day on. Two of a kind on one
   * newest day could not be told apart from the file. */
  const newest = (items: Item[], what: string): Item | undefined => {
    const counted = items.filter((one) => one.day >= since);
    const day = counted
      .map((one) => one.day)
      .sort()
      .at(-1);
    return day === undefined
      ? undefined
      : only(
          counted.filter((one) => one.day === day),
          `${what} of ${unitKey} on ${day}`,
        );
  };
  const payment = newest(payments, "payments");
  const charge = newest(charges, "charges");
  const amountOf = (item: Item | undefined) =>
    item === undefined ? NONE : dollars(item.cents);
  const dayOf = (item: Item | undefined) =>
    item === undefined ? NONE : dayOfALetter(item.day);
  const owed = `${OWED}: ${dollars(Math.max(balance, 0))}`;
  const latestPayment = `${LATEST_PAYMENT}: ${amountOf(payment)}`;
  const latestPaymentDay = `${LATEST_PAYMENT_DAY}: ${dayOf(payment)}`;
  return {
    lines: [
      owed,
      `${PAID_AHEAD}: ${dollars(Math.max(-balance, 0))}`,
      latestPayment,
      latestPaymentDay,
      `${LATEST_CHARGE}: ${amountOf(charge)}`,
      `${LATEST_CHARGE_DAY}: ${dayOf(charge)}`,
    ],
    owed,
    latestPayment,
    latestPaymentDay,
    paymentDay: payment?.day,
    otherPaymentDays: payments
      .filter((one) => one !== payment)
      .map((one) => one.day),
    chargeDay: charge?.day,
  };
}

// --- The pages ---------------------------------------------------------------

/** Sign in as a staff member of the world; the page is then the
 * associations. */
async function signIn(page: Page, email: string): Promise<void> {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
}

/** Everything a page sends that is neither a GET nor the sign-in, in
 * order, each with the status it was answered with. An id in an address
 * is written `{id}`. */
function watchSent(page: Page): string[] {
  const answered: string[] = [];
  page.on("response", (response) => {
    const method = response.request().method();
    const path = new URL(response.url()).pathname;
    if (method !== "GET" && path !== "/api/auth/login") {
      answered.push(
        `${method} ${path.replace(ID, "{id}")} ${response.status()}`,
      );
    }
  });
  return answered;
}

/** A text as a pattern that finds it whole, with its line breaks. */
function exactly(text: string): RegExp {
  return new RegExp(`^${inPattern(text)}$`);
}

/** A count as a side link draws it: the number, and after it words for
 * assistive technology alone. */
function countOf(count: number): RegExp {
  return new RegExp(`^${count}(?![0-9])`);
}

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

/** The side navigation's link to the page, by its name alone: its count
 * is its description. */
function place(page: Page): Locator {
  return side(page).getByRole("link", { name: TITLE, exact: true });
}

function heading(page: Page, name: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name, exact: true, level });
}

/** The rows of the list. */
function rowsOf(page: Page): Locator {
  return page.getByRole("main").locator("table.owner-email-table tbody tr");
}

/** The pane beside the list: the open email. */
function paneOf(page: Page): Locator {
  return page.getByRole("main").locator(".owner-email-pane");
}

/** The choice of the list. A field is found by its role and its name: the
 * text of a label holds the choices of its list as well. */
function choiceOf(page: Page): Locator {
  return page
    .getByRole("main")
    .getByRole("combobox", { name: "Status", exact: true });
}

/** The value beside a name, in a list of names and values. */
function valueBeside(list: Locator, term: string): Locator {
  return list.locator("dt", { hasText: exactly(term) }).locator("+ dd");
}

/** What an email reads as, in a row and in the pane. */
type Shown = {
  received_date: string;
  from_address: string;
  subject: string;
  body: string;
};

/** The five things a row holds: the day, the sender's line as written,
 * whose record the address is on, the subject, and the state. */
function rowWords(line: Shown, record: string, state: string): string[] {
  return [
    dayInWords(line.received_date),
    line.from_address,
    record,
    line.subject,
    state,
  ];
}

/** The row of an email, by its sender's line and its subject: two emails
 * of the world have one subject. */
function rowFor(page: Page, line: Shown): Locator {
  return rowsOf(page)
    .filter({
      has: page.locator(".owner-email-from", {
        hasText: exactly(line.from_address),
      }),
    })
    .filter({
      has: page.locator("a.row-link", { hasText: exactly(line.subject) }),
    });
}

/** The list holds these rows and no others, in this order. */
async function expectRows(
  page: Page,
  wanted: string[][],
  where: string,
): Promise<void> {
  await expect
    .poll(
      () =>
        rowsOf(page).evaluateAll((rows) =>
          rows.map((row) =>
            [
              ".owner-email-day",
              ".owner-email-from",
              ".owner-email-record",
              "a.row-link",
              "td:nth-child(4) .pill",
            ].map((part) => row.querySelector(part)?.textContent ?? ""),
          ),
        ),
      { message: where },
    )
    .toEqual(wanted);
}

/** The list, by the side navigation: as it opens, on what is not
 * finished, with no email open. */
async function openList(page: Page): Promise<void> {
  await place(page).click();
  await expect(page).toHaveURL(/\/owner-emails$/);
  await expect(heading(page, TITLE)).toBeVisible();
  await expect(choiceOf(page).locator("option:checked")).toHaveText(
    NOT_FINISHED,
  );
}

/** The pane shows an email: its subject as the heading, whose record the
 * address is on, the day, the sender's line as written, and its text
 * with its line breaks. */
async function expectEmail(
  pane: Locator,
  line: Shown,
  record: string,
): Promise<void> {
  await expect(pane.getByRole("heading", { level: 2 })).toHaveText(
    exactly(line.subject),
  );
  await expect(pane.locator("p.owner-email-record")).toHaveText(record);
  const head = pane.locator("dl.owner-email-head");
  await expect(valueBeside(head, "Received")).toHaveText(
    dayInWords(line.received_date),
  );
  await expect(valueBeside(head, "From")).toHaveText(
    exactly(line.from_address),
  );
  await expect(pane.locator(".owner-email-text")).toHaveText(
    exactly(line.body),
  );
}

/** Open an email of the world's file by its row's link, which is its
 * subject, and read it in the pane. The list keeps its choice. */
async function openEmail(page: Page, line: EmailLine): Promise<Locator> {
  const row = rowFor(page, line);
  await expect(row).toHaveCount(1);
  await row.locator("a.row-link").click();
  await expect(page).toHaveURL(
    /\/owner-emails\/[0-9a-f-]{36}(\?status=[a-z_]+)?$/,
  );
  // The open email's row is marked.
  await expect(row).toHaveClass(/\bchosen\b/);
  const pane = paneOf(page);
  await expectEmail(pane, line, recordOf(line));
  return pane;
}

/** The pane shows a replied email: the green pill, who finalized it and
 * when, that the product sent nothing, the letter with its line breaks,
 * under it each cited section as a link to its place in its document,
 * and no button. */
async function expectReplied(
  pane: Locator,
  reply: { by: string; letter: string; association: string; cited: Cited[] },
): Promise<void> {
  const outcome = pane.locator(".owner-email-outcome");
  await expect(outcome.locator("p.pill")).toHaveText(REPLIED);
  await expect(outcome.locator("p.pill")).toHaveClass(/\bgreen\b/);
  await expect(outcome.locator("p.owner-email-by")).toHaveText(
    new RegExp(`^Finalized by ${inPattern(reply.by)} · ${A_TIME}$`),
  );
  await expect(outcome.locator("p.owner-email-note")).toHaveText(
    COPY_THE_LETTER,
  );
  const letter = outcome.locator(".owner-email-letter");
  await expect(letter).toHaveText(exactly(reply.letter));
  expect(
    await letter.evaluate((element) => getComputedStyle(element).whiteSpace),
  ).toBe("pre-wrap");
  const links = outcome.locator("ul.owner-email-parts").getByRole("link");
  await expect(links).toHaveText(reply.cited.map(sectionWords));
  const documents = `/associations/${associationId(reply.association)}/documents`;
  for (const [at, source] of reply.cited.entries()) {
    await expect(links.nth(at)).toHaveAttribute(
      "href",
      new RegExp(`^${documents}/[0-9a-f-]{36}#s-${inPattern(source.section)}$`),
    );
  }
  await expect(pane.getByRole("button")).toHaveCount(0);
}

/** The pane shows an email that was set aside: the grey pill, the reason
 * in words, the note where there is one, who set it aside and when, and
 * no button. */
async function expectSetAside(
  pane: Locator,
  aside: { by: string; reason: string; note: string | null },
): Promise<void> {
  const outcome = pane.locator(".owner-email-outcome");
  await expect(outcome.locator("p.pill")).toHaveText(SET_ASIDE);
  await expect(outcome.locator("p.pill")).toHaveClass(/\bgrey\b/);
  await expect(outcome.locator("p.owner-email-reason")).toHaveText(
    aside.reason,
  );
  const note = outcome.locator("p.owner-email-aside-note");
  if (aside.note === null) {
    await expect(note).toHaveCount(0);
  } else {
    await expect(note).toHaveText(aside.note);
  }
  await expect(outcome.locator("p.owner-email-by")).toHaveText(
    new RegExp(`^Set aside by ${inPattern(aside.by)} · ${A_TIME}$`),
  );
  await expect(pane.getByRole("button")).toHaveCount(0);
}

/** The document is no wider than the window, which is as wide as it was
 * set: nothing moves the page sideways (look rule 6). */
async function expectNoSidewaysScroll(
  page: Page,
  size: { width: number },
  where: string,
): Promise<void> {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(size.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/** The most lines a sender's line of the world may stand in at 390 by 844
 * (docs/specs/c2-a-second-round-of-repairs.md, C2-5). */
const MOST_LINES = 6;

/** The rule of the style sheet that gives a sender's line of the list its
 * least width. */
const LEAST_WIDTH_RULE =
  ".owner-emails-page .owner-email-table .owner-email-from";

type SenderLines = {
  /** The least width the style sheet's rule declares, as written. */
  least: string | null;
  lines: { text: string; width: number; fontSize: number; lines: number }[];
};

/** Every sender's line of the list as the browser laid it out: its text,
 * its box's width, its own font size, and the lines it stands in, counted
 * by the tops of the boxes of its text. With them the least width, read
 * from the style sheet's own rule. */
async function senderLines(page: Page): Promise<SenderLines> {
  return page
    .getByRole("main")
    .locator("table.owner-email-table .owner-email-from")
    .evaluateAll((elements, selector) => {
      let least: string | null = null;
      for (const sheet of Array.from(document.styleSheets)) {
        for (const rule of Array.from(sheet.cssRules)) {
          if (rule instanceof CSSStyleRule && rule.selectorText === selector) {
            least = rule.style.minWidth;
          }
        }
      }
      return {
        least,
        lines: elements.map((element) => {
          const text = document.createRange();
          text.selectNodeContents(element);
          const tops = new Set(
            Array.from(text.getClientRects()).map((box) => Math.round(box.top)),
          );
          return {
            text: element.textContent ?? "",
            width: element.getBoundingClientRect().width,
            fontSize: Number.parseFloat(getComputedStyle(element).fontSize),
            lines: tops.size,
          };
        }),
      };
    }, LEAST_WIDTH_RULE);
}

/** What is wrong with the sender's lines of a list: a line narrower than
 * its least width, the rule's number of em of the line's own font size,
 * and a line that stands in more lines than a sender of the world may.
 * Half a pixel is a browser's rounding. */
function senderFaults(found: SenderLines): string[] {
  const em = Number.parseFloat(found.least ?? "");
  return found.lines.flatMap((line) => {
    const least = em * line.fontSize;
    return [
      ...(line.width + 0.5 >= least
        ? []
        : [
            `${line.text}: ${line.width}px wide, its least width is ${least}px`,
          ]),
      ...(line.lines <= MOST_LINES
        ? []
        : [`${line.text}: ${line.lines} lines`]),
    ];
  });
}

/** The sender's lines of the list are each as wide as their least width
 * and stand in no more than six lines; `rows` is how many the list holds. */
async function expectSenderLines(
  page: Page,
  rows: number,
  where: string,
): Promise<void> {
  const found = await senderLines(page);
  expect(found.lines.length, where).toBe(rows);
  expect({ least: found.least, faults: senderFaults(found) }, where).toEqual({
    least: expect.stringMatching(/^\d+em$/),
    faults: [],
  });
}

/** How wide the end of a sender's line from `after` on is on the page
 * itself, as the box stands: the width of a range over those characters,
 * where they all stand on one line, and null where they do not. It
 * changes nothing. */
async function endOnThePage(
  box: Locator,
  after: " " | "-",
): Promise<number | null> {
  return box.evaluate((element, from) => {
    const text = element.textContent ?? "";
    const start = text.lastIndexOf(from) + 1;
    // The characters of the end, each as a range of its own, in the nodes
    // the text stands in.
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const whole = document.createRange();
    const tops = new Set<number>();
    let before = 0;
    let begun = false;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const length = (node.textContent ?? "").length;
      for (let at = Math.max(start - before, 0); at < length; at += 1) {
        const one = document.createRange();
        one.setStart(node, at);
        one.setEnd(node, at + 1);
        tops.add(Math.round(one.getBoundingClientRect().top));
        if (!begun) {
          whole.setStart(node, at);
          begun = true;
        }
        whole.setEnd(node, at + 1);
      }
      before += length;
    }
    return begun && tops.size === 1
      ? whole.getBoundingClientRect().width
      : null;
  }, after);
}

/** A box that holds a sender's line, made `short` pixels narrower than
 * the end of the line from `after` on is wide, and what the browser then
 * made of that end: its text; the width it has on one line, by the box's
 * own font; the least width the browser holds the box to, nothing where it
 * holds it to none; the box's inner width once it was set; and the tops of
 * the end's first character, of the line's last character and of the
 * character before it. `after` is the character the end begins after, the
 * last of its kind in the line. Nothing but the box's width is changed,
 * but where `leastWidthAside` is given: the box's least width is then set
 * to nothing as well, for this one measure, so that a box whose rule holds
 * it wider than the end can be made narrower than the end. */
async function narrowedBy(
  box: Locator,
  after: " " | "-",
  short: number,
  leastWidthAside = false,
): Promise<{
  end: string;
  endWidth: number;
  least: number;
  inner: number;
  first: number;
  beforeLast: number;
  last: number;
}> {
  return box.evaluate(
    (element, [from, less, aside]) => {
      const text = element.textContent ?? "";
      const start = text.lastIndexOf(from) + 1;
      const end = text.slice(start);
      if (aside) {
        (element as HTMLElement).style.minWidth = "0";
      }
      const style = getComputedStyle(element);
      // The end's width on one line, measured off the page.
      const context = document.createElement("canvas").getContext("2d");
      if (context === null) {
        throw new Error("the browser gave no canvas to measure a text with");
      }
      context.font = style.font;
      const endWidth = context.measureText(end).width;
      (element as HTMLElement).style.width = `${endWidth - less}px`;
      // The top of the box of one character of the line, by its place in
      // the text: the text stands in several nodes once it holds places to
      // break.
      const topOf = (place: number): number => {
        const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
        let before = 0;
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const length = (node.textContent ?? "").length;
          if (place < before + length) {
            const one = document.createRange();
            one.setStart(node, place - before);
            one.setEnd(node, place - before + 1);
            return Math.round(one.getBoundingClientRect().top);
          }
          before += length;
        }
        throw new Error(`the line holds no character at ${place}`);
      };
      const sides = (names: string[]) =>
        names.reduce(
          (sum, name) => sum + Number.parseFloat(style.getPropertyValue(name)),
          0,
        );
      return {
        end,
        endWidth,
        // "auto", for a box with no least width of its own, is none.
        least: Number.parseFloat(style.minWidth) || 0,
        inner:
          element.getBoundingClientRect().width -
          sides([
            "padding-left",
            "padding-right",
            "border-left-width",
            "border-right-width",
          ]),
        first: topOf(start),
        beforeLast: topOf(text.length - 2),
        last: topOf(text.length - 1),
      };
    },
    [after, short, leastWidthAside] as const,
  );
}

/** Photograph the whole page into var/look/ under `name`, over what is
 * there, once the four counts beside the side links have arrived, so that
 * a run's pictures are a run's. */
async function photograph(page: Page, name: string): Promise<void> {
  await expect(side(page).locator(".place-count")).toHaveCount(4);
  mkdirSync(LOOK_DIR, { recursive: true });
  const path = `${LOOK_DIR}/${name}.png`;
  // An older run's file is taken away first, so that a photograph that
  // could not be written is not mistaken for one that was.
  rmSync(path, { force: true });
  // From the page's top, and with the pointer out of the page's rows.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path, fullPage: true });
  expect(statSync(path).size, name).toBeGreaterThan(0);
  taken.push(name);
}

// protects=part 1 of the piece's browser file: a manager reads the owners' emails as the list opens, against the world's file: the twelve that wait, newest first, each with the day, the sender's line as written, whose record the address is on by the file's `sender` and `homes`, the subject as the row's link and "To answer"; the four the file replies to under "Replied", each opened to its text and to the letter worked out from the file's reply and documents.jsonl, with the section as a link into its document; the one the file sets aside under "Set aside", with its reason; and all seventeen under "All";
// fails_when=the world's file does not hold 17 emails, 4 replies and 1 setting aside, with 12 that wait; the count beside the side link is not 12, or is not the link's description; the page lacks its title, the sentence that the product sends nothing, the four choices opening on "Not finished" or the button that adds an email; a row is missing, one too many, out of order, or reads another day, sender's line, record, subject or state; a sender's second line names another person, another home or another association than world.json gives the file's `sender`, or the homes world.json gives are not the file's `homes`; a pill has another colour; an opened email shows another subject, record, day, sender's line or text; a replied email lacks the green pill, "Finalized by" with the label of the staff member its line names and a time in the zone of Los Angeles, the sentence to copy the letter, or shows a letter that differs by a character or a line break from the answer and "Source: {title}, section {number}, {heading}."; a cited section is not a link named by those words to that section of a document of that association, or the link does not open the document at that section; a finished email offers a button; the email set aside lacks the grey pill, its reason in words or who set it aside; the page is wider than the window; the photograph of the list cannot be written; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; seed 1 at full scale, where every sender's address is on one person's record or on none, so the three sentences for an address on several records are the page tests'; the time a reply was finalized is the load's and is held only to be a time; it sends nothing, and reads the same until the next test finalizes a reply.
test("a manager reads the list as it opens against the world's file, and the four replies with their letters", async ({
  page,
}) => {
  const sent = watchSent(page);
  const { emails, replies, asides } = mail();
  const chosen = choose();
  // What the spec says the file holds, written out.
  expect([emails.length, replies.length, asides.length]).toEqual([17, 4, 1]);
  expect(chosen.waiting).toHaveLength(12);
  const began = chosen.waiting.length;
  await signIn(page, manager());
  const main = page.getByRole("main");

  // The count beside the side link is the number of emails that wait, and
  // is the link's description.
  await expect(place(page)).toHaveAccessibleDescription(
    `${began} ${NOT_FINISHED}`,
  );
  await expect(place(page).locator(".place-count")).toHaveText(countOf(began));

  // The list as it opens: the emails that are not finished, newest first.
  await openList(page);
  await expect(place(page)).toHaveAttribute("aria-current", "page");
  await expect(
    main.locator(".owner-emails-page > p.owner-email-note"),
  ).toHaveText(SENDS_NOTHING);
  await expect(choiceOf(page).locator("option")).toHaveText(CHOICES);
  await expect(
    main.getByRole("button", { name: ADD_AN_EMAIL, exact: true }),
  ).toBeVisible();
  await expect(paneOf(page)).toHaveCount(0);
  await expectRows(
    page,
    newestFirst(chosen.waiting).map((line) =>
      rowWords(line, recordOf(line), TO_ANSWER),
    ),
    "the list as it opens",
  );
  await expect(rowsOf(page).locator("td:nth-child(4) .pill.amber")).toHaveCount(
    began,
  );
  await expectNoSidewaysScroll(page, WIDE, "the list");
  await photograph(page, THE_LIST);

  // Under "Replied": the four emails the world's file replies to, each
  // with its letter.
  await choiceOf(page).selectOption({ label: REPLIED });
  await expect(page).toHaveURL(/\/owner-emails\?status=replied$/);
  await expectRows(
    page,
    newestFirst(chosen.replied).map((line) =>
      rowWords(line, recordOf(line), REPLIED),
    ),
    "under Replied",
  );
  await expect(rowsOf(page).locator("td:nth-child(4) .pill.green")).toHaveCount(
    replies.length,
  );
  for (const reply of replies) {
    const pane = await openEmail(page, emailOf(reply.email));
    await expect(pane.locator(".owner-email-record-more")).toHaveCount(0);
    await expectReplied(pane, {
      by: labelOf(emailOfStaff(reply.staff)),
      letter: letterOf(reply),
      association: reply.association,
      cited: reply.parts.flatMap((part) => part.sources),
    });
  }

  // The section under the letter last read, followed: its document opens
  // at that section.
  const followed = only(
    (replies.at(-1)?.parts ?? []).flatMap((part) => part.sources),
    "sources of the file's last reply",
  );
  await paneOf(page)
    .getByRole("link", { name: sectionWords(followed), exact: true })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`/documents/[0-9a-f-]{36}#s-${inPattern(followed.section)}$`),
  );
  const section = page.locator(`article [id="s-${followed.section}"]`);
  await expect(section).toBeInViewport();
  await expect(page.locator("article h3")).toHaveText(titlesOf(followed).title);
  await expect(section.locator("h4")).toHaveText(
    `${followed.section} ${titlesOf(followed).heading}`,
  );

  // Under "Set aside": the one email the file sets aside, with its reason.
  await openList(page);
  await choiceOf(page).selectOption({ label: SET_ASIDE });
  await expect(page).toHaveURL(/\/owner-emails\?status=set_aside$/);
  await expectRows(
    page,
    newestFirst(chosen.setAside).map((line) =>
      rowWords(line, recordOf(line), SET_ASIDE),
    ),
    "under Set aside",
  );
  await expect(rowsOf(page).locator("td:nth-child(4) .pill.grey")).toHaveCount(
    asides.length,
  );
  for (const aside of asides) {
    const pane = await openEmail(page, emailOf(aside.email));
    await expectSetAside(pane, {
      by: labelOf(emailOfStaff(aside.staff)),
      reason: (REASON as Record<string, string>)[aside.reason] ?? "",
      note: null,
    });
  }

  // Under "All": every email of the file, each with its state.
  await choiceOf(page).selectOption({ label: "All" });
  await expect(page).toHaveURL(/\?status=all$/);
  const stateOf = (line: EmailLine) =>
    chosen.replied.includes(line)
      ? REPLIED
      : chosen.setAside.includes(line)
        ? SET_ASIDE
        : TO_ANSWER;
  await expectRows(
    page,
    newestFirst(emails).map((line) =>
      rowWords(line, recordOf(line), stateOf(line)),
    ),
    "under All",
  );

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 2: a manager answers the question on what is owed, which changes that email for good: the reply's form opens with the sender's one home and its association chosen already; the section the answer key names for the late fee is found through the search of that association's documents and added; the home's six figures stand under the database's day, and Amount owed, Latest payment received and Day of the latest payment are added, each with the value worked out from the world's events.jsonl for that home through the day its association was replayed through; the letter read is the answer, the section's line and a line for each figure, with the day of the figures; Back shows the form as it was typed; the changed answer makes another letter; and the finalized reply holds that letter, under the manager's label;
// fails_when=the newest payment's day in the file is also another payment's or the newest charge's, so that the day would not tell them apart; the form does not open with the keyboard's place in Association, the sender's association chosen and first, or the home chosen with "No home" after it; the search does not find the section the answer key names, with a marked word, or the section cannot be added; the figures are not under "Figures as of" the day the sheet's reading sent, or one of the six differs from the file's figure, Amount owed by a cent among them; a figure cannot be added, or the sources are not the section and the three figures in the order added; the photograph of the form cannot be written; the letter differs by a character or a line break from the answer, "Source: {title}, section {number}, {heading}." and three lines "Source: your account for home {label}, as of {Month D, YYYY}. {text}: {value}."; Back loses the answer or a source; the second letter does not hold the changed answer with its line break; anything is sent but the letter's reading twice and then `finalize_owner_reply` once, each answered 200; the pane does not show the green pill, "Finalized by" the manager's label with a time in the zone of Los Angeles, the letter that was read and the section as a link; a button is still offered; the email still stands under "Not finished", the count beside the side link is not one lower, or the email does not stand first under "Replied"; or the photograph of the replied email cannot be written;
// no_claim=Chromium only, at 1440 by 960; one home of seed 1, whose books end where the gate replayed them; the day the figures are of is the database's, read from the sheet's answer and held to the page and to the letter, so a run that crosses midnight of UTC between the two fails; a reply of one part; the refusals of the command and of the letter's reading are the server's tests and the page tests'.
test("a manager answers the question on what is owed with a section and three figures of the home's account, and finalizes the letter read", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  const line = chosen.owed;
  const home = homeOfTheQuestion();
  const began = chosen.waiting.length;
  const sheet = sheetOf(home.key);
  const source = sourceOf(FACT, home.association);
  const cited = titlesOf(source);
  const section = sectionWords(source);
  // The three figures the reply cites, each as a source reads.
  const figures = [sheet.owed, sheet.latestPayment, sheet.latestPaymentDay];
  // The day tells the newest payment from an older one and from a charge:
  // the home has an older payment, none was received on the newest one's
  // day, and the newest charge was due on another day.
  expect(sheet.paymentDay).toBeDefined();
  expect(sheet.otherPaymentDays.length).toBeGreaterThan(0);
  expect(sheet.otherPaymentDays).not.toContain(sheet.paymentDay);
  expect(sheet.chargeDay).toBeDefined();
  expect(sheet.chargeDay).not.toBe(sheet.paymentDay);

  await signIn(page, manager());
  await openList(page);
  const pane = await openEmail(page, line);
  const address = new URL(page.url()).pathname;
  // An owner of one home: nothing more is said of a figure, and the email
  // offers its two buttons.
  await expect(pane.locator(".owner-email-record-more")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: SET_ASIDE, exact: true }),
  ).toBeVisible();
  await pane.getByRole("button", { name: WRITE_A_REPLY, exact: true }).click();

  // The reply's form: the keyboard's place is in its first field, and the
  // sender's one home is chosen already, with its association, which
  // stands first among the company's.
  const form = pane.locator("form.owner-email-reply-form");
  const field = (label: string) =>
    form.getByRole("combobox", { name: label, exact: true });
  await expect(field("Association")).toBeFocused();
  await expect(field("Association")).toHaveValue(
    associationId(home.association),
  );
  await expect(field("Association").locator("option:checked")).toHaveText(
    home.associationName,
  );
  await expect(field("Association").locator("option").first()).toHaveText(
    home.associationName,
  );
  await expect(field("Home").locator("option")).toHaveText([
    home.label,
    NO_HOME,
  ]);
  await expect(field("Home").locator("option:checked")).toHaveText(home.label);
  const answer = form.getByRole("group", { name: "Answer 1", exact: true });
  const text = answer.getByRole("textbox", { name: "Answer", exact: true });
  const sources = answer.locator(
    ".owner-email-sources > ol > li .owner-email-source",
  );
  await text.fill(FIRST_ANSWER);
  await expect(sources).toHaveCount(0);

  // The section the answer key names for the late fee, found through the
  // search of the association's documents.
  await answer
    .getByRole("button", { name: ADD_A_SECTION, exact: true })
    .click();
  const box = answer.getByRole("searchbox", {
    name: "Search the documents",
    exact: true,
  });
  await expect(box).toBeFocused();
  await box.fill(SEARCH);
  await answer.getByRole("button", { name: "Search", exact: true }).click();
  const hit = answer
    .locator("ol.owner-email-hits > li")
    .filter({
      has: page.locator(".owner-email-hit-title", {
        hasText: exactly(cited.title),
      }),
    })
    .filter({
      has: page.locator(".owner-email-hit-section", {
        hasText: exactly(`${source.section} ${cited.heading}`),
      }),
    });
  await expect(hit).toHaveCount(1);
  await expect(hit.locator("mark").first()).toBeVisible();
  await hit
    .getByRole("button", { name: "Add this section", exact: true })
    .click();
  await expect(answer.locator(".owner-email-search")).toHaveCount(0);
  await expect(sources).toHaveText([section]);

  // The figures of the home's account, under the day they are of: the
  // database's own, which the sheet's reading sends.
  const opener = answer.getByRole("button", {
    name: ADD_A_FIGURE,
    exact: true,
  });
  const list = answer.locator(".owner-email-figures");
  const listed = list.locator("ul.owner-email-figure-list > li");
  const answered = page.waitForResponse((response) =>
    /^\/api\/owner-emails\/[0-9a-f-]{36}\/home-sheet$/.test(
      new URL(response.url()).pathname,
    ),
  );
  await opener.click();
  const read: { as_of: string } = await (await answered).json();
  expect(read.as_of).toMatch(/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/);
  await expect(list.locator("p.owner-email-as-of")).toHaveText(
    `Figures as of ${dayInWords(read.as_of)}`,
  );
  await expect(listed.locator(".owner-email-figure")).toHaveText(sheet.lines);
  for (const [at, figure] of figures.entries()) {
    // A figure that is added closes the list, which is opened again for
    // the next.
    if (at > 0) {
      await opener.click();
    }
    await listed
      .filter({
        has: page.locator(".owner-email-figure", { hasText: exactly(figure) }),
      })
      .getByRole("button", { name: "Add this figure", exact: true })
      .click();
    await expect(list).toHaveCount(0);
  }
  await expect(sources).toHaveText([section, ...figures]);
  await photograph(page, THE_REPLY_FORM);

  // The letter, as code writes it from the parts: the answer, the
  // section's line, and a line for each figure with the day the figures
  // are of, in a letter's own words.
  const asOf = dayOfALetter(read.as_of);
  expect(asOf).toMatch(
    new RegExp(`^(?:${MONTHS.join("|")}) [1-9][0-9]?, [0-9]{4}$`),
  );
  const letterWith = (typed: string) =>
    [
      typed,
      sectionLine(source),
      ...figures.map(
        (figure) =>
          `Source: your account for home ${home.label}, as of ${asOf}. ${figure}.`,
      ),
    ].join("\n");
  const review = pane.locator(".owner-email-review");
  const shown = review.locator(".owner-email-letter");
  await form.getByRole("button", { name: REVIEW, exact: true }).click();
  await expect(shown).toHaveText(exactly(letterWith(FIRST_ANSWER)));
  await expect(form).toHaveCount(0);
  await expect(
    review.getByRole("button", { name: FINALIZE, exact: true }),
  ).toBeEnabled();

  // Back: the form stands as it was typed. The answer is changed, and the
  // letter is another.
  await review.getByRole("button", { name: "Back", exact: true }).click();
  await expect(review).toHaveCount(0);
  await expect(text).toHaveValue(FIRST_ANSWER);
  await expect(sources).toHaveText([section, ...figures]);
  await text.fill(CHANGED_ANSWER);
  await form.getByRole("button", { name: REVIEW, exact: true }).click();
  await expect(shown).toHaveText(exactly(letterWith(CHANGED_ANSWER)));
  expect(sent).toEqual([LETTER_READ, LETTER_READ]);

  // Finalized: the email is replied, with the letter that was read, under
  // the manager's own label.
  await review.getByRole("button", { name: FINALIZE, exact: true }).click();
  await expectReplied(pane, {
    by: labelOf(manager()),
    letter: letterWith(CHANGED_ANSWER),
    association: home.association,
    cited: [source],
  });
  expect(sent).toEqual([LETTER_READ, LETTER_READ, sentFor(FINALIZE_REPLY)]);
  await expect(page).toHaveURL(new RegExp(`${inPattern(address)}$`));
  // The list, which stands on what is not finished, has let the email go,
  // and the count beside the side link is one lower.
  await expect(rowFor(page, line)).toHaveCount(0);
  await expect(rowsOf(page)).toHaveCount(began - 1);
  await expect(place(page)).toHaveAccessibleDescription(
    `${began - 1} ${NOT_FINISHED}`,
  );
  await photograph(page, A_REPLIED_EMAIL);

  // Under "Replied" it stands first, before the file's four: it was taken
  // in after them.
  await choiceOf(page).selectOption({ label: REPLIED });
  await expectRows(
    page,
    newestFirst([...chosen.replied, line]).map((one) =>
      rowWords(one, recordOf(one), REPLIED),
    ),
    "under Replied, once the reply is finalized",
  );
  await expect(rowFor(page, line)).toHaveClass(/\bchosen\b/);
  expect(sent).toEqual([LETTER_READ, LETTER_READ, sentFor(FINALIZE_REPLY)]);
});

// protects=part 3: what the reply's form offers follows whose record the sender's address is on: for the address on no owner's record it offers no home and no figure, with or without an association chosen; for the owner of two homes it offers both homes and "No home", with none chosen, and no figure until a home is chosen, whose figures the list then shows;
// fails_when=the email of the address on no record does not read "On no owner's record" with the sentence that a reply to it can hold no figure; its form opens with an association chosen, shows the field Home or offers "Add a figure of the account", before or after an association is chosen; Cancel does not close the form or does not put the keyboard's place back on "Write a reply"; the email of the owner of two homes does not say to choose the home; its form does not open with the association of the two homes chosen, the two homes by their labels and "No home" after them, and "No home" chosen; a figure is offered before a home is chosen, is not offered once one is, shows other figures than the file gives that home, or is still offered once "No home" is chosen again; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; the two emails of seed 1; that the command refuses a figure for a home the sender does not own, whatever a page offers, is the server's test; that changing the home removes every figure after the page asks is the page tests'. It sends nothing.
test("the reply's form offers no home and no figure for an address on no record, and no figure for an owner of two homes until a home is chosen", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  await signIn(page, manager());
  await openList(page);
  const write = paneOf(page).getByRole("button", {
    name: WRITE_A_REPLY,
    exact: true,
  });
  const form = paneOf(page).locator("form.owner-email-reply-form");
  const field = (label: string) =>
    form.getByRole("combobox", { name: label, exact: true });
  const figure = form.getByRole("button", { name: ADD_A_FIGURE, exact: true });
  const cancel = form.getByRole("button", { name: "Cancel", exact: true });

  // The address that is on no owner's record: no association is chosen,
  // and the form shows no home and offers no figure.
  const unknown = await openEmail(page, chosen.noRecord);
  expect(recordOf(chosen.noRecord)).toBe("On no owner's record");
  await expect(unknown.locator("p.owner-email-record-more")).toHaveText(
    NO_FIGURE,
  );
  await write.click();
  await expect(field("Association")).toBeFocused();
  await expect(field("Association")).toHaveValue("");
  await expect(field("Association").locator("option:checked")).toHaveText(
    "Choose an association",
  );
  await expect(field("Home")).toHaveCount(0);
  await expect(figure).toHaveCount(0);
  // With an association chosen there is still no home and no figure, and
  // a section can be added.
  const any = homeOfTheQuestion();
  await field("Association").selectOption({ label: any.associationName });
  await expect(field("Association")).toHaveValue(
    associationId(any.association),
  );
  await expect(field("Home")).toHaveCount(0);
  await expect(figure).toHaveCount(0);
  await expect(
    form.getByRole("button", { name: ADD_A_SECTION, exact: true }),
  ).toBeVisible();
  await cancel.click();
  await expect(form).toHaveCount(0);
  await expect(write).toBeFocused();

  // The owner of two homes: no home is chosen, and no figure can be added
  // until one is.
  const several = await openEmail(page, chosen.severalHomes);
  const homes = senderOf(chosen.severalHomes.sender).homes;
  const [first] = homes;
  const last = homes.at(-1);
  if (first === undefined || last === undefined || homes.length < 2) {
    throw new Error("the owner of several homes owns fewer than two");
  }
  expect(new Set(homes.map((home) => home.association)).size).toBe(1);
  await expect(several.locator("p.owner-email-record-more")).toHaveText(
    CHOOSE_THE_HOME,
  );
  await write.click();
  await expect(field("Association").locator("option:checked")).toHaveText(
    first.associationName,
  );
  await expect(field("Home").locator("option")).toHaveText([
    ...homes.map((home) => home.label),
    NO_HOME,
  ]);
  await expect(field("Home")).toHaveValue("");
  await expect(field("Home").locator("option:checked")).toHaveText(NO_HOME);
  await expect(figure).toHaveCount(0);
  // A home is chosen: its figures can be added, and they are that home's.
  await field("Home").selectOption({ label: last.label });
  await expect(figure).toBeVisible();
  await figure.click();
  await expect(
    form.locator("ul.owner-email-figure-list > li .owner-email-figure"),
  ).toHaveText(sheetOf(last.key).lines);
  await form
    .getByRole("button", { name: "Close the figures", exact: true })
    .click();
  // "No home" again: no figure is offered.
  await field("Home").selectOption({ label: NO_HOME });
  await expect(figure).toHaveCount(0);
  await cancel.click();
  await expect(form).toHaveCount(0);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 4: a manager sets the complaint aside, which changes that email for good: as "Other", which asks for a note, with a note; the email then reads "Set aside" with the reason, the note and the manager's label, stands under "Set aside" with the one the world's file set aside, and has left what is not finished, so that the count beside the side link is two lower than it began: one for the reply of part 2 and one for this;
// fails_when=the count is not one lower than it began when the test starts; the form does not open with the keyboard's place in Reason, the five reasons in their order and "No reply needed" chosen, or shows Note before "Other" is chosen; with "Other" and no note the form sends something or closes; setting aside sends anything but one `set_owner_email_aside`, answered 200; the pane does not show the grey pill, "Other", the note, and "Set aside by" the manager's label with a time in the zone of Los Angeles, or still offers a button; the email still stands under "Not finished"; the count beside the side link is not two lower than it began, as a number and as the link's description; or the rows under "Set aside" are not the file's one and the complaint, the complaint marked as the open one, on the grey pill;
// no_claim=Chromium only, at 1440 by 960; one reason of the five; that an empty note stops the form is the browser's own check of a required field, which the page backs with its own; the command's refusal of a note with another reason is the server's test.
test("a manager sets the complaint aside as Other, with a note, and it stands under Set aside with the count two lower than it began", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  const line = chosen.complaint;
  const began = chosen.waiting.length;
  await signIn(page, manager());
  // One lower than it began: the reply of the part before.
  await expect(place(page)).toHaveAccessibleDescription(
    `${began - 1} ${NOT_FINISHED}`,
  );
  await openList(page);
  const pane = await openEmail(page, line);
  await pane.getByRole("button", { name: SET_ASIDE, exact: true }).click();

  // The form: one of five reasons, and a note for "Other" alone.
  const form = pane.locator("form.owner-email-aside-form");
  const reason = form.getByRole("combobox", { name: "Reason", exact: true });
  const note = form.getByRole("textbox", { name: "Note", exact: true });
  const send = form.getByRole("button", { name: SET_ASIDE, exact: true });
  await expect(reason).toBeFocused();
  await expect(reason.locator("option")).toHaveText(Object.values(REASON));
  await expect(reason.locator("option:checked")).toHaveText(
    REASON.no_reply_needed,
  );
  await expect(note).toHaveCount(0);
  await reason.selectOption({ label: REASON.other });
  await expect(note).toHaveValue("");
  // "Other" asks for its note: with none, nothing is sent and the form
  // stays, with the keyboard's place in the note.
  await send.click();
  await expect(note).toBeFocused();
  await expect(form).toHaveCount(1);
  expect(sent).toEqual([]);
  await note.fill(NOTE);
  await send.click();
  await expectSetAside(pane, {
    by: labelOf(manager()),
    reason: REASON.other,
    note: NOTE,
  });
  expect(sent).toEqual([sentFor(SET_EMAIL_ASIDE)]);

  // It has left what is not finished, and the count beside the side link
  // is two lower than it began.
  await expect(rowFor(page, line)).toHaveCount(0);
  await expect(rowsOf(page)).toHaveCount(began - 2);
  await expect(place(page)).toHaveAccessibleDescription(
    `${began - 2} ${NOT_FINISHED}`,
  );
  await expect(place(page).locator(".place-count")).toHaveText(
    countOf(began - 2),
  );

  // Under "Set aside" it stands with the one the world's file set aside,
  // which was taken in after it.
  await choiceOf(page).selectOption({ label: SET_ASIDE });
  await expect(page).toHaveURL(/\?status=set_aside$/);
  await expectRows(
    page,
    newestFirst([...chosen.setAside, line]).map((one) =>
      rowWords(one, recordOf(one), SET_ASIDE),
    ),
    "under Set aside, once the complaint is set aside",
  );
  await expect(rowFor(page, line)).toHaveClass(/\bchosen\b/);
  await expect(rowFor(page, line).locator("td:nth-child(4) .pill")).toHaveClass(
    /\bgrey\b/,
  );
  expect(sent).toEqual([sentFor(SET_EMAIL_ASIDE)]);
});

// protects=part 5: a manager adds an email through the form, which is kept for good: from the address alone of the first person who owns exactly one home, a home of `assoc-002`; the new email opens, shows the sender's line as it was typed and says whose record the address is on, with that person's name, home and association from world.json; it waits, first in the list; and the Audit log holds the three commands of this file, each under its phrase with its name under it, by the manager, naming its email as a link to it;
// fails_when=the two emails the parts before finished do not stand under "Replied" and "Set aside"; the list does not open on the ten that still wait; the form does not open with the sentence on made-up text, the keyboard's place in From and Received on the reader's own day; adding sends anything but one `receive_owner_email`, answered 200; the form stays, or the new email does not open at an address of its own with its subject, the record's sentence, the day typed, the sender's line as typed, its text with its line breaks and the two buttons; the new email is not the first row, marked as the open one, or the count beside the side link is not one higher; the Audit log's filter does not offer one of the three commands by its phrase; the log does not hold 18 entries of the first, 5 of the second and 2 of the third; or the entry that names this file's email does not show the manager's label and address, the phrase of a call that was carried out, the command's name under it, the email's subject and day as a link to the email's own address, or "Done";
// no_claim=Chromium only, at 1440 by 960; one email, with a made-up text written here; the reader's day is the browser's own in the zone of Los Angeles, read in the browser, so a run that crosses that zone's midnight between the two readings fails; that the same email sent again after no answer is a replay, and the form's words for a duplicate, are the page tests'.
test("a manager adds an email from the address of an owner of one home, reads whose record it is on, and finds the three commands in the Audit log", async ({
  page,
}) => {
  const sent = watchSent(page);
  const { emails, replies, asides } = mail();
  const chosen = choose();
  const owner = ownerOfOneHome(SECOND_ASSOCIATION);
  const record = recordWords(senderOf(owner.key));
  // What is typed: the address alone as the sender's line.
  const added: Shown = {
    received_date: ADDED_DAY,
    from_address: owner.email,
    subject: ADDED_SUBJECT,
    body: ADDED_MESSAGE,
  };
  // What still waits of the world's file, once parts 2 and 4 have run.
  const waiting = newestFirst(
    chosen.waiting.filter(
      (line) => line !== chosen.owed && line !== chosen.complaint,
    ),
  ).map((line) => rowWords(line, recordOf(line), TO_ANSWER));
  await signIn(page, manager());
  const main = page.getByRole("main");
  await openList(page);

  // Where the two emails the parts before finished now stand, each under
  // its own choice: the address of each, for the Audit log.
  const addressUnder = async (line: EmailLine, choice: string) => {
    await choiceOf(page).selectOption({ label: choice });
    const row = rowFor(page, line);
    await expect(row).toHaveCount(1);
    const href = (await row.locator("a.row-link").getAttribute("href")) ?? "";
    return href.replace(/\?.*$/, "");
  };
  const repliedAt = await addressUnder(chosen.owed, REPLIED);
  const asideAt = await addressUnder(chosen.complaint, SET_ASIDE);
  await choiceOf(page).selectOption({ label: NOT_FINISHED });
  await expect(page).toHaveURL(/\/owner-emails$/);
  await expectRows(page, waiting, "what waits before an email is added");

  // The form, behind its button: the keyboard's place is in its first
  // field, and Received begins with the reader's own day.
  await main.getByRole("button", { name: ADD_AN_EMAIL, exact: true }).click();
  const form = main.locator("form.owner-email-form");
  const field = (label: string) => form.getByLabel(label, { exact: true });
  await expect(form.locator("p.owner-email-note")).toHaveText(MADE_UP_ONLY);
  await expect(field("From")).toBeFocused();
  const readersDay = await page.evaluate(() => {
    const now = new Date();
    const two = (part: number) => String(part).padStart(2, "0");
    return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
  });
  await expect(field("Received")).toHaveValue(readersDay);
  await field("From").fill(owner.email);
  await field("Received").fill(ADDED_DAY);
  await field("Subject").fill(ADDED_SUBJECT);
  await field("Message").fill(ADDED_MESSAGE);
  await form.getByRole("button", { name: ADD_AN_EMAIL, exact: true }).click();

  // The form closes and the new email opens: the sender's line as it was
  // typed, and whose record the address is on.
  await expect(form).toHaveCount(0);
  await expect(page).toHaveURL(/\/owner-emails\/[0-9a-f-]{36}$/);
  const addedAt = new URL(page.url()).pathname;
  const pane = paneOf(page);
  await expectEmail(pane, added, record);
  await expect(pane.locator(".owner-email-record-more")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: WRITE_A_REPLY, exact: true }),
  ).toBeVisible();
  await expect(
    pane.getByRole("button", { name: SET_ASIDE, exact: true }),
  ).toBeVisible();
  expect(sent).toEqual([sentFor(RECEIVE)]);
  // It waits, first in the list, and the count is one higher.
  await expectRows(
    page,
    [rowWords(added, record, TO_ANSWER), ...waiting],
    "what waits once an email is added",
  );
  await expect(rowFor(page, added)).toHaveClass(/\bchosen\b/);
  await expect(place(page)).toHaveAccessibleDescription(
    `${waiting.length + 1} ${NOT_FINISHED}`,
  );

  // The Audit log: the three commands of this file, each under its
  // phrase, by the manager, naming its email as a link to it.
  await side(page)
    .getByRole("link", { name: "Audit log", exact: true })
    .click();
  await expect(heading(page, "Audit log")).toBeVisible();
  const log = main.locator("table.audit tbody tr");
  for (const { command, entries, thing, address } of [
    {
      command: RECEIVE,
      entries: emails.length + 1,
      thing: added,
      address: addedAt,
    },
    {
      command: FINALIZE_REPLY,
      entries: replies.length + 1,
      thing: chosen.owed,
      address: repliedAt,
    },
    {
      command: SET_EMAIL_ASIDE,
      entries: asides.length + 1,
      thing: chosen.complaint,
      address: asideAt,
    },
  ]) {
    await page.getByLabel("Action").selectOption({ label: command.proposed });
    await expect(log).toHaveCount(entries);
    const what = `${thing.subject} · ${dayInWords(thing.received_date)}`;
    const entry = log.filter({
      has: page.getByRole("link", { name: what, exact: true }),
    });
    await expect(entry).toHaveCount(1);
    await expect(entry.locator("td").nth(1)).toHaveText(actorCell(manager()));
    await expect(entry.locator("span.command-phrase")).toHaveText(command.done);
    await expect(entry.locator("span.command-name")).toHaveText(command.name);
    await expect(entry.locator("td").nth(3).getByRole("link")).toHaveAttribute(
      "href",
      address,
    );
    await expect(entry.locator("td").nth(4)).toHaveText("Done");
  }
  expect(sent).toEqual([sentFor(RECEIVE)]);
});

// protects=part 6 and look rules 6 and 13: on a telephone a person can read the list and answer an email: at 390 by 844 nothing moves the page sideways with the list alone, with an email open, with the reply's form open, with the results of its search and with the figures of the home's account; the table scrolls inside its card; the open email stands before the list; and, C2-5, with an email open every sender's line of the list is at least as wide as its least width, the style sheet's own number of em of the line's own font size, and stands in no more than six lines, for the list as it opens and for every email under "All";
// fails_when=at 390 by 844 the document is wider than the window in one of those five states, or with every email listed; a sender's line of the list is narrower than its least width, as it was while the other columns left its cell some forty pixels; a sender's line stands in more than six lines, counted by the tops of the boxes of its text; the style sheet's rule for a sender's line of the list declares no least width in em; a sender's line of the world's file is not in the list under "All"; the table's card does not scroll sideways or is wider than the window; the open email's pane does not end above the list; the form does not open with the sender's home chosen; Enter in the search's box sends the reply's form instead of searching; the search finds nothing or the figures are not six; Cancel does not close the form; or the page sends anything;
// no_claim=Chromium only; one size of window; the email that asks about a payment, which no part of this file changes; what the page says there is held by the parts before, at 1440 by 960; no photograph is taken at this size; the senders are the world's seventeen and the one a part before added. It sends nothing.
test("at 390 by 844 the list and an open reply's form move nothing sideways", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().payment;
  const home = homeOf(only(line.homes, `homes of the sender of ${line.key}`));
  await page.setViewportSize(TELEPHONE);
  await signIn(page, manager());
  await openList(page);
  const main = page.getByRole("main");

  // The list: the page stays as wide as the window, and the table scrolls
  // inside its card.
  await expect(rowsOf(page).first()).toBeVisible();
  await expectNoSidewaysScroll(page, TELEPHONE, "the list");
  const card = await main
    .locator(".owner-email-list > .table-card")
    .evaluate((element) => ({
      overflow: getComputedStyle(element).overflowX,
      width: element.clientWidth,
    }));
  expect(["auto", "scroll"]).toContain(card.overflow);
  expect(card.width).toBeLessThanOrEqual(TELEPHONE.width);

  // An email that waits, opened: it stands before the list.
  const pane = await openEmail(page, line);
  const [open, list] = [
    await pane.boundingBox(),
    await main.locator(".owner-email-list").boundingBox(),
  ];
  expect((open?.y ?? 0) + (open?.height ?? 0)).toBeLessThanOrEqual(
    list?.y ?? 0,
  );
  await expectNoSidewaysScroll(page, TELEPHONE, "an open email");
  // The list under the open email: every sender's line is as wide as its
  // least width and stands in no more than six lines (C2-5).
  await expectSenderLines(
    page,
    await rowsOf(page).count(),
    "the list under an open email",
  );

  // The reply's form, with an answer typed.
  await pane.getByRole("button", { name: WRITE_A_REPLY, exact: true }).click();
  const form = pane.locator("form.owner-email-reply-form");
  await expect(
    form
      .getByRole("combobox", { name: "Home", exact: true })
      .locator("option:checked"),
  ).toHaveText(home.label);
  await form
    .getByRole("textbox", { name: "Answer", exact: true })
    .fill(FIRST_ANSWER);
  await expectNoSidewaysScroll(page, TELEPHONE, "the reply's form");

  // The search of the documents, with what it found. Enter in its box
  // searches, and does not send the form it stands in.
  await form.getByRole("button", { name: ADD_A_SECTION, exact: true }).click();
  const box = form.getByRole("searchbox", {
    name: "Search the documents",
    exact: true,
  });
  await box.fill(SEARCH);
  await box.press("Enter");
  await expect(form.locator("ol.owner-email-hits > li").first()).toBeVisible();
  await expectNoSidewaysScroll(page, TELEPHONE, "the search of the documents");
  await form
    .getByRole("button", { name: "Close the search", exact: true })
    .click();

  // The figures of the home's account.
  await form.getByRole("button", { name: ADD_A_FIGURE, exact: true }).click();
  await expect(form.locator("ul.owner-email-figure-list > li")).toHaveCount(6);
  await expectNoSidewaysScroll(page, TELEPHONE, "the figures of the account");
  await form
    .getByRole("button", { name: "Close the figures", exact: true })
    .click();
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // And every sender of the world, under "All", with the email still open:
  // the seventeen of the world's file, and the one a part before added from
  // an address of the world.
  await choiceOf(page).selectOption({ label: "All" });
  await expect(page).toHaveURL(/\/owner-emails\/[0-9a-f-]{36}\?status=all$/);
  await expect(paneOf(page)).toBeVisible();
  const every = mail().emails.length;
  await expect
    .poll(() => rowsOf(page).count(), { message: "the rows under All" })
    .toBeGreaterThanOrEqual(every);
  const all = await senderLines(page);
  for (const line of mail().emails) {
    expect(
      all.lines.map((found) => found.text),
      line.key,
    ).toContain(line.from_address);
  }
  await expectSenderLines(
    page,
    await rowsOf(page).count(),
    "every email under an open email",
  );
  await expectNoSidewaysScroll(page, TELEPHONE, "every email");

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=C2-6: a sender's line breaks where an address may break, after its `@` and before a `.`, so that a box a few pixels narrower than an end of the address a browser cannot break otherwise leaves no last character on a line alone; and at 1440 by 960 with the pane open the list's table is no wider than its card, with the least width a sender's line now has. Two measures, each in the list and in the pane: the criterion's own, with the box four pixels narrower than the line's last word, the address in its angle brackets; and one more, with the box four pixels narrower than the address's end after its hyphen;
// fails_when=with the box of a sender's line four pixels narrower than the line's last word, the last character of the line stands on another line than the character before it, in the list or in the pane; with the list's line or the pane's From four pixels narrower than the address's end after its hyphen, the closing bracket stands on a line alone, as it does while the line is one text that can only break anywhere; the width the test measures for that end off the page is not the page's own for those characters within a pixel; or the table of the list is wider than its card at 1440 by 960 with the pane open;
// no_claim=Chromium only; one sender of the world, the one whose email asks about a payment, a name and an address in angle brackets whose address holds no hyphen before a letter. The criterion's own measure does not fail on the code before this piece: this browser breaks every address of the world after its hyphen, which stands between a letter and a digit, so the last word never has to break inside (the progress file, "Stops"). The second measure is the one that fails there. In the list the address's end after its hyphen is narrower than the line's least width, so for that one measure the test sets the least width of the one box aside, with an inline `min-width: 0` beside the width it sets: the list as a person meets it cannot be made to show the fault, and the measure holds the places to break and not the rule. An end's width on one line is measured off the page with the box's own font, and held twice: to the page's own width of those characters, a range over them while they stand on one line, within a pixel, so that a measure that was too narrow cannot pass; and by the end then standing in two lines, so that one that was too wide fails. The box's width, and for the one measure its least width, are all the test changes; a name or a part of an address longer than its box still breaks anywhere. It sends nothing.
test("a box four pixels narrower than a sender's address leaves no last character alone, in the list and in the pane", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().payment;
  // A name and an address in angle brackets, with no hyphen before a
  // letter in the address: a browser may break after such a hyphen.
  const address = /^[^<>]+ <([^<>\s]+@[^<>\s]+)>$/.exec(line.from_address)?.[1];
  expect(address, line.from_address).toBeTruthy();
  expect(address).not.toMatch(/-\p{L}/u);
  await signIn(page, manager());
  await openList(page);
  const pane = await openEmail(page, line);
  const main = page.getByRole("main");

  // With the pane open the list's table is no wider than its card.
  const card = await main
    .locator(".owner-email-list > .table-card")
    .evaluate((element) => ({
      inner: element.clientWidth,
      scrolls: element.scrollWidth,
      table: element.querySelector("table")?.getBoundingClientRect().width,
    }));
  expect(card.scrolls).toBeLessThanOrEqual(card.inner);
  expect(card.table).toBeLessThanOrEqual(card.inner);

  const inTheList = rowFor(page, line).locator(".owner-email-from");
  const inThePane = valueBeside(pane.locator("dl.owner-email-head"), "From");
  const short = 4;
  // Before a box is touched: how wide the page itself draws the address's
  // end after its hyphen, in each box, where that end stands on one line.
  const drawn = {
    "the list": await endOnThePage(inTheList, "-"),
    "the pane": await endOnThePage(inThePane, "-"),
  };
  // The criterion's measure: the line's last word, the address in its
  // angle brackets.
  for (const [where, box] of [
    ["the list", inTheList],
    ["the pane", inThePane],
  ] as const) {
    await expect(box, where).toHaveText(exactly(line.from_address));
    const found = await narrowedBy(box, " ", short);
    expect(found.end, where).toBe(`<${address}>`);
    // The address is wider than the box's least width and four pixels, so
    // that the box is as wide as the test makes it,
    expect(found.endWidth, where).toBeGreaterThan(found.least + short);
    // narrower than the address by four pixels, give or take a browser's
    // rounding.
    expect(
      Math.abs(found.inner - (found.endWidth - short)),
      where,
    ).toBeLessThan(0.5);
    // So the address does not stand on one line,
    expect(found.first, where).toBeLessThan(found.last);
    // and its last character stands on the line of the character before.
    expect(found.last, `${where}: the top of the last character`).toBe(
      found.beforeLast,
    );
  }

  // The second measure, in the list and in the pane: the address's end
  // after its hyphen, which this browser can break nowhere but where the
  // line gives it a place. The hyphen stands between a letter and a digit,
  // and no other follows it. In the list that end is narrower than the
  // line's least width, so the least width is set aside for this one
  // measure.
  expect(address).toMatch(/^[^-]*\p{L}-\d[^-]*$/u);
  for (const [where, box, leastWidthAside] of [
    ["the list", inTheList, true],
    ["the pane", inThePane, false],
  ] as const) {
    const found = await narrowedBy(box, "-", short, leastWidthAside);
    expect(`<${address}>`.endsWith(`-${found.end}`), where).toBe(true);
    expect(found.end, where).toMatch(/^\d[^-\s]*@[^-\s]*\.[^-\s]*>$/);
    // The width measured off the page is the page's own for those
    // characters, within a pixel: a measure that was too narrow would let
    // two characters go to the next line together, and pass.
    const onThePage = drawn[where];
    expect(onThePage, `${where}: the end stood on one line`).not.toBeNull();
    expect(
      Math.abs((onThePage ?? 0) - found.endWidth),
      `${where}: the canvas's figure against the page's`,
    ).toBeLessThan(1);
    expect(found.endWidth, where).toBeGreaterThan(found.least + short);
    expect(
      Math.abs(found.inner - (found.endWidth - short)),
      where,
    ).toBeLessThan(0.5);
    // The end does not stand on one line,
    expect(found.first, where).toBeLessThan(found.last);
    // and the closing bracket stands on the line of the character before.
    expect(found.last, `${where}: the top of the closing bracket`).toBe(
      found.beforeLast,
    );
  }

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=a run leaves every photograph of the list, so that none the founder looks at is an older run's;
// fails_when=a photograph was not taken in this run, was taken out of order or twice, or its file is missing or empty;
// no_claim=what a photograph shows is not looked at: the look is judged by eye.
test("leaves the three photographs of the list in var/look", () => {
  expect(taken).toEqual(NAMES);
  for (const name of NAMES) {
    expect(statSync(`${LOOK_DIR}/${name}.png`).size, name).toBeGreaterThan(0);
  }
});
