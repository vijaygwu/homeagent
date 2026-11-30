// The Staff page (docs/specs/n1-names-and-records.md, N1-39 and N1-40):
// the people who sign in, and the form that gives one a name. Requests are
// stubbed: a request the test does not list fails the test by itself.
//
// What the page knows of its answers and of the replays it has met lives
// in its module, and so does what `keyFor` remembers, for as long as this
// file's tests run. So each test names staff members no other test of the
// file names: `member` gives each an id of its own from its number.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Staff } from "./Staff";
import staffSource from "./Staff.tsx?raw";

type Member = components["schemas"]["StaffMemberOut"];
type Role = Member["role"];
type Post = {
  idempotency_key: string;
  payload: { staff_user_id: string; name: string | null };
};

const LINE =
  "A person is shown by name wherever the product names them, and by email address where no name is set. The email address is what a person signs in with.";

/** A staff member of the list, with an id of their own by `number`, which
 * no other test of the file uses. The label is the name where one is set
 * and the email where none is, as the server's rule gives it. */
function member(number: number, role: Role, name: string | null): Member {
  const email = `${role}${number}@alder.example.com`;
  return {
    id: `01960000-0000-7000-8000-${String(number).padStart(12, "0")}`,
    email,
    name,
    label: name ?? email,
    role,
  };
}

/** The signed-in person a staff member of the list is. */
function sessionOf(person: Member): StaffUser {
  return { ...ADMIN, ...person };
}

/** A made-up id of an audit entry, by number. */
function audit(number: number): string {
  return `01960000-0000-7000-8000-a${String(number).padStart(11, "0")}`;
}

/** The answer of a call that was carried out, under an entry's id. */
function done(post: Post, auditId: string): Response {
  return json(200, {
    outcome: "executed",
    result: post.payload,
    audit_id: auditId,
  });
}

/** The answer of a call that was not carried out. */
function refused(status: number, code: string, auditId: string): Response {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: "refused in the test",
    audit_id: auditId,
  });
}

/**
 * The server of a test: the list as `members` gives it each time it is
 * asked, and the command, answered by `answer` with the body that was sent
 * and how many bodies were sent so far. Every body is kept, in order.
 */
function serve(given: {
  members: () => Member[];
  answer?: (post: Post, number: number) => Response | Promise<Response>;
  more?: Record<string, (request: Request) => Response | Promise<Response>>;
}) {
  const posts: Post[] = [];
  const stub = stubFetch({
    "GET /api/staff": () => json(200, { items: given.members() }),
    "POST /api/commands/set_staff_name": async (request) => {
      const post = (await request.json()) as Post;
      posts.push(post);
      if (given.answer === undefined) {
        throw new Error("the test expects no command");
      }
      return given.answer(post, posts.length);
    },
    ...given.more,
  });
  /** How often the list was asked. */
  const listAsked = () =>
    stub.seen().filter((request) => request === "GET /api/staff").length;
  return { ...stub, posts, listAsked };
}

/** The page by itself, as a signed-in person sees it: the session the app
 * fills is set, as it is before any page is drawn. */
function draw(user: StaffUser | null = ADMIN) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt("/staff", <Staff />);
}

/** The row of the staff member with that email. */
function rowOf(email: string): HTMLElement {
  const row = screen.getByText(email, { selector: "td" }).closest("tr");
  if (row === null) {
    throw new Error(`no row holds ${email}`);
  }
  return row;
}

/** The one button of a row. */
function buttonOf(email: string): HTMLElement {
  return within(rowOf(email)).getByRole("button");
}

/** The form that is open, or null. */
function form(): HTMLFormElement | null {
  return document.querySelector("form.staff-form");
}

function field(): HTMLInputElement {
  return screen.getByLabelText("Name") as HTMLInputElement;
}

/** Opens the form of a row and waits for its field. */
async function open(email: string): Promise<HTMLInputElement> {
  await userEvent.click(buttonOf(email));
  return field();
}

/** Puts `text` in the place of what the field holds. */
async function write(text: string): Promise<void> {
  await userEvent.clear(field());
  if (text !== "") {
    await userEvent.type(field(), text);
  }
}

function save(): HTMLElement {
  return screen.getByRole("button", { name: "Save the name" });
}

// --- N1-39: the page ---------------------------------------------------------

