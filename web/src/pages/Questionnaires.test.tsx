import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { DUE, pillClass } from "../states";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
  zoneForThisTest,
} from "../test/helpers";
import { Questionnaires } from "./Questionnaires";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type Item = components["schemas"]["QuestionnaireItemOut"];
type Detail = components["schemas"]["QuestionnaireDetailOut"];
type Draft = components["schemas"]["QuestionnaireDraftOut"];
type DraftAnswer = components["schemas"]["DraftAnswerOut"];
type DraftSection = components["schemas"]["DraftSectionSourceOut"];
type DraftFigure = components["schemas"]["DraftFigureSourceOut"];
type Sheet = components["schemas"]["QuestionnaireSheetOut"];
type SheetAnswer = components["schemas"]["SheetAnswerOut"];
type AnswerPayload = components["schemas"]["FinalizeAnswerPayload"];
type Role = StaffUser["role"];
type Stubs = Parameters<typeof stubFetch>[0];

const LIST_PATH = "/api/lender-questionnaires";
const LIST = `GET ${LIST_PATH}`;
const ASSOCIATIONS = "GET /api/associations";
const RECEIVE_PATH = "/api/commands/receive_lender_questionnaire";
const FINALIZE_PATH = "/api/commands/finalize_lender_questionnaire";
const APPROVE_PATH = "/api/commands/approve_proposal";
const REJECT_PATH = "/api/commands/reject_proposal";
const RECEIVE = `POST ${RECEIVE_PATH}`;
const FINALIZE = `POST ${FINALIZE_PATH}`;
const APPROVE = `POST ${APPROVE_PATH}`;
const REJECT = `POST ${REJECT_PATH}`;

const NOT_SAVED = "Could not save. Try again.";
const PLACEHOLDER = "No usable answer was drafted for this question.";
const RECORDED_SINCE =
  "A document was recorded after this draft was made. Check the answers against it.";
const ROLES: Role[] = ["admin", "manager", "accountant", "read_only"];
const LENDER = "Larkmoor Home Loans";
// The management company's name, as a sheet's reading sends it: made up.
const COMPANY_NAME = "Alder Management";
// The one button a finalized questionnaire gained for an admin and a
// manager (docs/specs/r1-who-checked-and-what-was-sent.md).
const RECORD_SENT = "Record that it was sent";

const ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Abbott Townhomes",
};
const SECOND_ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a2",
  name: "Birch Hollow Condominiums",
};
const UNIT = { id: "01960000-0000-7000-8000-0000000000b1", label: "101" };
const SECOND_UNIT = {
  id: "01960000-0000-7000-8000-0000000000b2",
  label: "102",
};
const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000c1";
const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000f1";
const FEBRUARY = { label: "2025-02", last_day: "2025-02-28" };
const JANUARY = { label: "2025-01", last_day: "2025-01-31" };

const QUESTIONS = [
  "What is the balance of the reserve account?",
  "How many pets may an owner keep?",
  "How many homes are occupied by their owners?",
  "Is the association a party to any pending litigation?",
];

const RESERVE: DraftFigure = {
  kind: "figure",
  figure: "reserve_cash",
  text: "Cash in the reserve bank account",
  value: "831682.94",
  changed: false,
};
const OCCUPIED: DraftFigure = {
  kind: "figure",
  figure: "units_owner_occupied",
  text: "Homes occupied by their owners",
  value: "229",
  changed: false,
};
const PETS: DraftSection = {
  kind: "section",
  document_id: DOCUMENT_ID,
  title: "Rules of Abbott Townhomes",
  number: "7.2",
  heading: "Pets: Number",
  replaced: false,
};
const LEASES: DraftSection = {
  kind: "section",
  document_id: DOCUMENT_ID,
  title: "Rules of Abbott Townhomes",
  number: "8.1",
  heading: "Leasing: Minimum Term",
  replaced: false,
};

/** The draft's four answers: two supported, one of them with the value
 * `none`, one to be confirmed and one not found. */
function draftAnswers(): DraftAnswer[] {
  return [
    {
      question: 1,
      label: "supported",
      answer: "The reserve account held 831682.94 dollars.",
      value: "831682.94",
      sources: [RESERVE],
    },
    {
      question: 2,
      label: "supported",
      answer: "The documents set no limit on pets.",
      value: "none",
      sources: [PETS],
    },
    {
      question: 3,
      label: "needs_confirmation",
      answer: "229 homes are occupied by their owners.",
      value: "229",
      sources: [OCCUPIED],
    },
    {
      question: 4,
      label: "not_found",
      answer: "Nothing given answers this question.",
      value: null,
      sources: [],
    },
  ];
}

/** A staff member with `role`, each with an id of their own. */
function staff(role: Role, number = ROLES.indexOf(role) + 1): StaffUser {
  return {
    ...ADMIN,
    id: `01960000-0000-7000-8000-00000000000${number}`,
    email: `${role}${number}@alder.example.com`,
    label: `${role}${number}@alder.example.com`,
    role,
  };
}

function item(number: number, status: Item["status"]): Item {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    received_date: "2025-03-10",
    return_by: null,
    lender_name: LENDER,
    association: ASSOCIATION,
    unit: UNIT,
    question_count: QUESTIONS.length,
    status,
  };
}

/** A draft: with answers, one whose proposal waits or was rejected; with
 * none, one that needs a person. */
function draftOf(
  answers: DraftAnswer[] | null,
  parts: Partial<Draft> = {},
  proposalStatus: "pending" | "rejected" = "pending",
): Draft {
  return {
    outcome: answers === null ? "needs_person" : "proposed",
    disposition: answers === null ? "refused" : "proposed",
    reason: answers === null ? "the model declined to answer" : null,
    unusable: [],
    model: "stand-in",
    drafted_at: "2026-11-26T12:00:00.000000Z",
    as_of: FEBRUARY,
    documents_recorded_since: false,
    proposal:
      answers === null
        ? null
        : { id: PROPOSAL_ID, status: proposalStatus, answers },
    ...parts,
  };
}

/** An answer as a finalized sheet holds it: a section with no `replaced`
 * and a figure with no `changed`. */
function sheetAnswer(answer: DraftAnswer): SheetAnswer {
  return {
    ...answer,
    sources: answer.sources.map((source) =>
      source.kind === "section"
        ? {
            kind: "section",
            document_id: source.document_id,
            title: source.title,
            number: source.number,
            heading: source.heading,
          }
        : {
            kind: "figure",
            figure: source.figure,
            text: source.text,
            value: source.value,
          },
    ),
  };
}

function sheetOf(
  answers: DraftAnswer[],
  by: Sheet["finalized_by"] = {
    type: "staff",
    id: staff("manager").id,
    label: staff("manager").email,
  },
): Sheet {
  return {
    id: "01960000-0000-7000-8000-0000000000d9",
    finalized_at: "2026-11-27T01:30:00.000000Z",
    finalized_by: by,
    as_of: FEBRUARY,
    answers: answers.map(sheetAnswer),
    company_name: COMPANY_NAME,
    deliveries: [],
  };
}

function detail(
  of: Item,
  draft: Draft | null = null,
  sheet: Sheet | null = null,
  parts: Partial<Detail> = {},
): Detail {
  return {
    id: of.id,
    received_date: of.received_date,
    return_by: null,
    contact: { name: null, email: null, phone: null },
    lender_name: of.lender_name,
    association: of.association,
    unit: of.unit,
    questions: QUESTIONS.slice(0, of.question_count),
    status: of.status,
    draft,
    answer_sheet: sheet,
    ...parts,
  };
}

/** The sources of an answer as the command is sent them. */
function sent(answer: DraftAnswer): AnswerPayload {
  return {
    ...answer,
    sources: answer.sources.map((source) =>
      source.kind === "section"
        ? {
            kind: "section",
            document_id: source.document_id,
            section: source.number,
          }
        : { kind: "figure", figure: source.figure, value: source.value },
    ),
  };
}

const NEW = item(1, "new");
const DRAFTED = item(2, "drafted");
const HANDED = item(3, "needs_person");
const SET_ASIDE = item(4, "needs_person");
const FINALIZED = item(5, "finalized");

const DETAILS: Record<string, () => Detail> = {
  [NEW.id]: () => detail(NEW),
  [DRAFTED.id]: () => detail(DRAFTED, draftOf(draftAnswers())),
  [HANDED.id]: () => detail(HANDED, draftOf(null)),
  [SET_ASIDE.id]: () =>
    detail(SET_ASIDE, draftOf(draftAnswers(), {}, "rejected")),
  [FINALIZED.id]: () =>
    detail(FINALIZED, draftOf(draftAnswers()), sheetOf(draftAnswers())),
};

function page(items: Item[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

function detailOf(of: Item | string) {
  return `GET ${LIST_PATH}/${typeof of === "string" ? of : of.id}`;
}

function optionsOf(association = ASSOCIATION) {
  return `GET /api/associations/${association.id}/questionnaire-options`;
}

function options(
  closed_months = [FEBRUARY, JANUARY],
  association = ASSOCIATION,
) {
  return { association, units: [UNIT, SECOND_UNIT], closed_months };
}

/** A stubbed fetch that also answers what every page asks for: the list,
 * the associations for the form and an association's options. */
function stub(routes: Stubs) {
  return stubFetch({
    [LIST]: () => json(200, page([NEW, DRAFTED, HANDED, SET_ASIDE, FINALIZED])),
    [ASSOCIATIONS]: () =>
      json(200, { items: [ASSOCIATION], next_cursor: null }),
    [optionsOf()]: () => json(200, options()),
    ...routes,
  });
}

/** The page as a signed-in user sees it: the session App fills is set.
 * Where no path is given the list holds every questionnaire, as it did
 * before it opened on those that are not finished: a test of the page as
 * it opens gives its path. */
function renderPage(
  user: StaffUser | null,
  path = "/questionnaires?status=all",
) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <Routes>
      <Route path="/questionnaires" element={<Questionnaires />} />
      <Route
        path="/questionnaires/:questionnaireId"
        element={<Questionnaires />}
      />
    </Routes>,
  );
}

/** The page with one questionnaire shown beside the list, once its head
 * is there. */
async function open(user: StaffUser | null, of: Item, lender = LENDER) {
  const view = renderPage(user, `/questionnaires/${of.id}?status=all`);
  await screen.findByRole("heading", { name: lender, level: 2 });
  return view;
}

function shown(): HTMLElement {
  const element = document.querySelector<HTMLElement>(".questionnaire-detail");
  if (!element) {
    throw new Error("the detail is not shown");
  }
  return element;
}

/** The question with that number and what is under it. */
function answerItem(number: number): HTMLElement {
  const element = shown().querySelectorAll<HTMLElement>(".answer")[number - 1];
  if (!element) {
    throw new Error(`question ${number} is not shown`);
  }
  return element;
}

/** The text of every button of the detail, in order. */
function detailButtons(): string[] {
  return Array.from(shown().querySelectorAll("button")).map(
    (button) => button.textContent ?? "",
  );
}

function button(name: string): HTMLButtonElement {
  return within(shown()).getByRole("button", { name }) as HTMLButtonElement;
}

function field(number: number, label: "Label" | "Answer" | "Value") {
  return within(answerItem(number)).getByLabelText(label) as
    | HTMLInputElement
    | HTMLSelectElement
    | HTMLTextAreaElement;
}

async function change(number: number) {
  await userEvent.click(
    within(answerItem(number)).getByRole("button", { name: "Change" }),
  );
}

function type(number: number, label: "Answer" | "Value", value: string) {
  fireEvent.change(field(number, label), { target: { value } });
}

async function choose(number: number, label: string) {
  await userEvent.selectOptions(field(number, "Label"), label);
}

/** What is shown under a question, part by part. */
function texts(number: number, selector: string): string[] {
  return Array.from(answerItem(number).querySelectorAll(selector)).map(
    (element) => element.textContent ?? "",
  );
}

type Sent = { idempotency_key: string; payload: Record<string, unknown> };

/** The body of every POST made to `path` so far, in order. */
function sentTo(calls: Request[], path: string): Promise<Sent[]> {
  return Promise.all(
    calls
      .filter(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === path,
      )
      .map((request) => request.clone().json() as Promise<Sent>),
  );
}

/** The answers a finalizing was sent, or none when it was not sent. */
function answersOf(finalizing: Sent | undefined): AnswerPayload[] {
  return (finalizing?.payload.answers ?? []) as AnswerPayload[];
}

function executed(result: unknown) {
  return json(200, {
    outcome: "executed",
    audit_id: "01960000-0000-7000-8000-0000000000d1",
    result,
  });
}

function refusal(status: number, error_code: string) {
  return json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code,
    detail: error_code,
    audit_id: "01960000-0000-7000-8000-0000000000d1",
  });
}

function noAnswer(): never {
  throw new TypeError("Failed to fetch");
}

// protects=a person takes in a questionnaire, reads a draft, changes it and finalizes;
// fails_when=a button shows to the wrong role, a change is lost, or text is rendered as HTML;
// no_claim=requests are stubbed.
test("test_questionnaires_page", async () => {
  // A question, an answer's sentence, a value, a reason and a lender's name
  // that hold markup are shown as those characters, and run nothing.
  const markup = (what: string) =>
    `<b>${what}</b><script>window.planted = "${what}"</script><img src=x onerror="window.planted = 1">`;
  const marked = draftAnswers();
  marked[0] = {
    ...(marked[0] as DraftAnswer),
    answer: markup("sentence"),
    value: markup("value"),
  };
  const markedItem = { ...DRAFTED, lender_name: markup("lender") };
  stub({
    [LIST]: () => json(200, page([markedItem])),
    [detailOf(DRAFTED)]: () =>
      json(
        200,
        detail(markedItem, draftOf(marked), null, {
          questions: [markup("question"), ...QUESTIONS.slice(1)],
        }),
      ),
    [detailOf(HANDED)]: () =>
      json(200, detail(HANDED, draftOf(null, { reason: markup("reason") }))),
  });
  let view = await open(staff("read_only"), DRAFTED, markup("lender"));
  expect(texts(1, ".question")).toEqual([`1. ${markup("question")}`]);
  expect(texts(1, ".answer-sentence")).toEqual([markup("sentence")]);
  expect(texts(1, ".value")).toEqual([markup("value")]);
  expect(screen.getByRole("link", { name: markup("lender") })).toBeTruthy();
  expect(document.querySelector("script, b, img")).toBeNull();
  view.unmount();
  queryClient.clear();
  view = await open(staff("manager"), HANDED);
  expect(shown().querySelector(".draft-reason")?.textContent).toBe(
    markup("reason"),
  );
  expect(document.querySelector("script, b, img")).toBeNull();
  expect((window as { planted?: unknown }).planted).toBeUndefined();
  view.unmount();
  queryClient.clear();

  // Per role: the form, and the buttons beside a questionnaire of each
  // status. An admin and a manager finalize; an accountant takes a
  // questionnaire in and no more; a read-only user does neither.
  const changes = ["Change", "Change", "Change", "Change"];
  const forEditors: [Item, string[]][] = [
    [NEW, ["Finalize"]],
    [DRAFTED, [...changes, "Finalize as drafted"]],
    [HANDED, ["Finalize"]],
    [SET_ASIDE, [...changes, "Finalize"]],
    [FINALIZED, ["Print", RECORD_SENT]],
  ];
  for (const role of ROLES) {
    const finalizes = role === "admin" || role === "manager";
    for (const [of, buttons] of forEditors) {
      stub({ [detailOf(of)]: () => json(200, DETAILS[of.id]?.()) });
      view = await open(staff(role), of);
      // A finalized questionnaire prints for every role, and an admin and
      // a manager may record that its sheet was sent.
      const expected = finalizes ? buttons : of === FINALIZED ? ["Print"] : [];
      await waitFor(() =>
        expect(detailButtons(), `${role} ${of.id}`).toEqual(expected),
      );
      // The form waits behind its button: no heading while it is closed,
      // whatever the role, and the button that opens it once for the three
      // roles that may take a questionnaire in.
      expect(
        screen.queryAllByRole("heading", { name: "New questionnaire" }),
        role,
      ).toHaveLength(0);
      expect(
        screen.queryAllByRole("button", { name: "Add questionnaire" }),
      ).toHaveLength(role === "read_only" ? 0 : 1);
      // Nothing is said until a person acts.
      expect(screen.queryByRole("alert")).toBeNull();
      view.unmount();
      queryClient.clear();
    }
  }

  // A manager changes the last answer and finalizes: the command is sent
  // every answer, the changed one as it now stands, and then the draft's
  // proposal is rejected.
  let current = detail(DRAFTED, draftOf(draftAnswers()));
  const changed: DraftAnswer = {
    question: 4,
    label: "needs_confirmation",
    answer: "None known to management.",
    value: "no",
    sources: [],
  };
  const { calls, seen } = stub({
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current.status }])),
    [detailOf(DRAFTED)]: () => json(200, current),
    [FINALIZE]: () => {
      current = detail(
        { ...DRAFTED, status: "finalized" },
        draftOf(draftAnswers()),
        sheetOf([...draftAnswers().slice(0, 3), changed]),
      );
      return executed({ answer_sheet_id: current.answer_sheet?.id });
    },
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
  });
  const manager = staff("manager");
  view = await open(manager, DRAFTED);
  await change(4);
  await choose(4, "Needs confirmation");
  type(4, "Answer", "  None known to management. ");
  type(4, "Value", "no");
  expect(detailButtons()).toEqual([
    "Change",
    "Change",
    "Change",
    "Undo",
    "Finalize with changes",
  ]);
  await userEvent.click(button("Finalize with changes"));
  expect(
    await screen.findByText(`Finalized Nov 27, 2026 by ${manager.email}`),
  ).toBeTruthy();
  const finalizes = await sentTo(calls, FINALIZE_PATH);
  expect(finalizes.map((one) => one.payload)).toEqual([
    {
      questionnaire_id: DRAFTED.id,
      as_of: "2025-02",
      answers: [...draftAnswers().slice(0, 3).map(sent), changed],
    },
  ]);
  const rejections = await sentTo(calls, REJECT_PATH);
  expect(rejections.map((one) => one.payload)).toEqual([
    { proposal_id: PROPOSAL_ID, reason: "finalized with changes" },
  ]);
  // The two calls, in that order, each under a key of its own; then the
  // questionnaire and the list are read again, and nothing is approved.
  await waitFor(() =>
    expect(seen().slice(-4)).toEqual([
      `POST ${FINALIZE_PATH}`,
      `POST ${REJECT_PATH}`,
      `GET ${LIST_PATH}/${DRAFTED.id}`,
      `GET ${LIST_PATH}?limit=50`,
    ]),
  );
  expect(finalizes[0]?.idempotency_key).not.toBe(
    rejections[0]?.idempotency_key,
  );
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
  // The changed answer shows, and nothing can be changed any more.
  expect(texts(4, ".answer-label, .answer-sentence, .value")).toEqual([
    "Needs confirmation",
    "None known to management.",
    "no",
  ]);
  expect(detailButtons()).toEqual(["Print", RECORD_SENT]);
  expect(screen.queryByRole("alert")).toBeNull();
  await waitFor(() =>
    expect(
      within(screen.getAllByRole("row")[1] as HTMLElement).getAllByRole(
        "cell",
      )[5]?.textContent,
    ).toBe("Finalized"),
  );
});

