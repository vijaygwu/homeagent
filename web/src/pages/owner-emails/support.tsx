// What the tests of the Owner emails page share: a made-up company's
// senders, emails and replies, the page drawn at its two routes with the
// address beside it, and the answers a stubbed server gives. It is no test
// and no part of the page.
//
// Every name, address and text here is made up for this project.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect } from "vitest";
import { queryClient, type StaffUser } from "../../api/client";
import { SESSION_KEY } from "../../session";
import { WAITING_KEY } from "../../shell/waiting";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import { OwnerEmails } from "./OwnerEmails";
import type {
  Detail,
  Draft,
  DraftProposal,
  Handling,
  Hit,
  HomeSheet,
  Reply,
  ReplyPart,
  Row,
  Sender,
  SenderHome,
  Status,
} from "./reading";

export type Role = StaffUser["role"];
export type Stubs = Parameters<typeof stubFetch>[0];

export const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
/** The three roles the page offers its buttons. */
export const ACTING: Role[] = ["admin", "manager", "accountant"];

export const ABBOTT = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Abbott Townhomes",
};
export const BIRCH = {
  id: "01960000-0000-7000-8000-0000000000a2",
  name: "Birch Hollow Condominiums",
};
export const CEDAR = {
  id: "01960000-0000-7000-8000-0000000000a3",
  name: "Cedar Ridge Homes",
};
/** The company's associations, as `GET /api/associations` gives them. */
export const ASSOCIATIONS = [ABBOTT, BIRCH, CEDAR].map((association) => ({
  ...association,
  kind: "hoa" as const,
  state: "TX",
  unit_count: 40,
}));

export const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000c1";
export const SECOND_DOCUMENT_ID = "01960000-0000-7000-8000-0000000000c2";

/** A home of an association, with an id made of `number`. */
export function home(
  number: number,
  label: string,
  association: { id: string; name: string } = ABBOTT,
): SenderHome {
  return {
    unit_id: `01960000-0000-7000-8000-0000000000b${number}`,
    unit_label: label,
    association_id: association.id,
    association_name: association.name,
  };
}

export const HOME_101 = home(1, "101");
export const HOME_204 = home(2, "204");
export const HOME_12B = home(3, "12B", BIRCH);

// The four standings, each for an address on one person's record, and the
// three that an address on two people's records can have.
export const OWNER_OF_ONE: Sender = {
  standing: "owner_of_one",
  name: "Imogen Vale",
  people: 1,
  homes: [HOME_101],
};
/** Two homes of one association. */
export const OWNER_OF_TWO_HERE: Sender = {
  standing: "owner_of_several",
  name: "Tobias Renner",
  people: 1,
  homes: [HOME_101, HOME_204],
};
/** Two homes, each of another association. */
export const OWNER_OF_SEVERAL: Sender = {
  standing: "owner_of_several",
  name: "Tobias Renner",
  people: 1,
  homes: [HOME_204, HOME_12B],
};
export const OWNS_NO_HOME: Sender = {
  standing: "owns_no_home",
  name: "Petra Lindqvist",
  people: 1,
  homes: [],
};
export const UNKNOWN: Sender = {
  standing: "unknown",
  name: null,
  people: 0,
  homes: [],
};
export const TWO_OWN_ONE: Sender = {
  standing: "owner_of_one",
  name: null,
  people: 2,
  homes: [home(4, "305")],
};
export const TWO_OWN_SEVERAL: Sender = {
  standing: "owner_of_several",
  name: null,
  people: 2,
  homes: [HOME_101, HOME_204, HOME_12B],
};
export const TWO_OWN_NONE: Sender = {
  standing: "owns_no_home",
  name: null,
  people: 2,
  homes: [],
};

