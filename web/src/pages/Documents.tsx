import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { useSession } from "../session";
import { pillClass, SECTION } from "../states";
import { AddDocument } from "./add-document/AddDocument";
import { useDocumentEntry } from "./add-document/entry";
import {
  ADD_A_DOCUMENT,
  ENTRY_NOT_KNOWN,
  ENTRY_OFF,
} from "./add-document/words";
import { KINDS, kindLabel } from "./documentKinds";

type DocumentList = components["schemas"]["DocumentListOut"];
type DocumentItem = components["schemas"]["DocumentItemOut"];
type DocumentData = components["schemas"]["DocumentOut"];
type DocumentSection = components["schemas"]["DocumentSectionOut"];
type Hit = components["schemas"]["DocumentHitOut"];

/** The longest text the search box takes, which is the server's limit. */
const MAX_QUERY_LENGTH = 200;

/** The markers the server puts around each matched word of a snippet. */
const MARK_START = "[[";
const MARK_STOP = "]]";

type SnippetPart = {
  text: string;
  marked: boolean;
  /** Where the part starts in the snippet, which no other part shares. */
  at: number;
};

/**
 * A snippet split on its markers: the words between a pair are marked, and
 * everything else is plain text. A marker with no partner is left as text.
 */
export function snippetParts(snippet: string): SnippetPart[] {
  const parts: SnippetPart[] = [];
  let at = 0;
  while (at < snippet.length) {
    const start = snippet.indexOf(MARK_START, at);
    const stop =
      start === -1 ? -1 : snippet.indexOf(MARK_STOP, start + MARK_START.length);
    if (stop === -1) {
      parts.push({ text: snippet.slice(at), marked: false, at });
      break;
    }
    if (start > at) {
      parts.push({ text: snippet.slice(at, start), marked: false, at });
    }
    parts.push({
      text: snippet.slice(start + MARK_START.length, stop),
      marked: true,
      at: start,
    });
    at = stop + MARK_STOP.length;
  }
  return parts;
}

/** The id of a section's element, which the part of an address after # names. */
function sectionAnchor(number: string): string {
  return `s-${number}`;
}

function documentPath(associationId: string, documentId: string): string {
  return `/associations/${associationId}/documents/${documentId}`;
}

function sectionPath(
  associationId: string,
  documentId: string,
  number: string,
): string {
  return `${documentPath(associationId, documentId)}#${sectionAnchor(number)}`;
}

type SearchBoxProps = {
  /** The text the address holds, which the box starts with. */
  asked: string;
  onSearch: (text: string) => void;
};

function SearchBox({ asked, onSearch }: SearchBoxProps) {
  const [text, setText] = useState(asked);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSearch(text.trim());
  }

  return (
    <form className="document-search" onSubmit={submit}>
      <label>
        Search the documents
        <input
          type="search"
          value={text}
          maxLength={MAX_QUERY_LENGTH}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <button type="submit">Search</button>
    </form>
  );
}