// The list shows each questionnaire's date, lender, association, home,
// number of questions and status; the Status select fetches again with
// that filter, Load more appends a page, and a row's link keeps the filter.
test("lists the questionnaires with their status, filters and loads more", async () => {
  const { seen } = stub({
    [LIST]: (request) => {
      const query = new URL(request.url).searchParams;
      if (query.get("status") === "needs_person") {
        return json(200, page([HANDED]));
      }
      return query.get("cursor") === "after-two"
        ? json(200, page([SET_ASIDE, FINALIZED]))
        : json(
            200,
            page([{ ...NEW, question_count: 2 }, DRAFTED], "after-two"),
          );
    },
    [detailOf(HANDED)]: () => json(200, DETAILS[HANDED.id]?.()),
  });
  renderPage(staff("read_only"));

  expect((await screen.findAllByRole("link", { name: LENDER })).length).toBe(2);
  const rows = () =>
    screen
      .getAllByRole("row")
      .slice(1)
      .map((row) =>
        within(row)
          .getAllByRole("cell")
          .map((cell) => cell.textContent ?? ""),
      );
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual([
    "Received Return by",
    "Lender",
    "Association",
    "Home",
    "Questions",
    "Status",
  ]);
  expect(rows()).toEqual([
    ["Mar 10, 2025No day given", LENDER, "Abbott Townhomes", "101", "2", "New"],
    [
      "Mar 10, 2025No day given",
      LENDER,
      "Abbott Townhomes",
      "101",
      "4",
      "To decide",
    ],
  ]);
  // No pane while no questionnaire is open: the list stands alone.
  expect(document.querySelector(".questionnaire-detail")).toBeNull();
  expect(
    screen.queryByText("Choose a questionnaire to see it here."),
  ).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  await waitFor(() => expect(rows()).toHaveLength(4));
  expect(rows().map((row) => row[5])).toEqual([
    "New",
    "To decide",
    "Needs a person",
    "Finalized",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(Array.from(select.options).map((option) => option.text)).toEqual([
    "Not finished",
    "New",
    "To decide",
    "Needs a person",
    "Finalized",
    "All",
  ]);
  await userEvent.selectOptions(select, "Needs a person");
  await waitFor(() => expect(rows()).toHaveLength(1));
  expect(rows()[0]?.[5]).toBe("Needs a person");
  expect(seen()).toEqual([
    "GET /api/lender-questionnaires?limit=50",
    "GET /api/lender-questionnaires?limit=50&cursor=after-two",
    "GET /api/lender-questionnaires?status=needs_person&limit=50",
  ]);

  // Choosing a row shows it beside the list at its own address, and the
  // list keeps its filter.
  const link = screen.getByRole("link", { name: LENDER });
  expect(link.getAttribute("href")).toBe(
    `/questionnaires/${HANDED.id}?status=needs_person`,
  );
  await userEvent.click(link);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  expect(link.getAttribute("aria-current")).toBe("page");
  expect(select.value).toBe("needs_person");
  expect(rows()).toHaveLength(1);
  expect(seen().slice(3)).toEqual([`GET ${LIST_PATH}/${HANDED.id}`]);
});

// The form reads every page of the associations and the chosen one's
// homes, leaves empty lines out, takes a NUL character out, refuses no
// question and 21, calls the command once and shows the new questionnaire.
test("the form takes a questionnaire in for a home of any association", async () => {
  const received = item(9, "new");
  let list = [DRAFTED];
  const { calls, seen } = stub({
    [LIST]: () => json(200, page(list)),
    [ASSOCIATIONS]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-one"
        ? json(200, { items: [SECOND_ASSOCIATION], next_cursor: null })
        : json(200, { items: [ASSOCIATION], next_cursor: "after-one" }),
    [optionsOf(SECOND_ASSOCIATION)]: () =>
      json(200, options([], SECOND_ASSOCIATION)),
    [RECEIVE]: () => {
      list = [{ ...received, question_count: 2 }, DRAFTED];
      return executed({ questionnaire_id: received.id });
    },
    [detailOf(received)]: () =>
      json(
        200,
        detail(received, null, null, {
          association: SECOND_ASSOCIATION,
          unit: SECOND_UNIT,
          questions: ["First question?", "Second question?"],
        }),
      ),
  });
  const accountant = staff("accountant");
  renderPage(accountant);
  // The form waits behind its button: it is pressed, and then the field is
  // there.
  await userEvent.click(
    await screen.findByRole("button", { name: "Add questionnaire" }),
  );
  const association = (await screen.findByLabelText(
    "Association",
  )) as HTMLSelectElement;
  // An association of the second page of GET /api/associations is offered.
  await waitFor(() =>
    expect(Array.from(association.options).map((one) => one.text)).toEqual([
      "Choose an association",
      ASSOCIATION.name,
      SECOND_ASSOCIATION.name,
    ]),
  );
  expect(seen()).toContain("GET /api/associations?limit=200");
  expect(seen()).toContain("GET /api/associations?limit=200&cursor=after-one");
  const home = screen.getByLabelText("Home") as HTMLSelectElement;
  expect(home.disabled).toBe(true);

  // Nothing is sent until every field is filled in.
  const takeIn = screen.getByRole("button", { name: "Add questionnaire" });
  await userEvent.click(takeIn);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Choose an association and a home, and give the lender and the date.",
  );

  // "Home" lists the chosen association's homes.
  await userEvent.selectOptions(association, SECOND_ASSOCIATION.name);
  await waitFor(() =>
    expect(Array.from(home.options).map((one) => one.text)).toEqual([
      "Choose a home",
      "101",
      "102",
    ]),
  );
  await userEvent.selectOptions(home, "102");
  fireEvent.change(screen.getByLabelText("Lender"), {
    target: { value: `  ${LENDER} ` },
  });
  fireEvent.change(screen.getByLabelText("Received"), {
    target: { value: "2025-03-11" },
  });

  // No question, and 21 of them: the page says so and sends nothing.
  const questions = screen.getByLabelText(
    "Questions, one per line",
  ) as HTMLTextAreaElement;
  fireEvent.change(questions, { target: { value: "  \n\n \u0000 \n" } });
  await userEvent.click(takeIn);
  expect(screen.getByRole("alert").textContent).toBe(
    "Give at least one question.",
  );
  const lines = Array.from({ length: 21 }, (_, at) => `Question ${at + 1}?`);
  fireEvent.change(questions, { target: { value: lines.join("\n") } });
  await userEvent.click(takeIn);
  expect(screen.getByRole("alert").textContent).toBe(
    "A questionnaire holds at most 20 questions.",
  );
  fireEvent.change(questions, {
    target: { value: `${"long ".repeat(200)}question?` },
  });
  await userEvent.click(takeIn);
  expect(screen.getByRole("alert").textContent).toBe(
    "A question holds at most 1,000 characters.",
  );
  expect(await sentTo(calls, RECEIVE_PATH)).toEqual([]);

  // Twenty are sent. Here two, between empty lines, one with a NUL
  // character in it: the command is called once, with those two.
  fireEvent.change(questions, {
    target: {
      value: "  First question?  \n\n   \nSecond\u0000 question?\n\u0000\n",
    },
  });
  await userEvent.click(takeIn);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  const sent = await sentTo(calls, RECEIVE_PATH);
  expect(sent.map((one) => one.payload)).toEqual([
    {
      association_id: SECOND_ASSOCIATION.id,
      unit_id: SECOND_UNIT.id,
      lender_name: LENDER,
      received_date: "2025-03-11",
      questions: ["First question?", "Second question?"],
    },
  ]);
  expect(screen.queryByRole("alert")).toBeNull();
  // The new questionnaire is shown beside the list, and is in it.
  expect(texts(1, ".question")).toEqual(["1. First question?"]);
  expect(texts(2, ".question")).toEqual(["2. Second question?"]);
  expect(within(shown()).getByText("Not drafted yet.")).toBeTruthy();
  expect(screen.getAllByRole("row")).toHaveLength(3);
  expect(seen().slice(-3)).toEqual([
    `POST ${RECEIVE_PATH}`,
    "GET /api/lender-questionnaires?limit=50",
    `GET ${LIST_PATH}/${received.id}`,
  ]);
  // The form is closed, and keeps nothing for the next one: opened again
  // it is empty, the association too.
  expect(
    screen.queryByRole("heading", { name: "New questionnaire" }),
  ).toBeNull();
  expect(screen.queryByLabelText("Lender")).toBeNull();
  await userEvent.click(
    screen.getByRole("button", { name: "Add questionnaire" }),
  );
  expect(
    (screen.getByLabelText("Questions, one per line") as HTMLTextAreaElement)
      .value,
  ).toBe("");
  expect((screen.getByLabelText("Lender") as HTMLInputElement).value).toBe("");
  expect(
    (screen.getByLabelText("Association") as HTMLSelectElement).value,
  ).toBe("");
});

// A questionnaire that is sent and gets no answer is not sent again until
// the list has been read again, and then goes out under the key it had; a
// refusal is explained.
test("the form explains a refusal and a call that gets no answer", async () => {
  let answer: () => Response = noAnswer;
  let listFails = true;
  const { calls, seen } = stub({
    [LIST]: () =>
      listFails && seen().some((one) => one.startsWith("POST"))
        ? json(500, { detail: "down" })
        : json(200, page([DRAFTED])),
    [RECEIVE]: () => answer(),
    [detailOf(NEW)]: () => json(200, DETAILS[NEW.id]?.()),
  });
  renderPage(staff("admin"));
  // The form waits behind its button: it is pressed, and then the field is
  // there.
  await userEvent.click(
    await screen.findByRole("button", { name: "Add questionnaire" }),
  );
  const association = (await screen.findByLabelText(
    "Association",
  )) as HTMLSelectElement;
  await waitFor(() => expect(association.options).toHaveLength(2));
  await userEvent.selectOptions(association, ASSOCIATION.name);
  const home = screen.getByLabelText("Home") as HTMLSelectElement;
  await waitFor(() => expect(home.options).toHaveLength(3));
  await userEvent.selectOptions(home, "101");
  fireEvent.change(screen.getByLabelText("Lender"), {
    target: { value: LENDER },
  });
  fireEvent.change(screen.getByLabelText("Received"), {
    target: { value: "2025-03-10" },
  });
  fireEvent.change(screen.getByLabelText("Questions, one per line"), {
    target: { value: "One?" },
  });
  const takeIn = screen.getByRole("button", {
    name: "Add questionnaire",
  }) as HTMLButtonElement;

  // No answer, and the list cannot be read: nothing more is sent.
  await userEvent.click(takeIn);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The list could not be refreshed.Refresh the list",
  );
  expect(takeIn.disabled).toBe(true);
  // Once the list has been read again, the same questionnaire can be sent,
  // and goes out under the key it had.
  listFails = false;
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "The result is not known. The list has been refreshed.",
    ),
  );
  expect(takeIn.disabled).toBe(false);
  expect(await sentTo(calls, RECEIVE_PATH)).toHaveLength(1);

  const refusals: [number, string, string][] = [
    [403, "forbidden", "Your role cannot do this."],
    [409, "wrong_association", NOT_SAVED],
    [422, "validation_error", NOT_SAVED],
    [500, "wrong_association", NOT_SAVED],
  ];
  for (const [status, code, text] of refusals) {
    answer = () => refusal(status, code);
    await userEvent.click(takeIn);
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent, `${status} ${code}`).toBe(
        text,
      ),
    );
    expect(takeIn.disabled).toBe(false);
  }
  answer = () => executed({ questionnaire_id: NEW.id });
  await userEvent.click(takeIn);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  const keys = (await sentTo(calls, RECEIVE_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(keys).toHaveLength(6);
  expect(new Set(keys).size).toBe(1);
});

// The detail of a draft: the head, each question with its number, and
// under it the label in words, the answer, the value and the sources.
test("shows a draft's answers with their labels, values and sources", async () => {
  const answers = draftAnswers();
  answers[1] = {
    ...(answers[1] as DraftAnswer),
    sources: [{ ...PETS, replaced: true }, LEASES, LEASES],
  };
  stub({
    [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draftOf(answers))),
  });
  for (const role of ["read_only", "manager"] as const) {
    const view = await open(staff(role), DRAFTED);
    const head = shown().querySelector(".questionnaire-head");
    expect(
      Array.from(head?.querySelectorAll("dt, dd") ?? []).map(
        (element) => element.textContent,
      ),
    ).toEqual([
      "Association",
      "Abbott Townhomes",
      "Home",
      "101",
      "Received",
      "Mar 10, 2025",
      "Status",
      "To decide",
    ]);
    expect(
      within(shown()).getByText("Figures as of Feb 28, 2025"),
    ).toBeTruthy();
    expect(
      Array.from(shown().querySelectorAll(".question")).map(
        (element) => element.textContent,
      ),
    ).toEqual(QUESTIONS.map((question, at) => `${at + 1}. ${question}`));

    const parts = ".answer-label, .answer-sentence, .answer-value";
    expect(texts(1, parts), role).toEqual([
      "Supported",
      "The reserve account held 831682.94 dollars.",
      "Value: 831682.94",
    ]);
    // A figure is shown as its text and its value.
    expect(texts(1, ".answer-sources li")).toEqual([
      "Cash in the reserve bank account: 831682.94",
    ]);
    // A value of `none` reads "No rule in the documents".
    expect(texts(2, parts)).toEqual([
      "Supported",
      "The documents set no limit on pets.",
      "Value: No rule in the documents",
    ]);
    // A section is a link to it on the documents page, with "Replaced"
    // before a replaced one, and a source cited twice is listed once.
    expect(texts(2, ".answer-sources li")).toEqual([
      "Source replaced Rules of Abbott Townhomes, 7.2 Pets: Number",
      "Rules of Abbott Townhomes, 8.1 Leasing: Minimum Term",
    ]);
    const links = within(answerItem(2)).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual([
      `/associations/${ASSOCIATION.id}/documents/${DOCUMENT_ID}#s-7.2`,
      `/associations/${ASSOCIATION.id}/documents/${DOCUMENT_ID}#s-8.1`,
    ]);
    expect(links[0]?.textContent).toBe(
      "Rules of Abbott Townhomes, 7.2 Pets: Number",
    );
    expect(texts(3, parts)).toEqual([
      "Needs confirmation",
      "229 homes are occupied by their owners.",
      "Value: 229",
    ]);
    expect(texts(3, ".answer-sources li")).toEqual([
      "Homes occupied by their owners: 229",
    ]);
    // An answer that was not found has neither a value nor a source.
    expect(texts(4, parts)).toEqual([
      "Not found",
      "Nothing given answers this question.",
    ]);
    expect(texts(4, ".answer-sources li")).toEqual([]);
    expect(within(shown()).queryByText("Changed since the draft")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    view.unmount();
    queryClient.clear();
  }
});

// A question the draft could not answer shows the placeholder's sentence
// and the rule in place of a label, and keeps the draft from being
// finalized as it is until a person has answered it.
test("an unusable answer is shown with its rule and must be answered", async () => {
  const answers = draftAnswers();
  answers[1] = {
    question: 2,
    label: "not_found",
    answer: PLACEHOLDER,
    value: null,
    sources: [],
  };
  const draft = draftOf(answers, {
    unusable: [{ question: 2, rule: "uncited_value" }],
  });
  const { calls } = stub({
    [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draft)),
    [FINALIZE]: () => refusal(409, "placeholder_left"),
  });
  // To a person who can change nothing: the sentence and the rule, and no
  // label.
  let view = await open(staff("accountant"), DRAFTED);
  expect(texts(2, ".unusable")).toEqual([
    `${PLACEHOLDER} It gave a value and no source.`,
  ]);
  expect(texts(2, ".answer-label, .answer-sentence, .answer-value")).toEqual(
    [],
  );
  expect(detailButtons()).toEqual([]);
  view.unmount();
  queryClient.clear();

  // To a manager: the same, with an answer to fill in, and no "Finalize as
  // drafted".
  view = await open(staff("manager"), DRAFTED);
  expect(texts(2, ".unusable")).toEqual([
    `${PLACEHOLDER} It gave a value and no source.`,
  ]);
  expect(texts(2, ".answer-label")).toEqual([]);
  expect(detailButtons()).toEqual([
    "Change",
    "Change",
    "Change",
    "Finalize with changes",
  ]);
  expect((field(2, "Answer") as HTMLTextAreaElement).value).toBe("");
  expect(button("Finalize with changes").disabled).toBe(true);
  // The placeholder's own sentence is no answer.
  type(2, "Answer", ` ${PLACEHOLDER} `);
  expect(button("Finalize with changes").disabled).toBe(true);
  type(2, "Answer", "The rules do not say.");
  expect(button("Finalize with changes").disabled).toBe(false);
  await userEvent.click(button("Finalize with changes"));
  // A refusal of `placeholder_left` is explained.
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Answer every question the draft could not.",
  );
  const [finalize] = await sentTo(calls, FINALIZE_PATH);
  expect(answersOf(finalize)[1]).toEqual({
    question: 2,
    label: "not_found",
    answer: "The rules do not say.",
    value: null,
    sources: [],
  });
  // A rule the page has no words for is shown as it is.
  view.unmount();
  queryClient.clear();
  stub({
    [detailOf(DRAFTED)]: () =>
      json(
        200,
        detail(
          DRAFTED,
          draftOf(answers, { unusable: [{ question: 2, rule: "a_new_rule" }] }),
        ),
      ),
  });
  await open(staff("read_only"), DRAFTED);
  expect(texts(2, ".unusable-rule")).toEqual(["a_new_rule"]);
});

// A draft with a source that is now replaced, and one with a figure that
// has changed: no "Finalize as drafted", and "Finalize with changes" only
// once that answer is changed, which is then sent without that source.
test("an answer that cites a replaced section or a changed figure must be changed", async () => {
  const cases: [number, DraftAnswer["sources"], string, string[]][] = [
    [
      2,
      [{ ...PETS, replaced: true }, LEASES],
      "Source replaced Rules of Abbott Townhomes, 7.2 Pets: Number",
      ["Rules of Abbott Townhomes, 8.1 Leasing: Minimum Term"],
    ],
    [
      1,
      [{ ...RESERVE, changed: true }, OCCUPIED],
      "Cash in the reserve bank account: 831682.94 Changed since the draft",
      ["Homes occupied by their owners: 229"],
    ],
  ];
  for (const [number, sources, markedText, others] of cases) {
    const answers = draftAnswers();
    const index = number - 1;
    answers[index] = { ...(answers[index] as DraftAnswer), sources };
    const { calls } = stub({
      [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draftOf(answers))),
      [FINALIZE]: () => executed({ answer_sheet_id: PROPOSAL_ID }),
      [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
    });
    const view = await open(staff("admin"), DRAFTED);
    expect(texts(number, ".answer-sources li")).toEqual([
      markedText,
      ...others,
    ]);
    expect(within(shown()).queryByText("Finalize as drafted")).toBeNull();
    expect(button("Finalize with changes").disabled).toBe(true);
    // Changing another answer is not enough.
    await change(4);
    type(4, "Answer", "Nothing on file answers this.");
    expect(button("Finalize with changes").disabled).toBe(true);
    await change(number);
    type(number, "Answer", "Checked by hand against the records.");
    expect(button("Finalize with changes").disabled).toBe(false);
    await userEvent.click(button("Finalize with changes"));
    await waitFor(async () =>
      expect(await sentTo(calls, REJECT_PATH)).toHaveLength(1),
    );
    const [finalize] = await sentTo(calls, FINALIZE_PATH);
    const sentAnswers = answersOf(finalize);
    // That answer goes without the source that no longer holds, and with
    // its other one; the answers that were not touched keep theirs.
    const kept = sources[1] as DraftAnswer["sources"][number];
    expect(sentAnswers[index]).toEqual({
      ...sent({ ...(answers[index] as DraftAnswer), sources: [kept] }),
      answer: "Checked by hand against the records.",
    });
    const other = number === 1 ? 2 : 0;
    expect(sentAnswers[other]).toEqual(sent(answers[other] as DraftAnswer));
    expect(sentAnswers[3]).toEqual({
      ...sent(answers[3] as DraftAnswer),
      answer: "Nothing on file answers this.",
    });
    view.unmount();
    queryClient.clear();
  }
});

// A document recorded after the draft: the page says so, offers no
// "Finalize as drafted", and lets "Finalize with changes" be pressed with
// nothing changed once the box is ticked.
test("a document recorded since the draft must be checked against", async () => {
  const draft = draftOf(draftAnswers(), { documents_recorded_since: true });
  const { calls } = stub({
    [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draft)),
    [FINALIZE]: () => executed({ answer_sheet_id: PROPOSAL_ID }),
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
  });
  // A person who cannot finalize is told, and has no box to tick.
  let view = await open(staff("accountant"), DRAFTED);
  expect(within(shown()).getByText(RECORDED_SINCE)).toBeTruthy();
  expect(screen.queryByRole("checkbox")).toBeNull();
  view.unmount();
  queryClient.clear();

  view = await open(staff("manager"), DRAFTED);
  expect(within(shown()).getByText(RECORDED_SINCE)).toBeTruthy();
  // It is said, not raised as a refusal.
  expect(screen.queryByRole("alert")).toBeNull();
  expect(within(shown()).queryByText("Finalize as drafted")).toBeNull();
  expect(button("Finalize with changes").disabled).toBe(true);
  const box = screen.getByLabelText(
    "I have checked the answers against it",
  ) as HTMLInputElement;
  expect(box.checked).toBe(false);
  // A change alone does not stand in for the tick.
  await change(4);
  type(4, "Answer", "Nothing on file answers this.");
  expect(button("Finalize with changes").disabled).toBe(true);
  await userEvent.click(
    within(answerItem(4)).getByRole("button", { name: "Undo" }),
  );
  await userEvent.click(box);
  expect(button("Finalize with changes").disabled).toBe(false);
  await userEvent.click(box);
  expect(button("Finalize with changes").disabled).toBe(true);
  await userEvent.click(box);
  await userEvent.click(button("Finalize with changes"));
  await waitFor(async () =>
    expect(await sentTo(calls, REJECT_PATH)).toHaveLength(1),
  );
  // Nothing was changed: the draft's answers go as they are.
  expect(
    (await sentTo(calls, FINALIZE_PATH)).map((one) => one.payload),
  ).toEqual([
    {
      questionnaire_id: DRAFTED.id,
      as_of: "2025-02",
      answers: draftAnswers().map(sent),
    },
  ]);
  expect(await sentTo(calls, APPROVE_PATH)).toEqual([]);
});

