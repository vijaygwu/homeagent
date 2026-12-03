// What the views of the Inspections page share that is neither drawn nor
// worded (docs/specs/m4-7-1-inspections.md): the types of its nine
// readings, taken from the generated schema under short names; the
// addresses of its six routes, each written here and nowhere else, and
// the place an address names; and what the page's frame hands a view.
//
// The fourth of the nine readings is a photograph's bytes and has no type:
// it is an address, `imageAddress`, and `Picture.tsx` is the one file that
// draws it.
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";

type Schemas = components["schemas"];

/** One of the three kinds of rule, as stored. */
export type RuleKind = Schemas["InspectionRuleOut"]["kind"];

// 1. GET /api/associations/{association_id}/inspections: what the page
// opens on, which the frame asks and hands to every view.
export type Inspections = Schemas["InspectionsOut"];
export type Rule = Schemas["InspectionRuleOut"];
export type RoundRow = Schemas["InspectionRoundOut"];
export type ViolationCounts = Schemas["ViolationCountsOut"];

// 2. GET /api/inspection-rounds/{round_id}/photographs: a round's list.
export type RoundPhotographs = Schemas["RoundPhotographsOut"];
export type RoundPhotograph = Schemas["RoundPhotographOut"];
export type RoundFinding = Schemas["RoundFindingOut"];
export type PhotographState = RoundPhotograph["state"];
/** What a round's filter **Show** holds in the address, and what the list
 * is asked with: `unfinished`, the three states of a photograph that is
 * not finished together, one of the five states, or `all`. */
export type RoundFilter = NonNullable<
  Schemas["RoundPhotographsParams"]["state"]
>;
/** What a round's list sends of the agent's reading of a photograph. */
export type RoundReading = Schemas["RoundReadingOut"];
/** A kind in force and how many of a round's photographs were read
 * before its rule was recorded or changed. */
export type NotReadAgainst = Schemas["NotReadAgainstOut"];

// 3. GET /api/inspection-photographs/{photograph_id}: one photograph.
export type Photograph = Schemas["InspectionPhotographOut"];
export type PhotographFinding = Schemas["PhotographFindingOut"];
export type OpenViolation = Schemas["PhotographOpenViolationOut"];
/** The agent's reading of a photograph, as its own reading sends it. */
export type PhotographReading = Schemas["PhotographReadingOut"];
/** How a reading ended, as stored. No page writes one by its name. */
export type Disposition = PhotographReading["disposition"];
/** A proposal of a finding on a photograph that waits. */
export type ProposedFinding = Schemas["ProposedFindingOut"];
/** A proposal of a finding on a photograph that a person rejected. */
export type RejectedFinding = Schemas["RejectedFindingOut"];
/** A person's word that they looked at a photograph. */
export type PhotographLook = Schemas["PhotographLookOut"];

// 5. GET /api/associations/{association_id}/inspection-homes.
export type Homes = Schemas["InspectionHomesOut"];
export type Home = Schemas["InspectionHomeOut"];

// 6. GET /api/associations/{association_id}/inspection-documents.
export type RuleDocuments = Schemas["InspectionDocumentsOut"];
export type RuleDocument = Schemas["InspectionDocumentOut"];

// 7. GET /api/associations/{association_id}/violations: the list.
export type Violations = Schemas["ViolationsOut"];
export type ViolationRow = Schemas["ViolationItemOut"];
export type ViolationStatus = ViolationRow["status"];
/** What the violations' filter **Status** holds in the address, and what
 * the list is asked with. */
export type ViolationFilter = Schemas["ViolationsParams"]["status"];

// 8. GET /api/violations/{violation_id}: one violation.
export type Violation = Schemas["ViolationOut"];
export type Sighting = Schemas["ViolationSightingOut"];
export type Notice = Schemas["ViolationNoticeOut"];
export type Closing = Schemas["ViolationClosingOut"];
export type LaterPhotograph = Schemas["LaterPhotographOut"];
/** A proposal to close a violation that waits. */
export type ProposedClosing = Schemas["ProposedClosingOut"];
/** A proposal of a violation's next notice that waits. */
export type ProposedNotice = Schemas["ProposedNoticeOut"];

// 9. GET /api/violations/{violation_id}/notice-draft.
export type NoticeDraft = Schemas["NoticeDraftOut"];

/** What a reading sends of a photograph for a page to show it. */
export type PictureOf = Schemas["InspectionPictureOut"];

/** The key the frame keeps the page's reading under, for one association. */
export function inspectionsKey(associationId: string): string[] {
  return ["inspections", associationId];
}

/**
 * What the frame hands every view: the association of the address, the
 * page's reading as it arrived, who is signed in and whether that person
 * may act, and two ways to say that something changed.
 */
