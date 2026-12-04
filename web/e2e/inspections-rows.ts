// Which rows of the world's inspections the browser file changes, and
// what the world's file says of the two rounds
// (docs/specs/m4-7-1-inspections.md, "What the browser file leaves" and
// acceptance criterion 23). Everything here is worked out from the files
// the world was written and loaded from, which the `e2e` service sees at
// /repo, and from nothing the product answers: `inspections.jsonl`,
// `world.json` and `documents.jsonl`, and for the round of the world's
// second files `inspections-2.jsonl` and `documents-2.jsonl`.
//
// After `scripts/check_inspections.sh`, `assoc-001` holds what the file
// holds: 2 rounds of 100 photographs each, 16 findings, 14 violations, 15
// notices and 2 closings, so 12 violations are open, each with a notice,
// and none waits for one. `inspections.spec.ts` changes these rows and no
// others, each the first by its home's label of its kind:
//
// - `newLawn`: the home that was clean in round 1 and shows an overgrown
//   lawn in round 2. On its photograph of round 2 the file records a
//   finding of the kind `lawn`, which opens a violation, and for that
//   violation it makes notice 1.
// - `stillThere`: the first home whose condition of round 1 is still
//   there in round 2 and whose photograph of round 2 holds no finding in
//   the world's file. On that photograph the file records a finding of
//   the condition's kind, which is added to the home's violation of round
//   1: its second sighting, and no new violation.
// - `putRight`: the first home whose one condition of round 1 is gone in
//   round 2 and whose violation the world's file does not close. The file
//   closes that violation as put right, with the home's photograph of
//   round 2.
// - `clean`: the first home that is clean in both rounds, covered in
//   neither, shows its own number in both and has no violation. The file
//   starts a third round, for 2025-04-07, adds this home's picture of
//   round 1 to it, withdraws that photograph and adds the same file for
//   the same home again. The home's two photographs of the world, their
//   findings (none) and its violations (none) are as they were.
//
// It also records one more rule line for vehicles, equal to the one that
// stood. So after the file `assoc-001` holds 3 rounds, 202 photographs of
// which 1 is withdrawn, 18 findings, 15 violations, 16 notices and 3
// closings, with 12 violations open and none waiting for a notice; round
// 2 holds 4 photographs with a finding where the world's file has 2.
//
// Every other row of the two rounds is as the world's file has it. A
// test that only reads this page reads a home and a violation that are
// none of the four above, which `untouched()` names: the `zz-` files
// that photograph the page and open it in a small window, and the test
// of `inspections.spec.ts` that holds a letter's page under print media.
//
// A second browser file changes rows of these two rounds, after every
// file under `e2e/` has run: `e2e-inspections/photograph-reading.spec.ts`
// (docs/specs/m4-7-2-photograph-reading.md, "What `make check` and the
// demo run"). Before it, `scripts/check_photograph_readings.sh` has the
// Inspection agent read the round of March with a stand-in for the model,
// on the rows as `inspections.spec.ts` left them. `readingsLeft()` says
// what that leaves, by this file's own reading of the scenes: the four
// photographs that hold a finding are passed over; a covered picture and
// a picture that shows another home's number are handed to a person; a
// finding is proposed for every condition a picture of March shows; every
// other photograph is read with nothing found; and a closing is proposed
// for every violation of February that is not closed and whose kind the
// home's picture of March, read so, does not show. The file then changes
// these rows and no others, which `chooseReadingRows()` names:
//
// - `approvedFinding`: of the proposed findings on a condition that is
//   new, the home has no violation of the kind that is not closed, the
//   first by its home's label. The file approves it: the finding is
//   recorded as the manager's and opens a violation, which waits for a
//   notice.
// - `rejectedFinding`: of the proposed findings on a condition that is
//   still there, the first by its home's label. The file rejects it: the
//   photograph then reads "Nothing found", and the home's violation is as
//   it was. For seed 1 this is the home `untouched().stillThere` names,
//   which the files that only read have read by then.
// - `lookedAt`: of the covered pictures, the first by its home's label.
//   The file marks its photograph as looked at.
// - `approvedClosing` and `refusedClosing`: of the proposed closings, in
//   the order of their home's label and then their kind, the first and
//   the second. The file approves the first, which closes its violation
//   as put right with the home's photograph of March. On the photograph
//   of March the second names it records a finding of that violation's
//   kind by hand, which is added to the violation; the approval of the
//   second is then refused, and the file rejects it.
//
// So after that file round 2 holds 6 photographs with a finding, and of
// what the agent left 3 proposed findings, 3 proposed closings and 2
// photographs that need a person still wait, which `leftWaiting()` names:
// a browser file that reads this page after it reads those, and a file
// that changes one of them names it here.
//
// A third browser file changes rows of the inspections, after the two
// above and after the owners' emails' own file have run:
// `e2e-kinds/three-more-kinds.spec.ts`
// (docs/specs/m4-7-3-three-more-kinds.md, "The pages and the browser
// file"). Before it, `scripts/check_more_kinds.sh` has loaded the world's
// second files, `documents-2.jsonl` and `inspections-2.jsonl`: the
// standards of upkeep of the association, a rule line for weeds, for
// mildew and for the mailbox, each citing its section of them, and one
// more round, of the fifty homes after the first hundred; and has had the
// Inspection agent read that round with the stand-in, against the six
// rule lines then in force. No home of that round is a home of the two
// rounds above, so nothing of it is a row the two files above change or
// read. `upkeepRound()` says what the reading leaves, by this file's own
// reading of the scenes of the second drawing: a covered picture is
// handed to a person; a finding is proposed for every condition a
// picture shows; and every other photograph is read with nothing found.
// The file then changes these rows and no others, which
// `chooseUpkeepRows()` names:
//
// - `approved`, one home for each of the three new kinds: of the homes
//   whose photograph holds one proposed finding and no other, the first
//   by its label that holds one of that kind. The file approves each of
//   the three: the finding is recorded as the manager's and opens a
//   violation of that kind, which waits for a notice. For the violation
//   of mildew it then makes notice 1.
//
// The home whose photograph holds two proposed findings, of mildew and of
// the mailbox, is `both`: the file opens and reads it, and leaves both
// proposals waiting, so that the home is still there to be seen with the
// two after the gate has run.
//
// So after that file the round of May holds 3 photographs with a finding,
// three violations more are open, one of them with a notice and two
// waiting for one, and of what the agent left on that round 9 proposed
// findings, on 8 photographs, and 1 photograph that needs a person still
// wait, which `upkeepLeftWaiting()` names. Every other row of the
// association is as the two files above left it.
//
// What a scene shows is read here by this file's own rule, written out
// again on purpose: an overgrown lawn, containers anywhere, and a vehicle
// that is no car on the driveway. The rule is held to the file itself:
// the world's company recorded a finding for every condition of round 1
// and for no home that shows none, and the helper fails where its reading
// of the scenes and the file's findings of round 1 differ. For round 2
// the same rule says what the agent's stand-in proposes; the browser file
// of the readings holds its counts to the numbers the spec writes out,
// and the pages to it. The helper reads no pickup day into a scene: it
// fails where round 2 was walked on the day the containers are collected
// or the day before it, when a rule may let them stand out.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";

