// The card of this file, which covers every test in it but the ones with a card of their own:
// protects=M2-3 criteria 2, 7, 10, 11, 18 and 20, the owner's page "Changes to your home": an owner asks to change the outside of a home they own today and reads what was decided, in the spec's words for each state; chooses the home where they own more than one; keeps their words on every failure and is never told that a request was not received where the page cannot know; sends one press once, also when it is tried again; sends a denied request, or one that needs more information, again from its own words; and leaves the page as they leave their home;
// fails_when=a line of the page is reworded or stands in another state; a home or a kind is chosen for the owner; a request with a part missing is sent; a second press sends again while one is away; a request tried again unchanged has a new `press_id`, or a changed one, or one after a success, has an old one; a failure clears the text; no answer, a 403 or a 500 reads as a refusal; the list is not read again after a success or a change; the button stands where the server does not offer it or stays once the request was sent again; typed text is set as HTML; or a 401 or a visitor with no session ends anywhere but at the portal's sign-in;
// no_claim=requests are stubbed, with made-up values typed by the generated schema: that the server stores a press once, refuses the sixth request and sends nothing of another login is held by the server's tests. Nothing is seen of how the page looks or of its width: a browser file holds that.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { ChangeDecision } from "../changeDecision";
import { Root } from "../Root";
import {
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import type {
  PortalChange,
  PortalChangePage,
  PortalMe,
  PortalUnit,
} from "./client";
import { PORTAL_SESSION_KEY } from "./session";

type Answer = (request: Request) => Response | Promise<Response>;
type Decision = NonNullable<PortalChange["decision"]>;

beforeEach(() => {
  window.localStorage.clear();
});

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
const ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Alder Association 1",
};

const PAGE = "/portal/changes";
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const REMEMBERED = "portal.company";
const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/portal/me";
const UNITS = "GET /api/portal/units";
const LIST = "GET /api/portal/architectural-requests";
const SEND = "POST /api/portal/architectural-requests";
const FIRST_PAGE = `${LIST}?limit=50`;

const SENT = "Your request was sent to the staff of Alder Management.";
const UNKNOWN =
  "We could not confirm that your request was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";
const CHANGED =
  "This request has changed since you opened the page. It is shown here as it is now.";
const NOT_LOADED = "Could not load. Reload the page to try again.";
const NONE_YET = "You have not sent a request yet.";
const WAITS = "The decision will be shown here.";
const WORDS = "A cedar fence along the back.";

function unitId(number: number): string {
  return `01960000-0000-7000-8000-00000000010${number}`;
}

