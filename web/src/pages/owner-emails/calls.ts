// What became of a request a form of the Owner emails page sent
// (docs/specs/m4-2-1-owner-emails.md, "The page"): one of its three
// commands, or the letter's reading, which is sent as a POST. A form hands
// `sent` the request it made through `web/src/api/client.ts`, and words
// what came back with `words.ts`.
import { api } from "../../api/client";
import type { Letter, LetterBody } from "./reading";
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