/** The three kinds of the world's first file, as stored, in the product's
 * order: the kinds `inspections.jsonl` was written with, which its two
 * rounds, its findings and the first two browser files are of. The
 * product has six: the three after them are `UpkeepKind`. */
export type RuleKind = "lawn" | "trash_containers" | "vehicles";

const KINDS: readonly RuleKind[] = ["lawn", "trash_containers", "vehicles"];

/** The three kinds the world's second file adds, as stored, in the
 * product's order (docs/specs/m4-7-3-three-more-kinds.md). */
export type UpkeepKind = "weeds" | "mildew" | "mailbox";

/** The three new kinds, as stored, in the product's order. */
export const UPKEEP_KINDS: readonly UpkeepKind[] = [
  "weeds",
  "mildew",
  "mailbox",
];

/** A kind of rule, as stored: one of the product's six. */
export type AnyKind = RuleKind | UpkeepKind;

/** The six kinds, as stored, in the product's order: the first file's
 * three and then the second file's. */
export const SIX_KINDS: readonly AnyKind[] = [...KINDS, ...UPKEEP_KINDS];

type Scene = {
  lawn: string;
  containers: string;
  vehicles: string[];
  covered: boolean;
  number: string;
  light: string;
};

type RuleLine = {
  type: "rule";
  key: string;
  association: string;
  kind: RuleKind;
  document: string;
  section: string;
  pickup_weekday: number | null;
};
type RoundLine = {
  type: "round";
  key: string;
  association: string;
  walked_on: string;
};
type PhotographLine = {
  type: "photograph";
  key: string;
  round: string;
  unit: string;
  scene: Scene;
  sha256: string;
  byte_count: number;
};
type FindingLine = {
  type: "finding";
  key: string;
  photograph: string;
  kind: RuleKind;
  observation: string;
  violation: string;
};
type NoticeLine = {
  type: "notice";
  key: string;
  violation: string;
  number: number;
  notice_date: string;
  cure_by: string;
};
type ClosingLine = {
  type: "closing";
  key: string;
  violation: string;
  photograph: string;
  reason: string;
};
type Line =
  | RuleLine
  | RoundLine
  | PhotographLine
  | FindingLine
  | NoticeLine
  | ClosingLine;

type World = {
  company: { name: string };
  associations: {
    key: string;
    name: string;
    city: string;
    postal_code: string;
  }[];
  units: { key: string; association: string; label: string; street: string }[];
  staff: { key: string; email: string; role: string }[];
  staff_assignments: { association: string; staff: string }[];
};

type DocumentLine = {
  key: string;
  association: string;
  title: string;
  amends: string | null;
  sections: { number: string; heading: string; body: string }[];
};

/** A home of the association, as `world.json` has it. */
export type Home = { key: string; label: string; street: string };

/** A round of the world's file, with what the file says it holds. */
export type RoundOfFile = {
  key: string;
  walkedOn: string;
  /** How many photographs the file holds for the round. */
  photographs: number;
  /** How many of them hold a finding in the file. */
  withFinding: number;
};

/** A home with a violation of round 1, as the world's file has it. */
export type HomeWithViolation = {
  home: Home;
  kind: RuleKind;
  /** The day of the round that first saw it. */
  firstSeen: string;
  /** What the world's company wrote of it in round 1. */
  observation: string;
  /** How many notices the file holds for the violation. */
  notices: number;
};

export type ChosenRows = {
  newLawn: Home;
  stillThere: HomeWithViolation;
  putRight: HomeWithViolation;
  clean: {
    home: Home;
    /** The SHA-256 and the count of bytes of its picture of round 1. */
    sha256: string;
    byteCount: number;
  };
};

/** What the file holds for the association, by the type of its lines; a
 * violation is a key that a finding names. */
export type FileCounts = {
  rules: number;
  rounds: number;
  photographs: number;
  findings: number;
  violations: number;
  notices: number;
  closings: number;
  /** The violations no closing of the file names. */
  open: number;
};

function world(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8")) as World;
}

function lines(): Line[] {
  return readFileSync(`${WORLD_DIR}/inspections.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as Line);
}

function byText(left: string, right: string): number {
  return left < right ? -1 : left > right ? 1 : 0;
}

/** The one of a list; anything else is a file this helper cannot read. */
function only<T>(found: T[], what: string): T {
  if (found.length !== 1) {
    throw new Error(`the world's files hold ${found.length} ${what}`);
  }
  return found[0] as T;
}

/** The kinds a scene shows a condition of, in the product's order, by
 * this file's own reading of a scene. */
function conditionsOf(scene: Scene): RuleKind[] {
  const shown: RuleKind[] = [];
  if (scene.lawn !== "kept") {
    shown.push("lawn");
  }
  if (scene.containers !== "none") {
    shown.push("trash_containers");
  }
  if (scene.vehicles.some((vehicle) => vehicle !== "car_on_driveway")) {
    shown.push("vehicles");
  }
  return shown;
}

/** The number a home shows: the digits its street begins with, as they
 * are written. */
function houseNumber(street: string): string {
  return /^[0-9]+/.exec(street)?.[0] ?? "";
}

/** What the file holds of one home in the two rounds. */
type Walked = {
  home: Home;
  first: PhotographLine;
  second: PhotographLine;
  /** The findings of the file on each of the two photographs. */
  firstFindings: FindingLine[];
  secondFindings: FindingLine[];
};

