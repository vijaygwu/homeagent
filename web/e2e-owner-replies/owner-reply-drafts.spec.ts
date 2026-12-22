import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { actorCell, inPattern, labelOf } from "../e2e/zz-names-file";

// The replies the Owner reply agent drafted to owners' emails, in a real
// browser, against the real server (docs/specs/m4-2-2-owner-reply-agent.md,
// "The browser file", and acceptance criterion 23).
//
// It runs alone, by `playwright.owner-replies.config.ts`, after every file
// under `e2e/`, after the close desk's own file, the Inspection agent's
// own, the owners' emails' own and three more kinds' own, and after
// `scripts/check_owner_reply_drafts.sh` has had the agent draft, with a
// stand-in for the model, the world's emails that nobody had finished.
// The files that run before it meet a company with no drafted reply. One
// browser file runs after it, the invoice inbox's own, which opens no
// owner's email.
//
// What it meets is what the owners' emails' own file left and the script
// then made of it: eighteen emails, five replied and two set aside, and
// eleven that are not finished. Of the eleven, seven are drafted, the
// five questions on a fact that the world did not reply to, the question
// on a payment and the email of the owner of two homes; one needs a
// person, the broken light; and three are to answer, the two of the
// world's whose address is on no owner's record of a home, and the one
// that file added through the form, which is no line of the world's
// file.
//
// As the manager the world assigns the association of the first drafted
// question, in the order of the spec's ten parts, one test each. Six of
// them change rows that can never be changed back: an email is finished
// once, and a proposal is decided once.
//
// - Part 2 finalizes the first drafted question on a fact as drafted: its
//   proposal is approved and the email replied.
// - Part 3 finalizes the second with a changed answer: the email is
//   replied and its proposal rejected.
// - Part 4 finalizes the question on a payment, as drafted on the day it
//   was drafted and with changes on a later day of the database.
// - Part 5 finalizes the email of the owner of two homes with a home
//   chosen and one answer more: replied, and its proposal rejected.
// - Part 6 sets the broken light aside, which needed a person.
// - Part 7 sets the third drafted question on a fact aside: its proposal
//   is rejected.
//
// So the file leaves eighteen emails: nine replied, four set aside and
// five that are not finished, two of them drafted, the fourth and the
// fifth question on a fact, whose proposals still wait, and three to
// answer. Parts 1, 8, 9 and 10 read, and send nothing. Like the other
// browser files that issue commands, this one passes once for each
// database `make check` builds, and its tests rest on each other in the
// order they are written.
//
// What a page must say is worked out from the world's own files, which the
// `e2e` service sees at /repo, and from the words the spec writes out,
// apart from the product: the emails from owner-emails.jsonl; people,
// homes, associations and staff from world.json; the section the answer
// key names for a fact and its clause from document-facts.jsonl; that
// section's title, heading and text from documents.jsonl, with the
// sentence a drafted answer quotes worked out here by the spec's rule of
// a sentence; how many sections of an association are in force from
// documents.jsonl and documents-2.jsonl; and a home's figures from
// events.jsonl, through the day replay-report.json says the association's
// events were replayed through. Two things are the stack's own and are
// read from what it answers: the day a home's figures are of, which is
// the database's, and the moment a draft was made or a person decided. No
// name of the world is written here.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const LOOK_DIR = "/repo/var/look";
const WIDE = { width: 1440, height: 960 };
const TELEPHONE = { width: 390, height: 844 };

// The three photographs this file writes, numbered after three more
// kinds' last, in the order they are taken: the list with its drafted
// emails, a drafted email with its form, and the agent's card.
const THE_DRAFTED_LIST = "116-owner-emails-drafted";
const A_DRAFTED_EMAIL = "117-owner-email-drafted-reply";
const THE_AGENTS_CARD = "118-agents-owner-reply-card";
const NAMES = [THE_DRAFTED_LIST, A_DRAFTED_EMAIL, THE_AGENTS_CARD];

// The photographs this run has taken, by name.
const taken: string[] = [];

// The page's words, as the two specs write them out.
const TITLE = "Owner emails";
const NOT_FINISHED = "Not finished";
const TO_ANSWER = "To answer";
const TO_DECIDE = "To decide";
const NEEDS_A_PERSON = "Needs a person";
const REPLIED = "Replied";
const SET_ASIDE = "Set aside";
const NO_HOME = "No home";
const WRITE_A_REPLY = "Write a reply";
const ADD_A_FIGURE = "Add a figure of the account";
const REVIEW = "Review the letter";
const AS_DRAFTED = "Finalize as drafted";
const WITH_CHANGES = "Finalize with changes";
const COPY_THE_LETTER =
  "The product sends nothing. Copy this letter and send it yourself.";
const DRAFTED_BY = "Drafted by the Owner reply agent";
const LEFT_FOR_YOU = "Left for you to answer";
const NOT_USED = "Drafted and not used";
const WITHOUT_LEFT_OUT = "Finalize without what the draft left out";
const READ_AGAIN_TODAY =
  "The figures were read again today, so this letter is not the one that was drafted.";
const NO_DRAFT_FOR_THIS_ADDRESS =
  "The agent drafts no reply to this address: a person chooses the association.";
const CHOOSE_THE_HOME =
  "Choose the home this is about before you add a figure.";

// The agent, by the name of its row and of its card, and the model its
// drafts name: the stand-in's.
const AGENT = "Owner reply agent";
const MODEL = "stand-in";

// What the stand-in writes (the spec, "The stand-in"): the point of a
// question on a fact, of a question on a payment, and what it leaves open
// where no figure was sent.
const FACT_POINT = "A question on the documents";
const PAYMENT_POINT = "Whether a payment arrived";
const OWED_LEFT_OPEN = "What is owed on the account";

// Why the broken light needs a person, as code stored it.
const NO_ANSWER = "the reply held no answer";

// The card's line and its note, as the spec writes them out, and its
// seven labels, in the card's order.
const CARD_LINE =
  "Drafts a reply to an owner's email from the association's documents and the home's account, and proposes it. A person finalizes it, as drafted or with changes.";
const CARD_NOTE =
  "A draft that cites a figure of an account can be finalized as drafted only on the day it was drafted. Later the figures are read again, and the draft is counted under Carried out after a change. So is a reply a person wrote after the draft was rejected: the record does not compare a reply with its draft.";
const CARD_LABELS = [
  TO_DECIDE,
  "Carried out as proposed",
  "Carried out after a change",
  "Rejected",
  "Stopped: a person was needed",
  "Then replied to by hand",
  "Then set aside",
];

// The five tasks of a run, in their order.
const TASKS = [
  "Read the documents",
  "Read the home's account",
  "Draft the reply",
  "Propose the reply",
  "Finish the email",
];

// Why an email was set aside, by the reason as stored, in the order the
// form offers the five.
const REASON = {
  no_reply_needed: "No reply needed",
  not_for_us: "Not for us",
  answered_another_way: "Answered another way",
  duplicate: "A duplicate",
  other: "Other",
};

// The commands this file's presses send: the name as stored, and the two
// phrases a person reads (`web/src/commands.ts`).
const FINALIZE_REPLY = {
  name: "finalize_owner_reply",
  proposed: "Finalize a reply to an owner",
  done: "Finalized a reply to an owner",
};
const SET_EMAIL_ASIDE = { name: "set_owner_email_aside" };
const APPROVE = { name: "approve_proposal", done: "Approved a proposal" };
const REJECT = { name: "reject_proposal" };

// The six figures of a home's sheet, in the sheet's order, and what
// stands for a payment or a charge a home has none of.
const OWED = "Amount owed";
const PAID_AHEAD = "Amount paid ahead";
const LATEST_PAYMENT = "Latest payment received";
const LATEST_PAYMENT_DAY = "Day of the latest payment";
const LATEST_CHARGE = "Latest charge";
const LATEST_CHARGE_DAY = "Day the latest charge was due";
const NONE = "none";

// The subject the owners' emails' own file gave the email it added
// through the form, which is no line of the world's file.
const ADDED_SUBJECT = "Hours of the pool in spring";

// What this file types: made-up sentences, written for it.
const ADDED_SENTENCE = " That is how the rule stands today.";
const OWED_ANSWER =
  "Here is what is owed on the account of the home you asked about.";
const NOTE = "Passed on to the grounds crew by telephone. Nothing is sent.";

// A time of day as a page writes it for a reader in Los Angeles, and a
// day in words, as a page writes the day a person decided.
const A_TIME =
  "[A-Z][a-z]{2} [0-9]{1,2}, [0-9]{4}, [0-9]{1,2}:[0-9]{2} (?:AM|PM) P[SD]T";
const SOME_DAY = "[A-Z][a-z]{2} [0-9]{1,2}, [0-9]{4}";

// An id, as it stands in an address.
const ID = /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/g;

