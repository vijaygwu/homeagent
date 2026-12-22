// The two calls a person records with (docs/specs/m2-3-architectural-requests.md,
// "The commands"). Each goes out under a key by the person, the command and
// the request, so that the same call sent again has the key it had. How a
// call ended is worked out by the Owner emails page's `sent`.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { type Sent, sent } from "../owner-emails/calls";
import type { DayPayload, DecisionPayload } from "./reading";

/** Records the day a request is to be decided by. `stood` is when the day
 * that stands was recorded, or undefined where there is none. It is part of
 * what the key is for: a day that stood before and is recorded again is
 * another call, and under its first key the server would answer with what it
 * did then and store nothing. */
export function sendDay(
  user: StaffUser,
  requestId: string,
  day: string,
  stood: string | undefined,
): Promise<Sent<unknown>> {
  const payload: DayPayload = { request_id: requestId, day };
  const key = keyFor(
    {
      userId: user.id,
      command: "record_architectural_decide_by_day",
      rowId: stood === undefined ? requestId : `${requestId} ${stood}`,
    },
    payload,
  );
  return sent(
    api.POST("/api/commands/record_architectural_decide_by_day", {
      body: { idempotency_key: key, payload },
    }),
  );
}

/** Records what was decided, or a correction of what was recorded. */
export function sendDecision(
  user: StaffUser,
  payload: DecisionPayload,
): Promise<Sent<unknown>> {
  const key = keyFor(
    {
      userId: user.id,
      command: "decide_architectural_request",
      rowId: payload.request_id,
    },
    payload,
  );
  return sent(
    api.POST("/api/commands/decide_architectural_request", {
      body: { idempotency_key: key, payload },
    }),
  );
}
