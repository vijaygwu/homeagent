// An open request of the Architectural requests page
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"): what it
// shows in each state, who is offered what, the day to decide by and what
// the documents say. The form of a decision has a test file of its own.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import { ARCHITECTURAL_REQUEST, DUE, pillClass } from "../../states";
import { json } from "../../test/helpers";
import type { Detail } from "./reading";
import {
  ABBOTT,
  address,
  button,
  DAY_PATH,
  DOCUMENT_ID,
  detail,
  detailOf,
  executed,
  field,
  fill,
  hit,
  holdWaiting,
  LIST,
  noAnswer,
  open,
  pane,
  paneButtons,
  ROLES,
  record,
  refusal,
  renderPage,
  row,
  SEARCH_PATH,
  saidWaitingChanged,
  sentTo,
  server,
  staff,
  stub,
  TEXT,
  waitingIsStale,
} from "./support";

vi.mock("../../times", async (original) => ({
  ...(await original<typeof import("../../times")>()),
  readersDay: () => "2026-12-15",
}));

const WAITING = row(1);
const PAST = row(1, "waiting", { decide_by: "2026-12-14" });
const EARLIER = "01960000-0000-7000-8000-0000000000d8";
const LATER = "01960000-0000-7000-8000-0000000000d9";

function dayPart(): HTMLElement {
  return pane().querySelector(".architectural-day") as HTMLElement;
}

async function show(shown: Detail, role: (typeof ROLES)[number] = "manager") {
  const stubbed = server(shown, noAnswer);
  const view = await open(staff(role), shown);
  return { ...stubbed, ...view };
}

// protects=M2-3 criterion 20 and "What the staff see", item 1: a request shows its owner, association, home, time, kind, state and whole text, and every text of a person is shown character for character;
// fails_when=a fact is missing, a state's pill is not the table's, a text loses its line breaks or a tag in it becomes markup;
// no_claim=the answers are stubbed; that line breaks are drawn is the style sheet's.
test.each(["waiting", "denied", "more_information", "closed"] as const)(
  "the facts of a request that is %s",
  async (status) => {
    await show(detail(row(1, status)));
    expect(screen.getByRole("heading", { level: 2 }).textContent).toBe(
      "Request from Imogen Vale",
    );
    const facts = Array.from(pane().querySelectorAll(".architectural-fact"));
    expect(
      facts.filter((_, at) => at !== 2).map((fact) => fact.textContent),
    ).toEqual([
      "Abbott Townhomes",
      "0101 · 0101 Alder Way",
      "Fence or gate",
      ARCHITECTURAL_REQUEST[status].text,
    ]);
    expect(facts[2]?.querySelector("time")?.dateTime).toBe(
      "2026-12-05T17:03:11.000000Z",
    );
    expect(facts[4]?.querySelector(".pill")?.className).toBe(
      pillClass(ARCHITECTURAL_REQUEST[status]),
    );
    expect(pane().querySelector(".architectural-text")?.textContent).toBe(TEXT);
    expect(pane().querySelector("b, i, u")).toBeNull();
    expect(pane().textContent).not.toContain("no longer owns");
    // A day to decide by is of one that waits.
    expect(dayPart() !== null).toBe(status === "waiting");
  },
);