// "Finalize as drafted" shows only while nothing is changed, and calls
// approve_proposal and nothing else.
test("a draft that is not changed is finalized by approving its proposal", async () => {
  let current = detail(DRAFTED, draftOf(draftAnswers()));
  const { calls, seen } = stub({
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current.status }])),
    [detailOf(DRAFTED)]: () => json(200, current),
    [APPROVE]: () => {
      current = detail(
        { ...DRAFTED, status: "finalized" },
        draftOf(draftAnswers()),
        sheetOf(draftAnswers(), {
          type: "staff",
          id: ADMIN.id,
          label: ADMIN.email,
        }),
      );
      return executed({ proposal_id: PROPOSAL_ID });
    },
  });
  await open(ADMIN, DRAFTED);
  const offered = () => detailButtons().at(-1);
  expect(offered()).toBe("Finalize as drafted");
  expect(button("Finalize as drafted").disabled).toBe(false);

  // A changed sentence, label or value each makes it "Finalize with
  // changes"; put back, or undone, it is "Finalize as drafted" again.
  await change(1);
  expect(offered()).toBe("Finalize as drafted");
  const before = (field(1, "Answer") as HTMLTextAreaElement).value;
  type(1, "Answer", `${before} As of the month's last day.`);
  expect(offered()).toBe("Finalize with changes");
  expect(within(shown()).queryByText("Finalize as drafted")).toBeNull();
  // White space around a text is not a change: it is not sent.
  type(1, "Answer", `  ${before}  `);
  expect(offered()).toBe("Finalize as drafted");
  type(1, "Value", "831682.95");
  expect(offered()).toBe("Finalize with changes");
  await userEvent.click(
    within(answerItem(1)).getByRole("button", { name: "Undo" }),
  );
  expect(offered()).toBe("Finalize as drafted");
  expect(texts(1, ".value")).toEqual(["831682.94"]);
  await change(3);
  await choose(3, "Supported");
  expect(offered()).toBe("Finalize with changes");
  await choose(3, "Needs confirmation");
  expect(offered()).toBe("Finalize as drafted");

  await userEvent.click(button("Finalize as drafted"));
  expect(
    await screen.findByText(`Finalized Nov 27, 2026 by ${ADMIN.email}`),
  ).toBeTruthy();
  const approvals = await sentTo(calls, APPROVE_PATH);
  expect(approvals.map((one) => one.payload)).toEqual([
    { proposal_id: PROPOSAL_ID },
  ]);
  expect(seen().filter((one) => one.startsWith("POST"))).toEqual([
    `POST ${APPROVE_PATH}`,
  ]);
  expect(detailButtons()).toEqual(["Print", RECORD_SENT]);
});

// What a changed answer is sent with: one changed to "Not found" loses its
// value and its sources, and any other keeps the draft's sources.
test("an answer changed to Not found loses its value and its sources", async () => {
  const { calls } = stub({
    [detailOf(DRAFTED)]: () =>
      json(200, detail(DRAFTED, draftOf(draftAnswers()))),
    [FINALIZE]: () => executed({ answer_sheet_id: PROPOSAL_ID }),
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
  });
  await open(staff("manager"), DRAFTED);
  await change(1);
  await choose(1, "Not found");
  // A "Not found" answer has no value to give and shows no source.
  const value = field(1, "Value") as HTMLInputElement;
  expect([value.disabled, value.value]).toEqual([true, ""]);
  expect(texts(1, ".answer-sources li")).toEqual([]);
  type(1, "Answer", "The records do not say.");
  // A label alone is changed on the third answer: it keeps its source.
  await change(3);
  await choose(3, "Supported");
  expect(texts(3, ".answer-sources li")).toEqual([
    "Homes occupied by their owners: 229",
  ]);
  // An answer that was not found is given a label and no value: not yet.
  await change(4);
  await choose(4, "Needs confirmation");
  type(4, "Answer", "None known to management.");
  expect(button("Finalize with changes").disabled).toBe(true);
  type(4, "Value", "none");
  // A value of `none` is sent as it is, and the page says how it reads.
  expect(texts(4, ".value-reading")).toEqual([
    "Reads: No rule in the documents",
  ]);
  expect(button("Finalize with changes").disabled).toBe(false);
  await userEvent.click(button("Finalize with changes"));
  await waitFor(async () =>
    expect(await sentTo(calls, REJECT_PATH)).toHaveLength(1),
  );
  const [finalize] = await sentTo(calls, FINALIZE_PATH);
  const drafted = draftAnswers();
  expect(finalize?.payload.answers).toEqual([
    {
      question: 1,
      label: "not_found",
      answer: "The records do not say.",
      value: null,
      sources: [],
    },
    sent(drafted[1] as DraftAnswer),
    { ...sent(drafted[2] as DraftAnswer), label: "supported" },
    {
      question: 4,
      label: "needs_confirmation",
      answer: "None known to management.",
      value: "none",
      sources: [],
    },
  ]);
});

// A call that gets no answer: the result is not known, the questionnaire
// is read again once, and nothing more is sent until it has been.
test("a call that gets no answer is followed by one read and nothing else", async () => {
  let reads: () => Response = () =>
    json(200, detail(DRAFTED, draftOf(draftAnswers())));
  let answers: () => Response = noAnswer;
  const { calls, seen } = stub({
    [detailOf(DRAFTED)]: () => reads(),
    [FINALIZE]: () => answers(),
    [APPROVE]: () => answers(),
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
  });
  await open(staff("manager"), DRAFTED);
  const read = `GET ${LIST_PATH}/${DRAFTED.id}`;

  // "Finalize as drafted" with no answer: one read, and no other request.
  let before = seen().length;
  await userEvent.click(button("Finalize as drafted"));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The questionnaire has been fetched again.",
  );
  expect(seen().slice(before)).toEqual([`POST ${APPROVE_PATH}`, read]);
  await waitFor(() =>
    expect(button("Finalize as drafted").disabled).toBe(false),
  );

  // "Finalize with changes" with no answer: one read, and the proposal is
  // not rejected. With the read failing too, nothing can be sent.
  await change(4);
  type(4, "Answer", "Nothing on file answers this.");
  reads = () => json(500, { detail: "down" });
  before = seen().length;
  await userEvent.click(button("Finalize with changes"));
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "The result is not known. The questionnaire could not be fetched again.Fetch the questionnaire again",
    ),
  );
  expect(seen().slice(before)).toEqual([`POST ${FINALIZE_PATH}`, read]);
  expect(button("Finalize with changes").disabled).toBe(true);
  expect(await sentTo(calls, REJECT_PATH)).toEqual([]);

  // Once it has been read again, the same answers can be sent, and go out
  // under the key they had; what the person typed is still there.
  reads = () => json(200, detail(DRAFTED, draftOf(draftAnswers())));
  before = seen().length;
  await userEvent.click(button("Fetch the questionnaire again"));
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(
      "The result is not known. The questionnaire has been fetched again.",
    ),
  );
  expect(seen().slice(before)).toEqual([read]);
  expect((field(4, "Answer") as HTMLTextAreaElement).value).toBe(
    "Nothing on file answers this.",
  );
  await waitFor(() =>
    expect(button("Finalize with changes").disabled).toBe(false),
  );
  answers = () => executed({ answer_sheet_id: PROPOSAL_ID });
  await userEvent.click(button("Finalize with changes"));
  await waitFor(async () =>
    expect(await sentTo(calls, REJECT_PATH)).toHaveLength(1),
  );
  const keys = (await sentTo(calls, FINALIZE_PATH)).map(
    (one) => one.idempotency_key,
  );
  expect(keys).toHaveLength(2);
  expect(new Set(keys).size).toBe(1);
  // The approval, the finalizing and the rejection each have their own.
  const others = [
    ...(await sentTo(calls, APPROVE_PATH)),
    ...(await sentTo(calls, REJECT_PATH)),
  ].map((one) => one.idempotency_key);
  expect(new Set([...keys, ...others]).size).toBe(3);
});

// After a refusal of `replaced_source` or `figure_changed` the page reads
// the questionnaire again, so that the section or the figure is marked,
// and what the person typed stays.
test("a refusal of a source is followed by a read that marks it", async () => {
  const cases: [string, string, number, DraftAnswer["sources"], string][] = [
    [
      "replaced_source",
      "A cited section has been replaced. Change that answer.",
      2,
      [{ ...PETS, replaced: true }],
      "Source replaced Rules of Abbott Townhomes, 7.2 Pets: Number",
    ],
    [
      "figure_changed",
      "A figure has changed since the draft. Change that answer.",
      1,
      [{ ...RESERVE, changed: true }],
      "Cash in the reserve bank account: 831682.94 Changed since the draft",
    ],
  ];
  for (const [code, text, number, sources, markedText] of cases) {
    let answers = draftAnswers();
    const refuse = () => {
      // By now the section is replaced, or the figure has changed.
      answers = draftAnswers();
      const index = number - 1;
      answers[index] = { ...(answers[index] as DraftAnswer), sources };
      return refusal(409, code);
    };
    const { calls, seen } = stub({
      [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draftOf(answers))),
      [APPROVE]: refuse,
      [FINALIZE]: refuse,
    });
    const view = await open(staff("manager"), DRAFTED);
    // As drafted: the approval is refused, the questionnaire is read again
    // and the source is marked.
    await userEvent.click(button("Finalize as drafted"));
    expect((await screen.findByRole("alert")).textContent).toBe(text);
    await waitFor(() =>
      expect(texts(number, ".answer-sources li")).toEqual([markedText]),
    );
    expect(seen().slice(-2)).toEqual([
      `POST ${APPROVE_PATH}`,
      `GET ${LIST_PATH}/${DRAFTED.id}`,
    ]);
    expect(within(shown()).queryByText("Finalize as drafted")).toBeNull();
    expect(button("Finalize with changes").disabled).toBe(true);
    view.unmount();
    queryClient.clear();

    // With changes: the same, and the typed answer is still in its field.
    answers = draftAnswers();
    const again = await open(staff("manager"), DRAFTED);
    await change(4);
    type(4, "Answer", "Nothing on file answers this.");
    await userEvent.click(button("Finalize with changes"));
    expect((await screen.findByRole("alert")).textContent).toBe(text);
    await waitFor(() =>
      expect(texts(number, ".answer-sources li")).toEqual([markedText]),
    );
    expect((field(4, "Answer") as HTMLTextAreaElement).value).toBe(
      "Nothing on file answers this.",
    );
    expect(button("Finalize with changes").disabled).toBe(true);
    expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
    again.unmount();
    queryClient.clear();
  }
});

// A proposal left over after "Finalize with changes", approved later on a
// page that still showed the draft: the page says that the questionnaire
// is already finalized, and shows it so.
test("approving a left-over proposal shows the questionnaire is finalized", async () => {
  let current = detail(DRAFTED, draftOf(draftAnswers()));
  const { seen } = stub({
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current.status }])),
    [detailOf(DRAFTED)]: () => json(200, current),
    [APPROVE]: () => {
      current = detail(
        { ...DRAFTED, status: "finalized" },
        draftOf(draftAnswers()),
        sheetOf(draftAnswers()),
      );
      return refusal(409, "already_finalized");
    },
  });
  await open(staff("admin"), DRAFTED);
  await userEvent.click(button("Finalize as drafted"));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "This questionnaire is already finalized.",
  );
  await waitFor(() => expect(detailButtons()).toEqual(["Print", RECORD_SENT]));
  expect(
    within(shown()).getByText(
      `Finalized Nov 27, 2026 by ${staff("manager").email}`,
    ),
  ).toBeTruthy();
  // The list is read again as well, since the status is another now.
  await waitFor(() =>
    expect(seen().slice(-3)).toEqual([
      `POST ${APPROVE_PATH}`,
      `GET ${LIST_PATH}/${DRAFTED.id}`,
      "GET /api/lender-questionnaires?limit=50",
    ]),
  );
  await waitFor(() =>
    expect(
      within(screen.getAllByRole("row")[1] as HTMLElement).getAllByRole(
        "cell",
      )[5]?.textContent,
    ).toBe("Finalized"),
  );
});

// "Not drafted yet.", the draft's reason and "The draft was set aside." in
// their three cases; the last starts from the draft's answers, with the
// draft's month and no choice of another.
test("says why a questionnaire has no draft to finalize, and what to start from", async () => {
  const answers = draftAnswers();
  answers[0] = {
    ...(answers[0] as DraftAnswer),
    sources: [{ ...RESERVE, changed: true }, OCCUPIED],
  };
  const { calls, seen } = stub({
    [detailOf(NEW)]: () => json(200, DETAILS[NEW.id]?.()),
    [detailOf(HANDED)]: () => json(200, DETAILS[HANDED.id]?.()),
    [detailOf(SET_ASIDE)]: () =>
      json(200, detail(SET_ASIDE, draftOf(answers, {}, "rejected"))),
    [FINALIZE]: () => executed({ answer_sheet_id: PROPOSAL_ID }),
  });
  const said = () =>
    Array.from(shown().querySelectorAll(":scope > p")).map(
      (element) => element.textContent,
    );

  // New: empty answers, each "Not found" to start with, and a month to
  // choose.
  let view = await open(staff("manager"), NEW);
  await screen.findByLabelText("Figures as of");
  expect(said()).toEqual(["Not drafted yet."]);
  for (const number of [1, 2, 3, 4]) {
    expect(
      [
        field(number, "Label").value,
        field(number, "Answer").value,
        field(number, "Value").value,
      ],
      `question ${number}`,
    ).toEqual(["not_found", "", ""]);
  }
  expect(detailButtons()).toEqual(["Finalize"]);
  view.unmount();
  queryClient.clear();

  // Needs a person: the draft's reason, and the same.
  view = await open(staff("admin"), HANDED);
  await screen.findByLabelText("Figures as of");
  expect(said()).toEqual(["Needs a person: the model declined to answer"]);
  expect(field(1, "Label").value).toBe("not_found");
  expect(detailButtons()).toEqual(["Finalize"]);
  view.unmount();
  queryClient.clear();

  // Set aside: the draft's answers, the draft's month and no other.
  const before = seen().length;
  view = await open(staff("manager"), SET_ASIDE);
  expect(said()).toEqual([
    "The draft was set aside.",
    "Figures as of Feb 28, 2025",
  ]);
  expect(screen.queryByLabelText("Figures as of")).toBeNull();
  expect(seen().slice(before)).not.toContain(optionsOf());
  expect(seen().slice(0, before)).toContain(optionsOf());
  expect(texts(3, ".answer-label, .answer-sentence, .value")).toEqual([
    "Needs confirmation",
    "229 homes are occupied by their owners.",
    "229",
  ]);
  // The three rules of a draft hold: a changed figure is marked, that
  // answer must be changed, and it is sent without that source.
  expect(texts(1, ".answer-sources li")).toEqual([
    "Cash in the reserve bank account: 831682.94 Changed since the draft",
    "Homes occupied by their owners: 229",
  ]);
  expect(button("Finalize").disabled).toBe(true);
  await change(1);
  type(1, "Value", "831700.00");
  expect(button("Finalize").disabled).toBe(false);
  await userEvent.click(button("Finalize"));
  await waitFor(async () =>
    expect(await sentTo(calls, FINALIZE_PATH)).toHaveLength(1),
  );
  const [finalize] = await sentTo(calls, FINALIZE_PATH);
  expect(finalize?.payload).toEqual({
    questionnaire_id: SET_ASIDE.id,
    as_of: "2025-02",
    answers: [
      {
        ...sent({ ...(answers[0] as DraftAnswer), sources: [OCCUPIED] }),
        value: "831700.00",
      },
      ...answers.slice(1).map(sent),
    ],
  });
  // The proposal was rejected long ago: nothing is sent for it.
  expect(seen().filter((one) => one.startsWith("POST"))).toEqual([
    `POST ${FINALIZE_PATH}`,
  ]);
});

// By hand: the newest closed month is chosen, "Finalize" cannot be pressed
// while an answer has an empty sentence, the placeholder's sentence or a
// label with no value, and an association with no closed month has
// nothing to fill in.
test("answers written by hand are finalized for a closed month", async () => {
  const two = { ...NEW, question_count: 2 };
  const { calls } = stub({
    [detailOf(NEW)]: () => json(200, detail(two)),
    [FINALIZE]: () => executed({ answer_sheet_id: PROPOSAL_ID }),
  });
  let view = await open(staff("admin"), NEW);
  const months = (await screen.findByLabelText(
    "Figures as of",
  )) as HTMLSelectElement;
  expect(
    Array.from(months.options).map((one) => [one.value, one.text]),
  ).toEqual([
    ["2025-02", "Feb 28, 2025"],
    ["2025-01", "Jan 31, 2025"],
  ]);
  expect(months.value).toBe("2025-02");

  const finalize = button("Finalize");
  expect(finalize.disabled).toBe(true);
  type(1, "Answer", "The project has 272 units.");
  // The second answer is still empty.
  expect(finalize.disabled).toBe(true);
  type(2, "Answer", "   ");
  expect(finalize.disabled).toBe(true);
  type(2, "Answer", PLACEHOLDER);
  expect(finalize.disabled).toBe(true);
  type(2, "Answer", "Nothing on file answers this question.");
  expect(finalize.disabled).toBe(false);
  // A label other than "Not found" needs a value.
  await choose(1, "Supported");
  expect(finalize.disabled).toBe(true);
  type(1, "Value", "  ");
  expect(finalize.disabled).toBe(true);
  type(1, "Value", " 272 ");
  expect(finalize.disabled).toBe(false);
  expect(detailButtons()).toEqual(["Finalize"]);

  await userEvent.selectOptions(months, "Jan 31, 2025");
  await userEvent.click(finalize);
  await waitFor(async () =>
    expect(await sentTo(calls, FINALIZE_PATH)).toHaveLength(1),
  );
  const [first] = await sentTo(calls, FINALIZE_PATH);
  expect(first?.payload).toEqual({
    questionnaire_id: NEW.id,
    as_of: "2025-01",
    answers: [
      {
        question: 1,
        label: "supported",
        answer: "The project has 272 units.",
        value: "272",
        sources: [],
      },
      {
        question: 2,
        label: "not_found",
        answer: "Nothing on file answers this question.",
        value: null,
        sources: [],
      },
    ],
  });
  view.unmount();
  queryClient.clear();

  // No closed month: the page says so, and offers no answer to fill in.
  stub({
    [detailOf(NEW)]: () => json(200, detail(two)),
    [optionsOf()]: () => json(200, options([])),
  });
  view = await open(staff("manager"), NEW);
  expect(
    await within(shown()).findByText(
      "This association has no closed month yet, so nothing can be finalized.",
    ),
  ).toBeTruthy();
  expect(within(shown()).getByText("Not drafted yet.")).toBeTruthy();
  expect(texts(1, ".question")).toEqual([`1. ${QUESTIONS[0]}`]);
  expect(
    shown().querySelectorAll("button, select, textarea, input"),
  ).toHaveLength(0);
});