/** Each of the seven, with the sentence the spec gives it. */
export const RECORD_SENTENCES: [string, Sender, string][] = [
  [
    "one person, one home",
    OWNER_OF_ONE,
    "On the record of Imogen Vale, owner of home 101, Abbott Townhomes",
  ],
  [
    "one person, several homes",
    OWNER_OF_SEVERAL,
    "On the record of Tobias Renner, owner of 2 homes",
  ],
  [
    "one person, no home",
    OWNS_NO_HOME,
    "On the record of Petra Lindqvist, who owns no home today",
  ],
  ["no record", UNKNOWN, "On no owner's record"],
  [
    "two people, one home",
    TWO_OWN_ONE,
    "On the records of 2 people, who own home 305, Abbott Townhomes",
  ],
  [
    "two people, several homes",
    TWO_OWN_SEVERAL,
    "On the records of 2 people, who own 3 homes",
  ],
  [
    "two people, no home",
    TWO_OWN_NONE,
    "On the records of 2 people, who own no home today",
  ],
];

/** A staff member with `role`, each with an id of their own. */
export function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    label: `${role}${number}@alder.example.com`,
    role,
  };
}

/** A row of the list, with an id made of `number`. */
export function row(
  number: number,
  status: Status = "new",
  given: Partial<Row> = {},
): Row {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2025-03-05",
    from_address: "Imogen Vale <imogen.vale@example.com>",
    subject: "A second dog",
    status,
    sender: OWNER_OF_ONE,
    ...given,
  };
}

export const LETTER =
  'In the rules: "An owner may keep two pets."\nSource: Rules of Abbott Townhomes, section 7.2, Pets: Number.';
export const LETTER_SHA256 = "ab".repeat(32);

/** A finalized reply of one part that cites one section. */
export function reply(given: Partial<Reply> = {}): Reply {
  return {
    id: "01960000-0000-7000-8000-0000000000d1",
    association_id: ABBOTT.id,
    association_name: ABBOTT.name,
    unit_id: null,
    unit_label: null,
    as_of: "2025-03-12",
    parts: [
      {
        point: "Pets",
        answer: 'In the rules: "An owner may keep two pets."',
        sources: [
          {
            kind: "section",
            document_id: DOCUMENT_ID,
            section: "7.2",
            title: "Rules of Abbott Townhomes",
            heading: "Pets: Number",
          },
        ],
      },
    ],
    letter: LETTER,
    letter_sha256: LETTER_SHA256,
    finalized_by: "Dana Whitcombe",
    finalized_at: "2026-11-27T01:30:00.000000Z",
    ...given,
  };
}

/** What finished an email that was set aside. */
export function setAside(given: Partial<Handling> = {}): Handling {
  return {
    kind: "set_aside",
    reason: "no_reply_needed",
    note: null,
    by: "Dana Whitcombe",
    at: "2026-11-27T01:30:00.000000Z",
    ...given,
  };
}

/** One email as its own reading gives it: a row with its text and, by its
 * status, its reply and what finished it. It holds no draft of the Owner
 * reply agent and nothing that stands in the way of one, unless a test
 * gives them. */
export function detail(of: Row, given: Partial<Detail> = {}): Detail {
  return {
    ...of,
    body: "May I keep a second dog?\n\nImogen Vale",
    reply: of.status === "replied" ? reply() : null,
    handling:
      of.status === "set_aside"
        ? setAside()
        : of.status === "replied"
          ? setAside({ kind: "replied", reason: null })
          : null,
    draft: null,
    agent_drafts: null,
    ...given,
  };
}

/** A home's sheet: the six figures, as of a day. */
export function sheet(of: SenderHome = HOME_101): HomeSheet {
  return {
    unit_id: of.unit_id,
    unit_label: of.unit_label,
    as_of: "2025-03-12",
    figures: [
      { name: "owed", text: "Amount owed", value: "$125.00" },
      { name: "paid_ahead", text: "Amount paid ahead", value: "$0.00" },
      {
        name: "latest_payment",
        text: "Latest payment received",
        value: "$310.00",
      },
      {
        name: "latest_payment_day",
        text: "Day of the latest payment",
        value: "February 3, 2025",
      },
      { name: "latest_charge", text: "Latest charge", value: "$310.00" },
      {
        name: "latest_charge_day",
        text: "Day the latest charge was due",
        value: "March 1, 2025",
      },
    ],
  };
}