function unit(number: number): PortalUnit {
  return {
    unit: {
      id: unitId(number),
      label: `010${number}`,
      street: `010${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: ASSOCIATION,
    owned_since: "2025-01-01",
    has_ledger: false,
    balance_cents: 0,
    brought_forward_cents: 0,
  };
}

function units(...items: PortalUnit[]) {
  return { as_of: "2025-02-28", items };
}

function change(
  number: number,
  given: Partial<PortalChange> = {},
): PortalChange {
  return {
    id: `01960000-0000-7000-8000-00000000020${number}`,
    unit: { id: unitId(1), label: "0101", street: "0101 Alder Way" },
    association: ASSOCIATION,
    kind: "fence",
    text: `Request ${number}`,
    sent_on: "2025-02-26",
    state: "waiting",
    follows_sent_on: null,
    sent_again_on: null,
    may_send_again: false,
    corrects_shown_on: null,
    decision: null,
    ...given,
  };
}

const SECTION: NonNullable<Decision["section"]> = {
  title: "Rules of Alder",
  section_number: "7.1",
  heading: "Fences",
  section_text: "No <b>fence</b>\nover five feet.",
  replaced: false,
};

function decision(given: Partial<Decision> = {}): Decision {
  return {
    decided_by: "committee",
    decided_on: "2025-03-03",
    recorded_on: "2025-03-04",
    text: null,
    section: null,
    ...given,
  };
}

const DENIED = change(1, {
  kind: "roof",
  state: "denied",
  may_send_again: true,
  decision: decision({ text: "Too high.", section: SECTION }),
});

function page(
  items: PortalChange[],
  nextCursor: string | null = null,
): PortalChangePage {
  return { items, next_cursor: nextCursor };
}

function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** Draws the whole app at the page's address for the signed-in owner, with
 * one home and no request but for what a test's own routes say. */
function openPage(routes: Record<string, Answer> = {}) {
  const assign = stubLocation(PAGE);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units(unit(1))),
    [LIST]: () => json(200, page([])),
    ...routes,
  });
  const view = renderAt(
    PAGE,
    <>
      <Root />
      <Where />
    </>,
  );
  /** The bodies of the requests sent so far. */
  const asked = () =>
    Promise.all(
      stub.calls
        .filter(
          (request) =>
            `${request.method} ${new URL(request.url).pathname}` === SEND,
        )
        .map(
          (request) =>
            request.clone().json() as Promise<Record<string, unknown>>,
        ),
    );
  return { ...stub, assign, view, asked };
}

async function field(): Promise<HTMLTextAreaElement> {
  return (await screen.findByRole("textbox", {
    name: "Describe the change",
  })) as HTMLTextAreaElement;
}

function kind(): HTMLSelectElement {
  return screen.getByRole("combobox", {
    name: "What do you want to change?",
  }) as HTMLSelectElement;
}

function button(name = "Send request"): HTMLButtonElement {
  return screen.getByRole("button", { name }) as HTMLButtonElement;
}

async function fill(words = WORDS, of = "fence") {
  fireEvent.change(await field(), { target: { value: words } });
  fireEvent.change(kind(), { target: { value: of } });
}

async function press() {
  await userEvent.click(button());
  await vi.waitFor(() => expect(button().disabled).toBe(false));
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

// --- The page and its form ----------------------------------------------------

test("the page says who decides and that a request is no approval, and asks for a kind and a description", async () => {
  const { seen, assign } = openPage();
  const text = await field();
  const main = within(screen.getByRole("main"));
  expect(
    main.getByRole("heading", { name: "Changes to your home", level: 1 }),
  ).toBeTruthy();
  for (const line of [
    "Your association decides whether the outside of a home may be changed. The staff of Alder Management pass your request on and show the decision here. Sending a request is not an approval.",
    "Your association's documents may set a time limit for the decision. This page does not show it: ask Alder Management.",
    "Say where it is, its size, its materials and its colors. This page takes no drawings or samples: give those to Alder Management directly.",
    "Your request is about 101 Alder Way (home 0101).",
  ]) {
    expect(main.getByText(line)).toBeTruthy();
  }
  expect(await main.findByText(NONE_YET)).toBeTruthy();
  expect(text.maxLength).toBe(2000);
  expect(kind().value).toBe("");
  expect(Array.from(kind().options).map((option) => option.text)).toEqual([
    "Choose one",
    "Paint or color",
    "Fence or gate",
    "Roof",
    "Solar",
    "Trees and planting",
    "Addition or structure",
    "Something else",
  ]);
  expect(main.queryByRole("combobox", { name: "Home" })).toBeNull();
  expect(main.queryByRole("button", { name: "Cancel" })).toBeNull();
  expect(
    main.getByRole("link", { name: "Back to your homes" }).getAttribute("href"),
  ).toBe("/portal");
  await settled();
  expect(seen().sort()).toEqual([CSRF, ME, UNITS, FIRST_PAGE].sort());
  expect(assign).not.toHaveBeenCalled();
});

test("each part that is missing is said, with the keyboard put there, and nothing is sent until all are given", async () => {
  const { asked } = openPage({
    [UNITS]: () => json(200, units(unit(1), unit(2))),
    [SEND]: () => json(200, change(1)),
  });
  const text = await field();
  const home = screen.getByRole("combobox", {
    name: "Home",
  }) as HTMLSelectElement;
  expect(home.value).toBe("");
  async function missing(line: string, at: HTMLElement) {
    await userEvent.click(button());
    expect(screen.getByRole("alert").textContent).toBe(line);
    expect(document.activeElement).toBe(at);
    expect(at.getAttribute("aria-invalid")).toBe("true");
  }
  await missing("Choose a home.", home);
  await userEvent.selectOptions(home, "102 Alder Way (home 0102)");
  await missing("Choose what you want to change.", kind());
  await userEvent.selectOptions(kind(), "Solar");
  await missing("Describe the change.", text);
  fireEvent.change(text, { target: { value: " \n " } });
  await missing("Describe the change.", text);
  await settled();
  expect(await asked()).toEqual([]);

  fireEvent.change(text, { target: { value: ` ${WORDS}\n` } });
  await press();
  expect(screen.getByText(SENT)).toBeTruthy();
  expect(await asked()).toEqual([
    {
      press_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
      unit_id: unitId(2),
      kind: "solar",
      text: WORDS,
      follows_id: null,
    },
  ]);
});

test("an owner of no home has no form and no button to send again, and homes or a list that cannot be read say so alone", async () => {
  const none = openPage({
    [UNITS]: () => json(200, units()),
    [LIST]: () => json(200, page([DENIED])),
  });
  expect(
    await screen.findByText("No home is linked to this login."),
  ).toBeTruthy();
  expect(await screen.findByText("Too high.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /^Send/ })).toBeNull();
  none.view.unmount();
  queryClient.clear();

  const failed = openPage({ [UNITS]: () => json(500, {}) });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(await screen.findByText(NONE_YET)).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
  failed.view.unmount();
  queryClient.clear();

  openPage({ [LIST]: () => json(500, {}) });
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(await field()).toBeTruthy();
  expect(screen.queryByText(NONE_YET)).toBeNull();
});

// --- Sending ------------------------------------------------------------------

test("while a request is away it cannot be sent again; stored, the form is cleared, the page says so and the list is read again", async () => {
  let answer: ((response: Response) => void) | undefined;
  let stored = false;
  const { asked, seen } = openPage({
    [LIST]: () => json(200, page(stored ? [change(1, { text: WORDS })] : [])),
    [SEND]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  await fill();
  const text = await field();
  const form = text.closest("form") as HTMLFormElement;
  fireEvent.submit(form);
  fireEvent.submit(form);
  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(button().disabled).toBe(true);
  expect(text.readOnly).toBe(true);
  fireEvent.submit(form);
  await settled();
  expect(await asked()).toHaveLength(1);

  stored = true;
  answer?.(json(200, change(1, { text: WORDS })));
  expect((await screen.findByText(SENT)).getAttribute("role")).toBe("status");
  expect(text.value).toBe("");
  expect(kind().value).toBe("");
  expect(await screen.findByText(WAITS)).toBeTruthy();
  expect(seen().filter((one) => one === FIRST_PAGE)).toHaveLength(2);
});

test("a request tried again unchanged goes under the same press; another kind, other words and one after a success have their own", async () => {
  let fails = true;
  const { asked } = openPage({
    [SEND]: () => {
      if (fails) {
        throw new TypeError("Failed to fetch");
      }
      return json(200, change(1));
    },
  });
  await fill();
  await press();
  expect(screen.getByRole("alert").textContent).toBe(UNKNOWN);
  await press();
  await fill(WORDS, "roof");
  await press();
  await fill("Another.");
  await press();
  fails = false;
  await fill();
  await press();
  expect(await screen.findByText(SENT)).toBeTruthy();
  await fill();
  await press();
  const presses = (await asked()).map((body) => body.press_id);
  expect(presses).toHaveLength(6);
  const [first, again, otherKind, otherWords, back, after] = presses;
  expect(again).toBe(first);
  expect(back).toBe(first);
  expect(new Set([first, otherKind, otherWords, after]).size).toBe(4);
});

const conflict = (error: string) => () => json(409, { error });
test.each([
  [
    "the sixth of a day",
    conflict("too_many_today"),
    "You have sent five requests today. You can send more tomorrow, or contact Alder Management directly.",
  ],
  [
    "a login turned off",
    conflict("login_disabled"),
    "This login can no longer send requests. Contact Alder Management directly.",
  ],
  [
    "a home not theirs",
    () => json(404, { detail: "Not found" }),
    "This login cannot ask about that home today. Contact Alder Management directly.",
  ],
  [
    "a press of another request",
    conflict("key_reuse_mismatch"),
    "Your request was not accepted. Try again.",
  ],
  [
    "a text not taken",
    () => json(422, { detail: [] }),
    "Your request was not accepted as it is written. Change it and try again.",
  ],
  ["a conflict with no line", conflict("something_new"), UNKNOWN],
  [
    "no CSRF token",
    () => new Response("<h1>Forbidden</h1>", { status: 403 }),
    UNKNOWN,
  ],
  ["a 500", () => json(500, {}), UNKNOWN],
  [
    "a 502 that is no JSON",
    () => new Response("<h1>Bad gateway</h1>", { status: 502 }),
    UNKNOWN,
  ],
] as [string, Answer, string][])(
  "%s has its line and keeps what was typed",
  async (which, answer, line) => {
    const { asked, seen } = openPage({ [SEND]: answer });
    await fill();
    await press();
    expect(screen.getByRole("alert").textContent).toBe(line);
    expect((await field()).value).toBe(WORDS);
    expect(kind().value).toBe("fence");
    expect(screen.queryByText(SENT)).toBeNull();
    // The cookie is asked for once more where the token was refused.
    expect(seen().filter((one) => one === CSRF)).toHaveLength(
      which === "no CSRF token" ? 2 : 1,
    );
    await press();
    const [first, second] = await asked();
    expect(second?.press_id === first?.press_id).toBe(
      which !== "a press of another request",
    );
  },
);

// --- The list -----------------------------------------------------------------

test("each of the six states has its pill and its words, with the board where the board decided", async () => {
  const rests = "This rests on Rules of Alder, section 7.1, Fences.";
  const cases: [Partial<PortalChange>, string, string, string[]][] = [
    [{}, "With the staff", "pill blue", [WAITS]],
    [
      { state: "approved", decision: decision({ section: SECTION }) },
      "Approved",
      "pill green",
      [
        "The architectural committee of Alder Association 1 approved this on Mar 3, 2025.",
        rests,
      ],
    ],
    [
      {
        state: "approved_with_conditions",
        decision: decision({
          decided_by: "board",
          text: "Stain it.\nKeep it low.",
          section: SECTION,
        }),
      },
      "Approved with conditions",
      "pill green",
      [
        "The board of Alder Association 1 approved this on Mar 3, 2025, with these conditions:",
        "Stain it.\nKeep it low.",
        rests,
      ],
    ],
    [
      {
        state: "denied",
        decision: decision({
          text: "Too high.",
          section: { ...SECTION, replaced: true },
        }),
      },
      "Denied",
      "pill grey",
      [
        "The architectural committee of Alder Association 1 denied this on Mar 3, 2025:",
        "Too high.",
        rests,
        "An amendment has replaced this section since.",
      ],
    ],
    [
      {
        state: "more_information",
        decision: decision({
          decided_by: null,
          decided_on: null,
          text: "A drawing.",
        }),
      },
      "More information needed",
      "pill amber",
      [
        "The staff of Alder Management need more information before this can be decided:",
        "A drawing.",
      ],
    ],
    [
      {
        state: "closed",
        decision: decision({
          decided_by: null,
          decided_on: null,
          text: "You asked us to.",
        }),
      },
      "Closed",
      "pill grey",
      [
        "The staff of Alder Management closed this without a decision:",
        "You asked us to.",
      ],
    ],
  ];
  openPage({
    [LIST]: () =>
      json(200, page(cases.map(([given], place) => change(place + 1, given)))),
  });
  const items = within(await screen.findByRole("list")).getAllByRole(
    "listitem",
  );
  expect(items).toHaveLength(cases.length);
  cases.forEach(([, text, pill, lines], place) => {
    const item = items[place] as HTMLElement;
    const head = item.firstElementChild as HTMLElement;
    expect(head.textContent).toBe(text);
    expect(head.className).toBe(pill);
    expect(within(item).getByRole("heading").textContent).toBe("Fence or gate");
    expect(
      Array.from(item.querySelectorAll("p")).map((line) => line.textContent),
      text,
    ).toEqual([
      "101 Alder Way (home 0101), sent on Feb 26, 2025",
      `Request ${place + 1}`,
      ...lines,
    ]);
  });
  // None of them may be sent again, says the server.
  expect(within(screen.getByRole("list")).queryByRole("button")).toBeNull();
});

test("a correction says so above what stands, and one that nothing was decided says the request is with the staff again", async () => {
  openPage({
    [LIST]: () =>
      json(
        200,
        page([
          change(2, {
            state: "approved",
            corrects_shown_on: "2025-03-01",
            decision: decision(),
          }),
          change(1, { corrects_shown_on: "2025-03-01" }),
        ]),
      ),
  });
  const [corrected, again] = within(
    await screen.findByRole("list"),
  ).getAllByRole("listitem");
  const lines = (item?: HTMLElement) =>
    Array.from(item?.querySelectorAll("p") ?? [])
      .slice(2)
      .map((line) => line.textContent);
  expect(lines(corrected)).toEqual([
    "This corrects what was shown here on Mar 1, 2025.",
    "The architectural committee of Alder Association 1 approved this on Mar 3, 2025.",
  ]);
  expect(again?.firstElementChild?.textContent).toBe("With the staff");
  expect(lines(again)).toEqual([
    "The decision shown here on Mar 1, 2025 was recorded by mistake. Your request is with the staff again.",
    WAITS,
  ]);
});

test("typed text and a section's text that hold markup are shown as their text, and the whole section opens", async () => {
  const markup = '<img src="x"><b>bold</b>';
  openPage({
    [LIST]: () =>
      json(
        200,
        page([
          change(1, {
            text: markup,
            state: "denied",
            decision: decision({ text: markup, section: SECTION }),
          }),
        ]),
      ),
  });
  expect(await screen.findAllByText(markup)).toHaveLength(2);
  expect(screen.getByRole("main").querySelector("img, b")).toBeNull();
  const whole = document.querySelector("details") as HTMLDetailsElement;
  expect(whole.open).toBe(false);
  expect(whole.querySelector("summary")?.textContent).toBe(
    "Read the whole section",
  );
  expect(whole.querySelector("div")?.textContent).toBe(SECTION.section_text);
});

test("Load more reads the next page under the first, and keeps what is shown where it fails", async () => {
  let fails = true;
  const { seen } = openPage({
    [LIST]: (request) => {
      if (new URL(request.url).searchParams.get("cursor") === null) {
        return json(200, page([change(2)], "next"));
      }
      return fails ? json(500, {}) : json(200, page([change(1)]));
    },
  });
  await userEvent.click(
    await screen.findByRole("button", { name: "Load more" }),
  );
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.getByText("Request 2")).toBeTruthy();
  fails = false;
  await userEvent.click(button("Load more"));
  await screen.findByText("Request 1");
  expect(
    Array.from(document.querySelectorAll(".changes-words")).map(
      (words) => words.textContent,
    ),
  ).toEqual(["Request 2", "Request 1"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toContain(`${FIRST_PAGE}&cursor=next`);
});

// --- Sending again ------------------------------------------------------------

test("Send a new request opens the form on the denied request's own words with its home fixed, and once sent the earlier one says so", async () => {
  let items = [DENIED];
  const { asked } = openPage({
    [UNITS]: () => json(200, units(unit(1), unit(2))),
    [LIST]: () => json(200, page(items)),
    [SEND]: () => {
      items = [
        change(2, { sent_on: "2025-03-09", follows_sent_on: "2025-02-26" }),
        { ...DENIED, may_send_again: false, sent_again_on: "2025-03-09" },
      ];
      return json(200, items[0]);
    },
  });
  await field();
  await userEvent.click(
    await screen.findByRole("button", { name: "Send a new request" }),
  );
  const text = await field();
  expect(document.activeElement).toBe(kind());
  expect(text.value).toBe("Request 1");
  expect(kind().value).toBe("roof");
  const form = within(screen.getByRole("form", { name: "Your request" }));
  expect(
    form.getByText("This follows your request of Feb 26, 2025."),
  ).toBeTruthy();
  expect(
    form.getByText("Your request is about 101 Alder Way (home 0101)."),
  ).toBeTruthy();
  expect(form.queryByRole("combobox", { name: "Home" })).toBeNull();

  await fill("Lower now.", "fence");
  // The button once more keeps what was changed since.
  await userEvent.click(button("Send a new request"));
  expect(text.value).toBe("Lower now.");
  await press();
  expect(await asked()).toMatchObject([
    {
      unit_id: unitId(1),
      kind: "fence",
      text: "Lower now.",
      follows_id: DENIED.id,
    },
  ]);
  expect(screen.getByText(SENT)).toBeTruthy();
  expect(
    await screen.findByText("You sent this again on Mar 9, 2025."),
  ).toBeTruthy();
  expect(
    screen.queryByRole("button", { name: "Send a new request" }),
  ).toBeNull();
  expect(form.queryByText(/^This follows/)).toBeNull();
  expect(text.value).toBe("");
  // The later one names the day of the one it follows.
  expect(
    await within(screen.getByRole("list")).findByText(
      "This follows your request of Feb 26, 2025.",
    ),
  ).toBeTruthy();
});

test("Cancel gives back what stood in the form and puts the keyboard on the button that opened it", async () => {
  const { asked } = openPage({
    [LIST]: () =>
      json(
        200,
        page([
          change(1, {
            state: "more_information",
            may_send_again: true,
            decision: decision({
              decided_by: null,
              decided_on: null,
              text: "A drawing.",
            }),
          }),
        ]),
      ),
  });
  await fill("My own words.", "solar");
  await userEvent.click(
    await screen.findByRole("button", { name: "Send it again" }),
  );
  expect((await field()).value).toBe("Request 1");
  await userEvent.click(button("Cancel"));
  expect((await field()).value).toBe("My own words.");
  expect(kind().value).toBe("solar");
  expect(document.activeElement).toBe(button("Send it again"));
  expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  expect(await asked()).toEqual([]);
});

test.each(["cannot_be_followed", "already_followed"])(
  "%s says that the request has changed, asks for the list again and keeps the text",
  async (code) => {
    let items = [DENIED];
    const { seen } = openPage({
      [LIST]: () => json(200, page(items)),
      [SEND]: () => {
        items = [change(1)];
        return json(409, { error: code });
      },
    });
    await field();
    await userEvent.click(
      await screen.findByRole("button", { name: "Send a new request" }),
    );
    await fill("Lower now.");
    await press();
    expect(screen.getByRole("alert").textContent).toBe(CHANGED);
    expect(await screen.findByText(WAITS)).toBeTruthy();
    expect((await field()).value).toBe("Lower now.");
    expect(seen().filter((one) => one === FIRST_PAGE)).toHaveLength(2);
    expect(
      screen.queryByRole("button", { name: "Send a new request" }),
    ).toBeNull();
  },
);

// --- Coming and going ---------------------------------------------------------

test.each([UNITS, LIST, SEND])(
  "a 401 of %s leads to the company's sign-in page with nothing left cached",
  async (route) => {
    window.localStorage.setItem(REMEMBERED, OWNER.company.id);
    const { assign } = openPage({
      [route]: () => json(401, { detail: "Unauthorized" }),
    });
    if (route === SEND) {
      await fill();
      await userEvent.click(button());
    }
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
    ).toBeTruthy();
    expect(where()).toBe(SIGN_IN);
    expect(
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.queryKey),
    ).toEqual([PORTAL_SESSION_KEY]);
    expect(assign).not.toHaveBeenCalled();
  },
);

test("a visitor with no session is led to sign in and nothing of the page is asked", async () => {
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const { seen } = openPage({
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  await settled();
  expect(seen()).toEqual([CSRF, ME]);
});

// protects=M2-3 criterion 19, the part both sides share: `ChangeDecision` draws the outcome `not_decided`, which the staff's form names, exactly as the owner's page draws the request that then waits;
// fails_when=the two differ by a word or an element;
// no_claim=that the staff's form draws this component with what it then sends is held by that page's tests.
test("nothing was decided reads as a request that waits", () => {
  const drawn = (outcome: "waiting" | "not_decided") =>
    render(
      <ChangeDecision
        outcome={outcome}
        decided_by={null}
        decided_on={null}
        text={null}
        section={null}
        association={ASSOCIATION.name}
        company={OWNER.company.name}
        corrects_shown_on="2025-03-01"
      />,
    ).container.innerHTML;
  expect(drawn("not_decided")).toBe(drawn("waiting"));
});
