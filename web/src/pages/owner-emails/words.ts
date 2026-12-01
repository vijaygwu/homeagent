// The words of the Owner emails page (docs/specs/m4-2-1-owner-emails.md,
// "The page"): whose record a sender's address is on, the table of the ten
// codes a reply is refused with, and the page's other sentences. No file of
// the page writes one of them itself.
//
// The file holds words and no state, draws nothing and sends nothing. A
// state's words and its colour are `web/src/states.ts`'s.
import type { Sender } from "./reading";

/** What stands for the subject of an email that has none: the words the
 * pages have for it. */
export const NO_SUBJECT = "(no subject)";

/** An email's subject as a page shows it. */
export function subjectText(subject: string | null): string {
  return subject === null || subject === "" ? NO_SUBJECT : subject;
}

/** The line under the page's title, for every reader. */
export const SENDS_NOTHING =
  "The product sends nothing. A reply here is a letter for you to send.";

/** What stands above the fields of the form that adds an email, on every
 * copy. */
export const MADE_UP_ONLY =
  "Use made-up text only. What you add is kept for good and is read by everyone who signs in here.";

/** What the form that adds an email says where its call ends `duplicate`:
 * the form's own key sent a second time with a field changed, after an
 * answer was lost. */
export const MAY_BE_ADDED =
  "This email may have been added already. Look for it in the list before you add it again.";

/** What stands above the letter of a replied email. */
export const COPY_THE_LETTER =
  "The product sends nothing. Copy this letter and send it yourself.";

/**
 * Whose record a sender's address is on today, by the standing the server
 * sent: one sentence of seven. It says whose record holds the address and
 * never who wrote the email: the product does not know that.
 *
 * Where one person has the address the server sends that person's name;
 * where more than one has it, how many they are.
 */
export function recordWords(sender: Sender): string {
  if (sender.standing === "unknown") {
    return "On no owner's record";
  }
  const one = sender.name !== null;
  const whose = one
    ? `On the record of ${sender.name}`
    : `On the records of ${sender.people} people`;
  const [home] = sender.homes;
  if (sender.standing === "owns_no_home" || home === undefined) {
    return `${whose}, who ${one ? "owns" : "own"} no home today`;
  }
  if (sender.standing === "owner_of_one") {
    return one
      ? `${whose}, owner of home ${home.unit_label}, ${home.association_name}`
      : `${whose}, who own home ${home.unit_label}, ${home.association_name}`;
  }
  return one
    ? `${whose}, owner of ${sender.homes.length} homes`
    : `${whose}, who own ${sender.homes.length} homes`;
}

/**
 * The sentence an open email that is not finished says after whose record
 * its address is on, or null: nothing for an owner of one home, whose home
 * the reply's form chooses already.
 */
export function moreOnFigures(sender: Sender): string | null {
  switch (sender.standing) {
    case "owner_of_one":
      return null;
    case "owner_of_several":
      return "Choose the home this is about before you add a figure.";
    case "owns_no_home":
    case "unknown":
      return "A reply to this address can hold no figure of an account.";
  }
}

/**
 * What a section that a reply cites is called: in the list of a part's
 * sources on the reply's form, and as the name of its link under a
 * finalized letter. The parts are those the letter's own line of a source
 * holds, in its order. A title or a heading the server could not read is
 * left out.
 */
export function sectionWords(
  title: string | null,
  number: string,
  heading: string | null,
): string {
  return [title, `section ${number}`, heading]
    .filter((part) => part !== null && part !== "")
    .join(", ");
}

/** What a figure of a home's account reads as, in the list of a home's
 * figures and in the list of a part's sources: its text and its value,
 * each as the server sent it. */
export function figureWords(text: string, value: string): string {
  return `${text}: ${value}`;
}

/** What the reply's form asks before it changes the association, which
 * empties every source: a source belongs to the association it was chosen
 * for. */
export const ASK_ASSOCIATION =
  "Change the association? Every source added to this reply will be removed.";

/** What the reply's form asks before it changes the home, which removes
 * every figure: a figure belongs to the home it was chosen for. */
