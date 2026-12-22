// What the documents say, beside an open request
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"): the
// documents' own search of the request's association, already asked when the
// request is opened, which a person can change. Each result leads to its
// section on the documents page: a result holds a part of the text, and can
// leave out the very sentence that gives the time.
//
// While the form of a decision needs a section each result offers to be the
// one. A section an amendment has replaced is shown as replaced and is not
// offered: the command would refuse it.
//
// A title, a heading and a snippet are text and are shown as text.
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, type RefObject, useState } from "react";
import { Link } from "react-router";
import { api } from "../../api/client";
import { pillClass, SECTION } from "../../states";
import { snippetParts } from "../Documents";
import { sectionAddress } from "../owner-emails/reading";
import { FIRST_SEARCH, type Hit, MAX_QUERY_LENGTH } from "./reading";

/** The id of the heading, which the address of a link to it names. */
export const DOCUMENTS_SAY = "documents-say";

type Props = {
  associationId: string;
  /** The heading, where the links that lead here put the keyboard. */
  heading: RefObject<HTMLHeadingElement | null>;
  /** The section that was chosen, or null. */
  chosen: Hit | null;
  /** Chooses the section a result names; null while no form needs one. */
  onChoose: ((hit: Hit) => void) | null;
};

export function DocumentsSay({
  associationId,
  heading,
  chosen,
  onChoose,
}: Props) {
  const [text, setText] = useState(FIRST_SEARCH);
  // What was last asked for. Spaces only is no search.
  const [asked, setAsked] = useState(FIRST_SEARCH);

  const hits = useQuery({
    queryKey: ["architectural-section-search", associationId, asked],
    enabled: asked !== "",
    queryFn: async (): Promise<Hit[]> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/document-search",
        {
          params: {
            path: { association_id: associationId },
            query: { q: asked },
          },
        },
      );
      if (!data) {
        throw new Error(`GET document-search answered ${response.status}`);
      }
      return data.items;
    },
  });

  function search() {
    const wanted = text.trim();
    if (wanted !== "" && wanted === asked) {
      // The same words again: the sections are asked for afresh.
      void hits.refetch();
    }
    setAsked(wanted);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    search();
  }

  return (
    <section className="architectural-part architectural-documents">
      <h3
        className="architectural-title"
        id={DOCUMENTS_SAY}
        ref={heading}
        tabIndex={-1}
      >
        What the documents say
      </h3>
      <form className="architectural-search" onSubmit={submit}>
        <label>
          Search the documents
          <input
            type="search"
            maxLength={MAX_QUERY_LENGTH}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </label>
        {/* Not the form's own button, which is filled: what the pane is for
            is to record. Enter searches too. */}
        <button type="button" onClick={search}>
          Search
        </button>
      </form>
      {asked !== "" && results()}
    </section>
  );

  function results() {
    if (hits.data === undefined) {
      if (hits.isFetching) {
        return <p className="status">Searching…</p>;
      }
      return (
        <p className="error" role="alert">
          Could not search the documents.{" "}
          <button type="button" onClick={() => hits.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (hits.data.length === 0) {
      return <p className="status">Nothing found.</p>;
    }
    return (
      <ol className="architectural-hits">
        {hits.data.map((hit) => (
          <li
            key={`${hit.document_id} ${hit.number}`}
            className="architectural-hit"
          >
            {result(hit)}
          </li>
        ))}
      </ol>
    );
  }

  function result(hit: Hit) {
    const isChosen =
      chosen !== null &&
      chosen.document_id === hit.document_id &&
      chosen.number === hit.number;
    return (
      <>
        <p className="architectural-line">
          <Link
            className="row-link"
            to={sectionAddress(associationId, hit.document_id, hit.number)}
          >
            {hit.title}, section {hit.number}, {hit.heading}
          </Link>{" "}
          {hit.replaced && (
            <span className={pillClass(SECTION.replaced)}>
              {SECTION.replaced.text}
            </span>
          )}
        </p>
        <p className="architectural-snippet">
          {snippetParts(hit.snippet).map((part) =>
            part.marked ? (
              <mark className="architectural-mark" key={part.at}>
                {part.text}
              </mark>
            ) : (
              <span key={part.at}>{part.text}</span>
            ),
          )}
        </p>
        {onChoose !== null && !hit.replaced && (
          <button
            type="button"
            className="architectural-choose"
            aria-pressed={isChosen}
            onClick={() => onChoose(hit)}
          >
            Choose this section
          </button>
        )}
      </>
    );
  }
}
