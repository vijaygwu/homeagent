// What the Reserve plan page asks and sends
// (docs/specs/f1-reserve-fund-planner.md, "The readings"). Working a plan
// out is a POST that writes nothing: it is a reading, and has no key. A
// save is the one command, under a key by the person, the command and the
// association, so that the same plan sent again after a lost answer is not
// saved twice.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import type {
  PlanReading,
  PlanRow,
  StartReading,
  WorkOutAnswer,
  WorkOutBody,
} from "./types";

function textOf(body: unknown, name: string): string | null {
  if (typeof body !== "object" || body === null) {
    return null;
  }
  const value = (body as Record<string, unknown>)[name];
  return typeof value === "string" && value !== "" ? value : null;
}

/** The start of a month, or that the association has no books. */
export async function readStart(
  associationId: string,
  period: string | null,
): Promise<StartReading | "not_set_up"> {
  const { data, error, response } = await api.GET(
    "/api/associations/{association_id}/reserve-plan-start",
    {
      params: {
        path: { association_id: associationId },
        query: period === null ? {} : { period },
      },
    },
  );
  if (data) {
    return data;
  }
  if (response.status === 422 && textOf(error, "detail") === "not_set_up") {
    return "not_set_up";
  }
  throw new Error(`GET reserve-plan-start answered ${response.status}`);
}

export async function readPlans(associationId: string): Promise<PlanRow[]> {
  const { data, response } = await api.GET(
    "/api/associations/{association_id}/reserve-plans",
    { params: { path: { association_id: associationId } } },
  );
  if (!data) {
    throw new Error(`GET reserve-plans answered ${response.status}`);
  }
  return data.items;
}

/** A saved plan, or null where the address names none. */
export async function readPlan(planId: string): Promise<PlanReading | null> {
  const { data, response } = await api.GET(
    "/api/reserve-plans/{reserve_plan_id}",
    { params: { path: { reserve_plan_id: planId } } },
  );
  if (data) {
    return data;
  }
  // 422 is an address whose last part is no id.
  if (response.status === 404 || response.status === 422) {
    return null;
  }
  throw new Error(`GET a reserve plan answered ${response.status}`);
}

/** Why nothing was worked out or saved. `code` is null where the server
 * refused the shape of what was sent, and names no rule. */
export type Refusal = {
  status: number;
  code: string | null;
  about: string | null;
};

export type Outcome<Result> =
  | { kind: "done"; result: Result }
  | { kind: "refused"; refusal: Refusal }
  // No answer came, or one that says nothing of what was sent.
  | { kind: "unknown" };

export async function workOut(
  associationId: string,
  body: WorkOutBody,
): Promise<Outcome<WorkOutAnswer>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/associations/{association_id}/reserve-plans/work-out",
      { params: { path: { association_id: associationId } }, body },
    );
    if (data) {
      return { kind: "done", result: data };
    }
    if (response.status >= 500) {
      return { kind: "unknown" };
    }
    // A rule of the handler is a text, and a rule of the body a list.
    return {
      kind: "refused",
      refusal: {
        status: response.status,
        code: response.status === 422 ? textOf(error, "detail") : null,
        about: textOf(error, "about"),
      },
    };
  } catch {
    return { kind: "unknown" };
  }
}

/** How often a save was carried out, by the person and the association. A
 * plan sent again after a lost answer has the key it had. One sent again
 * after it was saved is meant as the next version, and has a new one. */
const carriedOut = new Map<string, number>();

export async function savePlan(
  user: StaffUser,
  associationId: string,
  name: string,
  body: WorkOutBody,
): Promise<Outcome<{ reserve_plan_id: string; version: number }>> {
  const payload = { association_id: associationId, name, ...body };
  const saver = `${user.id} ${associationId}`;
  const times = carriedOut.get(saver) ?? 0;
  const key = keyFor(
    { userId: user.id, command: "save_reserve_plan", rowId: associationId },
    { times, payload },
  );
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/save_reserve_plan",
      { body: { idempotency_key: key, payload } },
    );
    if (data) {
      carriedOut.set(saver, times + 1);
      return { kind: "done", result: data.result };
    }
    const code = textOf(error, "error_code");
    if (response.status >= 500 && code === null) {
      return { kind: "unknown" };
    }
    return {
      kind: "refused",
      refusal: { status: response.status, code, about: null },
    };
  } catch {
    return { kind: "unknown" };
  }
}

/** A section of a document of the association, as the form offers it. */
export type SectionChoice = {
  document_id: string;
  section_number: string;
  title: string;
  heading: string;
  body: string;
  replaced: boolean;
};

async function sectionsInForce(documentId: string): Promise<SectionChoice[]> {
  const { data, response } = await api.GET("/api/documents/{document_id}", {
    params: { path: { document_id: documentId } },
  });
  if (!data) {
    throw new Error(`GET a document answered ${response.status}`);
  }
  return data.sections
    .filter((section) => section.replaced_by === null)
    .map((section) => ({
      document_id: data.id,
      section_number: section.number,
      title: data.title,
      heading: section.heading,
      body: section.body,
      replaced: false,
    }));
}

/** What the form shows of the association's documents: the sections in
 * force of its newest reserve study, null where none is on file, and those
 * of its declaration and bylaws. */
export type OnFile = {
  study: { title: string; sections: SectionChoice[] } | null;
  rules: SectionChoice[];
};

export async function readOnFile(associationId: string): Promise<OnFile> {
  const { data, response } = await api.GET(
    "/api/associations/{association_id}/documents",
    { params: { path: { association_id: associationId } } },
  );
  if (!data) {
    throw new Error(`GET documents answered ${response.status}`);
  }
  // The days and times are texts of one form, so their order is theirs.
  const age = (one: { effective_date: string; recorded_at: string }) =>
    `${one.effective_date} ${one.recorded_at}`;
  const [newest] = data.items
    .filter((one) => one.kind === "reserve_study")
    .sort((one, other) => (age(one) < age(other) ? 1 : -1));
  const governing = data.items.filter(
    (one) => one.kind === "declaration" || one.kind === "bylaws",
  );
  const [study, ...rules] = await Promise.all([
    newest === undefined ? Promise.resolve([]) : sectionsInForce(newest.id),
    ...governing.map((one) => sectionsInForce(one.id)),
  ]);
  return {
    study:
      newest === undefined
        ? null
        : { title: newest.title, sections: study ?? [] },
    rules: rules.flat(),
  };
}
