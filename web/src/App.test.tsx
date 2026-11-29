import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "./App";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "./test/helpers";

const NO_ASSOCIATIONS = () => json(200, { items: [] });

// A visitor with no session lands on sign-in by router navigation alone.
test("a 401 from the startup /me call renders sign-in with no call to window.location.assign", async () => {
  const assign = stubLocation("/associations");
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(401, { detail: "Unauthorized" }),
  });
  renderAt("/associations", <App />);

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(screen.getByLabelText("Email")).toBeTruthy();
  expect(assign).not.toHaveBeenCalled();
  // The CSRF cookie is fetched first, then /me, each once.
  expect(seen()).toEqual(["GET /api/auth/csrf", "GET /api/me"]);
});

// A visitor with a session keeps the route they asked for.
test("a 200 from the startup /me call keeps the requested route and shows the user", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": NO_ASSOCIATIONS,
  });
  renderAt("/associations", <App />);

  expect(await screen.findByText("No associations yet")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Sign in" })).toBeNull();
});

// The root path leads to the associations page.
test("/ redirects to /associations", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": NO_ASSOCIATIONS,
  });
  renderAt("/", <App />);

  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
});

// Signing in from the sign-in page moves on to the associations page.
test("a successful sign-in navigates to /associations", async () => {
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(401, { detail: "Unauthorized" }),
    "POST /api/auth/login": () => json(200, ADMIN),
    "GET /api/work/associations": NO_ASSOCIATIONS,
  });
  renderAt("/signin", <App />);
  const user = userEvent.setup();

  await user.type(await screen.findByLabelText("Email"), ADMIN.email);
  await user.type(screen.getByLabelText("Password"), "the-right-password");
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  expect(seen()).toContain("POST /api/auth/login");
});

// Sign out ends the session on the server, then shows the sign-in page.
test("Sign out calls the logout endpoint and goes to /signin", async () => {
  const assign = stubLocation("/associations");
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": NO_ASSOCIATIONS,
    "POST /api/auth/logout": () => noContent(),
  });
  renderAt("/associations", <App />);

  await userEvent.click(
    await screen.findByRole("button", { name: "Sign out" }),
  );

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(
    seen().filter((call) => call === "POST /api/auth/logout"),
  ).toHaveLength(1);
  expect(screen.queryByText(ADMIN.email)).toBeNull();
  expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  expect(assign).not.toHaveBeenCalled();
});

// The associations page links to the audit log, and /audit is a signed-in page.
test("from the associations the side navigation leads to the audit log at /audit", async () => {
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": NO_ASSOCIATIONS,
    "GET /api/audit": () => json(200, { items: [], next_cursor: null }),
    // The commands the log holds, for its filter: none, as the log is empty.
    "GET /api/audit/commands": () => json(200, { items: [] }),
  });
  renderAt("/associations", <App />);

  await screen.findByText("No associations yet");
  // The page itself has no such link: the side navigation has it.
  expect(
    within(screen.getByRole("main")).queryByRole("link", { name: "Audit log" }),
  ).toBeNull();
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Audit log",
    }),
  );

  expect(
    await screen.findByRole("heading", { name: "Audit log" }),
  ).toBeTruthy();
  expect(await screen.findByText("No activity yet")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  expect(seen()).toContain("GET /api/audit?limit=50");

  // The audit log has no line of links under its title and no link to
  // the associations of its own: the side navigation has it, and leads
  // back.
  const log = screen.getByRole("main");
  expect(log.querySelector("p.page-links")).toBeNull();
  expect(within(log).queryByRole("link", { name: "Associations" })).toBeNull();
  expect(within(log).queryAllByRole("link")).toEqual([]);
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
});

// Without a session, /audit leads to sign-in like every signed-in page.
test("/audit without a session renders sign-in", async () => {
  const assign = stubLocation("/audit");
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(401, { detail: "Unauthorized" }),
  });
  renderAt("/audit", <App />);

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(assign).not.toHaveBeenCalled();
  expect(seen()).toEqual(["GET /api/auth/csrf", "GET /api/me"]);
});
