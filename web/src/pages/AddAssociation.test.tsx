// The form that adds an association, on the list of the associations
// (docs/specs/m5-1-association-onboarding.md, "The two forms"). Every name
// here is made up.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { queryClient, type StaffUser } from "../api/client";
import { SESSION_KEY } from "../session";
import {
  ADMIN,
  associationRow,
  json,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { Associations } from "./Associations";
import {
  executed,
  noAnswer,
  ROLES,
  refusal,
  staff,
} from "./owner-emails/support";

const PATH = "/api/commands/create_association";
const NEW_ID = "01960000-0000-7000-8000-0000000000a9";
const FIRST_ID = "01960000-0000-7000-8000-0000000000a1";
const BUTTON = "Add an association";

function show(
  user: StaffUser,
  answer: () => Response | Promise<Response>,
  entry = true,
) {
  const rows = [
    associationRow({
      id: FIRST_ID,
      name: "Abbott",
    }),
  ];
  const server = stubFetch({
    "GET /api/work/associations": () => json(200, { items: rows }),
    [`POST ${PATH}`]: answer,
    [`GET /api/associations/${FIRST_ID}/document-entry`]: () =>
      json(200, { open: entry }),
    [`GET /api/associations/${NEW_ID}/document-entry`]: () =>
      json(200, { open: entry }),
  });
  queryClient.setQueryData(SESSION_KEY, user);
  return { ...server, rows, page: renderAt("/associations", <Associations />) };
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}
function value(label: string): string {
  return (screen.getByLabelText(label) as HTMLInputElement).value;
}

beforeEach(() => queryClient.clear());
afterEach(() => vi.unstubAllGlobals());

// protects=criterion 7: an association is added by an admin alone;
// fails_when=another role is offered the form;
// no_claim=the server refuses by itself.
test("the form is offered to an admin alone", async () => {
  for (const role of ROLES) {
    queryClient.clear();
    const { page } = show(staff(role), () => json(500, {}));
    await screen.findByText("Abbott");
    expect(screen.queryByRole("button", { name: BUTTON }) !== null, role).toBe(
      role === "admin",
    );
    page.unmount();
  }
});

// protects=criterion 7: all four are asked for, none is filled in, a taken name keeps what was typed, and a press is one association;
// fails_when=a month is filled in or left out of the call, a refusal empties the form, or the same press sent again takes another key;
// no_claim=requests are stubbed.
test("all four are asked for, and a refusal keeps what was typed", async () => {
  const replies = [
    () => refusal(409, "duplicate"),
    () => noAnswer(),
    () => executed({ association_id: NEW_ID }),
  ];
  const { calls, rows } = show(ADMIN, () =>
    (replies.shift() ?? (() => json(500, {})))(),
  );
  await userEvent.click(await screen.findByRole("button", { name: BUTTON }));
  expect(document.activeElement).toBe(screen.getByLabelText("Name"));
  expect(
    screen.getByText(
      "The kind, the state and the first month cannot be changed later.",
    ),
  ).toBeTruthy();
  for (const label of [
    "Name",
    "Kind",
    "State",
    "First month of the fiscal year",
  ]) {
    expect(value(label), label).toBe("");
    expect(screen.getByLabelText(label).hasAttribute("required"), label).toBe(
      true,
    );
  }
  fill("Name", "Quill Court");
  fill("Kind", "condo");
  fill("State", "TX");
  const press = () =>
    fireEvent.click(screen.getByRole("button", { name: BUTTON }));
  // With no month nothing is sent.
  fireEvent.submit(document.querySelector(".add-association") as HTMLElement);
  const sent = () => calls.filter((one) => one.method === "POST");
  expect(sent()).toHaveLength(0);
  fill("First month of the fiscal year", "7");
  press();
  press();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "An association with this name is recorded already. Give this one another name.",
  );
  expect(sent()).toHaveLength(1);
  expect(value("Name")).toBe("Quill Court");
  expect(value("First month of the fiscal year")).toBe("7");

  fill("Name", "Quill Court North");
  press();
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toContain(
      "The result is not known.",
    ),
  );
  rows.push(associationRow({ id: NEW_ID, name: "Quill Court North" }));
  press();
  const link = await screen.findByRole("link", { name: "Add its documents" });
  expect(link.getAttribute("href")).toBe(`/associations/${NEW_ID}/documents`);
  expect(screen.getByRole("status").textContent).toContain(
    "Quill Court North was added.",
  );
  const bodies = await Promise.all(sent().map((one) => one.clone().json()));
  expect(bodies.map((one) => one.payload)).toEqual([
    {
      name: "Quill Court",
      kind: "condo",
      state: "TX",
      fiscal_year_start_month: 7,
    },
    {
      name: "Quill Court North",
      kind: "condo",
      state: "TX",
      fiscal_year_start_month: 7,
    },
    {
      name: "Quill Court North",
      kind: "condo",
      state: "TX",
      fiscal_year_start_month: 7,
    },
  ]);
  expect(bodies[2].idempotency_key).toBe(bodies[1].idempotency_key);
  await screen.findByRole("link", { name: "Quill Court North" });
});

async function addOne(name: string) {
  await userEvent.click(await screen.findByRole("button", { name: BUTTON }));
  fill("Name", name);
  fill("Kind", "condo");
  fill("State", "TX");
  fill("First month of the fiscal year", "7");
  await userEvent.click(screen.getByRole("button", { name: BUTTON }));
}

