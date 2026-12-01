// The form that makes a notice of a violation
// (docs/specs/m4-7-1-inspections.md, "A violation"): the day the letter
// carries and the day to put it right by. Once both fields hold a day the
// form asks for the draft, the notice the command would make for those
// two days, and shows its letter under the fields, as text. A person makes
// the letter they read: the command is sent with the digest the shown
// draft gave, and with no other.
//
// The form is drawn by the violation's pane, which holds the button that
// opens it, and only while it is open: it keeps nothing once it is closed.
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { keyFor } from "../../idempotency";
import { isDay } from "../../today";
import { LetterText } from "./LetterText";
import type { FrameProps, NoticeDraft } from "./reading";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type NoticePayload = components["schemas"]["MakeViolationNoticePayload"];

/** What the form says where the draft's reading answers that the two days
 * are not valid: a day to put it right by that is before the notice's. */
export const CURE_BEFORE_NOTICE =
  "The day to put it right by cannot be before the notice's day.";

/** The two days a draft is asked for, as the reading names them. */
type Days = { notice_date: string; cure_by: string };

/** What the draft's reading came to for two days: the draft, with the
 * days it was asked for, or the words of why there is none. */
type Drafted =
  | { kind: "draft"; asked: Days; draft: NoticeDraft }
  | { kind: "refused"; words: string };

/** The code in the body of the draft's refusal, if the body carries one. */
function codeOf(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

/**
 * The draft of a notice for two days. Where the command would refuse, the
 * reading answers 409 with the command's own code, whose words the page's
 * one table gives; where the day to put it right by is before the notice's
 * day it answers 422. Any other answer is a failure to load.
 */
async function readDraft(violationId: string, days: Days): Promise<Drafted> {
  const { data, error, response } = await api.GET(
    "/api/violations/{violation_id}/notice-draft",
    { params: { path: { violation_id: violationId }, query: days } },
  );
  if (data) {
    return { kind: "draft", asked: days, draft: data };
  }
  if (response.status === 409) {
    return {
      kind: "refused",
      words: refusalWords({ status: 409, code: codeOf(error) }),
    };
  }
  if (response.status === 422) {
    return { kind: "refused", words: CURE_BEFORE_NOTICE };
  }
  throw new Error(`GET notice draft answered ${response.status}`);
}

/**
 * The form itself. **Make notice** cannot be pressed while no draft is
 * shown, or while the fields no longer hold the days the shown draft was
 * asked for. The command goes out under the key of the user, the command
 * and the violation with the number the draft gave the notice, so that a
 * second press of an unchanged form replays.
 *
 * When the notice is made the form closes, what waits is said to have
 * changed, and the page's reading, the pane and the list are asked again.
 * When the command is refused the form stays and says why; where it is
 * refused since something was recorded after the draft was made, the draft
 * is asked for again and shown, and nothing is made until the person
 * presses once more. With no answer the readings are asked again before
 * anything more can be sent, and the form keeps the draft it sent, so that
 * the same press goes out under the same key.
 */
export function NoticeForm({
  violationId,
  userId,
  form,
  readAgain,
  waitingChanged,
  onRead,
  onClose,
}: {
  violationId: string;
  userId: string;
  form: RefObject<HTMLFormElement | null>;
  readAgain: FrameProps["readAgain"];
  waitingChanged: FrameProps["waitingChanged"];
  /** Asks the pane's reading and the list again. */
  onRead: () => Promise<void>;
  onClose: () => void;
}) {
  const [noticeDate, setNoticeDate] = useState("");
  const [cureBy, setCureBy] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  // The days the fields hold, once both hold one.
  const held: Days | null =
    isDay(noticeDate) && isDay(cureBy)
      ? { notice_date: noticeDate, cure_by: cureBy }
      : null;

  const drafted = useQuery({
    queryKey: ["violation-notice-draft", violationId, noticeDate, cureBy],
    enabled: held !== null,
    // A draft is of the moment it was asked for: none is kept for days the
    // fields have left, so that the same days chosen again ask afresh.
    gcTime: 0,
    queryFn: async (): Promise<Drafted> => {
      if (held === null) {
        throw new Error("a draft is asked for two days");
      }
      return readDraft(violationId, held);
    },
  });

  // The draft that is shown: none while the reading is on its way, when it
  // failed, also after an earlier one was answered, and when it refused.
  const shown =
    !drafted.isError && drafted.data?.kind === "draft" ? drafted.data : null;
  // The draft a press may send: the shown one, while the fields still hold
  // the days it was asked for.
  const sendable =
    shown !== null &&
    held !== null &&
    shown.asked.notice_date === held.notice_date &&
    shown.asked.cure_by === held.cure_by
      ? shown
      : null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    // No draft for the days the fields hold: nothing is sent.
    if (busy || sendable === null) {
      return;
    }
    const payload: NoticePayload = {
      violation_id: violationId,
      notice_date: sendable.asked.notice_date,
      cure_by: sendable.asked.cure_by,
      // The digest of the draft that is shown, and of no other.
      letter_sha256: sendable.draft.letter_sha256,
    };
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      {
        userId,
        command: "make_violation_notice",
        // The violation with the number the draft gave the notice.
        rowId: `${violationId}:${sendable.draft.number}`,
      },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/make_violation_notice", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      waitingChanged();
      if (await readAgain()) {
        await onRead();
      }
      return;
    }
    if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer));
      if (answer.code === "draft_changed") {
        // The letter the command would now make: shown in the place of
        // the one that was read, and sent only by another press.
        await drafted.refetch();
      }
    } else if (await readAgain()) {
      await onRead();
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <div className="inspection-fields">
        <label>
          Notice date
          <input
            type="date"
            required
            value={noticeDate}
            onChange={(event) => {
              setNoticeDate(event.target.value);
              setMessage(null);
            }}
          />
        </label>
        <label>
          Put right by
          <input
            type="date"
            required
            value={cureBy}
            onChange={(event) => {
              setCureBy(event.target.value);
              setMessage(null);
            }}
          />
        </label>
      </div>
      {held !== null && draft()}
      <div className="form-buttons">
        <button type="submit" disabled={busy || sendable === null}>
          Make notice
        </button>
        <button type="button" disabled={busy} onClick={onClose}>
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </form>
  );

  /** What stands under the fields once both hold a day: the letter, or
   * why there is none. */
  function draft() {
    if (drafted.isPending) {
      return <p className="status">Loading the draft…</p>;
    }
    if (drafted.isError) {
      return (
        <p className="error" role="alert">
          Could not load the draft.{" "}
          <button type="button" onClick={() => drafted.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (drafted.data.kind === "refused") {
      return (
        <p className="error" role="alert">
          {drafted.data.words}
        </p>
      );
    }
    return <LetterText text={drafted.data.draft.letter} />;
  }
}
