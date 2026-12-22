// An owner's request to change the outside of a home, open beside the list
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"): who
// asked for what, the requests it is linked to, the others of its home, what
// software found in the documents
// (docs/specs/m4-8-architectural-request-agent.md), the day to decide by,
// what the documents say, and what was recorded or the form that records it.
//
// The association decides, and a person records it. A day that has passed
// marks the request, and nothing here says that it was approved for that.
//
// The texts of a request and of a decision are data: each is shown as text,
// character for character, and nothing here sets HTML.
//
// One press is sent at a time: its own call and, where that makes a proposed
// day needless, once it was carried out the call that rejects the proposal.
// After one with no answer nothing more is sent until the request was read
// again. What a person typed is kept through
// every failure: in the form while it stands, and to copy once it is gone.
import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { ARCHITECTURAL_REQUEST, CHANGE_KIND, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import { approveDraft, rejectDraft, type Sent } from "../owner-emails/calls";
import { clean, type Refused } from "../owner-emails/words";
import { Confirm } from "./Confirm";
import { sendDay, sendDecision } from "./calls";
import { DecideBy } from "./DecideBy";
import { DecisionForm } from "./DecisionForm";
import { DOCUMENTS_SAY, DocumentsSay } from "./DocumentsSay";
import { FoundInDocuments } from "./FoundInDocuments";
import {
  ALREADY_DEALT_WITH,
  ANOTHER_DAY_RECORDED,
  DISMISSED_BY_A_PERSON,
  proposalRefusal,
  REQUEST_DECIDED,
  STILL_WAITS,
} from "./foundWords";
import { Records } from "./Records";
import {
  type DecisionPayload,
  type Detail,
  hasText,
  isCorrection,
  isDecision,
  NOTHING_FILLED,
  type Proposal,
  payloadOf,
  requestKey,
  standingOf,
  type Values,
  waitingProposal,
} from "./reading";
import {
  ALREADY_RECORDED,
  changedWords,
  followsWords,
  isOfSection,
  isToPutRight,
  NO_LONGER_OWNS,
  NOT_STORED,
  refusalWords,
  SENT_AGAIN_SINCE,
  UNKNOWN,
  UNKNOWN_NOT_FETCHED,
} from "./words";

type Props = {
  requestId: string;
  /** The person who is offered the buttons, or null for a reader. */
  user: StaffUser | null;
  /** The address of a request beside the list, or the list's own, with the
   * list's choices kept. */
  addressOf: (requestId: string | undefined) => string;
  /** Says that what waits has changed: once for a decision. */
  waitingChanged: () => void;
  /** Says that the list has changed, every choice of it. */
  listChanged: () => Promise<unknown>;
};

/** Where a press was made, and so where the page says what it came to: at
 * the proposed day, at the day, at the form, or at the head of the pane once
 * its place is gone. */
type Place = "found" | "day" | "decision" | "head";

/** What the page says of the last call. */
type Said = {
  text: string;
  place: Place;
  /** It asks for the proposed day to be dismissed, and is said only while
   * that day waits. */
  whileWaits?: boolean;
};

/** A press that was made: the request as it was, what a reading would show
 * had its call been carried out, the call that then rejects the proposed day
 * it makes needless, and what was said where it was refused. */
type Tried = {
  place: "found" | "day" | "decision";
  before: Detail;
  shows: (read: Detail) => boolean;
  rejects: (() => Promise<Sent<unknown>>) | null;
  refused: { text: string; closesForms: boolean } | null;
};

/** The form that records: closed, being filled in, or shown as the owner
 * will read it. It is of the request as it was when the form was opened,
 * so that a record another person made since is never replaced unseen. */
type Form = { step: "fill" | "confirm"; of: Detail } | null;

/** Whether a reading's standing record is the one a payload would make. */
function stores(read: Detail, payload: DecisionPayload): boolean {
  const standing = standingOf(read);
  return (
    standing !== null &&
    standing.replaces_id === payload.replaces_id &&
    standing.outcome === payload.outcome &&
    standing.decided_by === (payload.decided_by ?? null) &&
    standing.decided_on === (payload.decided_on ?? null) &&
    standing.text === (payload.text ?? null) &&
    (standing.section?.section_number ?? null) ===
      (payload.section_number ?? null)
  );
}

export function RequestPane({
  requestId,
  user,
  addressOf,
  waitingChanged,
  listChanged,
}: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  const documents = useRef<HTMLHeadingElement>(null);
  const sectionLine = useRef<HTMLParagraphElement>(null);
  const formButton = useRef<HTMLButtonElement>(null);
  const anotherButton = useRef<HTMLButtonElement>(null);
  const [form, setForm] = useState<Form>(null);
  const [values, setValues] = useState<Values>(NOTHING_FILLED);
  const [day, setDay] = useState("");
  const [changesDay, setChangesDay] = useState(false);
  // How often "Ask for these" has filled in the form since it was opened:
  // each time it is drawn anew, with the keyboard at its text.
  const [asks, setAsks] = useState(0);
  // A text that was typed for a record that was not stored, once its form
  // is gone.
  const [unsaved, setUnsaved] = useState("");
  const [said, setSaid] = useState<Said | null>(null);
  const [busy, setBusy] = useState(false);
  // The request has to be read again before anything else is sent.
  const [stale, setStale] = useState(false);
  const blocked = busy || stale;
  const tried = useRef<Tried | null>(null);
  // What a reading must show before the request is drawn again, after a
  // call that was carried out: until then one that could not be read again
  // is not shown as it was. While the call and the reading are away the
  // pane stands as it did.
  const [caughtUp, setCaughtUp] = useState<((read: Detail) => boolean) | null>(
    null,
  );
  // Where the keyboard's place goes once the pane is drawn again: a form
  // that is gone took it along.
  const [goTo, setGoTo] = useState<
    "heading" | "button" | "section" | "another" | null
  >(null);
  useEffect(() => {
    if (goTo === null) {
      return;
    }
    const at = {
      heading,
      button: formButton,
      section: sectionLine,
      another: anotherButton,
    }[goTo];
    at.current?.focus();
    setGoTo(null);
  }, [goTo]);

  const request = useQuery({
    queryKey: requestKey(requestId),
    queryFn: async (): Promise<Detail | null> => {
      const { data, response } = await api.GET(
        "/api/architectural-requests/{request_id}",
        { params: { path: { request_id: requestId } } },
      );
      if (data) {
        return data;
      }
      // Neither is a failed read: the address names no request of the
      // company, or holds no id at all.
      if (response.status === 404 || response.status === 422) {
        return null;
      }
      throw new Error(`GET architectural request answered ${response.status}`);
    },
  });
  const shown = request.data;

  /** Sends a press's calls, and does what their end asks for. */
  async function act(
    call: Omit<Tried, "refused">,
    send: () => Promise<Sent<unknown>>,
  ) {
    if (blocked) {
      return;
    }
    tried.current = { ...call, refused: null };
    setBusy(true);
    setSaid(null);
    if (call.place !== "found") {
      setUnsaved("");
    }
    const answer = await send();
    if (answer.kind === "done") {
      await wasCarriedOut(call);
    } else if (answer.kind === "unknown") {
      await readAgain();
    } else {
      await wasRefused(answer.refused, call.place);
    }
    setBusy(false);
  }

  /** The press's own call was carried out. The proposed day it makes
   * needless is then rejected, and where that day still waits after it, the
   * page says so. */
  async function wasCarriedOut(call: Omit<Tried, "refused">) {
    const { place, before, rejects } = call;
    const rejected = rejects === null || (await rejects()).kind === "done";
    const { standing_id: stood, decide_by_record: was } = before;
    const waited = waitingProposal(before)?.id;
    setCaughtUp(() =>
      place === "found"
        ? (read: Detail) => waitingProposal(read)?.id !== waited
        : place === "day"
          ? (read: Detail) => read.decide_by_record?.at !== was?.at
          : (read: Detail) => read.standing_id !== stood,
    );
    const [read] = await Promise.all([request.refetch(), listChanged()]);
    wasRecorded(place);
    if (place === "day" && rejects !== null) {
      // A day changes no number of what waits, and a proposal does. It is asked
      // again however the rejection ended: one with no answer may have been
      // carried out, and one that was refused may have come second.
      waitingChanged();
    }
    if (!rejected && (read.isError || stillWaits(read.data))) {
      sayStillWaits(place);
    }
  }

  function stillWaits(read: Detail | null | undefined): boolean {
    return read ? waitingProposal(read) !== null : false;
  }

  function sayStillWaits(place: Tried["place"]) {
    if (place !== "found") {
      setSaid({ text: STILL_WAITS[place], place: "found", whileWaits: true });
    }
  }

  /** The call was carried out: its form is closed and emptied. The form of
   * the day gives the keyboard's place to its own button. */
  function wasRecorded(place: Tried["place"]) {
    setSaid(null);
    if (place === "day") {
      setDay("");
      setChangesDay(false);
      return;
    }
    if (place === "decision") {
      setForm(null);
      setValues(NOTHING_FILLED);
    } else {
      setChangesDay(false);
    }
    setGoTo("heading");
    waitingChanged();
  }

  /** The request is not what the person was shown: the forms are closed,
   * and a text that was typed stays to copy. Somebody else acted, so the
   * count of what waits is asked again. */
  function wasChanged(text: string) {
    waitingChanged();
    const typed =
      values.outcome !== "" && hasText(values.outcome)
        ? clean(values.text)
        : "";
    if (form !== null) {
      setUnsaved(typed);
    }
    setForm(null);
    setValues(NOTHING_FILLED);
    setDay("");
    setChangesDay(false);
    setSaid({ text, place: "head" });
    setGoTo("heading");
  }

  /** Nothing was carried out. */
  async function wasRefused(refused: Refused, place: Tried["place"]) {
    // What was typed in the forms is not of the proposed day, and stays.
    const ofProposal = place === "found" ? proposalRefusal(refused) : null;
    const changed = ofProposal ?? changedWords(refused);
    if (changed !== null) {
      if (tried.current !== null) {
        tried.current.refused = {
          text: changed,
          closesForms: ofProposal === null,
        };
      }
      await readAgain();
      return;
    }
    if (place === "decision" && isToPutRight(refused)) {
      // Back to the form, as it was filled in, but for a section that
      // cannot be named.
      setForm((now) => (now === null ? null : { ...now, step: "fill" }));
      if (isOfSection(refused)) {
        setValues((now) => ({ ...now, section: null }));
      }
    }
    setSaid({ text: refusalWords(refused), place });
  }

  /** Reads the request again: after a call with no answer, to learn what
   * became of it, and after one that was refused since the request had
   * changed. Nothing is sent until it was read. */
  async function readAgain() {
    const last = tried.current;
    if (last === null) {
      return;
    }
    const [read] = await Promise.all([request.refetch(), listChanged()]);
    if (read.isError || !read.data) {
      setStale(true);
      setSaid({
        text: last.refused?.text ?? UNKNOWN_NOT_FETCHED,
        place: last.place,
      });
      return;
    }
    setStale(false);
    if (last.refused !== null) {
      if (last.refused.closesForms) {
        wasChanged(last.refused.text);
      } else {
        ofProposedDay(last.refused.text);
      }
    } else if (last.shows(read.data)) {
      // It was carried out after all. The call that rejects the proposed
      // day was never sent.
      wasRecorded(last.place);
      if (last.rejects !== null && stillWaits(read.data)) {
        sayStillWaits(last.place);
      }
    } else if (read.data.standing_id !== last.before.standing_id) {
      wasChanged(ALREADY_RECORDED);
    } else if (last.place === "found" && !stillWaits(read.data)) {
      ofProposedDay(ALREADY_DEALT_WITH);
    } else {
      setSaid({ text: UNKNOWN, place: last.place });
    }
  }

  /** The proposed day is not what the person was shown. The count of
   * what waits is asked again. The button that was pressed may be gone. */
  function ofProposedDay(text: string) {
    waitingChanged();
    setSaid({ text, place: "found" });
    setGoTo("heading");
  }

  async function readAgainNow() {
    setBusy(true);
    await readAgain();
    setBusy(false);
  }

  /** The call that rejects the proposed day which waits now, or null where
   * none does. */
  function rejecting(person: StaffUser, reason: string): Tried["rejects"] {
    const proposal = shown ? waitingProposal(shown) : null;
    return proposal === null
      ? null
      : () => rejectDraft(person, requestId, proposal.id, reason);
  }

  function recordDay(before: Detail) {
    if (user === null) {
      return;
    }
    const stood = before.decide_by_record?.at;
    void act(
      {
        place: "day",
        before,
        shows: (read) =>
          read.decide_by_record?.day === day &&
          read.decide_by_record.at !== stood,
        rejects: rejecting(user, ANOTHER_DAY_RECORDED),
      },
      () => sendDay(user, before.id, day, stood),
    );
  }

  /** Approves the proposed day as it stands, or dismisses it. */
  function decideProposal(
    before: Detail,
    proposal: Proposal,
    status: "approved" | "rejected",
  ) {
    if (user === null) {
      return;
    }
    void act(
      {
        place: "found",
        before,
        shows: (read) =>
          read.reading?.proposal?.id === proposal.id &&
          read.reading.proposal.status === status,
        rejects: null,
      },
      () =>
        status === "approved"
          ? approveDraft(user, before.id, proposal.id)
          : rejectDraft(user, before.id, proposal.id, DISMISSED_BY_A_PERSON),
    );
  }

  function recordDecision(before: Detail, payload: DecisionPayload) {
    if (user === null) {
      return;
    }
    void act(
      {
        place: "decision",
        before,
        shows: (read) => stores(read, payload),
        // A request that is put back waits again, and may need the day.
        rejects:
          payload.outcome === "not_decided"
            ? null
            : rejecting(user, REQUEST_DECIDED),
      },
      () => sendDecision(user, payload),
    );
  }

  /** Opens the decision's form on "Ask for more information" with a text
   * filled in. Nothing is sent. */
  function askForThese(of: Detail, text: string) {
    setSaid(null);
    setValues({ ...values, outcome: "more_information", text });
    setForm({ step: "fill", of: form?.of ?? of });
    setAsks(asks + 1);
  }

  return (
    <div className="architectural-pane">
      <p className="architectural-back">
        <Link to={addressOf(undefined)}>Close</Link>
      </p>
      {pane()}
    </div>
  );

  /** What the last call came to, where its press was made. */
  function notice(place: Place): ReactNode {
    if (
      said === null ||
      said.place !== place ||
      (said.whileWaits && !stillWaits(shown))
    ) {
      return null;
    }
    const later =
      said.text === SENT_AGAIN_SINCE ? shown?.followed_by : undefined;
    return (
      <p className="error architectural-notice" role="alert">
        {said.text}
        {later && !stale && (
          <>
            {" "}
            <Link to={addressOf(later.id)}>Open the later request</Link>
          </>
        )}
        {stale && (
          <button type="button" disabled={busy} onClick={readAgainNow}>
            Fetch the request again
          </button>
        )}
      </p>
    );
  }

  /** A link that puts the keyboard's place, and so the window, on what the
   * documents say. */
  function toDocuments(words: string): ReactNode {
    return (
      <Link
        to={`${addressOf(requestId)}#${DOCUMENTS_SAY}`}
        replace
        onClick={() => documents.current?.focus()}
      >
        {words}
      </Link>
    );
  }

  function pane() {
    const unread =
      shown === undefined ||
      (caughtUp !== null && !busy && shown !== null && !caughtUp(shown));
    if (unread && request.isFetching) {
      return <p className="status">Loading the request…</p>;
    }
    if (unread) {
      return (
        <p className="error" role="alert">
          Could not load the request.{" "}
          <button type="button" onClick={() => request.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">No such request.</p>;
    }
    return open(shown);
  }

  function open(shown: Detail) {
    const state = ARCHITECTURAL_REQUEST[shown.status];
    const choosing =
      form?.step === "fill" &&
      values.outcome !== "" &&
      isDecision(values.outcome);
    return (
      <>
        <h2 ref={heading} tabIndex={-1}>
          Request from {shown.person.full_name}
        </h2>
        <dl className="architectural-head">
          <dt className="architectural-term">Association</dt>
          <dd className="architectural-fact">{shown.association.name}</dd>
          <dt className="architectural-term">Home</dt>
          <dd className="architectural-fact">
            {shown.unit.label}
            {BETWEEN}
            {shown.unit.street}
          </dd>
          <dt className="architectural-term">Sent</dt>
          <dd className="architectural-fact">
            <Time value={shown.sent_at} />
          </dd>
          <dt className="architectural-term">Kind</dt>
          <dd className="architectural-fact">{CHANGE_KIND[shown.kind]}</dd>
          <dt className="architectural-term">Status</dt>
          <dd className="architectural-fact">
            <span className={pillClass(state)}>{state.text}</span>
          </dd>
        </dl>
        <div className="architectural-text">{shown.text}</div>
        {notice("head")}
        {unsaved !== "" && (
          <div className="architectural-unsaved">
            <p className="architectural-line">{NOT_STORED}</p>
            <div className="architectural-typed">{unsaved}</div>
          </div>
        )}
        {linked(shown)}
        {!shown.owner_still_owns && (
          <p className="architectural-former">{NO_LONGER_OWNS}</p>
        )}
        <FoundInDocuments
          request={shown}
          mayAct={user !== null}
          blocked={blocked}
          dayOpen={changesDay}
          another={anotherButton}
          onRecordThis={(proposal) =>
            decideProposal(shown, proposal, "approved")
          }
          onRecordAnother={() => {
            setChangesDay(true);
            setSaid(null);
          }}
          onDismiss={(proposal) => decideProposal(shown, proposal, "rejected")}
          formText={form === null ? "" : clean(values.text)}
          onAsk={(text) => askForThese(shown, text)}
          toDocuments={toDocuments}
          notice={notice("found")}
        />
        {shown.status === "waiting" && (
          <DecideBy
            request={shown}
            mayAct={user !== null}
            proposed={stillWaits(shown)}
            open={changesDay}
            onOpen={(opens) => {
              setChangesDay(opens);
              setDay("");
              setSaid(null);
              if (!opens && shown.decide_by_record === null) {
                setGoTo("another");
              }
            }}
            day={day}
            onDay={setDay}
            blocked={blocked}
            onRecord={() => recordDay(shown)}
            toDocuments={toDocuments}
            notice={notice("day")}
          />
        )}
        <DocumentsSay
          associationId={shown.association.id}
          heading={documents}
          chosen={values.section}
          onChoose={
            choosing && !blocked
              ? (section) => {
                  setValues({ ...values, section });
                  setGoTo("section");
                }
              : null
          }
        />
        <Records request={shown} />
        {user !== null && recording(shown)}
      </>
    );
  }

  /** The requests this one follows or is followed by, and the others of
   * its home. */
  function linked(shown: Detail) {
    const { follows, followed_by: later, others } = shown;
    return (
      <>
        {follows !== null && (
          <p className="architectural-link">
            This follows{" "}
            <Link to={addressOf(follows.id)}>
              a request of {dayInWords(follows.sent_on)}
            </Link>
            {followsWords(follows.status)}
          </p>
        )}
        {later !== null && (
          <p className="architectural-link">
            The owner{" "}
            <Link to={addressOf(later.id)}>
              sent this again on {dayInWords(later.sent_on)}
            </Link>
            .
          </p>
        )}
        {others.length > 0 && (
          <section className="architectural-part">
            <h3 className="architectural-title">
              Other requests for this home
            </h3>
            <ul className="architectural-other-list">
              {others.map((other) => (
                <li key={other.id} className="architectural-other">
                  <span className="architectural-other-day">
                    {dayInWords(other.sent_on)}
                  </span>
                  <Link to={addressOf(other.id)}>
                    {CHANGE_KIND[other.kind]}
                  </Link>
                  <span
                    className={pillClass(ARCHITECTURAL_REQUEST[other.status])}
                  >
                    {ARCHITECTURAL_REQUEST[other.status].text}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </>
    );
  }

  /** The button that opens the form, the form, or what the owner will
   * read. */
  function recording(shown: Detail) {
    if (form === null) {
      const waits = !isCorrection(shown);
      if (!waits && !shown.may_correct) {
        return null;
      }
      return (
        <button
          type="button"
          className={
            waits ? "primary architectural-open" : "architectural-open"
          }
          ref={formButton}
          disabled={blocked}
          onClick={() => {
            setSaid(null);
            setUnsaved("");
            setAsks(0);
            setForm({ step: "fill", of: shown });
          }}
        >
          {waits ? "Record what was decided" : "Correct this"}
        </button>
      );
    }
    const payload = payloadOf(form.of, values);
    if (form.step === "confirm" && payload !== null) {
      return (
        <Confirm
          request={form.of}
          payload={payload}
          blocked={blocked}
          onRecord={() => recordDecision(form.of, payload)}
          onBack={() => {
            setSaid(null);
            setForm({ ...form, step: "fill" });
          }}
          notice={notice("decision")}
        />
      );
    }
    return (
      <DecisionForm
        key={asks}
        atText={asks > 0}
        correction={isCorrection(form.of)}
        values={values}
        onValues={setValues}
        sectionLine={sectionLine}
        blocked={blocked}
        onContinue={() => {
          if (payload !== null) {
            setSaid(null);
            setAsks(0);
            setForm({ ...form, step: "confirm" });
          }
        }}
        onCancel={() => {
          setSaid(null);
          setForm(null);
          setValues(NOTHING_FILLED);
          setGoTo("button");
        }}
        toDocuments={toDocuments}
        notice={notice("decision")}
      />
    );
  }
}