// protects=a press with no answer cannot become a second association: nothing can be changed until the same call was sent again, and the form is closed only once the list was read;
// fails_when=a field can be typed in while the result is not known, or the form closes on a list that could not be read;
// no_claim=requests are stubbed.
test("after a press with no answer nothing can be changed", async () => {
  const { calls, rows } = show(ADMIN, () => noAnswer());
  await addOne("Quill Court");
  await screen.findByText(/^The result is not known\./);
  const fields = Array.from(
    document.querySelectorAll<HTMLInputElement>(
      ".add-association input, .add-association select",
    ),
  );
  expect(fields).toHaveLength(4);
  expect(fields.every((one) => one.disabled)).toBe(true);
  expect(
    screen.getByRole<HTMLButtonElement>("button", { name: BUTTON }).disabled,
  ).toBe(false);

  // Cancel reads the list first, which shows what was added.
  const reads = () => calls.filter((one) => one.method === "GET").length;
  const before = reads();
  rows.push(associationRow({ id: NEW_ID, name: "Quill Court" }));
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await screen.findByRole("link", { name: "Quill Court" });
  expect(reads()).toBeGreaterThan(before);
  await waitFor(() =>
    expect(document.querySelector(".add-association")).toBeNull(),
  );
  expect(screen.getByRole("status").textContent).toBe(
    "Quill Court is on the list.",
  );
  // The next form begins with nothing said.
  await userEvent.click(screen.getByRole("button", { name: BUTTON }));
  expect(screen.queryByRole("status")).toBeNull();
});

// protects=the form stays while the list cannot be read after a press with no answer;
// fails_when=it closes, and a second form can be begun beside an association that was added;
// no_claim=requests are stubbed.
test("a list that cannot be read keeps the form", async () => {
  let up = true;
  stubFetch({
    "GET /api/work/associations": () =>
      up ? json(200, { items: [] }) : json(500, {}),
    [`POST ${PATH}`]: () => noAnswer(),
  });
  queryClient.setQueryData(SESSION_KEY, ADMIN);
  renderAt("/associations", <Associations />);
  await addOne("Quill Court");
  await screen.findByText(/^The result is not known\./);
  up = false;
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await screen.findByText(/the list could not be read\. Press Add/);
  expect(value("Name")).toBe("Quill Court");
});

// protects=on a hosted copy the form says that what is added stays, and no link leads to a form that is off there; elsewhere it says nothing of the kind;
// fails_when=the note is missing or stands on every copy, or the link leads to documents that cannot be added;
// no_claim=which copy is hosted is the server's setting.
test("a hosted copy says that what is added stays, and leads to no form that is off", async () => {
  const note =
    "This is a shared demo. What you add stays for the next visitor.";
  for (const entry of [false, true]) {
    cleanup();
    queryClient.clear();
    show(ADMIN, () => executed({ association_id: NEW_ID }), entry);
    await userEvent.click(await screen.findByRole("button", { name: BUTTON }));
    if (entry) {
      await waitFor(() =>
        expect(queryClient.getQueryData(["document-entry", FIRST_ID])).toEqual({
          open: true,
        }),
      );
      expect(screen.queryByText(note)).toBeNull();
    } else {
      expect(await screen.findByText(note)).toBeTruthy();
    }
    fill("Name", "Quill Court");
    fill("Kind", "condo");
    fill("State", "TX");
    fill("First month of the fiscal year", "7");
    await userEvent.click(screen.getByRole("button", { name: BUTTON }));
    await screen.findByRole("status");
    await waitFor(() =>
      expect(queryClient.getQueryData(["document-entry", NEW_ID])).toEqual({
        open: entry,
      }),
    );
    expect(
      screen.queryByRole("link", { name: "Add its documents" }) !== null,
    ).toBe(entry);
  }
});

// protects=an answer of a gateway leaves open whether the association was added, so the form stays locked and the same call goes out again; and Cancel says when the name is not on the list;
// fails_when=a 502 or a 504 with no code lets the name be changed, which would add a second one for good, the second press has another key, the server's own coded failure locks the form, or Cancel closes with no word;
// no_claim=that the server's coded failure stores nothing is the server's own test.
test("a gateway's error is a result that is not known, and Cancel says what the list has", async () => {
  for (const [answer, locked] of [
    [() => new Response("<html>Bad gateway</html>", { status: 502 }), true],
    [() => json(504, {}), true],
    [() => refusal(500, "internal"), false],
  ] as const) {
    cleanup();
    queryClient.clear();
    const { calls } = show(ADMIN, answer);
    await addOne("Quill Court");
    await screen.findByRole("alert");
    expect(screen.getByLabelText<HTMLInputElement>("Name").disabled).toBe(
      locked,
    );
    const posts = () => calls.filter((one) => one.method === "POST");
    await userEvent.click(screen.getByRole("button", { name: BUTTON }));
    await waitFor(() => expect(posts()).toHaveLength(2));
    const [first, second] = await Promise.all(
      posts().map((one) => one.clone().json()),
    );
    expect(second.idempotency_key).toBe(first.idempotency_key);
    await screen.findByRole("alert");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() =>
      expect(document.querySelector(".add-association")).toBeNull(),
    );
    expect(screen.queryByRole("status")?.textContent).toBe(
      locked
        ? "Quill Court is not on the list. Reload the page and look once more before you add it again."
        : undefined,
    );
  }
});
