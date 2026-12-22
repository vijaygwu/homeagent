// The card of this file, test_ask_a_question, which covers every test in it:
// protects=M4-3 part 1a, the owner's page: an owner asks the staff a question about a home they own today and reads what became of it, in the page's own words; chooses the home where they own more than one; is told what is missing before anything is sent; keeps their words on every failure and is never told that a question was not received where the page cannot know; sends one press once, also when it is tried again; and leaves the page as they leave their home;
// fails_when=a line of the page is reworded or does not say that an automated assistant answers; a home is chosen for an owner of two; white space or no home is sent; a second press sends again while one is away; a question tried again unchanged has a new `press_id`, or a changed one, or one after a success, has an old one; a failure clears the text; no answer or a 500 reads as a refusal; the list is not read again after a success, is put in another order or loses a page; a state has another state's words; a reply or a question is set as HTML; a 401 or a visitor with no session ends anywhere but at the portal's sign-in; or the home links to the page more than once, or where there is no home;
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
const WHO_ANSWERS =
  "An automated assistant answers from your association's documents and your account. It quotes them and adds nothing. What it cannot answer goes to the staff of Alder Management.";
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
const SUGGESTED = ["How much do I owe?", "How many pets may I keep?"];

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
    answer: null,
    person_asked: false,
    may_ask_for_a_person: false,
    reply: null,
    ...given,
  };
}

