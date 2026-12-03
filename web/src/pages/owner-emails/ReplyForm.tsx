// The form that writes a reply to an owner's email
// (docs/specs/m4-2-1-owner-emails.md, "The reply's form"): an association,
// a home where the sender owns one there, and the reply in parts, each an
// answer with what it rests on. Code writes the letter from the parts: the
// form asks for it, shows it as text in its own place, and a person
// finalizes the letter they read. The command is sent the body the
// letter's reading was sent, with the digest that reading gave, and no
// other.
//
// The form is drawn by the open email, in the place of its two buttons,
// and only while it is open. What was typed stays while the letter is
// shown and after a refusal, and is gone once the form is closed.
//
// A source belongs to the association or the home it was chosen for, so
// changing the association empties every source and changing the home
// removes every figure, each after the form asks. That a figure is cited
// only for a home the sender owns today is the command's to hold, and not
// this form's: the form only chooses what it offers.
//
// A point and an answer are text: each is sent as text, without a NUL
// character, and shown as text. Nothing here ever sets HTML.
//
// The form can open holding a draft of the Owner reply agent
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page"): the association of
// the draft's row, and the home and the parts of the proposal's stored
// payload. It is the same form, and every field can be changed. Under the
// letter a person then reads stands one of three buttons. "Finalize as
// drafted" approves the draft's proposal, where the proposal waits, nothing
// was changed and the letter is the one that was drafted. "Finalize with
// changes" sends the person's own command and then rejects the proposal.
// "Finalize the reply" is the form's own, where no proposal waits.
import { useQuery } from "@tanstack/react-query";
import {
  type FormEvent,
  type RefObject,
  useEffect,
  useRef,
  useState,
} from "react";
import { type Association, api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { AddFigure } from "./AddFigure";
import { AddSection } from "./AddSection";
import {
  type Basis,
  citesAFigure,
  type HeldSource,
  sameBody,
  sourceSent,
} from "./basis";
import { approveDraft, readLetter, rejectDraft, sent } from "./calls";
import { Notice, useSaid } from "./notice";
import {
  type Detail,
  type FinalizePayload,
  type Letter,
  type LetterBody,
  MAX_ANSWER_LENGTH,
  MAX_PARTS,
  MAX_POINT_LENGTH,
  MAX_SOURCES,
  type Sender,
  type SenderHome,
} from "./reading";
import {
  ASK_ASSOCIATION,
  ASK_HOME,
  clean,
  draftRefusalWords,
  figureWords,
  HOME_GONE,
  READ_AGAIN_TODAY,
  REJECTED_FOR_CHANGES,
  type Refused,
  refusalWords,
  sectionWords,
  WITHOUT_LEFT_OUT,
} from "./words";

// The most associations GET /api/associations gives on one page.
const ASSOCIATIONS_PAGE_SIZE = 200;

/** A source as the form holds it: what the command is sent of it, and
 * what the form shows of it. */
type Source = HeldSource;

/** One part of a reply as a person is writing it. `id` tells the parts
 * apart while one is removed: it is the form's own and is never sent. */
type Part = { id: number; point: string; answer: string; sources: Source[] };

/** Which of an answer's two lists is open: one at a time. */
type Picking = { partId: number; what: "section" | "figure" };

/** What the form is asking about, and the choice it would then make. */
type Asking = { what: "association" | "home"; to: string };

/** The letter a person is reading, with the body its reading was sent. */
type Reviewed = { body: LetterBody; letter: Letter };

function sourceKey(source: Source): string {
  return source.kind === "section"
    ? `section ${source.document_id} ${source.section}`
    : `figure ${source.figure}`;
}

function sourceWords(source: Source): string {
  return source.kind === "section"
    ? sectionWords(source.title, source.section, source.heading)
    : figureWords(source.text, source.value);
}

/** The sender's homes of an association, in the server's order. */
function homesIn(sender: Sender, associationId: string): SenderHome[] {
  return sender.homes.filter((home) => home.association_id === associationId);
}

/** The home that is chosen already for an association: the sender's one
 * home there, and none where the sender owns no home there or several. */
function onlyHomeIn(sender: Sender, associationId: string): string {
  const homes = homesIn(sender, associationId);
  return homes.length === 1 ? (homes[0]?.unit_id ?? "") : "";
}

/** The association that is chosen already: the one the sender's homes are
 * of, and none where the sender owns no home or homes of several. */
function startingAssociation(sender: Sender): string {
  const ids = new Set(sender.homes.map((home) => home.association_id));
  const [only] = ids;
  return ids.size === 1 && only !== undefined ? only : "";
}

/** The company's associations as the form offers them: the sender's
 * first, in the server's order of the sender's homes, and after them the
 * others, in the order of their reading. The association of a draft the
 * form holds is offered before the reading has come, after the sender's:
 * it is the one that is chosen. */
function choicesOf(
  sender: Sender,
  all: Association[],
  basis: Basis | null,
): { id: string; name: string }[] {
  const names = new Map<string, string>();
  for (const home of sender.homes) {
    if (!names.has(home.association_id)) {
      names.set(home.association_id, home.association_name);
    }
  }
  if (basis !== null && !names.has(basis.associationId)) {
    names.set(basis.associationId, basis.associationName);
  }
  for (const association of all) {
    if (!names.has(association.id)) {
      names.set(association.id, association.name);
    }
  }
  return Array.from(names, ([id, name]) => ({ id, name }));
}

type Props = {
  /** The open email, which is not finished. */
  mail: Detail;
  user: StaffUser;
  /** The draft the form opens holding, or null for a form that opens
   * empty. */
  basis?: Basis | null;
  /** The reply was finalized: the pane shows the email as it then is. */
  onFinished: () => Promise<unknown>;
  /** Asks the email and the list again, after a call with no answer;
   * resolves to whether they were answered. */
  onRefresh: () => Promise<boolean>;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
  /** For an email that is drafted, whose form stands open with it: opens
   * the form that sets the email aside in this form's place. Where it is
   * given, the form offers "Set aside" in the place of "Cancel". */
  onSetAside?: () => void;
  /** That button, so that the pane can put the keyboard's place on it. */
  asideButton?: RefObject<HTMLButtonElement | null>;
  /** Another person decided the draft first: the pane says so and reads
   * the email again. */
  onDecided?: () => Promise<unknown>;
  /** Whether the keyboard's place is put in the form's first field when
   * the form is first drawn: so for a form a button opened, and not for
   * one that stands open with its email. */
  takesPlace?: boolean;
};

export function ReplyForm({
  mail,
  user,
  basis = null,
  onFinished,
  onRefresh,
  onCancel,
  onSetAside,
  asideButton,
  onDecided,
  takesPlace = true,
}: Props) {
  const { sender } = mail;
  // With a draft: the association of the draft's row, and the home and
  // the parts of its proposal. Without one: what the sender's homes give.
  const [associationId, setAssociationId] = useState(() =>
    basis === null ? startingAssociation(sender) : basis.associationId,
  );
  // The chosen home, or an empty text for "No home".
  const [unitId, setUnitId] = useState(() =>
    basis === null
      ? onlyHomeIn(sender, startingAssociation(sender))
      : basis.unitId,
  );
  const [parts, setParts] = useState<Part[]>(() =>
    basis === null
      ? [{ id: 0, point: "", answer: "", sources: [] }]
      : basis.parts.map((part, index) => ({ id: index, ...part })),
  );
  // The number the next part is told by.
  const nextId = useRef(basis === null ? 1 : basis.parts.length);
  const [picking, setPicking] = useState<Picking | null>(null);
  const [asking, setAsking] = useState<Asking | null>(null);
  // The letter that is shown in the place of the form, or none.
  const [reviewed, setReviewed] = useState<Reviewed | null>(null);
  // Whether the box above "Finalize as drafted" is ticked, for the letter
  // that is shown: a letter that is read again is asked about again.
  const [ticked, setTicked] = useState(false);
  const said = useSaid(onRefresh);

  /** A refusal in words: a draft's own for a figure that has changed since
   * the reply was drafted, and the page's for everything else. */
  function wordsOf(refused: Refused): string {
    return basis === null ? refusalWords(refused) : draftRefusalWords(refused);
  }

  const associationField = useRef<HTMLSelectElement>(null);
  const homeField = useRef<HTMLSelectElement>(null);
  const question = useRef<HTMLParagraphElement>(null);
  const letter = useRef<HTMLDivElement>(null);
  const answerFields = useRef(new Map<number, HTMLTextAreaElement>());
  const openers = useRef(new Map<string, HTMLButtonElement>());
  // Where the keyboard's place goes once the form is drawn again: a field
  // a question was about, or the button that opened a list.
  const [place, setPlace] = useState<string | null>(null);

  // The keyboard's place is put in the form's first field when a button
  // opens it. A form that stands open with its email takes no place: the
  // email is read first.
  const takesPlaceFirst = useRef(takesPlace);
  useEffect(() => {
    if (takesPlaceFirst.current) {
      associationField.current?.focus();
    }
  }, []);
  // And on a question's sentence when it is asked, which takes the place
  // without being a stop of the Tab key, so that a key held down changes
  // nothing.
  useEffect(() => {
    if (asking !== null) {
      question.current?.focus();
    }
  }, [asking]);
  // And on the letter when it is shown, for the same reason, and back in
  // the form's first field when the form stands again.
  const hadLetter = useRef(false);
  const shownLetter = reviewed !== null;
  useEffect(() => {
    if (shownLetter) {
      letter.current?.focus();
    } else if (hadLetter.current) {
      associationField.current?.focus();
    }
    hadLetter.current = shownLetter;
  }, [shownLetter]);
  useEffect(() => {
    if (place === null) {
      return;
    }
    const wanted =
      place === "home"
        ? (homeField.current ?? associationField.current)
        : place === "association"
          ? associationField.current
          : openers.current.get(place);
    wanted?.focus();
    setPlace(null);
  }, [place]);

  // Every association of the company: each page of 200, until there is no
  // next one, as the questionnaire's form reads them.
  const associations = useQuery({
    queryKey: ["owner-email-associations"],
    queryFn: async (): Promise<Association[]> => {
      const all: Association[] = [];
      let cursor: string | undefined;
      do {
        const { data, response } = await api.GET("/api/associations", {
          params: { query: { limit: ASSOCIATIONS_PAGE_SIZE, cursor } },
        });
        if (!data) {
          throw new Error(`GET /api/associations answered ${response.status}`);
        }
        all.push(...data.items);
        cursor = data.next_cursor ?? undefined;
      } while (cursor !== undefined);
      return all;
    },
  });
  const choices = choicesOf(sender, associations.data ?? [], basis);
  // The sender's homes of the chosen association: the field Home is drawn
  // only where there is one.
  const homes = homesIn(sender, associationId);

  function changePart(id: number, change: Partial<Part>) {
    setParts((current) =>
      current.map((part) => (part.id === id ? { ...part, ...change } : part)),
    );
  }

  /** The association is changed: the home is the sender's one home there,
   * or none, and every source goes. */
  function changeAssociation(to: string) {
    setAssociationId(to);
    setUnitId(onlyHomeIn(sender, to));
    setParts((current) => current.map((part) => ({ ...part, sources: [] })));
    setPicking(null);
  }

  /** The home is changed: every figure goes, and the sections stay. */
  function changeHome(to: string) {
    setUnitId(to);
    setParts((current) =>
      current.map((part) => ({
        ...part,
        sources: part.sources.filter((source) => source.kind !== "figure"),
      })),
    );
    // An open list of figures is the home's that was chosen.
    setPicking((current) => (current?.what === "figure" ? null : current));
  }

  function chooseAssociation(to: string) {
    if (to === associationId) {
      return;
    }
    // A source belongs to the association it was chosen for: the form
    // asks before it empties them.
    if (parts.some((part) => part.sources.length > 0)) {
      setAsking({ what: "association", to });
    } else {
      changeAssociation(to);
    }
  }

  function chooseHome(to: string) {
    if (to === unitId) {
      return;
    }
    // A figure belongs to the home it was chosen for: the form asks
    // before it removes them.
    const cited = parts.some((part) =>
      part.sources.some((source) => source.kind === "figure"),
    );
    if (cited) {
      setAsking({ what: "home", to });
    } else {
      changeHome(to);
    }
  }

  /** The question is answered: the change is made, or nothing is. */
  function answerQuestion(change: boolean) {
    if (asking === null) {
      return;
    }
    if (change && asking.what === "association") {
      changeAssociation(asking.to);
    } else if (change) {
      changeHome(asking.to);
    }
    setAsking(null);
    setPlace(asking.what);
  }

  /** A source is added to a part, once: one that is there already is not
   * added again. The list it came from closes. */
  function addSource(partId: number, source: Source, from: Picking) {
    setParts((current) =>
      current.map((part) =>
        part.id === partId &&
        !part.sources.some((held) => sourceKey(held) === sourceKey(source))
          ? { ...part, sources: [...part.sources, source] }
          : part,
      ),
    );
    closeList(from);
  }

  function closeList(from: Picking) {
    setPicking(null);
    setPlace(`${from.partId}:${from.what}`);
  }

  function removePart(id: number) {
    setParts((current) => current.filter((part) => part.id !== id));
    setPicking((current) => (current?.partId === id ? null : current));
  }

  /** The body the letter's reading is sent, and the command after it: the
   * association, the home or null, and each part with its point, or null
   * where none was typed, its answer and its sources. */
  function bodyOf(): LetterBody {
    return {
      association_id: associationId,
      unit_id: unitId === "" ? null : unitId,
      parts: parts.map((part) => {
        const point = clean(part.point);
        return {
          point: point === "" ? null : point,
          answer: clean(part.answer),
          sources: part.sources.map(sourceSent),
        };
      }),
    };
  }

  async function review(event: FormEvent) {
    event.preventDefault();
    if (said.blocked || asking !== null) {
      return;
    }
    // A required field left empty sends nothing: the keyboard's place is
    // put in it.
    if (associationId === "") {
      associationField.current?.focus();
      return;
    }
    const body = bodyOf();
    const empty = body.parts.findIndex((part) => part.answer === "");
    if (empty !== -1) {
      answerFields.current.get(parts[empty]?.id ?? -1)?.focus();
      return;
    }
    said.setBusy(true);
    said.say(null);
    const answer = await readLetter(mail.id, body);
    if (answer.kind === "done") {
      // The letter stands in the place of the form, with the body it was
      // asked for: that body is what is finalized. A box that was ticked
      // was ticked for the letter before.
      setTicked(false);
      setReviewed({ body, letter: answer.result });
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else {
      // The form stays as it was typed.
      said.say(wordsOf(answer.refused));
    }
    said.setBusy(false);
  }

  // The draft's proposal, while it waits for a person.
  const pending = basis?.pending ?? null;
  // Nothing of the draft was changed: the body the shown letter was read
  // for is the body the proposal's own payload is. A draft whose home the
  // sender no longer owns never is: the form could not hold that home.
  const unchanged =
    reviewed !== null &&
    basis !== null &&
    sameBody(reviewed.body, basis.drafted);
  // The shown letter is the one that was drafted: an approval makes it.
  const asDrafted =
    reviewed !== null &&
    pending !== null &&
    unchanged &&
    reviewed.letter.letter_sha256 === pending.letterSha256;
  // Nothing was changed and the letter is another: its figures are of
  // today, and the draft's were of the day it was drafted.
  const byItsDay =
    reviewed !== null &&
    pending !== null &&
    unchanged &&
    !asDrafted &&
    citesAFigure(reviewed.body);
  // A draft that left a point open or did not use a part answers less
  // than the email asked, and an email is finished once: such a draft is
  // finalized as drafted only once its box is ticked.
  const asksFirst = asDrafted && (basis?.leftOut ?? false);

  /** "Finalize as drafted": one call, the approval of the draft's
   * proposal, which carries the stored reply out as this person. */
  async function approve() {
    if (said.blocked || pending === null || !asDrafted) {
      return;
    }
    if (asksFirst && !ticked) {
      return;
    }
    said.setBusy(true);
    said.say(null);
    const answer = await approveDraft(user, mail.id, pending.proposalId);
    if (answer.kind === "done") {
      await onFinished();
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else if (
      answer.refused.status === 409 &&
      answer.refused.code === "proposal_not_pending" &&
      onDecided !== undefined
    ) {
      // Another person decided the draft first: the pane says so, and
      // reads the email again.
      await onDecided();
    } else {
      // The letter stays, with the refusal above it.
      said.say(wordsOf(answer.refused));
    }
    said.setBusy(false);
  }

  /** "Finalize with changes" and "Finalize the reply": the person's own
   * command, and after it, where a draft's proposal waits, that
   * proposal's rejection. */
  async function finalize() {
    if (said.blocked || reviewed === null) {
      return;
    }
    // What the letter's reading was sent, the email, and the digest of
    // the letter that is shown, and of no other.
    const payload: FinalizePayload = {
      email_id: mail.id,
      ...reviewed.body,
      letter_sha256: reviewed.letter.letter_sha256,
    };
    said.setBusy(true);
    said.say(null);
    // The scope of a key is the user, the command and the email, so the
    // same reply sent again goes out under the key it had.
    const key = keyFor(
      { userId: user.id, command: "finalize_owner_reply", rowId: mail.id },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/finalize_owner_reply", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      if (pending !== null) {
        // The reply was carried out, so the draft can no longer be used:
        // its proposal is rejected. The email is finished whatever comes
        // of this second call, whose answer is not read: a proposal it
        // leaves waiting is offered for rejection on the finished email.
        await rejectDraft(
          user,
          mail.id,
          pending.proposalId,
          REJECTED_FOR_CHANGES,
        );
      }
      await onFinished();
    } else if (answer.kind === "unknown") {
      await said.afterNoAnswer();
    } else {
      // The letter stays, with the refusal above it. Nothing is sent
      // after a refusal.
      said.say(wordsOf(answer.refused));
    }
    said.setBusy(false);
  }

  if (reviewed !== null) {
    return (
      <div className="owner-email-review">
        <Notice said={said} takesPlace />
        {/* The letter is text and is shown as text, in an element of its
            own: the style sheet keeps its line breaks. */}
        <div className="owner-email-letter" ref={letter} tabIndex={-1}>
          {reviewed.letter.letter}
        </div>
        {byItsDay && (
          <p className="owner-email-draft-note">{READ_AGAIN_TODAY}</p>
        )}
        {asksFirst && (
          <label className="owner-email-draft-tick">
            <input
              type="checkbox"
              checked={ticked}
              onChange={(event) => setTicked(event.target.checked)}
            />{" "}
            {WITHOUT_LEFT_OUT}
          </label>
        )}
        <div className="form-buttons">
          {asDrafted ? (
            <button
              type="button"
              className="primary"
              disabled={said.blocked || (asksFirst && !ticked)}
              onClick={approve}
            >
              Finalize as drafted
            </button>
          ) : (
            <button
              type="button"
              className="primary"
              disabled={said.blocked}
              onClick={finalize}
            >
              {pending !== null
                ? "Finalize with changes"
                : "Finalize the reply"}
            </button>
          )}
          {/* Back to the form, as it was typed. */}
          <button
            type="button"
            className="quiet"
            disabled={said.busy}
            onClick={() => {
              said.say(null);
              setReviewed(null);
            }}
          >
            Back
          </button>
        </div>
      </div>
    );
  }

  return (
    <form className="owner-email-reply-form" onSubmit={review}>
      <Notice said={said} takesPlace />
      {/* The draft named a home the sender no longer owns: the form holds
          no home and none of the draft's figures, and says so. */}
      {basis?.homeGone && <p className="owner-email-draft-note">{HOME_GONE}</p>}
      <label>
        Association
        <select
          className="owner-email-field"
          ref={associationField}
          required
          value={associationId}
          onChange={(event) => chooseAssociation(event.target.value)}
        >
          {associationId === "" && (
            <option value="">
              {associations.isPending ? "Loading…" : "Choose an association"}
            </option>
          )}
          {choices.map((choice) => (
            <option key={choice.id} value={choice.id}>
              {choice.name}
            </option>
          ))}
        </select>
      </label>
      {associations.isError && (
        <p className="error" role="alert">
          Could not load the associations.{" "}
          <button type="button" onClick={() => associations.refetch()}>
            Try again
          </button>
        </p>
      )}
      {homes.length > 0 && (
        <label>
          Home
          <select
            className="owner-email-field"
            ref={homeField}
            value={unitId}
            onChange={(event) => chooseHome(event.target.value)}
          >
            {homes.map((home) => (
              <option key={home.unit_id} value={home.unit_id}>
                {home.unit_label}
              </option>
            ))}
            <option value="">No home</option>
          </select>
        </label>
      )}
      {asking !== null && (
        <div className="owner-email-question">
          <p ref={question} tabIndex={-1}>
            {asking.what === "association" ? ASK_ASSOCIATION : ASK_HOME}
          </p>
          <div className="form-buttons">
            <button
              type="button"
              className="primary"
              onClick={() => answerQuestion(true)}
            >
              {asking.what === "association"
                ? "Change the association"
                : "Change the home"}
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => answerQuestion(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
      {parts.map((part, index) => (
        <fieldset className="owner-email-part" key={part.id}>
          <legend>Answer {index + 1}</legend>
          <label>
            What this answers
            <input
              className="owner-email-field"
              type="text"
              maxLength={MAX_POINT_LENGTH}
              value={part.point}
              onChange={(event) =>
                changePart(part.id, { point: event.target.value })
              }
            />
          </label>
          <label>
            Answer
            <textarea
              className="owner-email-field"
              ref={(field) => {
                if (field === null) {
                  answerFields.current.delete(part.id);
                } else {
                  answerFields.current.set(part.id, field);
                }
              }}
              rows={5}
              required
              maxLength={MAX_ANSWER_LENGTH}
              value={part.answer}
              onChange={(event) =>
                changePart(part.id, { answer: event.target.value })
              }
            />
          </label>
          <div className="owner-email-sources">
            <h3>Sources</h3>
            {part.sources.length > 0 && (
              <ol>
                {part.sources.map((source) => (
                  <li key={sourceKey(source)}>
                    <span className="owner-email-source">
                      {sourceWords(source)}
                    </span>{" "}
                    <button
                      type="button"
                      onClick={() =>
                        changePart(part.id, {
                          sources: part.sources.filter(
                            (held) => held !== source,
                          ),
                        })
                      }
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ol>
            )}
            {sourcesTools(part)}
          </div>
          {/* Each answer but the first can be taken out. */}
          {index > 0 && (
            <div className="form-buttons">
              <button
                type="button"
                className="quiet"
                onClick={() => removePart(part.id)}
              >
                Remove this answer
              </button>
            </div>
          )}
        </fieldset>
      ))}
      {/* A reply holds at most twelve answers. */}
      {parts.length < MAX_PARTS && (
        <div className="form-buttons">
          <button
            type="button"
            onClick={() => {
              setParts((current) => [
                ...current,
                { id: nextId.current, point: "", answer: "", sources: [] },
              ]);
              nextId.current += 1;
            }}
          >
            Add another answer
          </button>
        </div>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={said.blocked || asking !== null}>
          Review the letter
        </button>
        {/* Not while the form sends, nor while a result is not known. The
            form of an email that is drafted stands open with it and is not
            closed: it offers the way to set the email aside. */}
        {onSetAside === undefined ? (
          <button
            type="button"
            className="quiet"
            disabled={said.blocked}
            onClick={onCancel}
          >
            Cancel
          </button>
        ) : (
          <button
            type="button"
            className="quiet"
            ref={asideButton}
            disabled={said.blocked}
            onClick={onSetAside}
          >
            Set aside
          </button>
        )}
      </div>
    </form>
  );

  /** What stands under an answer's sources: the list that is open for
   * it, or the buttons that open one. */
  function sourcesTools(part: Part) {
    if (picking?.partId === part.id && picking.what === "section") {
      const from = picking;
      return (
        <AddSection
          associationId={associationId}
          onAdd={(hit) =>
            addSource(
              part.id,
              {
                kind: "section",
                document_id: hit.document_id,
                section: hit.number,
                title: hit.title,
                heading: hit.heading,
              },
              from,
            )
          }
          onClose={() => closeList(from)}
        />
      );
    }
    if (
      picking?.partId === part.id &&
      picking.what === "figure" &&
      unitId !== ""
    ) {
      const from = picking;
      return (
        <AddFigure
          emailId={mail.id}
          unitId={unitId}
          onAdd={(figure) =>
            addSource(
              part.id,
              {
                kind: "figure",
                figure: figure.name,
                value: figure.value,
                text: figure.text,
              },
              from,
            )
          }
          onClose={() => closeList(from)}
        />
      );
    }
    // An answer rests on at most five sources: with five, no more is
    // offered.
    if (part.sources.length >= MAX_SOURCES) {
      return null;
    }
    const opener =
      (what: Picking["what"]) => (button: HTMLButtonElement | null) => {
        const name = `${part.id}:${what}`;
        if (button === null) {
          openers.current.delete(name);
        } else {
          openers.current.set(name, button);
        }
      };
    return (
      <div className="form-buttons">
        <button
          type="button"
          ref={opener("section")}
          onClick={() => {
            // The search is of the chosen association's documents: with
            // none chosen, the keyboard's place is put in that field.
            if (associationId === "") {
              associationField.current?.focus();
            } else {
              setPicking({ partId: part.id, what: "section" });
            }
          }}
        >
          Add a section
        </button>
        {/* A figure is of a home's account: none is offered without a
            home. */}
        {unitId !== "" && (
          <button
            type="button"
            ref={opener("figure")}
            onClick={() => setPicking({ partId: part.id, what: "figure" })}
          >
            Add a figure of the account
          </button>
        )}
      </div>
    );
  }
}
