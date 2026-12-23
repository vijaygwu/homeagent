// One section of a document that is not saved yet, or text that stands in
// no section (docs/specs/m5-1-association-onboarding.md, "The two forms"):
// what will be saved of it, what is said of it, and what a person can do to
// it. The text is data: it is shown as text, whole and line by line, and
// nothing here sets HTML. Nothing is sent.
import { Fragment, type ReactNode, useId, useState } from "react";
import type { Amends } from "../../api/onboarding";
import type { DocumentKind } from "../documentKinds";
import { BeginSection } from "./BeginSection";
import {
  type DraftSection,
  endsTheText,
  headingEnds,
  type LooseText,
  lengthOf,
  problemsOf,
  stillMissing,
  type Tick,
  tickFor,
} from "./draft";
import {
  beginsOn,
  IT_BEGINS_A_SECTION,
  IT_HAS_NONE,
  IT_IS_ABOVE,
  IT_IS_AN_ADDITION,
  IT_IS_PART,
  itReplaces,
  LONG_TEXT,
  LOOKING,
  looksLikeATitle,
  looseWords,
  missingWords,
  NAMES_NONE,
  namesAnother,
  noSuchSection,
  nowSays,
  numbersInText,
  numberToUse,
  problemWords,
  REPLACES_NOTHING,
  replacedAlready,
  replacesWords,
  SHOW_LESS,
  SHOW_WHOLE,
  savedAs,
  saysWords,
} from "./words";

/** The document an amendment amends. */
export type Amended = { title: string; kind: DocumentKind };

export type Changes = {
  number: (id: number, number: string) => void;
  heading: (id: number, heading: string) => void;
  noHeading: (id: number) => void;
  tick: (id: number, tick: Tick | null) => void;
  join: (id: number) => void;
  endHeading: (id: number, at: number) => void;
  /** What a line that looks like a title is: a title above the next section,
   * or part of the text. */
  titleAbove: (id: number, at: number) => void;
  part: (id: number, at: number) => void;
  begin: (
    id: number,
    at: number,
    given: { number: string; heading: string },
  ) => void;
};

/** The text of the section that a tick would put out of force, closed to a few
 * lines where it is long. */
function Replaced({
  replaced,
  title,
}: {
  replaced: NonNullable<Amends["replaces"]>;
  title: string;
}) {
  const [whole, setWhole] = useState(false);
  const long = lengthOf(replaced.body) > LONG_TEXT;
  return (
    <div className="add-document-replaced">
      <p className="add-document-note">{nowSays(replaced.number, title)}</p>
      <div
        className={`add-document-text${long && !whole ? " add-document-closed" : ""}`}
      >
        {replaced.body}
      </div>
      {long && (
        <button
          type="button"
          className="quiet"
          aria-expanded={whole}
          onClick={() => setWhole(!whole)}
        >
          {whole ? SHOW_LESS : SHOW_WHOLE}
        </button>
      )}
      {replaced.replaced_by !== null && (
        <p className="add-document-note">
          {replacedAlready(replaced.replaced_by)}
        </p>
      )}
    </div>
  );
}

/** Whether two texts hold the same words, however their lines are broken. */
function sameWords(one: string, other: string): boolean {
  const words = (text: string) => text.trim().split(/\s+/).join(" ");
  return words(one) === words(other);
}

/** What an amendment's section does to the document it amends: what its number
 * would replace, the sentences of its text that name a section, the number
 * they suggest, and the box that a person ticks. */