type Read = {
  rules: RuleLine[];
  rounds: [RoundLine, RoundLine];
  photographs: PhotographLine[];
  findings: FindingLine[];
  notices: NoticeLine[];
  closings: ClosingLine[];
  /** The homes of the two rounds, by label. */
  walked: Walked[];
};

function read(): Read {
  const all = lines();
  const rules = all.filter(
    (line): line is RuleLine =>
      line.type === "rule" && line.association === ASSOCIATION_KEY,
  );
  const roundLines = all
    .filter(
      (line): line is RoundLine =>
        line.type === "round" && line.association === ASSOCIATION_KEY,
    )
    .sort((left, right) => byText(left.walked_on, right.walked_on));
  if (roundLines.length !== 2) {
    throw new Error(`the file holds ${roundLines.length} rounds, not two`);
  }
  const rounds = roundLines as [RoundLine, RoundLine];
  const roundKeys = rounds.map((round) => round.key);
  const photographs = all.filter(
    (line): line is PhotographLine =>
      line.type === "photograph" && roundKeys.includes(line.round),
  );
  const photographKeys = new Set(photographs.map((line) => line.key));
  const findings = all.filter(
    (line): line is FindingLine =>
      line.type === "finding" && photographKeys.has(line.photograph),
  );
  const violationKeys = new Set(findings.map((line) => line.violation));
  const notices = all.filter(
    (line): line is NoticeLine =>
      line.type === "notice" && violationKeys.has(line.violation),
  );
  const closings = all.filter(
    (line): line is ClosingLine =>
      line.type === "closing" && violationKeys.has(line.violation),
  );

  const homes = new Map(
    world()
      .units.filter((unit) => unit.association === ASSOCIATION_KEY)
      .map((unit) => [
        unit.key,
        { key: unit.key, label: unit.label, street: unit.street },
      ]),
  );
  const of = (round: RoundLine, unit: string) =>
    only(
      photographs.filter(
        (line) => line.round === round.key && line.unit === unit,
      ),
      `photographs of ${unit} in ${round.key}`,
    );
  const on = (photograph: PhotographLine) =>
    findings.filter((line) => line.photograph === photograph.key);
  const units = [
    ...new Set(
      photographs
        .filter((line) => line.round === rounds[0].key)
        .map((line) => line.unit),
    ),
  ];
  const walked = units
    .map((unit): Walked => {
      const home = homes.get(unit);
      if (home === undefined) {
        throw new Error(`${unit} is no home of ${ASSOCIATION_KEY}`);
      }
      const first = of(rounds[0], unit);
      const second = of(rounds[1], unit);
      return {
        home,
        first,
        second,
        firstFindings: on(first),
        secondFindings: on(second),
      };
    })
    .sort((left, right) => byText(left.home.label, right.home.label));

  // This file's reading of a scene, held to the file: in round 1 the
  // company recorded a finding for every condition, and for nothing else;
  // and a finding of round 2 is of a condition round 2 shows.
  for (const home of walked) {
    const shown = conditionsOf(home.first.scene).join(" ");
    const found = KINDS.filter((kind) =>
      home.firstFindings.some((finding) => finding.kind === kind),
    ).join(" ");
    if (
      shown !== found ||
      home.firstFindings.length !== conditionsOf(home.first.scene).length
    ) {
      throw new Error(
        `${home.home.key} shows "${shown}" in round 1 and the file's findings are of "${found}"`,
      );
    }
    const later = conditionsOf(home.second.scene);
    for (const finding of home.secondFindings) {
      if (!later.includes(finding.kind)) {
        throw new Error(
          `${home.home.key} holds a finding of ${finding.kind} in round 2 and shows none`,
        );
      }
    }
  }
  return { rules, rounds, photographs, findings, notices, closings, walked };
}

/** The two rounds of the file, the earlier first, each with how many
 * photographs it holds and how many of them hold a finding. */
export function rounds(): [RoundOfFile, RoundOfFile] {
  const held = read();
  const one = (round: RoundLine): RoundOfFile => {
    const own = held.photographs.filter((line) => line.round === round.key);
    const keys = new Set(own.map((line) => line.key));
    const withFinding = new Set(
      held.findings
        .filter((line) => keys.has(line.photograph))
        .map((line) => line.photograph),
    );
    return {
      key: round.key,
      walkedOn: round.walked_on,
      photographs: own.length,
      withFinding: withFinding.size,
    };
  };
  return [one(held.rounds[0]), one(held.rounds[1])];
}

/** How many lines of each type the file holds for the association. */
export function fileCounts(): FileCounts {
  const held = read();
  const violations = new Set(held.findings.map((line) => line.violation));
  const closed = new Set(held.closings.map((line) => line.violation));
  return {
    rules: held.rules.length,
    rounds: held.rounds.length,
    photographs: held.photographs.length,
    findings: held.findings.length,
    violations: violations.size,
    notices: held.notices.length,
    closings: held.closings.length,
    open: [...violations].filter((key) => !closed.has(key)).length,
  };
}

/** A home of the two rounds with its violation of round 1, as the file
 * has both. */
function withViolation(
  held: Read,
  home: Walked,
  finding: FindingLine,
): HomeWithViolation {
  return {
    home: home.home,
    kind: finding.kind,
    firstSeen: held.rounds[0].walked_on,
    observation: finding.observation,
    notices: held.notices.filter((line) => line.violation === finding.violation)
      .length,
  };
}

/** The homes whose one condition of round 1 round 2 still shows, with no
 * finding of round 2 and a violation the file leaves open, by label. */
function homesStillShowing(held: Read): HomeWithViolation[] {
  const closed = new Set(held.closings.map((line) => line.violation));
  const found: HomeWithViolation[] = [];
  for (const home of held.walked) {
    const [finding] = home.firstFindings;
    if (
      home.firstFindings.length === 1 &&
      finding !== undefined &&
      conditionsOf(home.second.scene).includes(finding.kind) &&
      home.secondFindings.length === 0 &&
      !closed.has(finding.violation)
    ) {
      found.push(withViolation(held, home, finding));
    }
  }
  return found;
}

/** The homes with one condition in round 1 and nothing in round 2, in a
 * picture that is not covered, whose violation the file does not close,
 * by label. */
