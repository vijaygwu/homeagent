// The frame of the Inspections page (docs/specs/m4-7-1-inspections.md,
// "The page", criteria 21 and 22): every address of the spec's table opens
// its view and marks its link, the frame asks its one reading and says so
// when that reading fails or names no association, and it hands a view
// what the view needs.
//
// The views of the rounds and of the rule lines are the real ones. The
// three views two later parts build, a round, the violations and a letter,
// stand in this file as probes: each draws a heading and keeps what it was
// handed. So this file holds the frame, whatever those views come to draw,
// and their own tests hold them.
import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { StaffUser } from "../api/client";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import {
  ACCOUNTANT,
  ASSOCIATION_ID,
  ASSOCIATION_NAME,
  HEADER,
  HEADER_ROUTE,
  MANAGER,
  PAGE,
  READ_ONLY,
  READING_ROUTE,
  ROUND_FEBRUARY,
  reading,
  signedInAs,
} from "../test/inspections";
import { Inspections } from "./Inspections";
import type { RoundProps } from "./inspections/Round";
import type { ViolationsProps } from "./inspections/Violations";

// What each of the three views was handed when it was last drawn.
const handed = vi.hoisted(() => ({
  round: null as unknown,
  violations: null as unknown,
  letter: null as unknown,
}));
vi.mock("./inspections/Round", () => ({
  Round: (props: unknown) => {
    handed.round = props;
    return <h2>Round</h2>;
  },
}));
vi.mock("./inspections/Violations", () => ({
  Violations: (props: unknown) => {
    handed.violations = props;
    return <h2>Violations</h2>;
  },
}));
vi.mock("./inspections/Letter", () => ({
  Letter: (props: unknown) => {
    handed.letter = props;
    return <h2>Letter</h2>;
  },
}));

const VIOLATION_ID = "01960000-0000-7000-8000-0000000000f3";
const READ = `GET /api/associations/${ASSOCIATION_ID}/inspections`;
const WAITING = "GET /api/work/waiting";

/** The whole app, as a person of a role, with the header's reading and
 * the page's reading answered. */
function appAs(user: StaffUser, answer: () => Response | Promise<Response>) {
  return stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, user),
    [HEADER_ROUTE]: () => json(200, HEADER),
    [READING_ROUTE]: answer,
  });
}

/** The `nav` of the page's three links, which stands in `main`. */
function views(): HTMLElement {
  return screen.getByRole("navigation", { name: "Inspections" });
}

/** The words of the links of a `nav` that are marked as the current
 * place. */
