// The card "Portal access" of a vendor's page for staff
// (docs/specs/m3-5-a-vendors-own-view.md, "The staff's side of the
// screens", criterion 12): what a row of the Owners page holds for an
// owner, as a card for a vendor. Requests are stubbed: a request a test
// does not list fails that test by itself. A sign-up link of these tests is
// made up, and is compared and never shown: an assertion on one is an
// assertion on a yes or a no.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { OWNER_ACCESS } from "../states";
import {
  ADMIN,
  json,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "../test/helpers";
import { Vendor } from "./Vendor";
import vendorSource from "./Vendor.tsx?raw";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type VendorDetail = components["schemas"]["VendorDetailOut"];
type Access = components["schemas"]["VendorPortalAccessOut"];
type Portal = Access["portal"];
type Role = StaffUser["role"];
type Sent = { idempotency_key: string; payload: Record<string, unknown> };

const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
const PAGE = `/vendors/${VENDOR_ID}`;
const DETAIL = `GET /api/vendors/${VENDOR_ID}`;
// The vendor's request as it is sent: with the day the page asks with.
const ASKED = `${DETAIL}?on=2026-12-15`;
const PORTAL = `GET /api/vendors/${VENDOR_ID}/portal`;
const INVITE_PATH = "/api/commands/invite_vendor";
const ACCESS_PATH = "/api/commands/set_vendor_portal_access";
const INVITE = `POST ${INVITE_PATH}`;
const ACCESS = `POST ${ACCESS_PATH}`;

const SENDS_NOTHING =
  "The product sends nothing. Copy the link and send it to the vendor yourself.";
const NO_EMAIL = "This vendor has no email on file.";
const CHANGED = "This has changed. The card has been refreshed.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";
const LOADING = "Loading portal access…";
const NOT_LOADED = "Could not load the portal access. Try again";
const GUIDANCE =
  "Give this link to the vendor. It works once and expires on Dec 3, 2026.";

const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
const STATES: Portal[] = ["none", "invited", "active", "disabled"];

// What each state reads, the class of the pill it stands in, where it is
// one, and the buttons an admin and a manager are offered: the Owners
// page's, state for state.
const WORDS: Record<Portal, string> = {
  none: "No login",
  invited: "Invited, link expires Dec 3, 2026",
  active: "Active",
  disabled: "Disabled",
};
const PILL: Record<Portal, string | null> = {
  none: "pill grey",
  invited: null,
  active: "pill green",
  disabled: "pill grey",
};
const OFFERED: Record<Portal, string[]> = {
  none: ["Invite"],
  invited: ["New link", "Disable"],
  active: ["Reset link", "Disable"],
  disabled: ["Enable"],
};

const EXPIRES_AT = "2026-12-03T17:45:12.000001Z";
// The address a vendor signs in with is its invite's, and need not be the
// address its record holds today.
const LOGIN_EMAIL = "billing@evergreen.example.com";
// Made up for these tests: it is no token of any server.
const LINK_PATH = "/vendor-portal/activate#token=made-up:for-the:test";

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role): StaffUser {
  const number = ROLES.indexOf(role) + 1;
  const email = `${role}${number}@alder.example.com`;
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email,
    label: email,
    role,
  };
}

/** A vendor with no bill and nothing on file, but for what a test gives. */
function vendor(more: Partial<VendorDetail> = {}): VendorDetail {
  return {
    id: VENDOR_ID,
    name: "Evergreen Landscaping",
    trade: "landscaping",
    email: "office@evergreen.example.com",
    phone: "555-0142",
    is_active: true,
    totals: {
      bill_count: 0,
      billed_cents: 0,
      paid_count: 0,
      paid_cents: 0,
      approved_count: 0,
      approved_cents: 0,
      open_count: 0,
      open_cents: 0,
      waiting_count: 0,
      waiting_cents: 0,
      days_to_pay: null,
    },
    by_association: [],
    by_month: [],
    standing: null,
    tax_forms: [],
    insurance: [],
    licenses: [],
    by_year: [],
    requirement: null,
    ...more,
  };
}

function inviteId(number: number): string {
  return `01960000-0000-7000-8000-0000000000f${number}`;
}

/** A vendor's access in `state`, as the card's reading gives it. */
function access(state: Portal, changes: Partial<Access> = {}): Access {
  return {
    portal: state,
    access_changed_at:
      state === "disabled" ? "2026-11-20T10:00:00.000000Z" : null,
    last_invite_id: state === "none" ? null : inviteId(1),
    invite:
      state === "invited"
        ? { id: inviteId(1), expires_at: EXPIRES_AT, kind: "new" }
        : null,
    login_email: state === "active" ? LOGIN_EMAIL : null,
    ...changes,
  };
}

/** The page as a signed-in user sees it: the session the app fills is set,
 * as it is before any page is drawn. With `undefined` the page is drawn
 * with no session at all. */
function renderAs(user: StaffUser | null | undefined) {
  if (user !== undefined) {
    queryClient.setQueryData(SESSION_KEY, user);
  }
  return renderAt(
    PAGE,
    <Routes>
      <Route path="/vendors/:vendorId" element={<Vendor />} />
    </Routes>,
  );
}

/** The card, once the vendor is drawn: the element that holds the heading
 * "Portal access". */
async function cardOf(): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: "Portal access",
  });
  const card = heading.parentElement;
  if (card === null) {
    throw new Error("the heading stands in no card");
  }
  return card;
}

/** The card, once its reading is answered and its state is drawn. */
async function loadedCard(): Promise<HTMLElement> {
  const card = await cardOf();
  await vi.waitFor(() =>
    expect(card.querySelector("p.access-state")).not.toBeNull(),
  );
  return card;
}

/** The card's parts, in order: each as its element with its class, and its
 * text. A field's value is no text, so no link stands in this. */
function partsOf(card: HTMLElement): [string, string][] {
  return Array.from(card.children, (child) => [
    `${child.tagName.toLowerCase()}.${child.className}`,
    child.textContent ?? "",
  ]);
}

function stateOf(card: HTMLElement): string {
  return card.querySelector("p.access-state")?.textContent ?? "";
}

function buttonsIn(card: HTMLElement): string[] {
  return within(card)
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "");
}

function alertsIn(card: HTMLElement): string[] {
  return within(card)
    .queryAllByRole("alert")
    .map((alert) => alert.textContent ?? "");
}

/** Presses a button of the card once it can be pressed: a button is
 * disabled for as long as the press before it is on its way. */
async function press(card: HTMLElement, name: string) {
  const button = () =>
    within(card).getByRole("button", { name }) as HTMLButtonElement;
  await vi.waitFor(() => expect(button().disabled, name).toBe(false));
  await userEvent.click(button());
}

/** Whether the card shows a link at all. */
function hasLink(card: HTMLElement): boolean {
  return (
    card.querySelector(".sign-up-link") !== null ||
    within(card).queryByLabelText("Sign-up link") !== null
  );
}

/** Whether the card shows the link of `path` as the Owners page shows one:
 * the page's origin and the path, in a field that cannot be typed in. The
 * two are compared here and neither is shown. */
function showsLink(card: HTMLElement, path: string): boolean {
  const field = within(card).queryByLabelText(
    "Sign-up link",
  ) as HTMLInputElement | null;
  return (
    field?.readOnly === true &&
    field.value === `${window.location.origin}${path}`
  );
}

