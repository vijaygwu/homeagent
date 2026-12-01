// Which rows of the world's inspections the browser file changes, and
// what the world's file says of the two rounds
// (docs/specs/m4-7-1-inspections.md, "What the browser file leaves" and
// acceptance criterion 23). Everything here is worked out from the files
// the world was written and loaded from, which the `e2e` service sees at
// /repo, and from nothing the product answers: `inspections.jsonl`,
// `world.json` and `documents.jsonl`.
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
// What a scene shows is read here by this file's own rule, written out
// again on purpose: an overgrown lawn, containers anywhere, and a vehicle
// that is no car on the driveway. The rule is held to the file itself:
// the world's company recorded a finding for every condition of round 1
// and for no home that shows none, and the helper fails where its reading
// of the scenes and the file's findings of round 1 differ.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";

/** The three kinds of rule, as stored, in the product's order. */
export type RuleKind = "lawn" | "trash_containers" | "vehicles";

const KINDS: readonly RuleKind[] = ["lawn", "trash_containers", "vehicles"];

type Scene = {
  lawn: string;
  containers: string;
  vehicles: string[];
  covered: boolean;
  number: string;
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
