// An owner's request to change the outside of a home, open beside the list
// (docs/specs/m2-3-architectural-requests.md, "What the staff see"): who
// asked for what, the requests it is linked to, the others of its home, the
// day to decide by, what the documents say, and what was recorded or the
// form that records it.
//
// The association decides, and a person records it. A day that has passed
// marks the request, and nothing here says that it was approved for that.
//
// The texts of a request and of a decision are data: each is shown as text,
// character for character, and nothing here sets HTML.
//
// One call is sent at a time. After one with no answer nothing more is sent
// until the request was read again. What a person typed is kept through
// every failure: in the form while it stands, and to copy once it is gone.
import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { ARCHITECTURAL_REQUEST, CHANGE_KIND, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import type { Sent } from "../owner-emails/calls";
import { clean, type Refused } from "../owner-emails/words";
import { Confirm } from "./Confirm";
import { sendDay, sendDecision } from "./calls";
import { DecideBy } from "./DecideBy";
import { DecisionForm } from "./DecisionForm";
import { DOCUMENTS_SAY, DocumentsSay } from "./DocumentsSay";
import { Records } from "./Records";
import {
  type DecisionPayload,
  type Detail,
  hasText,
  isCorrection,
  isDecision,
  NOTHING_FILLED,
  payloadOf,
  requestKey,
  standingOf,
  type Values,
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
 * the day, at the form, or at the head of the pane once either is gone. */
type Place = "day" | "decision" | "head";

/** What the page says of the last call. */
type Said = { text: string; place: Place };

/** A call that was made: the request as it was, what a reading would show
 * had it been carried out, and what was said where it was refused. */
type Tried = {
  place: "day" | "decision";
  before: Detail;
  shows: (read: Detail) => boolean;
  refused: string | null;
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
  const [form, setForm] = useState<Form>(null);
  const [values, setValues] = useState<Values>(NOTHING_FILLED);
  const [day, setDay] = useState("");
  const [changesDay, setChangesDay] = useState(false);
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
  const [goTo, setGoTo] = useState<"heading" | "button" | "section" | null>(
    null,
  );
  useEffect(() => {
    if (goTo === null) {
      return;
    }
    const at = { heading, button: formButton, section: sectionLine }[goTo];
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

  /** Sends one call, and does what its end asks for. */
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
    setUnsaved("");
    const answer = await send();
    if (answer.kind === "done") {
      const { standing_id: stood, decide_by_record: was } = call.before;
      setCaughtUp(() =>
        call.place === "day"
          ? (read: Detail) => read.decide_by_record?.at !== was?.at
          : (read: Detail) => read.standing_id !== stood,
      );
      await Promise.all([request.refetch(), listChanged()]);
      wasRecorded(call.place);
    } else if (answer.kind === "unknown") {
      await readAgain();
    } else {
      await wasRefused(answer.refused, call.place);
    }
    setBusy(false);
  }

  /** The call was carried out: its form is closed and emptied. The form of
   * the day gives the keyboard's place to its own button. */
  function wasRecorded(place: Tried["place"]) {
    setSaid(null);
    if (place === "day") {
      setDay("");
      setChangesDay(false);
    } else {
      setForm(null);
      setValues(NOTHING_FILLED);
      setGoTo("heading");
      waitingChanged();
    }
  }

  /** The request is not what the person was shown: the forms are closed,
   * and a text that was typed stays to copy. */
  function wasChanged(text: string) {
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
    const changed = changedWords(refused);
    if (changed !== null) {
      if (tried.current !== null) {
        tried.current.refused = changed;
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
        text: last.refused ?? UNKNOWN_NOT_FETCHED,
        place: last.place,
      });
      return;
    }
    setStale(false);
    if (last.refused !== null) {
      wasChanged(last.refused);
    } else if (last.shows(read.data)) {
      // It was carried out after all.
      wasRecorded(last.place);
    } else if (read.data.standing_id !== last.before.standing_id) {
      waitingChanged();
      wasChanged(ALREADY_RECORDED);
    } else {
      setSaid({ text: UNKNOWN, place: last.place });
    }
  }

  async function readAgainNow() {
    setBusy(true);
    await readAgain();
    setBusy(false);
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
      },
      () => sendDay(user, before.id, day, stood),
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
      },
      () => sendDecision(user, payload),
    );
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
    if (said === null || said.place !== place) {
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
        {shown.status === "waiting" && (
          <DecideBy
            request={shown}
            mayAct={user !== null}
            open={changesDay}
            onOpen={(opens) => {
              setChangesDay(opens);
              setDay("");
              setSaid(null);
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
        correction={isCorrection(form.of)}
        values={values}
        onValues={setValues}
        sectionLine={sectionLine}
        blocked={blocked}
        onContinue={() => {
          if (payload !== null) {
            setSaid(null);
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
