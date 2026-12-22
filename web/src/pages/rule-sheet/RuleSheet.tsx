// The rule sheet of an association
// (docs/specs/m5-1-association-onboarding.md, "The rule sheet"): what its
// documents say of 32 rules, each with the sentence it came from. An agent
// fills it in when a person asks, and a person confirms it. What needs a
// person stands first and is in no group's press.
//
// One press is sent at a time. After one with no answer nothing more is sent
// until the sheet was read again. What a person typed is kept through every
// refusal and every failure.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import type {
  GroupProposal,
  RuleGiven,
  RuleName,
  RuleValue,
  Sheet,
  SheetGroup,
  SheetRow,
} from "../../api/onboarding";
import { useSession } from "../../session";
import { WAITING_KEY } from "../../shell/waiting";
import { useDocumentEntry } from "../add-document/entry";
import { KINDS, kindLabel } from "../documentKinds";
import type { Sent } from "../owner-emails/calls";
import type { Refused } from "../owner-emails/words";
import {
  askForReading,
  confirmGroup,
  dismissGroup,
  readSheet,
  recordRules,
} from "./calls";
import { Quoted, RuleRow } from "./RuleRow";
import {
  allRecorded,
  answerStands,
  leftUnrecorded,
  mayConfirm,
  noneConfirmed,
  proposalOf,
  sameValue,
  sheetKey,
  shownOf,
  waitingProposals,
  withChanges,
} from "./reading";
import {
  sourceTyped,
  type Typed,
  typedOf,
  ValueForm,
  valueTyped,
} from "./ValueForm";
import {
  ADD_ONE,
  ASK_AGAIN,
  ASKED_FOR_NOTHING,
  asksForReading,
  BEING_READ,
  BY_HAND,
  CANNOT_CONFIRM,
  CONFIRM_THIS_GROUP,
  COULD_NOT_READ,
  DISMISS,
  DOCUMENT_ADDED,
  DONE_NOT_READ,
  differs,
  dismissedWords,
  EARLIER_WAIT,
  fromDay,
  GROUP_LABEL,
  HAS_READ,
  keepFirst,
  LEVEL_CHANGED,
  LOOK_AGAIN,
  missingKind,
  NEEDS_A_PERSON,
  NO_DOCUMENTS,
  NOT_CONFIRMED,
  NOTHING_CAME,
  productWords,
  READ_AGAIN,
  READ_THE_DOCUMENTS,
  RECORDED_SINCE,
  REFUSED_NOT_READ,
  readBefore,
  refusalWords,
  ruleLabel,
  STILL_WAITS,
  THE_SHEET_HOLDS,
  TOO_LONG,
  UNKNOWN,
  UNKNOWN_NOT_READ,
  WHAT_THE_PRODUCT_HAS,
  WILL_READ,
} from "./words";

/** How often a reading that was asked for is looked for. */
const LOOK_EVERY = 5_000;

/** Where a press was made, and so where the page says what it came to: the
 * head, a group by its key, or a rule. */
type Place = string;
const HEAD: Place = "head";

type Press = {
  place: Place;
  send: () => Promise<Sent<unknown>>;
  /** What a reading shows where the call was carried out. */
  shows: (sheet: Sheet) => boolean;
  /** What its end asks for: calls that make a proposal go, or null. */
  after?: () => Promise<string | null>;
  /** What was typed for these rules is recorded, and is let go. */
  typed?: readonly RuleName[];
};

/** A value a person changed in a group that one press confirms: what the
 * group's press sends, the proposal it was changed in, and what was typed. */
type Kept = { proposal: string; given: RuleGiven; typed: Typed };

export function RuleSheet() {
  const { associationId = "" } = useParams();
  // Another association is another page: what was typed is of one.
  return <OneSheet key={associationId} associationId={associationId} />;
}