// protects=N1-39: the Staff page lists the people who sign in as the reading sends them: its title, its one line, four headings, the last hidden from sight, and a row for each member in the reading's order with the name or the words for none, the email and the role in words, in a card that scrolls; no form is open at first, and a name is shown as text;
// fails_when=the title or the line differs by a letter, a heading is missing or the last one is drawn, the page sorts the rows itself, a person with no name has an empty cell or their email in the name's place, a role is printed as stored, the table stands outside a `div.table-card`, a form is open when the page opens, or markup in a name is drawn as markup;
// no_claim=the reading is stubbed with five members in an order that is not the alphabet's, to show that the page keeps the server's; that the server puts them in order by label is the server's test.
test("the page lists the staff in the reading's order, each with a name or the words for none, an email and a role", async () => {
  const members = [
    member(101, "manager", "Zoe Quillfeather"),
    member(102, "read_only", null),
    member(103, "admin", "Abel Marrow"),
    member(104, "accountant", "<b>Bold</b> Name"),
    member(105, "manager", null),
  ];
  const { seen } = serve({ members: () => members });
  const { container } = draw();

  // The title and the line are drawn with the page, also while it loads.
  expect(screen.getByRole("heading", { level: 1, name: "Staff" })).toBeTruthy();
  expect(container.querySelector("h1 + p")?.textContent).toBe(LINE);
  expect(screen.getByText("Loading the staff…")).toBeTruthy();
  expect(container.querySelector("table")).toBeNull();

  const table = await screen.findByRole("table");
  expect(screen.queryByText("Loading the staff…")).toBeNull();
  expect(container.querySelector("h1 + p")?.textContent).toBe(LINE);
  // One table, in a card that scrolls sideways.
  expect(container.querySelectorAll("table")).toHaveLength(1);
  expect(table.parentElement?.tagName).toBe("DIV");
  expect(table.parentElement?.classList.contains("table-card")).toBe(true);

  // Four headings; the last reads "Change" and is hidden from sight.
  const headings = within(table).getAllByRole("columnheader");
  expect(headings.map((heading) => heading.textContent)).toEqual([
    "Name",
    "Email",
    "Role",
    "Change",
  ]);
  const hidden = headings[3]?.firstElementChild;
  expect(headings[3]?.childNodes).toHaveLength(1);
  expect([hidden?.tagName, hidden?.className]).toEqual([
    "SPAN",
    "visually-hidden",
  ]);

  // A row for each member, in the order they were sent.
  const rows = Array.from(table.querySelectorAll("tbody tr"));
  expect(
    rows.map((row) =>
      Array.from(row.children)
        .slice(0, 3)
        .map((cell) => cell.textContent),
    ),
  ).toEqual([
    ["Zoe Quillfeather", "manager101@alder.example.com", "Manager"],
    ["No name set", "read_only102@alder.example.com", "Read only"],
    ["Abel Marrow", "admin103@alder.example.com", "Admin"],
    ["<b>Bold</b> Name", "accountant104@alder.example.com", "Accountant"],
    ["No name set", "manager105@alder.example.com", "Manager"],
  ]);
  for (const row of rows) {
    expect(row.children).toHaveLength(4);
  }
  // Markup in a name is its characters: no element was made of it.
  expect(container.querySelector("b")).toBeNull();
  // Nothing of a role is a pill, and no form is open.
  expect(container.querySelector(".pill")).toBeNull();
  expect(form()).toBeNull();
  expect(screen.queryByLabelText("Name")).toBeNull();
  // The page asked its one reading, once.
  expect(seen()).toEqual(["GET /api/staff"]);

  // Nothing the server sends is set as HTML.
  expect(staffSource).not.toMatch(/dangerouslySetInnerHTML|innerHTML/);
});

/** The test of who is offered a button, for a person of `role`: five
 * staff members whose ids start at `base`. */
async function offersButtons(role: Role, base: number) {
  const members = [
    member(base, "admin", "Abel Marrow"),
    member(base + 1, "manager", null),
    member(base + 2, "accountant", "Cass Underhill"),
    member(base + 3, "read_only", null),
    // A second person of the role, who is not the one signed in.
    member(base + 4, role, null),
  ];
  const me = members.find((person) => person.role === role) as Member;
  serve({ members: () => members });
  draw(sessionOf(me));
  await screen.findByRole("table");

  const offered = members.map((person) => [
    person.email,
    within(rowOf(person.email))
      .queryAllByRole("button")
      .map((button) => button.textContent),
  ]);
  const words = (person: Member) =>
    person.name === null ? "Set a name" : "Change the name";
  expect(offered).toEqual(
    members.map((person) => [
      person.email,
      role === "admin" || person.id === me.id ? [words(person)] : [],
    ]),
  );
  // A button a row offers stands on the surface with words in the primary
  // value: the class every such button has.
  for (const button of screen.getAllByRole("button")) {
    expect(button.className).toBe("primary");
    expect(button.getAttribute("type")).toBe("button");
  }
  expect(screen.getAllByRole("button")).toHaveLength(
    role === "admin" ? members.length : 1,
  );
}

