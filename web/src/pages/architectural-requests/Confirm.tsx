// What the owner will read, word for word, before it is recorded
// (docs/specs/m2-3-architectural-requests.md, "The form"). It is drawn by
// the component the owner's page has, `web/src/changeDecision.tsx`, with the
// owner's own pill, from what will be sent. The section's text is the
// document's own, so it is read first: nothing can be recorded that was not
// shown whole.
import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { ChangeDecision } from "../../changeDecision";
import { OWN_CHANGE, pillClass } from "../../states";
import { utcTitle } from "../../times";
import {
  type DecisionPayload,
  type Detail,
  isCorrection,
  type Section,
  standingOf,
} from "./reading";
import { KEPT_FOR_GOOD, TELL_THEM_YOURSELF } from "./words";

type DocumentData = components["schemas"]["DocumentOut"];

type Props = {
  /** The request as it was when the form was opened. */
  request: Detail;
  payload: DecisionPayload;
  blocked: boolean;
  onRecord: () => void;
  onBack: () => void;
  notice: ReactNode;
};

/** The day of a stored time by UTC, which is the day the owner's page
 * names. */
function utcDayOf(time: string): string | null {
  return utcTitle(time)?.split(" ")[0] ?? null;
}

/** The section as the owner's page has it, out of its document. */
function sectionOf(
  document: DocumentData | undefined,
  number: string | null | undefined,
): Section | null {
  const found = document?.sections.find((one) => one.number === number);
  return document === undefined || found === undefined
    ? null
    : {
        title: document.title,
        section_number: found.number,
        heading: found.heading,
        section_text: found.body,
        replaced: found.replaced_by !== null,
      };
}

export function Confirm({
  request,
  payload,
  blocked,
  onRecord,
  onBack,
  notice,
}: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);
  const documentId = payload.document_id ?? null;
  const document = useQuery({
    queryKey: ["document", documentId],
    enabled: documentId !== null,
    queryFn: async (): Promise<DocumentData> => {
      const { data, response } = await api.GET("/api/documents/{document_id}", {
        params: { path: { document_id: documentId ?? "" } },
      });
      if (!data) {
        throw new Error(`GET document answered ${response.status}`);
      }
      return data;
    },
  });
  const section = sectionOf(document.data, payload.section_number);
  const ready = documentId === null || section !== null;
  const correction = isCorrection(request);
  const standing = standingOf(request);
  const state =
    OWN_CHANGE[payload.outcome === "not_decided" ? "waiting" : payload.outcome];

  return (
    <section className="architectural-part architectural-confirm">
      <h3 className="architectural-title" ref={heading} tabIndex={-1}>
        What the owner will read
      </h3>
      {shown()}
      <p className="architectural-line">{KEPT_FOR_GOOD}</p>
      {correction && <p className="architectural-line">{TELL_THEM_YOURSELF}</p>}
      {notice}
      <div className="form-buttons">
        <button
          type="button"
          className="primary"
          disabled={blocked || !ready}
          onClick={onRecord}
        >
          Record it
        </button>
        <button
          type="button"
          className="quiet"
          disabled={blocked}
          onClick={onBack}
        >
          Back
        </button>
      </div>
    </section>
  );

  function shown() {
    if (ready) {
      return (
        <div className="architectural-preview">
          <span className={pillClass(state)}>{state.text}</span>
          <ChangeDecision
            outcome={payload.outcome}
            decided_by={payload.decided_by ?? null}
            decided_on={payload.decided_on ?? null}
            text={payload.text ?? null}
            section={section}
            association={request.association.name}
            company={request.company_name}
            corrects_shown_on={
              correction && standing !== null ? utcDayOf(standing.at) : null
            }
          />
        </div>
      );
    }
    if (document.isFetching) {
      return <p className="status">Loading the section…</p>;
    }
    return (
      <p className="error" role="alert">
        Could not load the section.{" "}
        <button type="button" onClick={() => document.refetch()}>
          Try again
        </button>
      </p>
    );
  }
}
