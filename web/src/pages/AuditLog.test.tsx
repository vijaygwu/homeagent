import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { components } from "../api/schema";
import { json, renderAt, stubFetch } from "../test/helpers";
import { AuditLog } from "./AuditLog";

type AuditEntry = components["schemas"]["AuditEntryOut"];

const VENDOR_CREATED: AuditEntry = {
  id: "01960000-0000-7000-8000-0000000000e2",
  occurred_at: "2026-12-01T17:03:11.482913Z",
  association_id: null,
  association_name: null,
  actor_type: "staff",
  actor_id: "01960000-0000-7000-8000-000000000001",
  actor_label: "admin@alder.example.com",
  command_name: "create_vendor",
  payload: { name: "Green Lawn Co", trade: "landscaping" },
  outcome: "executed",
  proposal_id: null,
  error_code: null,
  error_detail: null,
};
const UNIT_PROPOSED: AuditEntry = {
  id: "01960000-0000-7000-8000-0000000000e1",
  occurred_at: "2026-12-01T09:00:00.000000Z",
  association_id: "01960000-0000-7000-8000-0000000000a1",
  association_name: "Abbott Townhomes",
  actor_type: "agent",
  actor_id: "01960000-0000-7000-8000-0000000000b1",
  actor_label: "Intake Agent",
  command_name: "create_unit",
  payload: { label: "101" },
  outcome: "proposed",
  proposal_id: "01960000-0000-7000-8000-0000000000c1",
  error_code: null,
  error_detail: null,
};

const VENDOR_ROW = [
  "2026-12-01 17:03:11 UTC",
  "admin@alder.example.com",
  "create_vendor",
  "executed",
  "Company",
];
const UNIT_ROW = [
  "2026-12-01 09:00:00 UTC",
  "Intake Agent",
  "create_unit",
  "proposed",
  "Abbott Townhomes",
];

function rowTexts(): string[][] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

// A command name is also an option of the Command filter, so a loaded row
// is found by its table cell, not by its text alone.
function findCell(text: string) {
  return screen.findByRole("cell", { name: text });
}

function optionTexts(label: string): string[] {
  return within(screen.getByLabelText(label))
    .getAllByRole("option")
    .map((option) => option.textContent ?? "");
}

// While the first page is on its way, the page says so.
test("shows a loading state until the first page arrives", async () => {
  let answer: ((response: Response) => void) | undefined;
  stubFetch({
    "GET /api/audit": () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderAt("/audit", <AuditLog />);

  expect(screen.getByText("Loading activity…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();

  await vi.waitFor(() => expect(answer).toBeDefined());
  expect(screen.getByText("Loading activity…")).toBeTruthy();
  answer?.(json(200, { items: [VENDOR_CREATED], next_cursor: null }));
  expect(await findCell("create_vendor")).toBeTruthy();
  expect(screen.queryByText("Loading activity…")).toBeNull();
});

// A company with no entries gets a message, not an empty table.
test("shows the empty state when there is no activity", async () => {
  stubFetch({
    "GET /api/audit": () => json(200, { items: [], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await screen.findByText("No activity yet")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

// A server error is shown as an error, never as an empty log.
test("shows the error state when the request fails", async () => {
  stubFetch({
    "GET /api/audit": () => json(500, { detail: "Server error" }),
  });
  renderAt("/audit", <AuditLog />);

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the audit log.");
  expect(screen.queryByText("No activity yet")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
});

// Rows show time, actor, command, outcome and association; an entry with no
// association reads "Company". The filters offer every outcome and command.
test("renders the loaded rows and the two filters", async () => {
  const { seen } = stubFetch({
    "GET /api/audit": () =>
      json(200, { items: [VENDOR_CREATED, UNIT_PROPOSED], next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await findCell("create_vendor")).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Time", "Actor", "Command", "Outcome", "Association"]);
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  // 50 rows per page, newest first as the server sends them, no filter yet.
  expect(seen()).toEqual(["GET /api/audit?limit=50"]);

  expect(optionTexts("Outcome")).toEqual([
    "All",
    "executed",
    "proposed",
    "held_over_cap",
    "blocked_off",
    "denied_permission",
    "rejected_invalid",
    "failed",
  ]);
  const commands = optionTexts("Command");
  expect(commands).toHaveLength(17);
  expect(commands[0]).toBe("All");
  expect(commands).toContain("approve_proposal");
  expect(commands.slice(-2)).toEqual(["bootstrap_company", "create_staff"]);
});

// Choosing a filter asks the server again with that query parameter, and
// choosing "All" drops it.
test("changing a filter refetches with that query parameter", async () => {
  const { seen } = stubFetch({
    "GET /api/audit": (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("command_name") === "create_unit") {
        return json(200, { items: [UNIT_PROPOSED], next_cursor: null });
      }
      if (query.get("outcome") === "failed") {
        return json(200, { items: [], next_cursor: null });
      }
      return json(200, {
        items: [VENDOR_CREATED, UNIT_PROPOSED],
        next_cursor: null,
      });
    },
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  expect(await findCell("create_vendor")).toBeTruthy();

  await user.selectOptions(screen.getByLabelText("Outcome"), "failed");
  expect(await screen.findByText("No activity yet")).toBeTruthy();
  // The filters stay on screen when nothing matches, so they can be changed.
  await user.selectOptions(screen.getByLabelText("Outcome"), "");
  expect(await findCell("create_vendor")).toBeTruthy();

  await user.selectOptions(screen.getByLabelText("Command"), "create_unit");
  await vi.waitFor(() => expect(rowTexts()).toEqual([UNIT_ROW]));

  await user.selectOptions(screen.getByLabelText("Outcome"), "proposed");
  await vi.waitFor(() => expect(seen()).toHaveLength(5));
  expect(seen()).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&outcome=failed",
    // "All" again: no outcome parameter, and the log is fetched afresh.
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&command_name=create_unit",
    "GET /api/audit?limit=50&outcome=proposed&command_name=create_unit",
  ]);
});

// Load more appends the next page, keeping the filter, until none is left.
test("Load more appends the next page", async () => {
  const { seen } = stubFetch({
    "GET /api/audit": (request) =>
      new URL(request.url).searchParams.get("cursor") === "cursor-after-vendor"
        ? json(200, { items: [UNIT_PROPOSED], next_cursor: null })
        : json(200, {
            items: [VENDOR_CREATED],
            next_cursor: "cursor-after-vendor",
          }),
  });
  renderAt("/audit", <AuditLog />);

  expect(await findCell("create_vendor")).toBeTruthy();
  expect(rowTexts()).toEqual([VENDOR_ROW]);

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));

  expect(await findCell("create_unit")).toBeTruthy();
  expect(rowTexts()).toEqual([VENDOR_ROW, UNIT_ROW]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    "GET /api/audit?limit=50",
    "GET /api/audit?limit=50&cursor=cursor-after-vendor",
  ]);
});
