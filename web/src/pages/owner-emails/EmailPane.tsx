// An owner's email, open beside the list
// (docs/specs/m4-2-1-owner-emails.md, "An open email"). From the top: the
// subject and the way back to the list; whose record the sender's address
// is on today; the day it was received and the sender's line as written;
// its text; and then what its state calls for: the two buttons of an email
// that is not finished, each opening its form in place, the letter of one
// a person replied to, or why one was set aside.
//
// An email's subject, its sender's line and its text, and a reply's
// letter, its points and a note are data: each is shown as text, character
// for character, and nothing here ever sets HTML. The style sheet keeps the
// line breaks of a text and of a letter.
//
// The page says whose record an address is on, by the server's one rule,
// and never who wrote an email: the product does not know that.
//
// An email the Owner reply agent drafted a reply to
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page") shows the draft
// under its text and, for a person who may act, the reply's form, open,
// holding the draft; one that needs a person shows why, and its two
// buttons; a new one says where the agent drafts no reply to it; and a
// finished one whose draft's proposal still waits offers that proposal's
// rejection. A point, an answer, an open point and a reason of a draft are
// data, and are shown as text.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { OWNER_EMAIL, OWNER_EMAIL_REASON, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { basisOf } from "./basis";
import { rejectDraft } from "./calls";
import { DraftNotes, RejectDraft } from "./Draft";
import { ReplyForm } from "./ReplyForm";
import {
  type Detail,
  emailKey,
  type Handling,
  notFinished,
  type Reply,
  sectionAddress,
} from "./reading";
import { SetAside } from "./SetAside";
import { senderLine } from "./sender";
import {
  ALREADY_DECIDED,
  COPY_THE_LETTER,
  moreOnFigures,
  NO_DRAFT,
  REJECTED_FOR_SET_ASIDE,
  recordWords,
  sectionWords,
  subjectText,
} from "./words";

/** The form that is open in the place of the two buttons, or none. */
type Open = "reply" | "set-aside" | null;

type Props = {
  emailId: string;
  /** The person who is offered the buttons; null for a reader who is
   * not: the read-only role, and a page drawn with nobody signed in. */
  user: StaffUser | null;
  /** The list's address, with its choice kept: where "Close" leads. */
  listAddress: string;
  /** Says that what waits has changed, so that the count beside the side
   * link is asked again: once for a command that finished the email. */
  waitingChanged: () => void;
  /** Says that the list has changed: every choice of it is asked again
   * when it is next shown, and the one that is shown now. */
  listChanged: () => Promise<unknown>;
  /** Asks the shown list again; resolves to whether it was answered. */
  listAgain: () => Promise<boolean>;
};

/** A reply as a finished email shows it: who finalized it and when, that
 * the product sent nothing, the letter, and under it what each part was
 * about and where its sections are. */
