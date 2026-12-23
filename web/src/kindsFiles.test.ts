// Where the browser file of the three more kinds stands, read from the
// files themselves (docs/specs/m4-7-3-three-more-kinds.md, "What `make
// check` and the demo run" and "The pages and the browser file"): the
// browser files under `web/e2e/`, the close desk's own, the Inspection
// agent's own and the owners' emails' own meet the three rule lines and
// the two rounds the world's first file gives its first association, with
// no rule line of a new kind and no round of the second file. So the file
// that reads that round and approves its proposals must never be among
// them. It runs alone, after the script that loads the world's second
// files and has the agent read their round, and before the inbox's own
// file, which stays the last but the checks of the agent's bills' and the onboarding's and opens no inspection.
import { expect, test } from "vitest";

/**
 * The files of the repository, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the close desk's test describes its own. Vitest runs in `web/`.
 */
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string): string[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
const WEB = node.process.cwd();

function read(path: string): string {
  return files.readFileSync(`${WEB}/${path}`, "utf8");
}

/** A file without its comments. */
function code(path: string): string {
  return read(path)
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*(\/\/|#).*$/gm, "");
}

// What a browser file would have to hold to need what this piece's script
// leaves: the name of one of the world's second files; the day of their
// round; a new kind, as stored or by its name on a page, written as a
// text of its own or as a key; a name the helper of the rows gives its
// reading of that round; or the folder of this piece's browser file. A
// sentence that holds the word "weeds" among others is none of these: two
// of the earlier files type one.
const NEEDS =
  /inspections-2\.jsonl|documents-2\.jsonl|2025-05-12|["'`](?:[Ww]eeds|[Mm]ildew|[Mm]ailbox)["'`]|\b(?:weeds|mildew|mailbox):|[Uu]pkeep(?:Round|Rows|RuleOf|LeftWaiting|Kind)|UPKEEP_KINDS|e2e-kinds/;

// An import from the folder of this piece's browser file.
const IMPORTS = /from\s+["'][^"']*e2e-kinds/;

// The folders of the browser files that are not this piece's: the first
// run's, and the four that run alone.
const OTHERS = [
  "e2e",
  "e2e-close",
  "e2e-inspections",
  "e2e-owner-emails",
  "e2e-inbox",
];

// The helper that names the rows a browser file of the inspections
// changes. It names this piece's file and reads the world's second
// files, as inspection rule 16 asks, and presses nothing.
const ROWS = "e2e/inspections-rows.ts";

const OWN = "e2e-kinds/three-more-kinds.spec.ts";

// The script of this piece, and the runs of this piece's browser file, of
// the owners' emails' own before it, of the agent's that drafts replies
// after it, with its script, which follow this one since
// docs/specs/m4-2-2-owner-reply-agent.md, and of the inbox's own, the
// last, as `make check` writes them.
const SCRIPT = "scripts/check_more_kinds.sh";
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.kinds.config.ts";
const OWNER_EMAILS_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-emails.config.ts";
const REPLIES_SCRIPT = "scripts/check_owner_reply_drafts.sh";
const REPLIES_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-replies.config.ts";
// The browser run of the insurance a vendor must carry
// (docs/specs/v3-insurance-required.md), directly before the inbox's.
const INSURANCE_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.insurance.config.ts";
const INBOX_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inbox.config.ts";
// The run of the questions owners ask in the portal, which stands before
// the inbox's since docs/specs/m4-3-homeowner-assistant.md, and the run of
// the invoices vendors send, which stands between the two since
// docs/specs/m3-6-a-vendor-sends-an-invoice.md.
const QUESTIONS_SCRIPT = "scripts/check_owner_questions.sh";
const QUESTIONS_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-questions.config.ts";
const SUBMISSIONS_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.vendor-submissions.config.ts";
const ARCHITECTURAL_SCRIPT = "scripts/check_architectural_requests.sh";
const ARCHITECTURAL_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.architectural-requests.config.ts";

// The script and the run of a violation that is followed, which stand
// between the run of the agent that drafts replies and the inbox's since
// docs/specs/s3-a-violation-followed.md.
const FOLLOW_SCRIPT = "scripts/check_violation_follow.sh";
const FOLLOW_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.violations.config.ts";

// The four photographs the file writes, numbered after the last of the
// other browser files, which is the look's `111`.
const PHOTOGRAPHS = [
  "112-rules-six-kinds",
  "113-round-of-may",
  "114-photograph-two-proposed-findings",
  "115-notice-about-mildew",
];

// protects=the browser files that were there meet the inspections they have always met, with three rule lines, two rounds of the world and no line of a new kind: the first run of `make check` reads `web/e2e/`, where no file but the helper of the rows names one of the world's second files, the day of their round, a new kind or the helper's reading of that round, nor does the close desk's file, the Inspection agent's, the owners' emails' or the inbox's, which runs after this piece's and opens no inspection; no browser file imports from this piece's folder; and this piece's own file runs alone, by the sixth config, which changes the folder and nothing else, directly after the script that loads the world's second files, which stands directly after the owners' emails' run, and directly before the script and the browser run of the agent that drafts replies, with the inbox's run the last;
// fails_when=this piece's browser file is put under `web/e2e/`; a file of `web/e2e/` but the helper of the rows, or a file of `web/e2e-close/`, `web/e2e-inspections/`, `web/e2e-owner-emails/` or `web/e2e-inbox/`, names `inspections-2.jsonl`, `documents-2.jsonl`, the day 2025-05-12, a new kind as a text of its own or as a key, a name of the helper's reading of the second file's round, or this folder; a file of one of the five folders imports from this folder; the helper does not name this piece's file, names this folder outside a comment, or does not read the two second files; the folder `web/e2e-kinds/` holds another file or none; the file there no longer reads the round by the helper, decides a proposal or makes a notice; `playwright.kinds.config.ts` sets anything but `testDir` or does not take the first config's settings; `web/` holds another number of Playwright configurations than fourteen, or `make check` does not run each of them exactly once; `make check` does not end with the twenty-six lines written here, runs the browser another number of times than fourteen, runs the script or this file twice, or runs this file anywhere but fifth of the fourteen, directly after `scripts/check_more_kinds.sh`, which stands directly after the owners' emails' run, and directly before `scripts/check_owner_reply_drafts.sh`, whose own browser run stands directly before `scripts/check_violation_follow.sh`, whose own browser run stands directly before the run of the owners' questions, which stands directly before the run of the vendors' invoices, which stands directly before `scripts/check_architectural_requests.sh`, whose own browser run stands directly before the run of the insurance a vendor must carry, which stands directly before the inbox's run, with `scripts/check_return_by.sh` the last line but the two of the checks of the agent's bills and the onboarding's two;
// no_claim=the files are read as text, with their comments: a press written another way would not be seen, as a file that came to the round of the second file by the rounds' table and its first row, and named no kind. A later file that reads the six cards of the Rules view by the names of the new kinds, where they hold no rule, would be named here as the helper is. That Playwright then runs what the files say is `make check`'s own run, whose counts the progress file records.
test("the browser file of the three more kinds stands outside the first run, and runs alone, after its script and before the inbox's", () => {
  // The first run reads `e2e`, and nothing there is this piece's file.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /kinds/i.test(name))).toEqual([]);
  // No file of the five folders imports from this piece's, and none but
  // the helper of the rows holds what needs this piece's script.
  for (const folder of OTHERS) {
    const held = files.readdirSync(`${WEB}/${folder}`);
    expect(held.length, folder).toBeGreaterThan(0);
    for (const name of held) {
      const text = read(`${folder}/${name}`);
      expect(text, `${folder}/${name}`).not.toMatch(IMPORTS);
      if (`${folder}/${name}` !== ROWS) {
        expect(text, `${folder}/${name}`).not.toMatch(NEEDS);
      }
    }
  }
  // The helper names the file that changes the rows it names, in its
  // comments alone, and reads the world's second files.
  expect(read(ROWS)).toContain(OWN);
  expect(code(ROWS)).not.toMatch(/e2e-kinds/);
  for (const file of ["inspections-2.jsonl", "documents-2.jsonl"]) {
    expect(code(ROWS), file).toContain(file);
  }

  // This piece's own folder holds its one file, which reads the round by
  // the helper, decides proposals and makes a notice.
  expect(files.readdirSync(`${WEB}/e2e-kinds`)).toEqual([
    "three-more-kinds.spec.ts",
  ]);
  const own = read(OWN);
  for (const held of [
    'from "../e2e/inspections-rows"',
    "upkeepRound",
    "chooseUpkeepRows",
    "upkeepRuleOf",
    ".inspection-proposal",
    "approve_proposal",
    "make_violation_notice",
    "Make a notice",
    "Notice 1 about mildew",
  ]) {
    expect(own, held).toContain(held);
  }

  // The sixth config is the first with another folder, and nothing else.
  const sixth = code("playwright.kinds.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(sixth).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-kinds" });',
  ]);

  // `make check`: the first run of the browser files, the close desk's
  // three lines, the script that has the Inspection agent read a round
  // and that agent's own browser run, the script that loads the owners'
  // emails and their own browser run, then this piece's script and this
  // file's run, then the script that has the Owner reply agent draft and
  // that agent's own browser run
  // (docs/specs/m4-2-2-owner-reply-agent.md), then the script that
  // follows the violations and the browser run of the proposed notice
  // (docs/specs/s3-a-violation-followed.md), then the run of the owners'
  // questions (docs/specs/m4-3-homeowner-assistant.md), then the run of the
  // vendors' invoices (docs/specs/m3-6-a-vendor-sends-an-invoice.md), then
  // the script that seeds two architectural requests and their run
  // (docs/specs/m2-3-architectural-requests.md), then the run
  // of the insurance a vendor must carry
  // (docs/specs/v3-insurance-required.md), then
  // the inbox's run and
  // the one script after it.
  const makefile = code("../Makefile");
  const target = /^check:\n((?:\t.*\n)+)/m.exec(makefile)?.[1] ?? "";
  const lines = target
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  expect(lines.slice(-26)).toEqual([
    "$(COMPOSE) --profile e2e run --rm e2e",
    "scripts/check_close_desk.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.close.config.ts",
    "scripts/check_close_desk_closed.sh",
    "scripts/check_photograph_readings.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inspections.config.ts",
    "scripts/check_owner_emails.sh",
    OWNER_EMAILS_RUN,
    SCRIPT,
    RUN,
    REPLIES_SCRIPT,
    REPLIES_RUN,
    FOLLOW_SCRIPT,
    FOLLOW_RUN,
    QUESTIONS_SCRIPT,
    QUESTIONS_RUN,
    SUBMISSIONS_RUN,
    ARCHITECTURAL_SCRIPT,
    ARCHITECTURAL_RUN,
    INSURANCE_RUN,
    INBOX_RUN,
    "scripts/check_return_by.sh",
    "scripts/check_invoice_checks.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.invoice-checks.config.ts",
    "scripts/check_onboarding.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.onboarding.config.ts",
  ]);
  // Fourteen runs of the browser in all, and this file's is the fifth:
  // directly after its script, which stands directly after the owners'
  // emails' run, and directly before the script of the agent that drafts
  // replies, whose own run stands directly before the script of a
  // violation that is followed, whose own run stands before the runs of the
  // owners' questions, of the vendors' invoices, of the architectural requests and then the inbox's,
  // which is the last but two of the fourteen.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(RUN)).toBe(4);
  expect(runs.at(-3)).toBe(INBOX_RUN);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  expect(lines.filter((line) => line === SCRIPT)).toHaveLength(1);
  const place = lines.indexOf(RUN);
  expect(lines[place - 1]).toBe(SCRIPT);
  expect(lines[place - 2]).toBe(OWNER_EMAILS_RUN);
  // What follows this run: the script of the agent that drafts replies,
  // where the inbox's run stood, then that agent's own run, then the
  // script and the run of a violation that is followed, then the runs of
  // the owners' questions and of the vendors' invoices, and then the
  // inbox's.
  expect(lines[place + 1]).toBe(REPLIES_SCRIPT);
  expect(lines[place + 2]).toBe(REPLIES_RUN);
  expect(lines[place + 3]).toBe(FOLLOW_SCRIPT);
  expect(lines[place + 4]).toBe(FOLLOW_RUN);
  expect(lines[place + 5]).toBe(QUESTIONS_SCRIPT);
  expect(lines[place + 6]).toBe(QUESTIONS_RUN);
  expect(lines[place + 7]).toBe(SUBMISSIONS_RUN);
  expect(lines[place + 8]).toBe(ARCHITECTURAL_SCRIPT);
  expect(lines[place + 9]).toBe(ARCHITECTURAL_RUN);
  expect(lines[place + 10]).toBe(INSURANCE_RUN);
  expect(lines[place + 11]).toBe(INBOX_RUN);
  expect(lines.at(-5)).toBe("scripts/check_return_by.sh");

  // Fourteen Playwright configurations, and each is run exactly once: the
  // first by the `e2e` service's own command, with no config named, and
  // each of the thirteen others by its name.
  const configs = files
    .readdirSync(WEB)
    .filter((name) => /^playwright(\.[a-z-]+)?\.config\.ts$/.test(name))
    .sort();
  expect(configs).toEqual([
    "playwright.architectural-requests.config.ts",
    "playwright.close.config.ts",
    "playwright.config.ts",
    "playwright.inbox.config.ts",
    "playwright.inspections.config.ts",
    "playwright.insurance.config.ts",
    "playwright.invoice-checks.config.ts",
    "playwright.kinds.config.ts",
    "playwright.onboarding.config.ts",
    "playwright.owner-emails.config.ts",
    "playwright.owner-questions.config.ts",
    "playwright.owner-replies.config.ts",
    "playwright.vendor-submissions.config.ts",
    "playwright.violations.config.ts",
  ]);
  expect(runs.filter((line) => !line.includes("--config"))).toHaveLength(1);
  for (const config of configs) {
    if (config !== "playwright.config.ts") {
      expect(
        runs.filter((line) => line.endsWith(` --config ${config}`)),
        config,
      ).toHaveLength(1);
    }
  }

  // The check sees what it looks for, and does not take a sentence that
  // holds the word for a kind.
  expect('linesOf("inspections-2.jsonl")').toMatch(NEEDS);
  expect('linesOf("documents-2.jsonl")').toMatch(NEEDS);
  expect('const MAY = "2025-05-12";').toMatch(NEEDS);
  expect('getByRole("region", { name: "Mildew", exact: true })').toMatch(NEEDS);
  expect('kind === "mailbox"').toMatch(NEEDS);
  expect('  weeds: "Weeds",').toMatch(NEEDS);
  expect("const round = upkeepRound();").toMatch(NEEDS);
  expect("chooseUpkeepRows().approved").toMatch(NEEDS);
  expect('from "../e2e-kinds/rows"').toMatch(NEEDS);
  expect('from "../e2e-kinds/rows"').toMatch(IMPORTS);
  expect(
    '  lawn: "Grass and weeds still stand above the door\'s sill.",',
  ).not.toMatch(NEEDS);
  expect('["lawn", "trash_containers", "vehicles"]').not.toMatch(NEEDS);
});

// protects=the four photographs of this piece are numbered after the last of the other browser files, `112` to `115`, in the order they are taken, and the file holds a run to that list, as the three files that photograph before it hold a run to their own: the Rules view with six kinds, the round of the second file as it opens, a photograph of the second drawing with its two proposed findings, and the letter of the notice, each taken in the zone of Los Angeles;
// fails_when=the file names another photograph than the four, in another order, or one of them twice; the four are not numbered 112, 113, 114 and 115; it no longer keeps the list of the four or the test that holds what a run took to that list; it no longer sets the zone of Los Angeles; no other browser file names a photograph numbered `111`; or another browser file, the helper of the rows among them, names a photograph numbered `112` to `115`;
// no_claim=the file is read as text: that a run then writes the four is the file's own last test, in `make check`; what a photograph shows is judged by eye. A photograph numbered `116` or above is a later piece's to hold.
test("the browser file of the three more kinds names its four photographs, numbered after the last of the other browser files", () => {
  const own = read(OWN);
  // Every name of a photograph the file writes out: a number, a hyphen
  // and words, in quotation marks.
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual(PHOTOGRAPHS);
  expect(PHOTOGRAPHS.map((name) => Number(name.split("-")[0]))).toEqual([
    112, 113, 114, 115,
  ]);
  // The list a run is held to, and the test that holds it.
  expect(own).toContain(
    "const NAMES = [THE_RULES, THE_ROUND, TWO_PROPOSED, THE_NOTICE];",
  );
  expect(own).toContain("const taken: string[] = [];");
  expect(own).toContain("taken.push(name);");
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  // A card of a rule and a pane show a time of day: the zone is Los
  // Angeles's.
  expect(own).toContain('timezoneId: "America/Los_Angeles"');

  // The other browser files name `111`, the last before this piece's
  // four, and none of them names one of the four numbers.
  const numbers: number[] = [];
  for (const folder of OTHERS) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      const text = read(`${folder}/${name}`);
      expect(text, `${folder}/${name}`).not.toMatch(/"11[2-5]-/);
      for (const found of text.matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g)) {
        numbers.push(Number(found[1]));
      }
    }
  }
  expect(numbers).toContain(111);
  // The check sees what it looks for.
  expect('const THE_RULES = "112-rules-six-kinds";').toMatch(/"11[2-5]-/);
  expect('"111-vendor-portal-access",').not.toMatch(/"11[2-5]-/);
});
