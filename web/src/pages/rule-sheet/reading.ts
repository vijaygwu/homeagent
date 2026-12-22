// What the rule sheet makes of its reading
// (docs/specs/m5-1-association-onboarding.md, "The rule sheet"): which value
// a row shows, what a group's one press may carry, and the rules a press
// sends. Nothing here draws or sends.
import type {
  GroupProposal,
  RuleGiven,
  RuleName,
  RuleValue,
  Sheet,
  SheetAnswer,
  SheetGroup,
  SheetRow,
  SheetSource,
} from "../../api/onboarding";

export function sheetKey(associationId: string): string[] {
  return ["rule-sheet", associationId];
}

export function ruleSheetAddress(associationId: string): string {
  return `/associations/${associationId}/rule-sheet`;
}

export function sameValue(one: RuleValue, other: RuleValue): boolean {
  return (
    one.kind === other.kind &&
    one.number === other.number &&
    one.choice === other.choice &&
    one.text === other.text
  );
}

/** What a group's proposal carries for a rule, until it was confirmed
 * and while the row that stood is still the row that stands. */
export function carriedOf(
  row: SheetRow,
  proposal: GroupProposal | null,
): RuleGiven | null {
  const carried = proposal?.rules.find((one) => one.rule === row.rule);
  return carried !== undefined &&
    proposal?.status !== "approved" &&
    carried.stands_id === (row.standing?.id ?? null)
    ? carried
    : null;
}

/**
 * Whether one press may confirm a group: its proposal waits and can still be
 * confirmed, and every rule it carries is one this group shows and none of
 * them needs a person. So what needs a person is never in a group's press,
 * whatever a proposal holds.
 */
export function mayConfirm(group: SheetGroup): boolean {
  const { proposal } = group;
  return (
    proposal !== null &&
    proposal.status === "pending" &&
    proposal.may_confirm &&
    proposal.rules.length > 0 &&
    proposal.rules.every((carried) =>
      group.rules.some(
        (row) =>
          row.rule === carried.rule &&
          row.place === "group" &&
          carriedOf(row, proposal) !== null &&
          // Its sentence is the one in view, of the same section: nothing
          // is confirmed unseen.
          isFirst(shownOf(row, proposal)?.sources[0], carried.source),
      ),
    )
  );
}

/** Whether what a call cites is the sentence a row shows. */
function isFirst(
  shown: SheetSource | undefined,
  carried: RuleGiven["source"],
): boolean {
  return (
    shown !== undefined &&
    carried !== null &&
    shown.document_id === carried.document_id &&
    shown.section_number === carried.section_number &&
    shown.quotation === carried.quotation
  );
}

/** What a row of a group shows: the value that waits to be confirmed, the
 * one that stands, or one that was read and that nobody recorded. */
export type Shown = {
  value: RuleValue;
  sources: SheetSource[];
  is: "proposed" | "standing" | "read";
};

export function shownOf(
  row: SheetRow,
  proposal: GroupProposal | null,
): Shown | null {
  const { standing } = row;
  const carried = carriedOf(row, proposal);
  if (carried !== null) {
    return {
      value: carried.value,
      sources:
        row.answers.find((one) => sameValue(one.value, carried.value))
          ?.sources ?? [],
      is: proposal?.status === "pending" ? "proposed" : "read",
    };
  }
  if (standing !== null) {
    return {
      value: standing.value,
      sources: standing.source === null ? [] : [standing.source],
      is: "standing",
    };
  }
  const [answer] = row.answers;
  return answer === undefined
    ? null
    : { value: answer.value, sources: answer.sources, is: "read" };
}

/** Whether a dismissed group holds a rule that nobody has recorded since. */
export function leftUnrecorded(group: SheetGroup): boolean {
  return (group.proposal?.rules ?? []).some((carried) =>
    group.rules.some(
      (row) =>
        row.rule === carried.rule &&
        carried.stands_id === (row.standing?.id ?? null),
    ),
  );
}