function marked(nav: HTMLElement): (string | null)[] {
  return within(nav)
    .getAllByRole("link")
    .filter((link) => link.hasAttribute("aria-current"))
    .map((link) => {
      expect(link.getAttribute("aria-current")).toBe("page");
      return link.textContent;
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

/** The page alone, without the shell, at any address under the page's:
 * the frame reads its view from the path. */
function drawPage(path: string) {
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/inspections/*"
        element={
          <>
            <Inspections />
            <Address />
          </>
        }
      />
    </Routes>,
  );
}

// The six addresses of the spec's table: each with the link that is
// marked there, and how its view is known: the table of the rounds, the
// first card of the rule lines, or the heading of a probe.
const ADDRESSES: [string, string, "Rounds" | "Rules" | { probe: string }][] = [
  [PAGE, "Rounds", "Rounds"],
  [`${PAGE}/rounds/${ROUND_FEBRUARY.id}`, "Rounds", { probe: "Round" }],
  [`${PAGE}/violations`, "Violations", { probe: "Violations" }],
  [`${PAGE}/violations/${VIOLATION_ID}`, "Violations", { probe: "Violations" }],
  [
    `${PAGE}/violations/${VIOLATION_ID}/notices/1`,
    "Violations",
    { probe: "Letter" },
  ],
  [`${PAGE}/rules`, "Rules", "Rules"],
];

// protects=M4-7-1 criterion 21, for the frame: every address of the spec's table opens the app's one Inspections page under its tab, with its title, the three links that have addresses in a `nav` of their own and the link of the view marked, and draws the view the address names and nothing around it: the rounds, the rule lines, a round, the violations or a letter; the page asks its one reading and nothing else, and names the association in no line of its own;
// fails_when=an address of the six draws no page, another view or another title, the `nav` is missing, is not named, stands outside `main`, holds another link or an address written otherwise, no link or two are marked or the wrong one is, the tab Inspections is not the marked tab, the page asks more than its reading or asks it twice, the frame draws anything but its title, its links and the view, or the page writes the association's name;
// no_claim=the session, the header's reading and the page's reading are stubbed, and three of the views are probes of this file: what a round, the violations and a letter show is their own parts' tests'. That the browser's Back returns to a list as it stood is those parts' and the browser file's.
test.each(ADDRESSES)(
  "%s opens its view, with %s marked",
  async (path, link, view) => {
    const fetched = appAs(MANAGER, () => json(200, reading()));
    renderAt(path, <App />);
    const main = await screen.findByRole("main");
    // The view is there once the reading has arrived.
    if (view === "Rounds") {
      expect(
        await within(main).findByRole("table", { name: "Rounds" }),
      ).toBeTruthy();
    } else if (view === "Rules") {
      expect(
        await within(main).findByRole("region", { name: "Lawn" }),
      ).toBeTruthy();
    } else {
      expect(
        await within(main).findByRole("heading", {
          level: 2,
          name: view.probe,
        }),
      ).toBeTruthy();
    }

    // The title, and under it the three links, in `main`.
    const section = main.querySelector("section.inspections-page");
    expect(section).not.toBeNull();
    expect(within(main).getByRole("heading", { level: 1 }).textContent).toBe(
      "Inspections",
    );
    const nav = views();
    expect(main.contains(nav)).toBe(true);
    expect(nav.previousElementSibling?.tagName).toBe("H1");
    expect(
      within(nav)
        .getAllByRole("link")
        .map((one) => [one.textContent, one.getAttribute("href")]),
    ).toEqual([
      ["Rounds", PAGE],
      ["Violations", `${PAGE}/violations`],
      ["Rules", `${PAGE}/rules`],
    ]);
    expect(marked(nav)).toEqual([link]);
    // The tab of the page is the marked tab, whichever view is drawn.
    expect(
      marked(screen.getByRole("navigation", { name: "Association" })),
    ).toEqual(["Inspections"]);

    // The frame draws its title, its links and the view, and nothing
    // else: seen where the view is one element.
    if (typeof view !== "string") {
      expect(
        Array.from(section?.children ?? []).map((child) => [
          child.tagName,
          child.textContent,
        ]),
      ).toEqual([
        ["H1", "Inspections"],
        ["NAV", "RoundsViolationsRules"],
        ["H2", view.probe],
      ]);
    }

    // The page asks its one reading; the header asks its own.
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(fetched.seen()).toEqual([
      "GET /api/auth/csrf",
      "GET /api/me",
      `GET /api/work/associations/${ASSOCIATION_ID}`,
      READ,
    ]);
    // The header names the association: the page does not, where no
    // document's title holds the name.
    expect(
      await within(
        screen.getByRole("region", { name: "Association in view" }),
      ).findByRole("heading", { level: 2, name: ASSOCIATION_NAME }),
    ).toBeTruthy();
    if (view !== "Rules") {
      expect(main.textContent).not.toContain(ASSOCIATION_NAME);
    }
  },
);

// protects=M4-7-1 criterion 21: the three links are links with addresses, so that a person moves between the views and the browser's Back returns to the one before; the mark follows the address, and the page keeps its reading while a person moves between its views;
// fails_when=a link leads to another view than its words say or to no address, the mark stays behind, a view is drawn under another's address, or moving between the views asks the page's reading again;
// no_claim=the page is drawn alone, without the shell, with its reading stubbed; a browser's own Back is the browser file's.
test("the three links lead to their views, the mark follows, and the reading is asked once", async () => {
  signedInAs(MANAGER);
  const fetched = stubFetch({
    [READING_ROUTE]: () => json(200, reading()),
  });
  drawPage(PAGE);
  await screen.findByRole("table", { name: "Rounds" });
  const where = () => screen.getByTestId("address").textContent;
  expect(marked(views())).toEqual(["Rounds"]);

  await userEvent.click(within(views()).getByRole("link", { name: "Rules" }));
  expect(where()).toBe(`${PAGE}/rules`);
  expect(await screen.findByRole("region", { name: "Vehicles" })).toBeTruthy();
  expect(screen.queryByRole("table", { name: "Rounds" })).toBeNull();
  expect(marked(views())).toEqual(["Rules"]);

  await userEvent.click(
    within(views()).getByRole("link", { name: "Violations" }),
  );
  expect(where()).toBe(`${PAGE}/violations`);
  expect(
    screen.getByRole("heading", { level: 2, name: "Violations" }),
  ).toBeTruthy();
  expect(screen.queryByRole("region", { name: "Vehicles" })).toBeNull();
  expect(marked(views())).toEqual(["Violations"]);

  await userEvent.click(within(views()).getByRole("link", { name: "Rounds" }));
  expect(where()).toBe(PAGE);
  expect(screen.getByRole("table", { name: "Rounds" })).toBeTruthy();
  expect(marked(views())).toEqual(["Rounds"]);

  // A round's day is a link of the view, and leads to the round, under
  // Rounds.
  await userEvent.click(screen.getByRole("link", { name: "Feb 12, 2025" }));
  expect(where()).toBe(`${PAGE}/rounds/${ROUND_FEBRUARY.id}`);
  expect(screen.getByRole("heading", { level: 2, name: "Round" })).toBeTruthy();
  expect(marked(views())).toEqual(["Rounds"]);

  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen()).toEqual([READ]);
});

// protects=in the app, where each of the six addresses is a route of its own, a person who moves between the views stays on one page: the frame keeps its reading and the header its own, and neither is asked again for a view;
// fails_when=a route of the six draws the page anew, so that the page's reading or the header's is asked again when a link of the views is followed, or a view is drawn under another's address;
// no_claim=the session and the two readings are stubbed; the links are followed in jsdom and not in a browser.
test("in the app, moving between the views asks neither the page's reading nor the header's again", async () => {
  const fetched = appAs(MANAGER, () => json(200, reading()));
  renderAt(PAGE, <App />);
  const main = await screen.findByRole("main");
  await within(main).findByRole("table", { name: "Rounds" });

  await userEvent.click(within(views()).getByRole("link", { name: "Rules" }));
  expect(
    await within(main).findByRole("region", { name: "Lawn" }),
  ).toBeTruthy();
  await userEvent.click(
    within(views()).getByRole("link", { name: "Violations" }),
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Violations" }),
  ).toBeTruthy();
  await userEvent.click(within(views()).getByRole("link", { name: "Rounds" }));
  await userEvent.click(
    within(main).getByRole("link", { name: "Feb 12, 2025" }),
  );
  expect(
    within(main).getByRole("heading", { level: 2, name: "Round" }),
  ).toBeTruthy();
  expect(marked(views())).toEqual(["Rounds"]);

  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(fetched.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET /api/work/associations/${ASSOCIATION_ID}`,
    READ,
  ]);
});

// protects=a person is told what the page is doing and what went wrong: that the inspections are on their way, that they could not be loaded, with a way to try again, and that an address names no association of the company; the three links stand in every case, so that a view that failed is not a dead end;
// fails_when=a reading on its way or a failed one shows a view, an empty page or another sentence, the failure is no alert or has no button, "Try again" does not ask again, or the links are missing while the page waits or fails;
// no_claim=the reading is stubbed with a 500 twice and then an answer; the page is drawn alone, without the shell.
test("the frame says that it loads and that it failed, with a way to try again", async () => {
  signedInAs(MANAGER);
  let failing = true;
  let release: (answer: Response) => void = () => {};
  const waited = new Promise<Response>((resolve) => {
    release = resolve;
  });
  let first = true;
  const fetched = stubFetch({
    [READING_ROUTE]: () => {
      if (first) {
        first = false;
        return waited;
      }
      return failing
        ? json(500, { detail: "Server error" })
        : json(200, reading());
    },
  });
  drawPage(`${PAGE}/rules`);
  // On its way: the title, the links and the one line.
  expect(await screen.findByText("Loading the inspections…")).toBeTruthy();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Inspections",
  );
  expect(marked(views())).toEqual(["Rules"]);
  expect(screen.queryByRole("region")).toBeNull();

  // It failed: an alert with a button, and the links still.
  release(json(500, { detail: "Server error" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the inspections. Try again");
  expect(alert.className).toBe("error");
  expect(marked(views())).toEqual(["Rules"]);
  expect(screen.queryByRole("region")).toBeNull();
  // It fails again, and says so again.
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(screen.getByRole("alert").textContent).toBe(
    "Could not load the inspections. Try again",
  );
  // Then it is answered: the view.
  failing = false;
  await userEvent.click(
    within(screen.getByRole("alert")).getByRole("button", {
      name: "Try again",
    }),
  );
  expect(await screen.findByRole("region", { name: "Lawn" })).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(fetched.seen()).toEqual([READ, READ, READ]);
});

// protects=an address that names no association of the company, or holds no id at all, reads as that and not as a failure of the server;
// fails_when=a 404 or a 422 of the page's reading is shown as an alert, as a view with nothing in it, or with another sentence;
// no_claim=the answer is stubbed; that the server answers 404 for another company's association is the server's tests'.
test.each([404, 422])(
  "an answer of %s for the page's reading is no such association, and no failure",
  async (status) => {
    signedInAs(MANAGER);
    stubFetch({
      [READING_ROUTE]: () => json(status, { detail: "Not Found" }),
    });
    drawPage(PAGE);
    const line = await screen.findByText("No such association.");
    expect(line.className).toBe("status");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(marked(views())).toEqual(["Rounds"]);
  },
);

// protects=M4-7-1 criteria 21 and 22, for the frame: a view is handed the association and the ids its address names, the page's reading as it arrived, with `uploads`, the rule lines, the rounds and the counts, who is signed in, and whether that person may act, which an admin and a manager may and an accountant and a read-only member may not;
// fails_when=a view is handed another association, loses the round, the violation or the notice's number of its address, is handed a reading that is not the answer, is handed nobody though a person is signed in, or `mayAct` is true for an accountant or a read-only member or false for an admin or a manager;
// no_claim=the three views are probes of this file, and the session and the readings are stubbed; what the views do with what they are handed is their own parts' tests'. The server decides who may carry a command out.
test.each([
  ["an admin", ADMIN, true],
  ["a manager", MANAGER, true],
  ["an accountant", ACCOUNTANT, false],
  ["a read-only member", READ_ONLY, false],
] as const)(
  "a view is handed its ids, the reading and who may act, for %s",
  async (_role, user, mayAct) => {
    const answer = reading({ uploads: false });
    for (const [path, heading] of [
      [`${PAGE}/rounds/${ROUND_FEBRUARY.id}`, "Round"],
      [`${PAGE}/violations`, "Violations"],
      [`${PAGE}/violations/${VIOLATION_ID}`, "Violations"],
      [`${PAGE}/violations/${VIOLATION_ID}/notices/2`, "Letter"],
    ] as const) {
      handed.round = null;
      handed.violations = null;
      handed.letter = null;
      appAs(user, () => json(200, answer));
      const drawn = renderAt(path, <App />);
      await screen.findByRole("heading", { level: 2, name: heading });
      const every = {
        associationId: ASSOCIATION_ID,
        reading: answer,
        user,
        mayAct,
        readAgain: expect.any(Function),
        waitingChanged: expect.any(Function),
      };
      if (path.includes("/rounds/")) {
        expect(handed.round).toEqual({ ...every, roundId: ROUND_FEBRUARY.id });
      } else if (heading === "Letter") {
        // The notice's number is the address's own text.
        expect(handed.letter).toEqual({
          ...every,
          violationId: VIOLATION_ID,
          number: "2",
        });
      } else {
        const props = handed.violations as ViolationsProps;
        expect(props).toEqual({ ...every, violationId: props.violationId });
        // The violation open beside the list, or none.
        expect(props.violationId).toBe(
          path.endsWith(VIOLATION_ID) ? VIOLATION_ID : undefined,
        );
      }
      drawn.unmount();
      const { queryClient } = await import("../api/client");
      queryClient.clear();
    }
  },
);

// protects=Vendor record rule 10, as this page keeps it: the page reads who is signed in from the session the app holds and asks nothing for it, so a page drawn without one hands a view nobody, who may not act;
// fails_when=the frame asks who is signed in, fails without a session, or hands a view a person or `mayAct` true where nobody is signed in;
// no_claim=the page is drawn alone, without the app; the reading is stubbed.
test("a page drawn with no session hands a view nobody, who may not act", async () => {
  handed.round = null;
  const fetched = stubFetch({ [READING_ROUTE]: () => json(200, reading()) });
  renderAt(`${PAGE}/rounds/${ROUND_FEBRUARY.id}`, <Inspections />);
  await screen.findByRole("heading", { level: 2, name: "Round" });
  const props = handed.round as RoundProps;
  expect(props.user).toBeNull();
  expect(props.mayAct).toBe(false);
  expect(fetched.seen()).toEqual([READ]);
});

// protects=a view's command is followed by the page's reading asked again, so that the counts, the rounds and the rule lines the page shows are those after the command, and by the count beside the side links asked again where what waits has changed: `readAgain` asks the one reading once and says whether it was answered, and hands the view the new answer; `waitingChanged` has the shell ask its count once more, and nothing else;
// fails_when=`readAgain` asks nothing, asks twice, gives true for a reading that failed or false for one that was answered, the view is not handed the new reading, a failed reading leaves the view standing on the answer of before, `waitingChanged` does not have the count asked again, has it asked twice, or asks the page's reading;
// no_claim=the views are probes; the session, the header's reading, the page's reading and the count are stubbed. That each view calls the two at the right time is the views' own tests'.
test("readAgain asks the reading once and says whether it was answered, and waitingChanged has the count asked again", async () => {
  handed.violations = null;
  let answer = () => json(200, reading());
  const fetched = appAs(MANAGER, () => answer());
  renderAt(`${PAGE}/violations/${VIOLATION_ID}`, <App />);
  await screen.findByRole("heading", { level: 2, name: "Violations" });
  const asked = (route: string) =>
    fetched.seenAll().filter((request) => request === route);
  await vi.waitFor(() => expect(asked(WAITING)).toHaveLength(1));
  expect(asked(READ)).toHaveLength(1);
  const first = handed.violations as ViolationsProps;
  expect(first.reading.violations).toEqual({
    to_notice: 0,
    noticed: 12,
    closed: 2,
  });

  // Asked again and answered: true, and the view holds the new answer.
  answer = () =>
    json(
      200,
      reading({ violations: { to_notice: 1, noticed: 12, closed: 2 } }),
    );
  let worked: boolean | undefined;
  await act(async () => {
    worked = await first.readAgain();
  });
  expect(worked).toBe(true);
  expect(asked(READ)).toHaveLength(2);
  await vi.waitFor(() =>
    expect(
      (handed.violations as ViolationsProps).reading.violations.to_notice,
    ).toBe(1),
  );
  const second = handed.violations as ViolationsProps;
  // What waits was not asked again by that.
  expect(asked(WAITING)).toHaveLength(1);

  // What waits has changed: the shell's count is asked once more.
  act(() => second.waitingChanged());
  await vi.waitFor(() => expect(asked(WAITING)).toHaveLength(2));
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(asked(WAITING)).toHaveLength(2);
  expect(asked(READ)).toHaveLength(2);

  // Asked again and not answered: false, and the frame shows its own
  // failure in the view's place.
  answer = () => json(500, { detail: "Server error" });
  await act(async () => {
    worked = await second.readAgain();
  });
  expect(worked).toBe(false);
  expect(asked(READ)).toHaveLength(3);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not load the inspections. Try again",
  );
  expect(
    within(screen.getByRole("main")).queryByRole("heading", { level: 2 }),
  ).toBeNull();
});
