// An owner's question, open beside the list
// (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"): who asked
// it, of which home and when, its state, its text, and then why a person is
// needed, the answer the assistant drafted or posted, what a person did, and
// what a person can still do.
//
// A question's text, a reply's and an answer's are data: each is shown as
// text, character for character, and nothing here sets HTML. The style
// sheet keeps their line breaks.
//
// A person's calls are sent here, one at a time, in their order: the next
// only once the one before was carried out. What waits is said to have
// changed once for a press, however many calls it was.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { AssistantAnswer } from "../../assistantAnswer";
import { OWNER_QUESTION, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import type { Sent } from "../owner-emails/calls";
import { Notice, useSaid } from "../owner-emails/notice";
import { clean, type Refused } from "../owner-emails/words";
import { Answer } from "./Answer";
import { Draft } from "./Draft";
import {
  type Act,
  type Detail,
  type Handling,
  notHandled,
  questionKey,
} from "./reading";
import {
  ALREADY_FINISHED,
  DRAFT_STAYS,
  finishedFirst,
  NO_LONGER_OWNS,
  NOT_STORED,
  readAgainWords,
  refusalWords,
  whyWords,
} from "./words";

type Props = {
  questionId: string;
  /** The person who is offered the buttons, or null for a reader. */
  user: StaffUser | null;
  /** The list's address, with its choices kept: where "Close" leads. */
  listAddress: string;
  /** Says that what waits has changed: once for a command that finished
   * the question or decided its draft. */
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

/** The assistant's answer as it was posted, and by whom and when. */
function Posted({ answer }: { answer: NonNullable<Detail["answer"]> }) {
  return (
    <section className="owner-question-posted">
      <h3>The assistant's answer</h3>
      <p className="owner-question-by">
        Posted by {answer.by}
        {BETWEEN}
        <Time value={answer.at} />
      </p>
      <AssistantAnswer parts={answer.parts} asOf={answer.as_of} />
    </section>
  );
}

/** Whether a reading shows what a call of this kind would have left. */
function shows(
  read: Detail,
  kind: Act["kind"],
  before: Detail,
  typed: string,
): boolean {
  switch (kind) {
    case "replied":
      return read.handling?.kind === "replied" && read.handling.reply === typed;
    case "closed":
      return read.handling?.kind === "closed";
    case "posted":
      return read.answer !== null && before.answer === null;
    case "rejected":
      return read.draft?.proposal_id !== before.draft?.proposal_id;
  }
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
  // This person's own command finished the question.
  const [finished, setFinished] = useState(false);
  // What a reading must show before the question is drawn again, after a
  // call of this person's that was carried out: until then a question that
  // could not be read again is not shown as it was.
  const [caughtUp, setCaughtUp] = useState<((read: Detail) => boolean) | null>(
    null,
  );
  // Another person finished it first.
  const [first, setFirst] = useState(false);
  // The form is gone once a question is finished: the keyboard's place is
  // then put on the heading.
  const [toHeading, setToHeading] = useState(false);
  // The part of the pane the last press was in: what it says stands there.
  const [inDraft, setInDraft] = useState(false);
  // The call that was sent last, and the question as it then was: what a
  // reading after a call with no answer is held against.
  const tried = useRef<{ kind: Act["kind"]; before: Detail } | null>(null);
  // A reading after a call with no answer showed what became of it.
  const [known, setKnown] = useState(false);
  const said = useSaid(afterNoAnswer);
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

  /** Sends a press's calls in their order, and stops at the first that is
   * not carried out. */
  async function act(acts: Act[], before: Detail, fromDraft: boolean) {
    if (said.blocked) {
      return;
    }
    setInDraft(fromDraft);
    setKnown(false);
    said.setBusy(true);
    said.say(null);
    let done = 0;
    let answer: Sent<unknown> | null = null;
    for (const { kind, send } of acts) {
      tried.current = { kind, before };
      answer = await send();
      if (answer.kind !== "done") {
        break;
      }
      done += 1;
    }
    const [first] = acts;
    if (first !== undefined && done > 0) {
      await wasCarriedOut(first.kind, before, done === acts.length);
    } else if (answer?.kind === "unknown") {
      await said.afterNoAnswer();
    } else if (answer?.kind === "refused") {
      await wasRefused(answer.refused, fromDraft);
    }
    said.setBusy(false);
  }

  /** The press's own act was carried out: a reply, a closing, an answer or
   * a rejection. Where a draft was to be rejected after it and still
   * waits, the page says so. */
  async function wasCarriedOut(
    kind: Act["kind"],
    before: Detail,
    whole: boolean,
  ) {
    const decided = before.draft?.proposal_id;
    if (kind === "replied" || kind === "closed") {
      setFinished(true);
      setCaughtUp(() => (read: Detail) => !notHandled(read.status));
    } else if (kind === "posted") {
      setCaughtUp(() => (read: Detail) => read.answer !== null);
    } else {
      setCaughtUp(() => (read: Detail) => read.draft?.proposal_id !== decided);
    }
    waitingChanged();
    const [read] = await Promise.all([question.refetch(), listChanged()]);
    // After a failed reading the draft at hand is the one from before.
    if (!whole && !read.isError && read.data?.draft) {
      setInDraft(true);
      said.say(DRAFT_STAYS);
    }
    setToHeading(true);
  }

  /** Nothing was carried out. Where the refusal says that the question or
   * its draft is not what it was, the question is read again and what was
   * typed is kept. */
  async function wasRefused(refused: Refused, fromDraft: boolean) {
    if (finishedFirst(refused)) {
      await wasFinishedFirst();
      return;
    }
    const words = readAgainWords(refused, fromDraft);
    if (words === null) {
      said.say(refusalWords(refused));
      return;
    }
    const [read] = await Promise.all([question.refetch(), listChanged()]);
    said.say(read.isError ? refusalWords(refused) : words);
    if (fromDraft && !read.isError) {
      // The button that was pressed may be gone.
      setToHeading(true);
    }
  }

  /** This person's call changed nothing, so nothing is said of what
   * waits. */
  async function wasFinishedFirst() {
    setFirst(true);
    await Promise.all([question.refetch(), listChanged()]);
    setToHeading(true);
  }

  /** A call got no answer. Where the question then reads as this call would
   * have left it, the call was carried out after all; and where another
   * person finished it, that is what is said. In both what waits has
   * changed. */
  async function afterNoAnswer(): Promise<boolean> {
    const [read, listed] = await Promise.all([question.refetch(), listAgain()]);
    if (read.isError) {
      return false;
    }
    const last = tried.current;
    if (read.data && last !== null) {
      const { kind, before } = last;
      const ours = shows(read.data, kind, before, clean(typed));
      const others = before.handling === null && read.data.handling !== null;
      if (ours && (kind === "replied" || kind === "closed")) {
        setFinished(true);
      } else if (!ours && others) {
        setFirst(true);
      }
      if (ours || others) {
        // What became of the call is known, so nothing is held back.
        setKnown(true);
        waitingChanged();
        setToHeading(true);
        return true;
      }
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
      (caughtUp !== null && shown !== null && !caughtUp(shown));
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
    const waits = notHandled(shown.status);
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
        {waits &&
          !first &&
          shown.why.map((name) => (
            <p key={name} className="owner-question-why">
              {whyWords(name)}
            </p>
          ))}
        {shown.answer !== null && <Posted answer={shown.answer} />}
        {shown.handling !== null && <Handled handling={shown.handling} />}
        {shown.draft !== null && (
          <Draft
            question={shown}
            draft={shown.draft}
            user={user}
            said={said}
            onAct={(acts) => void act(acts, shown, true)}
          />
        )}
        {inDraft && !known && <Notice said={said} />}
        {waits && user !== null && (
          <Answer
            question={shown}
            user={user}
            typed={typed}
            onTyped={setTyped}
            said={said}
            onAct={(acts) => void act(acts, shown, false)}
          />
        )}
        {!inDraft && !known && <Notice said={said} />}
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