// protects=M2-3, items 2 to 4: the request it follows, with what became of that one, the one that follows it, the other requests of the home in the server's order, and that a former owner will not see a decision, each with its link and the list's choices kept;
// fails_when=a sentence is reworded, a link leads elsewhere or drops a choice, an other request is missing its day, kind or state, or the sentence of a former owner is missing;
// no_claim=which requests are linked is the server's.
test("the linked requests, the others of the home and a former owner", async () => {
  const linked = (status: "denied" | "more_information") =>
    detail(WAITING, {
      follows: { id: EARLIER, sent_on: "2026-11-02", status },
      followed_by: { id: LATER, sent_on: "2026-12-12", status: "waiting" },
      others: [
        { id: LATER, sent_on: "2026-12-12", kind: "fence", status: "waiting" },
        { id: EARLIER, sent_on: "2026-11-02", kind: "roof", status },
      ],
      owner_still_owns: false,
    });
  const lines = () =>
    Array.from(pane().querySelectorAll(".architectural-link")).map(
      (line) => line.textContent,
    );
  const first = await show(linked("denied"));
  expect(lines()).toEqual([
    "This follows a request of Nov 2, 2026, which was denied.",
    "The owner sent this again on Dec 12, 2026.",
  ]);
  const others = pane().querySelectorAll(".architectural-other");
  expect(
    Array.from(others).map((other) => [
      Array.from(other.children).map((part) => part.textContent),
      other.querySelector("a")?.getAttribute("href"),
    ]),
  ).toEqual([
    [
      ["Dec 12, 2026", "Fence or gate", "Decision needed"],
      `/architectural-requests/${LATER}`,
    ],
    [["Nov 2, 2026", "Roof", "Denied"], `/architectural-requests/${EARLIER}`],
  ]);
  expect(pane().querySelector(".architectural-former")?.textContent).toBe(
    "This owner no longer owns this home and will not see a decision here.",
  );
  first.unmount();
  queryClient.clear();

  server(linked("more_information"), noAnswer);
  renderPage(
    staff("manager"),
    `/architectural-requests/${WAITING.id}?status=all`,
  );
  await screen.findByRole("heading", { level: 2 });
  expect(lines()[0]).toBe(
    "This follows a request of Nov 2, 2026, for which more information was asked.",
  );
  expect(
    within(pane())
      .getByRole("link", { name: "a request of Nov 2, 2026" })
      .getAttribute("href"),
  ).toBe(`/architectural-requests/${EARLIER}?status=all`);
});

// protects=M2-3, "A read-only member and an accountant read everything and are offered no button": only an admin and a manager are offered the day, the decision and the correction;
// fails_when=a reader is drawn a button that records, or one who may act is not;
// no_claim=that the server refuses a role is the server's test. The documents' search is a reading and stays for all.
test("a reader is offered no button that records", async () => {
  for (const role of [...ROLES, null]) {
    const acts = role === "admin" || role === "manager";
    for (const [shown, offered] of [
      [
        detail(WAITING),
        ["Record the day", "Search", "Record what was decided"],
      ],
      [detail(PAST), ["Change the day", "Search", "Record what was decided"]],
      [detail(row(1, "denied")), ["Search", "Correct this"]],
    ] as [Detail, string[]][]) {
      server(shown, noAnswer);
      const view = await open(role === null ? null : staff(role), shown);
      expect(paneButtons(), String(role)).toEqual(acts ? offered : ["Search"]);
      expect(pane().querySelector("input[type=date]") !== null).toBe(
        acts && shown.decide_by_record === null && shown.status === "waiting",
      );
      view.unmount();
      queryClient.clear();
    }
  }
});

// protects=M2-3: a request that does not exist and an address with no id say so, and one that could not be read can be asked again;
// fails_when=a 404 or a 422 reads as a failure, or a failure as no request;
// no_claim=the answers are stubbed.
test("no such request, and one that could not be read", async () => {
  let status = 404;
  stub({
    [detailOf(WAITING)]: () =>
      status === 200 ? json(200, detail(WAITING)) : json(status, {}),
  });
  const own = `/architectural-requests/${WAITING.id}`;
  for (const none of [404, 422]) {
    status = none;
    const view = renderPage(staff("manager"), own);
    expect(await screen.findByText("No such request.")).toBeTruthy();
    view.unmount();
    queryClient.clear();
  }
  status = 500;
  renderPage(staff("manager"), own);
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the request. Try again");
  status = 200;
  await userEvent.click(within(alert).getByRole("button"));
  expect(await screen.findByRole("heading", { level: 2 })).toBeTruthy();
});

// --- What was recorded -------------------------------------------------------

