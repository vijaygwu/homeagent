// The card of this file, test_ask_a_question, which covers every test in it:
// protects=M4-3 part 1a, the owner's page: an owner asks the staff a question about a home they own today and reads what became of it, in the page's own words; chooses the home where they own more than one; is told what is missing before anything is sent; keeps their words on every failure and is never told that a question was not received where the page cannot know; sends one press once, also when it is tried again; and leaves the page as they leave their home;
// fails_when=a line of the page is reworded or names an assistant; a home is chosen for an owner of two; white space or no home is sent; a second press sends again while one is away; a question tried again unchanged has a new `press_id`, or a changed one, or one after a success, has an old one; a failure clears the text; no answer or a 500 reads as a refusal; the list is not read again after a success, is put in another order or loses a page; a state has another state's words; a reply or a question is set as HTML; a 401 or a visitor with no session ends anywhere but at the portal's sign-in; or the home links to the page more than once, or where there is no home;
// no_claim=requests are stubbed, with made-up values typed by the generated schema: that the server stores a press once and refuses the eleventh question is held by the server's tests. Nothing is seen of how the page looks or of its width: a browser file holds that.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { Root } from "../Root";
import {
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import type {
  PortalMe,
  PortalQuestion,
  PortalQuestionPage,
  PortalUnit,
  PortalUnits,
} from "./client";
import { PORTAL_SESSION_KEY } from "./session";

type Answer = (request: Request) => Response | Promise<Response>;

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// The made-up owner and company of the portal's tests, written here again.
const OWNER: PortalMe = {
  person: {
    id: "01960000-0000-7000-8000-0000000000c1",
    full_name: "Casey Morgan",
  },
  email: "casey@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

const PAGE = "/portal/ask";
const HOMES = "/portal";
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const REMEMBERED = "portal.company";

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/portal/me";
const UNITS = "GET /api/portal/units";
const LIST = "GET /api/portal/questions";
const ASK = "POST /api/portal/questions";
const LOGOUT = "POST /api/portal/logout";
const FIRST_PAGE = `${LIST}?limit=50`;

// The page's words.
const TITLE = "Ask a question";
const WHO_REPLIES =
  "Ask the staff of Alder Management. Their reply will be shown on this page.";
const URGENT =
  "For anything urgent, contact Alder Management directly. Questions here may not be read right away.";
const WITH_STAFF =
  "Sent to the staff of Alder Management. Their reply will be shown here.";
const CLOSED =
  "Closed by the staff of Alder Management without a written reply.";
const REPLY_FROM = "Reply from the staff of Alder Management, Mar 3, 2025";
const MORE_HELP = "Still need help? Ask a new question.";
const SENT = "Your question was sent to the staff of Alder Management.";
const UNKNOWN =
  "We could not confirm that your question was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";
const NOT_LOADED = "Could not load. Reload the page to try again.";
const NO_HOME = "No home is linked to this login.";
const NONE_YET = "You have not asked a question yet.";

const WORDS = "When is the pool open?";

function unitId(number: number): string {
  return `01960000-0000-7000-8000-00000000010${number}`;
}

/** A home of the owner's, with no account, so that the owner's home asks
 * nothing more for it. */
function unit(number: number): PortalUnit {
  return {
    unit: {
      id: unitId(number),
      label: `10${number}`,
      street: `10${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: {
      id: "01960000-0000-7000-8000-0000000000a1",
      name: "Alder Association 1",
    },
    owned_since: "2025-01-01",
    has_ledger: false,
    balance_cents: 0,
    brought_forward_cents: 0,
  };
}

function units(...items: PortalUnit[]): PortalUnits {
  return { as_of: "2025-02-28", items };
}

function question(
  number: number,
  given: Partial<PortalQuestion> = {},
): PortalQuestion {
  return {
    id: `01960000-0000-7000-8000-00000000020${number}`,
    unit: { id: unitId(1), label: "101" },
    asked_on: "2025-02-26",
    text: `Question ${number}`,
    state: "with_staff",
    reply: null,
    ...given,
  };
}

function page(
  items: PortalQuestion[],
  nextCursor: string | null = null,
): PortalQuestionPage {
  return { items, next_cursor: nextCursor };
}

/** Shows the address the router is at, so that a test can read it. */
function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** Draws the whole app at the page's address for the signed-in owner, with
 * one home and no question but for what a test's own routes say. */
function openPage(routes: Record<string, Answer> = {}, path = PAGE) {
  const assign = stubLocation(path);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units(unit(1))),
    [LIST]: () => json(200, page([])),
    ...routes,
  });
  const view = renderAt(
    path,
    <>
      <Root />
      <Where />
    </>,
  );
  /** The bodies of the questions sent so far. */
  const asked = () =>
    Promise.all(
      stub.calls
        .filter(
          (request) =>
            `${request.method} ${new URL(request.url).pathname}` === ASK,
        )
        .map(
          (request) =>
            request.clone().json() as Promise<{
              press_id: string;
              unit_id: string;
              text: string;
            }>,
        ),
    );
  return { ...stub, assign, view, asked };
}

async function field(): Promise<HTMLTextAreaElement> {
  return (await screen.findByLabelText("Your question")) as HTMLTextAreaElement;
}

function button(): HTMLButtonElement {
  return screen.getByRole("button", {
    name: "Send question",
  }) as HTMLButtonElement;
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

// --- The page and its form ----------------------------------------------------

test("the page says who replies and what to do when it is urgent, names the one home, and names no assistant", async () => {
  const { seen, assign } = openPage();
  const text = await field();
  const main = screen.getByRole("main");
  expect(
    within(main).getByRole("heading", { name: TITLE, level: 1 }),
  ).toBeTruthy();
  expect(within(main).getByText(WHO_REPLIES)).toBeTruthy();
  expect(within(main).getByText(URGENT)).toBeTruthy();
  expect(
    within(main).getByText("Your question is about 101, 101 Alder Way."),
  ).toBeTruthy();
  expect(within(main).queryByRole("combobox")).toBeNull();
  expect(await within(main).findByText(NONE_YET)).toBeTruthy();
  expect(main.textContent).not.toMatch(/assistant|automated|\bAI\b/i);
  expect(text.maxLength).toBe(1000);
  expect(
    within(main)
      .getByRole("link", { name: "Back to your homes" })
      .getAttribute("href"),
  ).toBe(HOMES);
  expect(within(screen.getByRole("banner")).getByText("Casey Morgan"));
  // What it reads, and nothing else.
  await settled();
  expect(seen().sort()).toEqual([CSRF, ME, UNITS, FIRST_PAGE].sort());
  expect(assign).not.toHaveBeenCalled();
});

test("an owner of two homes chooses one: none is chosen for them, none chosen sends nothing, and the chosen one is sent", async () => {
  const { asked } = openPage({
    [UNITS]: () => json(200, units(unit(1), unit(2))),
    [ASK]: () => json(200, question(1)),
  });
  const text = await field();
  const home = screen.getByLabelText("Home") as HTMLSelectElement;
  expect(home.value).toBe("");
  expect(Array.from(home.options).map((option) => option.text)).toEqual([
    "Choose a home",
    "101, 101 Alder Way",
    "102, 102 Alder Way",
  ]);
  await userEvent.type(text, WORDS);
  await userEvent.click(button());
  expect(screen.getByRole("alert").textContent).toBe("Choose a home.");
  expect(document.activeElement).toBe(home);
  expect(home.getAttribute("aria-invalid")).toBe("true");
  expect(await asked()).toEqual([]);
  expect(text.value).toBe(WORDS);

  await userEvent.selectOptions(home, unitId(2));
  await userEvent.click(button());
  expect(await screen.findByText(SENT)).toBeTruthy();
  expect(await asked()).toMatchObject([{ unit_id: unitId(2), text: WORDS }]);
});

test("no text, and white space alone, is not sent: the page says what is missing and puts the keyboard there", async () => {
  const { asked } = openPage();
  const text = await field();
  for (const typed of ["", " \n "]) {
    fireEvent.change(text, { target: { value: typed } });
    await userEvent.click(button());
    expect(screen.getByRole("alert").textContent).toBe("Write your question.");
    expect(document.activeElement).toBe(text);
  }
  await settled();
  expect(await asked()).toEqual([]);
});

test("an owner of no home is told so and offered no form, and still reads what they asked before", async () => {
  openPage({
    [UNITS]: () => json(200, units()),
    [LIST]: () => json(200, page([question(1)])),
  });
  expect(await screen.findByText(NO_HOME)).toBeTruthy();
  expect(await screen.findByText("Question 1")).toBeTruthy();
  expect(screen.queryByLabelText("Your question")).toBeNull();
  expect(screen.queryByRole("button", { name: "Send question" })).toBeNull();
});

test("homes that could not be read leave no form, and a list that could not be read leaves the form", async () => {
  const { view } = openPage({ [UNITS]: () => json(500, { detail: "no" }) });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.queryByLabelText("Your question")).toBeNull();
  view.unmount();
  queryClient.clear();

  openPage({ [LIST]: () => json(500, { detail: "no" }) });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(await field()).toBeTruthy();
  expect(screen.queryByText(NONE_YET)).toBeNull();
});

// --- Sending ------------------------------------------------------------------

test("while a question is away it cannot be sent again; stored, the field is cleared, the page says so and the list is read again", async () => {
  let answer: ((response: Response) => void) | undefined;
  let stored = false;
  const { asked, seen } = openPage({
    [LIST]: () => json(200, page(stored ? [question(1, { text: WORDS })] : [])),
    [ASK]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  const text = await field();
  expect(await screen.findByText(NONE_YET)).toBeTruthy();
  await userEvent.type(text, `  ${WORDS} `);
  const form = text.closest("form") as HTMLFormElement;
  // Two at once, before the page is drawn again, and one after.
  fireEvent.submit(form);
  fireEvent.submit(form);
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(button().disabled).toBe(true);
  expect(text.readOnly).toBe(true);
  await userEvent.click(button());
  fireEvent.submit(form);
  await settled();
  const bodies = await asked();
  expect(bodies).toHaveLength(1);
  expect(Object.keys(bodies[0] ?? {}).sort()).toEqual([
    "press_id",
    "text",
    "unit_id",
  ]);
  expect(bodies[0]).toMatchObject({ unit_id: unitId(1), text: WORDS });
  expect(bodies[0]?.press_id).toMatch(/^[0-9a-f-]{36}$/);

  stored = true;
  answer?.(json(200, question(1, { text: WORDS })));
  expect((await screen.findByText(SENT)).getAttribute("role")).toBe("status");
  expect(text.value).toBe("");
  expect(button().disabled).toBe(false);
  expect(await screen.findByText(WITH_STAFF)).toBeTruthy();
  expect(screen.getByText(WORDS)).toBeTruthy();
  expect(seen().filter((request) => request === FIRST_PAGE)).toHaveLength(2);
});

test("a question tried again unchanged goes under the same press; a changed one, another home and one after a success have a press of their own", async () => {
  let fails = true;
  const { asked } = openPage({
    [UNITS]: () => json(200, units(unit(1), unit(2))),
    [ASK]: () => {
      if (fails) {
        throw new TypeError("Failed to fetch");
      }
      return json(200, question(1));
    },
  });
  const text = await field();
  const home = screen.getByLabelText("Home");
  async function send(number: number, words: string) {
    await userEvent.selectOptions(home, unitId(number));
    fireEvent.change(text, { target: { value: words } });
    await userEvent.click(button());
    await vi.waitFor(() => expect(button().disabled).toBe(false));
  }
  await send(1, WORDS);
  expect(screen.getByRole("alert").textContent).toBe(UNKNOWN);
  await send(1, WORDS);
  await send(1, "Another question?");
  await send(2, WORDS);
  // Back to the first, which may have been stored.
  fails = false;
  await send(1, WORDS);
  expect(await screen.findByText(SENT)).toBeTruthy();
  // Asked once more after it was stored: a new question.
  await send(1, WORDS);

  const presses = (await asked()).map((body) => body.press_id);
  expect(presses).toHaveLength(6);
  const [first, again, changed, otherHome, back, after] = presses;
  expect(again).toBe(first);
  expect(back).toBe(first);
  expect(new Set([first, changed, otherHome, after]).size).toBe(4);
});

test("each failure has its line and keeps the text, and none that is not known to be a refusal says that the question was not sent", async () => {
  const conflict = (error: string) => () => json(409, { error });
  const failures: [string, Answer, string][] = [
    [
      "the eleventh of a day",
      conflict("too_many_today"),
      "You have asked ten questions today. You can ask more tomorrow, or contact Alder Management directly.",
    ],
    [
      "a login turned off",
      conflict("login_disabled"),
      "This login can no longer ask questions. Contact Alder Management directly.",
    ],
    [
      "another conflict",
      conflict("key_reuse_mismatch"),
      "Your question was not accepted. Try again.",
    ],
    [
      "a home not theirs",
      () => json(404, { detail: "not found" }),
      "This login cannot ask about that home today. Contact Alder Management directly.",
    ],
    [
      "a text not taken",
      () => json(422, { detail: [] }),
      "Your question was not accepted as it is written. Change it and try again.",
    ],
    [
      "no CSRF token",
      () => new Response("<h1>Forbidden</h1>", { status: 403 }),
      "Your question was not accepted. Try again, or reload the page.",
    ],
    ["a 500", () => json(500, { detail: "internal error" }), UNKNOWN],
    [
      "a 502 that is no JSON",
      () => new Response("<h1>Bad gateway</h1>", { status: 502 }),
      UNKNOWN,
    ],
    [
      "no answer",
      () => {
        throw new TypeError("Failed to fetch");
      },
      UNKNOWN,
    ],
  ];
  for (const [which, answer, line] of failures) {
    const { view, seen } = openPage({ [ASK]: answer });
    const text = await field();
    await userEvent.type(text, WORDS);
    await userEvent.click(button());
    expect((await screen.findByRole("alert")).textContent, which).toBe(line);
    expect(text.value, which).toBe(WORDS);
    await vi.waitFor(() => expect(button().disabled, which).toBe(false));
    expect(screen.queryByText(SENT), which).toBeNull();
    expect(where(), which).toBe(PAGE);
    // The cookie is asked for once more where the token was refused.
    expect(
      seen().filter((request) => request === CSRF),
      which,
    ).toHaveLength(which === "no CSRF token" ? 2 : 1);
    view.unmount();
    queryClient.clear();
  }
});

test("a press the server says stands for another question is not used again", async () => {
  const { asked } = openPage({
    [ASK]: () => json(409, { error: "key_reuse_mismatch" }),
  });
  await userEvent.type(await field(), WORDS);
  await userEvent.click(button());
  await screen.findByRole("alert");
  await vi.waitFor(() => expect(button().disabled).toBe(false));
  await userEvent.click(button());
  await vi.waitFor(async () => expect(await asked()).toHaveLength(2));
  const [first, second] = await asked();
  expect(second?.press_id).not.toBe(first?.press_id);
});

// --- The list -----------------------------------------------------------------

test("each question shows its home, its day, its words and what became of it, in the order sent", async () => {
  openPage({
    [LIST]: () =>
      json(
        200,
        page([
          question(3),
          question(2, {
            state: "answered",
            reply: { text: "From May.\nBring a key.", day: "2025-03-03" },
          }),
          question(1, { state: "closed", text: "One\nTwo" }),
        ]),
      ),
  });
  const list = await screen.findByRole("list");
  const lines = within(list)
    .getAllByRole("listitem")
    .map((item) =>
      Array.from(item.querySelectorAll("p")).map((line) => line.textContent),
    );
  const about = "Home 101, asked on Feb 26, 2025";
  expect(lines).toEqual([
    [about, "Question 3", WITH_STAFF],
    [about, "Question 2", REPLY_FROM, "From May.\nBring a key.", MORE_HELP],
    [about, "One\nTwo", CLOSED, MORE_HELP],
  ]);
  // The words a person wrote are drawn by the rule that keeps their lines.
  expect(
    Array.from(list.querySelectorAll(".ask-words")).map(
      (words) => words.textContent,
    ),
  ).toEqual([
    "Question 3",
    "Question 2",
    "From May.\nBring a key.",
    "One\nTwo",
  ]);
});

test("a question and a reply that hold markup are shown as their text", async () => {
  const markup = '<img src="x"><b>bold</b>';
  openPage({
    [LIST]: () =>
      json(
        200,
        page([
          question(1, {
            text: markup,
            state: "answered",
            reply: { text: markup, day: "2025-03-03" },
          }),
        ]),
      ),
  });
  expect(await screen.findAllByText(markup)).toHaveLength(2);
  expect(screen.getByRole("main").querySelector("img, b")).toBeNull();
});

test("Load more reads the next page under the first, keeps what is shown where it fails, and goes with the last page", async () => {
  let fails = true;
  const { seen } = openPage({
    [LIST]: (request) => {
      if (new URL(request.url).searchParams.get("cursor") === null) {
        return json(200, page([question(2)], "next"));
      }
      return fails
        ? json(500, { detail: "no" })
        : json(200, page([question(1)]));
    },
  });
  const more = await screen.findByRole("button", { name: "Load more" });
  await userEvent.click(more);
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.getByText("Question 2")).toBeTruthy();

  fails = false;
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await screen.findByText("Question 1");
  expect(
    Array.from(document.querySelectorAll(".ask-words")).map(
      (words) => words.textContent,
    ),
  ).toEqual(["Question 2", "Question 1"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toContain(`${FIRST_PAGE}&cursor=next`);
});

// --- Coming and going ---------------------------------------------------------

test("a 401 of the homes, of the list and of a question sent each leads to the company's sign-in page with nothing left cached", async () => {
  const signedOut = () => json(401, { detail: "Unauthorized" });
  for (const route of [UNITS, LIST, ASK]) {
    window.localStorage.setItem(REMEMBERED, OWNER.company.id);
    const { assign, view } = openPage({ [route]: signedOut });
    if (route === ASK) {
      await userEvent.type(await field(), WORDS);
      await userEvent.click(button());
    }
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
      route,
    ).toBeTruthy();
    expect(where(), route).toBe(SIGN_IN);
    expect(
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.queryKey),
      route,
    ).toEqual([PORTAL_SESSION_KEY]);
    expect(assign, route).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }
});

test("Sign out leaves the page, and a visitor with no session is led to sign in and nothing of the page is asked", async () => {
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const { view } = openPage({ [LOGOUT]: () => noContent() });
  await field();
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  view.unmount();
  queryClient.clear();

  const { seen } = openPage({
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  await settled();
  expect(seen()).toEqual([CSRF, ME]);
});

test("the owner's home links to the page once, however many homes there are, and not at all where there is none", async () => {
  const { view } = openPage(
    { [UNITS]: () => json(200, units(unit(1), unit(2))) },
    HOMES,
  );
  const link = await screen.findByRole("link", { name: TITLE });
  expect(link.closest("section")).toBeNull();
  await userEvent.click(link);
  expect(await screen.findByText(WHO_REPLIES)).toBeTruthy();
  expect(where()).toBe(PAGE);
  view.unmount();
  queryClient.clear();

  openPage({ [UNITS]: () => json(200, units()) }, HOMES);
  expect(await screen.findByText(NO_HOME)).toBeTruthy();
  expect(screen.queryByRole("link", { name: TITLE })).toBeNull();
});