export const LIST_PATH = "/api/owner-emails";
export const LIST = `GET ${LIST_PATH}`;
export const ASSOCIATIONS_ROUTE = "GET /api/associations";
export const RECEIVE_PATH = "/api/commands/receive_owner_email";
export const FINALIZE_PATH = "/api/commands/finalize_owner_reply";
export const SET_ASIDE_PATH = "/api/commands/set_owner_email_aside";
export const RECEIVE = `POST ${RECEIVE_PATH}`;
export const FINALIZE = `POST ${FINALIZE_PATH}`;
export const SET_ASIDE = `POST ${SET_ASIDE_PATH}`;

/** The route of one email's reading. */
export function detailOf(of: Row | string): string {
  return `GET ${LIST_PATH}/${typeof of === "string" ? of : of.id}`;
}

export function letterPathOf(of: Row): string {
  return `${LIST_PATH}/${of.id}/letter`;
}

/** The route of the letter's reading, which is sent as a POST. */
export function letterOf(of: Row): string {
  return `POST ${letterPathOf(of)}`;
}

/** The route of a home's sheet for an email's sender. */
export function sheetOf(of: Row): string {
  return `GET ${LIST_PATH}/${of.id}/home-sheet`;
}

/** The route of the documents' own search for an association. */
export function searchOf(association = ABBOTT): string {
  return `GET /api/associations/${association.id}/document-search`;
}

export function page(items: Row[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** A stubbed fetch that also answers what the page and the reply's form
 * ask where a test names nothing for it: an empty list, and the company's
 * three associations. */
export function stub(routes: Stubs) {
  return stubFetch({
    [LIST]: () => json(200, page([])),
    [ASSOCIATIONS_ROUTE]: () =>
      json(200, { items: ASSOCIATIONS, next_cursor: null }),
    ...routes,
  });
}

/** Where the router is, as text, so that a test can read the address. */
function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

/** The address the page stands at. */
export function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

/**
 * The page at both of its routes, as a signed-in person sees it, with the
 * address beside it: the session the app holds is set, to `user`, or to
 * nobody for null.
 */
export function renderPage(user: StaffUser | null, path = "/owner-emails") {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/owner-emails" element={<OwnerEmails />} />
        <Route path="/owner-emails/:emailId" element={<OwnerEmails />} />
      </Routes>
      <Address />
    </>,
  );
}

/** The page with one email open beside the list, once its subject is
 * there. */
export async function open(
  user: StaffUser | null,
  of: Row,
  subject = of.subject === "" ? "(no subject)" : of.subject,
) {
  const view = renderPage(user, `/owner-emails/${of.id}`);
  await screen.findByRole("heading", { name: subject, level: 2 });
  return view;
}

/** The pane of the open email. */
export function pane(): HTMLElement {
  const element = document.querySelector<HTMLElement>(".owner-email-pane");
  if (!element) {
    throw new Error("no email is open");
  }
  return element;
}

/** The text of every button of the pane, in order. */
export function paneButtons(): string[] {
  return Array.from(pane().querySelectorAll("button")).map(
    (button) => button.textContent ?? "",
  );
}

export type Sent = {
  idempotency_key: string;
  payload: Record<string, unknown>;
};

/** The body of every POST made to `path` so far, in order. */
export function sentTo<Body = Sent>(
  calls: Request[],
  path: string,
): Promise<Body[]> {
  return Promise.all(
    calls
      .filter(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === path,
      )
      .map((request) => request.clone().json() as Promise<Body>),
  );
}

export function executed(result: unknown) {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000f9",
    result,
  });
}