/** The body of every POST made to `path` so far, in order. */
function sentTo(calls: Request[], path: string): Promise<Sent[]> {
  return Promise.all(
    calls
      .filter(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === path,
      )
      .map((request) => request.clone().json() as Promise<Sent>),
  );
}

function invited(number: number, kind: "new" | "reset" = "new") {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000d1",
    result: { invite_id: inviteId(number), expires_at: EXPIRES_AT, kind },
  });
}

function accessSet(active: boolean) {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000d1",
    result: { active },
  });
}

function refusal(status: number, error_code: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code,
    detail: error_code,
    audit_id: "01960000-0000-7000-8000-0000000000d1",
  });
}

function linkOf(number: number): string {
  return `POST /api/vendor-invites/${inviteId(number)}/link`;
}

function noAnswer(): never {
  throw new TypeError("Failed to fetch");
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** How many times the card's reading was asked for. */
function readings(seen: () => string[]): number {
  return seen().filter((call) => call === PORTAL).length;
}

/** The sign-in address of the vendors of a company, as a whole address. */
function signInAddress(companyId: string): string {
  return `${window.location.origin}/vendor-portal/signin/${companyId}`;
}

// protects=M3-5 criterion 12: the card shows each of the four states of a vendor's access in the words the Owners page has for an owner's, as a pill of the table's colour or, for a vendor that is invited, as the sentence that begins "Invited" with the UTC day its link expires; an admin and a manager are offered the buttons the Owners page offers for that state, and an accountant, a read-only member and a page drawn with no session are offered none; under the heading stand the card's lines in their order, the sign-in address only where the page holds a session, and "Signs in as" with the login's address only where the state is `active`; the card is no `div.table-card`, and it asks its one reading once;
// fails_when=a state reads other words or stands in another colour, "Invited" is drawn as a pill, a button is offered to an accountant, to a read-only member or with no session, a state offers another button than the Owners page's or in another order, the three lines stand in another order or after the state, the sign-in address is drawn without a session or is not the company's of whoever is signed in, "Signs in as" is drawn for a state that is not `active` or shows the record's address in the place of the login's, a link or a message is shown before a press, the card is given the class `table-card`, or the card asks its reading twice;
// no_claim=the answers are given by the test: which state a vendor is in, and which address its login holds, is the server's to say. That the server refuses a role is the server's tests'.
test.each([
  ["an admin", staff("admin"), true],
  ["a manager", staff("manager"), true],
  ["an accountant", staff("accountant"), false],
  ["a read-only member", staff("read_only"), false],
  ["a session that holds nobody", null, false],
  ["no session", undefined, false],
] as const)(
  "the four states, their words, their lines and their buttons, for %s",
  async (_, user, mayAct) => {
    // The words are the one table's, which holds them for an owner.
    expect([WORDS.none, WORDS.active, WORDS.disabled]).toEqual([
      OWNER_ACCESS.none.text,
      OWNER_ACCESS.active.text,
      OWNER_ACCESS.disabled.text,
    ]);
    for (const state of STATES) {
      const { seen } = stubFetch({
        [DETAIL]: () => json(200, vendor()),
        [PORTAL]: () => json(200, access(state)),
      });
      const view = renderAs(user);
      const card = await loadedCard();
      const where = `${state}`;

      // In order: the heading, the lines, the state and the buttons.
      expect(partsOf(card), where).toEqual([
        ["h2.vendor-heading", "Portal access"],
        ["p.access-line", SENDS_NOTHING],
        ...(user
          ? [
              [
                "p.access-line",
                `Vendors sign in at ${signInAddress(ADMIN.company.id)}`,
              ],
            ]
          : []),
        ...(state === "active"
          ? [["p.access-line", `Signs in as ${LOGIN_EMAIL}.`]]
          : []),
        ["p.access-state", WORDS[state]],
        ...(mayAct ? [["div.row-actions", OFFERED[state].join("")]] : []),
      ]);
      // The state: a pill and nothing else, or the sentence alone.
      const shown = card.querySelector("p.access-state");
      expect(
        Array.from(shown?.children ?? [], (child) => [
          child.tagName,
          child.className,
          child.textContent,
        ]),
        where,
      ).toEqual(
        PILL[state] === null ? [] : [["SPAN", PILL[state], WORDS[state]]],
      );
      expect(Array.from(card.querySelectorAll(".pill")), where).toHaveLength(
        PILL[state] === null ? 0 : 1,
      );
      expect(buttonsIn(card), where).toEqual(mayAct ? OFFERED[state] : []);
      // No link is shown and nothing is said until a person acts.
      expect(hasLink(card), where).toBe(false);
      expect(alertsIn(card), where).toEqual([]);
      // The card is a card of its own, and no card that scrolls.
      expect(card.tagName, where).toBe("DIV");
      expect(card.className, where).toBe("vendor-access");
      expect(card.closest(".table-card"), where).toBeNull();
      // It asked its one reading once, after the vendor's.
      await settled();
      expect(seen(), where).toEqual([ASKED, PORTAL]);
      view.unmount();
      queryClient.clear();
    }
  },
);

// protects=M3-5, "The staff's side of the screens": the sign-in address the card states is the one of the company of whoever is signed in, as a whole address under `/vendor-portal/signin/`, and the address a vendor signs in with is the login's own, also where the vendor's record holds another or none; and "Signs in as" is drawn by the state alone: a reading that holds an address beside a state that is not `active` draws no such line;
// fails_when=the address is another company's, is the owners' address, is a path without the page's origin, "Signs in as" shows the record's address or is left out for a vendor whose record holds none, or the line is drawn wherever a reading holds an address, whatever the state;
// no_claim=the answers are given by the test; the page's origin is jsdom's. The server sends no address beside a state that is not `active`: the readings that do so here are the test's own.
test("the sign-in address is the company's of whoever is signed in, and the login's address is the login's", async () => {
  // An address beside a state that is not `active` is not drawn.
  for (const state of ["none", "invited", "disabled"] as const) {
    stubFetch({
      [DETAIL]: () => json(200, vendor()),
      [PORTAL]: () => json(200, access(state, { login_email: LOGIN_EMAIL })),
    });
    const view = renderAs(staff("manager"));
    const other = await loadedCard();
    expect(other.textContent, state).not.toContain("Signs in as");
    expect(other.textContent, state).not.toContain(LOGIN_EMAIL);
    expect(other.querySelectorAll("p.access-line"), state).toHaveLength(2);
    view.unmount();
    queryClient.clear();
  }

  const elsewhere = "01960000-0000-7000-8000-00000000000b";
  stubFetch({
    [DETAIL]: () => json(200, vendor({ email: null })),
    [PORTAL]: () => json(200, access("active")),
  });
  renderAs({
    ...staff("read_only"),
    company: { id: elsewhere, name: "Birch Management" },
  });
  const card = await loadedCard();
  expect(partsOf(card).slice(0, 4)).toEqual([
    ["h2.vendor-heading", "Portal access"],
    ["p.access-line", SENDS_NOTHING],
    [
      "p.access-line",
      `Vendors sign in at ${window.location.origin}/vendor-portal/signin/${elsewhere}`,
    ],
    ["p.access-line", `Signs in as ${LOGIN_EMAIL}.`],
  ]);
  expect(window.location.origin).toMatch(/^https?:\/\/[^/]+$/);
  expect(card.textContent).not.toContain("/portal/signin/");
  expect(card.textContent).not.toContain("office@evergreen.example.com");
});

// protects=M3-5 criterion 12: one press of "Invite" sends `invite_vendor` for the vendor and then takes the link of the invite that command answered with, in that order, shows the link as the Owners page shows one, the page's origin and the path in a field that cannot be typed in, with a button to copy it and the day it expires, and reads the card again, which then offers a new link; the vendor itself is not asked again;
// fails_when=the link is taken before the invite is made or for another invite than the one the command answered with, the command names another vendor or holds another field, the link's request holds a body, the link shown is a path without the origin or another address, the sentence under it names an owner or another day, the card is not read again after the press, or the vendor is read again;
// no_claim=the command and the link are answered by the test: that the server makes an invite, signs a link and records both is the server's tests'. The link here is made up.
test("Invite sends the invite and then takes its link, shows it, and reads the card again", async () => {
  let held = access("none");
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      held = access("invited");
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderAs(staff("manager"));
  const card = await loadedCard();
  expect(buttonsIn(card)).toEqual(["Invite"]);
  await press(card, "Invite");

  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  // The card was read again, and now offers a new link.
  await vi.waitFor(() =>
    expect(buttonsIn(card)).toEqual(["New link", "Disable", "Copy"]),
  );
  expect(stateOf(card)).toBe("Invited, link expires Dec 3, 2026");
  expect(showsLink(card, LINK_PATH)).toBe(true);
  expect(alertsIn(card)).toEqual([]);
  // The link stands under the buttons: its label, its field, the button
  // that copies it and the sentence that says what to do with it.
  const link = card.querySelector(":scope > div.sign-up-link");
  expect(link?.previousElementSibling?.className).toBe("row-actions");
  expect(
    Array.from(link?.children ?? [], (child) => [
      child.tagName,
      child.tagName === "INPUT" ? "" : child.textContent,
    ]),
  ).toEqual([
    ["LABEL", "Sign-up link"],
    ["INPUT", ""],
    ["BUTTON", "Copy"],
    ["P", GUIDANCE],
  ]);
  // The invite, then its link, then the card again, and nothing else: the
  // vendor was asked once.
  expect(seen()).toEqual([ASKED, PORTAL, INVITE, linkOf(1), PORTAL]);
  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent.map((call) => call.payload)).toEqual([{ vendor_id: VENDOR_ID }]);
  // A key is one the page made with keyFor: a UUID.
  expect(sent[0]?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
  // The taking of a link names the invite in its address and sends no body.
  const taking = calls.find((request) => request.url.endsWith("/link"));
  expect(await taking?.text()).toBe("");
});

// protects=M3-5 criterion 12: "New link" and "Reset link" are the same press as "Invite": each sends `invite_vendor` and takes the link of the invite it answered with, which takes the place of a link shown before; a second link made after the first was used, with the card back in the state it was in, sends a new key, since the vendor's newest invite changed;
// fails_when=one of the two sends another command or takes the link of the invite the card held before, a second link is shown beside the first, or a second "Reset link" replays the key of the first;
// no_claim=the answers are given by the test. That a newer invite spends an older link is the server's rule.
test("New link and Reset link make an invite and take its link, each under a key of its own", async () => {
  // Invited, with the first invite usable.
  let held = access("invited");
  let made = 1;
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      made += 1;
      const reset = held.portal === "active";
      held = access(held.portal, {
        last_invite_id: inviteId(made),
        invite: {
          id: inviteId(made),
          expires_at: EXPIRES_AT,
          kind: reset ? "reset" : "new",
        },
      });
      return invited(made, reset ? "reset" : "new");
    },
    [linkOf(2)]: () => json(200, { path: `${LINK_PATH}-2` }),
    [linkOf(3)]: () => json(200, { path: `${LINK_PATH}-3` }),
    [linkOf(4)]: () => json(200, { path: `${LINK_PATH}-4` }),
  });
  renderAs(staff("admin"));
  const card = await loadedCard();

  await press(card, "New link");
  await vi.waitFor(() => expect(showsLink(card, `${LINK_PATH}-2`)).toBe(true));
  // The link taken is the new invite's, and not the one the card held.
  await vi.waitFor(() =>
    expect(seen()).toEqual([ASKED, PORTAL, INVITE, linkOf(2), PORTAL]),
  );

  // The vendor uses the link: active, with no usable invite. The card is
  // read again, as it is when the page is opened anew.
  held = access("active", { last_invite_id: inviteId(2) });
  await queryClient.refetchQueries({
    queryKey: ["vendor-portal-access", VENDOR_ID],
  });
  await vi.waitFor(() => expect(stateOf(card)).toBe("Active"));
  expect(buttonsIn(card)).toEqual(["Reset link", "Disable"]);

  // A reset link, beside the active login.
  await press(card, "Reset link");
  await vi.waitFor(() => expect(showsLink(card, `${LINK_PATH}-3`)).toBe(true));
  await vi.waitFor(() =>
    expect(buttonsIn(card)).toEqual(["Reset link", "Disable", "Copy"]),
  );
  expect(stateOf(card)).toBe("Active");
  // That link is used too: the card is as it was but for its newest invite.
  held = access("active", { last_invite_id: inviteId(3) });
  await queryClient.refetchQueries({
    queryKey: ["vendor-portal-access", VENDOR_ID],
  });
  await vi.waitFor(() => expect(hasLink(card)).toBe(false));
  await press(card, "Reset link");
  await vi.waitFor(() => expect(showsLink(card, `${LINK_PATH}-4`)).toBe(true));
  // One link is shown, never two.
  expect(card.querySelectorAll(".sign-up-link")).toHaveLength(1);

  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent.map((call) => call.payload)).toEqual([
    { vendor_id: VENDOR_ID },
    { vendor_id: VENDOR_ID },
    { vendor_id: VENDOR_ID },
  ]);
  expect(new Set(sent.map((call) => call.idempotency_key)).size).toBe(3);
});

