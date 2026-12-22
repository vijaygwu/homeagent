// The form that records what was decided, and what the owner will read
// before it is recorded (docs/specs/m2-3-architectural-requests.md, "The
// form" and "What each refusal says").
import { cleanup, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { queryClient } from "../../api/client";
import { keyFor } from "../../idempotency";
import type { PortalChange, PortalMe } from "../../portal/client";
import { PortalChanges } from "../../portal/PortalChanges";
import { json, renderAt, stubFetch } from "../../test/helpers";
import type { Detail, Outcome } from "./reading";
import {
  ABBOTT,
  button,
  DECIDE_PATH,
  DOCUMENT,
  DOCUMENT_BODY,
  DOCUMENT_ID,
  detail,
  detailOf,
  executed,
  field,
  fill,
  fillDecision,
  goOn,
  holdWaiting,
  LIST,
  noAnswer,
  open,
  pane,
  record,
  refusal,
  row,
  SECTION,
  saidWaitingChanged,
  sentTo,
  server,
  staff,
  stub,
  waitingIsStale,
  whatWasDecided,
  words,
} from "./support";

const WAITING = row(1);
const DENIED = row(1, "denied");
const TYPED = "Stain it <b>brown</b>.\nFinish in 90 days.";
const LATER = "01960000-0000-7000-8000-0000000000d9";
const NOT_SAVED = "What you typed was not saved. Copy it if you still need it.";

async function openForm(shown: Detail) {
  await open(staff("manager"), shown);
  await userEvent.click(
    button(
      shown.status === "waiting" ? "Record what was decided" : "Correct this",
    ),
  );
}

/** What the page says the owner will read. */
function preview(): HTMLElement {
  return pane().querySelector(".architectural-preview") as HTMLElement;
}

/** What the owner's own page draws of a request: its pill and what stands
 * under it. */
async function ownersPage(given: Partial<PortalChange>) {
  const owner: PortalMe = {
    person: { id: WAITING.person.id, full_name: WAITING.person.full_name },
    email: "imogen@example.com",
    company: {
      id: "01960000-0000-7000-8000-00000000000a",
      name: "Alder Management",
    },
  };
  const change: PortalChange = {
    id: WAITING.id,
    unit: WAITING.unit,
    association: ABBOTT,
    kind: "fence",
    text: "A fence.",
    sent_on: "2026-12-05",
    state: "waiting",
    follows_sent_on: null,
    sent_again_on: null,
    may_send_again: false,
    corrects_shown_on: null,
    decision: null,
    ...given,
  };
  stubFetch({
    "GET /api/portal/units": () =>
      json(200, { as_of: "2026-12-15", items: [] }),
    "GET /api/portal/architectural-requests": () =>
      json(200, { items: [change], next_cursor: null }),
  });
  renderAt(
    "/portal/changes",
    <PortalChanges
      owner={owner}
      signOut={{ away: false, failed: false, press: () => {} }}
      onSignedOut={() => {}}
    />,
  );
  const drawn = await waitFor(() => {
    const one = document.querySelector(".change-decision");
    if (one === null) {
      throw new Error("the owner's page is not drawn");
    }
    return one;
  });
  const pill = drawn.closest("li, article, section")?.querySelector(".pill");
  return { pill: pill?.outerHTML, words: drawn.outerHTML };
}

// protects=M2-3, "The form": each answer shows the fields that go with it and no other, "Nothing was decided" is offered in a correction alone, and no day and no answer is filled in for the person;
// fails_when=a field is missing or stands with an answer it does not go with, a label is reworded, a first record offers "Nothing was decided", or a value is there that nobody chose;
// no_claim=that the server refuses a field that does not go is the server's test.
test("an answer shows its own fields and no other", async () => {
  const three = ["Decided by", "Decided on", "Section"];
  const expected: [Outcome, string, string[]][] = [
    ["approved", "Approved", three],
    [
      "approved_with_conditions",
      "Approved with conditions",
      [...three, "Conditions"],
    ],
    ["denied", "Denied", [...three, "Reason"]],
    ["more_information", "Ask for more information", ["What is needed"]],
    ["closed", "Close without a decision", ["Reason"]],
    ["not_decided", "Nothing was decided", []],
  ];
  for (const shown of [detail(WAITING), detail(DENIED)]) {
    server(shown, noAnswer);
    await openForm(shown);
    const offered =
      shown.status === "waiting" ? expected.slice(0, 5) : expected;
    const select = whatWasDecided();
    expect(document.activeElement).toBe(select);
    expect(
      Array.from(select.options).map((option) => [option.value, option.text]),
    ).toEqual([
      ["", "Choose one"],
      ...offered.map(([value, text]) => [value, text]),
    ]);
    expect(select.value).toBe("");
    const form = select.closest("form") as HTMLFormElement;
    for (const [outcome, , fields] of offered) {
      fill(select, outcome);
      const names = [
        ...Array.from(form.querySelectorAll("label"))
          .slice(1)
          .map((label) => label.firstChild?.textContent),
        ...Array.from(form.querySelectorAll(".architectural-section-name")).map(
          (name) => name.textContent,
        ),
      ];
      expect(names.sort(), outcome).toEqual([...fields].sort());
      expect(
        form.textContent?.includes(
          "The owner reads this in the portal. Nothing is emailed.",
        ),
        outcome,
      ).toBe(form.querySelector("textarea") !== null);
      expect(
        Array.from(form.querySelectorAll("input, textarea")).every(
          (one) => (one as HTMLInputElement).value === "",
        ),
      ).toBe(true);
      // A section is offered only while the form needs one, and never one
      // an amendment has replaced.
      expect(
        within(pane()).queryAllByRole("button", {
          name: "Choose this section",
        }),
      ).toHaveLength(fields.includes("Section") ? 1 : 0);
    }
    cleanup();
    queryClient.clear();
  }
});

// protects=M2-3: Continue goes on only with every field that goes with the answer, and says what is missing where the section is; Back returns to the form as it was filled in; Cancel leaves it and gives the keyboard back; nothing is sent by any of them;
// fails_when=a form with a part missing leads on, a section missing is not said, Back loses a value, or a press before "Record it" sends;
// no_claim=requests are stubbed.
test("Continue asks for what is missing, and Back keeps what was filled in", async () => {
  const { calls } = server(detail(WAITING), noAnswer);
  await openForm(detail(WAITING));
  fill(whatWasDecided(), "approved_with_conditions");
  fill(
    within(pane()).getByRole("combobox", { name: /^Decided by/ }),
    "committee",
  );
  fill(field("Decided on"), "2026-12-12");
  fill(words("Conditions"), TYPED);
  await userEvent.click(button("Continue"));
  expect(within(pane()).getByRole("alert").textContent).toBe(
    "Choose the section this rests on, from What the documents say.",
  );
  await userEvent.click(button("Choose this section"));
  expect(within(pane()).queryByRole("alert")).toBeNull();
  expect(document.activeElement?.textContent).toBe(
    "Declaration of Abbott, section 7.1, Review of Requests",
  );
  fill(words("Conditions"), " \n ");
  await userEvent.click(button("Continue"));
  expect(pane().querySelector(".architectural-confirm")).toBeNull();
  fill(words("Conditions"), TYPED);
  await goOn();
  expect(document.activeElement?.textContent).toBe("What the owner will read");
  await userEvent.click(button("Back"));
  expect(whatWasDecided().value).toBe("approved_with_conditions");
  expect(words("Conditions").value).toBe(TYPED);
  expect(field("Decided on").value).toBe("2026-12-12");
  expect(button("Choose this section").getAttribute("aria-pressed")).toBe(
    "true",
  );
  await userEvent.click(button("Cancel"));
  expect(document.activeElement).toBe(button("Record what was decided"));
  await userEvent.click(button("Record what was decided"));
  expect(whatWasDecided().value).toBe("");
  expect(await sentTo(calls, DECIDE_PATH)).toEqual([]);
});

// protects=M2-3 criterion 19: what Continue shows is, element for element, what the owner's own page then draws of that decision, its pill and its words, for every answer, first and as a correction; the page says that it is kept for good, and in a correction that the owner may have acted on what was shown;
// fails_when=the two pages differ in a word, a day, a name, a section's text or a pill, a correction's line is missing or has another day, or one of the two sentences is missing, reworded or stands where it does not belong;
// no_claim=the owner's reading is written by the test from the same values: that the server sends those values of a stored decision is the server's test.
test.each([
  ["approved", false],
  ["approved_with_conditions", false],
  ["denied", false],
  ["more_information", false],
  ["closed", false],
  ["approved_with_conditions", true],
  ["not_decided", true],
] as [Outcome, boolean][])(
  "what Continue shows of %s is the owner's page, correction: %s",
  async (outcome, correction) => {
    const shown = detail(correction ? DENIED : WAITING);
    server(shown, noAnswer);
    await openForm(shown);
    const decides =
      outcome === "approved" ||
      outcome === "approved_with_conditions" ||
      outcome === "denied";
    const hasText = outcome !== "approved" && outcome !== "not_decided";
    if (decides) {
      await fillDecision(outcome, hasText ? TYPED : undefined);
    } else {
      fill(whatWasDecided(), outcome);
      if (hasText) {
        fill(words(outcome === "closed" ? "Reason" : "What is needed"), TYPED);
      }
    }
    await goOn();
    const read = {
      pill: preview().querySelector(".pill")?.outerHTML,
      words: preview().querySelector(".change-decision")?.outerHTML,
    };
    const whole = pane().querySelector(".architectural-confirm")?.textContent;
    expect(whole).toContain(
      "This is kept for good. If it is wrong, you can correct it, and both stay on record.",
    );
    expect(
      whole?.includes(
        "The owner may have acted on what was shown before. Nothing is emailed: tell them yourself.",
      ),
    ).toBe(correction);
    expect(preview().querySelector("b, i")).toBeNull();
    cleanup();
    queryClient.clear();

    const waits = outcome === "not_decided";
    const owners = await ownersPage({
      state: waits ? "waiting" : outcome,
      // The UTC day of the record it takes the place of.
      corrects_shown_on: correction ? "2026-12-11" : null,
      decision: waits
        ? null
        : {
            decided_by: decides ? "committee" : null,
            decided_on: decides ? "2026-12-12" : null,
            recorded_on: "2026-12-15",
            text: hasText ? TYPED : null,
            section: decides ? SECTION : null,
          },
    });
    expect(read.words).toBeTruthy();
    expect(read.pill).toBeTruthy();
    expect(read).toEqual(owners);
  },
);

// protects=M2-3: the section is shown whole before it is recorded: until its document was read nothing can be recorded, and a failure can be asked again;
// fails_when="Record it" can be pressed before the owner's words are there, or a failure has no way on;
// no_claim=the document is stubbed.
test("nothing is recorded before the section was read", async () => {
  let fails = true;
  const { calls } = stub({
    [detailOf(WAITING)]: () => json(200, detail(WAITING)),
    [DOCUMENT]: () => (fails ? json(500, {}) : json(200, DOCUMENT_BODY)),
  });
  await openForm(detail(WAITING));
  await fillDecision("approved");
  await userEvent.click(button("Continue"));
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the section. Try again");
  expect(button("Record it").disabled).toBe(true);
  expect(preview()).toBeNull();
  fails = false;
  await userEvent.click(within(alert).getByRole("button"));
  await waitFor(() => expect(button("Record it").disabled).toBe(false));
  expect(preview().textContent).toContain(SECTION.section_text);
  expect(await sentTo(calls, DECIDE_PATH)).toEqual([]);
});

// protects=M2-3, "The commands": "Record it" sends `decide_architectural_request` once, with the record it takes the place of or null and every field that goes with the answer, the others null, under `keyFor`'s key; the pane then shows the record, and the list, the request and the count of what waits are asked again, the count once;
// fails_when=a second press sends again, a field that was filled in for another answer goes along, `replaces_id` is another, the key differs, or a reading is left as it was;
// no_claim=requests are stubbed and no shell is drawn.
test("Record it sends the one command, and the pane then shows the record", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  for (const correction of [false, true]) {
    said.mockClear();
    const shown = detail(correction ? DENIED : WAITING);
    let release: (response: Response) => void = () => {};
    const { calls, seen, state } = server(
      shown,
      () => new Promise<Response>((resolve) => (release = resolve)),
    );
    await openForm(shown);
    holdWaiting();
    // Filled in for a denial first: none of it goes with the second answer.
    await fillDecision("denied", TYPED);
    fill(whatWasDecided(), correction ? "approved" : "more_information");
    if (!correction) {
      fill(words("What is needed"), `  ${TYPED}\u0000 \n`);
    }
    await goOn();
    const press = button("Record it");
    await userEvent.click(press);
    await userEvent.click(press);
    expect(press.disabled).toBe(true);
    const payload = correction
      ? {
          request_id: shown.id,
          replaces_id: record(1).id,
          outcome: "approved",
          text: null,
          decided_by: "committee",
          decided_on: "2026-12-12",
          document_id: DOCUMENT_ID,
          section_number: "7.1",
        }
      : {
          request_id: shown.id,
          replaces_id: null,
          outcome: "more_information",
          text: TYPED,
          decided_by: null,
          decided_on: null,
          document_id: null,
          section_number: null,
        };
    expect(await sentTo(calls, DECIDE_PATH)).toEqual([
      {
        idempotency_key: keyFor(
          {
            userId: staff("manager").id,
            command: "decide_architectural_request",
            rowId: shown.id,
          },
          payload,
        ),
        payload,
      },
    ]);
    const outcome = correction ? "approved" : "more_information";
    const made = record(2, { outcome, replaces_id: payload.replaces_id });
    state.current = detail(row(1, outcome), {
      records: [made, ...shown.records],
      standing_id: made.id,
    });
    release(executed({ decision_id: made.id }));
    await waitFor(() =>
      expect(
        pane().querySelectorAll(".architectural-records > ol > li"),
      ).toHaveLength(correction ? 2 : 1),
    );
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", { level: 2 }),
      ),
    );
    expect(
      pane().querySelector(".architectural-confirm, .architectural-form"),
    ).toBeNull();
    expect(pane().textContent).not.toContain(NOT_SAVED);
    expect(seen().filter((one) => one.startsWith(`${LIST}?`))).toHaveLength(2);
    expect(waitingIsStale()).toBe(true);
    expect(saidWaitingChanged(said)).toBe(1);
    cleanup();
    queryClient.clear();
  }
});

