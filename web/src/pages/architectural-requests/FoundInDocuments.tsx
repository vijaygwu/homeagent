// The card "Found in the documents", between what the owner wrote and the
// day to decide by (docs/specs/m4-8-architectural-request-agent.md, "The
// card"): how long the association has, with the day that is proposed; what
// silence means; what the rules ask for that the request does not name; and
// who looks after this part of the home. Each stands on the sentence it was
// read from, with a link to its section.
//
// It says what the documents say and gives no view of the request. It
// records nothing by itself: the pane sends each call, and "Ask for these"
// only fills in the form.
//
// A quotation, a title and a heading are data and are shown as text.
import {
  type ReactNode,
  type RefObject,
  useEffect,
  useRef,
  useState,
} from "react";
import { Link } from "react-router";
import { REPLACED } from "../../assistantAnswer";
import { dueState, pillClass, SILENCE_MEANING } from "../../states";
import { today } from "../../today";
import { sectionAddress } from "../owner-emails/reading";
import {
  ASK_FOR_THESE,
  ASK_REPLACE,
  askedWords,
  askText,
  byHandWords,
  DISMISS,
  FOUND,
  KEEP,
  limitWords,
  NO_LIMIT,
  NO_LONGER_NEEDED,
  NO_SILENCE,
  NOT_READ,
  NOTHING_READ,
  proposedWords,
  RECORD_ANOTHER_DAY,
  RECORD_THIS_DAY,
  REPLACE,
  readFrom,
  SILENCE,
  UPKEEP,
  WAS_DISMISSED,
} from "./foundWords";
import {
  type ArchitecturalReading,
  type Detail,
  MAY_BE_MISSING,
  type Proposal,
  type ReadSource,
  takesDay,
} from "./reading";

type Props = {
  request: Detail;
  /** Whether the person may record a day and a decision. */
  mayAct: boolean;
  /** Nothing may be sent just now. */
  blocked: boolean;
  /** Whether the form that records another day is open. */
  dayOpen: boolean;
  /** The button that opens it, where its Cancel puts the keyboard. */
  another: RefObject<HTMLButtonElement | null>;
  onRecordThis: (proposal: Proposal) => void;
  onRecordAnother: () => void;
  onDismiss: (proposal: Proposal) => void;
  /** The text the decision's form holds, or an empty one. */
  formText: string;
  /** Opens that form with this text, and sends nothing. */
  onAsk: (text: string) => void;
  /** Leads to what the documents say. */
  toDocuments: (words: string) => ReactNode;
  /** What the last press here came to. */
  notice: ReactNode;
};

export function FoundInDocuments({
  request,
  mayAct,
  blocked,
  dayOpen,
  another,
  onRecordThis,
  onRecordAnother,
  onDismiss,
  formText,
  onAsk,
  toDocuments,
  notice,
}: Props) {
  const { reading } = request;
  return (
    <section className="architectural-part architectural-found">
      <h3 className="architectural-title">{FOUND}</h3>
      {reading === null && unread(NOTHING_READ)}
      {reading?.outcome === "needs_person" && unread(NOT_READ)}
      {reading?.outcome === "read" && (
        <>
          <p className="architectural-by">
            {readFrom(request.association.name)}
          </p>
          {limit(reading)}
          {silence(reading)}
          <Asked
            reading={reading}
            request={request}
            mayAsk={mayAct && request.status === "waiting"}
            blocked={blocked}
            formText={formText}
            onAsk={onAsk}
          />
          {reading.upkeep !== null && (
            <div className="architectural-finding">
              <p className="architectural-line">{UPKEEP[reading.upkeep.who]}</p>
              <Quoted source={reading.upkeep.source} request={request} />
            </div>
          )}
        </>
      )}
      {notice}
    </section>
  );

  /** A sentence, and after it the one that leads to the documents. */
  function unread({ says, look }: { says: string; look: string }) {
    return (
      <p className="architectural-line">
        {says} {toDocuments(look)}
      </p>
    );
  }

  function limit({ limit: found, proposal }: ArchitecturalReading) {
    return (
      <div className="architectural-finding">
        {found === null ? (
          unread(NO_LIMIT)
        ) : (
          <>
            <p className="architectural-line">{limitWords(found.days)}</p>
            <Quoted source={found.source} request={request} />
          </>
        )}
        {proposal !== null && proposed(proposal)}
      </div>
    );
  }

  /** The proposed day, by what became of it. One that was approved stands
   * under Decide by, and not here. */
  function proposed(proposal: Proposal) {
    if (proposal.status === "approved") {
      return null;
    }
    if (proposal.status === "rejected") {
      return <p className="architectural-line">{WAS_DISMISSED}</p>;
    }
    const needed = takesDay(request);
    const mark = needed ? dueState(proposal.day, today(), true) : null;
    return (
      <>
        <p className="architectural-line">
          {needed ? proposedWords(proposal) : NO_LONGER_NEEDED}
        </p>
        {mark !== null && <p className={pillClass(mark)}>{mark.text}</p>}
        {mayAct && (
          <div className="form-buttons architectural-found-buttons">
            {needed && (
              <button
                type="button"
                className="primary"
                disabled={blocked}
                onClick={() => onRecordThis(proposal)}
              >
                {RECORD_THIS_DAY}
              </button>
            )}
            {needed && !dayOpen && (
              <button
                type="button"
                ref={another}
                disabled={blocked}
                onClick={onRecordAnother}
              >
                {RECORD_ANOTHER_DAY}
              </button>
            )}
            <button
              type="button"
              className="quiet"
              disabled={blocked}
              onClick={() => onDismiss(proposal)}
            >
              {DISMISS}
            </button>
          </div>
        )}
      </>
    );
  }

  /** What silence means. Where the strict rule could not tell, the mark
   * stands between the meaning and the sentence it asks a person to read. */
  function silence({ silence: found }: ArchitecturalReading) {
    const mark = SILENCE_MEANING.unconfirmed;
    return (
      <div className="architectural-finding">
        <p className="architectural-line">
          {found === null ? NO_SILENCE : SILENCE[found.means]}
        </p>
        {found?.unconfirmed && <p className={pillClass(mark)}>{mark.text}</p>}
        {found !== null && <Quoted source={found.source} request={request} />}
      </div>
    );
  }
}