// protects=M3-5, "A press that got no answer is handled as the Owners page handles one": the card says that it could not save, shows no link and reads nothing again, so that the same button sends the same key and the server answers with what it stored if the command had in fact been carried out; a second link made after the first is shown sends a new key; and a change of access with no answer is said the same way;
// fails_when=a press with no answer shows a link, says other words, reads the card again, or is sent again under a new key; a second link reuses the first's key; or "Disable" with no answer reads the card again;
// no_claim=the lost answers are thrown by the test, as a connection that failed. What the server stored for a key is the server's.
test("a press with no answer says so, reads nothing again, and is sent again under its key", async () => {
  let held = access("none");
  let answers = 0;
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      answers += 1;
      if (answers === 1) {
        return noAnswer();
      }
      held = access("invited", {
        last_invite_id: inviteId(answers),
        invite: { id: inviteId(answers), expires_at: EXPIRES_AT, kind: "new" },
      });
      return invited(answers);
    },
    [linkOf(2)]: () => json(200, { path: `${LINK_PATH}-2` }),
    [linkOf(3)]: () => json(200, { path: `${LINK_PATH}-3` }),
    [ACCESS]: () => noAnswer(),
  });
  renderAs(staff("manager"));
  const card = await loadedCard();

  // No answer: the card says so, shows no link, and is left as it is.
  await press(card, "Invite");
  await vi.waitFor(() => expect(alertsIn(card)).toEqual([NOT_SAVED]));
  expect(hasLink(card)).toBe(false);
  await settled();
  expect(seen()).toEqual([ASKED, PORTAL, INVITE]);
  expect(buttonsIn(card)).toEqual(["Invite"]);

  // Pressed again: the same key, and this time the link is shown.
  await press(card, "Invite");
  await vi.waitFor(() => expect(showsLink(card, `${LINK_PATH}-2`)).toBe(true));
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("New link"));
  expect(alertsIn(card)).toEqual([]);

  // A second link, made after the first is shown: a new key.
  await press(card, "New link");
  await vi.waitFor(() => expect(showsLink(card, `${LINK_PATH}-3`)).toBe(true));
  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent).toHaveLength(3);
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  expect(sent[2]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);

  // A change of access with no answer: said the same way, nothing read
  // again, and the link stays where it is.
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("Disable"));
  await settled();
  const before = readings(seen);
  await press(card, "Disable");
  await vi.waitFor(() => expect(alertsIn(card)).toEqual([NOT_SAVED]));
  await settled();
  expect(readings(seen)).toBe(before);
  expect(showsLink(card, `${LINK_PATH}-3`)).toBe(true);
  // The same press again is the same call.
  await press(card, "Disable");
  await vi.waitFor(async () =>
    expect(await sentTo(calls, ACCESS_PATH)).toHaveLength(2),
  );
  const shut = await sentTo(calls, ACCESS_PATH);
  expect(shut[1]?.idempotency_key).toBe(shut[0]?.idempotency_key);
});

