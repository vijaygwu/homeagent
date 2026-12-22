// The kinds of an association's documents, in the order every page has them,
// and what each is called: as the heading of the list on the documents page,
// and as one document of the kind.
import type { components } from "../api/schema";

export type DocumentKind = components["schemas"]["DocumentItemOut"]["kind"];

/** The six kinds in the order of the list, each with its heading. */
export const KINDS: { kind: DocumentKind; label: string }[] = [
  { kind: "declaration", label: "Declaration" },
  { kind: "bylaws", label: "Bylaws" },
  { kind: "rules", label: "Rules and regulations" },
  { kind: "insurance_summary", label: "Insurance summary" },
  { kind: "reserve_study", label: "Reserve study" },
  { kind: "amendment", label: "Amendments" },
];

export function kindLabel(kind: DocumentKind): string {
  return KINDS.find((entry) => entry.kind === kind)?.label ?? kind;
}

/** What one document is called by its kind, as "the Declaration" has it. */
export function oneOfKind(kind: DocumentKind): string {
  return kind === "amendment" ? "Amendment" : kindLabel(kind);
}