function OneSheet({ associationId }: { associationId: string }) {
  const { data: user } = useSession();
  const queryClient = useQueryClient();
  const mayAct = user?.role === "admin" || user?.role === "manager";
  const [said, setSaid] = useState<{ text: string; place: Place } | null>(null);
  const [busy, setBusy] = useState(false);
  // The sheet has to be read again before anything else is sent. `known` is
  // what the press came to, or null where that is not known.
  const [unread, setUnread] = useState<{
    press: Press;
    known: string | null;
  } | null>(null);
  // Held beside the state: two presses can come before the page is drawn
  // again.
  const sending = useRef(false);
  const [openRule, setOpenRule] = useState<RuleName | null>(null);
  const [typed, setTyped] = useState<ReadonlyMap<RuleName, Typed>>(new Map());
  const [wrong, setWrong] = useState<string | null>(null);
  // The values a person changed and kept: they are sent with their group.
  const [kept, setKept] = useState<ReadonlyMap<RuleName, Kept>>(new Map());
  const [goTo, setGoTo] = useState<string | null>(null);
  useEffect(() => {
    if (goTo !== null) {
      document.getElementById(goTo)?.focus();
      setGoTo(null);
    }
  }, [goTo]);

  const reading = useQuery({
    queryKey: sheetKey(associationId),
    queryFn: () => readSheet(associationId),
    refetchInterval: ({ state }) =>
      state.data?.reader !== "none" &&
      (state.data?.state === "asked" || state.data?.state === "overdue")
        ? LOOK_EVERY
        : false,
  });
  const blocked = busy || unread !== null;

  /** Reads the sheet again, and gives it, or null where it was not read. */
  async function look(): Promise<Sheet | null> {
    const read = await reading.refetch();
    return read.isError ? null : (read.data ?? null);
  }

  /** Sends one press, and does what its end asks for. */
  async function act(press: Press) {
    if (sending.current || blocked) {
      return;
    }
    sending.current = true;
    setBusy(true);
    setSaid(null);
    const answer = await press.send();
    if (answer.kind === "done") {
      await carriedOut(press);
    } else if (answer.kind === "refused") {
      await wasRefused(press, answer.refused);
    } else {
      await notKnown(press);
    }
    setBusy(false);
    sending.current = false;
  }

  async function carriedOut(press: Press) {
    const left = (await press.after?.()) ?? null;
    for (const rule of press.typed ?? []) {
      setTyped((now) => without(now, rule));
      setKept((now) => without(now, rule));
    }
    // Only the form of a rule that was recorded is closed: what is typed in
    // another's stays in view.
    if (openRule !== null && press.typed?.includes(openRule)) {
      setOpenRule(null);
      setWrong(null);
    }
    const sheet = await look();
    void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    if (sheet === null) {
      // The sheet in view is the one before the press: nothing more is sent
      // from it.
      const known = left === null ? DONE_NOT_READ : `${DONE_NOT_READ} ${left}`;
      setUnread({ press, known });
      setSaid({ text: known, place: press.place });
      return;
    }
    setUnread(null);
    setSaid(left === null ? null : { text: left, place: press.place });
    setGoTo(idOf(press.place));
  }

  async function wasRefused(press: Press, refused: Refused) {
    if (asksForReading(refused)) {
      const sheet = await look();
      void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      if (sheet === null) {
        setUnread({ press, known: REFUSED_NOT_READ });
        setSaid({ text: REFUSED_NOT_READ, place: press.place });
        return;
      }
      setGoTo(idOf(press.place));
    }
    setSaid({ text: refusalWords(refused), place: press.place });
  }

  /** After a call with no answer: the sheet says what became of it. */
  async function notKnown(press: Press) {
    const sheet = await look();
    if (sheet === null) {
      setUnread({ press, known: null });
      setSaid({ text: UNKNOWN_NOT_READ, place: press.place });
      return;
    }
    setUnread(null);
    if (press.shows(sheet)) {
      await carriedOut(press);
    } else {
      setSaid({ text: UNKNOWN, place: press.place });
    }
  }

  async function lookNow({ press, known }: NonNullable<typeof unread>) {
    if (sending.current) {
      return;
    }
    sending.current = true;
    setBusy(true);
    if (known === null) {
      await notKnown(press);
    } else if ((await look()) !== null) {
      setUnread(null);
      setSaid(null);
      setGoTo(idOf(press.place));
    }
    setBusy(false);
    sending.current = false;
  }

  function notice(place: Place) {
    if (said === null || said.place !== place) {
      return null;
    }
    return (
      <p className="error" role="alert">
        {said.text}{" "}
        {unread !== null && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void lookNow(unread)}
          >
            {LOOK_AGAIN}
          </button>
        )}
      </p>
    );
  }

  return (
    <section className="rule-sheet">
      <h1 id={idOf(HEAD)} tabIndex={-1}>
        Rule sheet
      </h1>
      {content()}
    </section>
  );

  function content() {
    if (reading.data === undefined) {
      return reading.isFetching ? (
        <p className="status">Loading the rule sheet…</p>
      ) : (
        <p className="error" role="alert">
          Could not load the rule sheet.{" "}
          <button type="button" onClick={() => reading.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (reading.data === null) {
      return <p className="status">No such association.</p>;
    }
    const sheet = reading.data;
    const people = sheet.groups.flatMap((group) =>
      group.rules
        .filter((row) => row.place === "person")
        .map((row) => ({ row, group })),
    );
    const figures = sheet.product.filter(differs);
    const same = sheet.product.filter((line) => !differs(line));
    return (
      <>
        <p className="rule-sheet-note">{THE_SHEET_HOLDS}</p>
        {readers(sheet)}
        {head(sheet)}
        {notice(HEAD)}
        {sheet.earlier_proposals.map((one) => (
          <div key={one.id} className="rule-sheet-card rule-sheet-earlier">
            <p className="rule-sheet-line">
              {GROUP_LABEL[one.group]}.{" "}
              {readBefore(sheet.request?.asked_at ?? one.read_at)}
            </p>
            {mayAct && dismiss(one.id, HEAD, GROUP_LABEL[one.group])}
          </div>
        ))}
        {(people.length > 0 || figures.length > 0) && (
          <section className="rule-sheet-card" aria-labelledby="needs-a-person">
            <h2 id="needs-a-person" className="rule-sheet-title">
              {NEEDS_A_PERSON}
            </h2>
            <ul className="rule-sheet-rows">
              {people.map(({ row, group }) => ruleRow(sheet, group, row))}
              {figures.map((line) => (
                <li
                  key={`${line.fact} ${line.source.document_id} ${line.source.section_number}`}
                  className="rule-sheet-row"
                >
                  {productLine(line)}
                </li>
              ))}
            </ul>
          </section>
        )}
        {sheet.groups.map((group) => groupCard(sheet, group))}
        {same.length > 0 && (
          <section
            className="rule-sheet-card"
            aria-labelledby="what-the-product-has"
          >
            <h2 id="what-the-product-has" className="rule-sheet-title">
              {WHAT_THE_PRODUCT_HAS}
            </h2>
            {same.map((line) => (
              <div
                key={`${line.fact} ${line.source.document_id} ${line.source.section_number}`}
                className="rule-sheet-row"
              >
                {productLine(line)}
              </div>
            ))}
          </section>
        )}
      </>
    );
  }

  /** Who read the documents, and who will where a person asks: said before
   * any button that asks, in the words of whoever it is. */
  function readers({ state, reader, read_by, documents_changed }: Sheet) {
    const canBeRead =
      documents_changed || !["too_large", "by_hand"].includes(state);
    // A reading that failed has a reader too, and was no reading.
    const readBy = state === "read" ? read_by : null;
    return (
      state !== "no_documents" && (
        <>
          {readBy !== null && (
            <p className="rule-sheet-note">{HAS_READ[readBy]}</p>
          )}
          {reader !== readBy && canBeRead && (
            <p className="rule-sheet-note">{WILL_READ[reader]}</p>
          )}
        </>
      )
    );
  }

  /** What the documents say beside what the product has, with its sentence. */
  function productLine(line: Sheet["product"][number]) {
    return (
      <>
        <p className="rule-sheet-line">{productWords(line)}</p>
        <Quoted source={line.source} associationId={associationId} />
      </>
    );
  }

  /** Asks for a reading, and once it is stored rejects what waited of the
   * readings before it, one call each. */
  function askButton(sheet: Sheet, words: string, place: Place = HEAD) {
    // Where nothing reads, a press would wait for nothing.
    if (!mayAct || !user || sheet.reader === "none") {
      return null;
    }
    const before = sheet.request?.id ?? null;
    const waiting = waitingProposals(sheet);
    return (
      <button
        type="button"
        className="primary"
        disabled={blocked}
        onClick={() =>
          void act({
            place,
            send: () => askForReading(user, associationId, before),
            shows: (now) => (now.request?.id ?? null) !== before,
            after: async () => {
              let left = false;
              for (const id of waiting) {
                const answer = await dismissGroup(user, id);
                // One that was decided meanwhile waits no more.
                left ||=
                  answer.kind === "unknown" ||
                  (answer.kind === "refused" &&
                    answer.refused.code !== "proposal_not_pending");
              }
              return left ? EARLIER_WAIT : null;
            },
          })
        }
      >
        {words}
      </button>
    );
  }

  /** The state of the last reading, in its words, with its one button. */
  function head(sheet: Sheet) {
    const { state } = sheet;
    if (state === "no_documents") {
      return (
        <p className="rule-sheet-state">
          {NO_DOCUMENTS} {mayAct && <AddOne associationId={associationId} />}
        </p>
      );
    }
    if (state === "not_asked") {
      return (
        <div className="rule-sheet-card">
          <ul className="rule-sheet-documents">
            {KINDS.flatMap(({ kind }) => {
              const own = sheet.documents.filter((one) => one.kind === kind);
              return own.map((one) => (
                <li key={one.id}>
                  {kindLabel(kind)}:{" "}
                  <Link
                    className="rule-sheet-link"
                    to={`/associations/${associationId}/documents/${one.id}`}
                  >
                    {one.title}
                  </Link>
                  , {fromDay(one.effective_date)}
                </li>
              ));
            })}
            {sheet.missing_kinds.map((kind) => (
              <li key={kind}>{missingKind(kind)}</li>
            ))}
          </ul>
          <div className="form-buttons">
            {askButton(sheet, READ_THE_DOCUMENTS)}
          </div>
        </div>
      );
    }
    const said = stateWords(sheet);
    return (
      said !== null && (
        <div className="rule-sheet-state">
          <p className="rule-sheet-line">{said.words}</p>
          {said.button !== null && askButton(sheet, said.button)}
        </div>
      )
    );
  }

  function stateWords(
    sheet: Sheet,
  ): { words: string; button: string | null } | null {
    if (
      sheet.reader === "none" &&
      (sheet.state === "asked" || sheet.state === "overdue")
    ) {
      return { words: ASKED_FOR_NOTHING, button: null };
    }
    if (sheet.state === "asked") {
      return { words: BEING_READ, button: null };
    }
    if (sheet.state === "overdue") {
      return { words: NOTHING_CAME, button: ASK_AGAIN };
    }
    if (sheet.documents_changed || sheet.state === "documents_changed") {
      return { words: DOCUMENT_ADDED, button: READ_AGAIN };
    }
    switch (sheet.state) {
      case "not_read":
        return { words: COULD_NOT_READ, button: ASK_AGAIN };
      case "too_large":
        return { words: TOO_LONG, button: null };
      case "by_hand":
        return { words: BY_HAND, button: null };
      case "level_changed":
        return { words: LEVEL_CHANGED, button: READ_AGAIN };
      default:
        return null;
    }
  }

  function dismiss(id: string, place: Place, of: string) {
    if (!user) {
      return null;
    }
    return (
      <button
        type="button"
        className="quiet"
        disabled={blocked}
        aria-label={`${DISMISS}: ${of}`}
        onClick={() =>
          void act({
            place,
            send: () => dismissGroup(user, id),
            shows: (now) =>
              proposalOf(now, id)?.status !== "pending" &&
              !now.earlier_proposals.some((one) => one.id === id),
          })
        }
      >
        {DISMISS}
      </button>
    );
  }

  /** The values the person changed that this group's press sends: none once
   * the group can no longer be confirmed. */
  function changesOf(group: SheetGroup): ReadonlyMap<RuleName, RuleGiven> {
    return new Map(
      mayConfirm(group)
        ? [...kept]
            .filter(
              ([rule, one]) =>
                one.proposal === group.proposal?.id &&
                group.proposal.rules.some((carried) => carried.rule === rule),
            )
            .map(([rule, one]) => [rule, one.given])
        : [],
    );
  }

  /** A rule of the group with a change that its press would not send: one in
   * an open form, one typed and not kept, or one kept for another reading. */
  function unkept(group: SheetGroup): RuleName | null {
    const sent = changesOf(group);
    return (
      group.rules.find(
        ({ rule, place }) =>
          place === "group" &&
          (openRule === rule ||
            typed.has(rule) ||
            (kept.has(rule) && !sent.has(rule))),
      )?.rule ?? null
    );
  }

  function groupCard(sheet: Sheet, group: SheetGroup) {
    const { key, proposal } = group;
    const rows = group.rules.filter((row) => row.place === "group");
    const unconfirmed = noneConfirmed(rows, proposal);
    return (
      <section
        key={key}
        className="rule-sheet-card"
        aria-labelledby={idOf(key)}
      >
        <h2 id={idOf(key)} className="rule-sheet-title" tabIndex={-1}>
          {GROUP_LABEL[key]}
        </h2>
        {unconfirmed && <p className="rule-sheet-note">{NOT_CONFIRMED}</p>}
        {notice(key)}
        <ul className="rule-sheet-rows">
          {rows.map((row) => ruleRow(sheet, group, row, unconfirmed))}
        </ul>
        {proposal !== null && decide(sheet, group, proposal)}
      </section>
    );
  }

  /** What a group's proposal can come to, under its rows. */
  function decide(sheet: Sheet, group: SheetGroup, proposal: GroupProposal) {
    const { key } = group;
    if (proposal.status === "rejected") {
      return (
        leftUnrecorded(group) && (
          <div className="rule-sheet-decide">
            <p className="rule-sheet-line">
              {dismissedWords(
                proposal.decided_by ?? "",
                proposal.decided_at ?? "",
              )}
            </p>
            {askButton(sheet, READ_AGAIN, key)}
          </div>
        )
      );
    }
    if (proposal.status === "approved") {
      return null;
    }
    if (!mayConfirm(group)) {
      return (
        <div className="rule-sheet-decide">
          {proposal.why_not === "rule_recorded" && (
            <>
              <p className="rule-sheet-line">{RECORDED_SINCE}</p>
              {askButton(sheet, READ_AGAIN, key)}
            </>
          )}
          {proposal.why_not === null && mayAct && (
            <p className="rule-sheet-line">{CANNOT_CONFIRM}</p>
          )}
          {mayAct && dismiss(proposal.id, key, GROUP_LABEL[key])}
        </div>
      );
    }
    const first = unkept(group);
    return (
      mayAct && (
        <div className="rule-sheet-decide">
          {first !== null && (
            <p className="rule-sheet-line" id={`first-${key}`}>
              {keepFirst(first)}
            </p>
          )}
          <button
            type="button"
            className="primary"
            disabled={blocked || first !== null}
            aria-describedby={first === null ? undefined : `first-${key}`}
            aria-label={`${CONFIRM_THIS_GROUP}: ${GROUP_LABEL[key]}`}
            onClick={() => confirm(group, proposal)}
          >
            {CONFIRM_THIS_GROUP}
          </button>
          {dismiss(proposal.id, key, GROUP_LABEL[key])}
        </div>
      )
    );
  }

  /** One press for a group: its proposal is approved as it is, or, where
   * the person changed a value, the rules are recorded as the person's own
   * call and the proposal is then rejected. */
  function confirm(group: SheetGroup, proposal: GroupProposal) {
    if (!user || !mayConfirm(group) || unkept(group) !== null) {
      return;
    }
    const own = changesOf(group);
    if (own.size === 0) {
      void act({
        place: group.key,
        send: () => confirmGroup(user, proposal.id),
        shows: (now) => proposalOf(now, proposal.id)?.status === "approved",
      });
      return;
    }
    const rules = withChanges(proposal, own);
    void act({
      place: group.key,
      send: () => recordRules(user, associationId, rules),
      shows: (now) => allRecorded(now, rules),
      typed: [...own.keys()],
      after: async () => {
        const answer = await dismissGroup(user, proposal.id);
        return answer.kind === "done" ||
          (answer.kind === "refused" &&
            answer.refused.code === "proposal_not_pending")
          ? null
          : STILL_WAITS;
      },
    });
  }

  function record(rule: RuleGiven) {
    if (!user) {
      return;
    }
    void act({
      place: rule.rule,
      send: () => recordRules(user, associationId, [rule]),
      shows: (now) => allRecorded(now, [rule]),
      typed: [rule.rule],
    });
  }

  function ruleRow(
    sheet: Sheet,
    group: SheetGroup,
    row: SheetRow,
    saidAbove = false,
  ) {
    const { rule } = row;
    const { proposal } = group;
    const shown = row.place === "group" ? shownOf(row, proposal) : null;
    const own = kept.get(rule);
    const held = changesOf(group).get(rule) ?? null;
    // A value that one press will confirm is changed in the page and sent
    // with its group. Any other is recorded by its own press.
    const withGroup =
      shown?.is === "proposed" && proposal !== null && mayConfirm(group);
    const now =
      typed.get(rule) ??
      own?.typed ??
      typedOf(
        row,
        shown === null
          ? null
          : { value: shown.value, source: shown.sources[0] },
      );

    function submit() {
      const value = valueTyped(now);
      const source = sourceTyped(now, row);
      if (typeof value === "string" || typeof source === "string") {
        setWrong(typeof value === "string" ? value : (source as string));
        return;
      }
      setWrong(null);
      const answer = row.answers.find((one) => sameValue(one.value, value));
      const asRead =
        answer !== undefined &&
        answer.sources[0]?.quotation === source?.quotation &&
        answer.sources[0]?.document_id === source?.document_id &&
        answer.sources[0]?.section_number === source?.section_number;
      if (withGroup && proposal !== null) {
        setKept((all) =>
          asRead
            ? without(all, rule)
            : new Map(all).set(rule, {
                proposal: proposal.id,
                given: typedRule(value, source),
                typed: now,
              }),
        );
        setTyped((all) => without(all, rule));
        setOpenRule(null);
        setGoTo(`rule-${rule}`);
        return;
      }
      record(
        // A value left as it was read is of the reading.
        asRead && sheet.request !== null && !sheet.documents_changed
          ? answerStands(row, answer, sheet.request.id)
          : typedRule(value, source),
      );
    }

    /** A value of the person's own: it names no reading. */
    function typedRule(
      value: RuleValue,
      source: RuleGiven["source"],
    ): RuleGiven {
      return {
        rule,
        value,
        source,
        sheet_request_id: null,
        stands_id: row.standing?.id ?? null,
      };
    }

    return (
      <RuleRow
        key={rule}
        row={row}
        associationId={associationId}
        shown={shown}
        held={held}
        saidAbove={saidAbove}
        lost={held === null ? (own?.given ?? null) : null}
        requestId={sheet.documents_changed ? null : (sheet.request?.id ?? null)}
        typed={typed.has(rule)}
        mayAct={mayAct}
        blocked={blocked}
        notice={notice(rule)}
        onOpen={() => {
          setWrong(null);
          setOpenRule(rule);
        }}
        onTakeBack={() => {
          setKept((all) => without(all, rule));
          setTyped((all) => without(all, rule));
          setGoTo(`rule-${rule}`);
        }}
        onStands={record}
        form={
          mayAct && openRule === rule ? (
            <ValueForm
              row={row}
              label={ruleLabel(rule)}
              documents={sheet.documents}
              addressOf={(id) =>
                `/associations/${associationId}/documents/${id}`
              }
              typed={now}
              onType={(given) => {
                setWrong(null);
                setTyped((all) => new Map(all).set(rule, given));
              }}
              wrong={wrong}
              submit={withGroup ? "Keep this change" : "Record it"}
              blocked={blocked}
              onSubmit={submit}
              onCancel={() => {
                // What was kept before stays kept.
                setTyped((all) => without(all, rule));
                setOpenRule(null);
                setGoTo(`rule-${rule}`);
              }}
            />
          ) : null
        }
      />
    );
  }
}

/** The link to the form that adds a document, where this copy takes one. */
function AddOne({ associationId }: { associationId: string }) {
  const { data } = useDocumentEntry(associationId);
  return (
    data?.open === true && (
      <Link
        className="rule-sheet-link"
        to={`/associations/${associationId}/documents?add=document`}
      >
        {ADD_ONE}
      </Link>
    )
  );
}

/** The element that takes the keyboard's place after a press there. */
function idOf(place: Place): string {
  if (place === HEAD) {
    return "rule-sheet-head";
  }
  return Object.hasOwn(GROUP_LABEL, place) ? `group-${place}` : `rule-${place}`;
}

function without<Key, Value>(
  map: ReadonlyMap<Key, Value>,
  key: Key,
): ReadonlyMap<Key, Value> {
  const left = new Map(map);
  left.delete(key);
  return left;
}