function homesPutRight(held: Read): HomeWithViolation[] {
  const closed = new Set(held.closings.map((line) => line.violation));
  const found: HomeWithViolation[] = [];
  for (const home of held.walked) {
    const [finding] = home.firstFindings;
    if (
      home.firstFindings.length === 1 &&
      finding !== undefined &&
      conditionsOf(home.second.scene).length === 0 &&
      !home.second.scene.covered &&
      home.secondFindings.length === 0 &&
      !closed.has(finding.violation)
    ) {
      found.push(withViolation(held, home, finding));
    }
  }
  return found;
}

/** The four homes whose rows the browser file changes, each the first by
 * its label of its kind. */
export function chooseRows(): ChosenRows {
  const held = read();

  // Clean in round 1, an overgrown lawn in round 2, and nothing recorded.
  const newLawn = held.walked.find(
    (home) =>
      conditionsOf(home.first.scene).length === 0 &&
      conditionsOf(home.second.scene).join(" ") === "lawn" &&
      !home.second.scene.covered &&
      home.secondFindings.length === 0,
  );

  const [stillThere] = homesStillShowing(held);
  const [putRight] = homesPutRight(held);

  // Clean and not covered in both rounds, with its own number in both,
  // and no finding on either photograph.
  const clean = held.walked.find((home) => {
    const own = houseNumber(home.home.street);
    return [home.first, home.second].every(
      (photograph) =>
        conditionsOf(photograph.scene).length === 0 &&
        !photograph.scene.covered &&
        own !== "" &&
        photograph.scene.number === own,
    )
      ? home.firstFindings.length === 0 && home.secondFindings.length === 0
      : false;
  });

  if (
    newLawn === undefined ||
    stillThere === undefined ||
    putRight === undefined ||
    clean === undefined
  ) {
    throw new Error("the world's file lacks one of the four homes");
  }
  const chosen: ChosenRows = {
    newLawn: newLawn.home,
    stillThere,
    putRight,
    clean: {
      home: clean.home,
      sha256: clean.first.sha256,
      byteCount: clean.first.byte_count,
    },
  };
  const keys = [
    chosen.newLawn.key,
    chosen.stillThere.home.key,
    chosen.putRight.home.key,
    chosen.clean.home.key,
  ];
  if (new Set(keys).size !== keys.length) {
    throw new Error("the four homes are not four");
  }
  return chosen;
}

/**
 * Two homes the browser file does not change, each with its violation,
 * for a test that only reads: the second by label of the homes whose
 * condition is still there in round 2 with no finding of round 2, and the
 * second by label of the homes whose one condition is gone and whose
 * violation the world's file does not close. The first of each is the
 * browser file's. Each violation is open, with the one sighting of round
 * 1 and the world's first notice, and the home's photograph of round 2
 * holds no finding.
 */
export function untouched(): {
  stillThere: HomeWithViolation;
  putRight: HomeWithViolation;
} {
  const held = read();
  const [, stillThere] = homesStillShowing(held);
  const [, putRight] = homesPutRight(held);
  if (stillThere === undefined || putRight === undefined) {
    throw new Error("the world's file has no second home of a kind");
  }
  const chosen = chooseRows();
  const changed = [
    chosen.newLawn.key,
    chosen.stillThere.home.key,
    chosen.putRight.home.key,
    chosen.clean.home.key,
  ];
  if (
    changed.includes(stillThere.home.key) ||
    changed.includes(putRight.home.key) ||
    stillThere.home.key === putRight.home.key
  ) {
    throw new Error("a home the browser file changes is not left alone");
  }
  return { stillThere, putRight };
}

/** A rule line of the association as a page shows it: the cited
 * document's title, the section's number, heading and text, and for trash
 * containers the weekday they are collected on, 0 for Monday. */
export type RuleOfFile = {
  kind: RuleKind;
  documentTitle: string;
  number: string;
  heading: string;
  body: string;
  pickupWeekday: number | null;
};

/** The rule line the file holds for a kind, with its section's words from
 * `documents.jsonl`. The association of the browser file has no amendment
 * of a cited section: the helper fails where the world gains one, since
 * the words would then be the amendment's. */
export function ruleOf(kind: RuleKind): RuleOfFile {
  const line = only(
    read().rules.filter((rule) => rule.kind === kind),
    `rule lines of ${kind}`,
  );
  const documents = readFileSync(`${WORLD_DIR}/documents.jsonl`, "utf8")
    .split("\n")
    .filter((text) => text !== "")
    .map((text) => JSON.parse(text) as DocumentLine)
    .filter((document) => document.association === ASSOCIATION_KEY);
  const cited = only(
    documents.filter((document) => document.key === line.document),
    `documents ${line.document}`,
  );
  const section = only(
    cited.sections.filter((one) => one.number === line.section),
    `sections ${line.section} of ${line.document}`,
  );
  const replaced = documents.some(
    (document) =>
      document.amends === cited.key &&
      document.sections.some((one) => one.number === line.section),
  );
  if (replaced) {
    throw new Error(`an amendment replaces section ${line.section}`);
  }
  return {
    kind,
    documentTitle: cited.title,
    number: section.number,
    heading: section.heading,
    body: section.body,
    pickupWeekday: line.pickup_weekday,
  };
}

/** The association, as a letter names it and its homes. */
export function association(): {
  name: string;
  city: string;
  postalCode: string;
} {
  const found = only(
    world().associations.filter((one) => one.key === ASSOCIATION_KEY),
    `associations ${ASSOCIATION_KEY}`,
  );
  return {
    name: found.name,
    city: found.city,
    postalCode: found.postal_code,
  };
}

/** The management company's name, as `world.json` gives it. */
export function companyName(): string {
  return world().company.name;
}

/** The email address of the manager the world assigns the association. */
export function managerEmail(): string {
  const held = world();
  const assigned = only(
    held.staff_assignments.filter((one) => one.association === ASSOCIATION_KEY),
    `staff assigned to ${ASSOCIATION_KEY}`,
  );
  const member = only(
    held.staff.filter((one) => one.key === assigned.staff),
    `staff members ${assigned.staff}`,
  );
  if (member.role !== "manager") {
    throw new Error(`${member.key} is a ${member.role}, not a manager`);
  }
  return member.email;
}

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** A day as a letter writes it: "2025-03-10" is "March 10, 2025". The
 * calendar is the helper's own. */
