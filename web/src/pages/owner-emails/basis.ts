// What the reply's form holds of a draft of the Owner reply agent
// (docs/specs/m4-2-2-owner-reply-agent.md, "The page"): the association of
// the draft's row, and the home and the parts of the proposal's stored
// payload, so "No home" where the proposal names none, whatever home the
// row names. It is worked out from an email's reading and is neither drawn
// nor worded here.
//
// A proposal that names a home the sender no longer owns cannot be held as
// it is: the form then opens with no home and without the draft's figure
// sources, and counts as changed. Whether a person changed anything is
// asked of the body the letter's reading was sent, held to the body the
// proposal's own payload is.
import type { Detail, LetterBody, ReplyPart, SourcePayload } from "./reading";

/** A source as the reply's form holds it: what the command is sent of it,
 * and what the form shows of it. */
export type HeldSource =
  | {
      kind: "section";
      document_id: string;
      section: string;
      // Null where the server could not read the document or the section.
      title: string | null;
      heading: string | null;
    }
  | { kind: "figure"; figure: string; value: string; text: string };

/** One part of a draft as the form opens with it. */
export type HeldPart = { point: string; answer: string; sources: HeldSource[] };

/** The draft a reply's form opens holding. */
export type Basis = {
  /** The association of the draft's row, with its name, so that the form
   * can offer it before the company's associations are read. */
  associationId: string;
  associationName: string;
  /** The home the form opens with: the proposal's, where the sender owns
   * it today in that association, and otherwise an empty text, "No home". */
  unitId: string;
  /** The proposal's parts as the form holds them: without their figures
   * where the home is gone. */
  parts: HeldPart[];
  /** The proposal names a home the sender no longer owns. */
  homeGone: boolean;
  /** The proposal, while it waits for a person: its id, and the digest of
   * the letter that was drafted. Null for a proposal that was decided. */
  pending: { proposalId: string; letterSha256: string } | null;
  /** The body the proposal's own payload is: what a form nobody changed
   * sends to the letter's reading. */
  drafted: LetterBody;
  /** The draft left a point open, or code did not use a part of it: the
   * letter answers less than the email asked. */
  leftOut: boolean;
};

/** A source of a reading as the form holds it. */
function held(source: ReplyPart["sources"][number]): HeldSource {
  return source.kind === "section"
    ? {
        kind: "section",
        document_id: source.document_id,
        section: source.section,
        title: source.title,
        heading: source.heading,
      }
    : {
        kind: "figure",
        figure: source.figure,
        value: source.value,
        text: source.text,
      };
}

/** A source as it is sent: a section by its document and its number, a
 * figure by its name with the value that was read. */
export function sourceSent(source: HeldSource): SourcePayload {
  return source.kind === "section"
    ? {
        kind: "section",
        document_id: source.document_id,
        section: source.section,
      }
    : { kind: "figure", figure: source.figure, value: source.value };
}

/**
 * The draft an email's form opens holding, or null: for an email with no
 * draft, and for a draft that names no proposal, which holds no part.
 */
export function basisOf(mail: Detail): Basis | null {
  const draft = mail.draft;
  const proposal = draft?.proposal ?? null;
  if (draft === null || proposal === null) {
    return null;
  }
  // The home of the proposal's payload, and never the row's: a draft that
  // cites sections alone names none.
  const named = proposal.unit_id;
  const owned =
    named !== null &&
    mail.sender.homes.some(
      (home) =>
        home.unit_id === named && home.association_id === draft.association_id,
    );
  const homeGone = named !== null && !owned;
  const parts = proposal.parts.map((part) => ({
    point: part.point ?? "",
    answer: part.answer,
    sources: part.sources
      .map(held)
      // A figure belongs to the home it was read for.
      .filter((source) => !homeGone || source.kind !== "figure"),
  }));
  return {
    associationId: draft.association_id,
    associationName: draft.association_name,
    unitId: named !== null && owned ? named : "",
    parts,
    homeGone,
    pending:
      proposal.status === "pending"
        ? { proposalId: proposal.id, letterSha256: proposal.letter_sha256 }
        : null,
    drafted: {
      association_id: draft.association_id,
      unit_id: named,
      parts: proposal.parts.map((part) => ({
        point: part.point,
        answer: part.answer,
        sources: part.sources.map((source) => sourceSent(held(source))),
      })),
    },
    leftOut: draft.left_open.length > 0 || draft.unusable.length > 0,
  };
}

function sameSource(one: SourcePayload, other: SourcePayload): boolean {
  if (one.kind === "section" && other.kind === "section") {
    return (
      one.document_id === other.document_id && one.section === other.section
    );
  }
  if (one.kind === "figure" && other.kind === "figure") {
    return one.figure === other.figure && one.value === other.value;
  }
  return false;
}

/**
 * Whether two bodies of the letter's reading are one reply: the same
 * association, the same home or none, and the same parts in their order,
 * each with its point, its answer and its sources in their order. A point
 * that is left out and one that is null are the same.
 */
export function sameBody(one: LetterBody, other: LetterBody): boolean {
  return (
    one.association_id === other.association_id &&
    (one.unit_id ?? null) === (other.unit_id ?? null) &&
    one.parts.length === other.parts.length &&
    one.parts.every((part, index) => {
      const against = other.parts[index];
      return (
        against !== undefined &&
        (part.point ?? null) === (against.point ?? null) &&
        part.answer === against.answer &&
        part.sources.length === against.sources.length &&
        part.sources.every((source, place) => {
          const cited = against.sources[place];
          return cited !== undefined && sameSource(source, cited);
        })
      );
    })
  );
}

/** Whether a body cites a figure of a home's account. */
export function citesAFigure(body: LetterBody): boolean {
  return body.parts.some((part) =>
    part.sources.some((source) => source.kind === "figure"),
  );
}
