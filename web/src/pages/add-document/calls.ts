// What the form that adds a document asks the server
// (docs/specs/m5-1-association-onboarding.md): how a text splits and what an
// amendment's sections replace, which store nothing, and the one command
// that records the document.
import { api, type StaffUser } from "../../api/client";
import type { Amends, Pdf, Split, SplitAsked } from "../../api/onboarding";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import { type Sent, sent } from "../owner-emails/calls";

export type DocumentPayload = components["schemas"]["RecordDocumentPayload"];

/** The code a refused reading holds: the two readings answer it as their
 * `detail`, and a command as its `error_code`. */
function codeOf(body: unknown): string | undefined {
  const { detail } = (body ?? {}) as { detail?: unknown };
  return typeof detail === "string" ? detail : undefined;
}

export async function askSplit(
  associationId: string,
  body: SplitAsked,
): Promise<Sent<Split>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/associations/{association_id}/document-sections",
      { params: { path: { association_id: associationId } }, body },
    );
    return data
      ? { kind: "done", result: data }
      : {
          kind: "refused",
          refused: {
            status: response.status,
            code: codeOf(error),
            detail: undefined,
          },
        };
  } catch {
    return { kind: "unknown" };
  }
}

/** A PDF's text, or why it was refused, with how much there was too much of. */
export async function askPdf(
  associationId: string,
  file: File,
  signal: AbortSignal,
): Promise<{ answer: Sent<Pdf>; number: number | null }> {
  try {
    // The bytes and nothing else: a file sent as it is would carry its name in
    // a form, and could carry a kind of its own.
    const bytes = await file.arrayBuffer();
    const { data, error, response } = await api.POST(
      "/api/associations/{association_id}/document-pdf",
      {
        params: { path: { association_id: associationId } },
        headers: { "Content-Type": "application/pdf" },
        body: "",
        bodySerializer: () => bytes,
        signal,
      },
    );
    if (data) {
      return { answer: { kind: "done", result: data }, number: null };
    }
    const { number } = (error ?? {}) as { number?: unknown };
    return {
      answer: {
        kind: "refused",
        refused: {
          status: response.status,
          code: codeOf(error),
          detail: undefined,
        },
      },
      number: typeof number === "number" ? number : null,
    };
  } catch {
    return { answer: { kind: "unknown" }, number: null };
  }
}

/** What each of these sections does to the document that is amended, in the
 * order they are given. */
export async function askAmending(
  associationId: string,
  amendsDocumentId: string,
  sections: { number: string; body: string }[],
): Promise<Amends[]> {
  const { data, response } = await api.POST(
    "/api/associations/{association_id}/amendment-sections",
    {
      params: { path: { association_id: associationId } },
      body: { amends_document_id: amendsDocumentId, sections },
    },
  );
  if (!data) {
    throw new Error(`POST amendment sections answered ${response.status}`);
  }
  return data.items;
}

/**
 * How a command ended whose second copy could never be taken back. An answer
 * of 500 or more with no code of the server's own is a gateway's: the call
 * may have been carried out behind it, so what became of it is not known.
 * The server's own failure carries a code, and nothing of it is stored.
 */
export async function sentForGood<Result>(
  request: Parameters<typeof sent<Result>>[0],
): Promise<Sent<Result>> {
  const answer = await sent(request);
  return answer.kind === "refused" &&
    answer.refused.status >= 500 &&
    answer.refused.code === undefined
    ? { kind: "unknown" }
    : answer;
}

/** Records the document. `form` names the form that was opened, so that the
 * same press sent again is the same call, and a document added later with the
 * same text is another. */
export function sendDocument(
  user: StaffUser,
  form: string,
  payload: DocumentPayload,
): Promise<Sent<components["schemas"]["RecordDocumentResult"]>> {
  const key = keyFor(
    { userId: user.id, command: "record_document", rowId: form },
    payload,
  );
  return sentForGood(
    api.POST("/api/commands/record_document", {
      body: { idempotency_key: key, payload },
    }),
  );
}