function page(
  items: PortalQuestion[],
  nextCursor: string | null = null,
): PortalQuestionPage {
  return { items, next_cursor: nextCursor, suggested: SUGGESTED };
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

test("the page says who answers and what to do when it is urgent, and names the one home", async () => {
  const { seen, assign } = openPage();
  const text = await field();
  const main = screen.getByRole("main");
  expect(
    within(main).getByRole("heading", { name: TITLE, level: 1 }),
  ).toBeTruthy();
  expect(within(main).getByText(WHO_ANSWERS)).toBeTruthy();
  expect(within(main).getByText(URGENT)).toBeTruthy();
  expect(
    within(main).getByText("Your question is about 101 Alder Way (home 101)."),
  ).toBeTruthy();
  expect(within(main).queryByRole("combobox")).toBeNull();
  expect(await within(main).findByText(NONE_YET)).toBeTruthy();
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
    "101 Alder Way (home 101)",
    "102 Alder Way (home 102)",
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

test("each home of the owner's home page links to the page, and nothing does where there is none", async () => {
  const { view } = openPage(
    { [UNITS]: () => json(200, units(unit(1), unit(2))) },
    HOMES,
  );
  const links = await screen.findAllByRole("link", { name: TITLE });
  expect(links.map((link) => link.closest("section"))).toEqual(
    screen.getAllByRole("heading").map((one) => one.closest("section")),
  );
  await userEvent.click(links[1] as HTMLElement);
  expect(await screen.findByText(WHO_ANSWERS)).toBeTruthy();
  expect(where()).toBe(PAGE);
  view.unmount();
  queryClient.clear();

  openPage({ [UNITS]: () => json(200, units()) }, HOMES);
  expect(await screen.findByText(NO_HOME)).toBeTruthy();
  expect(screen.queryByRole("link", { name: TITLE })).toBeNull();
});

// --- The assistant's answer ---------------------------------------------------

// The card of the tests below:
// protects=M4-3, "What the owner sees": the six states of a question read in the spec's words; a suggested question fills the text box and sends nothing; an answer shows each quotation with its title, number, heading and whole section, the mark of a section replaced since, and the figures with their day, all as text; a question that is looked at is asked again by itself, for two minutes at most; and "Ask a person" sends the question to the staff once, and each way it can fail has its line;
// fails_when=a line is reworded or stands in another state, a suggested question is sent by its button, a part of an answer is missing or becomes markup, the page never asks again, asks without an end or asks where nothing is looked at, the button stands where the server does not offer it, a second press sends again, or a press whose fate is not known reads as refused;
// no_claim=requests are stubbed: what answers a question, and whether a person may be asked for, are the server's.
const PERSON = `POST /api/portal/questions/${question(1).id}/person`;
const ANSWER: NonNullable<PortalQuestion["answer"]> = {
  as_of: "2025-02-26",
  parts: [
    {
      kind: "section",
      title: "Rules of Alder",
      section_number: "7.1",
      heading: "Pets",
      quotation: "Two <b>pets</b>.\nNo more.",
      section_text: "Two <b>pets</b>.\nNo more. Fish are no pets.",
      replaced: false,
    },
    {
      kind: "figures",
      figures: [
        { name: "owed", text: "Amount owed", value: "$10.00" },
        { name: "paid_ahead", text: "Paid ahead", value: "$0.00" },
      ],
    },
  ],
};

/** The lines of the one question shown, but for its home and its words. */
async function linesOfOne(): Promise<(string | null)[]> {
  const item = await screen.findByRole("listitem");
  return Array.from(item.querySelectorAll("p"))
    .slice(2)
    .map((line) => line.textContent);
}

test("a suggested question fills the text box, and only Send question sends it", async () => {
  const { asked } = openPage({
    [ASK]: () => json(200, question(1, { state: "looking" })),
  });
  const box = await field();
  const group = await screen.findByRole("group", {
    name: "Suggested questions",
  });
  expect(
    within(group)
      .getAllByRole("button")
      .map((one) => one.textContent),
  ).toEqual(SUGGESTED);
  await userEvent.click(
    within(group).getByRole("button", { name: SUGGESTED[1] }),
  );
  expect(box.value).toBe(SUGGESTED[1]);
  expect(document.activeElement).toBe(box);
  await settled();
  expect(await asked()).toEqual([]);
  await userEvent.click(button());
  expect(await screen.findByText("Your question was sent.")).toBeTruthy();
  expect((await asked()).map((one) => one.text)).toEqual([SUGGESTED[1]]);
});

test("an answer shows its quotations, its sections and its figures with their day, as text", async () => {
  const [section, figures] = ANSWER.parts;
  openPage({
    [LIST]: () =>
      json(
        200,
        page([
          question(1, {
            state: "answered",
            answer: {
              ...ANSWER,
              parts: [
                section as (typeof ANSWER.parts)[number],
                {
                  ...section,
                  section_number: "7.2",
                  replaced: true,
                } as (typeof ANSWER.parts)[number],
                figures as (typeof ANSWER.parts)[number],
              ],
            },
          }),
        ]),
      ),
  });
  const item = await screen.findByRole("listitem");
  const replaced = "An amendment has replaced this section since.";
  expect(await linesOfOne()).toEqual([
    "Rules of Alder, section 7.1, Pets, says:",
    "Rules of Alder, section 7.2, Pets, says:",
    replaced,
    "Amount owed: $10.00",
    "Paid ahead: $0.00",
    "as of Feb 26, 2025",
  ]);
  expect(item.querySelector("blockquote")?.textContent).toBe(
    "Two <b>pets</b>.\nNo more.",
  );
  const whole = item.querySelector("details") as HTMLDetailsElement;
  expect(whole.open).toBe(false);
  expect(whole.querySelector("summary")?.textContent).toBe(
    "Read the whole section",
  );
  expect(whole.querySelector("div")?.textContent).toBe(
    "Two <b>pets</b>.\nNo more. Fish are no pets.",
  );
  expect(item.querySelector("b")).toBeNull();
  // The server offers no person here, and the page offers none.
  expect(within(item).queryByRole("button")).toBeNull();
});

test("what follows an answer says what is left of the question", async () => {
  const reply = { text: "See the gate.", day: "2025-03-03" };
  const cases: [Partial<PortalQuestion>, string[]][] = [
    [
      { state: "looking" },
      ["Looking for an answer. You can leave this page and come back."],
    ],
    [
      { state: "with_staff", answer: ANSWER },
      ["The rest of your question was sent to the staff of Alder Management."],
    ],
    [{ state: "with_staff", answer: ANSWER, person_asked: true }, [WITH_STAFF]],
    [{ state: "answered", answer: ANSWER }, []],
    [
      { state: "answered", answer: ANSWER, reply },
      [REPLY_FROM, "See the gate.", MORE_HELP],
    ],
    [{ state: "closed", answer: ANSWER }, [CLOSED, MORE_HELP]],
  ];
  for (const [given, words] of cases) {
    const { view } = openPage({
      [LIST]: () => json(200, page([question(1, given)])),
    });
    const lines = await linesOfOne();
    // The answer's own four lines stand first.
    expect(lines.slice(given.answer ? 4 : 0)).toEqual(words);
    view.unmount();
    queryClient.clear();
  }
});

test("Ask a person sends the question to the staff once, and the page shows it with them", async () => {
  let current = question(1, {
    state: "answered",
    answer: ANSWER,
    may_ask_for_a_person: true,
  });
  let release: (response: Response) => void = () => {};
  const { calls } = openPage({
    [LIST]: () => json(200, page([current])),
    [PERSON]: () => new Promise<Response>((resolve) => (release = resolve)),
  });
  const press = await screen.findByRole("button", { name: "Ask a person" });
  expect(press.previousElementSibling?.textContent).toBe(
    "Did this not answer your question?",
  );
  fireEvent.click(press);
  fireEvent.click(press);
  await settled();
  current = question(1, { answer: ANSWER, person_asked: true });
  release(json(200, current));
  expect(await screen.findByText(WITH_STAFF)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Ask a person" })).toBeNull();
  // The button is gone: the keyboard's place is the question.
  expect(document.activeElement).toBe(
    screen.getByText(WITH_STAFF).closest("li"),
  );
  expect(
    calls.filter(
      (one) => `${one.method} ${new URL(one.url).pathname}` === PERSON,
    ),
  ).toHaveLength(1);
});

test("a press of Ask a person that was not carried out says so, and a 401 leads to sign in", async () => {
  const unknown =
    "We could not confirm that a person was asked. Try again: it will not be sent twice.";
  const changed =
    "This question has changed since you opened the page. It is shown here as it is now.";
  let answer: Answer = () => json(500, {});
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const { seen } = openPage({
    [LIST]: () =>
      json(
        200,
        page([
          question(1, {
            state: "answered",
            answer: ANSWER,
            may_ask_for_a_person: true,
          }),
        ]),
      ),
    [PERSON]: (request) => answer(request),
  });
  const cases: [Answer, string, number][] = [
    [() => json(500, {}), unknown, 0],
    [() => Promise.reject(new TypeError("no network")), unknown, 0],
    [() => json(403, {}), unknown, 0],
    [() => json(409, { error: "already_asked" }), changed, 1],
    [() => json(404, {}), changed, 1],
  ];
  for (const [given, words, readings] of cases) {
    answer = given;
    const press = (await screen.findByRole("button", {
      name: "Ask a person",
    })) as HTMLButtonElement;
    const before = seen().filter((one) => one === FIRST_PAGE).length;
    await userEvent.click(press);
    await vi.waitFor(() => expect(press.disabled).toBe(false));
    expect(screen.getByRole("alert").textContent).toBe(words);
    expect(seen().filter((one) => one === FIRST_PAGE).length - before).toBe(
      readings,
    );
  }
  answer = () => json(401, {});
  await userEvent.click(screen.getByRole("button", { name: "Ask a person" }));
  await vi.waitFor(() => expect(where()).toBe(SIGN_IN));
});

test.each([
  [
    "was replied to",
    409,
    [
      question(1, {
        state: "answered",
        answer: ANSWER,
        reply: { text: "Ask at the desk.", day: "2025-03-03" },
      }),
    ],
    "This question has changed since you opened the page. It is shown here as it is now.",
  ],
  ["is gone", 404, [], "The question you opened is no longer shown to you."],
] as [string, number, PortalQuestion[], string][])(
  "a press on a question that %s says so once the page shows it so",
  async (_, status, after, words) => {
    let items = [
      question(1, {
        state: "answered",
        answer: ANSWER,
        may_ask_for_a_person: true,
      }),
    ];
    openPage({
      [LIST]: () => json(200, page(items)),
      [PERSON]: () => {
        items = after;
        return json(status, { error: "already_finished" });
      },
    });
    await userEvent.click(
      await screen.findByRole("button", { name: "Ask a person" }),
    );
    await vi.waitFor(() =>
      expect(screen.queryByRole("button", { name: "Ask a person" })).toBeNull(),
    );
    expect(screen.getByRole("alert").textContent).toBe(words);
  },
);

test("a question that is looked at is asked again by itself, for two minutes and no longer, and one that is not is left", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    let current = question(1, { state: "looking" });
    let fails = false;
    const first = openPage({
      [LIST]: () => (fails ? json(500, {}) : json(200, page([current]))),
    });
    const readings = (of: typeof first) =>
      of.seen().filter((one) => one === FIRST_PAGE).length;
    await screen.findByText(/^Looking for an answer/);
    expect(readings(first)).toBe(1);
    await vi.advanceTimersByTimeAsync(5_100);
    expect(readings(first)).toBe(2);
    // A reading that fails is said, and the next is still asked.
    fails = true;
    await vi.advanceTimersByTimeAsync(5_000);
    expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
    expect(screen.getByText(/^Looking for an answer/)).toBeTruthy();
    fails = false;
    current = question(1, { state: "answered", answer: ANSWER });
    await vi.advanceTimersByTimeAsync(5_000);
    expect(await screen.findByText("Amount owed: $10.00")).toBeTruthy();
    const settledAt = readings(first);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(readings(first)).toBe(settledAt);
    first.view.unmount();
    queryClient.clear();

    current = question(1, { state: "looking" });
    const second = openPage({ [LIST]: () => json(200, page([current])) });
    await screen.findByText(/^Looking for an answer/);
    await vi.advanceTimersByTimeAsync(300_000);
    expect(readings(second)).toBe(25);
  } finally {
    vi.useRealTimers();
  }
});