// protects=M2-3, "What each refusal says": a refusal of a field leads back to the form as it was filled in, but for a section that cannot be named, and every other leaves what was typed; each in the spec's words;
// fails_when=a code reads in other words, a value is lost, a refused section stays chosen, the count is said to have changed, or the same call sent again has another key;
// no_claim=requests are stubbed.
test("a refused decision says why and keeps what was typed", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  let answer = () => refusal(500, "internal_error");
  const { calls } = server(detail(WAITING), () => answer());
  await openForm(detail(WAITING));
  await fillDecision("denied", TYPED);
  await goOn();
  for (const [status, code, says, back] of [
    [500, "internal_error", "Could not save. Try again.", false],
    [403, "forbidden", "Your role cannot do this.", false],
    [
      409,
      "decided_in_the_future",
      "The day of the decision is in the future.",
      true,
    ],
    [
      409,
      "decided_before_sent",
      "The day of the decision is before the request was sent.",
      true,
    ],
    [
      409,
      "unknown_source",
      "This section was not found in the association's documents. Choose it again.",
      true,
    ],
    [
      409,
      "replaced_source",
      "An amendment has replaced this section. Choose the section that stands now.",
      true,
    ],
  ] as const) {
    answer = () => refusal(status, code);
    await userEvent.click(button("Record it"));
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent).toBe(says),
    );
    expect(pane().querySelector(".architectural-form") !== null, code).toBe(
      back,
    );
    if (back) {
      expect(words("Reason").value).toBe(TYPED);
      expect(field("Decided on").value).toBe("2026-12-12");
      const again = button("Choose this section");
      const gone = code.endsWith("_source");
      expect(again.getAttribute("aria-pressed"), code).toBe(String(!gone));
      if (gone) {
        await userEvent.click(again);
      }
      await goOn();
    } else {
      expect(preview().textContent).toContain(TYPED);
    }
  }
  const keys = (await sentTo(calls, DECIDE_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(keys).toHaveLength(6);
  expect(new Set(keys).size).toBe(1);
  expect(saidWaitingChanged(said)).toBe(0);
});