function Amending({
  section,
  amends,
  amended,
  onNumber,
  onTick,
}: {
  section: DraftSection;
  /** Undefined while it is not known. */
  amends: Amends | undefined;
  amended: Amended;
  onNumber: (number: string) => void;
  onTick: (tick: Tick | null) => void;
}) {
  if (amends === undefined) {
    return <p className="add-document-note">{LOOKING}</p>;
  }
  const own = section.number.trim();
  const offers = tickFor(amends);
  const { replaces } = amends;
  const others = amends.names.filter(({ number }) => number !== own);
  const ticked = section.tick === offers;
  // A sentence that is all the text there is stands below, as the text.
  const sentences = [
    ...new Set(amends.names.map(({ sentence }) => sentence)),
  ].filter((sentence) => !sameWords(sentence, section.body));
  return (
    <div className="add-document-amends">
      {replaces !== null ? (
        <p className="add-document-line">
          {replacesWords(replaces, amended.kind, ticked)}
        </p>
      ) : (
        <p className="add-document-line">
          <strong>{REPLACES_NOTHING}</strong>{" "}
          {noSuchSection(own, amended.title)}
        </p>
      )}
      {amends.names.length === 0 && (
        <p className="add-document-note">{NAMES_NONE}</p>
      )}
      {sentences.map((sentence) => (
        <p key={sentence} className="add-document-line">
          {saysWords(sentence)}
        </p>
      ))}
      {others.map(({ number }) => (
        <p key={number} className="add-document-line">
          {namesAnother(number, own)}{" "}
          <button type="button" onClick={() => onNumber(number)}>
            {numberToUse(number)}
          </button>
        </p>
      ))}
      {replaces !== null && (
        <Replaced
          key={replaces.number}
          replaced={replaces}
          title={amended.title}
        />
      )}
      <label className="add-document-tick">
        <input
          className="add-document-box"
          type="checkbox"
          checked={ticked}
          onChange={(event) => onTick(event.target.checked ? offers : null)}
        />
        {replaces !== null ? itReplaces(replaces) : IT_IS_AN_ADDITION}
      </label>
    </div>
  );
}

/** A section's text as it was pasted, with each line marked that looks like a
 * title and waits for a person. */
function Text({ body, asked }: { body: string; asked: readonly number[] }) {
  if (asked.length === 0) {
    return <div className="add-document-text">{body}</div>;
  }
  return (
    <div className="add-document-text">
      {body.split("\n").map((line, at) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a line is its place.
        <Fragment key={at}>
          {at > 0 && "\n"}
          {asked.includes(at) ? (
            <mark className="add-document-title">{line}</mark>
          ) : (
            line
          )}
        </Fragment>
      ))}
    </div>
  );
}

type SectionProps = {
  section: DraftSection;
  all: readonly DraftSection[];
  /** Null where the document is no amendment. */
  amended: Amended | null;
  amends: Amends | undefined;
  canJoin: boolean;
  /** The lines of its text, from 0, that wait for a person to say what they
   * are. */
  asked: readonly number[];
  disabled: boolean;
  changes: Changes;
};