export function dayOfALetter(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${MONTHS[Number(month) - 1]} ${Number(date)}, ${year}`;
}

/** A day in words, as the pages write it: "2025-03-10" is "Mar 10, 2025". */
export function dayInWords(day: string): string {
  const [year = "", month = "", date = ""] = day.split("-");
  return `${(MONTHS[Number(month) - 1] ?? "").slice(0, 3)} ${Number(date)}, ${year}`;
}

const WEEKDAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

/** A weekday in words by the number a rule line stores, 0 for Monday. */
export function weekdayInWords(weekday: number): string {
  return WEEKDAYS[weekday] ?? "";
}

/** The weekday of a day written YYYY-MM-DD, in words. The calendar is the
 * helper's own: the pages' is not used. */
export function weekdayOf(day: string): string {
  const [year = 0, month = 1, date = 1] = day.split("-").map(Number);
  // A calendar object counts Sunday as 0; the rule lines count Monday so.
  const sundayFirst = new Date(Date.UTC(year, month - 1, date)).getUTCDay();
  return weekdayInWords((sundayFirst + 6) % 7);
}

// --- What the agent that reads the photographs left -------------------------
//
// docs/specs/m4-7-2-photograph-reading.md, "What `make check` and the demo
// run": `scripts/check_photograph_readings.sh` has the Inspection agent
// read round 2 with a stand-in for the model, after `inspections.spec.ts`
// has changed its four homes. What follows says what that leaves and which
// of it `e2e-inspections/photograph-reading.spec.ts` changes, from the
// world's files and from the rows that first file changed, and from
// nothing the product answers.

/** A finding the agent proposed on a home's photograph of round 2. */
export type ProposedFindingOfFile = {
  home: Home;
  kind: RuleKind;
  /** The home's violation of the kind that is not closed when the agent
   * reads, where it has one: the condition is still there, and an
   * approved finding is added to that violation. Null where the condition
   * is new: an approved finding opens a violation. */
  open: HomeWithViolation | null;
};

/** What the agent's reading of round 2 leaves, each list by its home's
 * label, and the two of proposals by the home's label and then the kind
 * in the product's order. */
export type ReadingsLeft = {
  /** The day of the round that was read: the later of the file's two. */
  walkedOn: string;
  /** How many photographs the file holds for that round. */
  photographs: number;
  /** The homes whose photograph of the round held a finding when the
   * agent read, which it passes over: the file's, and the two that
   * `inspections.spec.ts` recorded a finding on. */
  passedOver: Home[];
  /** The homes whose photograph it read and found nothing on. */
  nothingFound: Home[];
  /** The homes whose picture is covered: handed to a person. */
  covered: Home[];
  /** The homes whose picture shows a number that is not the home's, with
   * the digits it shows: handed to a person. */
  otherNumber: { home: Home; shown: string }[];
  /** The findings it proposed, one for each condition a picture it read
   * shows. */
  findings: ProposedFindingOfFile[];
  /** The closings it proposed: the violations of round 1 that are not
   * closed and whose kind the home's picture of round 2 does not show. */
  closings: HomeWithViolation[];
};

/** Whether two numbers are one, as whole numbers: "0616" is "616". A text
 * that is not digits alone is no number. */
function sameNumber(one: string, other: string): boolean {
  const whole = (text: string) =>
    /^[0-9]+$/.test(text) ? text.replace(/^0+(?=[0-9])/, "") : null;
  const left = whole(one);
  return left !== null && left === whole(other);
}

/**
 * What the agent's stand-in leaves of round 2, by this file's own reading
 * of the scenes, on the rows as `inspections.spec.ts` left them. In the
 * order a reading is decided: a photograph that holds a finding is passed
 * over; a covered picture goes to a person; a picture whose number is not
 * the home's, as whole numbers, goes to a person; and otherwise a finding
 * is proposed for each condition the picture shows, or nothing is found.
 * A closing is proposed for a violation of round 1 that is not closed and
 * whose kind a picture that was read does not show.
 *
 * The helper fails on what it has no words for: a picture in the dark or
 * with no number, a covered picture with another home's number, and a
 * round walked on the day the containers are collected or the day before.
 */
export function readingsLeft(): ReadingsLeft {
  const held = read();
  const chosen = chooseRows();
  const round = held.rounds[1];
  const pickup =
    held.rules.find((rule) => rule.kind === "trash_containers")
      ?.pickup_weekday ?? null;
  const walked = WEEKDAYS.indexOf(weekdayOf(round.walked_on));
  if (pickup !== null && (walked === pickup || (walked + 1) % 7 === pickup)) {
    throw new Error(
      `round 2 was walked on a ${weekdayOf(round.walked_on)}, the pickup day or the day before it`,
    );
  }
  // The photographs of round 2 that hold a finding when the agent reads:
  // the file's, and the two `inspections.spec.ts` recorded a finding on.
  const recordedSince = new Set([
    chosen.newLawn.key,
    chosen.stillThere.home.key,
  ]);
  // The violations of round 1 that are not closed by then: not closed by
  // the file, and not the one of the home `putRight`, which has the one
  // and which `inspections.spec.ts` closed.
  const closedByFile = new Set(held.closings.map((line) => line.violation));
  const openOf = (home: Walked): FindingLine[] =>
    home.home.key === chosen.putRight.home.key
      ? []
      : home.firstFindings.filter(
          (finding) => !closedByFile.has(finding.violation),
        );

  const left: ReadingsLeft = {
    walkedOn: round.walked_on,
    photographs: held.walked.length,
    passedOver: [],
    nothingFound: [],
    covered: [],
    otherNumber: [],
    findings: [],
    closings: [],
  };
  for (const home of held.walked) {
    if (home.secondFindings.length > 0 || recordedSince.has(home.home.key)) {
      left.passedOver.push(home.home);
      continue;
    }
    const scene = home.second.scene;
    if (scene.light === "dark" || scene.number === "") {
      throw new Error(
        `${home.home.key} is in the dark or shows no number in round 2`,
      );
    }
    const own = sameNumber(scene.number, houseNumber(home.home.street));
    if (scene.covered) {
      if (!own) {
        throw new Error(
          `${home.home.key} is covered and shows another home's number`,
        );
      }
      left.covered.push(home.home);
      continue;
    }
    if (!own) {
      left.otherNumber.push({ home: home.home, shown: scene.number });
      continue;
    }
    const shown = conditionsOf(scene);
    const open = openOf(home);
    if (shown.length === 0) {
      left.nothingFound.push(home.home);
    }
    for (const kind of shown) {
      const still = open.find((finding) => finding.kind === kind);
      left.findings.push({
        home: home.home,
        kind,
        open: still === undefined ? null : withViolation(held, home, still),
      });
    }
    for (const kind of KINDS) {
      const gone = open.find((finding) => finding.kind === kind);
      if (gone !== undefined && !shown.includes(kind)) {
        left.closings.push(withViolation(held, home, gone));
      }
    }
  }
  return left;
}

