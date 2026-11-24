import { expect, test, vi } from "vitest";
import {
  ADMIN,
  json,
  noContent,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import { api, getStartupMe, queryClient } from "./client";

/** Makes document.cookie read as the browser would after Django set `value`. */
function setCsrfCookie(value: string) {
  vi.spyOn(document, "cookie", "get").mockReturnValue(
    `sessionid=opaque; csrftoken=${value}`,
  );
}

// A POST carries the csrftoken cookie as X-CSRFToken, read afresh each time.
test("sends X-CSRFToken on a POST and re-reads the cookie after it changes", async () => {
  const { calls } = stubFetch({
    "POST /api/auth/login": () => json(200, ADMIN),
    "POST /api/auth/logout": () => noContent(),
  });

  setCsrfCookie("token-before-login");
  await api.POST("/api/auth/login", {
    body: { email: ADMIN.email, password: "x" },
  });
  // Django rotates the token at sign-in.
  setCsrfCookie("token-after-login");
  await api.POST("/api/auth/logout");

  expect(calls.map((request) => request.headers.get("X-CSRFToken"))).toEqual([
    "token-before-login",
    "token-after-login",
  ]);
});

// GET requests are safe methods and carry no token.
test("does not send X-CSRFToken on a GET", async () => {
  const { calls } = stubFetch({ "GET /api/me": () => json(200, ADMIN) });
  setCsrfCookie("some-token");

  await api.GET("/api/me");

  expect(calls).toHaveLength(1);
  expect(calls[0]?.headers.has("X-CSRFToken")).toBe(false);
});

// A lost session sends the browser to /signin and forgets loaded data.
test("a 401 from GET /associations clears the cache and redirects to /signin", async () => {
  const assign = stubLocation("/associations");
  stubFetch({
    "GET /api/associations": () => json(401, { detail: "Unauthorized" }),
  });
  queryClient.setQueryData(["associations"], { pages: [] });

  const { response } = await api.GET("/api/associations");

  expect(response.status).toBe(401);
  expect(assign).toHaveBeenCalledTimes(1);
  expect(assign).toHaveBeenCalledWith("/signin");
  expect(queryClient.getQueryData(["associations"])).toBeUndefined();
});

// On /signin already, a 401 must not redirect again, or it could loop.
test("a 401 does not redirect when the browser is already on /signin", async () => {
  const assign = stubLocation("/signin");
  stubFetch({
    "GET /api/associations": () => json(401, { detail: "Unauthorized" }),
  });

  await api.GET("/api/associations");

  expect(assign).not.toHaveBeenCalled();
});

// A wrong password is a 401 the sign-in page handles itself.
test("a 401 from the login call neither redirects nor clears the cache", async () => {
  const assign = stubLocation("/associations");
  stubFetch({
    "POST /api/auth/login": () => json(401, { error: "invalid_credentials" }),
  });
  queryClient.setQueryData(["kept"], "still here");

  const { error, response } = await api.POST("/api/auth/login", {
    body: { email: ADMIN.email, password: "wrong" },
  });

  expect(response.status).toBe(401);
  expect(error).toEqual({ error: "invalid_credentials" });
  expect(assign).not.toHaveBeenCalled();
  expect(queryClient.getQueryData(["kept"])).toBe("still here");
});

// A visitor who is not signed in gets a 401 at startup; that is not an error.
test("a 401 from the startup /me call neither redirects nor clears the cache", async () => {
  const assign = stubLocation("/associations");
  stubFetch({ "GET /api/me": () => json(401, { detail: "Unauthorized" }) });
  queryClient.setQueryData(["kept"], "still here");

  const { response } = await getStartupMe();

  expect(response.status).toBe(401);
  expect(assign).not.toHaveBeenCalled();
  expect(queryClient.getQueryData(["kept"])).toBe("still here");
});
