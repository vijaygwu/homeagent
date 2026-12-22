// The two calls that finish an owner's question
// (docs/specs/m4-3-homeowner-assistant.md, "The commands"). Each goes out
// under a key by the person, the command and the question, so that the
// same call sent again has the key it had. How a call ended is worked out
// by the Owner emails page's `sent`.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { type Sent, sent } from "../owner-emails/calls";
import type { ClosePayload, ReplyPayload } from "./reading";

/** Stores a person's reply, which the owner reads in the portal. */
export function sendReply(
  user: StaffUser,
  questionId: string,
  reply: string,
): Promise<Sent<unknown>> {
  const payload: ReplyPayload = { question_id: questionId, reply };
  const key = keyFor(
    { userId: user.id, command: "reply_to_owner_question", rowId: questionId },
    payload,
  );
  return sent(
    api.POST("/api/commands/reply_to_owner_question", {
      body: { idempotency_key: key, payload },
    }),
  );
}

/** Closes a question without a reply. */
export function sendClose(
  user: StaffUser,
  questionId: string,
): Promise<Sent<unknown>> {
  const payload: ClosePayload = { question_id: questionId };
  const key = keyFor(
    { userId: user.id, command: "close_owner_question", rowId: questionId },
    payload,
  );
  return sent(
    api.POST("/api/commands/close_owner_question", {
      body: { idempotency_key: key, payload },
    }),
  );
}
