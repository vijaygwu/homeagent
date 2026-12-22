// What became of a request a form of the Owner emails page sent
// (docs/specs/m4-2-1-owner-emails.md, "The page"): one of its three
// commands, or the letter's reading, which is sent as a POST. A form hands
// `sent` the request it made through `web/src/api/client.ts`, and words
// what came back with `words.ts`.
//
// And the two calls that decide the proposal a draft of the Owner reply
// agent waits as (docs/specs/m4-2-2-owner-reply-agent.md, "The page"):
// `approve_proposal`, which finalizes the reply as it was drafted, and
// `reject_proposal`, with the reason a person's own act gives it.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import type {
  ApprovePayload,
  Letter,
  LetterBody,
  RejectPayload,
} from "./reading";
import type { Refused } from "./words";

/** How a request ended. */
export type Sent<Result> =
  | { kind: "done"; result: Result }
  // The server answered, and nothing was carried out.
  | { kind: "refused"; refused: Refused }
  // No answer came: the connection failed or timed out, so a command may
  // or may not have been carried out.
  | { kind: "unknown" };

/** A text an answer's body holds under a name, if it holds one there. */
function textOf(body: unknown, name: string): string | undefined {
  if (typeof body !== "object" || body === null) {
    return undefined;
  }
  const value = (body as Record<string, unknown>)[name];
  return typeof value === "string" && value !== "" ? value : undefined;
}

/** The code in the body of an answer that is no success, if the body
 * holds one. */
export function codeOf(body: unknown): string | undefined {
  return textOf(body, "error_code");
}

/** A refusal, from the answer's status and what its body holds. */
function refusedBy(response: Response, body: unknown): Refused {
  return {
    status: response.status,
    code: textOf(body, "error_code"),
    detail: textOf(body, "detail"),
  };
}

/** What `api.POST` gives for a command. */
type Answered<Result> = {
  data?: { result: Result };
  error?: unknown;
  response: Response;
};

/**
 * How a command ended, from the request a form made. A replayed call is
 * answered as one that was carried out, and a request that fails with no
 * answer is `unknown`, and never thrown.
 */
export async function sent<Result>(
  request: PromiseLike<Answered<Result>>,
): Promise<Sent<Result>> {
  try {
    const { data, error, response } = await request;
    return data
      ? { kind: "done", result: data.result }
      : { kind: "refused", refused: refusedBy(response, error) };
  } catch {
    return { kind: "unknown" };
  }
}

/**
 * Approves the proposal a draft waits as: one call of `approve_proposal`,
 * which carries `finalize_owner_reply` out as the person, with the parts
 * and the digest the proposal stored. The scope of its key is the person,
 * the command and the email, so the same call sent again goes out under
 * the key it had.
 */
export function approveDraft(
  user: StaffUser,
  emailId: string,
  proposalId: string,
): Promise<Sent<unknown>> {
  const payload: ApprovePayload = { proposal_id: proposalId };
  const key = keyFor(
    { userId: user.id, command: "approve_proposal", rowId: emailId },
    payload,
  );
  return sent(
    api.POST("/api/commands/approve_proposal", {
      body: { idempotency_key: key, payload },
    }),
  );
}

/**
 * Rejects the proposal a draft waits as, with the reason a person's own
 * act gives it, or with none where the rejection is the act: one call of
 * `reject_proposal`, under a key by the person, the command and the email.
 */
export function rejectDraft(
  user: StaffUser,
  emailId: string,
  proposalId: string,
  reason?: string,
): Promise<Sent<unknown>> {
  const payload: RejectPayload = {
    proposal_id: proposalId,
    ...(reason === undefined ? {} : { reason }),
  };
  const key = keyFor(
    { userId: user.id, command: "reject_proposal", rowId: emailId },
    payload,
  );
  return sent(
    api.POST("/api/commands/reject_proposal", {
      body: { idempotency_key: key, payload },
    }),
  );
}

/**
 * The letter `finalize_owner_reply` would make of a body, or the refusal
 * the command would end with: the letter's reading, which writes nothing.
 */
export async function readLetter(
  emailId: string,
  body: LetterBody,
): Promise<Sent<Letter>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/owner-emails/{email_id}/letter",
      { params: { path: { email_id: emailId } }, body },
    );
    return data
      ? { kind: "done", result: data }
      : { kind: "refused", refused: refusedBy(response, error) };
  } catch {
    return { kind: "unknown" };
  }
}