// protects=M2-3, item 7: what was recorded stands with who recorded it and when, a corrected record under the one that took its place, marked "Earlier record", with its text, who and when; "Correct this" is offered only where the server says it may be;
// fails_when=an earlier record is left out or not marked, the standing one is marked, a text, a name or a time is missing, a tag becomes markup, or "Correct this" is offered on a request that was sent again;
// no_claim=whether a correction is taken is the server's.
test("the records stand newest first, and an earlier one is marked", async () => {
  const records = [
    record(3, {
      replaces_id: record(2).id,
      outcome: "approved",
      decided_by: "board",
      text: null,
      at: "2026-12-13T09:00:00.000000Z",
      by: "Lee Park",
    }),
    record(2, {
      replaces_id: record(1).id,
      outcome: "not_decided",
      decided_by: null,
      decided_on: null,
      text: null,
      section: null,
    }),
    record(1),
  ];
  await show(
    detail(row(1, "approved"), {
      records,
      standing_id: record(3).id,
      may_correct: false,
    }),
  );
  const items = Array.from(
    pane().querySelectorAll(".architectural-records > ol > li"),
  );
  expect(
    items.map((item) => item.classList.contains("architectural-earlier")),
  ).toEqual([false, true, true]);
  const heads = items.map(
    (item) => item.querySelector(".architectural-record-head")?.textContent,
  );
  expect(heads).toEqual(["Approved", "Earlier record", "Earlier recordDenied"]);
  expect(items[0]?.textContent).toContain(
    "The board of Abbott Townhomes approved this on Dec 10, 2026.",
  );
  expect(items[0]?.textContent).toContain("Recorded by Lee Park · ");
  expect(items[1]?.textContent).toContain("Nothing was decided.");
  expect(items[2]?.textContent).toContain(record(1).text);
  expect(items.map((item) => item.querySelector("time")?.dateTime)).toEqual(
    records.map((one) => one.at),
  );
  expect(pane().querySelector("b, i, u")).toBeNull();
  expect(paneButtons()).toEqual(["Search"]);
});

// --- The day to decide by ----------------------------------------------------