/** A command's refusal: its status, its code and, where it names a part
 * and a source, its detail; a bare code's detail is the code's own. */
export function refusal(status: number, error_code: string, detail?: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code,
    detail: detail ?? error_code,
    audit_id: "01960000-0000-7000-8000-0000000000f9",
  });
}

export function noAnswer(): never {
  throw new TypeError("Failed to fetch");
}

// --- The reply's form ---------------------------------------------------------

/** Three sections the documents' search finds in Abbott's documents: one
 * in force, one an amendment has replaced, and one of another document. */
export const PETS: Hit = {
  document_id: DOCUMENT_ID,
  kind: "rules",
  number: "7.2",
  title: "Rules of Abbott Townhomes",
  heading: "Pets: Number",
  replaced: false,
  snippet: "An owner may keep [[two]] pets.",
};
export const OLD_PETS: Hit = {
  document_id: DOCUMENT_ID,
  kind: "rules",
  number: "7.1",
  title: "Rules of Abbott Townhomes",
  heading: "Pets: Kinds",
  replaced: true,
  snippet: "Only household [[pets]] may be kept.",
};
export const FEES: Hit = {
  document_id: SECOND_DOCUMENT_ID,
  kind: "declaration",
  number: "4.1",
  title: "Declaration of Abbott Townhomes",
  heading: "Late Fees",
  replaced: false,
  snippet: "A late fee is charged on [[pets]] of no kind.",
};
/** What the reply's form lists a section it holds as. */
export const PETS_WORDS =
  "Rules of Abbott Townhomes, section 7.2, Pets: Number";
export const FEES_WORDS =
  "Declaration of Abbott Townhomes, section 4.1, Late Fees";

/** The reply's form, which stands in the pane while it is open. */
export function replyForm(): HTMLElement {
  const form = pane().querySelector<HTMLElement>("form.owner-email-reply-form");
  if (!form) {
    throw new Error("the reply's form is not open");
  }
  return form;
}

/** The page with an email open and its reply's form open in the pane. */
export async function openReply(user: StaffUser, of: Row) {
  const view = await open(user, of);
  await userEvent.click(
    within(pane()).getByRole("button", { name: "Write a reply" }),
  );
  replyForm();
  return view;
}

export function associationField(): HTMLSelectElement {
  return within(replyForm()).getByLabelText("Association") as HTMLSelectElement;
}

/** The field Home, or null where the form draws none. */
export function homeField(): HTMLSelectElement | null {
  return within(replyForm()).queryByLabelText(
    "Home",
  ) as HTMLSelectElement | null;
}

/** The choices of a field, each as its value and its words. */
export function choices(field: HTMLSelectElement): [string, string][] {
  return Array.from(field.options).map((option) => [option.value, option.text]);
}

/** The block of one answer, by its number. */
export function part(number: number): HTMLElement {
  return within(replyForm()).getByRole("group", { name: `Answer ${number}` });
}

/** How many answers the form holds. */
export function partCount(): number {
  return replyForm().querySelectorAll("fieldset.owner-email-part").length;
}

export function pointField(number: number): HTMLInputElement {
  return within(part(number)).getByLabelText(
    "What this answers",
  ) as HTMLInputElement;
}

export function answerField(number: number): HTMLTextAreaElement {
  return within(part(number)).getByLabelText("Answer") as HTMLTextAreaElement;
}

/** The sources an answer holds, each as the form lists it. */
export function sourcesOf(number: number): string[] {
  return Array.from(part(number).querySelectorAll(".owner-email-source")).map(
    (source) => source.textContent ?? "",
  );
}

/** The text of every button of an answer's block, in order. */
export function partButtons(number: number): string[] {
  return Array.from(part(number).querySelectorAll("button")).map(
    (button) => button.textContent ?? "",
  );
}

/** Opens the search of an answer, asks it for `words` and waits for what
 * it found. */