// A finalized questionnaire shows "Finalized" with the UTC day and by
// whom, takes no change, and has a "Print" button.
test("a finalized questionnaire takes no change and prints", async () => {
  const print = vi.fn();
  vi.stubGlobal("print", print);
  const answers = draftAnswers();
  stub({
    [detailOf(FINALIZED)]: () =>
      json(
        200,
        detail(
          FINALIZED,
          // The draft's proposal can still be pending: nothing is offered
          // for it.
          draftOf(answers, { documents_recorded_since: true }),
          sheetOf(answers),
        ),
      ),
  });
  for (const role of ROLES) {
    const view = await open(staff(role), FINALIZED);
    const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
    // The sheet holds the lender, the home, the date, who finalized it and
    // when, the month, and every question with its answer.
    expect(within(sheet).getByRole("heading", { name: LENDER })).toBeTruthy();
    expect(
      Array.from(sheet.querySelectorAll("dd")).map(
        (element) => element.textContent,
      ),
    ).toEqual(["Abbott Townhomes", "101", "Mar 10, 2025", "Finalized"]);
    expect(
      within(sheet).getByText(
        `Finalized Nov 27, 2026 by ${staff("manager").email}`,
      ),
    ).toBeTruthy();
    expect(within(sheet).getByText("Figures as of Feb 28, 2025")).toBeTruthy();
    expect(sheet.querySelectorAll(".answer")).toHaveLength(4);
    expect(texts(2, ".answer-label, .answer-sentence, .answer-value")).toEqual([
      "Supported",
      "The documents set no limit on pets.",
      "Value: No rule in the documents",
    ]);
    expect(texts(2, ".answer-sources li")).toEqual([
      "Rules of Abbott Townhomes, 7.2 Pets: Number",
    ]);
    // Nothing can be changed, by any role: the buttons are "Print" and,
    // for an admin and a manager, the one that records that the sheet was
    // sent, and both are outside the sheet.
    expect(detailButtons(), role).toEqual(
      role === "admin" || role === "manager"
        ? ["Print", RECORD_SENT]
        : ["Print"],
    );
    expect(sheet.querySelector("button")).toBeNull();
    expect(shown().querySelectorAll("select, textarea, input")).toHaveLength(0);
    expect(within(shown()).queryByText(RECORDED_SINCE)).toBeNull();
    expect(print).not.toHaveBeenCalled();
    await userEvent.click(button("Print"));
    expect(print).toHaveBeenCalledTimes(1);
    print.mockClear();
    view.unmount();
    queryClient.clear();
  }

  // A sheet finalized by the system has no email to show.
  stub({
    [detailOf(FINALIZED)]: () =>
      json(
        200,
        detail(
          FINALIZED,
          null,
          sheetOf(answers, { type: "system", id: null, label: null }),
        ),
      ),
  });
  await open(staff("read_only"), FINALIZED);
  expect(
    within(shown()).getByText("Finalized Nov 27, 2026 by the system"),
  ).toBeTruthy();
});

// Each refusal is explained, for the command and for the approval alike,
// and an unknown questionnaire is said to be none.
test("each refusal has its message", async () => {
  const refusals: [number, string, string][] = [
    [409, "already_finalized", "This questionnaire is already finalized."],
    [409, "period_open", "That month is not closed."],
    [409, "placeholder_left", "Answer every question the draft could not."],
    [
      409,
      "replaced_source",
      "A cited section has been replaced. Change that answer.",
    ],
    [
      409,
      "figure_changed",
      "A figure has changed since the draft. Change that answer.",
    ],
    [403, "forbidden", "Your role cannot do this."],
    [409, "answers_do_not_fit", NOT_SAVED],
    [409, "unknown_source", NOT_SAVED],
    [409, "no_period", NOT_SAVED],
    [409, "proposal_not_pending", NOT_SAVED],
    [404, "not_found", NOT_SAVED],
    [422, "period_open", NOT_SAVED],
    [500, "already_finalized", NOT_SAVED],
  ];
  for (const [status, code, text] of refusals) {
    for (const how of ["as drafted", "with changes"] as const) {
      const { calls } = stub({
        [detailOf(DRAFTED)]: () =>
          json(200, detail(DRAFTED, draftOf(draftAnswers()))),
        [APPROVE]: () => refusal(status, code),
        [FINALIZE]: () => refusal(status, code),
      });
      const view = await open(staff("manager"), DRAFTED);
      if (how === "with changes") {
        await change(4);
        type(4, "Answer", "Nothing on file answers this.");
      }
      await userEvent.click(button(`Finalize ${how}`));
      const alert = await screen.findByRole("alert");
      expect(alert.textContent, `${how} ${status} ${code}`).toBe(text);
      // One command was sent, and a refused finalizing rejects nothing.
      const path = how === "as drafted" ? APPROVE_PATH : FINALIZE_PATH;
      expect(await sentTo(calls, path)).toHaveLength(1);
      expect(await sentTo(calls, REJECT_PATH)).toEqual([]);
      await waitFor(() =>
        expect(button(`Finalize ${how}`).disabled).toBe(false),
      );
      view.unmount();
      queryClient.clear();
    }
  }

  // An id that is no questionnaire's, and a questionnaire that cannot be
  // read.
  stub({
    [detailOf(NEW)]: () => json(404, { detail: "Not found" }),
    [detailOf(HANDED)]: () => json(500, { detail: "down" }),
  });
  let view = renderPage(staff("manager"), `/questionnaires/${NEW.id}`);
  expect(await screen.findByText("No such questionnaire.")).toBeTruthy();
  view.unmount();
  queryClient.clear();
  view = renderPage(staff("manager"), `/questionnaires/${HANDED.id}`);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not load the questionnaire. Try again",
  );
});

// protects=the page has the look of the others: a state is a pill of the look's colours only where an element holds nothing else, the list's table stands in a card that scrolls sideways, and the button that finalizes is the one that acts;
// fails_when=a status, a label or a mark has no pill or another colour, a state inside a sentence is a pill, the table stands outside `div.table-card`, or a button other than the one that finalizes is filled;
// no_claim=the classes alone: the colours are the style sheet's, read by styles.test.ts, and how the page looks is judged from the photographs.
test("the page's states are pills, and its table stands in a card", async () => {
  const answers = draftAnswers();
  answers[0] = {
    ...(answers[0] as DraftAnswer),
    sources: [{ ...RESERVE, changed: true }],
  };
  answers[1] = {
    ...(answers[1] as DraftAnswer),
    sources: [{ ...PETS, replaced: true }],
  };
  stub({
    [detailOf(DRAFTED)]: () => json(200, detail(DRAFTED, draftOf(answers))),
    [detailOf(HANDED)]: () => json(200, DETAILS[HANDED.id]?.()),
    [detailOf(FINALIZED)]: () => json(200, DETAILS[FINALIZED.id]?.()),
  });
  let view = await open(staff("manager"), DRAFTED);

  // The list: one table, in a card, and each status a pill that is all
  // its cell holds.
  const table = screen.getByRole("table");
  expect(table.parentElement?.tagName).toBe("DIV");
  expect(table.parentElement?.className).toBe("table-card");
  const pills = Array.from(table.querySelectorAll("tbody tr")).map((row) => {
    const cell = row.lastElementChild as HTMLElement;
    expect(cell.children).toHaveLength(1);
    const pill = cell.firstElementChild as HTMLElement;
    expect(cell.textContent).toBe(pill.textContent);
    return [pill.tagName, pill.textContent, pill.className];
  });
  expect(pills).toEqual([
    ["SPAN", "New", "pill blue"],
    ["SPAN", "To decide", "pill amber"],
    ["SPAN", "Needs a person", "pill amber"],
    ["SPAN", "Needs a person", "pill amber"],
    ["SPAN", "Finalized", "pill green"],
  ]);

  // The open questionnaire: its status in the head, each answer's label,
  // and the marks of a source that no longer holds.
  const classes = (selector: string) =>
    Array.from(shown().querySelectorAll(selector)).map((element) => [
      element.textContent,
      element.className,
    ]);
  expect(classes(".questionnaire-head dd.pill")).toEqual([
    ["To decide", "pill amber"],
  ]);
  expect(classes(".answer-label")).toEqual([
    ["Supported", "answer-label pill green"],
    ["Supported", "answer-label pill green"],
    ["Needs confirmation", "answer-label pill amber"],
    ["Not found", "answer-label pill grey"],
  ]);
  expect(classes(".answer-sources .pill")).toEqual([
    ["Changed since the draft", "changed pill amber"],
    ["Source replaced", "replaced pill amber"],
  ]);
  // The button that finalizes is the one that acts; the others are not.
  expect(
    Array.from(shown().querySelectorAll("button")).map((one) => [
      one.textContent,
      one.className,
    ]),
  ).toEqual([
    ["Change", ""],
    ["Change", ""],
    ["Change", ""],
    ["Change", ""],
    ["Finalize with changes", "primary"],
  ]);
  view.unmount();
  queryClient.clear();

  // A state inside a sentence is not a pill: the reason a draft needs a
  // person, and who finalized a sheet and when.
  view = await open(staff("read_only"), HANDED);
  expect(classes(".questionnaire-head dd.pill")).toEqual([
    ["Needs a person", "pill amber"],
  ]);
  expect(shown().querySelector(".needs-person")?.className).toBe(
    "needs-person",
  );
  expect(shown().querySelectorAll(".pill")).toHaveLength(1);
  view.unmount();
  queryClient.clear();
  await open(staff("read_only"), FINALIZED);
  expect(classes(".questionnaire-head dd.pill")).toEqual([
    ["Finalized", "pill green"],
  ]);
  expect(shown().querySelector(".finalized-line")?.className).toBe(
    "finalized-line",
  );
  expect(button("Print").className).toBe("print-button");
});

// The associations page links to the questionnaires after the inbox, both
// routes are signed-in pages, and without a session they lead to sign-in.
test("from the associations the side navigation leads to the questionnaires at their route", async () => {
  // The associations page has no line of links of its own: the side
  // navigation has the questionnaires.
  const { seen } = stub({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    // The list of the associations, and the form's own reading of them.
    "GET /api/work/associations": () => json(200, { items: [] }),
    [ASSOCIATIONS]: () => json(200, { items: [], next_cursor: null }),
    [LIST]: () => json(200, page([FINALIZED])),
    [detailOf(FINALIZED)]: () => json(200, DETAILS[FINALIZED.id]?.()),
  });
  let view = renderAt("/associations", <App />);
  // The page has no such link: the side navigation has it.
  const main = await screen.findByRole("main");
  await within(main).findByText("No associations yet");
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(
    within(main).queryByRole("link", { name: "Lender questionnaires" }),
  ).toBeNull();
  const link = within(
    screen.getByRole("navigation", { name: "Main" }),
  ).getByRole("link", { name: "Lender questionnaires" });
  await userEvent.click(link);
  expect(
    await screen.findByRole("heading", { name: "Lender questionnaires" }),
  ).toBeTruthy();
  // The place is marked in the side navigation, at the list and at a
  // questionnaire under it.
  const marked = () =>
    within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("link")
      .filter((one) => one.getAttribute("aria-current") === "page")
      .map((one) => one.textContent);
  expect(marked()).toEqual(["Lender questionnaires"]);
  await userEvent.click(
    await within(screen.getByRole("main")).findByRole("link", { name: LENDER }),
  );
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  expect(marked()).toEqual(["Lender questionnaires"]);
  expect(detailButtons()).toEqual(["Print", RECORD_SENT]);
  // The page reached by the side navigation opens on the questionnaires
  // that are not finished.
  expect(seen()).toContain(
    "GET /api/lender-questionnaires?status=waiting&limit=50",
  );
  expect(seen()).toContain(`GET ${LIST_PATH}/${FINALIZED.id}`);
  // The page has no line of links under its title and no link to the
  // associations of its own: the side navigation has it, and leads there.
  const page_ = screen.getByRole("main");
  expect(page_.querySelector("p.page-links")).toBeNull();
  expect(
    within(page_).queryByRole("link", { name: "Associations" }),
  ).toBeNull();
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Associations" }),
  ).toBeTruthy();
  view.unmount();
  queryClient.clear();

  for (const path of ["/questionnaires", `/questionnaires/${FINALIZED.id}`]) {
    stubFetch({
      "GET /api/auth/csrf": () => noContent(),
      "GET /api/me": () => json(401, { detail: "Unauthorized" }),
    });
    view = renderAt(path, <App />);
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
    ).toBeTruthy();
    view.unmount();
    queryClient.clear();
  }
});

// protects=U3-11: each choice of the questionnaires' Status reads as its state reads in the list and asks the server with the stored value, so that "To decide" finds the questionnaires whose draft waits;
// fails_when=a choice reads as stored or as it read before, "To decide" asks with its words or with another state's value, or the choices stand in another order than the states;
// no_claim=the answers are stubbed; that the server gives each state its questionnaires is the server's tests'.
test("each choice of Status reads its state's words and asks with the stored value", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) =>
      json(
        200,
        page(
          new URL(request.url).searchParams.get("status") === "drafted"
            ? [DRAFTED]
            : [NEW, DRAFTED, HANDED, FINALIZED],
        ),
      ),
  });
  renderPage(staff("read_only"));
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(4),
  );

  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(
    Array.from(select.options).map((option) => [option.text, option.value]),
  ).toEqual([
    ["Not finished", ""],
    ["New", "new"],
    ["To decide", "drafted"],
    ["Needs a person", "needs_person"],
    ["Finalized", "finalized"],
    ["All", "all"],
  ]);
  await userEvent.selectOptions(
    select,
    within(select).getByRole("option", { name: "To decide" }),
  );
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(1),
  );
  expect(seen()).toEqual([
    "GET /api/lender-questionnaires?limit=50",
    "GET /api/lender-questionnaires?status=drafted&limit=50",
  ]);
});

// --- What waits first (docs/specs/u4-what-waits-first.md) ----------------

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

/** The page at both of its routes, with the address beside it. */
function renderWithAddress(path: string, user: StaffUser | null) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/questionnaires" element={<Questionnaires />} />
        <Route
          path="/questionnaires/:questionnaireId"
          element={<Questionnaires />}
        />
      </Routes>
      <Address />
    </>,
  );
}

function address(): string | null {
  return screen.getByTestId("address").textContent;
}

/** The requests for the list made so far. */
function lists(seen: () => string[]): string[] {
  return seen().filter((call) => call.startsWith(`GET ${LIST_PATH}?`));
}

// protects=U4-23: the lender questionnaires open on those that are not finished, with the choice in the address, and the list stands alone until the address names a questionnaire; a finalized one leaves the list, and the pane says what became of it;
// fails_when=with no status in the address the list is asked with no status, Status does not show "Not finished" first and "All" last or a choice holds another value, `?status=waiting` or a value that names no choice is not read as none, a pane is drawn or a questionnaire asked for while the address names none, the pane does not begin with the link "Close" or that link drops the filter, an empty list under "Not finished" does not say "No questionnaire waits." with a link to every questionnaire, or after a questionnaire is finalized the list is not asked again, still holds it, or the pane does not show "Finalized";
// no_claim=requests are stubbed: the list under `status=waiting` answers without the questionnaire once it is finalized, as the server does.
test("the questionnaires open on those that are not finished, and the list stands alone", async () => {
  let finalized = false;
  const { calls, seen } = stub({
    [LIST]: (request) => {
      const status = new URL(request.url).searchParams.get("status");
      if (status === "waiting") {
        return json(200, page(finalized ? [NEW] : [NEW, DRAFTED]));
      }
      return json(200, page([NEW, DRAFTED, FINALIZED]));
    },
    [detailOf(DRAFTED)]: () =>
      json(
        200,
        finalized
          ? detail(
              { ...DRAFTED, status: "finalized" },
              draftOf(draftAnswers()),
              sheetOf(draftAnswers()),
            )
          : DETAILS[DRAFTED.id]?.(),
      ),
    [APPROVE]: () => {
      finalized = true;
      return executed({ proposal_id: PROPOSAL_ID, status: "approved" });
    },
  });
  const first = renderWithAddress("/questionnaires", staff("manager"));
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(2),
  );

  // As the page opens: the list of those that are not finished, alone.
  expect(seen()).toEqual([
    "GET /api/lender-questionnaires?status=waiting&limit=50",
  ]);
  const select = screen.getByLabelText("Status") as HTMLSelectElement;
  expect(select.selectedOptions[0]?.text).toBe("Not finished");
  const choices: [string, string, string][] = [
    ["Not finished", "", "status=waiting&"],
    ["New", "new", "status=new&"],
    ["To decide", "drafted", "status=drafted&"],
    ["Needs a person", "needs_person", "status=needs_person&"],
    ["Finalized", "finalized", "status=finalized&"],
    ["All", "all", ""],
  ];
  expect(
    Array.from(select.options).map((option) => [option.text, option.value]),
  ).toEqual(choices.map(([text, value]) => [text, value]));
  expect(select.textContent).not.toMatch(/Open|Waiting/);
  expect(document.querySelector(".questionnaire-detail")).toBeNull();
  expect(
    document.querySelector(".questionnaire-columns")?.children,
  ).toHaveLength(1);
  expect(screen.queryByText(/Choose a questionnaire/)).toBeNull();
  expect(screen.queryByRole("link", { name: "Close" })).toBeNull();

  // Each choice asks with its own value, "All" with no status, and the
  // address holds the choice.
  // The five after the first, and then the first again.
  for (const [text, value, asked] of [
    ...choices.slice(1),
    ...choices.slice(0, 1),
  ]) {
    await userEvent.selectOptions(
      select,
      within(select).getByRole("option", { name: text }),
    );
    await waitFor(() =>
      expect(address()).toBe(
        `/questionnaires${value === "" ? "" : `?status=${value}`}`,
      ),
    );
    await waitFor(() =>
      expect(lists(seen).at(-1)).toBe(
        `GET /api/lender-questionnaires?${asked}limit=50`,
      ),
    );
  }
  // No questionnaire was asked for: the address named none.
  expect(seen().filter((call) => call.includes(`${LIST_PATH}/`))).toEqual([]);

  // Opened under "Not finished": the pane stands after the list in the
  // page, and begins with "Close", which leads back to the list.
  const row = within(screen.getByRole("table")).getAllByRole("link", {
    name: LENDER,
  })[1] as HTMLElement;
  expect(row.getAttribute("href")).toBe(`/questionnaires/${DRAFTED.id}`);
  await userEvent.click(row);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  const columns = document.querySelector(
    ".questionnaire-columns",
  ) as HTMLElement;
  expect(Array.from(columns.children).map((part) => part.className)).toEqual([
    "questionnaire-list",
    "questionnaire-detail",
  ]);
  const close = within(shown()).getByRole("link", { name: "Close" });
  expect(shown().firstElementChild?.contains(close)).toBe(true);
  expect(shown().textContent?.startsWith("Close")).toBe(true);
  expect(close.parentElement?.tagName).toBe("P");
  expect(close.parentElement?.className).toBe("pane-close");
  expect(shown().querySelector(".page-links")).toBeNull();
  expect(close.getAttribute("href")).toBe("/questionnaires");
  expect(document.querySelector("tr.chosen")?.textContent).toContain(
    "To decide",
  );

  // Finalized as drafted: the list is asked again and no longer holds it;
  // the pane shows it as "Finalized" on green.
  const before = lists(seen).length;
  await userEvent.click(button("Finalize as drafted"));
  const status = await within(shown()).findByText("Finalized");
  expect(status.className).toBe("pill green");
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(1),
  );
  expect(lists(seen).slice(before)).toEqual([
    "GET /api/lender-questionnaires?status=waiting&limit=50",
  ]);
  expect(document.querySelectorAll("tr.chosen")).toHaveLength(0);
  expect(within(screen.getByRole("table")).queryByText("To decide")).toBeNull();
  expect(address()).toBe(`/questionnaires/${DRAFTED.id}`);
  expect(await sentTo(calls, APPROVE_PATH)).toHaveLength(1);

  // "Close": the list alone again.
  await userEvent.click(close);
  await waitFor(() =>
    expect(document.querySelector(".questionnaire-detail")).toBeNull(),
  );
  expect(address()).toBe("/questionnaires");
  first.unmount();
  queryClient.clear();

  // What an address's `?status=` is read as, and that "Close" keeps it.
  for (const [search, shownChoice, asked] of [
    ["?status=all", "All", ""],
    ["?status=finalized", "Finalized", "status=finalized&"],
    ["?status=waiting", "Not finished", "status=waiting&"],
    ["?status=proposed", "Not finished", "status=waiting&"],
  ] as const) {
    const again = stub({
      [detailOf(NEW)]: () => json(200, DETAILS[NEW.id]?.()),
    });
    const view = renderWithAddress(
      `/questionnaires/${NEW.id}${search}`,
      staff("read_only"),
    );
    await screen.findByRole("heading", { name: LENDER, level: 2 });
    expect(
      (screen.getByLabelText("Status") as HTMLSelectElement).selectedOptions[0]
        ?.text,
      search,
    ).toBe(shownChoice);
    expect(lists(again.seen), search).toEqual([
      `GET /api/lender-questionnaires?${asked}limit=50`,
    ]);
    expect(
      within(shown()).getByRole("link", { name: "Close" }).getAttribute("href"),
      search,
    ).toBe(`/questionnaires${search}`);
    view.unmount();
    queryClient.clear();
  }

  // An empty list under "Not finished": nothing waits, and a link leads to
  // every questionnaire. Under "All" the words are those of before.
  stub({ [LIST]: () => json(200, page([])) });
  renderWithAddress("/questionnaires", staff("read_only"));
  const none = await screen.findByText("No questionnaire waits.", {
    exact: false,
  });
  expect(none.textContent).toBe(
    "No questionnaire waits. Show all questionnaires",
  );
  const all = within(none).getByRole("link", {
    name: "Show all questionnaires",
  });
  expect(all.getAttribute("href")).toBe("/questionnaires?status=all");
  await userEvent.click(all);
  expect(await screen.findByText("No questionnaires to show.")).toBeTruthy();
  expect(
    screen.queryByText("No questionnaire waits.", { exact: false }),
  ).toBeNull();
  expect(address()).toBe("/questionnaires?status=all");
});