// protects=N1-39: who is offered a button: an admin on every row, and every other person on their own row alone, "Set a name" where the person has none and "Change the name" where one is set; a page that does not know who is signed in offers none;
// fails_when=a manager, an accountant or a read-only member is offered a button on another person's row, an admin is not offered one on every row, a person is not offered one on their own row, the two words are swapped, or a button is drawn for nobody;
// no_claim=the page only chooses who is offered a button: that the server refuses a manager who names another person is the server's test.
test.each<[Role, number]>([
  ["admin", 111],
  ["manager", 121],
  ["accountant", 131],
  ["read_only", 141],
])("%s is offered a button on the rows the role may name", offersButtons);

// protects=N1-39: a page drawn with nobody signed in offers no button, since the page reads who is signed in from the session the app holds and asks nothing for it;
// fails_when=a button is drawn where the session is empty, or the page asks `GET /api/me` to find out who is signed in;
// no_claim=the app never draws the page so: `signedInPage` leads a visitor with no session to sign-in. The session is set to nobody by the test.
test("a page that does not know who is signed in offers no button and asks nothing for it", async () => {
  const members = [member(151, "admin", null), member(152, "manager", "Ada")];
  const { seen } = serve({ members: () => members });
  draw(null);
  await screen.findByRole("table");
  expect(screen.queryAllByRole("button")).toEqual([]);
  expect(seen()).toEqual(["GET /api/staff"]);
});

// protects=N1-39: while the list is on its way the page says so, and when it fails it says so with a way to ask again, which then shows the staff;
// fails_when=the page shows an empty table or nothing while it loads, a failed reading is shown as an empty list, the failure has no button, or the button does not ask the reading again;
// no_claim=the reading is answered 500 once and then with one member.
test("the page says that it loads, and when the reading fails offers to try again", async () => {
  const members = [member(161, "admin", null)];
  let fails = true;
  const stub = stubFetch({
    "GET /api/staff": () =>
      fails
        ? json(500, { detail: "Server error" })
        : json(200, { items: members }),
  });
  const { container } = draw();
  expect(screen.getByText("Loading the staff…")).toBeTruthy();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the staff. Try again");
  expect(container.querySelector("table")).toBeNull();
  expect(container.querySelector("h1 + p")?.textContent).toBe(LINE);
  fails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByRole("table")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(rowOf("admin161@alder.example.com")).toBeTruthy();
  expect(stub.seen()).toEqual(["GET /api/staff", "GET /api/staff"]);
});

// --- N1-40: setting a name from the page --------------------------------------