/** The rows the browser file of the readings changes. */
export type ReadingRows = {
  /** The proposed finding it approves: on a new condition. */
  approvedFinding: ProposedFindingOfFile;
  /** The proposed finding it rejects: on a condition that is still there,
   * with the home's violation of that kind. */
  rejectedFinding: { home: Home; kind: RuleKind; open: HomeWithViolation };
  /** The home whose covered picture it marks as looked at. */
  lookedAt: Home;
  /** The proposed closing it approves. */
  approvedClosing: HomeWithViolation;
  /** The proposed closing whose approval is refused once the file has
   * recorded a finding of its kind on the home's photograph of round 2,
   * and which it then rejects. */
  refusedClosing: HomeWithViolation;
};

/** The five rows `e2e-inspections/photograph-reading.spec.ts` changes,
 * each the first of its kind: by its home's label, and the closings by
 * their home's label and then their kind. */
export function chooseReadingRows(): ReadingRows {
  const left = readingsLeft();
  const approvedFinding = left.findings.find(
    (finding) => finding.open === null,
  );
  const rejected = left.findings.find((finding) => finding.open !== null);
  const [lookedAt] = left.covered;
  const [approvedClosing, refusedClosing] = left.closings;
  if (
    approvedFinding === undefined ||
    rejected === undefined ||
    rejected.open === null ||
    lookedAt === undefined ||
    approvedClosing === undefined ||
    refusedClosing === undefined
  ) {
    throw new Error("the agent's reading leaves no row of one of the five");
  }
  // Each of the two photographs holds the one proposal: once it is
  // decided nothing waits on the photograph.
  for (const decided of [approvedFinding, rejected]) {
    const onIt = left.findings.filter(
      (finding) => finding.home.key === decided.home.key,
    );
    if (onIt.length !== 1) {
      throw new Error(`${decided.home.key} holds ${onIt.length} proposals`);
    }
  }
  // The photograph the second closing names was read with nothing found:
  // a finding of the violation's kind can be recorded on it by hand.
  if (!left.nothingFound.some((home) => home.key === refusedClosing.home.key)) {
    throw new Error(
      `${refusedClosing.home.key} was not read with nothing found in round 2`,
    );
  }
  return {
    approvedFinding,
    rejectedFinding: {
      home: rejected.home,
      kind: rejected.kind,
      open: rejected.open,
    },
    lookedAt,
    approvedClosing,
    refusedClosing,
  };
}

/**
 * What the browser file of the readings leaves waiting, for a file that
 * reads this page after it: the proposed findings it did not decide, the
 * proposed closings it did not decide, and the homes whose photograph of
 * round 2 still needs a person, each list in the order of `readingsLeft`.
 */
export function leftWaiting(): {
  findings: ProposedFindingOfFile[];
  closings: HomeWithViolation[];
  needPerson: Home[];
} {
  const left = readingsLeft();
  const changed = chooseReadingRows();
  const decided = [
    changed.approvedFinding.home.key,
    changed.rejectedFinding.home.key,
  ];
  return {
    findings: left.findings.filter(
      (finding) => !decided.includes(finding.home.key),
    ),
    closings: left.closings.slice(2),
    needPerson: [
      ...left.covered.filter((home) => home.key !== changed.lookedAt.key),
      ...left.otherNumber.map((one) => one.home),
    ].sort((one, other) => byText(one.label, other.label)),
  };
}

// --- The world's second files: three more kinds and one more round ----------
//
// docs/specs/m4-7-3-three-more-kinds.md, "The world's second files" and
// "What `make check` and the demo run": `scripts/check_more_kinds.sh` loads
// `documents-2.jsonl` and `inspections-2.jsonl` and has the Inspection
// agent read the one round of the second file with a stand-in for the
// model, after the browser files named above have run. What follows says
// what that leaves and which of it `e2e-kinds/three-more-kinds.spec.ts`
// changes, from the world's files and from nothing the product answers.

/** A scene of the second drawing: what a scene of the first holds, and
 * the three values the second adds. */
type UpkeepScene = Scene & {
  drawing: number;
  paving: string;
  siding: string;
  mailbox: string;
};

type UpkeepRuleLine = Omit<RuleLine, "kind"> & { kind: UpkeepKind };
type UpkeepPhotographLine = Omit<PhotographLine, "scene"> & {
  scene: UpkeepScene;
};
type UpkeepLine = UpkeepRuleLine | RoundLine | UpkeepPhotographLine;