// protects=M2-3, "What each refusal says", `already_decided`, `duplicate` and `already_followed`: the request is asked again, the page says what happened, the form is gone and what was typed stays to copy; a request that was sent again names the later one with its link;
// fails_when=a code reads as a failure to save, the earlier state stays drawn, the typed text is lost or is read as HTML, or the later request has no link;
// no_claim=requests are stubbed.
test.each([
  [
    "already_decided",
    "Somebody has already recorded something on this request.",
  ],
  ["duplicate", "Somebody has already recorded something on this request."],
  [
    "already_followed",
    "The owner has sent this again since. Decide the later request. Open the later request",
  ],
])("a request that has changed: %s", async (code, says) => {
  const followed = code === "already_followed";
  const start = detail(followed ? DENIED : WAITING);
  const { state } = server(start, () => {
    state.current = followed
      ? detail(DENIED, {
          may_correct: false,
          followed_by: { id: LATER, sent_on: "2026-12-14", status: "waiting" },
        })
      : detail(row(1, "closed"));
    return refusal(409, code);
  });
  await openForm(start);
  await fillDecision("denied", TYPED);
  await goOn();
  await userEvent.click(button("Record it"));
  await waitFor(() =>
    expect(within(pane()).getByRole("alert").textContent).toBe(says),
  );
  const alert = within(pane()).getByRole("alert");
  expect(alert.querySelector("a")?.getAttribute("href") ?? null).toBe(
    followed ? `/architectural-requests/${LATER}` : null,
  );
  expect(
    pane().querySelector(".architectural-form, .architectural-confirm"),
  ).toBeNull();
  expect(pane().querySelector(".architectural-unsaved")?.textContent).toBe(
    `${NOT_SAVED}${TYPED}`,
  );
  expect(pane().querySelector(".architectural-typed b")).toBeNull();
  expect(pane().querySelector(".architectural-head .pill")?.textContent).toBe(
    followed ? "Denied" : "Closed",
  );
});