// protects=M2-3 criteria 13 and 15: the day that stands is shown with who recorded it and when, and is marked once it is before the reader's own day and not on it; however long past it is, the request still says "Decision needed" and nothing says or suggests that it was approved;
// fails_when=a day due today is marked, a past one is not, the recorder or the time is missing, or a request past its day has another state or words of an approval;
// no_claim=the reader's day is fixed by the test; `dueDay.test.tsx` holds the reader's own zone.
test("a day that has passed is marked and decides nothing", async () => {
  for (const [day, words, overdue] of [
    ["2026-12-15", "Dec 15, 2026", false],
    ["2026-12-14", "Dec 14, 2026", true],
    ["2025-01-02", "Jan 2, 2025", true],
  ] as const) {
    const view = await show(detail({ ...WAITING, decide_by: day }));
    expect(
      dayPart().querySelector(".architectural-day-stands")?.textContent,
    ).toBe(words);
    expect(dayPart().textContent).toContain("Recorded by Dana Whitcombe · ");
    expect(dayPart().querySelector("time")?.dateTime).toBe(
      "2026-12-06T18:30:00.000000Z",
    );
    const mark = dayPart().querySelector(".pill");
    expect(mark?.textContent ?? null).toBe(overdue ? "Overdue" : null);
    if (overdue) {
      expect(mark?.className).toBe(pillClass(DUE.overdue));
    }
    expect(pane().querySelector(".architectural-head .pill")?.textContent).toBe(
      "Decision needed",
    );
    expect(pane().textContent).not.toMatch(/approv/i);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M2-3, item 5: with no day the page says so in the spec's words, "Find the time limit" puts the keyboard on what the documents say, and the field sends `record_architectural_decide_by_day` once with the request and the day under `keyFor`'s key; the new day then stands, the list is asked again, and the count of what waits is not, since a day changes no number;
// fails_when=an empty day is sent, a second press sends again, the payload or the key differs, the day is not shown, the list is not asked again, the count is, or a day is worked out by the page;
// no_claim=requests are stubbed.
test("the day is recorded by one field and one press", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let release: (response: Response) => void = () => {};
  const { calls, seen, state } = server(
    detail(WAITING),
    () => new Promise<Response>((resolve) => (release = resolve)),
  );
  const user = staff("manager");
  await open(user, WAITING);
  holdWaiting();
  expect(dayPart().textContent).toContain(
    "No day to decide by is recorded. The association's documents may set a time limit and say what silence means.",
  );
  await userEvent.click(
    within(dayPart()).getByRole("link", { name: "Find the time limit" }),
  );
  expect(document.activeElement?.textContent).toBe("What the documents say");
  expect(address()).toBe(`/architectural-requests/${WAITING.id}#documents-say`);

  expect(field("Day to decide by").value).toBe("");
  await userEvent.click(button("Record the day"));
  expect(await sentTo(calls, DAY_PATH)).toEqual([]);
  fill(field("Day to decide by"), "2027-01-19");
  await userEvent.click(button("Record the day"));
  await waitFor(() => expect(button("Record the day").disabled).toBe(true));
  await userEvent.click(button("Record the day"));
  const payload = { request_id: WAITING.id, day: "2027-01-19" };
  expect(await sentTo(calls, DAY_PATH)).toEqual([
    {
      idempotency_key: keyFor(
        {
          userId: user.id,
          command: "record_architectural_decide_by_day",
          rowId: WAITING.id,
        },
        payload,
      ),
      payload,
    },
  ]);
  state.current = detail({ ...WAITING, decide_by: "2027-01-19" });
  release(executed({ decide_by_id: EARLIER }));
  await waitFor(() =>
    expect(
      dayPart().querySelector(".architectural-day-stands")?.textContent,
    ).toBe("Jan 19, 2027"),
  );
  await waitFor(() =>
    expect(document.activeElement).toBe(button("Change the day")),
  );
  expect(seen().filter((one) => one.startsWith(`${LIST}?`))).toHaveLength(2);
  expect(waitingIsStale()).toBe(false);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M2-3, "The day to decide by": a day can be recorded again, and the record made last stands. The server answers a key it knows with what it did then and stores nothing, so a day that this person recorded before goes out under a key of its own once another record stands;
// fails_when=the same day recorded after a colleague's, or after itself, has the key it had, so that nothing is stored and the pane waits for a record that never comes;
// no_claim=requests are stubbed: the stub answers a key it knows as `execute()` does.
test("a day that stood before can be recorded again", async () => {
  const known = new Set<string>();
  const { calls, state } = server(detail(WAITING), async () => {
    const [last] = (await sentTo(calls, DAY_PATH)).slice(-1);
    const key = last?.idempotency_key ?? "";
    if (!known.has(key)) {
      known.add(key);
      stands(last?.payload.day as string);
    }
    return executed({ decide_by_id: EARLIER });
  });
  let records = 0;
  const stands = (day: string) => {
    records += 1;
    state.current = detail(
      { ...WAITING, decide_by: day },
      {
        decide_by_record: {
          day,
          by: "Dana Whitcombe",
          at: `2026-12-07T10:00:0${records}.000000Z`,
        },
      },
    );
  };
  const shown = () =>
    dayPart()?.querySelector(".architectural-day-stands")?.textContent;
  await open(staff("manager"), WAITING);
  fill(field("Day to decide by"), "2027-01-19");
  await userEvent.click(button("Record the day"));
  await waitFor(() => expect(shown()).toBe("Jan 19, 2027"));

  // A colleague records another day, which the page comes to show.
  stands("2027-02-02");
  await queryClient.invalidateQueries();
  await waitFor(() => expect(shown()).toBe("Feb 2, 2027"));
  for (const count of [3, 4]) {
    await userEvent.click(button("Change the day"));
    fill(field("Day to decide by"), "2027-01-19");
    await userEvent.click(button("Record the day"));
    await waitFor(() => expect(records).toBe(count));
    await waitFor(() => expect(shown()).toBe("Jan 19, 2027"));
    await waitFor(() => expect(button("Change the day")).toBeTruthy());
  }
  expect(pane().textContent).not.toContain("Could not load");
});

// protects=M2-3, "What each refusal says", of the day: a refusal says why beside the field and keeps the day; the same day sent again keeps its key and another day has another; "Change the day" opens an empty field and Cancel closes it with the keyboard back;
// fails_when=a code reads in other words, the day is emptied, a key is new for the same call or old for another, or Cancel sends;
// no_claim=requests are stubbed.
test("a refused day says why and is kept", async () => {
  let answer = () => refusal(409, "decide_by_before_sent");
  const { calls } = server(detail(PAST), () => answer());
  await open(staff("manager"), PAST);
  await userEvent.click(button("Change the day"));
  expect(document.activeElement).toBe(field("Day to decide by"));
  await userEvent.click(within(dayPart()).getByText("Cancel"));
  expect(document.activeElement).toBe(button("Change the day"));
  await userEvent.click(button("Change the day"));
  fill(field("Day to decide by"), "2026-12-01");
  for (const [status, code, words] of [
    [
      409,
      "decide_by_before_sent",
      "The day to decide by is before the request was sent.",
    ],
    [403, "forbidden", "Your role cannot do this."],
    [500, "internal_error", "Could not save. Try again."],
  ] as const) {
    answer = () => refusal(status, code);
    await userEvent.click(button("Record the day"));
    await waitFor(() =>
      expect(within(dayPart()).getByRole("alert").textContent).toBe(words),
    );
    expect(field("Day to decide by").value).toBe("2026-12-01");
  }
  fill(field("Day to decide by"), "2026-12-20");
  await userEvent.click(button("Record the day"));
  await waitFor(async () =>
    expect(await sentTo(calls, DAY_PATH)).toHaveLength(4),
  );
  const keys = (await sentTo(calls, DAY_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(new Set(keys.slice(0, 3)).size).toBe(1);
  expect(keys[3]).not.toBe(keys[0]);
});

// protects=M2-3, "What each refusal says", no answer, of the day: the request is asked again and the page says so; where it shows the day, the day was recorded; where it could not be read nothing more can be sent until it was;
// fails_when=no answer reads as a failure to save, a day that was recorded is offered to be sent again, or a press goes out before the request was read;
// no_claim=requests are stubbed.
test("a day with no answer is looked for before anything else is sent", async () => {
  const { calls, state } = server(detail(WAITING), noAnswer);
  await open(staff("manager"), WAITING);
  fill(field("Day to decide by"), "2027-01-19");
  state.readFails = true;
  await userEvent.click(button("Record the day"));
  await waitFor(() =>
    expect(within(dayPart()).getByRole("alert").textContent).toContain(
      "The result is not known. The request could not be fetched again.",
    ),
  );
  expect(button("Record the day").disabled).toBe(true);
  expect(button("Record what was decided").disabled).toBe(true);
  state.readFails = false;
  await userEvent.click(button("Fetch the request again"));
  await waitFor(() =>
    expect(within(dayPart()).getByRole("alert").textContent).toBe(
      "The result is not known. The request has been fetched again.",
    ),
  );
  expect(field("Day to decide by").value).toBe("2027-01-19");
  state.current = detail({ ...WAITING, decide_by: "2027-01-19" });
  await userEvent.click(button("Record the day"));
  await waitFor(() => expect(dayPart().textContent).toContain("Jan 19, 2027"));
  expect(within(pane()).queryByRole("alert")).toBeNull();
  expect(await sentTo(calls, DAY_PATH)).toHaveLength(2);
});

// --- What the documents say --------------------------------------------------

// protects=M2-3, item 6: the association's documents are already searched for "architectural" when a request is opened, a person can change that, each result leads to its section on the documents page, a found word is marked and a tag is shown as text, a replaced section is marked, and no section is offered to be chosen while no form needs one;
// fails_when=nothing is asked at first or other words are, a result leads elsewhere, blanks are asked for, a snippet is read as HTML, or "Choose this section" stands with no form;
// no_claim=what the search finds is the server's.
test("the documents are searched at once, and again for other words", async () => {
  let items = [hit("7.1"), hit("7.2", { replaced: true })];
  const { seen } = stub({
    [detailOf(WAITING)]: () => json(200, detail(WAITING)),
    [`GET ${SEARCH_PATH}`]: () => json(200, { items }),
  });
  await open(staff("read_only"), WAITING);
  const asked = () =>
    seen()
      .filter((one) => one.includes("document-search"))
      .map((one) => one.split("?")[1]);
  expect(asked()).toEqual(["q=architectural"]);
  const hits = () => Array.from(pane().querySelectorAll(".architectural-hit"));
  expect(hits().map((one) => one.querySelector("a")?.textContent)).toEqual([
    "Declaration of Abbott, section 7.1, Review of Requests",
    "Declaration of Abbott, section 7.2, Review of Requests",
  ]);
  const href = hits()[0]?.querySelector("a")?.getAttribute("href") ?? "";
  expect(href).toContain(`/associations/${ABBOTT.id}/documents/${DOCUMENT_ID}`);
  expect(href).toContain("7.1");
  expect(hits().map((one) => one.querySelector(".pill")?.textContent)).toEqual([
    undefined,
    "Replaced",
  ]);
  expect(hits()[0]?.querySelector("mark")?.textContent).toBe("architectural");
  expect(hits()[0]?.textContent).toContain("committee <b>answers</b>");
  expect(pane().querySelector("b")).toBeNull();
  expect(paneButtons()).toEqual(["Search"]);

  items = [];
  fill(field("Search the documents"), "  time limit ");
  await userEvent.click(button("Search"));
  expect(await within(pane()).findByText("Nothing found.")).toBeTruthy();
  fill(field("Search the documents"), "   ");
  await userEvent.click(button("Search"));
  expect(asked()).toHaveLength(2);
  expect(new URLSearchParams(asked()[1]).get("q")).toBe("time limit");
});