function upkeepLines(): UpkeepLine[] {
  return readFileSync(`${WORLD_DIR}/inspections-2.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as UpkeepLine);
}

/** The kinds a scene of the second drawing shows a condition of, in the
 * product's order, by this file's own reading: what `conditionsOf` reads
 * of the first three kinds, and then weeds through the paving, mildew on
 * the wall and a mailbox that does not stand upright. A lawn left to grow
 * is the lawn's and never weeds, and weeds in the paving beside a kept
 * lawn are weeds alone: the world's texts do not settle whether they
 * break the lawn's rule as well, and the stand-in never names what they
 * leave open. */
function upkeepConditionsOf(scene: UpkeepScene): AnyKind[] {
  const shown: AnyKind[] = [...conditionsOf(scene)];
  if (scene.paving !== "clear") {
    shown.push("weeds");
  }
  if (scene.siding !== "clean") {
    shown.push("mildew");
  }
  if (scene.mailbox !== "upright") {
    shown.push("mailbox");
  }
  return shown;
}

/** A rule line of the association as a page shows it, of any of the six
 * kinds. */
export type RuleInForce = Omit<RuleOfFile, "kind"> & { kind: AnyKind };

/** The rule line the second file holds for a new kind, with its section's
 * words from `documents-2.jsonl`: the standards of upkeep, which amend
 * nothing and which nothing amends. The helper fails where the standards
 * are an amendment, or where the first file's documents hold an amendment
 * of them. */
export function upkeepRuleOf(kind: UpkeepKind): RuleInForce {
  const line = only(
    upkeepLines().filter(
      (one): one is UpkeepRuleLine =>
        one.type === "rule" &&
        one.association === ASSOCIATION_KEY &&
        one.kind === kind,
    ),
    `rule lines of ${kind} in the second file`,
  );
  const documentsOf = (name: string) =>
    readFileSync(`${WORLD_DIR}/${name}`, "utf8")
      .split("\n")
      .filter((text) => text !== "")
      .map((text) => JSON.parse(text) as DocumentLine)
      .filter((document) => document.association === ASSOCIATION_KEY);
  const cited = only(
    documentsOf("documents-2.jsonl").filter(
      (document) => document.key === line.document,
    ),
    `documents ${line.document}`,
  );
  const amended = documentsOf("documents.jsonl").some(
    (document) => document.amends === cited.key,
  );
  if (cited.amends !== null || amended) {
    throw new Error(`${cited.key} amends a document or is amended`);
  }
  const section = only(
    cited.sections.filter((one) => one.number === line.section),
    `sections ${line.section} of ${line.document}`,
  );
  return {
    kind,
    documentTitle: cited.title,
    number: section.number,
    heading: section.heading,
    body: section.body,
    pickupWeekday: line.pickup_weekday,
  };
}

/** The rule line that stands for a kind once both files are loaded: the
 * first file's for its three kinds, and the second file's for the three
 * it adds. */
export function ruleInForce(kind: AnyKind): RuleInForce {
  const added = UPKEEP_KINDS.find((one) => one === kind);
  if (added !== undefined) {
    return upkeepRuleOf(added);
  }
  return ruleOf(
    only(
      KINDS.filter((one) => one === kind),
      `kinds ${kind}`,
    ),
  );
}

/** A finding the agent proposed on a home's photograph of the second
 * file's round. No home of that round has a violation, so an approved
 * one opens a violation. */
export type ProposedOnUpkeepRound = { home: Home; kind: AnyKind };

/** What the agent's reading of the second file's round leaves, each list
 * by its home's label, and the findings by the home's label and then the
 * kind in the product's order. */
export type UpkeepRound = {
  key: string;
  /** The day the round was walked. */
  walkedOn: string;
  /** How many photographs the file holds for the round, one for a home. */
  photographs: number;
  /** The homes whose photograph it read and found nothing on. */
  nothingFound: Home[];
  /** The homes whose picture is covered: handed to a person. */
  covered: Home[];
  /** The findings it proposed, one for each condition a picture it read
   * shows. */
  findings: ProposedOnUpkeepRound[];
};

/**
 * What the agent's stand-in leaves of the second file's round, by this
 * file's own reading of the scenes, with the six rule lines in force. In
 * the order a reading is decided: a covered picture goes to a person; and
 * otherwise a finding is proposed for each condition the picture shows,
 * or nothing is found. No closing is proposed: no home of the round has a
 * violation.
 *
 * The helper fails on what it has no words for: a scene that is not of
 * the second drawing, a picture in the dark, a number that is not the
 * home's, weeds beside a car across the walk, which the world never
 * draws, a home of the first file's two rounds, a home with two
 * photographs, and a round walked on the day the containers are collected
 * or the day before.
 */
export function upkeepRound(): UpkeepRound {
  const all = upkeepLines();
  const round = only(
    all.filter(
      (line): line is RoundLine =>
        line.type === "round" && line.association === ASSOCIATION_KEY,
    ),
    "rounds of the second file",
  );
  const first = read();
  const pickup =
    first.rules.find((rule) => rule.kind === "trash_containers")
      ?.pickup_weekday ?? null;
  const walked = WEEKDAYS.indexOf(weekdayOf(round.walked_on));
  if (pickup !== null && (walked === pickup || (walked + 1) % 7 === pickup)) {
    throw new Error(
      `the second file's round was walked on a ${weekdayOf(round.walked_on)}, the pickup day or the day before it`,
    );
  }
  const homes = new Map(
    world()
      .units.filter((unit) => unit.association === ASSOCIATION_KEY)
      .map((unit) => [
        unit.key,
        { key: unit.key, label: unit.label, street: unit.street },
      ]),
  );
  const earlier = new Set(first.walked.map((home) => home.home.key));
  const photographs = all.filter(
    (line): line is UpkeepPhotographLine =>
      line.type === "photograph" && line.round === round.key,
  );
  if (
    new Set(photographs.map((line) => line.unit)).size !== photographs.length
  ) {
    throw new Error("a home holds two photographs of the second file's round");
  }
  const taken = photographs
    .map((line) => {
      const home = homes.get(line.unit);
      if (home === undefined) {
        throw new Error(`${line.unit} is no home of ${ASSOCIATION_KEY}`);
      }
      if (earlier.has(home.key)) {
        throw new Error(`${home.key} is a home of the first file's rounds`);
      }
      return { home, scene: line.scene };
    })
    .sort((left, right) => byText(left.home.label, right.home.label));

  const left: UpkeepRound = {
    key: round.key,
    walkedOn: round.walked_on,
    photographs: taken.length,
    nothingFound: [],
    covered: [],
    findings: [],
  };
  for (const { home, scene } of taken) {
    if (scene.drawing !== 2 || scene.light === "dark") {
      throw new Error(`${home.key} is not of the second drawing, or is dark`);
    }
    if (!sameNumber(scene.number, houseNumber(home.street))) {
      throw new Error(`${home.key} shows a number that is not its own`);
    }
    if (scene.covered) {
      left.covered.push(home);
      continue;
    }
    const shown = upkeepConditionsOf(scene);
    if (shown.includes("weeds") && scene.vehicles.includes("car_across_walk")) {
      throw new Error(`${home.key} shows weeds beside a car across the walk`);
    }
    if (shown.length === 0) {
      left.nothingFound.push(home);
    }
    for (const kind of shown) {
      left.findings.push({ home, kind });
    }
  }
  return left;
}

/** The rows the browser file of the three more kinds changes, and the one
 * it reads and leaves. */
export type UpkeepRows = {
  /** For each new kind, the home whose proposed finding of that kind it
   * approves: the photograph holds that one proposal and no other. */
  approved: Record<UpkeepKind, Home>;
  /** The home whose photograph holds two proposed findings, with their
   * kinds in the product's order. It is read and not changed. */
  both: { home: Home; kinds: AnyKind[] };
};