function cited(source: SheetSource): RuleGiven["source"] {
  return {
    document_id: source.document_id,
    section_number: source.section_number,
    quotation: source.quotation,
  };
}

/** **This one stands** on an answer of the reading: its value and its first
 * sentence, with the reading named. */
export function answerStands(
  row: SheetRow,
  answer: SheetAnswer,
  requestId: string,
): RuleGiven {
  const [source] = answer.sources;
  return {
    rule: row.rule,
    value: answer.value,
    source: source === undefined ? null : cited(source),
    sheet_request_id: requestId,
    stands_id: row.standing?.id ?? null,
  };
}

/** **This one stands** on what a person recorded: the same again. */
export function recordedStands(row: SheetRow): RuleGiven | null {
  const { standing } = row;
  return standing === null
    ? null
    : {
        rule: row.rule,
        value: standing.value,
        source: standing.source === null ? null : cited(standing.source),
        sheet_request_id: null,
        stands_id: standing.id,
      };
}

/** The rules a group's press sends where the person changed some: what the
 * agent proposed as it came, and the person's own in their place. */
export function withChanges(
  proposal: GroupProposal,
  changed: ReadonlyMap<RuleName, RuleGiven>,
): RuleGiven[] {
  return proposal.rules.map((carried) => {
    const own = changed.get(carried.rule);
    return own === undefined
      ? carried
      : { ...own, sheet_request_id: null, stands_id: carried.stands_id };
  });
}

/** Every sentence a row holds, each once: what the form offers to cite. */
export function sentencesOf(row: SheetRow): SheetSource[] {
  const seen = new Set<string>();
  return [
    ...row.answers.flatMap((one) => one.sources),
    ...row.open,
    ...(row.standing?.source ? [row.standing.source] : []),
  ].filter((source) => {
    const key = sourceKey(source);
    const fresh = !seen.has(key) && !source.replaced;
    seen.add(key);
    return fresh;
  });
}

export function sourceKey(source: SheetSource): string {
  return [source.document_id, source.section_number, source.quotation].join(
    "\n",
  );
}

/** The proposals that wait, of the last reading and of earlier ones: what a
 * new reading makes needless. */
export function waitingProposals(sheet: Sheet): string[] {
  return [
    ...sheet.groups.flatMap(({ proposal }) =>
      proposal?.status === "pending" ? [proposal.id] : [],
    ),
    ...sheet.earlier_proposals.map((one) => one.id),
  ];
}

export function rowOf(sheet: Sheet, rule: RuleName): SheetRow | undefined {
  return sheet.groups
    .flatMap((group) => group.rules)
    .find((row) => row.rule === rule);
}

/** Whether every rule of a call stands on the sheet with its value, in a
 * row recorded since. */
export function allRecorded(sheet: Sheet, rules: readonly RuleGiven[]) {
  return rules.every((given) => {
    const standing = rowOf(sheet, given.rule)?.standing ?? null;
    return (
      standing !== null &&
      standing.id !== given.stands_id &&
      sameValue(standing.value, given.value)
    );
  });
}

export function proposalOf(sheet: Sheet, id: string): GroupProposal | null {
  return (
    sheet.groups.find((group) => group.proposal?.id === id)?.proposal ?? null
  );
}

/** Whether a rule's value is shown and nobody confirmed it. A value the
 * person changed says what becomes of it in words of its own. */
export function waitsUnconfirmed(
  shown: Shown | null,
  held: RuleGiven | null,
): boolean {
  return shown !== null && shown.is !== "standing" && held === null;
}

/** Whether a group shows values and none of its rules was ever recorded, so
 * that its head says once that they are not confirmed. */
export function noneConfirmed(
  rows: readonly SheetRow[],
  proposal: GroupProposal | null,
): boolean {
  return (
    rows.some((row) => shownOf(row, proposal) !== null) &&
    rows.every((row) => row.standing === null)
  );
}
