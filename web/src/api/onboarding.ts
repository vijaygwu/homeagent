// Short names for the generated types of the onboarding endpoints and
// commands (docs/specs/m5-1-association-onboarding.md). Nothing here is
// written by hand: `make types` makes `schema.d.ts` from the server's own
// schemas, so `tsc` holds the screens to what the server takes and gives.
import type { components } from "./schema";

type Schemas = components["schemas"];

// --- The form that adds a document ----------------------------------------------

/** What an amendment's section does to the document it amends. */
export type Amends = Schemas["AmendsOut"];
export type SplitSection = Schemas["SplitSectionOut"];
/** Text that stands in no section and is not saved. */
export type Outside = Schemas["OutsideOut"];
/** What the server has a default for is always sent. */
export type SplitAsked = Required<Schemas["SplitIn"]>;
/** Every line number in it is of the text as it was sent. */
export type Split = Schemas["SplitOut"];
/** The one question that waits. Saving waits for it. */
export type SplitQuestion = NonNullable<Split["question"]>;

// --- What was read of a PDF (docs/specs/m5-2-a-pdf-that-holds-text.md) -------------

export type Pdf = Schemas["PdfOut"];
export type PdfPage = Schemas["PdfPageOut"];
/** A word that is broken at a line's end. */
export type PdfHyphen = Schemas["PdfHyphenOut"];
export type PdfDoubt = PdfPage["doubts"][number];

// --- The rule sheet -------------------------------------------------------------

export type Sheet = Schemas["RuleSheetOut"];
export type SheetState = Sheet["state"];
/** Who reads an association's documents: code that knows the made-up
 * documents' wording alone, or a model. */
export type Reader = NonNullable<Sheet["read_by"]>;
export type SheetGroup = Schemas["SheetGroupOut"];
export type GroupName = SheetGroup["key"];
export type SheetRow = Schemas["SheetRowOut"];
export type RuleName = SheetRow["rule"];
export type RowState = NonNullable<SheetRow["state"]>;
export type SheetAnswer = Schemas["RuleAnswerOut"];
export type SheetSource = Schemas["RuleSourceOut"];
export type Recorded = Schemas["RecordedRuleOut"];
export type RuleValue = Schemas["RuleValueOut"];
export type ValueKind = RuleValue["kind"];
export type GroupProposal = Schemas["GroupProposalOut"];
/** A rule as a proposal of `record_association_rules` carries it, which is
 * how the command takes it. */
export type RuleGiven = Schemas["ProposedRuleOut"];
export type ProductLine = Schemas["ProductLineOut"];
export type EarlierProposal = Schemas["EarlierProposalOut"];