export function Documents() {
  const { associationId = "", documentId } = useParams();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // The search the address asks for. Spaces only is no search.
  const asked = (searchParams.get("q") ?? "").trim();
  const { data: user } = useSession();
  // The form that adds a document is open where the address says so, so that
  // the rule sheet can lead to it.
  const adding = searchParams.get("add") === "document";
  // Another form for each document that is added.
  const [form, setForm] = useState(0);
  const opener = useRef<HTMLButtonElement>(null);
  const wasAdding = useRef(false);
  useEffect(() => {
    // The keyboard's place goes back to the button once the form is gone.
    if (wasAdding.current && !adding) {
      opener.current?.focus();
    }
    wasAdding.current = adding;
  }, [adding]);

  // Whether this copy takes a document from a person: a hosted copy does
  // not, and says so to everyone.
  const entry = useDocumentEntry(user ? associationId : undefined);

  const list = useQuery({
    queryKey: ["documents", associationId],
    queryFn: async (): Promise<DocumentList | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/documents",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not a failure: there is no such association in this company.
        return null;
      }
      throw new Error(`GET documents answered ${response.status}`);
    },
  });

  // With no document chosen, the first of the list is shown.
  const chosenId = documentId ?? list.data?.items[0]?.id;
  const chosen = useQuery({
    queryKey: ["document", chosenId],
    enabled: chosenId !== undefined,
    queryFn: async (): Promise<DocumentData | null> => {
      const { data, response } = await api.GET("/api/documents/{document_id}", {
        params: { path: { document_id: chosenId ?? "" } },
      });
      if (data) {
        return data;
      }
      if (response.status === 404) {
        return null;
      }
      throw new Error(`GET document answered ${response.status}`);
    },
  });

  const hits = useQuery({
    queryKey: ["document-search", associationId, asked],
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

  // The section the address names after #, once the document is shown. A
  // section is in the page only when the document and the list are both
  // there, in whichever order they arrived, so the scroll waits for both.
  // Whether the list is there is all it asks of the list: a list that is
  // read again with another answer scrolls nothing more.
  const shown = chosen.data;
  const listed = list.data !== undefined && list.data !== null;
  const anchor = decodeURIComponent(location.hash.slice(1));
  useEffect(() => {
    if (!shown || !listed || anchor === "") {
      return;
    }
    const section = document.getElementById(anchor);
    if (section) {
      section.scrollIntoView();
      section.focus({ preventScroll: true });
    }
  }, [shown, listed, anchor]);

  /** Put the search in the address, or take it out; the rest stays. */
  function search(text: string) {
    navigate({
      pathname: location.pathname,
      search: text === "" ? "" : `?${new URLSearchParams({ q: text })}`,
      hash: location.hash,
    });
  }

  /** Opens the form or closes it: the address alone says which. */
  function show(shown: boolean) {
    const after = new URLSearchParams(searchParams);
    if (shown) {
      after.set("add", "document");
    } else {
      after.delete("add");
    }
    navigate({ search: after.toString() }, { replace: true });
  }

  return (
    <section>
      <h1>Documents</h1>
      {content()}
    </section>
  );

  function content() {
    if (list.data === undefined) {
      if (list.isFetching) {
        return <p className="status">Loading documents…</p>;
      }
      return (
        <p className="error" role="alert">
          Could not load the documents.{" "}
          <button type="button" onClick={() => list.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (list.data === null) {
      return <p className="status">No such association or document.</p>;
    }
    const items = list.data.items;
    return (
      <>
        {/* Made anew when the address asks for another search, so that the
            box always starts with what the address holds. */}
        <SearchBox key={asked} asked={asked} onSearch={search} />
        {add(items)}
        <div className="documents-layout">
          <nav className="documents-list" aria-label="Documents">
            {asked === "" ? documentList(items) : searchResults()}
          </nav>
          <div className="document-shown">{shownDocument()}</div>
        </div>
      </>
    );
  }

  /** The button that opens the form, or what stands in its place. */
  function add(items: DocumentItem[]) {
    if (!user || entry.data === null) {
      return null;
    }
    if (entry.data === undefined) {
      return entry.isError && !entry.isFetching ? (
        <p className="error" role="alert">
          {ENTRY_NOT_KNOWN}{" "}
          <button type="button" onClick={() => entry.refetch()}>
            Try again
          </button>
        </p>
      ) : null;
    }
    if (!entry.data.open) {
      return <p className="add-document-off">{ENTRY_OFF}</p>;
    }
    if (user.role !== "admin" && user.role !== "manager") {
      return null;
    }
    return (
      <>
        {!adding && (
          <p className="add-document-open">
            <button type="button" ref={opener} onClick={() => show(true)}>
              {ADD_A_DOCUMENT}
            </button>
          </p>
        )}
        <AddDocument
          key={`${associationId} ${form}`}
          user={user}
          associationId={associationId}
          documents={items}
          open={adding}
          onReadList={async () => {
            const read = await list.refetch();
            return read.isError
              ? null
              : (read.data?.items.map((one) => one.title) ?? null);
          }}
          onClose={() => show(false)}
          onAdded={(id) => {
            setForm((now) => now + 1);
            void list.refetch();
            // A document says by which others it is amended, and the rule
            // sheet that one was added.
            void queryClient.invalidateQueries({ queryKey: ["document"] });
            void queryClient.invalidateQueries({ queryKey: ["rule-sheet"] });
            navigate(documentPath(associationId, id));
          }}
        />
      </>
    );
  }

  function documentList(items: DocumentItem[]) {
    if (items.length === 0) {
      return <p className="status">No documents yet.</p>;
    }
    const titles = new Map(items.map((item) => [item.id, item.title]));
    return KINDS.filter(({ kind }) =>
      items.some((item) => item.kind === kind),
    ).map(({ kind, label }) => (
      <section key={kind}>
        <h3>{label}</h3>
        <ul>
          {items
            .filter((item) => item.kind === kind)
            .map((item) => (
              <li key={item.id}>
                <Link
                  className="row-link"
                  to={documentPath(associationId, item.id)}
                  aria-current={item.id === chosenId ? "page" : undefined}
                >
                  {item.title}
                </Link>
                {item.amends_document_id !== null && (
                  <p className="document-relation">
                    Amends{" "}
                    <Link
                      to={documentPath(associationId, item.amends_document_id)}
                    >
                      {titles.get(item.amends_document_id) ??
                        "another document"}
                    </Link>
                  </p>
                )}
                {item.amended_by.map((amendmentId) => (
                  <p className="document-relation" key={amendmentId}>
                    Amended by{" "}
                    <Link to={documentPath(associationId, amendmentId)}>
                      {titles.get(amendmentId) ?? "an amendment"}
                    </Link>
                  </p>
                ))}
              </li>
            ))}
        </ul>
      </section>
    ));
  }

  function searchResults() {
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
      <ol className="document-hits">
        {hits.data.map((hit) => (
          <li key={`${hit.document_id} ${hit.number}`}>
            {/* A hit's address holds no search: following it brings the
                list back. */}
            <Link
              className="row-link"
              to={sectionPath(associationId, hit.document_id, hit.number)}
            >
              <span className="hit-title">{hit.title}</span>{" "}
              <span className="hit-section">
                {hit.replaced && (
                  <>
                    <span className={`replaced ${pillClass(SECTION.replaced)}`}>
                      {SECTION.replaced.text}
                    </span>{" "}
                  </>
                )}
                {hit.number} {hit.heading}
              </span>
            </Link>
            <p className="hit-snippet">
              {snippetParts(hit.snippet).map((part) =>
                part.marked ? (
                  <mark key={part.at}>{part.text}</mark>
                ) : (
                  <span key={part.at}>{part.text}</span>
                ),
              )}
            </p>
          </li>
        ))}
      </ol>
    );
  }

  function shownDocument() {
    if (chosenId === undefined) {
      // An association with no document has none to show.
      return null;
    }
    if (chosen.data === undefined) {
      if (chosen.isFetching) {
        return <p className="status">Loading documents…</p>;
      }
      return (
        <p className="error" role="alert">
          Could not load the documents.{" "}
          <button type="button" onClick={() => chosen.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    // A document that does not exist, and one of another association than
    // the address names, are the same to the reader.
    if (chosen.data === null || chosen.data.association_id !== associationId) {
      return <p className="status">No such association or document.</p>;
    }
    const data = chosen.data;
    return (
      <article aria-labelledby="document-title">
        <h3 id="document-title">{data.title}</h3>
        <p className="document-meta">
          <span>{kindLabel(data.kind)}</span>
          {" · "}
          <span>{dayInWords(data.effective_date)}</span>
        </p>
        {data.sections.map((section) => (
          <DocumentSectionView
            key={section.number}
            associationId={associationId}
            section={section}
          />
        ))}
      </article>
    );
  }
}

type SectionProps = { associationId: string; section: DocumentSection };

function DocumentSectionView({ associationId, section }: SectionProps) {
  const headingId = `${sectionAnchor(section.number)}-heading`;
  return (
    // The element the address names after #: it takes the focus when the
    // page scrolls to it, and is not a stop of the Tab key.
    <section
      className="document-section"
      id={sectionAnchor(section.number)}
      tabIndex={-1}
      aria-labelledby={headingId}
    >
      <h4 id={headingId}>
        <span className="section-number">{section.number}</span>{" "}
        {section.heading}
      </h4>
      {section.replaced_by !== null && (
        // The old words are still shown, and never as the rule in force.
        <p className="replaced-by">
          Replaced by{" "}
          <Link
            to={sectionPath(
              associationId,
              section.replaced_by.document_id,
              section.number,
            )}
          >
            {section.replaced_by.title}
          </Link>
        </p>
      )}
      <div className="document-body">{section.body}</div>
    </section>
  );
}
