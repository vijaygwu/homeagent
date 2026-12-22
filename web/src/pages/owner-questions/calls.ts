// The calls that finish an owner's question or post an answer to it
// (docs/specs/m4-3-homeowner-assistant.md, "The commands"). Each goes out
// under a key by the person, the command and the question, so that the
// same call sent again has the key it had. How a call ended is worked out
// by the Owner emails page's `sent`.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { type Sent, sent } from "../owner-emails/calls";
import type {
  ClosePayload,
  Detail,
  PostPayload,
  ReplyPayload,
} from "./reading";

/** The answer the page showed, named only where it showed one: a person
 * may not reply past an answer they have not seen. */
function seen(answer: Detail["answer"]): { answer_seen?: string } {
  return answer === null ? {} : { answer_seen: answer.id };
}

/** Stores a person's reply, which the owner reads in the portal. */
export function sendReply(
  user: StaffUser,
  questionId: string,
  reply: string,
  answer: Detail["answer"],
): Promise<Sent<unknown>> {
  const payload: ReplyPayload = {
    question_id: questionId,
    reply,
    ...seen(answer),
  };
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
  answer: Detail["answer"],
): Promise<Sent<unknown>> {
  const payload: ClosePayload = { question_id: questionId, ...seen(answer) };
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

/** Posts an answer of the draft's picks with the figures the page showed,
 * as the person's own. */
export function postAnswer(
  user: StaffUser,
  question: Detail,
  picks: PostPayload["picks"],
): Promise<Sent<unknown>> {
  const payload: PostPayload = {
    question_id: question.id,
    unit_id: question.unit_id,
    association_id: question.association_id,
    picks,
  };
  const key = keyFor(
    { userId: user.id, command: "post_assistant_answer", rowId: question.id },
    payload,
  );
  return sent(
    api.POST("/api/commands/post_assistant_answer", {
      body: { idempotency_key: key, payload },
    }),
  );
}
