// The addresses of the Reserve plan page, the keys its readings are kept
// under and who may save (docs/specs/f1-reserve-fund-planner.md, "The
// screens"). The addresses are written here and nowhere else.
import type { StaffUser } from "../../api/client";

type Role = StaffUser["role"];

// The roles the server lets save a plan. The server decides; this only
// chooses whether a button is drawn.
const MAY_SAVE: readonly Role[] = ["admin", "manager", "accountant"];

/** The person who is offered the form, or null. */
export function savingUser(
  user: StaffUser | null | undefined,
): StaffUser | null {
  return user && MAY_SAVE.includes(user.role) ? user : null;
}

/** The page of an association's plans, and a saved plan's own address. */
export function reservePlanAddress(
  associationId: string,
  planId?: string | null,
): string {
  const page = `/associations/${associationId}/reserve-plan`;
  return planId === undefined || planId === null ? page : `${page}/${planId}`;
}

export function plansKey(associationId: string): string[] {
  return ["reserve-plans", associationId];
}

/** The start of one month, or of the latest closed one for `null`. */
export function startKey(
  associationId: string,
  period: string | null,
): string[] {
  return ["reserve-plan-start", associationId, period ?? "latest"];
}

export function planKey(planId: string): string[] {
  return ["reserve-plan", planId];
}
