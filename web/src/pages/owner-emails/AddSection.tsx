// The search that adds a section to an answer of a reply
// (docs/specs/m4-2-1-owner-emails.md, "The reply's form"): the documents'
// own search, of the chosen association. A result an amendment has
// replaced is shown as replaced and cannot be added: the command would
// refuse it.
//
// It stands inside the reply's form, which is a form already, so it is no
// form of its own: its box sends the search on Enter, and never the reply.
//
// A title, a heading and a snippet are text and are shown as text.
import { useQuery } from "@tanstack/react-query";
import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import { pillClass, SECTION } from "../../states";
import { snippetParts } from "../Documents";
import { type Hit, MAX_QUERY_LENGTH } from "./reading";

type Props = {
  associationId: string;
  /** Adds the section a result names, and closes the search. */
  onAdd: (hit: Hit) => void;
  /** Closes the search. Nothing is added. */
  onClose: () => void;
};

export function AddSection({ associationId, onAdd, onClose }: Props) {
  // The keyboard's place is put in the box when the search opens.
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => {
    box.current?.focus();
  }, []);
  const [text, setText] = useState("");
  // What was last asked for. Spaces only is no search.
  const [asked, setAsked] = useState("");

  const hits = useQuery({
    queryKey: ["owner-email-section-search", associationId, asked],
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

  function onKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      // Enter searches. It never sends the form the search stands in.
      event.preventDefault();
      search();
    }
  }

  return (
    <div className="owner-email-search">
      <label>
        Search the documents
        <input
          className="owner-email-field"
          ref={box}
          type="search"
          maxLength={MAX_QUERY_LENGTH}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKey}
        />
      </label>
      <div className="form-buttons">
        <button type="button" onClick={search}>
          Search
        </button>
        <button type="button" className="quiet" onClick={onClose}>
          Close the search
        </button>
      </div>
      {asked !== "" && results()}
    </div>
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
      <ol className="owner-email-hits">
        {hits.data.map((hit) => (
          <li key={`${hit.document_id} ${hit.number}`}>
            <p className="owner-email-hit">
              <span className="owner-email-hit-title">{hit.title}</span>{" "}
              {hit.replaced && (
                <>
                  <span className={`replaced ${pillClass(SECTION.replaced)}`}>
                    {SECTION.replaced.text}
                  </span>{" "}
                </>
              )}
              <span className="owner-email-hit-section">
                {hit.number} {hit.heading}
              </span>
            </p>
            <p className="owner-email-hit-snippet">
              {snippetParts(hit.snippet).map((part) =>
                part.marked ? (
                  <mark key={part.at}>{part.text}</mark>
                ) : (
                  <span key={part.at}>{part.text}</span>
                ),
              )}
            </p>
            {/* A replaced section is still shown, and is never offered as
                a source. */}
            {!hit.replaced && (
              <button type="button" onClick={() => onAdd(hit)}>
                Add this section
              </button>
            )}
          </li>
        ))}
      </ol>
    );
  }
}