export type FrameProps = {
  associationId: string;
  /** `uploads`, the rule lines that stand, the rounds, and how many
   * violations there are of each state. */
  reading: Inspections;
  /** Who is signed in, as the app's one session holds it; null where the
   * page was drawn without one. */
  user: StaffUser | null;
  /** Whether that person is offered the buttons of this page: an admin
   * and a manager are, an accountant and a read-only member are not. */
  mayAct: boolean;
  /** Asks the page's reading again, after a command of a view. It gives
   * whether the reading was answered: where it was not, the frame shows
   * its own failure in the view's place. */
  readAgain: () => Promise<boolean>;
  /** Says that what waits has changed, so that the count beside the side
   * links is asked again: once for a command that opens a violation,
   * makes its first notice or closes one that had none. */
  waitingChanged: () => void;
};

// --- The addresses ----------------------------------------------------------

const PAGE = "inspections";

function under(associationId: string): string {
  return `/associations/${associationId}/${PAGE}`;
}

/** An address with what follows its question mark: the names that hold a
 * value, in the order given. */
function withQuery(
  path: string,
  values: [string, string | null | undefined][],
): string {
  const query = values
    .filter(([, value]) => value !== null && value !== undefined)
    .map(([name, value]) => `${name}=${encodeURIComponent(value ?? "")}`)
    .join("&");
  return query === "" ? path : `${path}?${query}`;
}

/** The rounds: the address of the page with nothing more. */
export function roundsAddress(associationId: string): string {
  return under(associationId);
}

/** One round, under a choice of its filter where one is given, and with
 * one photograph open beside its list where one is named. */
export function roundAddress(
  associationId: string,
  roundId: string,
  {
    state,
    photograph,
  }: { state?: RoundFilter | null; photograph?: string | null } = {},
): string {
  return withQuery(`${under(associationId)}/rounds/${roundId}`, [
    ["state", state],
    ["photograph", photograph],
  ]);
}

/** The violations, under a choice of their filter where one is given. */
export function violationsAddress(
  associationId: string,
  { status }: { status?: string | null } = {},
): string {
  return withQuery(`${under(associationId)}/violations`, [["status", status]]);
}

/** One violation open beside the list, which keeps the choice of its
 * filter where one is given. */
export function violationAddress(
  associationId: string,
  violationId: string,
  { status }: { status?: string | null } = {},
): string {
  return withQuery(`${under(associationId)}/violations/${violationId}`, [
    ["status", status],
  ]);
}

/** One letter: a notice of a violation, by its number. */
export function letterAddress(
  associationId: string,
  violationId: string,
  number: number,
): string {
  return `${under(associationId)}/violations/${violationId}/notices/${number}`;
}

/** The rule lines. */
export function rulesAddress(associationId: string): string {
  return `${under(associationId)}/rules`;
}

/** Where a photograph's bytes are read: the one address of an image on
 * the screens, which `Picture.tsx` alone gives an element. */
export function imageAddress(photographId: string): string {
  return `/api/inspection-photographs/${photographId}/image`;
}

/** A document of the association, on the Documents page. */
export function documentAddress(
  associationId: string,
  documentId: string,
): string {
  return `/associations/${associationId}/documents/${documentId}`;
}

/** The view an address names, with the ids it holds. */
export type Place =
  | { view: "rounds"; associationId: string }
  | { view: "round"; associationId: string; roundId: string }
  | {
      view: "violations";
      associationId: string;
      /** The violation open beside the list, where the address names one. */
      violationId: string | undefined;
    }
  | {
      view: "letter";
      associationId: string;
      violationId: string;
      /** The notice's number, as the address writes it. */
      number: string;
    }
  | { view: "rules"; associationId: string };

/**
 * The place a path names: one of the six addresses of the page, read from
 * the path alone, as the shell reads its tabs. Null for every other path.
 * What follows a question mark is no part of a path: a view reads its own
 * filter and its open photograph from it.
 */
export function placeOf(pathname: string): Place | null {
  const [, first, associationId, page, ...rest] = pathname.split("/");
  if (first !== "associations" || !associationId || page !== PAGE) {
    return null;
  }
  // A path that ends in a stroke names what it names without it.
  const parts = rest.at(-1) === "" ? rest.slice(0, -1) : rest;
  if (parts.some((part) => part === "")) {
    return null;
  }
  const [section, id, more, number] = parts;
  if (section === undefined) {
    return { view: "rounds", associationId };
  }
  if (section === "rounds" && id !== undefined && parts.length === 2) {
    return { view: "round", associationId, roundId: id };
  }
  if (section === "violations" && parts.length <= 2) {
    return { view: "violations", associationId, violationId: id };
  }
  if (
    section === "violations" &&
    id !== undefined &&
    more === "notices" &&
    number !== undefined &&
    parts.length === 4
  ) {
    return { view: "letter", associationId, violationId: id, number };
  }
  if (section === "rules" && parts.length === 1) {
    return { view: "rules", associationId };
  }
  return null;
}
