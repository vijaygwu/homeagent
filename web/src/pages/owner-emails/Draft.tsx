// What the Owner reply agent made of an open email
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page"), under the email's
// text and above what a person does with it: for an email that is drafted,
// who drafted it and when, the model's name under that, small, and where a
// document of the association was recorded since, a line that says so; for
// one that needs a person, the pill and the stored reason, or that the
// draft was not used; and for both the points the draft left for a person
// and the parts of the reply that code left out, each with its rule in
// words. A reader who is offered no form reads the draft's answers here.
//
// Where the agent asked again for an answer that broke a rule
// (docs/specs/m4-2-3-owner-reply-repair.md, "The reading and the page"),
// one line says for how many and how many then passed the checks, directly
// above what the draft left out, for both.
//
// And what a finished email offers while its draft's proposal still waits:
// that proposal's rejection.
//
// A point, an answer, an open point and a reason are data: each is shown
// as text, character for character, and nothing here ever sets HTML.
import type { StaffUser } from "../../api/client";
import { OWNER_EMAIL, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { rejectDraft } from "./calls";
import { Notice, useSaid } from "./notice";
import type { Draft, DraftProposal } from "./reading";
import {
  AN_ANSWER,
  askedAgainWords,
  DRAFT_NOT_USED,
  DRAFT_STILL_WAITS,
  DRAFTED_BY,
  draftRefusalWords,
  figureWords,
  LEFT_OPEN,
  NOT_USED,
  RECORDED_SINCE,
  REJECTED_FOR_FINISHED,
  sectionWords,
  UNUSABLE_RULE,
} from "./words";

/** The line of a draft some answer of which the agent asked for again
 * (docs/specs/m4-2-3-owner-reply-repair.md, "The reading and the page"):
 * for how many, and how many then passed the checks, as text, in the class
 * of the model's line; nothing where no answer was asked for again, which
 * is every draft of the stand-in. It stands directly above what the draft
 * left out. */
function AskedAgain({ draft }: { draft: Draft }) {
  if (draft.repair_calls <= 0) {
    return null;
  }
  return (
    <p className="owner-email-draft-model">
      {askedAgainWords(draft.repair_calls, draft.repaired)}
    </p>
  );
}

/** The points a draft left for a person, and the parts of the reply that
 * code left out, each under its heading; nothing where there is neither. */
function LeftOut({ draft }: { draft: Draft }) {
  // An open point is told from another of the same words by its place.
  const open = draft.left_open.map((point, index) => ({
    number: index + 1,
    point,
  }));
  return (
    <>
      {open.length > 0 && (
        <>
          <h3>{LEFT_OPEN}</h3>
          <ul className="owner-email-draft-open">
            {open.map((entry) => (
              // An open point is text and is shown as text.
              <li key={entry.number}>{entry.point}</li>
            ))}
          </ul>
        </>
      )}
      {draft.unusable.length > 0 && (
        <>
          <h3>{NOT_USED}</h3>
          <ul className="owner-email-draft-unused">
            {draft.unusable.map((entry) => (
              // A part is told by its place among the reply's parts.
              <li key={entry.part}>
                <span className="owner-email-draft-point">
                  {entry.point ?? AN_ANSWER}
                </span>
                <span className="owner-email-draft-rule">
                  {UNUSABLE_RULE[entry.rule]}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}

/** A draft's answers as text, for a reader who is offered no form: each
 * part's point where it has one, its answer, and what it rests on. */
function Answers({ proposal }: { proposal: DraftProposal }) {
  const parts = proposal.parts.map((part, index) => ({
    number: index + 1,
    ...part,
  }));
  return (
    <ol className="owner-email-draft-parts">
      {parts.map((part) => (
        // The parts of a draft are never put in another order.
        <li key={part.number}>
          {part.point !== null && (
            <p className="owner-email-draft-point">{part.point}</p>
          )}
          {/* An answer is text and is shown as text. */}
          <p className="owner-email-draft-answer">{part.answer}</p>
          {part.sources.map((source) => (
            <p
              className="owner-email-draft-source"
              key={
                source.kind === "section"
                  ? `section ${source.document_id} ${source.section}`
                  : `figure ${source.figure}`
              }
            >
              {source.kind === "section"
                ? sectionWords(source.title, source.section, source.heading)
                : figureWords(source.text, source.value)}
            </p>
          ))}
        </li>
      ))}
    </ol>
  );
}

type NotesProps = {
  draft: Draft;
  /** The email's status: `drafted`, or `needs_person`. */
  needsPerson: boolean;
  /** Whether the draft's answers are shown here as text: for a reader who
   * is offered no form to hold them. */
  withAnswers: boolean;
};

/** The draft of an email that is not finished. It is the one element of
 * the screens with the class `owner-reply-draft`. */
export function DraftNotes({ draft, needsPerson, withAnswers }: NotesProps) {
  const proposal = draft.proposal;
  if (needsPerson) {
    const state = OWNER_EMAIL.needs_person;
    // A draft that needs a person holds the reason code stored for it. A
    // draft that was proposed has none: it needs a person since its
    // proposal was rejected.
    const reason =
      draft.reason ??
      (proposal !== null && proposal.status === "rejected"
        ? DRAFT_NOT_USED
        : null);
    return (
      <div className="owner-reply-draft">
        <p className={pillClass(state)}>{state.text}</p>
        {/* A stored reason is text and is shown as text. */}
        {reason !== null && (
          <p className="owner-email-draft-reason">{reason}</p>
        )}
        <AskedAgain draft={draft} />
        <LeftOut draft={draft} />
      </div>
    );
  }
  return (
    <div className="owner-reply-draft">
      <p className="owner-email-draft-by">
        {DRAFTED_BY}
        {BETWEEN}
        <Time value={draft.drafted_at} />
      </p>
      {/* The model's name, as stored: on a hosted copy it is the
          stand-in's. */}
      <p className="owner-email-draft-model">{draft.model}</p>
      {draft.documents_recorded_since && (
        <p className="owner-email-draft-recorded">{RECORDED_SINCE}</p>
      )}
      <AskedAgain draft={draft} />
      <LeftOut draft={draft} />
      {withAnswers && proposal !== null && <Answers proposal={proposal} />}
    </div>
  );
}

type RejectProps = {
  emailId: string;
  proposalId: string;
  user: StaffUser;
  /** The proposal was rejected: what waits has changed, and the email is
   * read again. */
  onRejected: () => Promise<unknown>;
  /** Another person decided the draft first: the pane says so and reads
   * the email again. */
  onDecided: () => Promise<unknown>;
  /** Asks the email and the list again, after a call with no answer;
   * resolves to whether they were answered. */
  onRefresh: () => Promise<boolean>;
};

/** What a finished email offers a person who may act while its draft's
 * proposal still waits: the sentence, and the button that rejects it. */
export function RejectDraft({
  emailId,
  proposalId,
  user,
  onRejected,
  onDecided,
  onRefresh,
}: RejectProps) {
  const said = useSaid(onRefresh);

  async function reject() {
    if (said.blocked) {
      return;
    }
    said.setBusy(true);
    said.say(null);
    const answer = await rejectDraft(
      user,
      emailId,
      proposalId,
      REJECTED_FOR_FINISHED,
    );
    if (answer.kind === "done") {
      await onRejected();
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else if (
      answer.refused.status === 409 &&
      answer.refused.code === "proposal_not_pending"
    ) {
      await onDecided();
    } else {
      said.say(draftRefusalWords(answer.refused));
    }
    said.setBusy(false);
  }

  return (
    <div className="owner-email-draft-waits">
      <p>{DRAFT_STILL_WAITS}</p>
      <div className="form-buttons">
        <button type="button" disabled={said.blocked} onClick={reject}>
          Reject the draft
        </button>
      </div>
      <Notice said={said} />
    </div>
  );
}