/** The sentence a part rests on, and where it stands. */
function Quoted({ source, request }: { source: ReadSource; request: Detail }) {
  return (
    <>
      <blockquote className="architectural-quote">
        {source.quotation}
      </blockquote>
      <p className="architectural-by">
        <Link
          to={sectionAddress(
            request.association.id,
            source.document_id,
            source.section_number,
          )}
        >
          {source.title}, section {source.section_number}, {source.heading}
        </Link>
      </p>
      {source.replaced && (
        <p className="architectural-line architectural-replaced">{REPLACED}</p>
      )}
    </>
  );
}

/** What the rules ask for, or nothing where no rule was found. */
function Asked({
  reading,
  request,
  mayAsk,
  blocked,
  formText,
  onAsk,
}: {
  reading: ArchitecturalReading;
  request: Detail;
  mayAsk: boolean;
  blocked: boolean;
  formText: string;
  onAsk: (text: string) => void;
}) {
  const { asked, missing, by_hand: files, given_read: givenRead } = reading;
  const text = askText(missing, files, request.company_name);
  const wouldReplace = formText !== "" && formText !== text;
  const [replacing, setReplacing] = useState(false);
  const question = useRef<HTMLParagraphElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  // The keyboard's place goes to the question when it is asked, and back to
  // the button when the text is kept.
  const wasReplacing = useRef(false);
  useEffect(() => {
    if (replacing) {
      question.current?.focus();
    } else if (wasReplacing.current) {
      button.current?.focus();
    }
    wasReplacing.current = replacing;
  }, [replacing]);
  // Nothing is left to replace: the question is not asked again by itself.
  useEffect(() => {
    if (!wouldReplace) {
      wasReplacing.current = false;
      setReplacing(false);
    }
  }, [wouldReplace]);

  const things = asked.flatMap((one) => one.things);
  const named = MAY_BE_MISSING.filter((thing) => things.includes(thing));
  if (named.length === 0 && files.length === 0) {
    return null;
  }

  return (
    <div className="architectural-finding">
      {named.length > 0 && (
        <p className="architectural-line">
          {askedWords(named, missing, givenRead)}
        </p>
      )}
      {files.length > 0 && (
        <p className="architectural-line">
          {byHandWords(files, named.length > 0)}
        </p>
      )}
      {asked.map(({ source }) => (
        <Quoted
          key={`${source.document_id} ${source.section_number} ${source.quotation}`}
          source={source}
          request={request}
        />
      ))}
      {mayAsk && givenRead && missing.length > 0 && ask()}
    </div>
  );

  function ask() {
    if (replacing && wouldReplace) {
      return (
        <>
          <p className="architectural-line" ref={question} tabIndex={-1}>
            {ASK_REPLACE}
          </p>
          <div className="form-buttons architectural-found-buttons">
            <button
              type="button"
              disabled={blocked}
              onClick={() => {
                // The form takes the keyboard's place, and not the button.
                wasReplacing.current = false;
                setReplacing(false);
                onAsk(text);
              }}
            >
              {REPLACE}
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => setReplacing(false)}
            >
              {KEEP}
            </button>
          </div>
        </>
      );
    }
    return (
      <div className="form-buttons architectural-found-buttons">
        <button
          type="button"
          ref={button}
          disabled={blocked}
          onClick={() => {
            if (wouldReplace) {
              setReplacing(true);
            } else {
              onAsk(text);
            }
          }}
        >
          {ASK_FOR_THESE}
        </button>
      </div>
    );
  }
}