// protects=M3-5 criterion 12: "Disable" and "Enable" send `set_vendor_portal_access` for the vendor with `active` false and true and read the card again, which then shows the new state and its buttons; a later "Disable", sent after the time the access last changed has changed, is another act and sends a new key;
// fails_when=one of the two sends another command, another vendor or the other value of `active`, the card is not read again after one, or a second disabling replays the first's key;
// no_claim=the command is answered by the test: that the server ends a session with the access is the server's tests'.
test("Disable and Enable change the access and read the card again, and a later Disable sends a new key", async () => {
  const shutAt = "2026-11-26T09:00:00.000000Z";
  const openedAt = "2026-11-26T09:05:00.000000Z";
  let held = access("active");
  const { calls, seen } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [ACCESS]: async (request) => {
      const { payload } = (await request.clone().json()) as Sent;
      held = payload.active
        ? access("active", { access_changed_at: openedAt })
        : access("disabled", { access_changed_at: shutAt });
      return accessSet(payload.active === true);
    },
  });
  renderAs(staff("manager"));
  const card = await loadedCard();

  await press(card, "Disable");
  await vi.waitFor(() => expect(buttonsIn(card)).toEqual(["Enable"]));
  expect(stateOf(card)).toBe("Disabled");
  // A login that is off has no "Signs in as".
  expect(card.textContent).not.toContain("Signs in as");
  expect(seen()).toEqual([ASKED, PORTAL, ACCESS, PORTAL]);
  await press(card, "Enable");
  await vi.waitFor(() =>
    expect(buttonsIn(card)).toEqual(["Reset link", "Disable"]),
  );
  expect(card.textContent).toContain(`Signs in as ${LOGIN_EMAIL}.`);
  await press(card, "Disable");
  await vi.waitFor(() => expect(buttonsIn(card)).toEqual(["Enable"]));

  const sent = await sentTo(calls, ACCESS_PATH);
  expect(sent.map((call) => call.payload)).toEqual([
    { vendor_id: VENDOR_ID, active: false },
    { vendor_id: VENDOR_ID, active: true },
    { vendor_id: VENDOR_ID, active: false },
  ]);
  // The two disablings carry the same payload and are two acts.
  expect(sent[2]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);
  expect(sent[1]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);
  // The card was read again after each, and the vendor not at all.
  expect(seen()).toEqual([
    ASKED,
    PORTAL,
    ACCESS,
    PORTAL,
    ACCESS,
    PORTAL,
    ACCESS,
    PORTAL,
  ]);
  expect(alertsIn(card)).toEqual([]);
});