/** The three rows `e2e-kinds/three-more-kinds.spec.ts` changes, each the
 * first by its home's label of the photographs that hold one proposed
 * finding, of its kind, and no other; and the one photograph of the round
 * that holds two, of mildew and of the mailbox, which it leaves. */
export function chooseUpkeepRows(): UpkeepRows {
  const { findings } = upkeepRound();
  const onIt = (home: Home) =>
    findings.filter((one) => one.home.key === home.key);
  const firstOf = (kind: UpkeepKind): Home => {
    const found = findings.find(
      (one) => one.kind === kind && onIt(one.home).length === 1,
    );
    if (found === undefined) {
      throw new Error(
        `no photograph holds a proposed finding of ${kind} alone`,
      );
    }
    return found.home;
  };
  const several = findings
    .map((one) => one.home)
    .filter(
      (home, place, all) =>
        onIt(home).length > 1 &&
        all.findIndex((one) => one.key === home.key) === place,
    );
  const both = only(several, "homes with several proposed findings");
  const kinds = onIt(both).map((one) => one.kind);
  if (kinds.join(" ") !== "mildew mailbox") {
    throw new Error(`${both.key} holds proposals of "${kinds.join(" ")}"`);
  }
  return {
    approved: {
      weeds: firstOf("weeds"),
      mildew: firstOf("mildew"),
      mailbox: firstOf("mailbox"),
    },
    both: { home: both, kinds },
  };
}

/**
 * What the browser file of the three more kinds leaves waiting on the
 * second file's round, for a file that reads this page after it: the
 * proposed findings it did not decide, in the order of `upkeepRound`, and
 * the homes whose photograph still needs a person.
 */
export function upkeepLeftWaiting(): {
  findings: ProposedOnUpkeepRound[];
  needPerson: Home[];
} {
  const round = upkeepRound();
  const decided = Object.values(chooseUpkeepRows().approved).map(
    (home) => home.key,
  );
  return {
    findings: round.findings.filter(
      (finding) => !decided.includes(finding.home.key),
    ),
    needPerson: round.covered,
  };
}

// --- A violation that is followed -------------------------------------------
//
// docs/specs/s3-a-violation-followed.md, "The gate": after the browser
// files named above and the one of the agent that drafts replies have
// run, `scripts/check_violation_follow.sh` runs a worker that follows the
// violations of the loaded world. It leaves a proposed notice, waiting,
// for each violation whose condition was recorded again on a round walked
// after its notice's day to put it right, with no later round of its
// home. A fourth browser file then changes a row of the inspections:
// `e2e-violations/proposed-notice.spec.ts`. What follows names that row,
// from the world's files and from nothing the product answers.

/** The violation the violations' own browser file changes, as the world's
 * file has it. */
export type FollowedViolation = {
  home: Home;
  kind: RuleKind;
  /** Its two sightings, the earlier first: the day the round was walked,
   * and what the world's company wrote of it. */
  sightings: [
    { walkedOn: string; observation: string },
    { walkedOn: string; observation: string },
  ];
  /** The two days of its first notice, the one notice the file gives it. */
  firstNotice: { noticeDate: string; cureBy: string };
};

/**
 * The one row `e2e-violations/proposed-notice.spec.ts` changes: the
 * violation the world's file records again in its second round and gives
 * no second notice. The file holds exactly one, and for seed 1 it is the
 * one the spec names, the violation of vehicles of the home `0032`: the
 * helper fails where it is another. It has a sighting in each of the two
 * rounds and the world's first notice, whose day to put it right had
 * passed when the second round was walked; the file leaves it open; and
 * no browser file before this one changes a row of its home, so a page
 * shows both sightings as the file has them.
 *
 * That browser file approves the notice the worker proposed for it: the
 * violation gains notice 2, and its proposal no longer waits. Nothing
 * can change that back.
 *
 * It leaves every other row alone: it records no finding, no photograph
 * and no closing, makes no other notice and decides no other proposal.
 * The script proposes a notice as well for a violation an earlier
 * browser file added a sighting of the second round to: this file opens
 * none of those, and what was proposed for them still waits after it. A
 * browser file that reads this page after it reads those, and a file
 * that decides one of them names it here (inspection rule 16).
 */
export function followedViolation(): FollowedViolation {
  const held = read();
  const [earlier, later] = held.rounds;
  const noticesOf = (violation: string) =>
    held.notices.filter((line) => line.violation === violation);
  // Recorded again: a finding of round 2 that names the violation a
  // finding of round 1 on the same home opened. And no second notice.
  const again = held.walked.flatMap((home) =>
    home.secondFindings.flatMap((second) =>
      home.firstFindings
        .filter((first) => first.violation === second.violation)
        .map((first) => ({ home: home.home, first, second })),
    ),
  );
  const { home, first, second } = only(
    again.filter(
      (one) => !noticesOf(one.second.violation).some((line) => line.number > 1),
    ),
    "violations recorded again in round 2 with no second notice",
  );
  const notice = only(
    noticesOf(second.violation),
    `notices of ${second.violation}`,
  );
  if (home.label !== "0032" || first.kind !== "vehicles") {
    throw new Error(
      `the violation recorded again with no second notice is ${second.violation}, not the one the spec names`,
    );
  }
  if (
    second.kind !== first.kind ||
    notice.number !== 1 ||
    later.walked_on <= notice.cure_by ||
    held.closings.some((line) => line.violation === second.violation)
  ) {
    throw new Error(
      `${second.violation} is not open with one notice whose day had passed in round 2`,
    );
  }
  // No browser file before this one changes a row of the home.
  const rows = chooseRows();
  const readings = chooseReadingRows();
  const changed = [
    rows.newLawn.key,
    rows.stillThere.home.key,
    rows.putRight.home.key,
    rows.clean.home.key,
    readings.approvedFinding.home.key,
    readings.rejectedFinding.home.key,
    readings.lookedAt.key,
    readings.approvedClosing.home.key,
    readings.refusedClosing.home.key,
  ];
  if (changed.includes(home.key)) {
    throw new Error(`an earlier browser file changes a row of ${home.key}`);
  }
  return {
    home,
    kind: first.kind,
    sightings: [
      { walkedOn: earlier.walked_on, observation: first.observation },
      { walkedOn: later.walked_on, observation: second.observation },
    ],
    firstNotice: { noticeDate: notice.notice_date, cureBy: notice.cure_by },
  };
}