// What the page sends for the letter of a reply, which is a reading, and
// for each command, each answered 200.
const LETTER_READ = "POST /api/owner-emails/{id}/letter 200";
const sentFor = (command: { name: string }) =>
  `POST /api/commands/${command.name} 200`;

// Every photograph is taken in the zone of Los Angeles, as the look's are
// (look rule 10): a draft and a replied email show a time of day.
test.use({ viewport: WIDE, timezoneId: "America/Los_Angeles" });

// What the parts that run later need of the parts before them: the
// drafted question on a fact that part 2 followed from Work, and whether
// part 4's letter was the one that was drafted.
let followedFromWork: string | undefined;
let paymentAsDrafted: boolean | undefined;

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

type ReplyLine = { type: "reply"; email: string };

type AsideLine = { type: "set_aside"; email: string };

/** A section a reply cites: its document's key and its own number. */
type Cited = { document: string; section: string };

type DocumentLine = {
  key: string;
  association: string;
  kind: string;
  title: string;
  amends: string | null;
  sections: { number: string; heading: string; body: string }[];
};

type KeyLine = {
  association: string;
  facts: Record<string, { sources: (Cited & { text: string })[] }>;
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

/** The emails of the world's file as this file meets them, each found by
 * what the file says of it and never by its key. */
type Chosen = {
  /** The five questions on a fact that were drafted, in the file's order:
   * from an owner of exactly one home, asking one fact and nothing else,
   * and replied to by no line of the file. */
  facts: EmailLine[];
  /** Asks whether a payment arrived and nothing else: drafted. */
  payment: EmailLine;
  /** From an owner of two homes or more: drafted, its fact answered and
   * what is owed left open. */
  severalHomes: EmailLine;
  /** The broken light: it needs a person. */
  brokenLight: EmailLine;
  /** From a person who owns no home, and from the address that is on no
   * record: the agent drafts no reply to either, and both are to answer. */
  ownsNoHome: EmailLine;
  noRecord: EmailLine;
  /** The seven that are drafted and the ten of the world's that were not
   * finished when the script ran, each in the file's order. */
  drafted: EmailLine[];
  notFinished: EmailLine[];
  /** What the earlier lines and the owners' emails' own file finished:
   * replied, and set aside. */
  replied: EmailLine[];
  setAside: EmailLine[];
};

function choose(): Chosen {
  const { emails, replies, asides } = mail();
  const repliedTo = new Set(replies.map((line) => line.email));
  const putAside = new Set(asides.map((line) => line.email));
  // What no line of the file finishes.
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
  // The two the owners' emails' own file finished: it replied to the
  // question on what is owed, and set the complaint aside, the second of
  // the two emails that wait and ask nothing.
  const owed = asksOnly("owed");
  const askNothing = waiting.filter((line) =>
    line.asks.some((ask) => ask.nothing === true),
  );
  if (askNothing.length !== 2) {
    throw new Error(
      `${askNothing.length} emails that ask nothing wait in the world's file, not two`,
    );
  }
  const [brokenLight, complaint] = askNothing as [EmailLine, EmailLine];
  const notFinished = waiting.filter(
    (line) => line !== owed && line !== complaint,
  );
  const facts = notFinished.filter(
    (line) =>
      line.sender !== null &&
      line.homes.length === 1 &&
      line.asks.length === 1 &&
      line.asks[0]?.fact !== undefined,
  );
  const payment = asksOnly("latest_payment");
  const severalHomes = only(
    notFinished.filter((line) => line.homes.length > 1),
    "emails of an owner of several homes",
  );
  const drafted = notFinished.filter(
    (line) => facts.includes(line) || line === payment || line === severalHomes,
  );
  return {
    facts,
    payment,
    severalHomes,
    brokenLight,
    ownsNoHome: only(
      notFinished.filter(
        (line) => line.sender !== null && line.homes.length === 0,
      ),
      "emails of a person who owns no home",
    ),
    noRecord: only(
      notFinished.filter((line) => line.sender === null),
      "emails of an address on no record",
    ),
    drafted,
    notFinished,
    replied: [...emails.filter((line) => repliedTo.has(line.key)), owed],
    setAside: [...emails.filter((line) => putAside.has(line.key)), complaint],
  };
}

/** The drafted questions on a fact but the one part 2 followed from Work,
 * in the file's order: part 3 changes the first of them, part 7 sets the
 * second aside, and the last still waits when part 10 opens it. */
function otherFacts(): EmailLine[] {
  if (followedFromWork === undefined) {
    throw new Error("part 2 has not followed a proposal from Work");
  }
  return choose().facts.filter((line) => line.key !== followedFromWork);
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

/** The one home of the sender of an email of an owner of one home. */
function homeOfSender(line: EmailLine): Home {
  return homeOf(only(line.homes, `homes of the sender of ${line.key}`));
}

/** Whose record an address is on: how many people have it, the name where
 * one person has it, and the homes at least one of them owns, in the
 * order of the association's name and then of the label. */
type Sender = { people: number; name: string | null; homes: Home[] };

/**
 * The first piece's rule of who sent an email, written out here again, on
 * purpose, over world.json: the people are the persons whose address is
 * the sender's, and the homes the distinct units at least one of them
 * owns. Every ownership of the world began with its books and none has
 * ended, so a home that is owned is owned today.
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
 * first piece's seven. */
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

/** The sentence for an email of the world's file. */
function recordOf(line: EmailLine): string {
  return recordWords(senderOf(line.sender));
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

/** Who this file signs in as: the manager the world assigns the
 * association of the first drafted question on a fact. */
function manager(): string {
  const [first] = choose().facts;
  if (first === undefined) {
    throw new Error("the world's file holds no drafted question on a fact");
  }
  return managerOf(homeOfSender(first).association);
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

/** The documents of the world's two files: the governing documents, and
 * the standards of upkeep, which are documents of an association too. */
function documents(): DocumentLine[] {
  heldDocuments ??= [
    ...linesOf<DocumentLine>("documents.jsonl"),
    ...linesOf<DocumentLine>("documents-2.jsonl"),
  ];
  return heldDocuments;
}

/** A cited section, read in the world's documents: its document's kind
 * and title, and its own heading and text. */
function sectionOf(source: Cited): {
  kind: string;
  title: string;
  heading: string;
  body: string;
} {
  const document = only(
    documents().filter((one) => one.key === source.document),
    `documents ${source.document}`,
  );
  const section = only(
    document.sections.filter((one) => one.number === source.section),
    `sections ${source.section} of ${source.document}`,
  );
  return {
    kind: document.kind,
    title: document.title,
    heading: section.heading,
    body: section.body,
  };
}

/**
 * How many sections of an association's documents are in force: every
 * section of every document of it, of both files, but those an amendment
 * stands in the place of. An amendment names the document it amends, and
 * which section it replaces is read from equal section numbers and
 * nothing else (document rule 3).
 */
function sectionsInForce(associationKey: string): number {
  const own = documents().filter((one) => one.association === associationKey);
  const replaced = new Set(
    own
      .filter((one) => one.amends !== null)
      .flatMap((one) =>
        one.sections.map((section) => `${one.amends} ${section.number}`),
      ),
  );
  return own
    .flatMap((one) =>
      one.sections.map((section) => `${one.key} ${section.number}`),
    )
    .filter((place) => !replaced.has(place)).length;
}

/**
 * What a section a reply cites is called, in a list of sources and as the
 * name of its link under a letter: the document's title, "section" and
 * the number, and the section's heading.
 */
function sectionWords(source: Cited): string {
  const { title, heading } = sectionOf(source);
  return `${title}, section ${source.section}, ${heading}`;
}

/** The line of a letter for a section. */
function sectionLine(source: Cited): string {
  return `Source: ${sectionWords(source)}.`;
}

/** The first source the answer key gives a fact in an association, with
 * its clause: the one the stand-in is handed. */
function sourceOf(
  fact: string,
  associationKey: string,
): Cited & { text: string } {
  const line = only(
    linesOf<KeyLine>("document-facts.jsonl").filter(
      (one) => one.association === associationKey,
    ),
    `lines of the answer key for ${associationKey}`,
  );
  const [first] = line.facts[fact]?.sources ?? [];
  if (first === undefined) {
    throw new Error(`the answer key gives ${fact} of ${associationKey} none`);
  }
  return first;
}

/**
 * The sentences of a section's text, by the spec's rule ("What code
 * checks", a quotation), written out here again, on purpose. The text is
 * read with each run of white space made one space. A sentence begins at
 * the text's start, after a full stop, a question mark or an exclamation
 * mark that a space follows, and after a colon and a space that an
 * upper-case letter follows; it ends at the first full stop, question
 * mark or exclamation mark after its start that a space or the text's
 * end follows.
 */
function sentencesOf(body: string): string[] {
  const text = body
    .split(/\s+/)
    .filter((word) => word !== "")
    .join(" ");
  const starts = new Set<number>(text === "" ? [] : [0]);
  const ends: number[] = [];
  for (let place = 0; place < text.length; place += 1) {
    const character = text[place] ?? "";
    const after = text[place + 1] ?? "";
    const then = text[place + 2] ?? "";
    if (".?!".includes(character)) {
      if (after === "") {
        ends.push(place + 1);
      } else if (after === " ") {
        ends.push(place + 1);
        if (then !== "") {
          starts.add(place + 2);
        }
      }
    } else if (character === ":" && after === " " && /\p{Lu}/u.test(then)) {
      starts.add(place + 2);
    }
  }
  const sentences: string[] = [];
  for (const start of [...starts].sort((one, other) => one - other)) {
    const end = ends.find((place) => place > start);
    if (end !== undefined) {
      sentences.push(text.slice(start, end));
    }
  }
  return sentences;
}

/** The answer the stand-in drafts to a question on a fact, with the
 * section it rests on (the spec, "The stand-in"): the kind of the
 * source's document, with its underscores as spaces, and between
 * quotation marks the shortest sentence of the section that holds the
 * fact's clause. */
function draftedFact(line: EmailLine): { answer: string; source: Cited } {
  const fact = line.asks.find((ask) => ask.fact !== undefined)?.fact;
  if (fact === undefined) {
    throw new Error(`${line.key} asks no fact`);
  }
  const association = only(
    [...new Set(line.homes.map((unit) => homeOf(unit).association))],
    `associations of the homes of the sender of ${line.key}`,
  );
  const source = sourceOf(fact, association);
  const { kind, body } = sectionOf(source);
  const holding = sentencesOf(body).filter((sentence) =>
    sentence.includes(source.text),
  );
  const [shortest] = holding.sort((one, other) => one.length - other.length);
  if (shortest === undefined) {
    throw new Error(`no sentence of ${source.document} holds the clause`);
  }
  return {
    answer: `In the ${kind.replaceAll("_", " ")}: "${shortest}"`,
    source: { document: source.document, section: source.section },
  };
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

/** A home's sheet as the world's files give it: the six figures as a list
 * shows them, "{text}: {value}", in the sheet's order, and the three this
 * file's replies cite, as a source reads. */
type Sheet = {
  lines: string[];
  owed: string;
  latestPayment: string;
  latestPaymentDay: string;
};

/**
 * The six figures of a home, worked out from events.jsonl apart from the
 * product, as the owners' emails' own file works them out: the home's
 * assessments and payments dated on or before the day its association was
 * replayed through. What is owed is the assessments less the payments
 * over all of them, and the newest payment and the newest charge are
 * looked for from the owner's first day on. Days are written YYYY-MM-DD,
 * so they compare as text.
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
  };
}

/** The line of a letter for a figure of a home's account. */
function figureLine(home: Home, asOf: string, figure: string): string {
  return `Source: your account for home ${home.label}, as of ${asOf}. ${figure}.`;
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

/** The five things a row holds: the day, the sender's line as written,
 * whose record the address is on, the subject, and the state. */
function rowWords(line: EmailLine, state: string): string[] {
  return [
    dayInWords(line.received_date),
    line.from_address,
    recordOf(line),
    line.subject,
    state,
  ];
}

/** The row of an email, by its sender's line and its subject: two emails
 * of the world have one subject. */
function rowFor(page: Page, line: EmailLine): Locator {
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

/** What the list's rows hold, each as its five things, in the order the
 * list shows them. */
function rowsShown(page: Page): Promise<string[][]> {
  return rowsOf(page).evaluateAll((rows) =>
    rows.map((row) =>
      [
        ".owner-email-day",
        ".owner-email-from",
        ".owner-email-record",
        "a.row-link",
        "td:nth-child(4) .pill",
      ].map((part) => row.querySelector(part)?.textContent ?? ""),
    ),
  );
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
async function expectEmail(pane: Locator, line: EmailLine): Promise<void> {
  await expect(pane.getByRole("heading", { level: 2 })).toHaveText(
    exactly(line.subject),
  );
  await expect(pane.locator("p.owner-email-record")).toHaveText(recordOf(line));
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
  await expectEmail(pane, line);
  return pane;
}

/** The draft of an open email, as the pane shows it under the email's
 * text: who drafted it, with a time in the reader's zone, and under that
 * the model's name; the points it left for a person, under their heading,
 * or no such heading; and no part that was not used. A drafted email
 * shows no pill in its pane: its row holds its state. */
async function expectDraft(pane: Locator, leftOpen: string[]): Promise<void> {
  const draft = pane.locator(".owner-reply-draft");
  await expect(draft).toHaveCount(1);
  await expect(draft.locator("p.owner-email-draft-by")).toHaveText(
    new RegExp(`^${inPattern(DRAFTED_BY)} · ${A_TIME}$`),
  );
  await expect(draft.locator("p.owner-email-draft-model")).toHaveText(MODEL);
  await expect(draft.locator("p.owner-email-draft-recorded")).toHaveCount(0);
  await expect(draft.locator(".pill")).toHaveCount(0);
  const open = draft.locator("ul.owner-email-draft-open > li");
  await expect(open).toHaveText(leftOpen);
  await expect(
    draft.getByRole("heading", { name: LEFT_FOR_YOU, exact: true }),
  ).toHaveCount(leftOpen.length > 0 ? 1 : 0);
  await expect(
    draft.getByRole("heading", { name: NOT_USED, exact: true }),
  ).toHaveCount(0);
  await expect(draft.locator("ul.owner-email-draft-unused")).toHaveCount(0);
}

/** The reply's form of an open email, and what a test reads of it. */
function formOf(pane: Locator) {
  const form = pane.locator("form.owner-email-reply-form");
  const answer = (number: number) =>
    form.getByRole("group", { name: `Answer ${number}`, exact: true });
  return {
    form,
    field: (label: string) =>
      form.getByRole("combobox", { name: label, exact: true }),
    answer,
    point: (number: number) =>
      answer(number).getByRole("textbox", {
        name: "What this answers",
        exact: true,
      }),
    text: (number: number) =>
      answer(number).getByRole("textbox", { name: "Answer", exact: true }),
    sources: (number: number) =>
      answer(number).locator(
        ".owner-email-sources > ol > li .owner-email-source",
      ),
    review: () => form.getByRole("button", { name: REVIEW, exact: true }),
  };
}

/** What stands in the form's place once a letter was read: the letter,
 * and the buttons under it. */
function reviewOf(pane: Locator) {
  const review = pane.locator(".owner-email-review");
  const button = (name: string) =>
    review.getByRole("button", { name, exact: true });
  return {
    review,
    letter: review.locator(".owner-email-letter"),
    asDrafted: button(AS_DRAFTED),
    withChanges: button(WITH_CHANGES),
    back: button("Back"),
    tick: review.getByRole("checkbox", { name: WITHOUT_LEFT_OUT, exact: true }),
    note: review.locator("p.owner-email-draft-note"),
  };
}

/** The pane shows a replied email: the green pill, who finalized it and
 * when, that the product sent nothing, the letter with its line breaks,
 * under it each cited section as a link to its place in its document,
 * and no button: so no draft waits beside it. */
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
  const under = `/associations/${associationId(reply.association)}/documents`;
  for (const [at, source] of reply.cited.entries()) {
    await expect(links.nth(at)).toHaveAttribute(
      "href",
      new RegExp(`^${under}/[0-9a-f-]{36}#s-${inPattern(source.section)}$`),
    );
  }
  // The draft's proposal is decided: nothing of it still waits, and the
  // pane shows no draft and offers no button.
  await expect(pane.locator(".owner-email-draft-waits")).toHaveCount(0);
  await expect(pane.locator(".owner-reply-draft")).toHaveCount(0);
  await expect(pane.getByRole("button")).toHaveCount(0);
}

/** The pane shows an email that was set aside: the grey pill, the reason
 * in words, the note where there is one, who set it aside and when, and
 * no button: so no draft waits beside it. */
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
  await expect(pane.locator(".owner-email-draft-waits")).toHaveCount(0);
  await expect(pane.locator(".owner-reply-draft")).toHaveCount(0);
  await expect(pane.getByRole("button")).toHaveCount(0);
}

/** A card of Work, by the heading of its kind. */
function cardOfWork(page: Page, headed: string): Locator {
  return page
    .getByRole("main")
    .locator("table.work")
    .filter({ has: page.locator("caption", { hasText: headed }) });
}

/** What a drafted reply's proposal is called on Work: the command's
 * phrase and the words of its thing, the email's subject and its day. */
function proposalOnWork(line: EmailLine): string {
  return [
    FINALIZE_REPLY.proposed,
    line.subject,
    dayInWords(line.received_date),
  ].join(" · ");
}

/** The runs of the agent, in the list of the Agents page. */
function runsOf(page: Page): Locator {
  return page
    .getByRole("main")
    .locator("table.runs tbody tr")
    .filter({ has: page.getByRole("cell", { name: AGENT, exact: true }) });
}

/** The run of an email's draft: its link is named by the email's subject
 * and its received day. */
function runOf(page: Page, line: EmailLine): Locator {
  return runsOf(page).filter({
    has: page.getByRole("link", {
      name: `${line.subject} · ${dayInWords(line.received_date)}`,
      exact: true,
    }),
  });
}

/** The rows of a table, each as the text of its cells. */
function cellsOf(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((rows) =>
      rows.map((row) =>
        [...row.querySelectorAll("td")].map((cell) =>
          (cell.textContent ?? "").trim(),
        ),
      ),
    );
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

// protects=part 1 of the piece's browser file: a manager reads the owners' emails as the list opens once the agent has drafted, against the world's file: the eleven that are not finished, newest first, the one the owners' emails' own file added through the form standing first, by the subject that file gave it, and then ten of the world's, each with the day, the sender's line as written, whose record the address is on, the subject as the row's link and its state: "To decide" for the seven that are drafted, the five questions on a fact, the question on a payment and the email of the owner of two homes; "Needs a person" for the broken light; and "To answer" for the two whose address is on no owner's record of a home; and the count beside the side link is those eleven;
// fails_when=the world's file does not give five drafted questions on a fact, each of an owner of one home, with a question on a payment and an email of an owner of two homes of one association, seven in all, one broken light and two emails of an address that owns no home; the count beside the side link is not eleven, or is not the link's description; the list does not open on "Not finished"; it holds another number of rows than eleven; its first row is not the added email, to answer; a row of the world's is missing, one too many, out of order, or reads another day, sender's line, record, subject or state; a pill is not amber; the page is wider than the window; the photograph of the list cannot be written; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; seed 1 at full scale; the added email is held by its subject and its state alone, since it is no line of the world's file; which answer a draft holds is the parts' after this one. It sends nothing, and reads the same until the next test finalizes a reply.
test("a manager reads the list as it opens once the agent has drafted: seven to decide, one that needs a person and three to answer", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  // What the spec says the script leaves, written out.
  expect(chosen.facts).toHaveLength(5);
  expect(chosen.drafted).toHaveLength(7);
  expect(chosen.notFinished).toHaveLength(10);
  expect(
    new Set(chosen.severalHomes.homes.map((unit) => homeOf(unit).association))
      .size,
  ).toBe(1);
  const stateOf = (line: EmailLine) =>
    chosen.drafted.includes(line)
      ? TO_DECIDE
      : line === chosen.brokenLight
        ? NEEDS_A_PERSON
        : TO_ANSWER;
  const wanted = newestFirst(chosen.notFinished).map((line) =>
    rowWords(line, stateOf(line)),
  );
  // The ten of the world's and the one that was added through the form.
  const waits = wanted.length + 1;
  await signIn(page, manager());

  // The count beside the side link is the number of emails that are not
  // finished, and is the link's description.
  await expect(place(page)).toHaveAccessibleDescription(
    `${waits} ${NOT_FINISHED}`,
  );

  // The list as it opens: the emails that are not finished, newest first.
  await openList(page);
  await expect(paneOf(page)).toHaveCount(0);
  await expect(rowsOf(page)).toHaveCount(waits);
  const shown = await rowsShown(page);
  // The added email stands first: it was taken in last. It is to answer:
  // the seed drafts for the world's lines alone.
  expect(shown[0]?.slice(3)).toEqual([ADDED_SUBJECT, TO_ANSWER]);
  expect(shown.slice(1)).toEqual(wanted);
  expect(wanted.map((row) => row[4])).toEqual([
    TO_ANSWER,
    TO_ANSWER,
    NEEDS_A_PERSON,
    ...Array<string>(7).fill(TO_DECIDE),
  ]);
  // Each of the three states says that a person must act.
  await expect(rowsOf(page).locator("td:nth-child(4) .pill.amber")).toHaveCount(
    waits,
  );
  await expectNoSidewaysScroll(page, WIDE, "the list");
  await photograph(page, THE_DRAFTED_LIST);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 2: the proposal of the first drafted question on a fact leads from Work to its email, where a manager reads the draft and finalizes it as drafted, which changes that email for good: on Work of the email's association the proposal is named by the command's phrase, the email's subject and its day, and its link opens the email; the pane says who drafted it and when, with the stand-in's name under it; the reply's form stands open holding the draft, the association chosen, "No home" chosen though the sender owns a home, since the answer cites a section alone, and one answer: the point, the kind of the section's document with the sentence that holds the fact's clause between quotation marks, word for word, and the section as its source; the letter read is that answer and the section's line; "Finalize as drafted" sends one approval; the email is replied, under the manager's label, with that letter; and the Audit log holds the approval and, before it, the reply it carried out, each the manager's, each naming the email as a link to it;
// fails_when=no drafted question on a fact has its proposal among those Work lists for its association; the proposal's link is not named by the phrase, the subject and the day, or opens another address than the email's own; the pane shows another email, lacks the line "Drafted by the Owner reply agent" with a time in the zone of Los Angeles or the model's name, shows a pill, a point left open or a part that was not used; the form is not open, or holds another association, a home, another point, an answer that differs by a character from the kind and the quoted sentence worked out from the world's key and documents.jsonl, or another source than that section; the photograph of the drafted email cannot be written; the letter differs by a character or a line break from the answer and "Source: {title}, section {number}, {heading}."; a box is asked to be ticked, or a line on the letter's day stands; the button reads anything but "Finalize as drafted", or is disabled; anything is sent but the letter's reading and then `approve_proposal` once, each answered 200; the pane does not show the green pill, "Finalized by" the manager's label, the letter that was read and the section as a link, or still shows a draft or a button; the email still stands under "Not finished" or the count beside the side link is not one lower; or the two newest entries of the Audit log are not "Approved a proposal", naming the phrase, the subject and the day, and "Finalized a reply to an owner", naming the subject and the day, each by the manager, carried out, for the email's association, and linking to the email;
// no_claim=Chromium only, at 1440 by 960; which of the drafted questions on a fact is followed is the first whose proposal Work lists for its association, and Work lists twenty; one answer of one section; the time a draft was made and a reply finalized is held only to be a time; that an approval on a later day, or after an amendment, is refused is the server's tests.
test("a manager follows the first drafted question on a fact from Work, reads the draft and finalizes it as drafted", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  await signIn(page, manager());
  const main = page.getByRole("main");
  await openList(page);
  // How many emails are not finished as this part begins: the rows of the
  // list, once the last of the world's that is not finished is drawn.
  const oldest = newestFirst(chosen.notFinished).at(-1);
  if (oldest === undefined) {
    throw new Error("no email of the world's file is not finished");
  }
  await expect(rowFor(page, oldest)).toHaveCount(1);
  const began = await rowsOf(page).count();

  // The first drafted question on a fact whose proposal Work lists for
  // the email's association: Work lists twenty proposals, the oldest
  // first, and the Inspection agent's wait before the drafted replies.
  let line: EmailLine | undefined;
  let address = "";
  for (const candidate of chosen.facts) {
    const row = rowFor(page, candidate);
    await expect(row).toHaveCount(1);
    const href = (await row.locator("a.row-link").getAttribute("href")) ?? "";
    const own = href.replace(/\?.*$/, "");
    expect(own).toMatch(/^\/owner-emails\/[0-9a-f-]{36}$/);
    await page.goto(
      `/work?association_id=${associationId(homeOfSender(candidate).association)}`,
    );
    await expect(heading(page, "Work")).toBeVisible();
    await expect(main.locator("table.work").first()).toBeVisible();
    const proposal = cardOfWork(page, "Proposals to decide").locator(
      `tbody tr a.row-link[href="${own}"]`,
    );
    if ((await proposal.count()) === 1) {
      // Named by the phrase and by what it is about, and its link opens
      // the email.
      await expect(proposal).toHaveText(proposalOnWork(candidate));
      line = candidate;
      address = own;
      await proposal.click();
      break;
    }
    await openList(page);
  }
  if (line === undefined) {
    throw new Error("Work lists the proposal of no drafted question on a fact");
  }
  followedFromWork = line.key;
  await expect(page).toHaveURL(new RegExp(`${inPattern(address)}$`));
  const home = homeOfSender(line);
  const pane = paneOf(page);
  await expectEmail(pane, line);

  // The draft: who drafted it and when, the model's name, and nothing
  // left open.
  await expectDraft(pane, []);

  // The reply's form, open, holding the draft: "No home", since the
  // answer cites a section alone, and the one answer with its quotation
  // and its section.
  const drafted = draftedFact(line);
  const { form, field, point, text, sources, review } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(field("Association")).toHaveValue(
    associationId(home.association),
  );
  await expect(field("Association").locator("option:checked")).toHaveText(
    home.associationName,
  );
  await expect(field("Home").locator("option")).toHaveText([
    home.label,
    NO_HOME,
  ]);
  await expect(field("Home").locator("option:checked")).toHaveText(NO_HOME);
  await expect(form.getByRole("group")).toHaveCount(1);
  await expect(point(1)).toHaveValue(FACT_POINT);
  await expect(text(1)).toHaveValue(drafted.answer);
  await expect(sources(1)).toHaveText([sectionWords(drafted.source)]);
  await photograph(page, A_DRAFTED_EMAIL);

  // The letter, as code writes it from the draft's one part.
  const letter = [drafted.answer, sectionLine(drafted.source)].join("\n");
  const read = reviewOf(pane);
  await review().click();
  await expect(read.letter).toHaveText(exactly(letter));
  // Nothing was changed and the letter is the one that was drafted: the
  // draft left nothing out, so no box is asked for.
  await expect(read.tick).toHaveCount(0);
  await expect(read.note).toHaveCount(0);
  await expect(read.withChanges).toHaveCount(0);
  await expect(read.asDrafted).toBeEnabled();
  expect(sent).toEqual([LETTER_READ]);

  // Finalized as drafted: one approval, and the email is replied, with
  // the letter that was read, under the manager's own label.
  await read.asDrafted.click();
  await expectReplied(pane, {
    by: labelOf(manager()),
    letter,
    association: home.association,
    cited: [drafted.source],
  });
  expect(sent).toEqual([LETTER_READ, sentFor(APPROVE)]);
  // The list, which stands on what is not finished, has let the email go,
  // and the count beside the side link is one lower.
  await expect(rowFor(page, line)).toHaveCount(0);
  await expect(rowsOf(page)).toHaveCount(began - 1);
  await expect(place(page)).toHaveAccessibleDescription(
    `${began - 1} ${NOT_FINISHED}`,
  );

  // The Audit log: the approval, and before it the reply it carried out
  // as the manager, each naming the email as a link to it.
  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  const entries = main.locator("table.audit tbody tr");
  const about = `${line.subject} · ${dayInWords(line.received_date)}`;
  for (const [at, [phrase, command, what]] of [
    [APPROVE.done, APPROVE.name, `${FINALIZE_REPLY.proposed} · ${about}`],
    [FINALIZE_REPLY.done, FINALIZE_REPLY.name, about],
  ].entries()) {
    const entry = entries.nth(at);
    const where = `entry ${at}, ${command}`;
    const cells = entry.getByRole("cell");
    await expect(cells.nth(1), where).toHaveText(actorCell(manager()));
    await expect(entry.locator(".command-phrase"), where).toHaveText(
      phrase ?? "",
    );
    await expect(entry.locator(".command-name"), where).toHaveText(
      command ?? "",
    );
    await expect(cells.nth(3), where).toHaveText(what ?? "");
    await expect(cells.nth(3).getByRole("link"), where).toHaveAttribute(
      "href",
      address,
    );
    await expect(cells.nth(4), where).toHaveText("Done");
    await expect(cells.nth(5), where).toHaveText(home.associationName);
  }
  expect(sent).toEqual([LETTER_READ, sentFor(APPROVE)]);
});

// protects=part 3: a manager changes the answer of the second drafted question on a fact and finalizes with changes, which changes that email for good: the form opens holding the draft; with the answer changed the letter read is the changed answer and the section's line; the button under it is "Finalize with changes", which sends the manager's own `finalize_owner_reply` and then the rejection of the draft's proposal; the email is replied with the changed letter, under the manager's label; and nothing of the draft still waits;
// fails_when=the form is not open or does not hold the drafted answer and its section; the letter does not hold the changed answer; the button reads "Finalize as drafted" or "Finalize the reply"; anything is sent but the letter's reading, `finalize_owner_reply` and then `reject_proposal`, each once, each answered 200, in that order; the pane does not show the green pill, "Finalized by" the manager's label, the changed letter and the section as a link; the finished email still shows a draft that waits, or a button; or the email still stands under "Not finished";
// no_claim=Chromium only, at 1440 by 960; one answer, changed by a sentence written here; that the rejection is not sent where the person's command was refused is the page tests'; the rejected proposal is read again on the Agents page by part 9.
test("a manager changes the answer of the second drafted question on a fact and finalizes with changes, and its proposal is rejected", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [line] = otherFacts();
  if (line === undefined) {
    throw new Error("no second drafted question on a fact");
  }
  const home = homeOfSender(line);
  const drafted = draftedFact(line);
  const changed = `${drafted.answer}${ADDED_SENTENCE}`;
  await signIn(page, manager());
  await openList(page);
  const pane = await openEmail(page, line);
  await expectDraft(pane, []);
  const { form, text, sources, review } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(text(1)).toHaveValue(drafted.answer);
  await expect(sources(1)).toHaveText([sectionWords(drafted.source)]);

  // The answer is changed: the letter is another, and it is finalized
  // with changes.
  await text(1).fill(changed);
  const letter = [changed, sectionLine(drafted.source)].join("\n");
  const read = reviewOf(pane);
  await review().click();
  await expect(read.letter).toHaveText(exactly(letter));
  await expect(read.asDrafted).toHaveCount(0);
  await expect(read.tick).toHaveCount(0);
  await expect(read.note).toHaveCount(0);
  await expect(read.withChanges).toBeEnabled();
  await read.withChanges.click();
  await expectReplied(pane, {
    by: labelOf(manager()),
    letter,
    association: home.association,
    cited: [drafted.source],
  });
  // The manager's own command, and then the rejection of the draft's
  // proposal, which can no longer be used.
  await expect
    .poll(() => sent)
    .toEqual([LETTER_READ, sentFor(FINALIZE_REPLY), sentFor(REJECT)]);
  await expect(rowFor(page, line)).toHaveCount(0);
});

// protects=part 4: a manager finalizes the drafted answer to the question on a payment, which changes that email for good: the form opens holding the draft, with the sender's one home chosen, since the answer cites figures of its account, and the two figures the answer states, the latest payment and its day, each with the value worked out from the world's events.jsonl for that home; the letter read is the answer and a line for each figure, with the day the figures are of; on the day the draft was made the button is "Finalize as drafted", which sends one approval, and on a later day of the database it is "Finalize with changes", under the line that says the figures were read again today; and the email is replied with that letter, under the manager's label;
// fails_when=the form is not open, or holds another home than the sender's, another point, an answer that differs by a character from "Latest payment received: {value}. Day of the latest payment: {value}." with the file's two values, or other sources than those two figures; the letter differs by a character or a line break from the answer and two lines "Source: your account for home {label}, as of {Month D, YYYY}. {text}: {value}." with the day the letter's reading sent; neither button is offered, or both; "Finalize with changes" stands without the line on the letter's day, or "Finalize as drafted" with it; anything is sent but the letter's reading and then one approval, or the letter's reading, `finalize_owner_reply` and `reject_proposal`, each answered 200; the pane does not show the green pill, "Finalized by" the manager's label and the letter that was read, or still shows a draft or a button; or the email still stands under "Not finished";
// no_claim=Chromium only, at 1440 by 960; one home of seed 1, whose books end where the gate replayed them; the day the figures are of is the database's, read from the letter's answer, so which of the two buttons is offered follows the day and is not chosen here; a run that crosses midnight of UTC between the reading and the press fails.
test("a manager finalizes the drafted answer to the question on a payment, with its two figures of the home's account", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().payment;
  const home = homeOfSender(line);
  const sheet = sheetOf(home.key);
  const figures = [sheet.latestPayment, sheet.latestPaymentDay];
  const answer = `${figures.join(". ")}.`;
  await signIn(page, manager());
  await openList(page);
  const pane = await openEmail(page, line);
  await expectDraft(pane, []);

  // The form holds the draft: the sender's home, whose figures the
  // answer cites, and the answer with its two figures.
  const { form, field, point, text, sources, review } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(field("Home").locator("option")).toHaveText([
    home.label,
    NO_HOME,
  ]);
  await expect(field("Home").locator("option:checked")).toHaveText(home.label);
  await expect(form.getByRole("group")).toHaveCount(1);
  await expect(point(1)).toHaveValue(PAYMENT_POINT);
  await expect(text(1)).toHaveValue(answer);
  await expect(sources(1)).toHaveText(figures);

  // The letter, with the day the figures are of: the database's own,
  // which the letter's reading sends.
  const answered = page.waitForResponse((response) =>
    /^\/api\/owner-emails\/[0-9a-f-]{36}\/letter$/.test(
      new URL(response.url()).pathname,
    ),
  );
  await review().click();
  const reading: { as_of: string } = await (await answered).json();
  expect(reading.as_of).toMatch(/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/);
  const asOf = dayOfALetter(reading.as_of);
  const letter = [
    answer,
    ...figures.map((figure) => figureLine(home, asOf, figure)),
  ].join("\n");
  const read = reviewOf(pane);
  await expect(read.letter).toHaveText(exactly(letter));
  await expect(read.tick).toHaveCount(0);

  // The button the page offers: "Finalize as drafted" on the day the
  // draft was made, and "Finalize with changes" once the database's day
  // has moved, since the figures were then read again.
  await expect(read.asDrafted.or(read.withChanges)).toHaveCount(1);
  const asDrafted = (await read.asDrafted.count()) === 1;
  paymentAsDrafted = asDrafted;
  if (asDrafted) {
    await expect(read.note).toHaveCount(0);
    await read.asDrafted.click();
  } else {
    await expect(read.note).toHaveText(READ_AGAIN_TODAY);
    await read.withChanges.click();
  }
  await expectReplied(pane, {
    by: labelOf(manager()),
    letter,
    association: home.association,
    cited: [],
  });
  await expect
    .poll(() => sent)
    .toEqual(
      asDrafted
        ? [LETTER_READ, sentFor(APPROVE)]
        : [LETTER_READ, sentFor(FINALIZE_REPLY), sentFor(REJECT)],
    );
  await expect(rowFor(page, line)).toHaveCount(0);
});

// protects=part 5: a manager finishes the reply to the owner of two homes, which changes that email for good: the draft holds one answer, to the question on a fact, leaves what is owed open, under its heading, and names no home, since code does not say which of two homes an email is about; unchanged, the letter can be finalized as drafted only once the box is ticked, since the draft left a point out; with a home chosen and an answer added that cites the figure Amount owed of that home, with the value worked out from the world's events.jsonl, the letter read is both answers with their sources, and "Finalize with changes" sends the manager's own command and then the rejection of the draft's proposal;
// fails_when=the pane does not say to choose the home, or the draft does not hold "Left for you to answer" with the one point "What is owed on the account"; the form is not open, or holds another association than that of the two homes, a home, other homes than the two and "No home", another point, an answer that differs from the kind and the quoted sentence, or another source than that section; a figure is offered before a home is chosen; unchanged, the letter is not the one answer and its section's line, the box "Finalize without what the draft left out" is missing or ticked, or "Finalize as drafted" can be pressed before it is ticked; Back loses the answer; a second answer cannot be added, or its figures are not that home's six; the letter differs by a character or a line break from the two answers, the section's line and "Source: your account for home {label}, as of {Month D, YYYY}. Amount owed: {value}."; the button reads "Finalize as drafted"; anything is sent but the letter's reading twice, `finalize_owner_reply` and then `reject_proposal`, each answered 200; the pane does not show the green pill, "Finalized by" the manager's label, the letter and the section as a link, or still shows a draft or a button; or the email still stands under "Not finished";
// no_claim=Chromium only, at 1440 by 960; the two homes of one owner of seed 1, the last of them by label chosen; that the box unlocks the button is the page tests', which press it: here the unchanged draft is read and left; the second answer's words are written here and are not read by the command.
test("a manager chooses a home for the owner of two homes, adds an answer with the figure Amount owed, and finalizes with changes", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().severalHomes;
  const homes = senderOf(line.sender).homes;
  const [first] = homes;
  const last = homes.at(-1);
  if (first === undefined || last === undefined || homes.length < 2) {
    throw new Error("the owner of several homes owns fewer than two");
  }
  const drafted = draftedFact(line);
  const sheet = sheetOf(last.key);
  await signIn(page, manager());
  await openList(page);
  const pane = await openEmail(page, line);
  await expect(pane.locator("p.owner-email-record-more")).toHaveText(
    CHOOSE_THE_HOME,
  );

  // The draft: one answer, one point left open, and no home.
  await expectDraft(pane, [OWED_LEFT_OPEN]);
  const { form, field, answer, point, text, sources, review } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(field("Association").locator("option:checked")).toHaveText(
    first.associationName,
  );
  await expect(field("Home").locator("option")).toHaveText([
    ...homes.map((home) => home.label),
    NO_HOME,
  ]);
  await expect(field("Home")).toHaveValue("");
  await expect(field("Home").locator("option:checked")).toHaveText(NO_HOME);
  await expect(form.getByRole("group")).toHaveCount(1);
  await expect(point(1)).toHaveValue(FACT_POINT);
  await expect(text(1)).toHaveValue(drafted.answer);
  await expect(sources(1)).toHaveText([sectionWords(drafted.source)]);
  const figure = form.getByRole("button", { name: ADD_A_FIGURE, exact: true });
  await expect(figure).toHaveCount(0);

  // Unchanged, the letter is the one that was drafted, and it answers
  // less than the email asked: it is finalized as drafted only once the
  // box is ticked. It is read here and left.
  const read = reviewOf(pane);
  await review().click();
  await expect(read.letter).toHaveText(
    exactly([drafted.answer, sectionLine(drafted.source)].join("\n")),
  );
  await expect(read.tick).not.toBeChecked();
  await expect(read.asDrafted).toBeDisabled();
  await expect(read.withChanges).toHaveCount(0);
  await read.back.click();
  await expect(read.review).toHaveCount(0);
  await expect(text(1)).toHaveValue(drafted.answer);

  // A home is chosen, and an answer is added that cites what is owed on
  // that home's account.
  await field("Home").selectOption({ label: last.label });
  await form
    .getByRole("button", { name: "Add another answer", exact: true })
    .click();
  await expect(form.getByRole("group")).toHaveCount(2);
  await text(2).fill(OWED_ANSWER);
  await answer(2)
    .getByRole("button", { name: ADD_A_FIGURE, exact: true })
    .click();
  const listed = answer(2).locator("ul.owner-email-figure-list > li");
  await expect(listed.locator(".owner-email-figure")).toHaveText(sheet.lines);
  await listed
    .filter({
      has: page.locator(".owner-email-figure", {
        hasText: exactly(sheet.owed),
      }),
    })
    .getByRole("button", { name: "Add this figure", exact: true })
    .click();
  await expect(sources(2)).toHaveText([sheet.owed]);

  // The letter: both answers, each with what it rests on, and the day
  // the figure is of, which the letter's reading sends.
  const answered = page.waitForResponse((response) =>
    /^\/api\/owner-emails\/[0-9a-f-]{36}\/letter$/.test(
      new URL(response.url()).pathname,
    ),
  );
  await review().click();
  const reading: { as_of: string } = await (await answered).json();
  const letter = [
    [drafted.answer, sectionLine(drafted.source)].join("\n"),
    [
      OWED_ANSWER,
      figureLine(last, dayOfALetter(reading.as_of), sheet.owed),
    ].join("\n"),
  ].join("\n\n");
  await expect(read.letter).toHaveText(exactly(letter));
  await expect(read.asDrafted).toHaveCount(0);
  await expect(read.tick).toHaveCount(0);
  await expect(read.withChanges).toBeEnabled();
  await read.withChanges.click();
  await expectReplied(pane, {
    by: labelOf(manager()),
    letter,
    association: last.association,
    cited: [drafted.source],
  });
  await expect
    .poll(() => sent)
    .toEqual([
      LETTER_READ,
      LETTER_READ,
      sentFor(FINALIZE_REPLY),
      sentFor(REJECT),
    ]);
  await expect(rowFor(page, line)).toHaveCount(0);
});

// protects=part 6: the broken light needs a person, and a manager sets it aside, which changes that email for good: its row reads "Needs a person"; its pane shows the pill and why, in code's own words, "the reply held no answer", and no point left open and no part that was not used; "Write a reply" opens the form empty, with the sender's home chosen as for any email and no answer typed; and the email is set aside by the first piece's own command alone, since no proposal was made for it;
// fails_when=the pane lacks the amber pill "Needs a person" or the reason, shows the line "Drafted by", a point left open or a part that was not used; the two buttons are not offered; the form opens holding an answer, a point or a source, or without the sender's association and home chosen; Cancel does not close it; the form that sets aside does not offer the five reasons; anything is sent but one `set_owner_email_aside`, answered 200; the pane does not show the grey pill, the reason in words and "Set aside by" the manager's label, or still shows a draft or a button; or the email still stands under "Not finished";
// no_claim=Chromium only, at 1440 by 960; one email of seed 1; one reason of the five; that the stored reason holds no character of the email is the server's test.
test("the broken light needs a person, its form opens empty, and a manager sets it aside", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().brokenLight;
  const home = homeOfSender(line);
  await signIn(page, manager());
  await openList(page);
  await expect(rowFor(page, line).locator("td:nth-child(4) .pill")).toHaveText(
    NEEDS_A_PERSON,
  );
  const pane = await openEmail(page, line);

  // It needs a person: the pill, and why, in code's own words.
  const draft = pane.locator(".owner-reply-draft");
  await expect(draft.locator("p.pill")).toHaveText(NEEDS_A_PERSON);
  await expect(draft.locator("p.pill")).toHaveClass(/\bamber\b/);
  await expect(draft.locator("p.owner-email-draft-reason")).toHaveText(
    NO_ANSWER,
  );
  await expect(draft.locator("p.owner-email-draft-by")).toHaveCount(0);
  await expect(draft.locator("ul")).toHaveCount(0);

  // The form opens empty, as for a new email: the sender's home is
  // chosen, and nothing is typed.
  const write = pane.getByRole("button", { name: WRITE_A_REPLY, exact: true });
  const aside = pane.getByRole("button", { name: SET_ASIDE, exact: true });
  await expect(aside).toBeVisible();
  await write.click();
  const { form, field, point, text, sources } = formOf(pane);
  await expect(field("Association").locator("option:checked")).toHaveText(
    home.associationName,
  );
  await expect(field("Home").locator("option:checked")).toHaveText(home.label);
  await expect(form.getByRole("group")).toHaveCount(1);
  await expect(point(1)).toHaveValue("");
  await expect(text(1)).toHaveValue("");
  await expect(sources(1)).toHaveCount(0);
  await form.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(form).toHaveCount(0);

  // Set aside: the first piece's own command, and nothing else.
  await aside.click();
  const asideForm = pane.locator("form.owner-email-aside-form");
  const reason = asideForm.getByRole("combobox", {
    name: "Reason",
    exact: true,
  });
  await expect(reason.locator("option")).toHaveText(Object.values(REASON));
  await reason.selectOption({ label: REASON.answered_another_way });
  await asideForm.getByRole("button", { name: SET_ASIDE, exact: true }).click();
  await expectSetAside(pane, {
    by: labelOf(manager()),
    reason: REASON.answered_another_way,
    note: null,
  });
  expect(sent).toEqual([sentFor(SET_EMAIL_ASIDE)]);
  await expect(rowFor(page, line)).toHaveCount(0);
});

// protects=part 7: a manager sets a drafted email aside, the third drafted question on a fact, which changes that email for good: its form stands open holding the draft and offers "Set aside" in the place of "Cancel"; the form that sets aside stands in the reply's place; setting aside sends the first piece's own command and then the rejection of the draft's proposal, with a reason of the page's; the email reads "Set aside" with the reason and the note, under the manager's label, and nothing of the draft still waits; and the run of that draft on the Agents page reads "Set aside", with its proposal rejected by the manager and the email set aside by the manager;
// fails_when=the form is not open or does not hold the drafted answer; "Set aside" is not offered in the form; the form that sets aside does not open with the reply's form out of sight; anything is sent but `set_owner_email_aside` and then `reject_proposal`, each once, each answered 200, in that order; the pane does not show the grey pill, "Other", the note and "Set aside by" the manager's label, or still shows a draft or a button; the email still stands under "Not finished"; the Agents page lists no run of the agent for that email, named by its subject and day, or the run does not read "Set aside"; the run's own page does not hold five steps in the order of the tasks; the count of sections is not the association's sections in force by the world's two documents files; the step of the account does not say that no figures were sent; the step of the draft does not count one answer, none not usable and none left open; the proposal's step does not read "Rejected by" the manager with a day; or the last step does not read "Set aside by" the manager with a day;
// no_claim=Chromium only, at 1440 by 960; an association with no books at the gate, so that no figure was sent for this email; the day a person decided is the day the test ran, and is held only to be a day in words; the steps' colours are not held.
test("a manager sets a drafted email aside, and its proposal is rejected", async ({
  page,
}) => {
  const sent = watchSent(page);
  const [, line] = otherFacts();
  if (line === undefined) {
    throw new Error("no third drafted question on a fact");
  }
  const home = homeOfSender(line);
  const drafted = draftedFact(line);
  await signIn(page, manager());
  const main = page.getByRole("main");
  await openList(page);
  const pane = await openEmail(page, line);
  await expectDraft(pane, []);
  const { form, text } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(text(1)).toHaveValue(drafted.answer);

  // "Set aside", in the form: the form that sets the email aside stands
  // in the reply's place.
  await expect(
    form.getByRole("button", { name: "Cancel", exact: true }),
  ).toHaveCount(0);
  await form.getByRole("button", { name: SET_ASIDE, exact: true }).click();
  const asideForm = pane.locator("form.owner-email-aside-form");
  await expect(asideForm).toBeVisible();
  await expect(form).toBeHidden();
  await asideForm
    .getByRole("combobox", { name: "Reason", exact: true })
    .selectOption({ label: REASON.other });
  await asideForm
    .getByRole("textbox", { name: "Note", exact: true })
    .fill(NOTE);
  await asideForm.getByRole("button", { name: SET_ASIDE, exact: true }).click();
  await expectSetAside(pane, {
    by: labelOf(manager()),
    reason: REASON.other,
    note: NOTE,
  });
  // The first piece's own command, and then the rejection of the draft's
  // proposal, which can no longer be used.
  await expect
    .poll(() => sent)
    .toEqual([sentFor(SET_EMAIL_ASIDE), sentFor(REJECT)]);
  await expect(rowFor(page, line)).toHaveCount(0);

  // The run of that draft: the email is set aside, and its proposal was
  // rejected.
  const by = inPattern(labelOf(manager()));
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  const run = runOf(page, line);
  await expect(run).toHaveCount(1);
  await expect(run.locator("td").nth(2)).toHaveText(SET_ASIDE);
  await run.locator("a.row-link").click();
  await expect(page).toHaveURL(/\/agents\/owner-reply-draft:[0-9a-f-]{36}$/);
  const steps = main.locator("table.run-steps tbody tr");
  await expect(steps).toHaveCount(TASKS.length);
  for (const [at, task] of TASKS.entries()) {
    await expect(steps.nth(at).locator(".step-task")).toContainText(task);
  }
  const result = (at: number) => steps.nth(at).locator(".step-result");
  // No books at the gate for this association: no figure was sent.
  await expect(result(0)).toHaveText(
    `${sectionsInForce(home.association)} sections · ${home.associationName}`,
  );
  await expect(result(1)).toHaveText("No figures were sent");
  await expect(result(2)).toHaveText(
    "1 answer drafted · 0 answers not usable · 0 points left open",
  );
  await expect(result(3)).toHaveText(
    new RegExp(`^Rejected by ${by} on ${SOME_DAY}$`),
  );
  await expect(result(4)).toHaveText(
    new RegExp(`^Set aside by ${by} on ${SOME_DAY}$`),
  );
  expect(sent).toEqual([sentFor(SET_EMAIL_ASIDE), sentFor(REJECT)]);
});

// protects=part 8: an email from an address on no owner's record is to answer, and its pane says that the agent drafts no reply to it: it reads "On no owner's record", says that a reply to it can hold no figure of an account, and under that one line more, that a person chooses the association; it shows no draft, and offers its two buttons as any new email;
// fails_when=the row does not read "To answer"; the pane does not read "On no owner's record"; the line "The agent drafts no reply to this address: a person chooses the association." is missing, stands twice or reads otherwise; the pane shows a draft; "Write a reply" or "Set aside" is not offered; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; one of the two emails of the world the agent passes over, the one whose address is on no record; the line for homes of more than one association and the one for a level that is off are the page tests'. It sends nothing.
test("an email from an address on no owner's record says that the agent drafts no reply to it", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = choose().noRecord;
  expect(recordOf(line)).toBe("On no owner's record");
  await signIn(page, manager());
  await openList(page);
  await expect(rowFor(page, line).locator("td:nth-child(4) .pill")).toHaveText(
    TO_ANSWER,
  );
  const pane = await openEmail(page, line);
  await expect(pane.locator("p.owner-email-agent-drafts")).toHaveText(
    NO_DRAFT_FOR_THIS_ADDRESS,
  );
  await expect(pane.locator(".owner-reply-draft")).toHaveCount(0);
  await expect(
    pane.getByRole("button", { name: WRITE_A_REPLY, exact: true }),
  ).toBeVisible();
  await expect(
    pane.getByRole("button", { name: SET_ASIDE, exact: true }),
  ).toBeVisible();

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 9 and criterion 17 as a browser shows it: the Agents page shows the Owner reply agent's card, the sixth of eight, with what became of its eight drafts once this file has decided five of the seven proposals and set the email that needed a person aside: two still to decide; those carried out as proposed and those carried out after a change, four between them, the question on a payment among the first on the day it was drafted and among the second on a later day; one rejected; one that needed a person, then set aside; with the card's line and its note, and no rate; it lists a run for each of the eight drafts, named by its email's subject and day, each with its email's status; and the run of the draft part 2 finalized has an address of its own, names its email as a link to it, reads "Replied", and holds its five steps and a trail with the agent's proposal, the record of the draft and the manager's approval;
// fails_when=the page does not hold eight cards with the Owner reply agent's the sixth; the card's seven rows are not the seven labels in their order with those counts; its line or its note reads otherwise; the card holds a pill, a percentage or a rate; the runs of the agent are not eight; a run is not named by its email's subject and day, or does not read "Replied" for the four emails this file replied to, "Set aside" for the two it set aside and "To decide" for the two that still wait; the photograph of the page cannot be written; the run of the first drafted question does not open at an address of its own with the agent's name, the email's subject as a link to the email's own address and the green pill "Replied"; its steps are not the five tasks in their order; the count of sections is not the association's sections in force by the world's two documents files; the step of the account does not name the sender's home; the step of the draft does not count one answer, none not usable and none left open; the proposal's step does not read "Approved by" the manager with a day, or the last "Replied by" the manager with a day; the trail lacks the agent's proposal, the record of the draft or the approval, or holds no entry of the manager's or none of the agent's; or the page sends anything;
// no_claim=Chromium only, at 1440 by 960; the counts are what the script and this file's parts before it leave, so it rests on them; the day a person decided is the day the test ran, and is held only to be a day in words; the order of the runs and of a trail's entries is not held; what the list's column Detail says of a run is not held; that the card asks the database a fixed number of times is the server's test.
test("the Agents page shows the Owner reply agent's card, the sixth, with what became of its drafts, and a run with its steps and its trail", async ({
  page,
}) => {
  const sent = watchSent(page);
  const chosen = choose();
  const others = otherFacts();
  const line = only(
    chosen.facts.filter((one) => one.key === followedFromWork),
    "drafted questions on a fact that part 2 followed",
  );
  const [changed, putAside] = others;
  if (
    changed === undefined ||
    putAside === undefined ||
    paymentAsDrafted === undefined
  ) {
    throw new Error("the parts before this one have not run");
  }
  const stillWaits = others.slice(2);
  const home = homeOfSender(line);
  const by = inPattern(labelOf(manager()));
  await signIn(page, manager());
  const main = page.getByRole("main");
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();

  // Eight cards, and the Owner reply agent's is the sixth.
  const cards = main.locator("section.agent-card");
  await expect(cards).toHaveCount(8);
  await expect(cards.nth(5).locator("h3")).toHaveText(AGENT);
  const card = main.getByRole("region", { name: AGENT, exact: true });
  await expect(card).toHaveCount(1);
  await expect(card.locator("p.agent-card-line")).toHaveText(CARD_LINE);
  await expect(card.locator("p.agent-card-note")).toHaveText(CARD_NOTE);
  const counts = card.locator("dl > div");
  await expect(counts).toHaveCount(CARD_LABELS.length);
  const held: [string, string][] = [];
  for (let at = 0; at < CARD_LABELS.length; at += 1) {
    held.push([
      (await counts.nth(at).locator("dt").textContent()) ?? "",
      (await counts.nth(at).locator("dd").textContent()) ?? "",
    ]);
  }
  // What became of the seven proposals: part 2 approved one; parts 3 and
  // 5 finalized with changes; part 4 approved its own on the day it was
  // drafted, and finalized with changes on a later day; part 7 rejected
  // one whose email it set aside; and two still wait. And the one draft
  // that needed a person, whose email part 6 set aside.
  const asProposed = paymentAsDrafted ? 2 : 1;
  expect(held).toEqual(
    [stillWaits.length, asProposed, 4 - asProposed, 1, 1, 0, 1].map(
      (count, at) => [CARD_LABELS[at], String(count)],
    ),
  );
  expect(stillWaits).toHaveLength(2);
  // The last two rows stand set in under the fifth.
  await expect(card.locator("dl > div.part")).toHaveCount(2);
  // No rate, no percentage, no score and no pill.
  const words = ((await card.textContent()) ?? "").toLowerCase();
  expect(words).not.toContain("%");
  expect(words).not.toContain("rate");
  expect(words).not.toContain("score");
  expect(words).not.toContain("accuracy");
  await expect(card.locator(".pill")).toHaveCount(0);

  // The runs of the agent: one for each draft, each with its email's
  // status.
  const wanted: [EmailLine, string][] = [
    [line, REPLIED],
    [changed, REPLIED],
    [chosen.payment, REPLIED],
    [chosen.severalHomes, REPLIED],
    [putAside, SET_ASIDE],
    [chosen.brokenLight, SET_ASIDE],
    ...stillWaits.map((one): [EmailLine, string] => [one, TO_DECIDE]),
  ];
  await expect(runsOf(page)).toHaveCount(wanted.length);
  expect(wanted).toHaveLength(8);
  for (const [one, state] of wanted) {
    const run = runOf(page, one);
    const where = `the run of ${one.key}`;
    await expect(run, where).toHaveCount(1);
    await expect(run.locator("td").nth(2), where).toHaveText(state);
  }
  await expectNoSidewaysScroll(page, WIDE, "the agents");
  await photograph(page, THE_AGENTS_CARD);

  // The run of the draft part 2 finalized, at its own address: its email
  // as a link to it, its state, its five steps and its trail.
  await runOf(page, line).locator("a.row-link").click();
  await expect(page).toHaveURL(/\/agents\/owner-reply-draft:[0-9a-f-]{36}$/);
  await expect(heading(page, AGENT, 2)).toBeVisible();
  await expect(main.locator("section.agent-card")).toHaveCount(0);
  const trigger = main.locator(".run-trigger");
  await expect(
    trigger.getByRole("link", { name: line.subject, exact: true }),
  ).toHaveAttribute("href", /^\/owner-emails\/[0-9a-f-]{36}$/);
  await expect(main.locator("p.pill")).toHaveText(REPLIED);
  await expect(main.locator("p.pill")).toHaveClass(/\bgreen\b/);
  const steps = main.locator("table.run-steps tbody tr");
  await expect(steps).toHaveCount(TASKS.length);
  for (const [at, task] of TASKS.entries()) {
    await expect(steps.nth(at).locator(".step-task")).toContainText(task);
  }
  const result = (at: number) => steps.nth(at).locator(".step-result");
  await expect(result(0)).toHaveText(
    `${sectionsInForce(home.association)} sections · ${home.associationName}`,
  );
  // The six figures of the sender's one home were sent, though the
  // answer cites a section alone.
  await expect(result(1)).toHaveText(`The six figures of home ${home.label}`);
  await expect(result(2)).toHaveText(
    "1 answer drafted · 0 answers not usable · 0 points left open",
  );
  await expect(result(3)).toHaveText(
    new RegExp(`^Approved by ${by} on ${SOME_DAY}$`),
  );
  await expect(result(4)).toHaveText(
    new RegExp(`^Replied by ${by} on ${SOME_DAY}$`),
  );
  // Its trail: the agent's proposal, the record of the draft, and the
  // manager's approval.
  const trail = await cellsOf(main.locator("table.audit"));
  const said = trail.map((cells) => `${cells[2]} | ${cells[3]}`);
  expect(said).toContain(`${FINALIZE_REPLY.proposed} | Proposed`);
  expect(said).toContain("Recorded a drafted reply to an owner | Done");
  expect(said).toContain(`${APPROVE.done} | Done`);
  expect(
    trail.filter((cells) => cells[1] === labelOf(manager())).length,
  ).toBeGreaterThanOrEqual(1);
  expect(
    trail.filter((cells) => cells[1] === AGENT).length,
  ).toBeGreaterThanOrEqual(1);

  // This test sends nothing.
  expect(sent).toEqual([]);
});

// protects=part 10 and look rules 6 and 13: on a telephone a person can read the list and a drafted email with its form: at 390 by 844 nothing moves the page sideways with the list alone and with a drafted email open, its draft and its form holding the drafted answer; the table scrolls inside its card; and the open email stands before the list;
// fails_when=at 390 by 844 the document is wider than the window with the list or with the drafted email open; the table's card does not scroll sideways or is wider than the window; the open email's pane does not end above the list; the draft or the form with the drafted answer is not there; or the page sends anything;
// no_claim=Chromium only; one size of window; the last drafted question on a fact, which no part of this file decides; what the page says there is held by the parts before, at 1440 by 960; no photograph is taken at this size. It sends nothing.
test("at 390 by 844 the list and a drafted email with its form move nothing sideways", async ({
  page,
}) => {
  const sent = watchSent(page);
  const line = otherFacts().at(-1);
  if (line === undefined) {
    throw new Error("no drafted question on a fact still waits");
  }
  const drafted = draftedFact(line);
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

  // A drafted email, opened: it stands before the list, with its draft
  // and its form.
  await expect(rowFor(page, line).locator("td:nth-child(4) .pill")).toHaveText(
    TO_DECIDE,
  );
  const pane = await openEmail(page, line);
  await expectDraft(pane, []);
  const { form, text, sources } = formOf(pane);
  await expect(form).toBeVisible();
  await expect(text(1)).toHaveValue(drafted.answer);
  await expect(sources(1)).toHaveText([sectionWords(drafted.source)]);
  const [open, list] = [
    await pane.boundingBox(),
    await main.locator(".owner-email-list").boundingBox(),
  ];
  expect((open?.y ?? 0) + (open?.height ?? 0)).toBeLessThanOrEqual(
    list?.y ?? 0,
  );
  await expectNoSidewaysScroll(page, TELEPHONE, "a drafted email");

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