// protects=M3-5, "with that page's words": each refusal is said in the card in the words the Owners page has for the like, with a vendor in a person's place: that the vendor has no email on file, that the login is disabled, that another login uses the email, that this has changed and the card has been refreshed, that the role cannot do this, and that it could not be saved for anything else; no link is shown, and the card is read again after each press that was answered;
// fails_when=a refusal says other words, says "list" or "person" where the card says "card" and "vendor", a code of the table under another status is taken for that refusal, the owner's own code `not_an_owner` is given a sentence, a refusal shows a link, or the card is not read again after a refused press;
// no_claim=the refusals are answered by the test: when the server refuses, and in which order, is the server's tests'.
test("each refusal says what the Owners page says for the like, and the card is read again", async () => {
  const cases: [number, string, string][] = [
    [409, "no_email", NO_EMAIL],
    [409, "login_disabled", "This login is disabled. Enable it first."],
    [409, "email_in_use", "Another login already uses this email."],
    [409, "no_access", CHANGED],
    [403, "forbidden", NOT_ALLOWED],
    [404, "not_found", NOT_SAVED],
    [409, "something_else", NOT_SAVED],
    // The owner's own refusal has no sibling here, and no sentence.
    [409, "not_an_owner", NOT_SAVED],
    // A name every object has is no code of the table.
    [409, "constructor", NOT_SAVED],
    [500, "internal_error", NOT_SAVED],
    // A code of the table under another status is not that refusal.
    [422, "no_email", NOT_SAVED],
  ];
  for (const [status, code, message] of cases) {
    const { seen } = stubFetch({
      [DETAIL]: () => json(200, vendor()),
      [PORTAL]: () => json(200, access("active")),
      [INVITE]: () => refusal(status, code),
      [ACCESS]: () => refusal(status, code),
    });
    const view = renderAs(staff("admin"));
    const card = await loadedCard();
    for (const [place, button] of ["Reset link", "Disable"].entries()) {
      await press(card, button);
      await vi.waitFor(() =>
        expect(alertsIn(card), `${status} ${code} ${button}`).toEqual([
          message,
        ]),
      );
      // Read again after the press.
      await vi.waitFor(() =>
        expect(readings(seen), `${status} ${code} ${button}`).toBe(place + 2),
      );
    }
    expect(hasLink(card)).toBe(false);
    // Said in the card, and nowhere else on the page.
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    view.unmount();
    queryClient.clear();
  }

  // The invite was made and its link could not be taken: a 404 says the
  // card has changed, a 403 that the role may not, anything else to try
  // again. The card is read again each time, since the command was carried
  // out.
  const linkCases: [() => Response, string][] = [
    [() => json(404, { detail: "not found" }), CHANGED],
    [() => json(403, { detail: "forbidden" }), NOT_ALLOWED],
    [() => json(500, { detail: "Server error" }), NOT_SAVED],
    [noAnswer, NOT_SAVED],
  ];
  for (const [answer, message] of linkCases) {
    const { seen } = stubFetch({
      [DETAIL]: () => json(200, vendor()),
      [PORTAL]: () => json(200, access("none")),
      [INVITE]: () => invited(1),
      [linkOf(1)]: answer,
    });
    const view = renderAs(staff("admin"));
    const card = await loadedCard();
    await press(card, "Invite");
    await vi.waitFor(() => expect(alertsIn(card), message).toEqual([message]));
    expect(hasLink(card)).toBe(false);
    await vi.waitFor(() =>
      expect(seen()).toEqual([ASKED, PORTAL, INVITE, linkOf(1), PORTAL]),
    );
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-5 criterion 12, "taken off once the reading gives no usable invite or another": a link is shown as soon as it is taken, on the reading the card held before it, and stays while the readings asked after it hold the link's own invite as the usable one; it is taken off, with its field, its button and its sentence, once such a reading holds no usable invite, as after a change of the vendor's address or once the link was used, and once it holds another invite than the link's;
// fails_when=a link is not shown until the card is read again, is taken off by a reading that holds its own invite, stays after a reading that holds no usable invite, or stays after a reading whose usable invite is another than the link's;
// no_claim=the readings are given by the test: when an invite stops being usable is the server's rule. A link stays on the card until the card is read again, which the spec accepts as a known limit.
test("a shown link stays while the reading holds its invite, and is taken off once it holds none or another", async () => {
  for (const [what, later, state, offered] of [
    [
      "no usable invite, after a change of the vendor's address",
      access("none", { last_invite_id: inviteId(1) }),
      "No login",
      ["Invite"],
    ],
    [
      "no usable invite, once the link was used",
      access("active", { last_invite_id: inviteId(1) }),
      "Active",
      ["Reset link", "Disable"],
    ],
    [
      "another invite than the link's",
      access("invited", {
        last_invite_id: inviteId(2),
        invite: { id: inviteId(2), expires_at: EXPIRES_AT, kind: "new" },
      }),
      "Invited, link expires Dec 3, 2026",
      ["New link", "Disable"],
    ],
  ] as const) {
    let held = access("none");
    let release: ((response: Response) => void) | undefined;
    let hold = false;
    const { seen } = stubFetch({
      [DETAIL]: () => json(200, vendor()),
      [PORTAL]: () => {
        if (hold) {
          return new Promise<Response>((resolve) => {
            release = resolve;
          });
        }
        return json(200, held);
      },
      [INVITE]: () => {
        held = access("invited");
        // The reading asked after the press is kept waiting.
        hold = true;
        return invited(1);
      },
      [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    });
    const view = renderAs(staff("manager"));
    const card = await loadedCard();
    await press(card, "Invite");

    // Shown at once, while the card still holds the reading asked before
    // the link was made, which knows no invite.
    await vi.waitFor(() => expect(showsLink(card, LINK_PATH), what).toBe(true));
    await vi.waitFor(() => expect(release, what).toBeDefined());
    expect(stateOf(card), what).toBe("No login");
    expect(showsLink(card, LINK_PATH), what).toBe(true);
    // The reading asked after it holds the link's invite: the link stays.
    hold = false;
    release?.(json(200, held));
    await vi.waitFor(() =>
      expect(buttonsIn(card), what).toEqual(["New link", "Disable", "Copy"]),
    );
    expect(showsLink(card, LINK_PATH), what).toBe(true);
    // And stays when the card is read once more with nothing changed.
    await queryClient.refetchQueries({
      queryKey: ["vendor-portal-access", VENDOR_ID],
    });
    await vi.waitFor(() => expect(readings(seen), what).toBe(3));
    await settled();
    expect(showsLink(card, LINK_PATH), what).toBe(true);
    expect(within(card).getByText(GUIDANCE)).toBeTruthy();

    // A later reading holds no usable invite, or another: the link is gone.
    held = later;
    await queryClient.refetchQueries({
      queryKey: ["vendor-portal-access", VENDOR_ID],
    });
    await vi.waitFor(() => expect(hasLink(card), what).toBe(false));
    expect(stateOf(card), what).toBe(state);
    expect(within(card).queryByText(GUIDANCE), what).toBeNull();
    expect(buttonsIn(card), what).toEqual(offered);
    expect(alertsIn(card), what).toEqual([]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-5, "until the page is left, another is made, the access changes": a link that is shown goes away when the vendor's access is changed, since a change of access spends every link made before it; it is also taken off by a press that was refused, once the card, read again, holds no usable invite; and a reading that fails takes nothing away: the card keeps what it held, with the link, and says above it that it could not load;
// fails_when=a link stays after the access was turned off, stays after a refused press whose reading holds no invite, or is taken away, with the state and the buttons, by a reading that failed;
// no_claim=the answers are given by the test.
test("a shown link goes away when the access changes, and a failed reading takes nothing away", async () => {
  // The access is turned off from the card.
  let held = access("none");
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      held = access("invited");
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    [ACCESS]: () => {
      held = access("disabled");
      return accessSet(false);
    },
  });
  let view = renderAs(staff("manager"));
  let card = await loadedCard();
  await press(card, "Invite");
  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("Disable"));
  await press(card, "Disable");
  await vi.waitFor(() => expect(buttonsIn(card)).toEqual(["Enable"]));
  expect(stateOf(card)).toBe("Disabled");
  expect(hasLink(card)).toBe(false);
  expect(within(card).queryByText(GUIDANCE)).toBeNull();
  view.unmount();
  queryClient.clear();

  // A press that is refused reads the card again, and that reading holds
  // no usable invite: the address was changed since the link was made.
  held = access("none");
  let refuse = false;
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      if (refuse) {
        held = access("none", { last_invite_id: inviteId(1) });
        return refusal(409, "email_in_use");
      }
      held = access("invited");
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  view = renderAs(staff("manager"));
  card = await loadedCard();
  await press(card, "Invite");
  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("New link"));
  refuse = true;
  await press(card, "New link");
  await vi.waitFor(() =>
    expect(alertsIn(card)).toEqual(["Another login already uses this email."]),
  );
  await vi.waitFor(() => expect(buttonsIn(card)).toEqual(["Invite"]));
  expect(hasLink(card)).toBe(false);
  view.unmount();
  queryClient.clear();

  // A reading that fails after the link was made: the card keeps what it
  // held and the link, and says above them that it could not load.
  held = access("none");
  let fails = false;
  const { seen } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, held),
    [INVITE]: () => {
      held = access("invited");
      fails = true;
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderAs(staff("manager"));
  card = await loadedCard();
  await press(card, "Invite");
  await vi.waitFor(() => expect(alertsIn(card)).toEqual([NOT_LOADED]));
  expect(showsLink(card, LINK_PATH)).toBe(true);
  expect(stateOf(card)).toBe("No login");
  expect(buttonsIn(card)).toEqual(["Try again", "Invite", "Copy"]);
  // It stands above the state.
  expect(within(card).getByRole("alert").nextElementSibling?.className).toBe(
    "access-state",
  );
  // Asked again, it reads the state the invite left, and keeps the link.
  fails = false;
  await press(card, "Try again");
  await vi.waitFor(() =>
    expect(buttonsIn(card)).toEqual(["New link", "Disable", "Copy"]),
  );
  expect(alertsIn(card)).toEqual([]);
  expect(showsLink(card, LINK_PATH)).toBe(true);
  expect(seen()).toEqual([ASKED, PORTAL, INVITE, linkOf(1), PORTAL, PORTAL]);
});

// protects=M3-5, "its words for a wait and for a failure are those the vendor's page has for its other cards": while its reading is on its way the card says "Loading portal access…" under its lines, and when the reading failed "Could not load the portal access." with a way to try again, in the card and with the vendor still shown; neither a wait nor a failure offers a button of a state or shows a state;
// fails_when=the card says other words for a wait or a failure, shows a state or a button of one before its reading is answered, a failure is shown as "No login", a 404 of the reading is taken for a state, the whole page says that it is loading or failed for the card's sake, or "Try again" does not ask again;
// no_claim=the answers are given by the test.
test("the card says that it is loading and that it failed, in its own place", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  let view = renderAs(staff("admin"));
  let card = await cardOf();
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(partsOf(card)).toEqual([
    ["h2.vendor-heading", "Portal access"],
    ["p.access-line", SENDS_NOTHING],
    ["p.access-line", `Vendors sign in at ${signInAddress(ADMIN.company.id)}`],
    ["p.status", LOADING],
  ]);
  expect(buttonsIn(card)).toEqual([]);
  // The vendor is shown, and the page says nothing of loading it.
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Evergreen Landscaping",
  );
  expect(screen.queryByText("Loading vendor…")).toBeNull();
  answer?.(json(200, access("none")));
  await vi.waitFor(() => expect(stateOf(card)).toBe("No login"));
  expect(within(card).queryByText(LOADING)).toBeNull();
  view.unmount();
  queryClient.clear();

  // A failure, of the server or of a vendor it does not find, is shown as
  // a failure, never as a state, and can be tried again.
  for (const status of [500, 404]) {
    let fails = true;
    const { seen } = stubFetch({
      [DETAIL]: () => json(200, vendor()),
      [PORTAL]: () =>
        fails
          ? json(status, { detail: "not found" })
          : json(200, access("disabled")),
    });
    view = renderAs(staff("admin"));
    card = await cardOf();
    await vi.waitFor(() => expect(alertsIn(card)).toEqual([NOT_LOADED]));
    expect(partsOf(card)).toEqual([
      ["h2.vendor-heading", "Portal access"],
      ["p.access-line", SENDS_NOTHING],
      [
        "p.access-line",
        `Vendors sign in at ${signInAddress(ADMIN.company.id)}`,
      ],
      ["p.error", NOT_LOADED],
    ]);
    expect(buttonsIn(card)).toEqual(["Try again"]);
    expect(card.querySelector(".pill")).toBeNull();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
      "Evergreen Landscaping",
    );
    expect(screen.queryByText("Could not load the vendor.")).toBeNull();
    fails = false;
    await press(card, "Try again");
    await vi.waitFor(() => expect(stateOf(card)).toBe("Disabled"));
    expect(alertsIn(card)).toEqual([]);
    expect(buttonsIn(card)).toEqual(["Enable"]);
    expect(seen()).toEqual([ASKED, PORTAL, PORTAL]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-5 criterion 12, "the sentence for a vendor with no email": a vendor whose record holds no address, or an empty one, reads "This vendor has no email on file." in the card, for every role, and is offered no invite: no "Invite", "New link" or "Reset link"; the buttons that turn the access off and on stay, since a person ends a vendor's access by disabling the login; a vendor with an address does not read the sentence;
// fails_when=a vendor with no email is offered "Invite", "New link" or "Reset link", does not read the sentence, reads it as an alert before any press, loses "Disable" or "Enable" with its address, or a vendor with an address reads the sentence;
// no_claim=the answers are given by the test: that the server refuses the invite of a vendor with no email is the server's tests'. Whether an address is one a letter could reach is not looked at.
test("a vendor with no email reads the sentence and is offered no invite", async () => {
  const without: Record<Portal, string[]> = {
    none: [],
    invited: ["Disable"],
    active: ["Disable"],
    disabled: ["Enable"],
  };
  for (const email of [null, "", "   "]) {
    for (const state of STATES) {
      stubFetch({
        [DETAIL]: () => json(200, vendor({ email })),
        [PORTAL]: () => json(200, access(state)),
      });
      const view = renderAs(staff("manager"));
      const card = await loadedCard();
      const where = `${JSON.stringify(email)} ${state}`;
      expect(buttonsIn(card), where).toEqual(without[state]);
      // The sentence stands under the state, as a line and no alert.
      const sentence = within(card).getByText(NO_EMAIL);
      expect(sentence.tagName, where).toBe("P");
      expect(sentence.className, where).toBe("access-line");
      expect(sentence.previousElementSibling?.className, where).toBe(
        "access-state",
      );
      expect(alertsIn(card), where).toEqual([]);
      view.unmount();
      queryClient.clear();
    }
  }

  // For a role that is offered no button too.
  stubFetch({
    [DETAIL]: () => json(200, vendor({ email: null })),
    [PORTAL]: () => json(200, access("none")),
  });
  const quiet = renderAs(staff("read_only"));
  let card = await loadedCard();
  expect(within(card).getByText(NO_EMAIL)).toBeTruthy();
  expect(buttonsIn(card)).toEqual([]);
  quiet.unmount();
  queryClient.clear();

  // A vendor with an address: no such sentence, and the invite is offered.
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, access("none")),
  });
  renderAs(staff("manager"));
  card = await loadedCard();
  expect(within(card).queryByText(NO_EMAIL)).toBeNull();
  expect(buttonsIn(card)).toEqual(["Invite"]);
});

// protects=M3-5, "after `Licenses` and before `PaymentsByYear`": the card stands after the card of the licenses and before the year's payments, whose field Year stands above its own card, and it is no card that scrolls: the page keeps its four cards of that kind, and its seven for a vendor with bills; and the page's buttons, read whole with the card's reading answered, are the three that open a form and the card's own, for the roles that are offered each;
// fails_when=the card is drawn before the licenses, after the year's payments or after the bills, is given the class `table-card` so that the page has a fifth or an eighth such card, or a role is offered another button on the page than its own;
// no_claim=the answers are given by the test; where the card stands in a window is judged from the photographs.
test("the card stands after the licenses and before the payments by year, and is no card that scrolls", async () => {
  const years: VendorDetail["by_year"] = [
    {
      year: 2026,
      threshold: null,
      associations: [
        {
          association: {
            id: "01960000-0000-7000-8000-0000000000a1",
            name: "Abbott Townhomes",
          },
          paid_cents: 150000,
          reached: null,
        },
      ],
      paid_cents: 150000,
    },
  ];
  const opening = [
    "Record a tax form",
    "Record a certificate",
    "Record a license",
  ];
  for (const [role, buttons] of [
    ["manager", [...opening, "Invite"]],
    ["accountant", opening],
    ["read_only", []],
  ] as const) {
    for (const byYear of [[], years]) {
      stubFetch({
        [DETAIL]: () => json(200, vendor({ by_year: byYear })),
        [PORTAL]: () => json(200, access("none")),
      });
      const view = renderAs(staff(role));
      const card = await loadedCard();
      const where = `${role}, ${byYear.length} years`;

      // After the licenses.
      const before = card.previousElementSibling;
      expect(before?.className, where).toBe("table-card vendor-record");
      expect(before?.querySelector("h2")?.textContent, where).toBe("Licenses");
      // Before the year's payments: its field, where the vendor has a year,
      // and then its card.
      const yearsCard = screen
        .getByRole("heading", { level: 2, name: "Payments by year" })
        .closest("div.table-card");
      if (byYear.length === 0) {
        expect(card.nextElementSibling, where).toBe(yearsCard);
      } else {
        expect(card.nextElementSibling?.className, where).toBe("filters");
        expect(card.nextElementSibling?.nextElementSibling, where).toBe(
          yearsCard,
        );
      }
      // The cards that scroll are the four they were.
      expect(
        Array.from(
          view.container.querySelectorAll("div.table-card"),
          (one) => one.querySelector("h2.vendor-heading")?.textContent,
        ),
        where,
      ).toEqual(["Tax form", "Insurance", "Licenses", "Payments by year"]);
      expect(card.classList.contains("table-card"), where).toBe(false);
      // Every heading of a card, in the page's order.
      expect(
        screen
          .getAllByRole("heading", { level: 2 })
          .map((heading) => heading.textContent),
        where,
      ).toEqual([
        "Tax form",
        "Insurance",
        "Licenses",
        "Portal access",
        "Payments by year",
      ]);
      // The page's buttons, whole.
      expect(
        screen.queryAllByRole("button").map((button) => button.textContent),
        where,
      ).toEqual(buttons);
      view.unmount();
      queryClient.clear();
    }
  }
});

// protects=nothing the server sends is set as HTML: a login's address and a sign-up link's path that hold markup are shown as the text they are;
// fails_when=a `<b>` or an `<i>` of an answer becomes an element of the page;
// no_claim=one vendor, answered by the test; the server stores an address as text and sends it as text.
test("a login address and a link that hold markup are shown as text", async () => {
  const address = "<b>billing</b>@example.com";
  let held = access("active", { login_email: address });
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      held = access("active", {
        login_email: address,
        last_invite_id: inviteId(2),
        invite: { id: inviteId(2), expires_at: EXPIRES_AT, kind: "reset" },
      });
      return invited(2, "reset");
    },
    [linkOf(2)]: () => json(200, { path: `${LINK_PATH}<i>made up</i>` }),
  });
  const { container } = renderAs(staff("admin"));
  const card = await loadedCard();
  expect(within(card).getByText(/Signs in as/).textContent).toBe(
    `Signs in as ${address}.`,
  );
  await press(card, "Reset link");
  await vi.waitFor(() =>
    expect(showsLink(card, `${LINK_PATH}<i>made up</i>`)).toBe(true),
  );
  expect(container.querySelector("b")).toBeNull();
  expect(container.querySelector("i")).toBeNull();
});