// protects=U4-24: the form that takes a questionnaire in waits behind a button and opens in place: it asks nothing until it is opened, the keyboard's place goes to its first field when it opens and to the button when it closes, and it keeps nothing once it is closed;
// fails_when=the form or one of its fields is drawn when the page opens, the associations are asked before the button is pressed, a read-only person is offered the button, the form does not stand under the row of the filter and above the list, the button that opened it is still drawn beside it, the keyboard's place is not in Association once it is open or not on the button once it is closed, "Cancel" sends the command or keeps what was typed, the form stays open after a questionnaire was added, the payload differs from the one of before, or "Cancel" can be pressed while the command is on its way or its result is not known;
// no_claim=requests are stubbed. The Escape key closes nothing, by the spec's known limits.
test("the form that takes a questionnaire in waits behind its button", async () => {
  const received = item(9, "new");
  const opener = () =>
    screen.queryByRole("button", { name: "Add questionnaire" });
  const heading = () =>
    screen.queryByRole("heading", { name: "New questionnaire", level: 2 });
  const fields = [
    "Association",
    "Home",
    "Lender",
    "Received",
    "Return by",
    "Contact name",
    "Contact email",
    "Contact phone",
    "Questions, one per line",
  ];

  // For each of the three roles: the button, and neither the form's
  // heading nor a field of it, and no request for the associations. A
  // read-only person has neither.
  for (const role of ROLES) {
    const { seen } = stub({});
    const view = renderWithAddress("/questionnaires", staff(role));
    await waitFor(() =>
      expect(screen.getAllByRole("row").slice(1)).toHaveLength(5),
    );
    expect(heading(), role).toBeNull();
    expect(document.querySelector(".questionnaire-form"), role).toBeNull();
    for (const label of fields) {
      expect(screen.queryByLabelText(label), `${role} ${label}`).toBeNull();
    }
    expect(screen.queryByRole("button", { name: "Cancel" }), role).toBeNull();
    expect(seen(), role).toEqual([
      "GET /api/lender-questionnaires?status=waiting&limit=50",
    ]);
    if (role === "read_only") {
      expect(opener()).toBeNull();
    } else {
      // The button stands in the row of the filter, and is no form's own.
      expect(opener()?.parentElement?.className, role).toBe("filters");
      expect(opener()?.getAttribute("type"), role).toBe("button");
    }
    view.unmount();
    queryClient.clear();
  }

  let answer: (() => Response | Promise<Response>) | null = null;
  let list = [DRAFTED];
  const { calls, seen } = stub({
    [LIST]: () => json(200, page(list)),
    [RECEIVE]: () => (answer ?? noAnswer)(),
    [detailOf(received)]: () => json(200, detail(received)),
  });
  renderWithAddress("/questionnaires", staff("accountant"));
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(1),
  );
  const asksAssociations = () =>
    seen().filter((call) => call.startsWith("GET /api/associations?"));
  expect(asksAssociations()).toEqual([]);

  // Pressed: the form stands under the row of the filter and above the
  // list, the button is not drawn, the associations are asked, and the
  // keyboard's place is in Association.
  await userEvent.click(opener() as HTMLElement);
  const form = document.querySelector(".questionnaire-form") as HTMLElement;
  expect(form.tagName).toBe("FORM");
  expect(heading()).not.toBeNull();
  expect(form.contains(heading())).toBe(true);
  expect(form.previousElementSibling?.className).toBe("filters");
  expect(form.nextElementSibling?.className).toBe("questionnaire-columns");
  expect(form.closest(".questionnaire-columns")).toBeNull();
  // One button has the name now: the form's own.
  const add = screen.getAllByRole("button", { name: "Add questionnaire" });
  expect(add).toHaveLength(1);
  expect(add[0]?.getAttribute("type")).toBe("submit");
  expect(document.querySelector(".filters button")).toBeNull();
  const association = screen.getByLabelText("Association") as HTMLSelectElement;
  expect(document.activeElement).toBe(association);
  await waitFor(() => expect(association.options).toHaveLength(2));
  expect(asksAssociations()).toEqual(["GET /api/associations?limit=200"]);
  // The form's fields in order, and after its own button "Cancel".
  expect(
    Array.from(form.querySelectorAll("label")).map((label) =>
      label.firstChild?.textContent?.trim(),
    ),
  ).toEqual(fields);
  expect(
    Array.from(form.querySelectorAll("button")).map((one) => one.textContent),
  ).toEqual(["Add questionnaire", "Cancel"]);

  // "Cancel": the form closes, nothing is sent, and the keyboard's place
  // is on the button that opened it. The form is filled in whole first, so
  // that its own button would send it: a "Cancel" that sent the command
  // and closed the form would be seen here. With one field left empty the
  // form refuses itself, and such a "Cancel" would send nothing.
  await userEvent.selectOptions(association, ASSOCIATION.name);
  const typedHome = screen.getByLabelText("Home") as HTMLSelectElement;
  await waitFor(() => expect(typedHome.options).toHaveLength(3));
  await userEvent.selectOptions(typedHome, "101");
  fireEvent.change(screen.getByLabelText("Lender"), {
    target: { value: "A lender that was typed" },
  });
  fireEvent.change(screen.getByLabelText("Received"), {
    target: { value: "2025-03-10" },
  });
  fireEvent.change(screen.getByLabelText("Questions, one per line"), {
    target: { value: "One?\nTwo?" },
  });
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(heading()).toBeNull();
  expect(document.querySelector(".questionnaire-form")).toBeNull();
  expect(document.activeElement).toBe(opener());
  expect(await sentTo(calls, RECEIVE_PATH)).toEqual([]);
  expect(seen().filter((call) => call.startsWith("POST"))).toEqual([]);

  // Opened again it is empty: what was typed and chosen is gone.
  await userEvent.click(opener() as HTMLElement);
  for (const label of fields) {
    expect(
      (screen.getByLabelText(label) as HTMLInputElement).value,
      label,
    ).toBe("");
  }
  expect(document.activeElement).toBe(screen.getByLabelText("Association"));

  // Filled in and sent, with no answer: "Cancel" is disabled while the
  // command is on its way and while its result is not known.
  await waitFor(() =>
    expect(
      (screen.getByLabelText("Association") as HTMLSelectElement).options,
    ).toHaveLength(2),
  );
  await userEvent.selectOptions(
    screen.getByLabelText("Association"),
    ASSOCIATION.name,
  );
  const home = screen.getByLabelText("Home") as HTMLSelectElement;
  await waitFor(() => expect(home.options).toHaveLength(3));
  await userEvent.selectOptions(home, "101");
  fireEvent.change(screen.getByLabelText("Lender"), {
    target: { value: LENDER },
  });
  fireEvent.change(screen.getByLabelText("Received"), {
    target: { value: "2025-03-10" },
  });
  fireEvent.change(screen.getByLabelText("Questions, one per line"), {
    target: { value: "One?\nTwo?" },
  });
  const cancel = () =>
    screen.getByRole("button", { name: "Cancel" }) as HTMLButtonElement;
  let release: (response: Response) => void = () => {};
  answer = () =>
    new Promise<Response>((resolve) => {
      release = resolve;
    });
  const own = screen.getByRole("button", {
    name: "Add questionnaire",
  }) as HTMLButtonElement;
  await userEvent.click(own);
  await waitFor(() => expect(own.disabled).toBe(true));
  expect(cancel().disabled).toBe(true);
  await userEvent.click(cancel());
  expect(heading()).not.toBeNull();
  // That call is refused, and the form can be used again.
  release(refusal(409, "wrong_association"));
  await waitFor(() => expect(own.disabled).toBe(false));
  expect(cancel().disabled).toBe(false);
  // The next call gets no answer, and the list cannot be read again: the
  // result is not known, and "Cancel" stays disabled.
  answer = noAnswer;
  let listFails = true;
  const failing = stub({
    [LIST]: () =>
      listFails ? json(500, { detail: "down" }) : json(200, page(list)),
    [RECEIVE]: () => (answer ?? noAnswer)(),
    [detailOf(received)]: () => json(200, detail(received)),
  });
  await userEvent.click(own);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The result is not known. The list could not be refreshed.Refresh the list",
  );
  expect(cancel().disabled).toBe(true);
  expect(own.disabled).toBe(true);
  await userEvent.click(cancel());
  expect(heading()).not.toBeNull();
  listFails = false;
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh the list" }),
  );
  await waitFor(() => expect(cancel().disabled).toBe(false));

  // Success: one command with the payload of before, the form is closed,
  // the new questionnaire is shown at its address and is a row of the
  // list, and the keyboard's place is on the button.
  answer = () => {
    list = [{ ...received, question_count: 2 }, DRAFTED];
    return executed({ questionnaire_id: received.id });
  };
  const sentBefore = (await sentTo(failing.calls, RECEIVE_PATH)).length;
  await userEvent.click(own);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  const sent_ = (await sentTo(failing.calls, RECEIVE_PATH)).slice(sentBefore);
  expect(sent_.map((one) => one.payload)).toEqual([
    {
      association_id: ASSOCIATION.id,
      unit_id: UNIT.id,
      lender_name: LENDER,
      received_date: "2025-03-10",
      questions: ["One?", "Two?"],
    },
  ]);
  expect(heading()).toBeNull();
  expect(document.querySelector(".questionnaire-form")).toBeNull();
  expect(address()).toBe(`/questionnaires/${received.id}`);
  expect(within(shown()).getByText("Not drafted yet.")).toBeTruthy();
  expect(screen.getAllByRole("row").slice(1)).toHaveLength(2);
  expect(document.querySelector("tr.chosen")?.textContent).toContain("New");
  await waitFor(() => expect(document.activeElement).toBe(opener()));
  expect(opener()).not.toBeNull();
});

// --- Rows that name the thing (docs/specs/u5-rows-that-name-the-thing.md) ---

/** Puts an answer under the key of the shell's count, as a shell that was
 * drawn would hold one. */
function holdWaiting(): void {
  queryClient.setQueryData(WAITING_KEY, {
    work: 4,
    invoice_emails: 0,
    questionnaires: 2,
  });
}

/** Whether the key of the shell's count has been invalidated since. */
function waitingIsStale(): boolean | undefined {
  return queryClient.getQueryState(WAITING_KEY)?.isInvalidated;
}

/** Fills the form that takes a questionnaire in, once it is open. */
async function fillTheForm(): Promise<void> {
  const association = (await screen.findByLabelText(
    "Association",
  )) as HTMLSelectElement;
  await waitFor(() => expect(association.options).toHaveLength(2));
  await userEvent.selectOptions(association, ASSOCIATION.name);
  const home = screen.getByLabelText("Home") as HTMLSelectElement;
  await waitFor(() => expect(home.options).toHaveLength(3));
  await userEvent.selectOptions(home, "101");
  fireEvent.change(screen.getByLabelText("Lender"), {
    target: { value: LENDER },
  });
  fireEvent.change(screen.getByLabelText("Received"), {
    target: { value: "2025-03-10" },
  });
  fireEvent.change(screen.getByLabelText("Questions, one per line"), {
    target: { value: "One?" },
  });
}

// protects=U5-21: the count beside the side links follows the lender questionnaires: once a questionnaire was finalized, as drafted or with changes, or one was taken in, the page says that what waits has changed, where it asks its own list again, once for the command or for the run of two, and at no other time;
// fails_when=the key of the shell's count is not invalidated after "Finalize as drafted", after "Finalize with changes", whose rejection of the draft follows in the same run, or after a questionnaire was added; it is invalidated more than once for one of them; or it is invalidated by a finalizing that was refused, by a questionnaire the server refused to take in, or by a form that was opened, filled and cancelled; or the page itself asks the count;
// no_claim=requests are stubbed and no shell is drawn, so the invalidated key asks nothing here; that the shell then asks its reading once more is held by the shell's own test. The page has no rejection of its own: its one `reject_proposal` follows a finalizing with changes. The count is asked again where the list is, so a refusal that finds the questionnaire in another status than it had asks both again: that is not drawn here.
test("a questionnaire that is finalized or added says that what waits has changed, and a refusal and a cancel do not", async () => {
  // How often the page said that what waits has changed.
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const times = () =>
    said.mock.calls.filter(
      ([filters]) =>
        JSON.stringify(filters?.queryKey) === JSON.stringify(WAITING_KEY),
    ).length;
  const finalized = () =>
    detail(
      { ...DRAFTED, status: "finalized" },
      draftOf(draftAnswers()),
      sheetOf(draftAnswers()),
    );

  // Finalized as drafted, by approving the draft's proposal.
  let current = detail(DRAFTED, draftOf(draftAnswers()));
  const drafted = stub({
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current.status }])),
    [detailOf(DRAFTED)]: () => json(200, current),
    [APPROVE]: () => {
      current = finalized();
      return executed({ proposal_id: PROPOSAL_ID });
    },
  });
  let view = await open(staff("manager"), DRAFTED);
  holdWaiting();
  expect(waitingIsStale()).toBe(false);
  await userEvent.click(button("Finalize as drafted"));
  await screen.findByText(/^Finalized Nov 27, 2026 by /);
  await waitFor(() => expect(waitingIsStale()).toBe(true));
  expect(times()).toBe(1);
  expect(
    drafted
      .seenAll()
      .filter((request) => request.includes("/api/work/waiting")),
  ).toEqual([]);
  view.unmount();
  queryClient.clear();
  said.mockClear();

  // Finalized with changes: the finalizing, and then the rejection of the
  // draft's proposal. Once for the run of the two.
  current = detail(DRAFTED, draftOf(draftAnswers()));
  const changed = stub({
    [LIST]: () => json(200, page([{ ...DRAFTED, status: current.status }])),
    [detailOf(DRAFTED)]: () => json(200, current),
    [FINALIZE]: () => {
      current = finalized();
      return executed({ answer_sheet_id: PROPOSAL_ID });
    },
    [REJECT]: () => executed({ proposal_id: PROPOSAL_ID }),
  });
  view = await open(staff("manager"), DRAFTED);
  holdWaiting();
  await change(4);
  type(4, "Answer", "Nothing on file answers this.");
  await userEvent.click(button("Finalize with changes"));
  await screen.findByText(/^Finalized Nov 27, 2026 by /);
  await waitFor(() => expect(waitingIsStale()).toBe(true));
  expect(times()).toBe(1);
  expect(
    changed.seen().filter((request) => request.startsWith("POST")),
  ).toEqual([`POST ${FINALIZE_PATH}`, `POST ${REJECT_PATH}`]);
  view.unmount();
  queryClient.clear();
  said.mockClear();

  // A finalizing that was refused, each way: the questionnaire is read
  // again and is as it was, and nothing is said of what waits.
  for (const how of ["as drafted", "with changes"] as const) {
    const refused = stub({
      [detailOf(DRAFTED)]: () =>
        json(200, detail(DRAFTED, draftOf(draftAnswers()))),
      [APPROVE]: () => refusal(403, "forbidden"),
      [FINALIZE]: () => refusal(409, "period_open"),
    });
    view = await open(staff("manager"), DRAFTED);
    holdWaiting();
    if (how === "with changes") {
      await change(4);
      type(4, "Answer", "Nothing on file answers this.");
    }
    await userEvent.click(button(`Finalize ${how}`));
    await screen.findByRole("alert");
    await waitFor(() => expect(button(`Finalize ${how}`).disabled).toBe(false));
    expect(
      refused.seen().filter((request) => request.startsWith("POST")),
      how,
    ).toHaveLength(1);
    expect(waitingIsStale(), how).toBe(false);
    expect(times(), how).toBe(0);
    view.unmount();
    queryClient.clear();
    said.mockClear();
  }

  // The form that takes one in: filled and cancelled, nothing; refused by
  // the server, nothing; taken in, the count is asked again.
  const received = item(9, "new");
  let answer: () => Response = () => refusal(403, "forbidden");
  let list = [DRAFTED];
  const added = stub({
    [LIST]: () => json(200, page(list)),
    [RECEIVE]: () => answer(),
    [detailOf(received)]: () => json(200, detail(received)),
  });
  renderPage(staff("accountant"));
  holdWaiting();
  const openTheForm = async () =>
    userEvent.click(
      await screen.findByRole("button", { name: "Add questionnaire" }),
    );
  await openTheForm();
  await fillTheForm();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByLabelText("Lender")).toBeNull();
  expect(await sentTo(added.calls, RECEIVE_PATH)).toEqual([]);
  expect(waitingIsStale()).toBe(false);

  await openTheForm();
  await fillTheForm();
  const takeIn = screen.getByRole("button", { name: "Add questionnaire" });
  await userEvent.click(takeIn);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Your role cannot do this.",
  );
  expect(await sentTo(added.calls, RECEIVE_PATH)).toHaveLength(1);
  expect(waitingIsStale()).toBe(false);
  expect(times()).toBe(0);

  answer = () => {
    list = [received, DRAFTED];
    return executed({ questionnaire_id: received.id });
  };
  await waitFor(() =>
    expect((takeIn as HTMLButtonElement).disabled).toBe(false),
  );
  await userEvent.click(takeIn);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  expect(await sentTo(added.calls, RECEIVE_PATH)).toHaveLength(2);
  expect(waitingIsStale()).toBe(true);
  expect(times()).toBe(1);
  expect(
    added.seenAll().filter((request) => request.includes("/api/work/waiting")),
  ).toEqual([]);
});

// --- Names and records (docs/specs/n1-names-and-records.md) -----------------

