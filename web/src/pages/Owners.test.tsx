// The card of this file, test_owners_page_actions, which covers every test in it:
// protects=staff see the right actions for each state and get a link to hand over, every time they ask;
// fails_when=a button shows to the wrong role or state, the link is missing, or a repeated action, such as a second reset link, replays an old answer;
// no_claim=requests are stubbed.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { Owners } from "./Owners";

type Owner = components["schemas"]["OwnerOut"];
type Role = StaffUser["role"];
type State = Owner["portal"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/owners`;
const LIST_PATH = `/api/associations/${ASSOCIATION_ID}/owners`;
const LIST = `GET ${LIST_PATH}`;
const INVITE_PATH = "/api/commands/invite_owner";
const ACCESS_PATH = "/api/commands/set_portal_access";
const INVITE = `POST ${INVITE_PATH}`;
const ACCESS = `POST ${ACCESS_PATH}`;

const CHANGED = "This has changed. The list has been refreshed.";
const NOT_SAVED = "Could not save. Try again.";

const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
const STATES: State[] = ["none", "invited", "active", "disabled"];

const EXPIRES_AT = "2026-12-03T17:45:12.000001Z";
// Made up for these tests: it is no token of any server.
const LINK_PATH = "/portal/activate#token=made-up:for-the:test";

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    label: `${role}${number}@alder.example.com`,
    role,
  };
}

function inviteId(number: number): string {
  return `01960000-0000-7000-8000-0000000000e${number}`;
}

/** An owner in `state`, as the list gives one. Each number is a person
 * and a unit of their own. */
function owner(
  number: number,
  state: State,
  changes: Partial<Owner> = {},
): Owner {
  const invited = state === "invited";
  return {
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `10${number}`,
    },
    person: {
      id: `01960000-0000-7000-8000-0000000000c${number}`,
      full_name: `Owner Number ${number}`,
      email: `owner${number}@example.com`,
    },
    portal: state,
    access_changed_at:
      state === "disabled" ? "2026-11-20T10:00:00.000000Z" : null,
    last_invite_id: state === "none" ? null : inviteId(number),
    invite: invited
      ? { id: inviteId(number), expires_at: EXPIRES_AT, kind: "new" }
      : null,
    ...changes,
  };
}

function page(items: Owner[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** The page as a signed-in user sees it: the session App fills is set. */
function renderPage(user: StaffUser | null = ADMIN) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    PAGE,
    <Routes>
      <Route path="/associations/:associationId/owners" element={<Owners />} />
    </Routes>,
  );
}

async function rowOf(item: Owner): Promise<HTMLElement> {
  const row = (await screen.findByText(item.person.full_name)).closest("tr");
  if (!row) {
    throw new Error(`no row for ${item.person.full_name}`);
  }
  return row;
}

function buttonsIn(row: HTMLElement): string[] {
  return within(row)
    .queryAllByRole("button")
    .map((button) => button.textContent ?? "");
}

function cellTexts(row: HTMLElement): string[] {
  return within(row)
    .getAllByRole("cell")
    .map((cell) => cell.textContent ?? "");
}

async function press(row: HTMLElement, name: string) {
  await userEvent.click(within(row).getByRole("button", { name }));
}

type Sent = { idempotency_key: string; payload: Record<string, unknown> };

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
  return `POST /api/portal-invites/${inviteId(number)}/link`;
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

function linkField(row: HTMLElement): HTMLInputElement {
  return within(row).getByLabelText("Sign-up link") as HTMLInputElement;
}

// Each state's text and buttons, by role, and the link a staff member is
// given to hand over.
test("test_owners_page_actions", async () => {
  const everyState = STATES.map((state, index) => owner(index + 1, state));
  const noEmail = owner(5, "none", {
    person: { ...owner(5, "none").person, email: null },
  });
  // Per state: what the Portal access cell reads, and the buttons an admin
  // and a manager are offered.
  const access: Record<State, string> = {
    none: "No login",
    invited: "Invited, link expires Dec 3, 2026",
    active: "Active",
    disabled: "Disabled",
  };
  const offered: Record<State, string[]> = {
    none: ["Invite"],
    invited: ["New link", "Disable"],
    active: ["Reset link", "Disable"],
    disabled: ["Enable"],
  };
  for (const role of ROLES) {
    stubFetch({ [LIST]: () => json(200, page([...everyState, noEmail])) });
    const view = renderPage(staff(role));
    const mayAct = role === "admin" || role === "manager";
    for (const item of everyState) {
      const row = await rowOf(item);
      expect(cellTexts(row).slice(0, 4), `${role} ${item.portal}`).toEqual([
        item.unit.label,
        item.person.full_name,
        item.person.email,
        access[item.portal],
      ]);
      expect(buttonsIn(row), `${role} ${item.portal}`).toEqual(
        mayAct ? offered[item.portal] : [],
      );
      // No link is shown and nothing is said until a person acts.
      expect(within(row).queryByLabelText("Sign-up link")).toBeNull();
      expect(within(row).queryByRole("alert")).toBeNull();
    }
    // A person with no email: no button for anyone, and the cell says why.
    const row = await rowOf(noEmail);
    expect(cellTexts(row)[2]).toBe("No email on file");
    expect(buttonsIn(row), role).toEqual([]);
    // Under the heading, for every role: where the owners of the staff
    // member's company sign in, as a whole address.
    expect(screen.getByText(/Owners sign in at/).textContent, role).toBe(
      `Owners sign in at ${window.location.origin}/portal/signin/${ADMIN.company.id}`,
    );
    view.unmount();
    queryClient.clear();
  }
  // The address is the company's of whoever is signed in.
  const elsewhere = "01960000-0000-7000-8000-00000000000b";
  stubFetch({ [LIST]: () => json(200, page([])) });
  const other = renderPage({
    ...staff("read_only"),
    company: { id: elsewhere, name: "Birch Management" },
  });
  expect(await screen.findByText("No owners on file.")).toBeTruthy();
  const address = screen.getByText(/Owners sign in at/);
  expect(address.textContent).toBe(
    `Owners sign in at ${window.location.origin}/portal/signin/${elsewhere}`,
  );
  expect(window.location.origin).toMatch(/^https?:\/\/[^/]+$/);
  expect(
    screen
      .getByRole("heading", { name: "Owners" })
      .compareDocumentPosition(address) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  other.unmount();
  queryClient.clear();

  // "Invite" calls the command, takes the link, and shows it in the row:
  // the whole address, a button to copy it, and the day it expires.
  const fresh = owner(1, "none");
  let list = page([fresh, owner(2, "active")]);
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      list = page([owner(1, "invited"), owner(2, "active")]);
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderPage(staff("manager"));
  const row = await rowOf(fresh);
  await press(row, "Invite");

  const field = await within(row).findByLabelText("Sign-up link");
  expect((field as HTMLInputElement).value).toBe(
    `${window.location.origin}${LINK_PATH}`,
  );
  expect((field as HTMLInputElement).readOnly).toBe(true);
  expect(
    within(row).getByText(
      "Give this link to the owner. It works once and expires on Dec 3, 2026.",
    ),
  ).toBeTruthy();
  // The list was fetched again, and the row now offers a new link.
  await vi.waitFor(() =>
    expect(buttonsIn(row)).toEqual(["New link", "Disable", "Copy"]),
  );
  expect(cellTexts(row)[3]).toBe("Invited, link expires Dec 3, 2026");
  expect(within(row).queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    `${LIST}?limit=50`,
    INVITE,
    linkOf(1),
    `${LIST}?limit=50`,
  ]);
  const [first] = await sentTo(calls, INVITE_PATH);
  expect(first?.payload).toEqual({ person_id: fresh.person.id });
  // The taking of a link names the invite in its address and sends no body.
  const taking = calls.find((request) => request.url.endsWith("/link"));
  expect(await taking?.text()).toBe("");
});

// A second "Reset link", made after the first link was used and the row is
// back in the state it was in, sends a new key: the newest invite changed.
test("a second reset link, after the first was used, sends a new key", async () => {
  // Active, with the invite that set the password as the newest.
  let list = page([owner(1, "active", { last_invite_id: inviteId(1) })]);
  let made = 1;
  const { calls } = stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      made += 1;
      // The reset invite is usable beside the active login.
      list = page([
        owner(1, "active", {
          last_invite_id: inviteId(made),
          invite: { id: inviteId(made), expires_at: EXPIRES_AT, kind: "reset" },
        }),
      ]);
      return invited(made, "reset");
    },
    [linkOf(2)]: () => json(200, { path: `${LINK_PATH}-2` }),
    [linkOf(3)]: () => json(200, { path: `${LINK_PATH}-3` }),
  });
  renderPage();
  const row = await rowOf(owner(1, "active"));

  await press(row, "Reset link");
  await vi.waitFor(() =>
    expect(linkField(row).value).toBe(
      `${window.location.origin}${LINK_PATH}-2`,
    ),
  );
  // The owner uses the link: the row is active again with no usable
  // invite, exactly as before but for its newest invite. The list is
  // fetched again, as it is when the page is opened anew.
  list = page([owner(1, "active", { last_invite_id: inviteId(2) })]);
  await queryClient.refetchQueries({ queryKey: ["owners", ASSOCIATION_ID] });
  await vi.waitFor(() => expect(cellTexts(row)[3]).toBe("Active"));
  expect(buttonsIn(row)).toEqual(["Reset link", "Disable", "Copy"]);
  await press(row, "Reset link");
  await vi.waitFor(() =>
    expect(linkField(row).value).toBe(
      `${window.location.origin}${LINK_PATH}-3`,
    ),
  );

  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent).toHaveLength(2);
  expect(sent[0]?.payload).toEqual(sent[1]?.payload);
  expect(sent[0]?.idempotency_key).not.toBe(sent[1]?.idempotency_key);
});

// A retry of a call whose answer was lost reuses its key; a second link
// made after the first is shown sends a new one.
test("a retry of a lost answer sends the same key, and a second link a new one", async () => {
  let list = page([owner(1, "none")]);
  let answers = 0;
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      answers += 1;
      if (answers === 1) {
        return noAnswer();
      }
      list = page([owner(1, "invited", { last_invite_id: inviteId(answers) })]);
      return invited(answers);
    },
    [linkOf(2)]: () => json(200, { path: `${LINK_PATH}-2` }),
    [linkOf(3)]: () => json(200, { path: `${LINK_PATH}-3` }),
  });
  renderPage();
  const row = await rowOf(owner(1, "none"));

  // No answer: the row says so, shows no link, and the list is left as it
  // is, so that the same button means the same call.
  await press(row, "Invite");
  expect((await within(row).findByRole("alert")).textContent).toBe(NOT_SAVED);
  expect(within(row).queryByLabelText("Sign-up link")).toBeNull();
  expect(seen()).toEqual([`${LIST}?limit=50`, INVITE]);

  // Pressed again: the same key, and this time the link is shown.
  await press(row, "Invite");
  await vi.waitFor(() =>
    expect(linkField(row).value).toBe(
      `${window.location.origin}${LINK_PATH}-2`,
    ),
  );
  expect(within(row).queryByRole("alert")).toBeNull();
  await vi.waitFor(() => expect(buttonsIn(row)).toContain("New link"));

  // A second link, made after the first is shown: a new key, and the new
  // link takes the place of the first.
  await press(row, "New link");
  await vi.waitFor(() =>
    expect(linkField(row).value).toBe(
      `${window.location.origin}${LINK_PATH}-3`,
    ),
  );

  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent).toHaveLength(3);
  expect(sent[1]?.idempotency_key).toBe(sent[0]?.idempotency_key);
  expect(sent[2]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);
  // A key is one the page made with keyFor: a UUID.
  expect(sent[0]?.idempotency_key).toMatch(/^[0-9a-f-]{36}$/);
});

// "Disable" and "Enable" call set_portal_access and fetch the list again;
// "Disable", sent again after access_changed_at has changed, sends a new key.
test("Disable and Enable change access, and a later Disable sends a new key", async () => {
  const shutAt = "2026-11-26T09:00:00.000000Z";
  const openedAt = "2026-11-26T09:05:00.000000Z";
  // The same person, with the same newest invite, in three states.
  const active = owner(1, "active", { access_changed_at: null });
  let list = page([active]);
  const { calls, seen } = stubFetch({
    [LIST]: () => json(200, list),
    [ACCESS]: async (request) => {
      const { payload } = (await request.clone().json()) as Sent;
      list = page([
        payload.active
          ? // Enabled elsewhere and signed up again: active, as it was
            // at first, but for the time its access last changed.
            owner(1, "active", { access_changed_at: openedAt })
          : owner(1, "disabled", { access_changed_at: shutAt }),
      ]);
      return accessSet(payload.active === true);
    },
  });
  renderPage(staff("manager"));
  const row = await rowOf(active);

  await press(row, "Disable");
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Enable"]));
  expect(cellTexts(row)[3]).toBe("Disabled");
  await press(row, "Enable");
  await vi.waitFor(() =>
    expect(buttonsIn(row)).toEqual(["Reset link", "Disable"]),
  );
  await press(row, "Disable");
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Enable"]));

  const sent = await sentTo(calls, ACCESS_PATH);
  expect(sent.map((call) => call.payload)).toEqual([
    { person_id: active.person.id, active: false },
    { person_id: active.person.id, active: true },
    { person_id: active.person.id, active: false },
  ]);
  // The two disablings carry the same payload and are two acts: the time
  // the access last changed is part of what a key belongs to.
  expect(sent[2]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);
  expect(sent[1]?.idempotency_key).not.toBe(sent[0]?.idempotency_key);
  // The list was fetched again after each.
  expect(seen().filter((call) => call.startsWith(LIST))).toHaveLength(4);
  expect(within(row).queryByRole("alert")).toBeNull();
});

// Each refusal is explained in the row it belongs to.
test("each refusal shows its message", async () => {
  const cases: [number, string, string, boolean][] = [
    [409, "no_email", "This person has no email on file.", false],
    [409, "not_an_owner", "This person does not own a home today.", false],
    [409, "login_disabled", "This login is disabled. Enable it first.", false],
    [409, "email_in_use", "Another login already uses this email.", false],
    [409, "no_access", CHANGED, true],
    [403, "forbidden", "Your role cannot do this.", false],
    [404, "not_found", NOT_SAVED, false],
    [409, "something_else", NOT_SAVED, false],
    [500, "internal_error", NOT_SAVED, false],
    // A code of the table under another status is not that refusal.
    [422, "no_email", NOT_SAVED, false],
  ];
  for (const [status, code, message, refreshed] of cases) {
    const target = owner(1, "active");
    const { seen } = stubFetch({
      [LIST]: () => json(200, page([target, owner(2, "none")])),
      [INVITE]: () => refusal(status, code),
      [ACCESS]: () => refusal(status, code),
    });
    const view = renderPage();
    const row = await rowOf(target);
    for (const button of ["Reset link", "Disable"]) {
      await press(row, button);
      const alert = await within(row).findByRole("alert");
      expect(alert.textContent, `${status} ${code} ${button}`).toBe(message);
    }
    // Said in that row and no other, and no link is shown.
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(within(row).queryByLabelText("Sign-up link")).toBeNull();
    await settled();
    expect(
      seen().filter((call) => call.startsWith(LIST)).length,
      `${status} ${code}`,
    ).toBe(refreshed ? 3 : 1);
    view.unmount();
    queryClient.clear();
  }

  // The invite was made and its link could not be taken: a 404 says the row
  // has changed, a 403 that the role may not, anything else to try again.
  // The list is fetched again each time, since the command was carried out.
  const linkCases: [() => Response, string][] = [
    [() => json(404, { detail: "not found" }), CHANGED],
    [() => json(403, { detail: "forbidden" }), "Your role cannot do this."],
    [() => json(500, { detail: "Server error" }), NOT_SAVED],
    [noAnswer, NOT_SAVED],
  ];
  for (const [answer, message] of linkCases) {
    const target = owner(1, "none");
    const { seen } = stubFetch({
      [LIST]: () => json(200, page([target])),
      [INVITE]: () => invited(1),
      [linkOf(1)]: answer,
    });
    const view = renderPage();
    const row = await rowOf(target);
    await press(row, "Invite");
    const alert = await within(row).findByRole("alert");
    expect(alert.textContent, message).toBe(message);
    expect(within(row).queryByLabelText("Sign-up link")).toBeNull();
    await vi.waitFor(() =>
      expect(seen().filter((call) => call.startsWith(LIST))).toHaveLength(2),
    );
    view.unmount();
    queryClient.clear();
  }
});

// "Copy" writes the address to the clipboard where the browser has one,
// and otherwise selects the field's text.
test("Copy writes to the clipboard, or selects the field's text without one", async () => {
  const target = owner(1, "none");
  stubFetch({
    [LIST]: () => json(200, page([target])),
    [INVITE]: () => invited(1),
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderPage();
  const row = await rowOf(target);
  await press(row, "Invite");
  const field = (await within(row).findByLabelText(
    "Sign-up link",
  )) as HTMLInputElement;
  const address = `${window.location.origin}${LINK_PATH}`;
  const copy = within(row).getByRole("button", { name: "Copy" });

  // No clipboard, as on a page served over plain HTTP: the text is selected.
  expect(navigator.clipboard).toBeUndefined();
  field.setSelectionRange(3, 3);
  fireEvent.click(copy);
  await vi.waitFor(() => expect(field.selectionEnd).toBe(address.length));
  expect(field.selectionStart).toBe(0);

  // With a clipboard: the address is written to it, and nothing is selected.
  field.setSelectionRange(0, 0);
  const writeText = vi.fn(async () => undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  fireEvent.click(copy);
  await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith(address));
  expect(writeText).toHaveBeenCalledTimes(1);
  await settled();
  expect(field.selectionEnd).toBe(0);

  // A clipboard that refuses: the text is selected after all.
  const refused = vi.fn(async () => {
    throw new Error("NotAllowedError");
  });
  vi.stubGlobal("navigator", { clipboard: { writeText: refused } });
  fireEvent.click(copy);
  await vi.waitFor(() => expect(field.selectionEnd).toBe(address.length));
  expect(refused).toHaveBeenCalledTimes(1);
});

// A link that is shown is still shown after the list is fetched again, in
// the row it was made for and in no other.
test("a shown link stays in its row when the list is fetched again", async () => {
  let list = page([owner(1, "none"), owner(2, "active")]);
  const { seen } = stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      list = page([owner(1, "invited"), owner(2, "active")]);
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    [ACCESS]: () => {
      list = page([owner(1, "invited"), owner(2, "disabled")]);
      return accessSet(false);
    },
  });
  renderPage();
  const first = await rowOf(owner(1, "none"));
  const second = await rowOf(owner(2, "active"));
  await press(first, "Invite");
  const address = `${window.location.origin}${LINK_PATH}`;
  await vi.waitFor(() => expect(linkField(first).value).toBe(address));

  // Another row's action fetches the list again: the link is still there.
  await press(second, "Disable");
  await vi.waitFor(() => expect(buttonsIn(second)).toEqual(["Enable"]));
  expect(seen().filter((call) => call.startsWith(LIST))).toHaveLength(3);
  expect(linkField(first).value).toBe(address);
  expect(within(second).queryByLabelText("Sign-up link")).toBeNull();
  expect(
    within(first).getByText(
      "Give this link to the owner. It works once and expires on Dec 3, 2026.",
    ),
  ).toBeTruthy();
});

// A person who owns two units of the association has two rows. The link
// and any message are shown in the row that was pressed, and the other row
// shows the new state after the list is fetched again.
test("a person with two units has the link and the message in the row that was pressed", async () => {
  const person = owner(1, "none").person;
  const twice = (state: State): Owner[] =>
    [1, 2].map((number) => ({
      ...owner(1, state),
      unit: owner(number, state).unit,
      person,
    }));
  const rowsOf = async (): Promise<[HTMLElement, HTMLElement]> => {
    const cells = await screen.findAllByText(person.full_name);
    const [upper, lower, ...more] = cells.map((cell) => cell.closest("tr"));
    if (!upper || !lower || more.length > 0) {
      throw new Error(`${cells.length} rows for ${person.full_name}`);
    }
    return [upper, lower];
  };
  let list = page(twice("none"));
  let refuse = false;
  const { calls } = stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      if (refuse) {
        return refusal(409, "login_disabled");
      }
      list = page(twice("invited"));
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
  });
  renderPage();
  const [first, second] = await rowsOf();
  expect(cellTexts(first).slice(0, 2)).toEqual(["101", person.full_name]);
  expect(cellTexts(second).slice(0, 2)).toEqual(["102", person.full_name]);

  // The second row is pressed: the link is there, and not in the first.
  await press(second, "Invite");
  const address = `${window.location.origin}${LINK_PATH}`;
  await vi.waitFor(() => expect(linkField(second).value).toBe(address));
  expect(within(first).queryByLabelText("Sign-up link")).toBeNull();
  // Both rows show the new state, which is the person's.
  await vi.waitFor(() =>
    expect(buttonsIn(first)).toEqual(["New link", "Disable"]),
  );
  expect(buttonsIn(second)).toEqual(["New link", "Disable", "Copy"]);
  for (const row of [first, second]) {
    expect(cellTexts(row)[3]).toBe("Invited, link expires Dec 3, 2026");
  }

  // A refusal is said in the row that was pressed, the first this time,
  // and the link stays where it was shown.
  refuse = true;
  await press(first, "New link");
  expect((await within(first).findByRole("alert")).textContent).toBe(
    "This login is disabled. Enable it first.",
  );
  expect(within(second).queryByRole("alert")).toBeNull();
  expect(linkField(second).value).toBe(address);
  expect(within(first).queryByLabelText("Sign-up link")).toBeNull();
  // One call for each press, each for the one person.
  const sent = await sentTo(calls, INVITE_PATH);
  expect(sent.map((body) => body.payload)).toEqual([
    { person_id: person.id },
    { person_id: person.id },
  ]);
});

// A link that is shown goes away when that person's access is changed: a
// change of access spends every link made before it.
test("a shown link goes away when the person's access is changed", async () => {
  const address = `${window.location.origin}${LINK_PATH}`;
  const guidance = /Give this link to the owner/;

  // From the row itself.
  let list = page([owner(1, "none"), owner(2, "active")]);
  stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      list = page([owner(1, "invited"), owner(2, "active")]);
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    [ACCESS]: () => {
      list = page([owner(1, "disabled"), owner(2, "active")]);
      return accessSet(false);
    },
  });
  const view = renderPage();
  const row = await rowOf(owner(1, "none"));
  await press(row, "Invite");
  await vi.waitFor(() => expect(linkField(row).value).toBe(address));
  expect(within(row).getByText(guidance)).toBeTruthy();
  await press(row, "Disable");
  await vi.waitFor(() => expect(buttonsIn(row)).toEqual(["Enable"]));
  expect(cellTexts(row)[3]).toBe("Disabled");
  expect(within(row).queryByLabelText("Sign-up link")).toBeNull();
  expect(within(row).queryByText(guidance)).toBeNull();
  expect(within(row).queryByRole("button", { name: "Copy" })).toBeNull();
  view.unmount();
  queryClient.clear();

  // From another row of the same person, who owns two units.
  const person = owner(1, "none").person;
  const twice = (state: State): Owner[] =>
    [1, 2].map((number) => ({
      ...owner(1, state),
      unit: owner(number, state).unit,
      person,
    }));
  list = page(twice("none"));
  stubFetch({
    [LIST]: () => json(200, list),
    [INVITE]: () => {
      list = page(twice("invited"));
      return invited(1);
    },
    [linkOf(1)]: () => json(200, { path: LINK_PATH }),
    [ACCESS]: () => {
      list = page(twice("disabled"));
      return accessSet(false);
    },
  });
  renderPage();
  const cells = await screen.findAllByText(person.full_name);
  const [upper, lower] = cells.map((cell) => cell.closest("tr"));
  if (!upper || !lower || cells.length !== 2) {
    throw new Error(`${cells.length} rows for ${person.full_name}`);
  }
  await press(lower, "Invite");
  await vi.waitFor(() => expect(linkField(lower).value).toBe(address));
  await vi.waitFor(() =>
    expect(buttonsIn(upper)).toEqual(["New link", "Disable"]),
  );
  // The other row is pressed: the link in this one is gone.
  await press(upper, "Disable");
  await vi.waitFor(() => expect(buttonsIn(lower)).toEqual(["Enable"]));
  expect(buttonsIn(upper)).toEqual(["Enable"]);
  expect(within(lower).queryByLabelText("Sign-up link")).toBeNull();
  expect(within(lower).queryByText(guidance)).toBeNull();
  expect(screen.queryByLabelText("Sign-up link")).toBeNull();
});

// The page says what it is doing, what went wrong, and when there is
// nobody to show; and Load more appends the next page.
test("shows its loading, failure and empty texts, and loads more", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    [LIST]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  let view = renderPage();
  expect(screen.getByRole("heading", { name: "Owners" })).toBeTruthy();
  expect(screen.getByText("Loading owners…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(200, page([])));
  expect(await screen.findByText("No owners on file.")).toBeTruthy();
  expect(screen.queryByText("Loading owners…")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  view.unmount();
  queryClient.clear();

  // A failure is shown as a failure, never as an empty list, and can be
  // tried again.
  let fails = true;
  stubFetch({
    [LIST]: () =>
      fails
        ? json(500, { detail: "Server error" })
        : json(200, page([owner(1, "none")])),
  });
  view = renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the owners.");
  expect(screen.queryByText("No owners on file.")).toBeNull();
  fails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Owner Number 1")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  view.unmount();
  queryClient.clear();

  // Two pages.
  const { seen } = stubFetch({
    [LIST]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-1"
        ? json(200, page([owner(2, "active")]))
        : json(200, page([owner(1, "none")], "after-1")),
  });
  renderPage();
  expect(await screen.findByText("Owner Number 1")).toBeTruthy();
  expect(screen.queryByText("Owner Number 2")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect(await screen.findByText("Owner Number 2")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    `${LIST}?limit=50`,
    `${LIST}?limit=50&cursor=after-1`,
  ]);
  expect(
    screen.getAllByRole("columnheader").map((cell) => cell.textContent),
  ).toEqual(["Unit", "Owner", "Email", "Portal access", "Actions"]);
});

// The associations page links to an association's owners, and that address
// is a signed-in page of the staff app.
test("the associations page links to the owners page", async () => {
  // A row's one link to a page is its name. Reached by the header's link
  // from the owners of an association, the name leads to the owners; that
  // page has no line of links, and the side navigation leads back.
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, staff("read_only")),
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          associationRow({
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            unit_count: 84,
          }),
        ],
      }),
    [`GET /api/work/associations/${ASSOCIATION_ID}`]: () =>
      json(200, {
        id: ASSOCIATION_ID,
        name: "Abbott Townhomes",
        kind: "townhome",
        unit_count: 84,
        closed_through: null,
        open_from: null,
      }),
    [LIST]: () => json(200, page([owner(1, "invited")])),
  });
  renderAt("/associations?tab=owners", <App />);

  // The name is the one link of the row, and leads to the owners.
  const main = screen.findByRole("main");
  await userEvent.click(
    await within(await main).findByRole("link", { name: "Abbott Townhomes" }),
  );
  expect(
    await screen.findByRole("heading", { level: 1, name: "Owners" }),
  ).toBeTruthy();
  const row = await rowOf(owner(1, "invited"));
  // A read-only user reads the list and is offered nothing.
  expect(buttonsIn(row)).toEqual([]);
  expect(seen()).toContain(`${LIST}?limit=50`);
  // The page has no line of links, and no link to the associations.
  expect(screen.getByRole("main").querySelector("p.page-links")).toBeNull();
  expect(
    within(screen.getByRole("main")).queryByRole("link", {
      name: "Associations",
    }),
  ).toBeNull();
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
});

// protects=U1-14: the owners page has no line of links under its title, while it loads, when a read failed and with its rows: the side navigation has the associations, and the address owners sign in at stands right under the title;
// fails_when=the page shows `p.page-links`, a link named Associations or a line with the association's name in one of the three states;
// no_claim=requests are stubbed; the page is drawn alone, without the shell that draws the header.
test("the owners page has no line of links in any state", async () => {
  const noLine = (state: string) => {
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading.textContent, state).toBe("Owners");
    expect(heading.nextElementSibling?.className, state).toBe("owners-address");
    expect(document.querySelector("p.page-links"), state).toBeNull();
    expect(document.querySelector("h2.association-name"), state).toBeNull();
    expect(screen.queryByRole("link"), state).toBeNull();
  };

  // While it loads.
  stubFetch({ [LIST]: () => new Promise<Response>(() => {}) });
  let view = renderPage();
  expect(screen.getByText("Loading owners…")).toBeTruthy();
  noLine("loading");
  view.unmount();
  queryClient.clear();

  // When the read failed.
  stubFetch({ [LIST]: () => json(500, { detail: "Server error" }) });
  view = renderPage();
  await screen.findByRole("alert");
  noLine("failed");
  view.unmount();
  queryClient.clear();

  // With its rows.
  stubFetch({ [LIST]: () => json(200, page([owner(1, "none")])) });
  renderPage();
  await rowOf(owner(1, "none"));
  noLine("loaded");
});
