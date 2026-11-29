// Shared by the test files: a stubbed fetch and a render wrapper.
import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { onTestFinished, vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";

type AssociationRow = components["schemas"]["AssociationListItemOut"];

export const ADMIN: StaffUser = {
  id: "01960000-0000-7000-8000-000000000001",
  email: "admin@alder.example.com",
  role: "admin",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

/**
 * A row of the list of the associations, as `GET /api/work/associations`
 * answers one: an HOA in Texas with no unit, no books and nothing waiting,
 * but for what a test gives it.
 */
export function associationRow(
  given: Partial<AssociationRow> & Pick<AssociationRow, "id" | "name">,
): AssociationRow {
  return {
    kind: "hoa",
    state: "TX",
    unit_count: 0,
    waiting: 0,
    closed_through: null,
    open_from: null,
    operating_cash_cents: null,
    reserve_cash_cents: null,
    ...given,
  };
}

export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function noContent(): Response {
  return new Response(null, { status: 204 });
}

type Answer = Response | Promise<Response>;

/**
 * Replaces the global fetch with a vi.fn that answers by "METHOD /path".
 * A request with no route fails the test, so nothing is answered by accident.
 */
export function stubFetch(
  routes: Record<string, (request: Request) => Answer>,
) {
  const calls: Request[] = [];
  const fetchMock = vi.fn(async (request: Request) => {
    calls.push(request.clone());
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const route = routes[key];
    if (!route) {
      throw new Error(`unexpected request: ${key}`);
    }
    return route(request);
  });
  vi.stubGlobal("fetch", fetchMock);
  return {
    fetchMock,
    calls,
    /** Requests made so far, as "METHOD /path?query". */
    seen: () =>
      calls.map((request) => {
        const url = new URL(request.url);
        return `${request.method} ${url.pathname}${url.search}`;
      }),
  };
}

/**
 * Replaces window.location, whose real methods jsdom does not let a test
 * observe. Returns the spy that stands in for window.location.assign.
 */
export function stubLocation(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal("location", { pathname, assign });
  return assign;
}

/**
 * Sets the machine's time zone for the length of the test that calls it,
 * and puts back the one the run has, which `web/vite.config.ts` names. A
 * time is written in the zone that holds when it is written, so a page
 * drawn after this call reads as a reader in `zone` reads it.
 *
 * The tests run in Node, whose types the screens do not have, so what is
 * used of `process` is described here.
 */
export function zoneForThisTest(zone: string): void {
  const { env } = (
    globalThis as unknown as {
      process: { env: Record<string, string | undefined> };
    }
  ).process;
  if (zoneBefore === null) {
    // The first call of a test keeps the run's zone and puts it back when
    // the test ends; a second call of the same test only changes the zone.
    const before = { zone: env.TZ };
    zoneBefore = before;
    onTestFinished(() => {
      if (before.zone === undefined) {
        delete env.TZ;
      } else {
        env.TZ = before.zone;
      }
      zoneBefore = null;
    });
  }
  env.TZ = zone;
}

// The zone a test began in, while that test has another; null otherwise.
let zoneBefore: { zone: string | undefined } | null = null;

export function renderAt(path: string, ui: ReactNode) {
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}