// protects=N1-42, an answer sheet: the line that says who finalized shows the label the answer sends, the name where the person has one, and "the system" or "an agent" where the answer holds no label, as before; the line holds no email address beside a name;
// fails_when=the line reads the finalizer's `email`, which the answer no longer holds, so that a named person reads as "an agent"; a name is set as HTML; or the page writes an address beside the label;
// no_claim=requests are stubbed: that the server sends the label of the day the sheet is read is the server tests'. A staff member whose row is gone has no label and reads "an agent", as such a person read before this piece: the spec leaves the line's two words as they were.
test("an answer sheet says who finalized it by the label the answer sends", async () => {
  const line = () => shown().querySelector(".finalized-line")?.textContent;
  const cases: [Sheet["finalized_by"], string][] = [
    [
      { type: "staff", id: staff("manager").id, label: "Dana Whitcombe" },
      "Finalized Nov 27, 2026 by Dana Whitcombe",
    ],
    [
      { type: "staff", id: staff("manager").id, label: "<b>Dana</b> W" },
      "Finalized Nov 27, 2026 by <b>Dana</b> W",
    ],
    [
      { type: "system", id: null, label: null },
      "Finalized Nov 27, 2026 by the system",
    ],
    [
      { type: "agent", id: staff("manager").id, label: null },
      "Finalized Nov 27, 2026 by an agent",
    ],
  ];
  for (const [by, words] of cases) {
    stub({
      [detailOf(FINALIZED)]: () =>
        json(200, detail(FINALIZED, null, sheetOf(draftAnswers(), by))),
    });
    const view = await open(staff("read_only"), FINALIZED);
    expect(line(), words).toBe(words);
    const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
    expect(sheet.querySelector(".finalized-line b"), words).toBeNull();
    expect(sheet.querySelector(".finalized-line")?.textContent).not.toContain(
      "@",
    );
    view.unmount();
    queryClient.clear();
  }
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-33 and W1-34) ------

// A lender's contact, made up for this project: the name is nobody's, the
// address is at example.com and the phone number is of the world's kind.
const CONTACT = {
  name: "Marlow Quince",
  email: "marlow.quince@example.com",
  phone: "555-0147",
};
const NO_CONTACT = { name: null, email: null, phone: null };
// The class of the mark, from the one table: the page writes none.
const OVERDUE = pillClass(DUE.overdue);

/** Each element a cell or a value holds, with its class and its text. */
function partsOf(holder: Element | null | undefined): [string, string][] {
  return Array.from(holder?.children ?? []).map((part) => [
    part.className,
    part.textContent ?? "",
  ]);
}

/** The element of the return-by day and the contact of the open
 * questionnaire: its two names, and the value of each. */
function returnBy(): {
  element: HTMLElement;
  names: string[];
  day: HTMLElement;
  contact: HTMLElement;
} {
  const element = shown().querySelector<HTMLElement>("dl.questionnaire-return");
  if (!element) {
    throw new Error("the return-by day and the contact are not shown");
  }
  const values = Array.from(element.querySelectorAll<HTMLElement>("dd"));
  const [day, contact] = values;
  if (values.length !== 2 || !day || !contact) {
    throw new Error("the element does not hold two values");
  }
  return {
    element,
    names: Array.from(element.querySelectorAll("dt")).map(
      (name) => name.textContent ?? "",
    ),
    day,
    contact,
  };
}

// protects=W1-33: the list says of each questionnaire when its answers are to go back, in the cell of the day it was received and under that day, or that no day was given, and marks one that is not finished past that day on the reader's own day; the table gains no column and a row no cell, and the rows stand in the order the server sent;
// fails_when=the table has another number of headings or a row of cells than six, the first heading does not read "Received" and "Return by", a row's first cell lacks the day received or the return-by day, writes a day as stored or leaves a row with no day empty, the pill stands on the day itself or after it, on a finalized questionnaire or on one with no day, or is missing the day after, its class is not the table's, a second pill stands in the status's cell, the page sorts the rows again, or the list is asked with a day;
// no_claim=the answer is stubbed and the day is fixed at 2026-12-15: that the server puts the questionnaire to return first at the head of the list is the server's test, `server/agents/tests/test_return_by.py`. What two zones do to the mark is `web/src/dueDay.test.tsx`'s.
test("a row says when the answers are to go back, and is marked once that day is past", async () => {
  // In an order no day, no id and no status gives: the answer's own.
  const items: Item[] = [
    { ...item(3, "needs_person"), return_by: "2026-12-16" },
    { ...item(1, "new"), received_date: "2026-12-01", return_by: "2026-12-14" },
    { ...item(5, "finalized"), return_by: "2025-03-26" },
    { ...item(2, "drafted"), return_by: "2026-12-15" },
    item(6, "new"),
    { ...item(4, "needs_person"), return_by: "2025-03-26" },
  ];
  const { seen } = stub({ [LIST]: () => json(200, page(items)) });
  renderPage(staff("read_only"));
  await waitFor(() =>
    expect(screen.getAllByRole("row").slice(1)).toHaveLength(6),
  );

  // Six headings, as before: the first reads "Received" and, on a line of
  // its own under it, "Return by".
  const headers = screen.getAllByRole("columnheader");
  expect(headers.map((header) => header.textContent)).toEqual([
    "Received Return by",
    "Lender",
    "Association",
    "Home",
    "Questions",
    "Status",
  ]);
  expect(headers[0]?.firstChild?.textContent?.trim()).toBe("Received");
  expect(partsOf(headers[0])).toEqual([["heading-second", "Return by"]]);

  // Six cells to a row, in the answer's order. The first holds the day
  // received, then the return-by day in words or "No day given", then
  // the pill for one that is not finalized past its day: none on the
  // day, none after it, none for a finalized one and none with no day.
  const rows = screen.getAllByRole("row").slice(1);
  for (const row of rows) {
    expect(within(row).getAllByRole("cell")).toHaveLength(6);
  }
  expect(
    rows.map((row) => partsOf(within(row).getAllByRole("cell")[0])),
  ).toEqual([
    [
      ["day-line", "Mar 10, 2025"],
      ["day-line", "Dec 16, 2026"],
    ],
    [
      ["day-line", "Dec 1, 2026"],
      ["day-line", "Dec 14, 2026"],
      [OVERDUE, "Overdue"],
    ],
    [
      ["day-line", "Mar 10, 2025"],
      ["day-line", "Mar 26, 2025"],
    ],
    [
      ["day-line", "Mar 10, 2025"],
      ["day-line", "Dec 15, 2026"],
    ],
    [
      ["day-line", "Mar 10, 2025"],
      ["day-line", "No day given"],
    ],
    [
      ["day-line", "Mar 10, 2025"],
      ["day-line", "Mar 26, 2025"],
      [OVERDUE, "Overdue"],
    ],
  ]);
  expect(OVERDUE).toBe("pill amber");
  // The other five cells are as they were, and the status keeps a cell
  // and one pill of its own, the last of the row.
  expect(
    rows.map((row) =>
      within(row)
        .getAllByRole("cell")
        .slice(1)
        .map((cell) => cell.textContent),
    ),
  ).toEqual([
    [LENDER, "Abbott Townhomes", "101", "4", "Needs a person"],
    [LENDER, "Abbott Townhomes", "101", "4", "New"],
    [LENDER, "Abbott Townhomes", "101", "4", "Finalized"],
    [LENDER, "Abbott Townhomes", "101", "4", "To decide"],
    [LENDER, "Abbott Townhomes", "101", "4", "New"],
    [LENDER, "Abbott Townhomes", "101", "4", "Needs a person"],
  ]);
  for (const row of rows) {
    const cells = within(row).getAllByRole("cell");
    const pills = Array.from(row.querySelectorAll(".pill"));
    expect(cells[5]?.querySelectorAll(".pill")).toHaveLength(1);
    expect(pills.at(-1)?.parentElement).toBe(cells[5]);
    // No pill stands in a cell between the first and the last.
    for (const cell of cells.slice(1, 5)) {
      expect(cell.querySelector(".pill")).toBeNull();
    }
  }
  // No day is left as stored, and no count of days stands in a row.
  const table = screen.getByRole("table");
  expect(table.textContent).not.toMatch(/\d{4}-\d{2}-\d{2}/);
  expect(table.textContent).not.toMatch(/\d+ days?\b/);
  // The list is asked as it was, with no day.
  expect(seen()).toEqual(["GET /api/lender-questionnaires?limit=50"]);
});

// protects=W1-33 and questionnaire rule 6: an opened questionnaire that is not finalized shows, in an element of its own directly after its head, the day the answers are to go back by, with the mark where that day is past, or that none was given; and the lender's contact, each part that is there on a line of its own, or that none was given. A name, an address and a phone number are shown as text, character for character, and the address is no link. The head holds its four names and values as before;
// fails_when=the element is missing, stands elsewhere than directly after the head or inside it, holds other names than "Return by" and "Lender's contact", writes the day as stored, carries the pill on the day itself or lacks it the day after, shows a line for a part that is null or leaves one out, puts the parts in another order, says that no contact was given where a name alone was, makes an element of markup in a contact, sets the address as a link, or the head gains a name or a value;
// no_claim=the answers are stubbed and the day is fixed at 2026-12-15; that the server sends a contact as it was stored is the server's test. That the element is on no paper is the style sheet's test and the browser file's.
test("an opened questionnaire says when its answers are to go back, and whom to answer", async () => {
  const marked = {
    name: "<b>Marlow</b> Quince",
    email: "<b>marlow.quince</b>@example.com",
    phone: "<b>555</b>-0147",
  };
  const cases: {
    of: Item;
    parts: Partial<Detail>;
    day: string;
    pill: boolean;
    lines: string[] | null;
  }[] = [
    // The day after the day: the mark. A contact whose three parts hold
    // markup is shown as it was stored.
    {
      of: NEW,
      parts: { return_by: "2026-12-14", contact: marked },
      day: "Dec 14, 2026 Overdue",
      pill: true,
      lines: [marked.name, marked.email, marked.phone],
    },
    // On the day itself: no mark. A name alone is one line.
    {
      of: DRAFTED,
      parts: {
        return_by: "2026-12-15",
        contact: { ...NO_CONTACT, name: "Ines Calloway" },
      },
      day: "Dec 15, 2026",
      pill: false,
      lines: ["Ines Calloway"],
    },
    // Before the day: no mark. An address and a phone number with no
    // name are two lines, in that order.
    {
      of: HANDED,
      parts: {
        return_by: "2026-12-16",
        contact: { ...CONTACT, name: null },
      },
      day: "Dec 16, 2026",
      pill: false,
      lines: [CONTACT.email, CONTACT.phone],
    },
    // Neither a day nor a contact: the page says so in plain words.
    {
      of: SET_ASIDE,
      parts: {},
      day: "No return-by day was given.",
      pill: false,
      lines: null,
    },
  ];
  for (const { of, parts, day, pill, lines } of cases) {
    const base = DETAILS[of.id]?.() as Detail;
    stub({ [detailOf(of)]: () => json(200, { ...base, ...parts }) });
    const view = await open(staff("manager"), of);
    const which = `${of.status} ${day}`;

    // Directly after the head, and no part of it: the head holds its
    // four names and values.
    const head = shown().querySelector("dl.questionnaire-head");
    const found = returnBy();
    expect(head?.nextElementSibling, which).toBe(found.element);
    expect(head?.contains(found.element), which).toBe(false);
    expect(head?.querySelectorAll("dt"), which).toHaveLength(4);
    expect(head?.querySelectorAll("dd"), which).toHaveLength(4);
    expect(shown().querySelectorAll("dl.questionnaire-return")).toHaveLength(1);
    expect(shown().querySelector(".answer-sheet"), which).toBeNull();

    // Two names, each with its value.
    expect(found.names, which).toEqual(["Return by", "Lender's contact"]);
    expect(found.day.textContent?.trim(), which).toBe(day);
    expect(partsOf(found.day), which).toEqual(
      pill ? [[OVERDUE, "Overdue"]] : [],
    );
    if (lines === null) {
      expect(found.contact.textContent, which).toBe("No contact was given.");
      expect(found.contact.children, which).toHaveLength(0);
    } else {
      // Each part that is there on a line of its own, as it was stored.
      expect(partsOf(found.contact), which).toEqual(
        lines.map((line) => ["contact-line", line]),
      );
      expect(found.contact.textContent, which).not.toContain("No contact");
    }
    // Text, and nothing made of it: no element of a contact's markup, and
    // the address is no link.
    expect(found.element.querySelector("b"), which).toBeNull();
    expect(found.element.querySelector("a"), which).toBeNull();
    expect(found.element.innerHTML, which).not.toContain("mailto:");
    for (const line of found.contact.querySelectorAll(".contact-line")) {
      expect(line.children, which).toHaveLength(0);
    }
    // No day is left as stored.
    expect(found.element.textContent, which).not.toMatch(/\d{4}-\d{2}-\d{2}/);
    view.unmount();
    queryClient.clear();
  }
  // The markup of the first case was text in the page: its characters
  // were there, as characters.
  expect(marked.name).toContain("<b>");
});

// protects=W1-33 and questionnaire rule 6: a finalized questionnaire that came with a return-by day and a contact shows both in the element of their own, directly before the answer sheet and outside it, with the day and no mark, since a finished questionnaire is not due; the sheet holds what it held and nothing of the two, so that it prints as it did;
// fails_when=the element stands inside `div.answer-sheet` or after it, is missing for a finalized questionnaire, carries the pill though the questionnaire is finished, the sheet's list holds another value than its four, or anything inside the sheet holds "Return by", "Lender's contact", the day or a part of the contact; or a finalized questionnaire with neither does not say so above its sheet;
// no_claim=the answers are stubbed and the day is fixed at 2026-12-15, long after the day of the stub. That the element is not displayed on paper is the style sheet's test and the browser file's: jsdom draws no style sheet.
test("a finalized questionnaire shows its return-by day and its contact above its sheet, and not on it", async () => {
  const answers = draftAnswers();
  const finalized = (parts: Partial<Detail>) =>
    detail(FINALIZED, draftOf(answers), sheetOf(answers), parts);
  let current = finalized({ return_by: "2025-03-26", contact: CONTACT });
  stub({ [detailOf(FINALIZED)]: () => json(200, current) });

  for (const role of ["read_only", "manager"] as const) {
    const view = await open(staff(role), FINALIZED);
    const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
    const found = returnBy();
    // Directly before the sheet, and outside it.
    expect(sheet.previousElementSibling, role).toBe(found.element);
    expect(sheet.contains(found.element), role).toBe(false);
    expect(sheet.querySelector(".questionnaire-return"), role).toBeNull();
    expect(found.element.parentElement, role).toBe(sheet.parentElement);
    // The day, and no mark: the questionnaire is finished, though the
    // fixed day is long after its day.
    expect(found.names, role).toEqual(["Return by", "Lender's contact"]);
    expect(found.day.textContent?.trim(), role).toBe("Mar 26, 2025");
    expect(found.element.querySelector(".pill"), role).toBeNull();
    expect(partsOf(found.contact), role).toEqual([
      ["contact-line", CONTACT.name],
      ["contact-line", CONTACT.email],
      ["contact-line", CONTACT.phone],
    ]);
    // The sheet is as it was: the head with its four values and no
    // other, and nothing of the day or the contact.
    expect(within(sheet).getByRole("heading", { name: LENDER })).toBeTruthy();
    expect(
      Array.from(sheet.querySelectorAll("dd")).map(
        (element) => element.textContent,
      ),
      role,
    ).toEqual(["Abbott Townhomes", "101", "Mar 10, 2025", "Finalized"]);
    expect(
      Array.from(sheet.querySelectorAll("dt")).map(
        (element) => element.textContent,
      ),
      role,
    ).toEqual(["Association", "Home", "Received", "Status"]);
    for (const text of [
      "Return by",
      "Lender's contact",
      "Mar 26, 2025",
      "Overdue",
      CONTACT.name,
      CONTACT.email,
      CONTACT.phone,
    ]) {
      expect(sheet.textContent, `${role} ${text}`).not.toContain(text);
    }
    // Every pill of the pane stands inside the sheet, the state's first:
    // none stands above it.
    const pills = Array.from(shown().querySelectorAll(".pill"));
    expect(pills[0]?.textContent, role).toBe("Finalized");
    expect(
      pills.filter((pill) => !sheet.contains(pill)),
      role,
    ).toEqual([]);
    // The manager may also record that the sheet was sent.
    expect(detailButtons(), role).toEqual(
      role === "manager" ? ["Print", RECORD_SENT] : ["Print"],
    );
    view.unmount();
    queryClient.clear();
  }

  // A finalized questionnaire that came with neither says so, above its
  // sheet and outside it.
  current = finalized({});
  const view = await open(staff("manager"), FINALIZED);
  const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
  const found = returnBy();
  expect(sheet.previousElementSibling).toBe(found.element);
  expect(found.day.textContent).toBe("No return-by day was given.");
  expect(found.contact.textContent).toBe("No contact was given.");
  expect(sheet.textContent).not.toContain("was given");
  view.unmount();
  queryClient.clear();
});

// protects=W1-34 and look rule 14: the form that takes a questionnaire in, behind its button, holds four fields more after "Received", under one line that says they are optional: the day to return the answers by, and a contact's name, email address and phone number. The payload holds the five it held and, of the four, those that are filled, so that a form whose four are empty sends what it sent, under the key it had; and no label of the four holds the word "Lender" or "Received";
// fails_when=a role that may take a questionnaire in is not offered the four, the labels are not the nine in their order, the line is missing or stands elsewhere, the keyboard's place is not in Association when the form opens, a field of the four is not empty when the form opens or after a questionnaire was taken in, a filled field is left out of the payload or sent changed inside, an address is put in lower case, an empty field is sent as an empty text or as null, a form with none of the four sends another payload or another key than before, an unchanged form sent twice goes out under two keys, the page says more than once that what waits has changed, or a field found by "Lender" or by "Received" is not found alone;
// no_claim=requests are stubbed: what the server makes of a field is the server's test, `server/agents/tests/test_return_by.py`. jsdom checks nothing of an address's shape here; the server decides.
test("the form takes a return-by day and a lender's contact, and sends only what is filled", async () => {
  const received = item(9, "new");
  const labels = [
    "Association",
    "Home",
    "Lender",
    "Received",
    "Return by",
    "Contact name",
    "Contact email",
    "Contact phone",
    "Questions, one per line",
  ];
  const four = ["Return by", "Contact name", "Contact email", "Contact phone"];
  const input = (label: string) =>
    screen.getByLabelText(label) as HTMLInputElement;
  const openTheForm = async () =>
    userEvent.click(
      await screen.findByRole("button", { name: "Add questionnaire" }),
    );

  // For each of the three roles that may take one in: the nine labels in
  // order, the four after "Received" under their line, each empty.
  for (const role of ["admin", "manager", "accountant"] as const) {
    stub({});
    const view = renderPage(staff(role));
    await openTheForm();
    const form = document.querySelector(".questionnaire-form") as HTMLElement;
    expect(
      Array.from(form.querySelectorAll("label")).map((label) =>
        label.firstChild?.textContent?.trim(),
      ),
      role,
    ).toEqual(labels);
    // The keyboard's place is where it was: in the form's first field.
    expect(document.activeElement, role).toBe(input("Association"));
    // The line stands directly after "Received" and before "Return by".
    const notes = form.querySelectorAll("p.form-note");
    expect(notes, role).toHaveLength(1);
    const note = notes[0] as HTMLElement;
    expect(note.textContent, role).toBe("The next four fields are optional.");
    expect(note.previousElementSibling, role).toBe(
      input("Received").closest("label"),
    );
    expect(note.nextElementSibling, role).toBe(
      input("Return by").closest("label"),
    );
    // What each of the four is, and that each is empty and not required.
    expect(input("Return by").type, role).toBe("date");
    expect(input("Contact name").type, role).toBe("text");
    expect(input("Contact name").maxLength, role).toBe(200);
    expect(input("Contact email").type, role).toBe("email");
    expect(input("Contact email").maxLength, role).toBe(320);
    expect(input("Contact phone").type, role).toBe("text");
    expect(input("Contact phone").maxLength, role).toBe(40);
    for (const label of four) {
      expect(input(label).value, `${role} ${label}`).toBe("");
      expect(input(label).required, `${role} ${label}`).toBe(false);
    }
    // A field found by "Lender" or by "Received" is found alone, also by
    // a part of a label, as a browser file finds one.
    for (const word of ["Lender", "Received"]) {
      expect(
        screen.getAllByLabelText(word, { exact: false }),
        `${role} ${word}`,
      ).toHaveLength(1);
    }
    view.unmount();
    queryClient.clear();
  }

  // How often the page said that what waits has changed.
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const times = () =>
    said.mock.calls.filter(
      ([filters]) =>
        JSON.stringify(filters?.queryKey) === JSON.stringify(WAITING_KEY),
    ).length;
  const user = staff("manager");
  let answer: () => Response = () => refusal(409, "wrong_association");
  const { calls } = stub({
    [RECEIVE]: () => answer(),
    [detailOf(received)]: () => json(200, detail(received)),
  });
  renderPage(user);
  const five = {
    association_id: ASSOCIATION.id,
    unit_id: UNIT.id,
    lender_name: LENDER,
    received_date: "2025-03-10",
    questions: ["One?"],
  };
  const taken = async () => sentTo(calls, RECEIVE_PATH);
  const takeIn = () =>
    screen.getByRole("button", { name: "Add questionnaire" });

  // All four filled. White space at the two ends goes, nothing inside a
  // text changes, and an address keeps its capital letters.
  await openTheForm();
  await fillTheForm();
  fireEvent.change(input("Return by"), { target: { value: "2025-03-26" } });
  fireEvent.change(input("Contact name"), {
    target: { value: "  Marlow  Quince " },
  });
  fireEvent.change(input("Contact email"), {
    target: { value: "Marlow.Quince@example.com" },
  });
  fireEvent.change(input("Contact phone"), { target: { value: " 555-0147" } });
  await userEvent.click(takeIn());
  // The server decides, and a refusal reads as the page reads one.
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_SAVED);
  const nine = {
    ...five,
    return_by: "2025-03-26",
    contact_name: "Marlow  Quince",
    contact_email: "Marlow.Quince@example.com",
    contact_phone: "555-0147",
  };
  expect((await taken()).map((one) => one.payload)).toEqual([nine]);
  expect(Object.keys((await taken())[0]?.payload ?? {}).sort()).toEqual(
    Object.keys(nine).sort(),
  );
  // A second press of the unchanged form sends the same payload under
  // the same key. That call is carried out: the form closes, and the
  // page says once that what waits has changed.
  expect(times()).toBe(0);
  answer = () => executed({ questionnaire_id: received.id });
  await waitFor(() =>
    expect((takeIn() as HTMLButtonElement).disabled).toBe(false),
  );
  await userEvent.click(takeIn());
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  expect((await taken()).map((one) => one.payload)).toEqual([nine, nine]);
  const keys = (await taken()).map((one) => one.idempotency_key);
  expect(keys[1]).toBe(keys[0]);
  expect(times()).toBe(1);
  expect(document.querySelector(".questionnaire-form")).toBeNull();

  // Opened again the four are empty, with the lender, the day and the
  // questions.
  await openTheForm();
  for (const label of [...four, "Lender", "Received"]) {
    expect(input(label).value, label).toBe("");
  }
  expect(input("Questions, one per line").value).toBe("");

  // Two of the four filled: the payload holds the five and those two,
  // and no name of the other two. A box of white space alone is empty.
  await fillTheForm();
  fireEvent.change(input("Return by"), { target: { value: "2025-03-28" } });
  fireEvent.change(input("Contact name"), { target: { value: "   " } });
  fireEvent.change(input("Contact phone"), { target: { value: "555-0163" } });
  await userEvent.click(takeIn());
  await waitFor(async () => expect(await taken()).toHaveLength(3));
  const third = (await taken())[2];
  expect(third?.payload).toEqual({
    ...five,
    return_by: "2025-03-28",
    contact_phone: "555-0163",
  });
  expect(Object.keys(third?.payload ?? {}).sort()).toEqual([
    "association_id",
    "contact_phone",
    "lender_name",
    "questions",
    "received_date",
    "return_by",
    "unit_id",
  ]);
  expect(third?.idempotency_key).not.toBe(keys[0]);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  await waitFor(() =>
    expect(document.querySelector(".questionnaire-form")).toBeNull(),
  );

  // None of the four filled: the payload is the one of before this
  // piece, its five names and no other, under the key such a payload has
  // for this person, this command and this association.
  await openTheForm();
  await fillTheForm();
  await userEvent.click(takeIn());
  await waitFor(async () => expect(await taken()).toHaveLength(4));
  const fourth = (await taken())[3];
  expect(fourth?.payload).toEqual(five);
  expect(Object.keys(fourth?.payload ?? {}).sort()).toEqual([
    "association_id",
    "lender_name",
    "questions",
    "received_date",
    "unit_id",
  ]);
  for (const name of [
    "return_by",
    "contact_name",
    "contact_email",
    "contact_phone",
  ]) {
    expect(Object.hasOwn(fourth?.payload ?? {}, name), name).toBe(false);
  }
  // The key the five fields alone have: the page made it for exactly
  // that payload, so asking for it again gives the same one.
  expect(fourth?.idempotency_key).toBe(
    keyFor(
      {
        userId: user.id,
        command: "receive_lender_questionnaire",
        rowId: ASSOCIATION.id,
      },
      five,
    ),
  );
  expect(new Set((await taken()).map((one) => one.idempotency_key)).size).toBe(
    3,
  );
  // Once for each questionnaire that was taken in, and at no other time.
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  await waitFor(() => expect(times()).toBe(3));
  said.mockRestore();
});