export function SectionCard({
  section,
  all,
  amended,
  amends,
  canJoin,
  asked,
  disabled,
  changes,
}: SectionProps) {
  const name = useId();
  const [open, setOpen] = useState<"split" | "heading" | null>(null);
  // The line that looks like a title and is to begin a section.
  const [title, setTitle] = useState<number | null>(null);
  const { id } = section;
  const problems = problemsOf(section, all);
  const ends = headingEnds(section.heading);
  const [end, setEnd] = useState<number | null>(null);
  const chosenEnd = ends.find((one) => one.at === end)?.at ?? ends.at(-1)?.at;
  const article = savedAs(section);
  const lines = section.body.split("\n").filter((line) => line.trim() !== "");

  return (
    <fieldset
      className="add-document-section"
      id={`draft-section-${id}`}
      tabIndex={-1}
      disabled={disabled}
    >
      <legend className="add-document-hidden">
        {`Section ${section.number} ${section.heading}`}
      </legend>
      <div className="add-document-name">
        <label className="add-document-number" htmlFor={`${name}-number`}>
          Number
          <input
            className="add-document-field"
            id={`${name}-number`}
            type="text"
            value={section.number}
            onChange={(event) => changes.number(id, event.target.value)}
          />
        </label>
        <label className="add-document-heading" htmlFor={`${name}-heading`}>
          Heading
          <input
            className="add-document-field"
            id={`${name}-heading`}
            type="text"
            value={section.heading}
            onChange={(event) => changes.heading(id, event.target.value)}
          />
        </label>
      </div>
      {typeof section.page === "number" && (
        <p className="add-document-note">{beginsOn(section.page)}</p>
      )}
      {stillMissing(section, all).map((number) => (
        <p key={number} className="add-document-note">
          {missingWords(number)}
        </p>
      ))}
      {article !== null && <p className="add-document-note">{article}</p>}
      {problems.map((problem) => (
        <p
          key={"what" in problem ? problem.what : problem.kind}
          className="add-document-problem"
        >
          {problemWords(section, problem)}
        </p>
      ))}
      {problems.some(({ kind }) => kind === "no_heading") && (
        <div className="form-buttons">
          <button type="button" onClick={() => changes.noHeading(id)}>
            {IT_HAS_NONE}
          </button>
        </div>
      )}
      {amended !== null && !problems.some(({ kind }) => kind === "sign") && (
        <Amending
          section={section}
          amends={amends}
          amended={amended}
          onNumber={(number) => changes.number(id, number)}
          onTick={(tick) => changes.tick(id, tick)}
        />
      )}
      {section.body !== "" && <Text body={section.body} asked={asked} />}
      {asked.map((at) => {
        const words = looksLikeATitle(
          (section.body.split("\n")[at] ?? "").trim(),
        );
        return (
          <section key={at} className="add-document-choice" aria-label={words}>
            <p className="add-document-line">{words}</p>
            <div className="form-buttons">
              <button
                type="button"
                onClick={() => {
                  setTitle(at);
                  setOpen("split");
                }}
              >
                {IT_BEGINS_A_SECTION}
              </button>
              {endsTheText(section, at) && (
                <button
                  type="button"
                  onClick={() => {
                    setOpen(null);
                    changes.titleAbove(id, at);
                  }}
                >
                  {IT_IS_ABOVE}
                </button>
              )}
              <button type="button" onClick={() => changes.part(id, at)}>
                {IT_IS_PART}
              </button>
            </div>
          </section>
        );
      })}
      {section.inText.length > 0 && (
        <p className="add-document-note">{numbersInText(section.inText)}</p>
      )}
      {open === null && (
        <div className="form-buttons">
          {canJoin && (
            <button
              type="button"
              className="quiet"
              onClick={() => changes.join(id)}
            >
              Join with the section above
            </button>
          )}
          {lines.length > 0 && (
            <button
              type="button"
              className="quiet"
              onClick={() => {
                setTitle(null);
                setOpen("split");
              }}
            >
              Split this section
            </button>
          )}
          {ends.length > 0 && (
            <button
              type="button"
              className="quiet"
              onClick={() => setOpen("heading")}
            >
              Move the end of the heading into the text
            </button>
          )}
        </div>
      )}
      {open === "split" && (
        <BeginSection
          // Another title begins the choice anew.
          key={title}
          text={section.body}
          label="Split it here"
          from={0}
          chosen={title}
          onBegin={(at, given) => {
            setOpen(null);
            changes.begin(id, at, given);
          }}
          onCancel={() => setOpen(null)}
        />
      )}
      {open === "heading" && chosenEnd !== undefined && (
        <div className="add-document-begin">
          <label htmlFor={`${name}-end`}>The heading is</label>
          <select
            className="add-document-field"
            id={`${name}-end`}
            value={chosenEnd}
            onChange={(event) => setEnd(Number(event.target.value))}
          >
            {ends.map((one) => (
              <option key={one.at} value={one.at}>
                {one.text}
              </option>
            ))}
          </select>
          <div className="form-buttons">
            <button
              type="button"
              onClick={() => {
                setOpen(null);
                changes.endHeading(id, chosenEnd);
              }}
            >
              Move the rest into the text
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => setOpen(null)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </fieldset>
  );
}

/** Text that stands in no section: said, shown, and not saved. */
export function LooseCard({
  piece,
  disabled,
  onBegin,
}: {
  piece: LooseText;
  disabled: boolean;
  onBegin: Changes["begin"];
}): ReactNode {
  const [open, setOpen] = useState(false);
  return (
    <fieldset
      className="add-document-loose"
      id={`draft-section-${piece.id}`}
      tabIndex={-1}
      disabled={disabled}
    >
      <p className="add-document-note">{looseWords(lengthOf(piece.text))}</p>
      <div className="add-document-text">{piece.text}</div>
      {open ? (
        <BeginSection
          text={piece.text}
          label="Make it a section"
          from={0}
          onBegin={(at, given) => {
            setOpen(false);
            onBegin(piece.id, at, given);
          }}
          onCancel={() => setOpen(false)}
        />
      ) : (
        <div className="form-buttons">
          <button type="button" className="quiet" onClick={() => setOpen(true)}>
            Make a section
          </button>
        </div>
      )}
    </fieldset>
  );
}
