// The form that adds a document to an association
// (docs/specs/m5-1-association-onboarding.md, "The two forms"), in two
// steps: what the document is and its text, pasted; then its sections, each
// shown before anything is saved. The server splits the text and stores
// nothing; one command, `record_document`, saves the whole document.
//
// What was pasted is kept through every refusal and every failure, while the
// form is closed, and while the person is on another page (`drafts.ts`). No
// section of an amendment is saved until a person ticked what it does.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import type { StaffUser } from "../../api/client";
import type { Amends, SplitQuestion } from "../../api/onboarding";
import type { components } from "../../api/schema";
import { type DocumentKind, KINDS, oneOfKind } from "../documentKinds";
import { clean } from "../owner-emails/words";
import {
  askAmending,
  askSplit,
  type DocumentPayload,
  sendDocument,
} from "./calls";
import {
  beginSection,
  canJoin,
  changeHeading,
  changeNumber,
  documentProblems,
  endHeadingAt,
  hasNoHeading,
  isNumber,
  isSection,
  isTicked,
  joinWithAbove,
  lookKey,
  MOST_BYTES,
  MOST_TITLE,
  type Piece,
  piecesOf,
  problemsOf,
  sayNoHeading,
  sayNoHeadings,
  sectionsOf,
  setTick,
} from "./draft";
import { type Answers, change, heldOf, letGo, useHeld } from "./drafts";
import { useAskOnLeaving } from "./leaving";
import {
  type Amended,
  type Changes,
  LooseCard,
  SectionCard,
} from "./SectionCard";
import {
  ADD_A_DOCUMENT,
  AGAIN_UNDER_EACH,
  CONTENTS_QUESTION,
  DRAFT_KEPT,
  documentProblemWords,
  FOR_GOOD,
  isToPutRight,
  LEAVE_AS_IT_IS,
  LEAVE_OUT_CONTENTS,
  LIST_NOT_READ,
  listedWords,
  NOT_KNOWN,
  NOT_LOOKED,
  NOT_SPLIT,
  NOTHING_TO_AMEND,
  noneHasOne,
  ONLY_A_PART,
  refusalWords,
  SAVE,
  SHOW_SECTIONS,
  SPLIT_AGAIN,
  SPLITTING_LOSES,
  savedAs,
  tooLongWords,
  twiceQuestion,
  waitsWords,
} from "./words";

type Item = components["schemas"]["DocumentItemOut"];
const NOTHING_ANSWERED: Answers = { contents: null, twice: [] };

type Props = {
  user: StaffUser;
  associationId: string;
  documents: readonly Item[];
  /** Whether the form is drawn. What was typed stays while it is not. */
  open: boolean;
  /** Reads the list again, and gives its titles, or null where it could not
   * be read. */
  onReadList: () => Promise<string[] | null>;
  onClose: () => void;
  onAdded: (documentId: string) => void;
};