// --- Who checked and what was sent ------------------------------------------
// (docs/specs/r1-who-checked-and-what-was-sent.md, R1-29, R1-30 and the
// page's parts of R1-31 and R1-39)

type Delivery = components["schemas"]["AnswerSheetDeliveryOut"];

const SENT_PATH = "/api/commands/record_answer_sheet_sent";
const SENT = `POST ${SENT_PATH}`;
// The sentence that says a record is a person's word, to the letter.
const SENT_NOTE =
  "What stands here is what the person named recorded. The product sent nothing to the lender.";
const UNKNOWN_FETCHED =
  "The result is not known. The questionnaire has been fetched again.";
const UNKNOWN_NOT_FETCHED =
  "The result is not known. The questionnaire could not be fetched again.";

/** A record that a sheet was sent, as the reading sends one: sent on a
 * day, and recorded on another, late in the UTC day, by a person with a
 * name. */
function delivery(number: number, parts: Partial<Delivery> = {}): Delivery {
  return {
    id: `01960000-0000-7000-8000-0000000005e${number}`,
    sent_on: "2026-11-28",
    method: "email",
    sent_to: `${LENDER}, lending@example.com`,
    recorded_by: {
      type: "staff",
      id: staff("manager").id,
      label: "Dana Whitcombe",
    },
    recorded_at: "2026-12-02T23:30:00.000000Z",
    ...parts,
  };
}

/** The finalized questionnaire with these records of its sheet, the row
 * recorded last first, as the server sends them. */
function finalizedWith(
  deliveries: Delivery[],
  parts: Partial<Detail> = {},
  sheetParts: Partial<Sheet> = {},
): Detail {
  return detail(
    FINALIZED,
    draftOf(draftAnswers()),
    { ...sheetOf(draftAnswers()), deliveries, ...sheetParts },
    parts,
  );
}

/** The element that holds what was recorded of the sheet as sent. */
function sheetSent(): HTMLElement {
  const element = shown().querySelector<HTMLElement>("div.sheet-sent");
  if (!element) {
    throw new Error("the record that the sheet was sent is not shown");
  }
  return element;
}

/** The form of the record, or null while it is closed. */
function sentForm(): HTMLFormElement | null {
  return sheetSent().querySelector<HTMLFormElement>("form.signoff-form");
}

/** The button that opens the form, or null where it is not drawn. */
function sentOpener(): HTMLButtonElement | null {
  return within(sheetSent()).queryByRole("button", {
    name: RECORD_SENT,
  }) as HTMLButtonElement | null;
}

/** The three fields of the open form. */
function sentFields(): {
  day: HTMLInputElement;
  how: HTMLSelectElement;
  to: HTMLInputElement;
  record: HTMLButtonElement;
  cancel: HTMLButtonElement;
} {
  const form = within(sentForm() as HTMLElement);
  return {
    day: form.getByLabelText("Sent on") as HTMLInputElement,
    how: form.getByLabelText("How") as HTMLSelectElement,
    to: form.getByLabelText("Sent to") as HTMLInputElement,
    record: form.getByRole("button", { name: "Record" }) as HTMLButtonElement,
    cancel: form.getByRole("button", { name: "Cancel" }) as HTMLButtonElement,
  };
}

/** Opens the form and fills it with a day, a way and a text. */
async function fillSent(day: string, how: string, to: string) {
  if (sentForm() === null) {
    await userEvent.click(sentOpener() as HTMLElement);
  }
  const fields = sentFields();
  fireEvent.change(fields.day, { target: { value: day } });
  await userEvent.selectOptions(fields.how, how);
  fireEvent.change(fields.to, { target: { value: to } });
  return fields;
}

// protects=R1-29: a finalized sheet ends in the preparer's block, inside `div.answer-sheet` and directly after the answers: a heading of level 3, "Prepared by", and three lines, the label of the one who finalized as the reading sent it, the management company's name as the reading sent it, and "Completed on" with the UTC day the sheet was finalized in words; its whole text is those four lines, for every reader; a sheet the system finalized reads "The system"; the line "Finalized" stays where it was;
// fails_when=the block stands outside the sheet, before the answers or is not the sheet's last child, a line more is drawn in it, as a title, a phone number, an address or a statement, the company's name is taken from the session of the person who is signed in and not from the reading, a label or the company's name is set as HTML, the day is left as stored or is the reader's own day, a sheet the system finalized reads anything but "The system", or a reader with no role to finalize sees no block;
// no_claim=the answers are stubbed: that the server sends the company's name and the label of the day the sheet is read is `server/agents/tests/test_sheet_signoffs_api.py`'s. That the block is printed with the sheet and kept whole is the style sheet's test and the browser file's: jsdom draws no style sheet.
test("an answer sheet ends in the block that names who prepared it", async () => {
  // Not the company of the person who is signed in: the name is the
  // reading's own. It holds markup, which is shown as those characters.
  const company = "Brindle <b>Rowe</b> Management";
  expect(company).not.toBe(ADMIN.company.name);
  const named: Sheet["finalized_by"] = {
    type: "staff",
    id: staff("manager").id,
    label: "Dana Whitcombe",
  };
  const cases: [Sheet["finalized_by"], Role | null, string][] = [
    [named, "admin", "Dana Whitcombe"],
    [named, "manager", "Dana Whitcombe"],
    [named, "accountant", "Dana Whitcombe"],
    [named, "read_only", "Dana Whitcombe"],
    [named, null, "Dana Whitcombe"],
    [{ ...named, label: "<b>Dana</b> W" }, "read_only", "<b>Dana</b> W"],
    [{ type: "system", id: null, label: null }, "read_only", "The system"],
    [{ type: "agent", id: named.id, label: null }, "read_only", "An agent"],
  ];
  for (const [by, role, first] of cases) {
    const who = `${role ?? "nobody"} ${first}`;
    stub({
      [detailOf(FINALIZED)]: () =>
        json(
          200,
          finalizedWith(
            [],
            {},
            {
              finalized_by: by,
              // Late in the UTC day: the next day east of UTC.
              finalized_at: "2026-11-27T23:59:59.999999Z",
              company_name: company,
            },
          ),
        ),
    });
    const view = await open(role === null ? null : staff(role), FINALIZED);
    const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
    const block = sheet.querySelector<HTMLElement>("div.preparer");
    // Inside the sheet, its last child, directly after the answers.
    expect(block, who).not.toBeNull();
    expect(shown().querySelectorAll(".preparer"), who).toHaveLength(1);
    expect(sheet.lastElementChild, who).toBe(block);
    const answers = block?.previousElementSibling;
    expect(answers?.className, who).toBe("answers");
    expect(answers?.lastElementChild, who).toBe(answerItem(4));
    // A heading of level 3 and three lines, and nothing else.
    expect(
      within(block as HTMLElement).getByRole("heading", {
        name: "Prepared by",
        level: 3,
      }),
      who,
    ).toBe(block?.firstElementChild);
    expect(
      Array.from(block?.children ?? []).map((part) => [
        part.tagName,
        part.textContent,
      ]),
      who,
    ).toEqual([
      ["H3", "Prepared by"],
      ["P", first],
      ["P", company],
      ["P", "Completed on Nov 27, 2026"],
    ]);
    expect(block?.textContent, who).toBe(
      `Prepared by${first}${company}Completed on Nov 27, 2026`,
    );
    // Text, and nothing a person could press or fill.
    expect(
      block?.querySelector("b, a, button, input, select, dl, .pill"),
      who,
    ).toBeNull();
    // The line that says who finalized stays where it was, with its own
    // words, directly under the head.
    const line = sheet.querySelector(".finalized-line");
    expect(line?.previousElementSibling?.className, who).toBe(
      "questionnaire-head",
    );
    expect(line?.textContent, who).toBe(
      `Finalized Nov 27, 2026 by ${
        by.label ?? (by.type === "system" ? "the system" : "an agent")
      }`,
    );
    view.unmount();
    queryClient.clear();
  }
});

// protects=R1-30 and R1-39, what the page shows of a sheet as sent: `div.sheet-sent` stands directly after the button "Print", outside the sheet, with `dl.questionnaire-return` before the sheet; it holds a heading of level 3, "Sent to the lender", then, for each of the four roles and for nobody, with a record and with none, one `p` with the sentence that a record is the word of the person named and that the product sent nothing to the lender, which is no pill and no alert and holds no "month"; then "Not sent" as plain words, or the record that stands, the first the reading sends, in three lines, the day in words, the way in the words of `SENT_HOW` with to whom, and "Recorded by", the label, "on" and the UTC day of `recorded_at` in words; then each earlier row in one quiet line that begins "Earlier record:" with the same facts; a text that holds `<b>` is shown as text; the button stands for an admin and a manager and for no one else;
// fails_when=the element stands inside the sheet or before the button, the sentence is missing for a role, with a record or with none, or is drawn as an alert or a pill, "Not sent" is a pill, the page sorts the rows by their days so that another row stands, an earlier row is left out or is drawn as the record that stands, the day a row was recorded is taken from the day the person gave, is left as stored or is the reader's own day, a way is written as stored, a label is worked out or an address stands beside it, `sent_to` is set as HTML, or an accountant or a read-only member is offered the button;
// no_claim=the answers are stubbed: that the row recorded last is the first the server sends is `server/signoffs/tests/test_standing.py`'s and `server/agents/tests/test_sheet_signoffs_api.py`'s. That `div.sheet-sent` is not displayed on paper is the style sheet's test and the browser file's: jsdom draws no style sheet.
test("what was recorded of a sheet as sent stands after the button Print, the record that stands first", async () => {
  // With no record, for every reader.
  for (const role of [...ROLES, null]) {
    const who = role ?? "nobody";
    stub({
      [detailOf(FINALIZED)]: () =>
        json(
          200,
          finalizedWith([], { return_by: "2025-03-26", contact: CONTACT }),
        ),
    });
    const view = await open(role === null ? null : staff(role), FINALIZED);
    const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
    const sent = sheetSent();
    // Directly after the button "Print" and outside the sheet, with the
    // return-by day and the contact before the sheet.
    expect(button("Print").nextElementSibling, who).toBe(sent);
    expect(sheet.nextElementSibling, who).toBe(button("Print"));
    expect(sheet.contains(sent), who).toBe(false);
    expect(sent.parentElement, who).toBe(sheet.parentElement);
    expect(
      sheet.previousElementSibling?.matches("dl.questionnaire-return"),
      who,
    ).toBe(true);
    // The heading, of level 3 under the pane's of level 2; the sentence;
    // "Not sent"; and for two roles the button.
    expect(
      within(sent).getByRole("heading", {
        name: "Sent to the lender",
        level: 3,
      }),
      who,
    ).toBe(sent.firstElementChild);
    const mayRecord = role === "admin" || role === "manager";
    expect(partsOf(sent), who).toEqual([
      ["", "Sent to the lender"],
      ["signoff-note", SENT_NOTE],
      ["signoff-none", "Not sent"],
      ...(mayRecord ? [["", RECORD_SENT]] : []),
    ]);
    expect(Array.from(sent.children).map((part) => part.tagName)).toEqual([
      "H3",
      "P",
      "P",
      ...(mayRecord ? ["BUTTON"] : []),
    ]);
    // Plain words: no pill, no alert, and no form until it is opened.
    expect(sent.querySelector(".pill, [role]"), who).toBeNull();
    expect(screen.queryByRole("alert"), who).toBeNull();
    expect(sent.querySelector("form, input, select"), who).toBeNull();
    expect(sent.textContent?.toLowerCase(), who).not.toContain("month");
    view.unmount();
    queryClient.clear();
  }

  // With four records, in the order the reading sends them: the row
  // recorded last first. The one that stands is dated before the next,
  // so a page that sorted by the day given would show another. Each was
  // recorded on another day than the day it gives, at a time late in the
  // UTC day, which is the next day east of UTC, or early in it, which is
  // the day before in the zone these tests run in.
  const records = [
    delivery(4, {
      sent_on: "2026-11-30",
      method: "fax",
      sent_to: "<b>Lending desk</b>, 555-0147",
      recorded_at: "2026-12-02T23:30:00.000000Z",
    }),
    delivery(3, {
      sent_on: "2026-12-05",
      method: "lender_portal",
      sent_to: "Marlow Quince",
      recorded_by: { type: "staff", id: ADMIN.id, label: "Morgan Ellery" },
      recorded_at: "2026-12-01T23:59:59.999999Z",
    }),
    delivery(2, {
      sent_on: "2026-11-28",
      method: "mail",
      sent_to: LENDER,
      recorded_at: "2026-11-30T00:10:00.000000Z",
    }),
    delivery(1, {
      sent_on: "2026-11-27",
      method: "email",
      // A staff member whose row is gone has no label.
      recorded_by: { type: "staff", id: staff("manager").id, label: null },
      recorded_at: "2026-11-29T22:00:00.000000Z",
    }),
  ];
  const stands = [
    ["signoff-day", "Nov 30, 2026"],
    ["signoff-how", "By fax, to <b>Lending desk</b>, 555-0147"],
    ["signoff-by", "Recorded by Dana Whitcombe on Dec 2, 2026"],
  ];
  const earlier = [
    "Earlier record: Dec 5, 2026 · Through the lender's portal, to Marlow Quince · Recorded by Morgan Ellery on Dec 1, 2026",
    "Earlier record: Nov 28, 2026 · By mail, to Larkmoor Home Loans · Recorded by Dana Whitcombe on Nov 30, 2026",
    "Earlier record: Nov 27, 2026 · By email, to Larkmoor Home Loans, lending@example.com · Recorded by A staff member on Nov 29, 2026",
  ];
  for (const zone of ["America/Los_Angeles", "Asia/Kolkata"]) {
    zoneForThisTest(zone);
    for (const role of [...ROLES, null]) {
      const who = `${role ?? "nobody"} ${zone}`;
      stub({
        [detailOf(FINALIZED)]: () => json(200, finalizedWith(records)),
      });
      const view = await open(role === null ? null : staff(role), FINALIZED);
      const sent = sheetSent();
      expect(button("Print").nextElementSibling, who).toBe(sent);
      const mayRecord = role === "admin" || role === "manager";
      expect(partsOf(sent), who).toEqual([
        ["", "Sent to the lender"],
        ["signoff-note", SENT_NOTE],
        ["signoff-record", stands.map(([, text]) => text).join("")],
        ...earlier.map((text) => ["signoff-earlier", text]),
        ...(mayRecord ? [["", RECORD_SENT]] : []),
      ]);
      // The record that stands: three lines, each a block of its own.
      const record = sent.querySelector("div.signoff-record");
      expect(partsOf(record), who).toEqual(stands);
      expect(
        Array.from(record?.children ?? []).map((part) => part.tagName),
        who,
      ).toEqual(["P", "P", "P"]);
      expect(
        Array.from(sent.querySelectorAll(".signoff-earlier")).map(
          (line) => line.tagName,
        ),
        who,
      ).toEqual(["P", "P", "P"]);
      // Text as it came, no day left as stored, no way as stored, and
      // nothing that says "Not sent" beside a record.
      expect(sent.querySelector("b"), who).toBeNull();
      expect(sent.textContent, who).not.toMatch(/[0-9]{4}-[0-9]{2}-[0-9]{2}/);
      expect(sent.textContent, who).not.toContain("lender_portal");
      expect(sent.textContent, who).not.toContain("Not sent");
      expect(sent.querySelector(".signoff-none"), who).toBeNull();
      // The sentence stands with a record as it stands with none, and
      // nothing here is a pill or an alert.
      const note = sent.querySelector(".signoff-note");
      expect([note?.tagName, note?.textContent], who).toEqual(["P", SENT_NOTE]);
      expect(sent.querySelector(".pill, [role]"), who).toBeNull();
      expect(screen.queryByRole("alert"), who).toBeNull();
      expect(sent.textContent?.toLowerCase(), who).not.toContain("month");
      // The sheet holds nothing of the record.
      const sheet = shown().querySelector(".answer-sheet") as HTMLElement;
      for (const text of ["Recorded by", "Earlier record", "By fax"]) {
        expect(sheet.textContent, `${who} ${text}`).not.toContain(text);
      }
      view.unmount();
      queryClient.clear();
    }
  }
});