export async function search(number: number, words = "pets"): Promise<void> {
  await userEvent.click(
    within(part(number)).getByRole("button", { name: "Add a section" }),
  );
  fireEvent.change(
    within(part(number)).getByLabelText("Search the documents"),
    { target: { value: words } },
  );
  await userEvent.click(
    within(part(number)).getByRole("button", { name: "Search" }),
  );
  await waitFor(() =>
    expect(
      part(number).querySelector(
        ".owner-email-hits, .owner-email-search .status",
      ),
    ).not.toBeNull(),
  );
}

/** A result of an answer's open search, by its section's number. */
export function hit(number: number, section: string): HTMLElement {
  const found = Array.from(
    part(number).querySelectorAll<HTMLElement>(".owner-email-hits > li"),
  ).find((item) =>
    item
      .querySelector(".owner-email-hit-section")
      ?.textContent?.startsWith(`${section} `),
  );
  if (!found) {
    throw new Error(`the search shows no section ${section}`);
  }
  return found;
}

/** Adds a section to an answer through its search. */
export async function addSection(
  number: number,
  section = PETS.number,
): Promise<void> {
  await search(number);
  await userEvent.click(
    within(hit(number, section)).getByRole("button", {
      name: "Add this section",
    }),
  );
}

/** Opens the list of the home's figures under an answer and waits for it
 * to say something. */
export async function openFigures(number: number): Promise<void> {
  await userEvent.click(
    within(part(number)).getByRole("button", {
      name: "Add a figure of the account",
    }),
  );
  await waitFor(() =>
    expect(
      part(number).querySelector(".owner-email-figures")?.textContent,
    ).not.toContain("Loading the figures…"),
  );
}

/** Adds a figure of the home's account to an answer, by its text. */
export async function addFigure(
  number: number,
  text = "Amount owed",
): Promise<void> {
  await openFigures(number);
  const line = Array.from(
    part(number).querySelectorAll<HTMLElement>(".owner-email-figure-list > li"),
  ).find((item) => item.textContent?.startsWith(`${text}: `));
  if (!line) {
    throw new Error(`the sheet shows no figure ${text}`);
  }
  await userEvent.click(
    within(line).getByRole("button", { name: "Add this figure" }),
  );
}

/** What a letter's reading answers: a letter, its digest and its day. */
export function letterAnswer(letter = LETTER) {
  return { letter, letter_sha256: LETTER_SHA256, as_of: "2025-03-12" };
}

/** What a 409 of the letter's reading holds: the command's code and its
 * detail, which is the code's own text where it names no place. */
export function letterRefusal(error_code: string, refusedDetail?: string) {
  return json(409, { error_code, detail: refusedDetail ?? error_code });
}

// --- A draft of the Owner reply agent ----------------------------------------
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page")

export const APPROVE_PATH = "/api/commands/approve_proposal";
export const REJECT_PATH = "/api/commands/reject_proposal";
export const APPROVE = `POST ${APPROVE_PATH}`;
export const REJECT = `POST ${REJECT_PATH}`;

export const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000f1";
/** The digest of the letter that was drafted: the one the letter's reading
 * gives by default in these tests, so that a draft nobody changed is
 * finalized as drafted. */
export const DRAFT_SHA256 = LETTER_SHA256;

/** The agent's answer to a question on the documents: a whole sentence of
 * its section, quoted. */
export const DRAFT_ANSWER = 'In the rules: "An owner may keep two pets."';

/** A part that cites the section on pets, as an email's reading sends a
 * part of a proposal. */
export function sectionPart(given: Partial<ReplyPart> = {}): ReplyPart {
  return {
    point: "A question on the documents",
    answer: DRAFT_ANSWER,
    sources: [
      {
        kind: "section",
        document_id: DOCUMENT_ID,
        section: "7.2",
        title: "Rules of Abbott Townhomes",
        heading: "Pets: Number",
      },
    ],
    ...given,
  };
}