export const ASK_HOME =
  "Change the home? Every figure of the account added to this reply will be removed.";

/** What a home's figures say where the sheet answers `no_books`, in the
 * place of the figures. */
export const NO_BOOKS = "This association has no books in the product.";

const ALREADY_FINISHED = "This email is already finished.";

// The spec's table, code to words. `unknown_source` and `replaced_source`
// name a part and a source: `refusalWords` writes theirs.
const REFUSALS: Record<string, string> = {
  already_finished: ALREADY_FINISHED,
  duplicate: ALREADY_FINISHED,
  wrong_association: "That home is not a home of the chosen association.",
  not_the_senders_home:
    "The sender's address is not on the record of an owner of that home today.",
  figure_without_home: "Choose a home before you cite a figure of an account.",
  no_books: NO_BOOKS,
  figure_changed:
    "A figure of the account has changed since it was added. Remove it and add it again.",
  letter_too_long:
    "The letter is too long. Shorten an answer or remove a source.",
  another_letter: "The letter has changed since you read it. Review it again.",
};

/** What follows "Answer {n}, source {m}" for the two codes whose detail
 * names a part and a source. */
const PLACED: Record<string, string> = {
  unknown_source:
    "is not a section of this association's documents or a figure of the account.",
  replaced_source: "is a section that has been replaced.",
};

/** The codes the table has words for: the ten the command refuses with,
 * and `duplicate`, which two calls that overlap end with. */
export const REFUSAL_CODES: readonly string[] = [
  ...Object.keys(REFUSALS),
  ...Object.keys(PLACED),
];

// What a detail that names a part and a source reads as: `part 2, source 1`,
// each counted from 1.
const PLACE = /^part ([1-9][0-9]*), source ([1-9][0-9]*)$/;

// The words the questionnaires' page has for what the table does not list:
// a role that may not, a body the payload would not take and a call that
// failed, and a call that got no answer. A test holds the four to that
// page's own file.

/** Any answer of 403. */
export const NOT_ALLOWED = "Your role cannot do this.";
/** A body the payload would not take, a 500, and every other refusal the
 * table does not list. */
export const NOT_SAVED = "Could not save. Try again.";
/** A call that got no answer, once the list and the open email were asked
 * again and answered. */
export const NOT_KNOWN =
  "The result is not known. The list has been refreshed.";
/** The same, where they could not be asked again: nothing more is sent
 * until they were. */
export const NOT_KNOWN_NOT_REFRESHED =
  "The result is not known. The list could not be refreshed.";
/** The button beside that sentence. */
export const REFRESH = "Refresh the list";

/** What a refusal holds: the answer's status, and the code and the detail
 * of its body where it has them. */
export type Refused = {
  status: number;
  code: string | undefined;
  detail: string | undefined;
};

/**
 * The words of a refusal: the questionnaires' page's for a role that may
 * not act, the table's for a 409 whose code it lists, with the part and
 * the source the detail names, and the questionnaires' page's for
 * anything else.
 */
export function refusalWords(refused: Refused): string {
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  const { code } = refused;
  if (refused.status !== 409 || code === undefined) {
    return NOT_SAVED;
  }
  if (Object.hasOwn(PLACED, code)) {
    const place = PLACE.exec(refused.detail ?? "");
    return place === null
      ? NOT_SAVED
      : `Answer ${place[1]}, source ${place[2]} ${PLACED[code]}`;
  }
  return Object.hasOwn(REFUSALS, code)
    ? (REFUSALS[code] ?? NOT_SAVED)
    : NOT_SAVED;
}

/** The words of the form that adds an email for a refusal: its own
 * sentence where the call ends `duplicate`, and for everything else the
 * words every form of the page has. */
export function addRefusalWords(refused: Refused): string {
  return refused.status === 409 && refused.code === "duplicate"
    ? MAY_BE_ADDED
    : refusalWords(refused);
}

/**
 * A text as it is sent: without a NUL character, which a command that is
 * sent one fails on, and without the white space around it, as the
 * questionnaire's form sends its own.
 */
export function clean(text: string): string {
  return text.split("\u0000").join("").trim();
}
