// The invoice inbox's tab From vendors: its list
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the staff see"),
// with stubbed answers: the choices, the columns, what an empty list says,
// the pages of the list and the address of each row.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { pillClass, standingState, VENDOR_SUBMISSION } from "../../states";
import { json } from "../../test/helpers";
import type { Row } from "./reading";
import {
  address,
  detail,
  detailOf,
  LIST,
  LIST_PATH,
  page,
  renderPage,
  row,
  staff,
  stub,
} from "./support";

// A fixed day stands in the place of today: the reader's day.
vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const PATH = "/invoices/from-vendors";
const EXPIRED = { state: "insurance_expired", soon_days: 30 } as const;
const GOOD = { state: "good", soon_days: 30 } as const;

/** The list's rows, each as the texts of its cells. */
function rows(): string[][] {
  return Array.from(document.querySelectorAll("tbody tr")).map((one) =>
    Array.from(one.querySelectorAll("td"), (cell) => cell.textContent ?? ""),
  );
}

// protects=M3-6, "What the staff see": the tab opens on what waits, asked as `waiting` on the reader's day, in the server's order, with the choices Not finished, Recorded, Returned and All; a choice is kept in the address and in each row's link, and All is asked with no status;
// fails_when=the first reading names no status or no day, a choice is missing, worded otherwise or stands at another place, All is sent as a status, a row's link loses the choice, the rows are sorted by the page, or an unknown status in the address is sent on;
// no_claim=the answers are stubbed: that `waiting` stands oldest first is the server's test.
test("the list opens on what waits and keeps its choice in the address", async () => {
  const second = row(2, "waiting", { sent_on: "2026-12-09" });
  const first = row(1, "waiting", { sent_on: "2026-12-04" });
  const { seen } = stub({ [LIST]: () => json(200, page([second, first])) });
  const view = renderPage(staff("manager"), `${PATH}?status=nonsense`);
  await screen.findByText("GW-1002");
  expect(rows().map(([sent]) => sent)).toEqual(["Dec 9, 2026", "Dec 4, 2026"]);
  expect(seen()).toEqual([
    `GET ${LIST_PATH}?status=waiting&on=2026-12-15&limit=50`,
  ]);
  const choice = screen.getByRole("combobox", {
    name: "Status",
  }) as HTMLSelectElement;
  expect(Array.from(choice.options, (option) => option.text)).toEqual([
    "Not finished",
    "Recorded",
    "Returned",
    "All",
  ]);
  expect(choice.selectedOptions[0]?.text).toBe("Not finished");

  for (const [words, value, query] of [
    ["Recorded", "recorded", "status=recorded&on=2026-12-15&limit=50"],
    ["Returned", "returned", "status=returned&on=2026-12-15&limit=50"],
    ["All", "all", "on=2026-12-15&limit=50"],
  ] as const) {
    await userEvent.selectOptions(choice, words);
    await screen.findByText("GW-1002");
    expect(address()).toBe(`${PATH}?status=${value}`);
    expect(seen().at(-1)).toBe(`GET ${LIST_PATH}?${query}`);
    expect(
      screen.getAllByRole("link", { name: "Greenway Lawn Care" })[0],
    ).toHaveProperty("pathname", `${PATH}/${second.id}`);
    expect(
      screen
        .getAllByRole("link", { name: "Greenway Lawn Care" })[0]
        ?.getAttribute("href"),
    ).toBe(`${PATH}/${second.id}?status=${value}`);
  }
  await userEvent.selectOptions(choice, "Not finished");
  expect(address()).toBe(PATH);
  view.unmount();
});

// protects=M3-6, the list's columns, and look rule 15: Sent, Vendor, Association, Invoice, Amount and Status, with a standing's mark under the vendor's name only where it is not good, "typed by the vendor" under a typed association alone, the invoice's day under its number, and each state's words and colour from the one table; a typed text that holds markup is shown as its characters;
// fails_when=a column is missing or gained, a good or an unread standing is marked, a chosen association is called typed, a day or an amount is printed as stored, a pill is not the table's, or a typed text becomes markup;
// no_claim=the answers are stubbed.
test("a row holds what the columns name, with what stands under a value", async () => {
  const typed: Partial<Row> = {
    association: { id: null, name: "<b>Elm</b> Court" },
    vendor: { id: "v", name: "Summit Roofing", standing: EXPIRED },
    invoice_number: "<i>7</i>",
    amount_cents: 9_950,
  };
  stub({
    [LIST]: () =>
      json(
        200,
        page([
          row(1, "waiting", typed),
          row(2, "recorded", {
            vendor: { id: "w", name: "Greenway Lawn Care", standing: GOOD },
          }),
          row(3, "returned"),
        ]),
      ),
  });
  renderPage(staff("read_only"), `${PATH}?status=all`);
  await screen.findByText("Summit Roofing");
  expect(
    screen.getAllByRole("columnheader").map((head) => head.textContent),
  ).toEqual(["Sent", "Vendor", "Association", "Invoice", "Amount", "Status"]);
  const mark = standingState(EXPIRED);
  expect(rows()).toEqual([
    [
      "Dec 5, 2026",
      `Summit Roofing${mark?.text}`,
      "<b>Elm</b> Courttyped by the vendor",
      "<i>7</i>Dec 1, 2026",
      "99.50",
      "To record",
    ],
    [
      "Dec 5, 2026",
      "Greenway Lawn Care",
      "Abbott Townhomes",
      "GW-1002Dec 1, 2026",
      "1,250.00",
      "Recorded",
    ],
    [
      "Dec 5, 2026",
      "Greenway Lawn Care",
      "Abbott Townhomes",
      "GW-1003Dec 1, 2026",
      "1,250.00",
      "Returned",
    ],
  ]);
  expect(document.querySelector("tbody b, tbody i")).toBeNull();
  expect(
    Array.from(document.querySelectorAll("td:last-child .pill"), (pill) => [
      pill.className,
      pill.textContent,
    ]),
  ).toEqual(
    (["waiting", "recorded", "returned"] as const).map((status) => [
      pillClass(VENDOR_SUBMISSION[status]),
      VENDOR_SUBMISSION[status].text,
    ]),
  );
});