// protects=M2-3, "What each refusal says", no answer: nothing else can be sent until the request was asked again; then it was recorded after all, or another person recorded something, or nothing was and the same press goes out under the same key;
// fails_when=no answer reads as not saved, a press goes out before the request was read, a decision that was stored is offered again, or another person's record is taken for one's own;
// no_claim=requests are stubbed.
test("a decision with no answer is looked for before anything else is sent", async () => {
  const mine = record(2, {
    text: TYPED,
    decided_on: "2026-12-12",
    outcome: "denied",
  });
  const theirs = record(3, { text: "Another reason." });
  for (const [made, typedStays] of [
    [mine, false],
    [theirs, true],
  ] as const) {
    const { calls, state } = server(detail(WAITING), noAnswer);
    await openForm(detail(WAITING));
    await fillDecision("denied", TYPED);
    await goOn();
    state.readFails = true;
    await userEvent.click(button("Record it"));
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent).toContain(
        "The request could not be fetched again.",
      ),
    );
    expect(button("Record it").disabled).toBe(true);
    state.readFails = false;
    await userEvent.click(button("Fetch the request again"));
    await waitFor(() =>
      expect(within(pane()).getByRole("alert").textContent).toBe(
        "The result is not known. The request has been fetched again.",
      ),
    );
    expect(preview().textContent).toContain(TYPED);
    state.current = detail(DENIED, { records: [made], standing_id: made.id });
    await userEvent.click(button("Record it"));
    await waitFor(() =>
      expect(pane().querySelector(".architectural-records")).not.toBeNull(),
    );
    await waitFor(() =>
      expect(pane().querySelector(".architectural-confirm")).toBeNull(),
    );
    expect(pane().textContent?.includes(NOT_SAVED)).toBe(typedStays);
    expect(within(pane()).queryByRole("alert")?.textContent ?? null).toBe(
      typedStays
        ? "Somebody has already recorded something on this request."
        : null,
    );
    const keys = (await sentTo(calls, DECIDE_PATH)).map(
      (one) => one.idempotency_key,
    );
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
    cleanup();
    queryClient.clear();
  }
});