// protects=M3-5, "the link shown as it is shown there": "Copy" writes the link's whole address to the clipboard where the browser has one, and otherwise selects the field's text for the person to copy by hand;
// fails_when=the button writes another text than the field's, selects nothing where there is no clipboard, or selects the text although it was written to the clipboard;
// no_claim=jsdom has no clipboard: the one of this test is the test's own.
test("Copy writes the link to the clipboard, or selects the field's text without one", async () => {
  let held = access("none");
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () => {
      held = access("invited");
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderAs(staff("admin"));
  const card = await loadedCard();
  await press(card, "Invite");
  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  // The card has been read again, and still shows the link.
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("New link"));
  const field = within(card).getByLabelText("Sign-up link") as HTMLInputElement;
  const length = `${window.location.origin}${LINK_PATH}`.length;
  const copy = within(card).getByRole("button", { name: "Copy" });

  // No clipboard, as on a page served over plain HTTP: the text is selected.
  expect(navigator.clipboard).toBeUndefined();
  field.setSelectionRange(3, 3);
  fireEvent.click(copy);
  await vi.waitFor(() => expect(field.selectionEnd).toBe(length));
  expect(field.selectionStart).toBe(0);

  // With a clipboard: the address is written to it, and nothing is selected.
  field.setSelectionRange(0, 0);
  const written: boolean[] = [];
  const writeText = vi.fn(async (text: string) => {
    written.push(text === field.value);
  });
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  fireEvent.click(copy);
  await vi.waitFor(() => expect(written).toEqual([true]));
  await settled();
  expect(field.selectionEnd).toBe(0);
});