// protects=M3-6: an empty list says "No invoice from a vendor waits." under Not finished and "No invoices from vendors." under every other choice, and a list that could not be read says so and can be asked again;
// fails_when=one sentence stands for both, a failed read reads as an empty list, or Try again asks nothing;
// no_claim=the answers are stubbed.
test("an empty list says what is empty, and a failed one can be asked again", async () => {
  let fails = false;
  stub({ [LIST]: () => (fails ? json(500, {}) : json(200, page([]))) });
  for (const [query, words] of [
    ["", "No invoice from a vendor waits."],
    ["?status=recorded", "No invoices from vendors."],
    ["?status=returned", "No invoices from vendors."],
    ["?status=all", "No invoices from vendors."],
  ]) {
    const view = renderPage(staff("manager"), `${PATH}${query}`);
    expect(await screen.findByText(words ?? "")).toBeTruthy();
    expect(document.querySelector("table")).toBeNull();
    view.unmount();
    queryClient.clear();
  }
  fails = true;
  renderPage(staff("manager"));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the invoices. Try again");
  fails = false;
  await userEvent.click(within(alert).getByRole("button"));
  expect(
    await screen.findByText("No invoice from a vendor waits."),
  ).toBeTruthy();
});

// protects=M3-6: a longer list is read on by Load more, by the cursor the server gave, and a row's link opens the invoice beside the list with its row marked and the list's choice kept; Close leads back;
// fails_when=Load more drops the first rows, asks without the cursor or stays after the last page, the open row is not marked, or Close loses the choice;
// no_claim=the answers are stubbed.
test("the list is read on, and a row opens beside it", async () => {
  const one = row(1, "returned");
  const two = row(2, "returned");
  const { seen } = stub({
    [LIST]: (request) =>
      json(
        200,
        new URL(request.url).searchParams.has("cursor")
          ? page([two])
          : page([one], "after-one"),
      ),
    [detailOf(two)]: () => json(200, detail(two)),
  });
  renderPage(staff("manager"), `${PATH}?status=returned`);
  await userEvent.click(
    await screen.findByRole("button", { name: "Load more" }),
  );
  await screen.findByText("GW-1002");
  expect(rows()).toHaveLength(2);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen().at(-1)).toBe(
    `GET ${LIST_PATH}?status=returned&on=2026-12-15&limit=50&cursor=after-one`,
  );
  const links = screen.getAllByRole("link", { name: "Greenway Lawn Care" });
  await userEvent.click(links[1] as HTMLElement);
  await screen.findByRole("heading", {
    level: 2,
    name: "Invoice GW-1002 from Greenway Lawn Care",
  });
  expect(address()).toBe(`${PATH}/${two.id}?status=returned`);
  expect(document.querySelectorAll("tr.chosen")).toHaveLength(1);
  expect(document.querySelector("tr.chosen")?.textContent).toContain("GW-1002");
  await userEvent.click(screen.getByRole("link", { name: "Close" }));
  expect(address()).toBe(`${PATH}?status=returned`);
  expect(document.querySelector(".inbox-detail")).toBeNull();
});

// protects=criterion 12 of docs/specs/v3-insurance-required.md: on the list of what vendors sent, a vendor in either of the two new standings carries its mark, in words;
// fails_when=either is drawn as nothing, or with other words or another colour;
// no_claim=the answers are stubbed; that the reading gives the two is the server's test's.
test("a vendor with no insurance, or too little, carries its mark on the list", async () => {
  const of = (number: number, state: "insurance_missing" | "insurance_below") =>
    row(number, "waiting", {
      vendor: {
        id: `v${number}`,
        name: `Vendor ${number}`,
        standing: { state, soon_days: 30 },
      },
    });
  stub({
    [LIST]: () =>
      json(200, page([of(1, "insurance_missing"), of(2, "insurance_below")])),
  });
  renderPage(staff("read_only"), PATH);
  for (const words of [
    "No liability insurance on file",
    "Insurance below what is required",
  ]) {
    expect((await screen.findByText(words)).className).toBe("pill amber");
  }
});