export function AddDocument({
  user,
  associationId,
  documents,
  open,
  onReadList,
  onClose,
  onAdded,
}: Props) {
  const owner = useMemo(
    () => ({ userId: user.id, associationId }),
    [user.id, associationId],
  );
  // What was typed is held beside the page, so that leaving it and coming
  // back lose nothing.
  const {
    form,
    kind,
    title,
    day,
    amendsId,
    text,
    draft,
    step,
    said,
    busy,
    unknown,
    told,
    splitting,
    looks,
  } = useHeld(owner);
  const queryClient = useQueryClient();
  // An answer can come after the person left the page.
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);
  const first = useRef<HTMLSelectElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  // The piece that takes the keyboard's place once the page is drawn again.
  const [goTo, setGoTo] = useState<number | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    if (step === "text") {
      first.current?.focus();
    } else {
      heading.current?.focus();
    }
  }, [open, step]);
  useEffect(() => {
    if (goTo !== null) {
      document.getElementById(`draft-section-${goTo}`)?.focus();
      setGoTo(null);
    }
  }, [goTo]);

  useAskOnLeaving(
    clean(text) !== "",
    `/associations/${associationId}/documents`,
  );
  const held = busy || unknown;

  const amendable = documents.filter((one) => one.kind !== "amendment");
  const amended = amendable.find((one) => one.id === amendsId) ?? null;
  const ofAmendment = kind === "amendment";
  const sections = draft === null ? [] : sectionsOf(draft.pieces);
  const unlooked =
    ofAmendment && draft !== null && draft.question === null
      ? sections.filter(
          (one) => isNumber(one.number) && !looks.has(lookKey(one)),
        )
      : [];
  const look = useQuery({
    queryKey: [
      "amendment-sections",
      associationId,
      draft?.amends,
      unlooked.map(lookKey),
    ],
    enabled: open && step === "sections" && unlooked.length > 0,
    queryFn: async () => {
      const items = await askAmending(
        associationId,
        draft?.amends ?? "",
        unlooked.map((one) => ({
          number: one.number.trim(),
          body: one.body,
        })),
      );
      return unlooked.map(
        (one, at) => [lookKey(one), items[at]] as [string, Amends],
      );
    },
  });
  const looked = look.data;
  useEffect(() => {
    if (looked !== undefined) {
      change(owner, form, ({ looks: now }) => ({
        looks: new Map([...now, ...looked]),
      }));
    }
  }, [looked, owner, form]);

  if (!open) {
    return clean(text) === "" ? null : (
      <p className="add-document-off">{DRAFT_KEPT}</p>
    );
  }

  function put(to: Parameters<typeof change>[2]) {
    change(owner, form, to);
  }
  /** Two presses can come before the page is drawn again. */
  function isSending(): boolean {
    return heldOf(owner).busy;
  }

  /** Whether a section needs a person before the document can be saved. */
  function needsPerson(section: (typeof sections)[number]): boolean {
    if (problemsOf(section, sections).length > 0) {
      return true;
    }
    if (!ofAmendment) {
      return false;
    }
    const amends = looks.get(lookKey(section));
    return amends === undefined || !isTicked(section, amends);
  }
  const untitled = sections.filter(hasNoHeading).length;
  const waiting = sections.filter(needsPerson).length;
  const whole = documentProblems(sections);
  const canSave =
    draft !== null &&
    draft.question === null &&
    whole.length === 0 &&
    waiting === 0 &&
    !busy;

  /** Splits the text, or asks first where that would lose what a person
   * changed. */
  function splitOrAsk(answers: Answers) {
    if (draft?.edited) {
      put({ said: null, splitting: answers });
    } else {
      void split(answers);
    }
  }

  /** Splits the text with the answers so far. */
  async function split(answers: Answers) {
    if (isSending() || unknown) {
      return;
    }
    put({ splitting: null, busy: true, said: null });
    const sent = clean(text);
    const amends = ofAmendment ? amendsId : null;
    const answer = await askSplit(associationId, {
      text: sent,
      amends_document_id: amends,
      ...answers,
    });
    if (answer.kind === "done") {
      const { sections: found, question } = answer.result;
      put({
        busy: false,
        step: "sections",
        looks: new Map(
          found.flatMap((one) =>
            one.amends === null
              ? []
              : [[lookKey(one), one.amends] as [string, Amends]],
          ),
        ),
        draft: {
          text: sent,
          amends,
          answers,
          question,
          pieces: piecesOf(answer.result, sent),
          edited: false,
        },
      });
    } else {
      put({
        busy: false,
        said:
          answer.kind === "refused" && answer.refused.status === 403
            ? refusalWords(answer.refused)
            : NOT_SPLIT,
      });
    }
  }

  function showSections(event: FormEvent) {
    event.preventDefault();
    if (held) {
      return;
    }
    const bytes = new TextEncoder().encode(clean(text)).length;
    if (bytes > MOST_BYTES) {
      put({ said: tooLongWords(bytes, MOST_BYTES) });
      return;
    }
    if (clean(text) === "" || clean(title) === "") {
      return;
    }
    // The same text of the same document keeps what was made of it.
    if (
      draft !== null &&
      draft.text === clean(text) &&
      draft.amends === (ofAmendment ? amendsId : null)
    ) {
      put({ said: null, splitting: null, step: "sections" });
      return;
    }
    splitOrAsk(NOTHING_ANSWERED);
  }

  async function save() {
    if (!canSave || kind === "" || isSending()) {
      return;
    }
    put({ busy: true, said: null, told: false });
    const payload: DocumentPayload = {
      association_id: associationId,
      kind,
      title: clean(title),
      effective_date: day,
      amends_document_id: ofAmendment ? amendsId : null,
      sections: sections.map((one) => ({
        number: one.number.trim(),
        heading: one.heading.trim(),
        body: one.body.trim(),
      })),
    };
    const answer = await sendDocument(user, form, payload);
    if (answer.kind === "done") {
      letGo(owner, form);
      if (here.current) {
        onAdded(answer.result.document_id);
      } else {
        // The person is on another page: it stays, and what is read next has
        // the document.
        for (const read of ["documents", "document", "rule-sheet"]) {
          void queryClient.invalidateQueries({ queryKey: [read] });
        }
      }
      return;
    }
    if (answer.kind === "unknown") {
      put({ busy: false, unknown: true, said: NOT_KNOWN });
      return;
    }
    put({
      busy: false,
      unknown: false,
      said: refusalWords(answer.refused),
      ...(isToPutRight(answer.refused) ? { step: "text" as const } : {}),
    });
  }

  /** Closes the form. Where the result of a press is not known the list is
   * read first, and the person is told what it says and what to do. */
  async function close() {
    if (isSending()) {
      return;
    }
    if (!unknown || told) {
      onClose();
      return;
    }
    put({ busy: true, said: null });
    const titles = await onReadList();
    put({
      busy: false,
      told: titles !== null,
      said:
        titles === null
          ? LIST_NOT_READ
          : listedWords(clean(title), titles.includes(clean(title))),
    });
  }

  function edit(make: (pieces: readonly Piece[]) => Piece[]) {
    put(({ draft: now }) =>
      now === null
        ? {}
        : { draft: { ...now, pieces: make(now.pieces), edited: true } },
    );
  }
  const changes: Changes = {
    number: (id, number) => edit((now) => changeNumber(now, id, number)),
    heading: (id, words) => edit((now) => changeHeading(now, id, words)),
    noHeading: (id) => {
      edit((now) => sayNoHeading(now, id));
      setGoTo(id);
    },
    tick: (id, tick) => edit((now) => setTick(now, id, tick)),
    endHeading: (id, at) => {
      edit((now) => endHeadingAt(now, id, at));
      setGoTo(id);
    },
    join: (id) => {
      const at = draft?.pieces.findIndex((one) => one.id === id) ?? -1;
      const above = draft?.pieces.slice(0, at).filter(isSection).at(-1);
      edit((now) => joinWithAbove(now, id));
      setGoTo(above?.id ?? null);
    },
    begin: (id, at, given) => {
      const most = Math.max(...(draft?.pieces ?? []).map((one) => one.id));
      edit((now) => beginSection(now, id, at, given));
      setGoTo(most + 1);
    },
  };

  return (
    <div className="add-document">
      {step === "text" ? textStep() : sectionsStep()}
    </div>
  );

  function notice() {
    return (
      said !== null && (
        <p className="error" role="alert">
          {said}
        </p>
      )
    );
  }

  /** Asked before a split that would lose what a person changed. */
  function splitQuestion() {
    return (
      splitting !== null && (
        <div className="add-document-question" role="alert">
          <p className="add-document-line">{SPLITTING_LOSES}</p>
          <div className="form-buttons">
            <button
              type="button"
              disabled={held}
              onClick={() => void split(splitting)}
            >
              {SPLIT_AGAIN}
            </button>
            <button
              type="button"
              className="quiet"
              disabled={held}
              onClick={() => put({ splitting: null })}
            >
              {LEAVE_AS_IT_IS}
            </button>
          </div>
        </div>
      )
    );
  }

  function closeButton() {
    return (
      <button
        type="button"
        className="quiet"
        disabled={busy}
        onClick={() => void close()}
      >
        Close
      </button>
    );
  }

  function textStep() {
    return (
      <form className="add-document-form" onSubmit={showSections}>
        <h2>{ADD_A_DOCUMENT}</h2>
        <label>
          Kind
          <select
            className="add-document-field"
            ref={first}
            required
            value={kind}
            disabled={busy}
            onChange={(event) =>
              put({ kind: event.target.value as DocumentKind })
            }
          >
            <option value="">Choose one</option>
            {KINDS.map((one) => (
              <option key={one.kind} value={one.kind}>
                {oneOfKind(one.kind)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Title
          <input
            className="add-document-field"
            type="text"
            required
            maxLength={MOST_TITLE}
            value={title}
            disabled={busy}
            onChange={(event) => put({ title: event.target.value })}
          />
        </label>
        <label>
          Date it takes effect
          <input
            className="add-document-field"
            type="date"
            required
            value={day}
            disabled={busy}
            onChange={(event) => put({ day: event.target.value })}
          />
        </label>
        {ofAmendment &&
          (amendable.length === 0 ? (
            <p className="add-document-problem">{NOTHING_TO_AMEND}</p>
          ) : (
            <label>
              The document it amends
              <select
                className="add-document-field"
                required
                value={amendsId}
                disabled={busy}
                onChange={(event) => put({ amendsId: event.target.value })}
              >
                <option value="">Choose one</option>
                {amendable.map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.title}
                  </option>
                ))}
              </select>
            </label>
          ))}
        <label>
          Text
          <textarea
            className="add-document-field"
            required
            rows={14}
            value={text}
            disabled={busy}
            onChange={(event) => put({ text: event.target.value })}
          />
        </label>
        <p className="add-document-note">{LEAVE_OUT_CONTENTS}</p>
        {splitQuestion()}
        {notice()}
        <div className="form-buttons">
          <button
            type="submit"
            disabled={
              held || splitting !== null || (ofAmendment && amended === null)
            }
          >
            {SHOW_SECTIONS}
          </button>
          {closeButton()}
        </div>
      </form>
    );
  }

  function sectionsStep() {
    if (draft === null) {
      return null;
    }
    const { question, answers, pieces } = draft;
    const again = sections.filter((one) => one.article !== null).at(-1);
    const answered = answers.contents !== null || answers.twice.length > 0;
    const of: Amended | null =
      ofAmendment && amended !== null
        ? { title: amended.title, kind: amended.kind }
        : null;
    return (
      <div className="add-document-form">
        <h2 ref={heading} tabIndex={-1}>
          {clean(title)}
        </h2>
        <p className="add-document-note">
          {sections.length === 1 ? "1 section" : `${sections.length} sections`}
        </p>
        {question !== null && ask(question, answers)}
        {question === null && again !== undefined && (
          <p className="add-document-note">
            {AGAIN_UNDER_EACH} {savedAs(again)}
          </p>
        )}
        {question === null && answered && (
          <p className="add-document-line">
            <button
              type="button"
              className="quiet"
              disabled={held || splitting !== null}
              onClick={() => splitOrAsk(NOTHING_ANSWERED)}
            >
              Answer the questions again
            </button>
          </p>
        )}
        {question === null && of !== null && (
          <p className="add-document-line">{ONLY_A_PART}</p>
        )}
        {splitQuestion()}
        {question === null && untitled > 1 && (
          <div className="form-buttons">
            <button
              type="button"
              disabled={held}
              onClick={() => {
                edit(sayNoHeadings);
                heading.current?.focus();
              }}
            >
              {noneHasOne(untitled)}
            </button>
          </div>
        )}
        {/* While a question stands the sections are shown and cannot be
            changed: the answer splits the text anew. */}
        {pieces.map((piece) =>
          isSection(piece) ? (
            <SectionCard
              key={piece.id}
              section={piece}
              all={sections}
              amended={question === null ? of : null}
              amends={looks.get(lookKey(piece))}
              canJoin={canJoin(pieces, piece.id)}
              disabled={held || question !== null}
              changes={changes}
            />
          ) : (
            <LooseCard
              key={piece.id}
              piece={piece}
              disabled={held || question !== null}
              onBegin={changes.begin}
            />
          ),
        )}
        {whole.map((problem) => (
          <p
            key={"what" in problem ? problem.what : problem.kind}
            className="add-document-problem"
          >
            {documentProblemWords(problem)}
          </p>
        ))}
        {question === null && waiting > 0 && (
          <p className="add-document-note">{waitsWords(waiting)}</p>
        )}
        {look.isError && unlooked.length > 0 && (
          <p className="error" role="alert">
            {NOT_LOOKED}{" "}
            <button type="button" onClick={() => look.refetch()}>
              Try again
            </button>
          </p>
        )}
        <p className="add-document-good">{FOR_GOOD}</p>
        {notice()}
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            disabled={!canSave}
            onClick={() => void save()}
          >
            {SAVE}
          </button>
          <button
            type="button"
            disabled={held}
            onClick={() => {
              put({ said: null, splitting: null, step: "text" });
            }}
          >
            Back to the text
          </button>
          {closeButton()}
        </div>
      </div>
    );
  }

  function ask(question: SplitQuestion, answers: Answers) {
    const twice = (line: number): Answers => ({
      ...answers,
      twice: [
        ...answers.twice,
        ...(question.kind === "twice"
          ? [{ first_line: question.first_line, line }]
          : []),
      ],
    });
    const choices: { label: string; answers: Answers }[] =
      question.kind === "contents"
        ? [
            { label: "Yes", answers: { ...answers, contents: true } },
            { label: "No", answers: { ...answers, contents: false } },
          ]
        : [
            {
              label: `${question.first_heading}, line ${question.first_line}`,
              answers: twice(question.first_line),
            },
            {
              label: `${question.later_heading}, line ${question.later_line}`,
              answers: twice(question.later_line),
            },
          ];
    return (
      <section className="add-document-question" aria-label="A question">
        <p className="add-document-line">
          {question.kind === "contents"
            ? CONTENTS_QUESTION
            : twiceQuestion(question)}
        </p>
        <div className="form-buttons">
          {choices.map((one) => (
            <button
              key={one.label}
              type="button"
              className="primary"
              disabled={busy}
              onClick={() => void split(one.answers)}
            >
              {one.label}
            </button>
          ))}
        </div>
      </section>
    );
  }
}
