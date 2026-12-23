// The documents that are being added and are not saved yet
// (docs/specs/m5-1-association-onboarding.md, "The two forms"): one for each
// person and association, held in this tab's memory alone, so that the
// browser's Back and coming back lose nothing. Nothing goes into the
// browser's storage. A draft goes when its document is saved, and every one
// goes when somebody signs out or in, so nobody is shown another's.
//
// An answer that comes after the person left the page finds its draft here
// by the form's own name. Where that form is gone, it changes nothing.
import { useSyncExternalStore } from "react";
import type { Amends, SplitAsked, SplitQuestion } from "../../api/onboarding";
import { randomKey } from "../../idempotency";
import type { DocumentKind } from "../documentKinds";
import { clean } from "../owner-emails/words";
import type { Piece } from "./draft";
import type { Made, PdfReading } from "./pdf";

export type Answers = Pick<SplitAsked, "contents" | "twice" | "wrapped">;

/** The text as it was split, and what a person made of it since. */
export type Draft = {
  /** What it was split from: another text or another document amended is
   * another draft. */
  text: string;
  amends: string | null;
  answers: Answers;
  question: SplitQuestion | null;
  pieces: Piece[];
  /** Whether a person changed anything of it since: another split of the
   * text loses that. */
  edited: boolean;
};

export type Held = {
  /** Names this form in the key of its command: the same press sent again is
   * the same call. */
  form: string;
  kind: DocumentKind | "";
  title: string;
  day: string;
  amendsId: string;
  text: string;
  /** What was read of a PDF, until its text is used. The file itself is held
   * nowhere, and its name is not. */
  pdf: PdfReading | null;
  /** Whether a PDF is being read. */
  reading: boolean;
  /** Stops that reading. */
  stop: (() => void) | null;
  /** Why the last PDF was refused. */
  pdfSaid: string | null;
  /** What to look at in the PDF whose text is in the box, until that text is
   * split. */
  missing: readonly string[];
  /** While the page asks whether the text in the box may go. */
  replacing: boolean;
  /** The text as it came from a PDF, with the page of each line. It says
   * nothing of a text that was changed since. */
  source: Made | null;
  draft: Draft | null;
  step: "text" | "sections";
  said: string | null;
  /** While a call is out. */
  busy: boolean;
  /** After a press with no answer: nothing can be changed until the same
   * press was sent again, since another document would be another call. */
  unknown: boolean;
  /** Whether the list was read since that press, and the person told. */
  told: boolean;
  /** The answers a new split waits with, while the page asks whether what was
   * changed by hand may be lost. */
  splitting: Answers | null;
  /** What the server read of an amendment's sections, by number and text. */
  looks: ReadonlyMap<string, Amends>;
};

/** Whose draft it is, and of which association. */
export type Owner = { userId: string; associationId: string };

const drafts = new Map<string, Held>();
const listeners = new Set<() => void>();

function nameOf({ userId, associationId }: Owner): string {
  return `${userId} ${associationId}`;
}

function begun(): Held {
  return {
    form: randomKey(),
    kind: "",
    title: "",
    day: "",
    amendsId: "",
    text: "",
    pdf: null,
    reading: false,
    stop: null,
    missing: [],
    pdfSaid: null,
    replacing: false,
    source: null,
    draft: null,
    step: "text",
    said: null,
    busy: false,
    unknown: false,
    told: false,
    splitting: null,
    looks: new Map(),
  };
}

/** The draft as it is now, or a new one. */
export function heldOf(owner: Owner): Held {
  const name = nameOf(owner);
  const held = drafts.get(name) ?? begun();
  drafts.set(name, held);
  return held;
}

/** Whether a draft has something to lose: a text, or what was read of a PDF. */
export function hasText(held: Pick<Held, "text" | "pdf">): boolean {
  return clean(held.text) !== "" || held.pdf !== null;
}

/** Whether anybody's text is held in this tab. */
export function holdsText(): boolean {
  return [...drafts.values()].some(hasText);
}

/** A reload and a closed tab lose the text, wherever in the product the
 * person is: the browser gives its own warning. */
function warn(event: BeforeUnloadEvent) {
  event.preventDefault();
}

function changed() {
  if (holdsText()) {
    window.addEventListener("beforeunload", warn);
  } else {
    window.removeEventListener("beforeunload", warn);
  }
  for (const listener of listeners) {
    listener();
  }
}

type Change = Partial<Held> | ((held: Held) => Partial<Held>);

/** Changes the draft of one form. Where that form was saved or let go
 * meanwhile, nothing is changed. */
export function change(owner: Owner, form: string, to: Change) {
  const held = drafts.get(nameOf(owner));
  if (held === undefined || held.form !== form) {
    return;
  }
  drafts.set(nameOf(owner), {
    ...held,
    ...(typeof to === "function" ? to(held) : to),
  });
  changed();
}

/** Lets one form's draft go: its document was saved. */
export function letGo(owner: Owner, form: string) {
  if (drafts.get(nameOf(owner))?.form === form) {
    drafts.delete(nameOf(owner));
    changed();
  }
}

/** Lets every draft go: another person may sign in to this tab. */
export function letAllGo() {
  drafts.clear();
  changed();
}

function listen(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useHeld(owner: Owner): Held {
  return useSyncExternalStore(listen, () => heldOf(owner));
}
