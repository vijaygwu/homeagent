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
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { OWNER_EMAIL, OWNER_EMAIL_REASON, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { ReplyForm } from "./ReplyForm";
import {
  type Detail,
  emailKey,
  type Handling,
  type Reply,
  sectionAddress,
} from "./reading";
import { SetAside } from "./SetAside";
import {
  COPY_THE_LETTER,
  moreOnFigures,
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
    if (shown === undefined || (finished && shown?.status === "new")) {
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
    const waits = shown.status === "new";
    const more = waits ? moreOnFigures(shown.sender) : null;
    const state = OWNER_EMAIL[shown.status];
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
        <dl className="owner-email-head">
          <dt>Received</dt>
          <dd>{dayInWords(shown.received_date)}</dd>
          <dt>From</dt>
          {/* The sender's line as the email wrote it. */}
          <dd>{shown.from_address}</dd>
        </dl>
        {/* The text is text and is shown as text: React escapes it, and
            nothing here ever sets HTML. */}
        <div className="owner-email-text">{shown.body}</div>
        {waits && user !== null && next(shown, user)}
        {!waits && (
          <div className="owner-email-outcome">
            <p className={pillClass(state)}>{state.text}</p>
            {shown.reply !== null && <Replied reply={shown.reply} />}
            {shown.handling !== null && shown.handling.kind === "set_aside" && (
              <WasSetAside handling={shown.handling} />
            )}
          </div>
        )}
      </>
    );
  }

  /** What an email that waits offers a person who may act: its two
   * buttons, or the form one of them opened, in their place. */
  function next(waiting: Detail, person: StaffUser) {
    if (open === "reply") {
      return (
        <ReplyForm
          mail={waiting}
          user={person}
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
