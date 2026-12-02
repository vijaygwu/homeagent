// What a form of an open email says when nothing was carried out, and how
// it holds back after a call with no answer
// (docs/specs/m4-2-1-owner-emails.md, "The page"): the reply's form and
// the form that sets an email aside share it.
//
// After a call with no answer nothing more is sent until the list and the
// open email have been asked again and answered: the command may or may
// not have been carried out.
import { useEffect, useRef, useState } from "react";
import { NOT_KNOWN, NOT_KNOWN_NOT_REFRESHED, REFRESH } from "./words";

/** What a form holds of its last call: what it says, whether a request is
 * on its way, and whether a result is not known. */
export type Said = {
  message: string | null;
  busy: boolean;
  /** A request ended with no answer and the readings have not been asked
   * again since. */
  stale: boolean;
  /** Nothing may be sent just now. */
  blocked: boolean;
  say: (message: string | null) => void;
  setBusy: (busy: boolean) => void;
  /** After a call with no answer: asks the readings again, says which of
   * the two sentences holds, and stays blocked until they were answered. */
  afterNoAnswer: () => Promise<void>;
  /** The same, from the button beside the sentence. */
  refreshAgain: () => Promise<void>;
};

/** `refresh` asks the readings again and resolves to whether they were
 * answered. */
export function useSaid(refresh: () => Promise<boolean>): Said {
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);

  async function afterNoAnswer() {
    const refreshed = await refresh();
    setMessage(refreshed ? NOT_KNOWN : NOT_KNOWN_NOT_REFRESHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await afterNoAnswer();
    setBusy(false);
  }

  return {
    message,
    busy,
    stale,
    blocked: busy || stale,
    say: setMessage,
    setBusy,
    afterNoAnswer,
    refreshAgain,
  };
}

/**
 * The sentence itself, as an alert, with the button that asks the
 * readings again while a result is not known. Nothing is drawn while
 * there is nothing to say.
 *
 * With `takesPlace` the keyboard's place is put on the sentence when it
 * appears: it stands above a long form, whose button is far under it.
 */
export function Notice({
  said,
  takesPlace = false,
}: {
  said: Said;
  takesPlace?: boolean;
}) {
  const sentence = useRef<HTMLParagraphElement>(null);
  const { message } = said;
  useEffect(() => {
    if (takesPlace && message !== null) {
      sentence.current?.focus();
    }
  }, [takesPlace, message]);
  if (message === null) {
    return null;
  }
  return (
    <p className="error" role="alert" ref={sentence} tabIndex={-1}>
      {message}
      {said.stale && (
        <button type="button" disabled={said.busy} onClick={said.refreshAgain}>
          {REFRESH}
        </button>
      )}
    </p>
  );
}