/** A part that states what is owed and cites that figure. */
export function figurePart(given: Partial<ReplyPart> = {}): ReplyPart {
  return {
    point: "What is owed",
    answer: "Amount owed: $125.00.",
    sources: [
      { kind: "figure", figure: "owed", text: "Amount owed", value: "$125.00" },
    ],
    ...given,
  };
}

/** The proposal a draft waits as: one part that cites a section, and no
 * home. */
export function proposal(given: Partial<DraftProposal> = {}): DraftProposal {
  return {
    id: PROPOSAL_ID,
    status: "pending",
    unit_id: null,
    parts: [sectionPart()],
    letter_sha256: DRAFT_SHA256,
    ...given,
  };
}

/** What the agent made of an email: a draft that waits as its proposal. */
export function draft(given: Partial<Draft> = {}): Draft {
  return {
    outcome: "proposed",
    disposition: "drafted",
    reason: null,
    unusable: [],
    left_open: [],
    model: "stand-in",
    drafted_at: "2026-11-27T01:30:00.000000Z",
    association_id: ABBOTT.id,
    association_name: ABBOTT.name,
    unit_id: null,
    unit_label: null,
    sections_sent: 61,
    documents_recorded_since: false,
    // No answer was asked for again, as for every draft of the stand-in.
    repair_calls: 0,
    repaired: 0,
    proposal: proposal(),
    ...given,
  };
}

/** A draft that needs a person: it names no proposal and holds the reason
 * code stored. */
export function draftForAPerson(given: Partial<Draft> = {}): Draft {
  return draft({
    outcome: "needs_person",
    disposition: "nothing_to_cite",
    reason: "the reply held no answer",
    proposal: null,
    ...given,
  });
}

/** The element of a draft in the pane, or null: the one element of the
 * screens with the class `owner-reply-draft`. */
export function draftNotes(): HTMLElement | null {
  return pane().querySelector<HTMLElement>(".owner-reply-draft");
}

/** The letter that stands in the place of the reply's form, or null. */
export function reviewedLetter(): HTMLElement | null {
  return pane().querySelector<HTMLElement>(".owner-email-review");
}

/** Presses "Review the letter" and waits for the letter. */
export async function reviewTheLetter(): Promise<void> {
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Review the letter" }),
  );
  await waitFor(() => expect(reviewedLetter()).not.toBeNull());
}

/** The button under the reviewed letter that finalizes, by its words. */
export function finalizeButton(name: string): HTMLButtonElement {
  return within(reviewedLetter() as HTMLElement).getByRole("button", {
    name,
  }) as HTMLButtonElement;
}

/** The text of every button under the reviewed letter, in order. */
export function reviewButtons(): string[] {
  return Array.from(
    (reviewedLetter() as HTMLElement).querySelectorAll("button"),
  ).map((button) => button.textContent ?? "");
}

/** The paths of every POST made so far, in the order they were made: the
 * order of the calls a press sent. */
export function postsOf(calls: Request[]): string[] {
  return calls
    .filter((request) => request.method === "POST")
    .map((request) => new URL(request.url).pathname);
}

/** How often the page said that what waits has changed, from a spy on the
 * client's `invalidateQueries`. */
export function saidWaitingChanged(said: {
  mock: { calls: unknown[][] };
}): number {
  return said.mock.calls.filter(
    ([filters]) =>
      JSON.stringify((filters as { queryKey?: unknown })?.queryKey) ===
      JSON.stringify(WAITING_KEY),
  ).length;
}

/** Puts an answer under the key of the shell's count, as a shell that was
 * drawn would hold one. */
export function holdWaiting(): void {
  queryClient.setQueryData(WAITING_KEY, {
    work: 4,
    invoice_emails: 0,
    questionnaires: 2,
    owner_emails: 3,
  });
}

/** Whether the key of the shell's count has been invalidated since. */
export function waitingIsStale(): boolean | undefined {
  return queryClient.getQueryState(WAITING_KEY)?.isInvalidated;
}
