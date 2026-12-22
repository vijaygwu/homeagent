// The commands of the rule sheet
// (docs/specs/m5-1-association-onboarding.md): asking for a reading,
// recording rules, and deciding a group's proposal. The two that decide are
// the ones of every page.
import { api, type StaffUser } from "../../api/client";
import type { RuleGiven, Sheet } from "../../api/onboarding";
import { keyFor } from "../../idempotency";
import {
  approveDraft,
  rejectDraft,
  type Sent,
  sent,
} from "../owner-emails/calls";

export async function readSheet(associationId: string): Promise<Sheet | null> {
  const { data, response } = await api.GET(
    "/api/associations/{association_id}/rule-sheet",
    { params: { path: { association_id: associationId } } },
  );
  if (data) {
    return data;
  }
  // Not a failure: there is no such association in this company.
  if (response.status === 404 || response.status === 422) {
    return null;
  }
  throw new Error(`GET rule sheet answered ${response.status}`);
}

/** Asks for a reading. `after` is the last request there was: the same press
 * sent again is the same call, and a press after another reading is not. */
export function askForReading(
  user: StaffUser,
  associationId: string,
  after: string | null,
): Promise<Sent<unknown>> {
  const payload = { association_id: associationId };
  const key = keyFor(
    {
      userId: user.id,
      command: "request_sheet_reading",
      rowId: `${associationId} ${after ?? ""}`,
    },
    payload,
  );
  return sent(
    api.POST("/api/commands/request_sheet_reading", {
      body: { idempotency_key: key, payload },
    }),
  );
}

export function recordRules(
  user: StaffUser,
  associationId: string,
  rules: RuleGiven[],
): Promise<Sent<unknown>> {
  const payload = { association_id: associationId, rules };
  const key = keyFor(
    {
      userId: user.id,
      command: "record_association_rules",
      rowId: `${associationId} ${rules.map((one) => one.rule).join(" ")}`,
    },
    payload,
  );
  return sent(
    api.POST("/api/commands/record_association_rules", {
      body: { idempotency_key: key, payload },
    }),
  );
}

export function confirmGroup(user: StaffUser, proposalId: string) {
  return approveDraft(user, proposalId, proposalId);
}

export function dismissGroup(user: StaffUser, proposalId: string) {
  return rejectDraft(user, proposalId, proposalId);
}