// protects=R1-30 and look rule 14, the form of the record: for an admin and a manager the button "Record that it was sent" opens `form.signoff-form` in its place, the last child of `div.sheet-sent`, with the keyboard's place in its first field; it holds **Sent on**, a day that is required and starts empty, **How**, the four ways in the words and the order of `SENT_HOW`, and **Sent to**, required, of at most 200 characters, which starts as the parts of the lender's contact that are set, joined by a comma and a space and cut to 200 characters, and empty with no contact; Cancel sends nothing, closes the form and puts the keyboard's place back on the button; a required field left empty sends nothing; "Record" sends `record_answer_sheet_sent` with the sheet, the day, the way and the text, a NUL character and the white space around the text taken out, under the key of the user, the command and the sheet; while it sends both buttons are disabled; when it is carried out the questionnaire alone is read again, the form closes, the line "Recorded." stands and the keyboard's place is on the button;
// fails_when=a form is open when the page opens, the button stays beside the open form, the keyboard's place is elsewhere, a field is missing, out of order or starts filled with a day, a way is written as stored or in another order, **Sent to** starts with a part that is not set, without one that is, or longer than 200 characters, Cancel sends a command or leaves the form, an empty day or an empty text is sent, the payload holds another name or the text as typed, the key is another's, a button can be pressed while the command is on its way, the list is read after the record, the form stays open after it, or nothing says that it was recorded;
// no_claim=requests are stubbed: what the command stores and refuses is `server/signoffs/tests/test_sheet_sent.py`'s. jsdom draws no style sheet, so that the fields stand in one row with one height is the browser file's and the photographs'. A text of white space alone passes the browser's own check of a required field: the page then sends nothing and puts the keyboard's place in the field, and says nothing.
test("the form that records that a sheet was sent waits behind its button and sends the one command", async () => {
  // What **Sent to** starts as, for a contact of three parts, of one, of
  // two, of none, and for one longer than the field takes.
  const long = "N".repeat(195);
  const starts: [Detail["contact"], string][] = [
    [CONTACT, "Marlow Quince, marlow.quince@example.com, 555-0147"],
    [{ ...NO_CONTACT, email: CONTACT.email }, "marlow.quince@example.com"],
    [{ ...NO_CONTACT, name: CONTACT.name }, "Marlow Quince"],
    [{ ...CONTACT, email: null }, "Marlow Quince, 555-0147"],
    [NO_CONTACT, ""],
    [{ ...CONTACT, name: long }, `${long}, mar`],
  ];
  for (const [contact, start] of starts) {
    stub({
      [detailOf(FINALIZED)]: () => json(200, finalizedWith([], { contact })),
    });
    const view = await open(staff("admin"), FINALIZED);
    // No form is open when the page opens.
    expect(sentForm(), start).toBeNull();
    await userEvent.click(sentOpener() as HTMLElement);
    const { day, to } = sentFields();
    expect(to.value, start).toBe(start);
    expect([...to.value].length, start).toBeLessThanOrEqual(200);
    // The day starts empty, whatever the contact.
    expect(day.value, start).toBe("");
    view.unmount();
    queryClient.clear();
  }

  // An accountant and a read-only member are offered no button, and
  // nobody signed in neither.
  for (const role of ["accountant", "read_only", null] as const) {
    stub({ [detailOf(FINALIZED)]: () => json(200, finalizedWith([])) });
    const view = await open(role === null ? null : staff(role), FINALIZED);
    expect(sentOpener(), role ?? "nobody").toBeNull();
    expect(sentForm(), role ?? "nobody").toBeNull();
    view.unmount();
    queryClient.clear();
  }

  const manager = staff("manager");
  let current = finalizedWith([]);
  let answer: () => Response | Promise<Response> = noAnswer;
  const { calls, seen } = stub({
    [detailOf(FINALIZED)]: () => json(200, current),
    [SENT]: () => answer(),
  });
  await open(manager, FINALIZED);
  const sheetId = current.answer_sheet?.id ?? "";
  const labels = ["Sent on", "How", "Sent to"];
  expect(sentForm()).toBeNull();
  for (const label of labels) {
    expect(screen.queryByLabelText(label), label).toBeNull();
  }
  expect(sentOpener()?.getAttribute("type")).toBe("button");
  let before = seen().length;

  // Pressed: the form stands in the button's place, the last child of
  // `div.sheet-sent`, the button is not drawn, nothing was asked or
  // sent, and the keyboard's place is in the first field.
  await userEvent.click(sentOpener() as HTMLElement);
  const form = sentForm() as HTMLFormElement;
  expect(form.tagName).toBe("FORM");
  expect(sheetSent().lastElementChild).toBe(form);
  expect(sentOpener()).toBeNull();
  expect(seen().slice(before)).toEqual([]);
  let fields = sentFields();
  expect(document.activeElement).toBe(fields.day);
  // The three fields, in their order, and the form's two buttons.
  expect(
    Array.from(form.querySelectorAll("label")).map(
      (label) => label.firstChild?.textContent,
    ),
  ).toEqual(labels);
  expect(
    Array.from(form.querySelectorAll("input, select")).map((one) =>
      one.closest("label"),
    ),
  ).toEqual(Array.from(form.querySelectorAll("label")));
  expect([fields.day.type, fields.day.required, fields.day.value]).toEqual([
    "date",
    true,
    "",
  ]);
  expect(
    Array.from(fields.how.options).map((option) => [
      option.value,
      option.textContent,
    ]),
  ).toEqual([
    ["email", "By email"],
    ["lender_portal", "Through the lender's portal"],
    ["fax", "By fax"],
    ["mail", "By mail"],
  ]);
  expect(fields.how.value).toBe("email");
  expect([
    fields.to.type,
    fields.to.required,
    fields.to.maxLength,
    fields.to.value,
  ]).toEqual(["text", true, 200, ""]);
  expect(detailButtons()).toEqual(["Print", "Record", "Cancel"]);
  expect(fields.record.getAttribute("type")).toBe("submit");
  expect(screen.queryByRole("alert")).toBeNull();

  // Cancel: nothing is sent, the form is gone with what was typed, and
  // the keyboard's place is on the button again.
  fields = await fillSent("2026-11-28", "By fax", "Somebody");
  await userEvent.click(fields.cancel);
  expect(sentForm()).toBeNull();
  expect(document.activeElement).toBe(sentOpener());
  expect(seen().slice(before)).toEqual([]);
  expect(screen.queryByText("Recorded.")).toBeNull();
  await userEvent.click(sentOpener() as HTMLElement);
  fields = sentFields();
  expect([fields.day.value, fields.how.value, fields.to.value]).toEqual([
    "",
    "email",
    "",
  ]);

  // A required field left empty sends nothing, by the button and by the
  // form's own event alike: the day, then the text, then a text of white
  // space alone, which leaves the keyboard's place in its field.
  await userEvent.click(fields.record);
  fireEvent.submit(sentForm() as HTMLElement);
  expect(document.activeElement).toBe(fields.day);
  fireEvent.change(fields.day, { target: { value: "2026-11-28" } });
  await userEvent.click(fields.record);
  fireEvent.submit(sentForm() as HTMLElement);
  expect(document.activeElement).toBe(fields.to);
  fields.day.focus();
  fireEvent.change(fields.to, { target: { value: "   " } });
  fireEvent.submit(sentForm() as HTMLElement);
  expect(document.activeElement).toBe(fields.to);
  fireEvent.change(fields.day, { target: { value: "" } });
  fireEvent.change(fields.to, { target: { value: "Somebody" } });
  fireEvent.submit(sentForm() as HTMLElement);
  expect(document.activeElement).toBe(fields.day);
  expect(seen().slice(before)).toEqual([]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(sentForm()).not.toBeNull();

  // Sent: while the command is on its way both buttons are disabled.
  let release: (response: Response) => void = () => {};
  answer = () =>
    new Promise<Response>((resolve) => {
      release = resolve;
    });
  fields = await fillSent(
    "2026-11-28",
    "By fax",
    "  Larkmoor Home\u0000 Loans, lending@example.com ",
  );
  before = seen().length;
  await userEvent.click(fields.record);
  await waitFor(() => expect(fields.record.disabled).toBe(true));
  expect(fields.cancel.disabled).toBe(true);
  expect(seen().slice(before)).toEqual([`POST ${SENT_PATH}`]);
  // Carried out: the questionnaire alone is read again, which now holds
  // the record; the form closes, the line stands, and the keyboard's
  // place is on the button.
  const payload = {
    answer_sheet_id: sheetId,
    sent_on: "2026-11-28",
    method: "fax",
    sent_to: "Larkmoor Home Loans, lending@example.com",
  };
  const stored = delivery(1, {
    sent_on: payload.sent_on,
    method: "fax",
    sent_to: payload.sent_to,
    recorded_by: { type: "staff", id: manager.id, label: manager.label },
  });
  current = finalizedWith([stored]);
  release(executed({ delivery_id: stored.id }));
  const done = await within(sheetSent()).findByText("Recorded.");
  expect([done.tagName, done.className, done.getAttribute("role")]).toEqual([
    "P",
    "signoff-done",
    "status",
  ]);
  expect(seen().slice(before)).toEqual([
    `POST ${SENT_PATH}`,
    `GET ${LIST_PATH}/${FINALIZED.id}`,
  ]);
  expect(sentForm()).toBeNull();
  expect(document.activeElement).toBe(sentOpener());
  expect(detailButtons()).toEqual(["Print", RECORD_SENT]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(partsOf(sheetSent().querySelector(".signoff-record"))).toEqual([
    ["signoff-day", "Nov 28, 2026"],
    ["signoff-how", "By fax, to Larkmoor Home Loans, lending@example.com"],
    ["signoff-by", `Recorded by ${manager.label} on Dec 2, 2026`],
  ]);
  expect(sheetSent().querySelector(".signoff-none")).toBeNull();
  // The one command, with the payload and nothing else, under the key of
  // the user, the command and the sheet: the page made it for exactly
  // that payload, so asking for it again gives the same one.
  const sent = await sentTo(calls, SENT_PATH);
  expect(sent.map((one) => one.payload)).toEqual([payload]);
  expect(sent[0]?.idempotency_key).toBe(
    keyFor(
      {
        userId: manager.id,
        command: "record_answer_sheet_sent",
        rowId: sheetId,
      },
      payload,
    ),
  );
  expect(
    calls
      .filter((request) => request.method === "POST")
      .map((request) => new URL(request.url).pathname),
  ).toEqual([SENT_PATH]);

  // Opened again, the line is gone and the form starts empty: a later
  // record is another row.
  await userEvent.click(sentOpener() as HTMLElement);
  expect(screen.queryByText("Recorded.")).toBeNull();
  fields = sentFields();
  expect([fields.day.value, fields.how.value, fields.to.value]).toEqual([
    "",
    "email",
    "",
  ]);
});

// protects=R1-30, the words of each answer that carries nothing out, with the words this page has: "Your role cannot do this." for a 403, "That day is before the sheet was finalized." for `sent_before_finalized`, "Could not save. Try again." for any other refusal, and with no answer the questionnaire is fetched again and the line says so, or says that it could not be fetched where that reading fails too; the form stays as it was typed each time; after a refusal nothing is read, after no answer the questionnaire alone; while it could not be fetched nothing more is sent, and once it is fetched an unchanged form goes out under the key it had and a changed one under a new key;
// fails_when=a refusal shows another's words, as those of a month that is not closed for another code of this page's table, the form closes or loses what was typed, a refusal is followed by a reading or no answer by none or by the list, the page says that the questionnaire was fetched again when it was not, a command can be sent while the questionnaire could not be fetched, the sheet is no longer shown after that reading failed, an unchanged form is sent again under another key, or a changed one under the same;
// no_claim=requests are stubbed: which answer the server gives is `server/signoffs/tests/test_sheet_sent.py`'s and `test_days.py`'s. That a 409 holds the code is the action layer's test.
test("each answer that records nothing says why, and the form stays", async () => {
  const manager = staff("manager");
  let reads: () => Response = () => json(200, finalizedWith([]));
  let answer: () => Response = noAnswer;
  const { calls, seen } = stub({
    [detailOf(FINALIZED)]: () => reads(),
    [SENT]: () => answer(),
  });
  await open(manager, FINALIZED);
  const read = `GET ${LIST_PATH}/${FINALIZED.id}`;
  const typed = ["2026-11-20", "lender_portal", "Marlow Quince"];
  let fields = await fillSent(
    "2026-11-20",
    "Through the lender's portal",
    "Marlow Quince",
  );
  const stays = (why: string) => {
    expect(sentForm(), why).not.toBeNull();
    expect([fields.day.value, fields.how.value, fields.to.value], why).toEqual(
      typed,
    );
    expect(sentOpener(), why).toBeNull();
    expect(within(sheetSent()).queryByText("Recorded."), why).toBeNull();
    // The sheet is still shown, and the record still says "Not sent".
    expect(
      shown().querySelector(".answer-sheet .preparer"),
      why,
    ).not.toBeNull();
    expect(sheetSent().querySelector(".signoff-none")?.textContent, why).toBe(
      "Not sent",
    );
  };

  // The refusals: one line, as an alert, inside the form, and no reading.
  const refusals: [number, string, string][] = [
    [403, "forbidden", "Your role cannot do this."],
    [
      409,
      "sent_before_finalized",
      "That day is before the sheet was finalized.",
    ],
    [409, "some_other_code", NOT_SAVED],
    // A code the page words for another command: not this one's.
    [409, "period_open", NOT_SAVED],
    [422, "validation_error", NOT_SAVED],
    [404, "not_found", NOT_SAVED],
    [500, "internal_error", NOT_SAVED],
  ];
  for (const [status, code, words] of refusals) {
    answer = () => refusal(status, code);
    const before = seen().length;
    await userEvent.click(fields.record);
    await waitFor(() =>
      expect(
        screen.getAllByRole("alert").map((one) => one.textContent),
        code,
      ).toEqual([words]),
    );
    await waitFor(() => expect(fields.record.disabled, code).toBe(false));
    expect(sentForm()?.contains(screen.getByRole("alert")), code).toBe(true);
    expect(seen().slice(before), code).toEqual([`POST ${SENT_PATH}`]);
    expect(fields.cancel.disabled, code).toBe(false);
    stays(code);
  }
  // The same form, sent seven times: one key.
  let keys = (await sentTo(calls, SENT_PATH)).map((one) => one.idempotency_key);
  expect(keys).toHaveLength(refusals.length);
  expect(new Set(keys).size).toBe(1);

  // No answer: the questionnaire is fetched again, once, and not the
  // list, and the line says so.
  answer = noAnswer;
  let before = seen().length;
  await userEvent.click(fields.record);
  await waitFor(() =>
    expect(screen.getAllByRole("alert").map((one) => one.textContent)).toEqual([
      UNKNOWN_FETCHED,
    ]),
  );
  expect(seen().slice(before)).toEqual([`POST ${SENT_PATH}`, read]);
  await waitFor(() => expect(fields.record.disabled).toBe(false));
  stays("no answer");

  // No answer, and that reading fails too: the page does not say that the
  // questionnaire was fetched, still shows the sheet it holds, and sends
  // nothing more until it has been fetched.
  reads = () => json(500, { detail: "down" });
  before = seen().length;
  await userEvent.click(fields.record);
  await waitFor(() =>
    expect(screen.getAllByRole("alert").map((one) => one.textContent)).toEqual([
      `${UNKNOWN_NOT_FETCHED}Fetch the questionnaire again`,
    ]),
  );
  expect(seen().slice(before)).toEqual([`POST ${SENT_PATH}`, read]);
  expect(screen.queryByText(UNKNOWN_FETCHED)).toBeNull();
  await waitFor(() =>
    expect(button("Fetch the questionnaire again").disabled).toBe(false),
  );
  expect(fields.record.disabled).toBe(true);
  expect(fields.cancel.disabled).toBe(true);
  stays("not fetched");
  before = seen().length;
  await userEvent.click(fields.record);
  fireEvent.submit(sentForm() as HTMLElement);
  expect(seen().slice(before)).toEqual([]);

  // Fetched again by its button: the line says so, and the form can be
  // sent. Unchanged, it goes out under the key it had.
  reads = () => json(200, finalizedWith([]));
  await userEvent.click(button("Fetch the questionnaire again"));
  await waitFor(() =>
    expect(screen.getAllByRole("alert").map((one) => one.textContent)).toEqual([
      UNKNOWN_FETCHED,
    ]),
  );
  expect(seen().slice(before)).toEqual([read]);
  await waitFor(() => expect(fields.record.disabled).toBe(false));
  stays("fetched again");
  answer = () => refusal(409, "sent_before_finalized");
  await userEvent.click(fields.record);
  await waitFor(() =>
    expect(screen.getAllByRole("alert").map((one) => one.textContent)).toEqual([
      "That day is before the sheet was finalized.",
    ]),
  );
  await waitFor(() => expect(fields.record.disabled).toBe(false));
  keys = (await sentTo(calls, SENT_PATH)).map((one) => one.idempotency_key);
  expect(keys).toHaveLength(refusals.length + 3);
  expect(new Set(keys).size).toBe(1);

  // A changed form is another submission, under a new key, and when it
  // is carried out the form closes.
  const stored = delivery(1, {
    sent_on: "2026-11-27",
    method: "lender_portal",
    sent_to: "Marlow Quince",
  });
  answer = () => {
    reads = () => json(200, finalizedWith([stored]));
    return executed({ delivery_id: stored.id });
  };
  fields = await fillSent(
    "2026-11-27",
    "Through the lender's portal",
    "Marlow Quince",
  );
  await userEvent.click(fields.record);
  await within(sheetSent()).findByText("Recorded.");
  expect(sentForm()).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  const all = await sentTo(calls, SENT_PATH);
  expect(all.at(-1)?.idempotency_key).not.toBe(keys[0]);
  expect(all.at(-1)?.payload).toEqual({
    answer_sheet_id: finalizedWith([]).answer_sheet?.id,
    sent_on: "2026-11-27",
    method: "lender_portal",
    sent_to: "Marlow Quince",
  });
});

// protects=R1-31, the sheet's part: recording that a sheet was sent changes nothing that waits. With the shell's count held by the test, the page does not say that what waits has changed, and asks neither the count, the list nor an association's header after the command: the questionnaire alone is read again, since its status is what it was. Drawn inside the whole app, the shell's one reading of the count stays one;
// fails_when=the key of the shell's count is invalidated after the record, the page asks the count itself, the list is read again, the status having stayed "Finalized", or a reading of an association's header is asked;
// no_claim=requests are stubbed. That a finalizing does say that what waits has changed is the test of U5-21 above. The Lender questionnaires page is no page of an association, so no header is drawn on it: that none is asked is held here, and that a header would be asked again by its key is not.
test("recording that a sheet was sent changes nothing that waits", async () => {
  const said = vi.spyOn(queryClient, "invalidateQueries");
  const times = () =>
    said.mock.calls.filter(
      ([filters]) =>
        JSON.stringify(filters?.queryKey) === JSON.stringify(WAITING_KEY),
    ).length;
  const stored = delivery(1);

  // The page alone, with an answer under the key of the shell's count.
  let current = finalizedWith([]);
  const alone = stub({
    [LIST]: () => json(200, page([FINALIZED])),
    [detailOf(FINALIZED)]: () => json(200, current),
    [SENT]: () => {
      current = finalizedWith([stored]);
      return executed({ delivery_id: stored.id });
    },
  });
  let view = await open(staff("manager"), FINALIZED);
  holdWaiting();
  expect(waitingIsStale()).toBe(false);
  let before = alone.seenAll().length;
  let fields = await fillSent("2026-11-28", "By email", LENDER);
  await userEvent.click(fields.record);
  await within(sheetSent()).findByText("Recorded.");
  expect(alone.seenAll().slice(before)).toEqual([
    `POST ${SENT_PATH}`,
    `GET ${LIST_PATH}/${FINALIZED.id}`,
  ]);
  expect(waitingIsStale()).toBe(false);
  expect(times()).toBe(0);
  expect(
    alone.seenAll().filter((request) => request.includes("/api/work/")),
  ).toEqual([]);
  view.unmount();
  queryClient.clear();
  said.mockClear();

  // Inside the whole app: the shell asks its count once, when it is
  // drawn, and not again after the record; no header is asked.
  current = finalizedWith([]);
  const whole = stub({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [LIST]: () => json(200, page([FINALIZED])),
    [detailOf(FINALIZED)]: () => json(200, current),
    [SENT]: () => {
      current = finalizedWith([stored]);
      return executed({ delivery_id: stored.id });
    },
  });
  view = renderAt(`/questionnaires/${FINALIZED.id}?status=all`, <App />);
  await screen.findByRole("heading", { name: LENDER, level: 2 });
  const counts = () =>
    whole.seenAll().filter((request) => request === "GET /api/work/waiting");
  await waitFor(() => expect(counts()).toHaveLength(1));
  before = whole.seenAll().length;
  fields = await fillSent("2026-11-28", "By email", LENDER);
  await userEvent.click(fields.record);
  await within(sheetSent()).findByText("Recorded.");
  expect(whole.seenAll().slice(before)).toEqual([
    `POST ${SENT_PATH}`,
    `GET ${LIST_PATH}/${FINALIZED.id}`,
  ]);
  expect(counts()).toHaveLength(1);
  expect(times()).toBe(0);
  expect(
    whole
      .seenAll()
      .filter((request) => request.includes("/api/work/associations")),
  ).toEqual([]);
  view.unmount();
  queryClient.clear();
  said.mockRestore();
});
