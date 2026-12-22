// An owner's question, open beside the list
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): who asked
// it, of which home and when, its state, its text, and then what became of
// it, or what a person can do with it.
//
// A question's text and a reply's are data: each is shown as text,
// character for character, and nothing here sets HTML. The style sheet
// keeps their line breaks.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { OWNER_QUESTION, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { clean } from "../owner-emails/words";
import { Answer } from "./Answer";
import {
  type Detail,
  type Handling,
  notFinished,
  questionKey,
} from "./reading";
import {
  ALREADY_FINISHED,
  NO_LONGER_OWNS,
  NOBODY_YET,
  NOT_STORED,
} from "./words";

type Props = {
  questionId: string;
  /** The person who is offered the buttons, or null for a reader. */
  user: StaffUser | null;
  /** The list's address, with its choices kept: where "Close" leads. */
  listAddress: string;
  /** Says that what waits has changed: once for a command that finished
   * the question. */
  waitingChanged: () => void;
  /** Says that the list has changed, every choice of it. */
  listChanged: () => Promise<unknown>;
  /** Asks the shown list again; resolves to whether it was answered. */
  listAgain: () => Promise<boolean>;
};

/** What a person did with a question: the reply, and who and when. */
function Handled({ handling }: { handling: Handling }) {
  return (
    <>
      <p className="owner-question-by">
        {OWNER_QUESTION[handling.kind].text} by {handling.by}
        {BETWEEN}
        <Time value={handling.at} />
      </p>
      {handling.reply !== null && (
        <div className="owner-question-reply">{handling.reply}</div>
      )}
    </>
  );
}

export function QuestionPane({
  questionId,
  user,
  listAddress,
  waitingChanged,
  listChanged,
  listAgain,
}: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [typed, setTyped] = useState("");
  // This person's own command finished the question. Until it reads as
  // finished it is not shown as one that waits.
  const [finished, setFinished] = useState(false);
  // Another person finished it first.
  const [first, setFirst] = useState(false);
  // The form is gone once a question is finished: the keyboard's place is
  // then put on the heading.
  const [toHeading, setToHeading] = useState(false);
  useEffect(() => {
    if (toHeading) {
      heading.current?.focus();
      setToHeading(false);
    }
  }, [toHeading]);

  const question = useQuery({
    queryKey: questionKey(questionId),
    queryFn: async (): Promise<Detail | null> => {
      const { data, response } = await api.GET(
        "/api/owner-questions/{question_id}",
        { params: { path: { question_id: questionId } } },
      );
      if (data) {
        return data;
      }
      // Neither is a failed read: the address names no question of the
      // company, or holds no id at all.
      if (response.status === 404 || response.status === 422) {
        return null;
      }
      throw new Error(`GET owner question answered ${response.status}`);
    },
  });
  const shown = question.data;

  async function wasFinished() {
    setFinished(true);
    waitingChanged();
    await Promise.all([question.refetch(), listChanged()]);
    setToHeading(true);
  }

  /** This person's call changed nothing, so nothing is said of what
   * waits. */
  async function wasFinishedFirst() {
    setFirst(true);
    await Promise.all([question.refetch(), listChanged()]);
    setToHeading(true);
  }

  /** A call got no answer. Where the question then reads as finished, what
   * waits has changed; and where it is finished as this call would have
   * left it, the call was carried out after all. */
  async function afterNoAnswer(tried: Handling["kind"]): Promise<boolean> {
    const [read, listed] = await Promise.all([question.refetch(), listAgain()]);
    if (read.isError) {
      return false;
    }
    const handling = read.data?.handling ?? null;
    if (handling !== null) {
      if (
        handling.kind === tried &&
        (tried === "closed" || handling.reply === clean(typed))
      ) {
        setFinished(true);
      } else {
        setFirst(true);
      }
      waitingChanged();
      setToHeading(true);
    }
    return listed;
  }

  return (
    <div className="owner-question-pane">
      <p className="owner-question-back">
        <Link to={listAddress}>Close</Link>
      </p>
      {pane()}
    </div>
  );

  function pane() {
    const unread =
      shown === undefined ||
      (finished && shown !== null && notFinished(shown.status));
    if (unread && question.isFetching) {
      return <p className="status">Loading the question…</p>;
    }
    if (unread) {
      return (
        <p className="error" role="alert">
          Could not load the question.{" "}
          <button type="button" onClick={() => question.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">No such question.</p>;
    }
    const waits = notFinished(shown.status);
    const state = OWNER_QUESTION[shown.status];
    return (
      <>
        <h2 ref={heading} tabIndex={-1}>
          Question from {shown.asked_by}
        </h2>
        <dl className="owner-question-head">
          <dt>Association</dt>
          <dd>{shown.association_name}</dd>
          <dt>Home</dt>
          <dd>{shown.unit_label}</dd>
          <dt>Asked</dt>
          <dd>
            <Time value={shown.asked_at} />
          </dd>
          <dt>Status</dt>
          <dd>
            <span className={pillClass(state)}>{state.text}</span>
          </dd>
        </dl>
        <div className="owner-question-text">{shown.text}</div>
        {!shown.asker_owns_home && (
          <p className="owner-question-former">{NO_LONGER_OWNS}</p>
        )}
        {first && (
          <p className="error" role="alert">
            {ALREADY_FINISHED}
          </p>
        )}
        {waits && !first && (
          <p className="owner-question-nobody">{NOBODY_YET}</p>
        )}
        {shown.handling !== null && <Handled handling={shown.handling} />}
        {waits && user !== null && (
          <Answer
            questionId={shown.id}
            user={user}
            typed={typed}
            onTyped={setTyped}
            onFinished={wasFinished}
            onFinishedFirst={wasFinishedFirst}
            onRefresh={afterNoAnswer}
          />
        )}
        {/* Another person finished the question while a reply was being
            typed: the text box is gone, and what was typed is not. */}
        {!waits && !finished && clean(typed) !== "" && (
          <div className="owner-question-unsent">
            <p>{NOT_STORED}</p>
            <div className="owner-question-reply">{typed}</div>
          </div>
        )}
      </>
    );
  }
}