// protects=N1-40 and look rule 14: the form stands behind a row's button and opens in the card, under the table: its heading holds the person's email, its field starts with the name as it is, takes at most 100 characters and takes the keyboard's place, "Remove the name" is drawn only where a name is set, one form is open at most, and "Cancel" sends nothing, closes the form and gives the keyboard's place back to the row's button;
// fails_when=the form is open when the page opens or stands outside the card, its heading names another person, the field starts empty for a person with a name or holds the email, the keyboard's place stays on the button, "Remove the name" is offered to a person with no name, a second form opens beside the first, or "Cancel" sends the command or leaves the keyboard's place nowhere;
// no_claim=the reading is stubbed and the test expects no command: one that is sent fails the test.
test("the form opens under the table for one person at a time, and Cancel sends nothing", async () => {
  const named = member(201, "manager", "Dana Whitcombe");
  const bare = member(202, "read_only", null);
  const { posts, seen } = serve({ members: () => [named, bare] });
  const { container } = draw();
  await screen.findByRole("table");
  expect(form()).toBeNull();

  // A person with a name: the field starts with it.
  const input = await open(named.email);
  const opened = form() as HTMLFormElement;
  const card = container.querySelector("div.table-card") as HTMLElement;
  // In the card, after the table.
  expect(opened.parentElement).toBe(card);
  expect(opened.previousElementSibling?.tagName).toBe("TABLE");
  expect(within(opened).getByRole("heading", { level: 2 }).textContent).toBe(
    `Name for ${named.email}`,
  );
  expect(input.value).toBe("Dana Whitcombe");
  expect(input.maxLength).toBe(100);
  expect(input.getAttribute("type")).toBe("text");
  expect(document.activeElement).toBe(input);
  expect(
    within(opened)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Save the name", "Remove the name", "Cancel"]);

  // Another row's button: the one form is now that person's.
  await userEvent.click(buttonOf(bare.email));
  expect(document.querySelectorAll("form.staff-form")).toHaveLength(1);
  expect(
    within(form() as HTMLElement).getByRole("heading", { level: 2 })
      .textContent,
  ).toBe(`Name for ${bare.email}`);
  expect(field().value).toBe("");
  expect(document.activeElement).toBe(field());
  // A person with no name is not offered a removal.
  expect(
    within(form() as HTMLElement)
      .getAllByRole("button")
      .map((button) => button.textContent),
  ).toEqual(["Save the name", "Cancel"]);

  // Cancel, after something was typed: nothing is sent, the form is gone
  // and the keyboard's place is on the row's button.
  await write("Somebody Else");
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(form()).toBeNull();
  expect(document.activeElement).toBe(buttonOf(bare.email));
  // Opened again, the field starts with the name as it is: none.
  expect((await open(bare.email)).value).toBe("");
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(posts).toEqual([]);
  expect(seen()).toEqual(["GET /api/staff"]);
});

// protects=N1-40: "Save the name" sends the one command with the staff member's id and the field's text, trimmed, and nothing else; an empty field and a field of spaces send nothing and the button is disabled for them; while the command is out the form's buttons are disabled; and when it is carried out the form closes, the list is asked again, the page says "Name saved.", and the keyboard's place is on the row's button;
// fails_when=the payload holds another key or the text with its spaces, the idempotency key is missing, a field of spaces sends an empty name, the buttons can be pressed while the command is out so that a second call goes out, the form stays open after the answer, the list is not read again so that the row shows the old name, or the line is missing or reads "Name removed.";
// no_claim=the answers are stubbed, and the answer is held back by the test to look at the form while the command is out. The person named is not the one signed in: `GET /api/me` is not asked, and a request for it would fail the test.
test("Save the name sends the command with the id and the trimmed text, and the page reads the list again", async () => {
  const person = member(211, "accountant", null);
  let shown = [person];
  let release: (() => void) | undefined;
  const { posts, listAsked, seen } = serve({
    members: () => shown,
    answer: (post) =>
      new Promise<Response>((resolve) => {
        release = () => {
          shown = [
            { ...person, name: "Rafael Ibarrola", label: "Rafael Ibarrola" },
          ];
          resolve(done(post, audit(211)));
        };
      }),
  });
  draw();
  await screen.findByRole("table");
  await open(person.email);

  // An empty field, and one of spaces alone: nothing can be sent.
  expect((save() as HTMLButtonElement).disabled).toBe(true);
  await write("   ");
  expect((save() as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(save());
  await userEvent.type(field(), "{Enter}");
  expect(posts).toEqual([]);

  await write("  Rafael Ibarrola  ");
  expect((save() as HTMLButtonElement).disabled).toBe(false);
  await userEvent.click(save());
  await vi.waitFor(() => expect(release).toBeDefined());
  // While the command is out, the form's buttons are disabled, and a
  // second press sends nothing.
  for (const button of within(form() as HTMLElement).getAllByRole("button")) {
    expect(
      (button as HTMLButtonElement).disabled,
      button.textContent ?? "",
    ).toBe(true);
  }
  await userEvent.click(save());
  expect(posts).toHaveLength(1);
  expect(listAsked()).toBe(1);

  release?.();
  const line = await screen.findByText("Name saved.");
  expect(line.getAttribute("role")).toBe("status");
  expect(screen.queryByText("Name removed.")).toBeNull();
  expect(form()).toBeNull();
  // The list was asked again, and the row shows what it then sent.
  expect(listAsked()).toBe(2);
  expect(rowOf(person.email).firstElementChild?.textContent).toBe(
    "Rafael Ibarrola",
  );
  expect(buttonOf(person.email).textContent).toBe("Change the name");
  expect(document.activeElement).toBe(buttonOf(person.email));

  // What was sent: the key, and the id and the trimmed name and no more.
  expect(posts).toHaveLength(1);
  expect(Object.keys(posts[0] as Post).sort()).toEqual([
    "idempotency_key",
    "payload",
  ]);
  expect(posts[0]?.payload).toEqual({
    staff_user_id: person.id,
    name: "Rafael Ibarrola",
  });
  expect(posts[0]?.idempotency_key).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  );
  // Nothing was asked for the session: the person named is another.
  expect(seen()).toEqual([
    "GET /api/staff",
    "POST /api/commands/set_staff_name",
    "GET /api/staff",
  ]);
});

// protects=N1-40: "Remove the name" sends the command with the name null, and when it is carried out the page says "Name removed.", closes the form and reads the list again;
// fails_when=a removal sends an empty text or the old name, is sent by "Save the name" with an emptied field, the line reads "Name saved.", or the list is not read again;
// no_claim=the answers are stubbed.
test("Remove the name sends null, and the page says that the name was removed", async () => {
  const person = member(221, "manager", "Tessa Lindgren");
  let shown = [person];
  const { posts, listAsked } = serve({
    members: () => shown,
    answer: (post) => {
      shown = [{ ...person, name: null, label: person.email }];
      return done(post, audit(221));
    },
  });
  draw();
  await screen.findByRole("table");
  await open(person.email);

  // An emptied field does not remove the name: it sends nothing.
  await write("");
  expect((save() as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(save());
  expect(posts).toEqual([]);

  await userEvent.click(
    screen.getByRole("button", { name: "Remove the name" }),
  );
  const line = await screen.findByText("Name removed.");
  expect(line.getAttribute("role")).toBe("status");
  expect(screen.queryByText("Name saved.")).toBeNull();
  expect(form()).toBeNull();
  expect(posts.map((post) => post.payload)).toEqual([
    { staff_user_id: person.id, name: null },
  ]);
  expect(listAsked()).toBe(2);
  expect(rowOf(person.email).firstElementChild?.textContent).toBe(
    "No name set",
  );
  expect(buttonOf(person.email).textContent).toBe("Set a name");
  expect(document.activeElement).toBe(buttonOf(person.email));
});

// protects=N1-40: a person who names themself reads the new label at once: the page asks `GET /api/me` again and puts the answer in the session the app holds, so the side navigation shows the label that answer holds; every reading the browser holds but the session and the shell's count is marked stale by the one call, so that a page opened next asks again; and the shell's count is not asked again, since a name changes nothing that waits;
// fails_when=the side navigation still shows the email after the person named themself, the page puts a label together itself and does not ask, `GET /api/me` is asked for a name given to another person, a reading that is kept as fresh is not marked stale so that a packet's page would show the old label, the session or the shell's count is marked stale with the others, or `GET /api/work/waiting` is asked a second time;
// no_claim=the whole app is drawn with stubbed answers. The reading that is kept as fresh is one the test puts into the browser's memory under a key of its own, as the Board packets page keeps a packet: that every page's own reading is asked again is shown for the list of the associations, which is asked again when it is next drawn, as any reading that is not kept as fresh would be whatever this page did.
test("naming oneself asks the session again, marks every other reading stale and leaves the shell's count", async () => {
  const me = member(231, "admin", null);
  const other = member(232, "manager", null);
  let shown = [me, other];
  let session: StaffUser = sessionOf(me);
  const { posts, seenAll } = serve({
    members: () => shown,
    answer: (post) => {
      const name = post.payload.name;
      shown = shown.map((person) =>
        person.id === post.payload.staff_user_id
          ? { ...person, name, label: name ?? person.email }
          : person,
      );
      if (post.payload.staff_user_id === me.id) {
        // The label the server now gives the person, which is not what
        // the page would work out from the name it sent.
        session = { ...session, name, label: "the label the server sent" };
      }
      return done(post, audit(230 + posts.length));
    },
    more: {
      "GET /api/auth/csrf": () => noContent(),
      "GET /api/me": () => json(200, session),
      "GET /api/work/associations": () => json(200, { items: [] }),
    },
  });
  const asked = (request: string) =>
    seenAll().filter((seen) => seen === request).length;
  const { container } = renderAt("/associations", <App />);
  await screen.findByText("No associations yet");
  const who = () =>
    container.querySelector("header.app-header span.who")?.textContent;
  expect(who()).toBe(me.email);
  // A reading that is kept as fresh, as a packet is: only a mark of
  // staleness makes a page ask it again.
  const KEPT = ["kept-by-the-test"];
  queryClient.setQueryData(KEPT, { made_by: me.email });
  const side = screen.getByRole("navigation", { name: "Main" });
  await userEvent.click(within(side).getByRole("link", { name: "Staff" }));
  await screen.findByRole("table");
  expect(asked("GET /api/work/associations")).toBe(1);

  // Another person is named first: the session is not asked again.
  await open(other.email);
  await write("Owen Halvorsen");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(asked("GET /api/me")).toBe(1);
  expect(who()).toBe(me.email);
  expect(queryClient.getQueryState(KEPT)?.isInvalidated).toBe(true);

  // The person signed in names themself.
  queryClient.setQueryData(KEPT, { made_by: me.email });
  expect(queryClient.getQueryState(KEPT)?.isInvalidated).toBe(false);
  await open(me.email);
  await write("Morgan Ellery");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(asked("GET /api/me")).toBe(2);
  // The side navigation shows the label the answer holds, as it came.
  expect(who()).toBe("the label the server sent");
  expect(rowOf(me.email).firstElementChild?.textContent).toBe("Morgan Ellery");
  // Every other reading is marked stale; the session and the count are
  // not.
  expect(queryClient.getQueryState(KEPT)?.isInvalidated).toBe(true);
  expect(queryClient.getQueryState(SESSION_KEY)?.isInvalidated).toBe(false);
  expect(queryClient.getQueryState(WAITING_KEY)?.isInvalidated).toBe(false);
  expect(asked("GET /api/staff")).toBe(3);

  // A page opened next asks its reading again.
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  await screen.findByText("No associations yet");
  await vi.waitFor(() => expect(asked("GET /api/work/associations")).toBe(2));
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  // The shell's count was asked once, when the shell was drawn, and at no
  // other time.
  expect(asked("GET /api/work/waiting")).toBe(1);
  expect(who()).toBe("the label the server sent");
});

// protects=N1-40, the key: a press with no answer, sent again while the list shows what it showed, goes out under the same key, so that the server carries it out once; and a changed name goes out under a new key;
// fails_when=the second press of the same name gets a new key, so that a name could be set twice and two entries written, or a changed name reuses the first key, so that the server would answer it from the first call's record;
// no_claim=the first request fails as a connection does, by the stub; the server's own replay under a key is the server's test.
test("a press with no answer goes out again under the same key, and a changed name under a new one", async () => {
  const person = member(241, "manager", null);
  const { posts, listAsked } = serve({
    members: () => [person],
    answer: (post, number) => {
      if (number === 1) {
        throw new TypeError("Failed to fetch");
      }
      return done(post, audit(240 + number));
    },
  });
  draw();
  await screen.findByRole("table");

  await open(person.email);
  await write("Pat Example");
  await userEvent.click(save());
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  // The form is gone and the list was read again.
  expect(form()).toBeNull();
  expect(listAsked()).toBe(2);

  // The same name again, while the list shows what it showed: one key.
  await open(person.email);
  expect(screen.queryByRole("alert")).toBeNull();
  await write("Pat Example");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(posts).toHaveLength(2);
  expect(posts[1]?.payload).toEqual(posts[0]?.payload);
  expect(posts[1]?.idempotency_key).toBe(posts[0]?.idempotency_key);

  // Another name: another key.
  await open(person.email);
  await write("Sam Example");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(posts).toHaveLength(3);
  expect(posts[2]?.payload.name).toBe("Sam Example");
  expect(posts[2]?.idempotency_key).not.toBe(posts[0]?.idempotency_key);
});

// protects=N1-40, the key: a name sent again after another change is carried out and not replayed: the key holds the name the page held as current, so "Pat" sent for a person the list shows as "Pat" is another call than "Pat" sent for the same person when the list showed no name;
// fails_when=the key is made for the person and the name sent alone, so that the second "Pat" goes out under the first key and the server answers from its record while the person is called something else;
// no_claim=the change behind the page's back is not seen by the page, which still shows "Pat": the stub answers the list with "Pat" both times.
test("a name sent again after another change goes out under a key that is not the first one", async () => {
  const person = member(251, "manager", null);
  let shown = [person];
  const { posts } = serve({
    members: () => shown,
    answer: (post, number) => {
      shown = [{ ...person, name: "Pat", label: "Pat" }];
      return done(post, audit(250 + number));
    },
  });
  draw();
  await screen.findByRole("table");

  await open(person.email);
  await write("Pat");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(rowOf(person.email).firstElementChild?.textContent).toBe("Pat");

  // Somebody changes the name behind the page's back. The page still
  // shows "Pat", and the person sends "Pat" again.
  const input = await open(person.email);
  expect(input.value).toBe("Pat");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(posts.map((post) => post.payload.name)).toEqual(["Pat", "Pat"]);
  expect(posts[1]?.idempotency_key).not.toBe(posts[0]?.idempotency_key);
});

const REPLAY_OF_SAVE =
  "Nothing was changed. This page sent the same name for this person before, and the server answered from its record. Press Save the name again to send it anew.";
const REPLAY_OF_REMOVE =
  "Nothing was changed. This page sent the same name for this person before, and the server answered from its record. Press Remove the name again to send it anew.";

// protects=N1-40, a replay: where the page sends the name it sent before, from the same current name, and the server answers with the first answer's `audit_id`, the page says that nothing was changed, in the spec's words, and neither "Name saved." nor "Name removed."; it leaves the form open and reads the list again; and the next press goes out under a new key, whose answer, with an `audit_id` of its own, reads "Name saved.";
// fails_when=a replay is answered with "Name saved.", the form closes on it, the list is not read again, the words differ by a letter, the next press goes out under the first key again so that a person can never set the name, or an answer with a new `audit_id` is taken for a replay;
// no_claim=the stub plays the server: it answers the first key with the first `audit_id` both times, as `server/actions/execute.py` answers a stored key, and any other key with a new one. The list is answered with no name each time, as after another person changed the name back.
test("an answer that holds an audit id the page has had is a replay, and the next press is a new call", async () => {
  const person = member(261, "accountant", null);
  const byKey = new Map<string, string>();
  const { posts, listAsked } = serve({
    members: () => [person],
    answer: (post) => {
      // A stored key is answered from the first call's record.
      const stored = byKey.get(post.idempotency_key);
      const auditId = stored ?? audit(260 + byKey.size + 1);
      byKey.set(post.idempotency_key, auditId);
      return done(post, auditId);
    },
  });
  draw();
  await screen.findByRole("table");

  await open(person.email);
  await write("Pat");
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(listAsked()).toBe(2);

  // The list shows no name again. The page sends "Pat" once more: the
  // first key, and the first answer's audit id.
  await open(person.email);
  await write("Pat");
  await userEvent.click(save());
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(REPLAY_OF_SAVE);
  expect(posts).toHaveLength(2);
  expect(posts[1]?.idempotency_key).toBe(posts[0]?.idempotency_key);
  expect(screen.queryByText("Name saved.")).toBeNull();
  expect(screen.queryByText("Name removed.")).toBeNull();
  // The form is left open, as it was filled, and the list was read again.
  expect(form()).not.toBeNull();
  expect(field().value).toBe("Pat");
  expect((save() as HTMLButtonElement).disabled).toBe(false);
  expect(listAsked()).toBe(3);

  // The next press goes out under a new key and is carried out.
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(posts).toHaveLength(3);
  expect(posts[2]?.payload).toEqual(posts[0]?.payload);
  expect(posts[2]?.idempotency_key).not.toBe(posts[0]?.idempotency_key);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(form()).toBeNull();
  expect(byKey.size).toBe(2);
});

// protects=N1-40, a replay of a removal: the page's words name the button that was pressed, "Remove the name";
// fails_when=a replayed removal reads "Name removed.", or its words name "Save the name";
// no_claim=the stub answers the first key from its record, and the list with the name each time, as after another person gave the name back.
test("a replayed removal says that nothing was changed, and names Remove the name", async () => {
  const person = member(271, "manager", "Lee Sorrel");
  const byKey = new Map<string, string>();
  const { posts } = serve({
    members: () => [person],
    answer: (post) => {
      const stored = byKey.get(post.idempotency_key);
      const auditId = stored ?? audit(270 + byKey.size + 1);
      byKey.set(post.idempotency_key, auditId);
      return done(post, auditId);
    },
  });
  draw();
  await screen.findByRole("table");

  await open(person.email);
  await userEvent.click(
    screen.getByRole("button", { name: "Remove the name" }),
  );
  await screen.findByText("Name removed.");
  await open(person.email);
  await userEvent.click(
    screen.getByRole("button", { name: "Remove the name" }),
  );
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(REPLAY_OF_REMOVE);
  expect(screen.queryByText("Name removed.")).toBeNull();
  expect(form()).not.toBeNull();
  expect(posts[1]?.idempotency_key).toBe(posts[0]?.idempotency_key);
  // Pressed again, it is a call of its own.
  await userEvent.click(
    screen.getByRole("button", { name: "Remove the name" }),
  );
  await screen.findByText("Name removed.");
  expect(posts[2]?.idempotency_key).not.toBe(posts[0]?.idempotency_key);
});

// protects=N1-40, the page left and drawn again: what the page knows of its answers lives in the module, beside what `keyFor` remembers, so a person who goes to another page and comes back finds the key of a press and the knowledge of its answer together: the second press still goes out under the first key, the replay is still known, and the page says that nothing was changed;
// fails_when=the audit ids the page has had or its count of replays are kept in the component's own state, so that after the page was taken away and drawn again a replay reads "Name saved." while nothing was set;
// no_claim=the page is taken away and drawn again by the test, as when a person follows a link of the side navigation and comes back; the document stays open, as it does in a browser.
test("a replay is still known after the page was left and drawn again", async () => {
  const person = member(281, "read_only", null);
  const byKey = new Map<string, string>();
  const { posts } = serve({
    members: () => [person],
    answer: (post) => {
      const stored = byKey.get(post.idempotency_key);
      const auditId = stored ?? audit(280 + byKey.size + 1);
      byKey.set(post.idempotency_key, auditId);
      return done(post, auditId);
    },
  });
  const first = draw();
  await screen.findByRole("table");
  await open(person.email);
  await write("Pat");
  await userEvent.click(save());
  await screen.findByText("Name saved.");

  // The person goes to another page, and comes back.
  first.unmount();
  expect(screen.queryByRole("table")).toBeNull();
  draw();
  await screen.findByRole("table");
  expect(screen.queryByText("Name saved.")).toBeNull();

  await open(person.email);
  await write("Pat");
  await userEvent.click(save());
  const alert = await screen.findByRole("alert");
  expect(posts).toHaveLength(2);
  expect(posts[1]?.idempotency_key).toBe(posts[0]?.idempotency_key);
  expect(alert.textContent).toBe(REPLAY_OF_SAVE);
  expect(screen.queryByText("Name saved.")).toBeNull();
  expect(form()).not.toBeNull();

  // And the count of replays is still known: the next press is a new call.
  await userEvent.click(save());
  await screen.findByText("Name saved.");
  expect(posts[2]?.idempotency_key).not.toBe(posts[0]?.idempotency_key);
});

/** The test of one refusal: the staff member of `number` is given a name,
 * the command is answered with `status` and `code`, and the page says
 * `words` and keeps the form. */
async function saysRefusal(
  _case: string,
  number: number,
  status: number,
  code: string,
  words: string,
) {
  const person = member(number, "manager", null);
  const { posts } = serve({
    members: () => [person],
    answer: () => refused(status, code, audit(number)),
  });
  draw();
  await screen.findByRole("table");
  await open(person.email);
  await write("A Name");
  await userEvent.click(save());

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(words);
  expect(screen.queryByText("Name saved.")).toBeNull();
  expect(screen.queryByRole("status")).toBeNull();
  // The form stays as it was filled, and can be sent again.
  expect(form()).not.toBeNull();
  expect(field().value).toBe("A Name");
  expect((save() as HTMLButtonElement).disabled).toBe(false);
  expect(rowOf(person.email).firstElementChild?.textContent).toBe(
    "No name set",
  );
  expect(posts).toHaveLength(1);
}

// protects=N1-40: a call that is not carried out is said in the spec's words, one for each refusal, and the form stays as it was filled, so that the person can change the name and send again;
// fails_when=a refusal falls to "Could not save. Try again." though the spec has words for it, two refusals share words they should not, the form closes on a refusal, "Name saved." is shown, or the buttons stay disabled;
// no_claim=each answer is stubbed with the status and the code the server gives it, for a staff member of its own, by the number beside its words; that the server gives each code for its case is the server's test. A refusal's words are held to the letter here and judged by nobody for kindness.
test.each<[string, number, number, string, string]>([
  ["a role that may not", 301, 403, "forbidden", "Your role cannot do this."],
  [
    "a name another person holds",
    302,
    409,
    "name_taken",
    "Another person of this company already has that name.",
  ],
  [
    "two calls that set one name at once",
    303,
    409,
    "duplicate",
    "Another person of this company already has that name.",
  ],
  [
    "the name of an agent of the company",
    304,
    409,
    "name_of_agent",
    "An agent of this company has that name.",
  ],
  [
    "a runner's own name",
    305,
    409,
    "name_kept_for_agent",
    "That name is kept for one of the product's agents.",
  ],
  [
    "a word the pages say of an actor",
    306,
    409,
    "name_reserved",
    "That is a word the product uses for the system, an agent or a staff member, and cannot be a name.",
  ],
  [
    "a name that is no name",
    307,
    422,
    "validation_error",
    "A name is 1 to 100 characters, and holds no @ and no character that is not drawn.",
  ],
  [
    "a staff member who is not there",
    308,
    404,
    "not_found",
    "No such staff member.",
  ],
  [
    "another refusal of a handler",
    309,
    409,
    "something_else",
    "Could not save. Try again.",
  ],
  [
    "a failure of the server",
    310,
    500,
    "internal_error",
    "Could not save. Try again.",
  ],
])("%s is said in words, and the form stays", saysRefusal);

// protects=N1-40: with no answer the page says that the result is not known, reads the list again and closes the form, so that the person sees what the server holds before sending anything more;
// fails_when=a failed connection is said as "Could not save. Try again.", the list is not read again, the form stays open over a list that may have changed, or "Name saved." is shown;
// no_claim=the request fails by the stub, as a connection does.
test("with no answer the page says that the result is not known and reads the list again", async () => {
  const person = member(391, "manager", "Grace Okonkwo");
  const { posts, listAsked } = serve({
    members: () => [person],
    answer: () => {
      throw new TypeError("Failed to fetch");
    },
  });
  draw();
  await screen.findByRole("table");
  await open(person.email);
  await userEvent.click(
    screen.getByRole("button", { name: "Remove the name" }),
  );

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "The result is not known. The page has been read again.",
  );
  expect(form()).toBeNull();
  expect(listAsked()).toBe(2);
  expect(posts).toHaveLength(1);
  expect(screen.queryByText("Name removed.")).toBeNull();
  expect(screen.queryByText("Name saved.")).toBeNull();
});