// protects=a press is one press: while a command is on its way the card's buttons are disabled, and a second press sends nothing;
// fails_when=a button can be pressed while the invite is on its way, or a second press sends a second invite;
// no_claim=the answer is held back by the test.
test("while a press is on its way the buttons are disabled, and a second press sends nothing", async () => {
  let release: ((response: Response) => void) | undefined;
  let held = access("invited");
  const { calls } = stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () => json(200, held),
    [INVITE]: () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
    [linkOf(2)]: () => json(200, { path: LINK_PATH }),
  });
  renderAs(staff("manager"));
  const card = await loadedCard();
  await press(card, "New link");
  await vi.waitFor(() => expect(release).toBeDefined());
  expect(
    within(card)
      .getAllByRole("button")
      .map((button) => (button as HTMLButtonElement).disabled),
  ).toEqual([true, true]);
  // Pressed as they stand, disabled.
  await userEvent.click(within(card).getByRole("button", { name: "New link" }));
  await userEvent.click(within(card).getByRole("button", { name: "Disable" }));
  expect(await sentTo(calls, INVITE_PATH)).toHaveLength(1);
  expect(await sentTo(calls, ACCESS_PATH)).toHaveLength(0);
  held = access("invited", {
    last_invite_id: inviteId(2),
    invite: { id: inviteId(2), expires_at: EXPIRES_AT, kind: "new" },
  });
  release?.(invited(2));
  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  await vi.waitFor(() =>
    expect(
      within(card)
        .getAllByRole("button")
        .map((button) => (button as HTMLButtonElement).disabled),
    ).toEqual([false, false, false]),
  );
});

// protects=the day a link expires is the UTC day of the time the server sends, in words, and reads the same to a reader in Los Angeles and to one in Kolkata, in the state's sentence and under a link that was made; no time as stored stands in the card;
// fails_when=the day is written through the reader's zone, so that a reader west of UTC sees the day before or one east of it the day after, or the card prints the time as it came;
// no_claim=two zones are not every zone; the answers are given by the test.
test.each([
  // The evening of Dec 2 in Los Angeles, and the morning of Dec 3 in Kolkata.
  ["2026-12-03T01:30:00.000000Z"],
  // The afternoon of Dec 3 in Los Angeles, and the night of Dec 4 in Kolkata.
  ["2026-12-03T20:00:00.000000Z"],
])(
  "the day a link expires, %s, reads the same in two zones",
  async (expires) => {
    const texts: string[] = [];
    for (const zone of ["America/Los_Angeles", "Asia/Kolkata"]) {
      zoneForThisTest(zone);
      let held = access("none");
      stubFetch({
        [DETAIL]: () => json(200, vendor()),
        [PORTAL]: () => json(200, held),
        [INVITE]: () => {
          held = access("invited", {
            invite: { id: inviteId(1), expires_at: expires, kind: "new" },
          });
          return json(200, {
            outcome: "executed",
            audit_id: "01960000-0000-7000-8000-0000000000d1",
            result: {
              invite_id: inviteId(1),
              expires_at: expires,
              kind: "new",
            },
          });
        },
        [linkOf(1)]: () => json(200, { path: LINK_PATH }),
      });
      const view = renderAs(staff("manager"));
      const card = await loadedCard();
      await press(card, "Invite");
      await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
      await vi.waitFor(() =>
        expect(stateOf(card), zone).toBe("Invited, link expires Dec 3, 2026"),
      );
      expect(within(card).getByText(GUIDANCE), zone).toBeTruthy();
      expect(card.textContent, zone).not.toMatch(/[0-9]{4}-[0-9]{2}-[0-9]{2}/);
      texts.push(card.textContent ?? "");
      view.unmount();
      queryClient.clear();
    }
    expect(texts[1]).toBe(texts[0]);
  },
);

/**
 * The style sheet as the file holds it, without its comments. It is read
 * from the disk, as styles.test.ts reads it: Vitest gives a test that
 * imports a style sheet an empty text. The tests run in Node, whose types
 * the screens do not have, so the two functions used are described here.
 */
function styleSheet(): string {
  type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
  const node = globalThis as unknown as {
    process: {
      cwd(): string;
      getBuiltinModule(name: "node:fs"): FileSystem;
    };
  };
  return node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "");
}

/** The rules of the block for paper: each selector with what its rule
 * declares. */
