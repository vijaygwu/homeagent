// What the rule sheet's tests share: a made-up association's sheet, and the
// page drawn for a role. Every name and text here is made up.
import { Route, Routes } from "react-router";
import type { StaffUser } from "../../api/client";
import { queryClient } from "../../api/client";
import type {
  GroupName,
  GroupProposal,
  Recorded,
  RuleGiven,
  RuleName,
  RuleValue,
  Sheet,
  SheetRow,
  SheetSource,
} from "../../api/onboarding";
import { SESSION_KEY } from "../../session";
import { ADMIN, json, renderAt, stubFetch } from "../../test/helpers";
import { executed } from "../owner-emails/support";
import { RuleSheet } from "./RuleSheet";

export const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
export const PAGE = `/associations/${ASSOCIATION_ID}/rule-sheet`;
export const SHEET = `GET /api/associations/${ASSOCIATION_ID}/rule-sheet`;
export const ENTRY = `GET /api/associations/${ASSOCIATION_ID}/document-entry`;
export const ASK_PATH = "/api/commands/request_sheet_reading";
export const RECORD_PATH = "/api/commands/record_association_rules";
export const ASK = `POST ${ASK_PATH}`;
export const RECORD = `POST ${RECORD_PATH}`;
export const RULES_ID = "01960000-0000-7000-8000-0000000000d1";
export const DECLARATION_ID = "01960000-0000-7000-8000-0000000000d2";
export const REQUEST_ID = "01960000-0000-7000-8000-0000000000c1";
export const PROPOSAL_ID = "01960000-0000-7000-8000-0000000000f1";
export const MARKUP = "<svg onload=alert(1)>";
export const DAY = "2026-12-22T15:30:00.000000Z";

export function value(
  kind: RuleValue["kind"],
  given: number | string | null = null,
): RuleValue {
  return {
    kind,
    number: typeof given === "number" ? given : null,
    choice: kind === "choice" ? String(given) : null,
    text: kind === "text" ? String(given) : null,
  };
}

export function source(
  quotation: string,
  given: Partial<SheetSource> = {},
): SheetSource {
  return {
    document_id: RULES_ID,
    document_kind: "rules",
    title: "Rules of Abbott",
    section_number: "8",
    heading: "Fines",
    quotation,
    replaced: false,
    amendment: false,
    ...given,
  };
}

export const FIRST_FINE = source("The first fine is $50.00.");
export const OTHER_FINE = source("A first violation is fined $25.00.", {
  document_id: DECLARATION_ID,
  document_kind: "declaration",
  title: "Declaration of Abbott",
  section_number: "9.1",
  heading: "Enforcement",
});
export const LATE_FEE = source("A late fee of $25.00 is charged.", {
  document_id: DECLARATION_ID,
  document_kind: "declaration",
  title: "Declaration of Abbott",
  section_number: "4.3",
  heading: "Assessments: Late Fees",
});
export const GRACE = source("A payment is late after 15 days.", {
  document_id: DECLARATION_ID,
  document_kind: "declaration",
  title: "Declaration of Abbott",
  section_number: "4.2",
  heading: "Assessments: Due Dates",
});

export function row(rule: RuleName, given: Partial<SheetRow> = {}): SheetRow {
  return {
    rule,
    kinds: ["cents"],
    choices: [],
    place: "group",
    state: null,
    answers: [],
    open: [],
    standing: null,
    history: [],
    settled: null,
    ...given,
  };
}

export function recorded(
  given: Partial<Recorded> & Pick<Recorded, "value">,
): Recorded {
  return {
    id: "01960000-0000-7000-8000-0000000000e1",
    source: null,
    by: "Dana Whitcombe",
    at: DAY,
    from_reading: false,
    ...given,
  };
}

export function given(
  rule: RuleName,
  of: RuleValue,
  from: SheetSource,
): RuleGiven {
  return {
    rule,
    value: of,
    source: {
      document_id: from.document_id,
      section_number: from.section_number,
      quotation: from.quotation,
    },
    sheet_request_id: REQUEST_ID,
    stands_id: null,
  };
}

export function proposal(of: Partial<GroupProposal> = {}): GroupProposal {
  return {
    id: PROPOSAL_ID,
    status: "pending",
    may_confirm: true,
    why_not: null,
    rules: [
      given("late_fee", value("cents", 2500), LATE_FEE),
      given("late_fee_grace_days", value("days", 15), GRACE),
    ],
    decided_by: null,
    decided_at: null,
    ...of,
  };
}

/** Two rules of money that were found, which one press confirms. */
export function moneyRows(): SheetRow[] {
  return [
    row("late_fee", {
      kinds: ["cents", "percent"],
      state: "found",
      answers: [{ value: value("cents", 2500), sources: [LATE_FEE] }],
    }),
    row("late_fee_grace_days", {
      kinds: ["days"],
      state: "found",
      answers: [{ value: value("days", 15), sources: [GRACE] }],
    }),
  ];
}

const KEYS: GroupName[] = [
  "money",
  "meetings",
  "pets_and_leasing",
  "fines_and_approvals",
  "upkeep",
];

export type Groups = Partial<
  Record<GroupName, { rules: SheetRow[]; proposal?: GroupProposal | null }>
>;

export function sheet(groups: Groups = {}, of: Partial<Sheet> = {}): Sheet {
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    documents: [
      {
        id: DECLARATION_ID,
        kind: "declaration",
        title: "Declaration of Abbott",
        effective_date: "2001-05-01",
      },
      {
        id: RULES_ID,
        kind: "rules",
        title: "Rules of Abbott",
        effective_date: "2021-01-01",
      },
    ],
    missing_kinds: ["bylaws"],
    state: "read",
    documents_changed: false,
    reader: "stand_in",
    read_by: "stand_in",
    request: { id: REQUEST_ID, asked_at: DAY, asked_by: "Dana Whitcombe" },
    read_at: DAY,
    product: [],
    groups: KEYS.map((key) => ({
      key,
      rules: groups[key]?.rules ?? [],
      proposal: groups[key]?.proposal ?? null,
    })),
    earlier_proposals: [],
    ...of,
  };
}

/** A sheet with one group that waits for its press. */
export function waiting(of: Partial<Sheet> = {}): Sheet {
  return sheet({ money: { rules: moneyRows(), proposal: proposal() } }, of);
}

type Stubs = Parameters<typeof stubFetch>[0];

/** Draws the page. `sheets` are answered in their order, the last again. */
export function show(
  sheets: Sheet | (Sheet | (() => Response))[],
  routes: Stubs = {},
  user: StaffUser | null = ADMIN,
) {
  const answers = Array.isArray(sheets) ? [...sheets] : [sheets];
  const stub = stubFetch({
    [SHEET]: () => {
      const next = answers.length > 1 ? answers.shift() : answers[0];
      return typeof next === "function" ? next() : json(200, next);
    },
    [ASK]: () => executed({ request_id: REQUEST_ID }),
    [RECORD]: () => executed({ rule_ids: [] }),
    [ENTRY]: () => json(200, { open: true }),
    ...routes,
  });
  queryClient.setQueryData(SESSION_KEY, user);
  renderAt(
    PAGE,
    <Routes>
      <Route
        path="/associations/:associationId/rule-sheet"
        element={<RuleSheet />}
      />
    </Routes>,
  );
  return stub;
}