function Replied({ reply }: { reply: Reply }) {
  // The parts that say something under the letter: a point, or a section.
  // A figure is in the letter itself, with its value.
  const parts = reply.parts
    .map((part, index) => ({
      number: index + 1,
      point: part.point,
      sections: part.sources.filter((source) => source.kind === "section"),
    }))
    .filter((part) => part.point !== null || part.sections.length > 0);
  return (
    <>
      <p className="owner-email-by">
        Finalized by {reply.finalized_by}
        {BETWEEN}
        <Time value={reply.finalized_at} />
      </p>
      <p className="owner-email-note">{COPY_THE_LETTER}</p>
      <div className="owner-email-letter">{reply.letter}</div>
      {parts.length > 0 && (
        <ul className="owner-email-parts">
          {parts.map((part) => (
            // The parts of a reply are never put in another order.
            <li key={part.number}>
              {part.point !== null && (
                <p className="owner-email-point">{part.point}</p>
              )}
              {part.sections.map((section) => (
                <p
                  className="owner-email-cited"
                  key={`${section.document_id} ${section.section}`}
                >
                  <Link
                    to={sectionAddress(
                      reply.association_id,
                      section.document_id,
                      section.section,
                    )}
                  >
                    {sectionWords(
                      section.title,
                      section.section,
                      section.heading,
                    )}
                  </Link>
                </p>
              ))}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Why an email was set aside: the reason in words, the note of "Other",
 * and who set it aside and when. */
function WasSetAside({ handling }: { handling: Handling }) {
  const reason =
    handling.reason !== null &&
    Object.hasOwn(OWNER_EMAIL_REASON, handling.reason)
      ? OWNER_EMAIL_REASON[handling.reason as keyof typeof OWNER_EMAIL_REASON]
      : handling.reason;
  return (
    <>
      {reason !== null && <p className="owner-email-reason">{reason}</p>}
      {/* A note is text and is shown as text. */}
      {handling.note !== null && (
        <p className="owner-email-aside-note">{handling.note}</p>
      )}
      <p className="owner-email-by">
        {OWNER_EMAIL.set_aside.text} by {handling.by}
        {BETWEEN}
        <Time value={handling.at} />
      </p>
    </>
  );
}

export function EmailPane({
  emailId,
  user,
  listAddress,
  waitingChanged,
  listChanged,
  listAgain,
}: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  const replyButton = useRef<HTMLButtonElement>(null);
  const asideButton = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState<Open>(null);
  // Where the keyboard's place goes once the pane is drawn again: on the
  // button of a form that was cancelled, or on the heading of an email
  // that was finished, which takes it without being a stop of the Tab key.
  const [place, setPlace] = useState<Open | "heading">(null);
  // A command of this pane finished the email. Until the email reads as
  // finished, it is not shown as one that waits.
  const [finished, setFinished] = useState(false);
  // What the pane says of the draft, under the email's text: that another
  // person decided it first. It stands in the pane and in no form, since
  // the email is then read again and may show no form any more.
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    if (place === null) {
      return;
    }
    const wanted = {
      heading,
      reply: replyButton,
      "set-aside": asideButton,
    }[place].current;
    (wanted ?? heading.current)?.focus();
    setPlace(null);
  }, [place]);

  const mail = useQuery({
    queryKey: emailKey(emailId),
    queryFn: async (): Promise<Detail | null> => {
      const { data, response } = await api.GET("/api/owner-emails/{email_id}", {
        params: { path: { email_id: emailId } },
      });
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not a failed read: the id names no email of the company.
        return null;
      }
      throw new Error(`GET owner email answered ${response.status}`);
    },
  });
  const shown = mail.data;

  /** A command of the pane was carried out: the email is finished. What
   * waits has changed, once, and the email and the list are asked again. */
  async function wasFinished() {
    setFinished(true);
    waitingChanged();
    await Promise.all([mail.refetch(), listChanged()]);
    setOpen(null);
    setPlace("heading");
  }

  /** A call got no answer: the email and the list are asked again, and
   * where the email then reads as finished the command was carried out
   * after all, so what waits has changed. Resolves to whether both were
   * answered. */
  async function afterNoAnswer(): Promise<boolean> {
    const before = shown?.status;
    const [read, listed] = await Promise.all([mail.refetch(), listAgain()]);
    if (read.isError) {
      return false;
    }
    if (read.data?.status !== before) {
      waitingChanged();
      setOpen(null);
      setPlace("heading");
    }
    return listed;
  }

  function cancelled(form: Exclude<Open, null>) {
    setOpen(null);
    setPlace(form);
  }

  /** An approval or a rejection of the draft's proposal ended
   * `proposal_not_pending`: another person decided the draft first. The
   * pane says so, and the email and the list are read again. This
   * person's call changed nothing, so nothing is said of what waits. */
  async function draftDecided() {
    setNote(ALREADY_DECIDED);
    await Promise.all([mail.refetch(), listChanged()]);
    setOpen(null);
  }

  /** The proposal of a finished email's draft was rejected: what waits
   * has changed, once, and the email is read again. */
  async function draftRejected() {
    waitingChanged();
    await mail.refetch();
  }

  /** A rejection of a finished email's draft got no answer: the email and
   * the list are asked again, and where the proposal then reads as
   * decided the call was carried out after all, so what waits has
   * changed. Resolves to whether both were answered. */
  async function afterNoAnswerOnDraft(): Promise<boolean> {
    const before = shown?.draft?.proposal?.status;
    const [read, listed] = await Promise.all([mail.refetch(), listAgain()]);
    if (read.isError) {
      return false;
    }
    if (read.data?.draft?.proposal?.status !== before) {
      waitingChanged();
    }
    return listed;
  }

  return (
    <div className="owner-email-pane">
      {/* The pane begins with the way back to the list. */}
      <p className="owner-email-close">
        <Link to={listAddress}>Close</Link>
      </p>
      {pane()}
    </div>
  );

  function pane() {
    if (mail.isPending) {
      return <p className="status">Loading the email…</p>;
    }
    if (
      shown === undefined ||
      (finished && shown !== null && notFinished(shown.status))
    ) {
      return (
        <p className="error" role="alert">
          Could not load the email.{" "}
          <button type="button" onClick={() => mail.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">No such email.</p>;
    }
    const waits = notFinished(shown.status);
    const more = waits ? moreOnFigures(shown.sender) : null;
    const state = OWNER_EMAIL[shown.status];
    const draft = shown.draft;
    // The proposal of a finished email's draft, while it still waits: it
    // can no longer be used.
    const leftWaiting =
      !waits && draft?.proposal?.status === "pending" ? draft.proposal : null;
    return (
      <>
        {/* A subject is text and is shown as text. */}
        <h2 ref={heading} tabIndex={-1}>
          {subjectText(shown.subject)}
        </h2>
        {/* Whose record the address is on today, in the words of the
            list, and for an email that waits what follows from it for a
            figure of an account. */}
        <p className="owner-email-record">{recordWords(shown.sender)}</p>
        {more !== null && <p className="owner-email-record-more">{more}</p>}
        {/* For a new email the agent's runner would pass over today: why
            it drafts no reply to it. */}
        {shown.agent_drafts !== null && (
          <p className="owner-email-agent-drafts">
            {NO_DRAFT[shown.agent_drafts]}
          </p>
        )}
        <dl className="owner-email-head">
          <dt>Received</dt>
          <dd>{dayInWords(shown.received_date)}</dd>
          <dt>From</dt>
          {/* The sender's line as the email wrote it, with places to
              break at its address. */}
          <dd>{senderLine(shown.from_address)}</dd>
        </dl>
        {/* The text is text and is shown as text: React escapes it, and
            nothing here ever sets HTML. */}
        <div className="owner-email-text">{shown.body}</div>
        {/* A draft another person decided first. */}
        {note !== null && (
          <p className="error" role="alert">
            {note}
          </p>
        )}
        {/* What the agent made of an email that is not finished. A reader
            who is offered no form reads a waiting draft's answers there. */}
        {waits && draft !== null && shown.status !== "new" && (
          <DraftNotes
            draft={draft}
            needsPerson={shown.status === "needs_person"}
            withAnswers={user === null}
          />
        )}
        {waits && user !== null && next(shown, user)}
        {!waits && (
          <div className="owner-email-outcome">
            <p className={pillClass(state)}>{state.text}</p>
            {shown.reply !== null && <Replied reply={shown.reply} />}
            {shown.handling !== null && shown.handling.kind === "set_aside" && (
              <WasSetAside handling={shown.handling} />
            )}
            {leftWaiting !== null && user !== null && (
              <RejectDraft
                emailId={shown.id}
                proposalId={leftWaiting.id}
                user={user}
                onRejected={draftRejected}
                onDecided={draftDecided}
                onRefresh={afterNoAnswerOnDraft}
              />
            )}
          </div>
        )}
      </>
    );
  }

  /** What an email that waits offers a person who may act. For one that
   * is drafted: the reply's form, open, holding the draft, and in its
   * place the form that sets the email aside, while that is open. For
   * every other: its two buttons, or the form one of them opened, in
   * their place. */
  function next(waiting: Detail, person: StaffUser) {
    // The draft a reply's form opens holding: the parts of the draft's
    // proposal, waiting or rejected, or nothing.
    const basis = basisOf(waiting);
    if (waiting.status === "drafted" && basis !== null) {
      const pending = basis.pending;
      return (
        <>
          {/* The reply's form stays as it was typed while the form that
              sets the email aside stands in its place: it is not shown,
              and is not taken away. */}
          <div hidden={open === "set-aside"}>
            <ReplyForm
              mail={waiting}
              user={person}
              basis={basis}
              takesPlace={false}
              onFinished={wasFinished}
              onRefresh={afterNoAnswer}
              onDecided={draftDecided}
              onCancel={() => cancelled("reply")}
              onSetAside={() => setOpen("set-aside")}
              asideButton={asideButton}
            />
          </div>
          {open === "set-aside" && (
            <SetAside
              emailId={waiting.id}
              user={person}
              onFinished={async () => {
                // The email was set aside, so the draft can no longer be
                // used: its proposal is rejected. The email is finished
                // whatever comes of this second call, whose answer is not
                // read.
                if (pending !== null) {
                  await rejectDraft(
                    person,
                    waiting.id,
                    pending.proposalId,
                    REJECTED_FOR_SET_ASIDE,
                  );
                }
                await wasFinished();
              }}
              onRefresh={afterNoAnswer}
              onCancel={() => cancelled("set-aside")}
            />
          )}
        </>
      );
    }
    if (open === "reply") {
      return (
        <ReplyForm
          mail={waiting}
          user={person}
          basis={basis}
          onFinished={wasFinished}
          onRefresh={afterNoAnswer}
          onCancel={() => cancelled("reply")}
        />
      );
    }
    if (open === "set-aside") {
      return (
        <SetAside
          emailId={waiting.id}
          user={person}
          onFinished={wasFinished}
          onRefresh={afterNoAnswer}
          onCancel={() => cancelled("set-aside")}
        />
      );
    }
    return (
      <div className="form-buttons owner-email-next">
        <button
          type="button"
          className="primary"
          ref={replyButton}
          onClick={() => setOpen("reply")}
        >
          Write a reply
        </button>
        <button
          type="button"
          className="quiet"
          ref={asideButton}
          onClick={() => setOpen("set-aside")}
        >
          Set aside
        </button>
      </div>
    );
  }
}