function paperRules(): [string, Record<string, string>][] {
  const sheet = styleSheet();
  const start = sheet.indexOf("@media print");
  expect(start).toBeGreaterThan(-1);
  // The block for paper is the last of the file.
  expect(sheet.indexOf("@media", start + 1)).toBe(-1);
  const rules: [string, Record<string, string>][] = [];
  for (const [, selectors, body] of sheet
    .slice(sheet.indexOf("{", start) + 1)
    .matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const declared: Record<string, string> = {};
    for (const declaration of (body ?? "").split(";")) {
      const colon = declaration.indexOf(":");
      if (colon > 0) {
        declared[declaration.slice(0, colon).trim()] = declaration
          .slice(colon + 1)
          .trim();
      }
    }
    for (const selector of (selectors ?? "").split(",")) {
      rules.push([selector.trim().replace(/\s+/g, " "), declared]);
    }
  }
  return rules;
}

// protects=M3-5 criterion 12 and look rule 7, "on paper the heading, the state and the lines and no button": the card is named in the style sheet's block for paper, where it is no card, and of what the card draws, with a link shown, a refusal said and a reading that failed, the block does not display one button, nothing of the link and no message, while the heading, each line and the state are displayed;
// fails_when=the card is taken out of the block for paper or keeps its border, its ground, its corners or its shadow there, the block does not hide the card's buttons, its link or what a press or a failed reading said, a button of the card is drawn outside the elements the block hides, or the block hides the heading, a line or the state;
// no_claim=the style sheet is read as text and held against the elements jsdom draws: what a browser computes under print media is the browser file's. A rule of another page that reached into the card would not be seen here.
test("on paper the card prints its heading, its lines and its state, and no button, no link and no message", async () => {
  const paper = paperRules();
  /** What the rules for paper that name `selector` declare for it. */
  const declared = (selector: string): Record<string, string> => {
    const found: Record<string, string> = {};
    for (const [one, rule] of paper) {
      if (one === selector) {
        Object.assign(found, rule);
      }
    }
    return found;
  };
  // On paper it is no card, and it is still drawn.
  expect(declared(".vendor-access")).toEqual({
    "padding-bottom": "0",
    border: "0",
    "border-radius": "0",
    background: "none",
    "box-shadow": "none",
  });
  // What the block does not display of the card, by the rules that name it.
  const hidden = paper
    .filter(
      ([selector, rule]) =>
        selector.startsWith(".vendor-access") && rule.display === "none",
    )
    .map(([selector]) => selector);
  expect(hidden).toEqual([
    ".vendor-access > .row-actions",
    ".vendor-access > .sign-up-link",
    ".vendor-access > .error",
  ]);
  // And nothing else of the block declares a display for the card.
  expect(
    paper
      .filter(
        ([selector, rule]) =>
          selector.startsWith(".vendor-access") && "display" in rule,
      )
      .map(([selector]) => selector),
  ).toEqual(hidden);

  // The card with everything it can hold: a link, a refusal, and a reading
  // that failed after them.
  let held = access("active");
  let fails = false;
  stubFetch({
    [DETAIL]: () => json(200, vendor()),
    [PORTAL]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, held),
    [INVITE]: () => {
      held = access("active", {
        last_invite_id: inviteId(1),
        invite: { id: inviteId(1), expires_at: EXPIRES_AT, kind: "reset" },
      });
      return invited(1, "reset");
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    [ACCESS]: () => {
      fails = true;
      return refusal(403, "forbidden");
    },
  });
  renderAs(staff("admin"));
  const card = await loadedCard();
  await press(card, "Reset link");
  await vi.waitFor(() => expect(showsLink(card, LINK_PATH)).toBe(true));
  await vi.waitFor(() => expect(buttonsIn(card)).toContain("Copy"));
  await press(card, "Disable");
  await vi.waitFor(() =>
    expect(alertsIn(card)).toEqual([NOT_LOADED, NOT_ALLOWED]),
  );
  expect(buttonsIn(card)).toEqual([
    "Try again",
    "Reset link",
    "Disable",
    "Copy",
  ]);

  /** Whether the block for paper leaves an element of the card out: it or
   * an element around it, inside the card, is named by a rule that does
   * not display it. */
  const notPrinted = (element: Element): boolean => {
    for (
      let at: Element | null = element;
      at !== null && at !== card;
      at = at.parentElement
    ) {
      if (hidden.some((selector) => at?.matches(selector))) {
        return true;
      }
    }
    return false;
  };
  // No button, nothing of the link and no message.
  const buttons = within(card).getAllByRole("button");
  expect(buttons).toHaveLength(4);
  expect(buttons.map(notPrinted)).toEqual([true, true, true, true]);
  const link = card.querySelector(".sign-up-link");
  expect(link).not.toBeNull();
  expect(
    Array.from(link?.querySelectorAll("*") ?? [], notPrinted).every(Boolean),
  ).toBe(true);
  expect(link !== null && notPrinted(link)).toBe(true);
  expect(within(card).getAllByRole("alert").map(notPrinted)).toEqual([
    true,
    true,
  ]);
  // The heading, the lines and the state are printed, and they are all
  // that is.
  expect(
    partsOf(card)
      .filter((_, place) => !notPrinted(card.children[place] as Element))
      .map(([element, text]) => [element, text]),
  ).toEqual([
    ["h2.vendor-heading", "Portal access"],
    ["p.access-line", SENDS_NOTHING],
    ["p.access-line", `Vendors sign in at ${signInAddress(ADMIN.company.id)}`],
    ["p.access-line", `Signs in as ${LOGIN_EMAIL}.`],
    ["p.access-state", "Active"],
  ]);
});

/** A source without its comments: those between a slash and a star, a
 * page's own among them, and the lines that are a comment. */
function code(source: string): string {
  return source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
}

// protects=look rule 5 for the card: the words and the class of a state of a vendor's access are the one table's, the owner's, which the page asks of `web/src/states.ts`: the page writes none of the three words and no class of a pill, and it writes its two sentences for a link and for a change in a vendor's words;
// fails_when=`Vendor.tsx` writes "No login", "Active" or "Disabled" as a text of its own, writes the class of a pill of a colour, no longer names `OWNER_ACCESS` or `pillClass`, or says "owner" or "list" in a sentence of the card;
// no_claim=the source is read as text, without its comments: a word put together from parts would not be seen. That the table holds the three words is `states.test.ts`'s.
test("the page takes a state's words and class from the one table, and writes none", () => {
  const page = code(vendorSource);
  expect(page.length).toBeGreaterThan(2000);
  expect(page).toMatch(/\bOWNER_ACCESS\.(active|disabled|none)\b/);
  expect(page).toMatch(/\bpillClass\(/);
  // One of the three words as a text of the code, or between two tags.
  const written = /["'`>]\s*(No login|Active|Disabled)\s*["'`<]/;
  expect(page).not.toMatch(written);
  expect(page).not.toMatch(/pill (blue|green|amber|grey|red)\b/);
  // The scan sees a word written as a text and between two tags.
  expect('return "No login";').toMatch(written);
  expect("<span>Active</span>").toMatch(written);
  expect("<td>\n  Disabled\n</td>").toMatch(written);
  // The card's own sentences name a vendor and a card.
  expect(page).toContain(CHANGED);
  expect(page).toContain(NO_EMAIL);
  expect(page).not.toMatch(/The list has been refreshed/);
  expect(page).not.toMatch(/Give this link to the owner/);
  expect(page).not.toMatch(/This person has no email/);
});
