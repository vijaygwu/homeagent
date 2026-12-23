// Where the browser file of a violation that is followed stands, read
// from the files themselves (docs/specs/s3-a-violation-followed.md, "The
// gate" and acceptance criterion 18): the browser files under `web/e2e/`,
// the close desk's own, the Inspection agent's own, the owners' emails'
// own, three more kinds' own and the Owner reply agent's own meet a
// company in which no notice was proposed. So the file that reads a
// proposed notice and approves it must never be among them. It runs
// alone, directly after the script that runs a worker which follows the
// violations of the loaded world, and directly before the inbox's own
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

// The folder of this piece's browser file.
const FOLDER = /e2e-violations/;

// The element of a proposed notice, whose class no other page's element
// has: what a browser file would have to find to read or decide what this
// piece's script leaves.
const ELEMENT = /inspection-proposed-notice/;

// An import from the folder of this piece's browser file.
const IMPORTS = /from\s+["'][^"']*e2e-violations/;

// The folders of the browser files that are not this piece's: the first
// run's, the five that run alone before this piece's script, and the
// inbox's own, which runs after this piece's and opens no inspection.
const OTHERS = [
  "e2e",
  "e2e-close",
  "e2e-inspections",
  "e2e-owner-emails",
  "e2e-kinds",
  "e2e-owner-replies",
  "e2e-inbox",
];

// The helper that names the rows a browser file of the inspections
// changes. It names this piece's file, as inspection rule 16 asks, in its
// comments alone, and presses nothing.
const ROWS = "e2e/inspections-rows.ts";

const OWN = "e2e-violations/proposed-notice.spec.ts";

// The script of this piece, and the runs of this piece's browser file, of
// the Owner reply agent's own before it and of the inbox's own after it,
// as `make check` writes them.
const SCRIPT = "scripts/check_violation_follow.sh";
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.violations.config.ts";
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

// The one photograph the file writes, numbered after the last of the
// other browser files, which is the Owner reply agent's `118`.
const PHOTOGRAPHS = ["119-violation-proposed-notice"];

// protects=the browser files that were there meet the company they have always met, in which no notice was proposed: the first run of `make check` reads `web/e2e/`, where no file names the element of a proposed notice and none but the helper of the rows names this piece's folder, nor does the close desk's file, the Inspection agent's, the owners' emails', three more kinds', the Owner reply agent's or the inbox's, which runs after this piece's and opens no inspection; and this piece's own file runs alone, by the eighth config, which changes the folder and nothing else, directly after the script that runs a worker which follows the violations, which stands directly after the Owner reply agent's run, and directly before the run of the owners' questions, which stands directly before the run of the vendors' invoices, which stands directly before `scripts/check_architectural_requests.sh`, whose own browser run stands directly before the run of the insurance a vendor must carry, which stands directly before the inbox's run, which stays the last browser run but that of the checks of the agent's bills and the onboarding's, with `scripts/check_return_by.sh` the last line but the two of the checks of the agent's bills and the onboarding's two;
// fails_when=this piece's browser file is put under `web/e2e/`; a file of `web/e2e/`, `web/e2e-close/`, `web/e2e-inspections/`, `web/e2e-owner-emails/`, `web/e2e-kinds/`, `web/e2e-owner-replies/` or `web/e2e-inbox/` names the class `inspection-proposed-notice` or imports from this folder, or one of them but the helper of the rows names this folder; the helper does not name this piece's file, or names this folder outside a comment; the folder `web/e2e-violations/` holds another file or none; the file there no longer reads its row by the helper's `followedViolation`, finds the row of the list by that home's label and its kind together, holds that there is one such row, finds the proposed notice by its class inside the pane and by its heading, presses Approve or holds the one command that press sends, or its code takes the first, the last or the nth of what it finds; `playwright.violations.config.ts` sets anything but `testDir` or does not take the first config's settings; `web/` holds another number of Playwright configurations than fourteen, or `make check` does not run each of them exactly once; `make check` does not end with the twenty-six lines written here, runs the browser another number of times than fourteen, runs the script or this file twice, or runs this file anywhere but seventh of the fourteen, directly after `scripts/check_violation_follow.sh`, which stands directly after the Owner reply agent's run, and directly before the run of the owners' questions, which stands directly before the run of the vendors' invoices, which stands directly before `scripts/check_architectural_requests.sh`, whose own browser run stands directly before the run of the insurance a vendor must carry, which stands directly before the inbox's run, which is the last but two of the fourteen, with `scripts/check_return_by.sh` the last line but the two of the checks of the agent's bills and the onboarding's two;
// no_claim=the files are read as text: the press that approves is held as the lines of code that name and press it, and every other word with the file's comments, so that a command named in a comment alone would pass; a press written another way would not be seen, as a file that came to a violation's pane by the list and pressed the first button it found there. That Playwright then runs what the files say, and that the script leaves what the file reads, is `make check`'s own run, whose counts the progress file records.
test("the browser file of the proposed notice stands outside the first run, and runs alone, directly after its script and before the inbox's", () => {
  // The first run reads `e2e`, and nothing there is this piece's file.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /proposed-notice/i.test(name))).toEqual([]);
  // No file of the seven folders names the element of a proposed notice
  // or imports from this piece's folder, and none but the helper of the
  // rows names that folder.
  for (const folder of OTHERS) {
    const held = files.readdirSync(`${WEB}/${folder}`);
    expect(held.length, folder).toBeGreaterThan(0);
    for (const name of held) {
      const text = read(`${folder}/${name}`);
      expect(text, `${folder}/${name}`).not.toMatch(ELEMENT);
      expect(text, `${folder}/${name}`).not.toMatch(IMPORTS);
      if (`${folder}/${name}` !== ROWS) {
        expect(text, `${folder}/${name}`).not.toMatch(FOLDER);
      }
    }
  }
  // The helper names the file that changes the row it names, in its
  // comments alone.
  expect(read(ROWS)).toContain(OWN);
  expect(code(ROWS)).not.toMatch(FOLDER);
  expect(code(ROWS)).toContain("export function followedViolation()");

  // This piece's own folder holds its one file, which reads its row by
  // the helper, finds the proposed notice and approves it.
  expect(files.readdirSync(`${WEB}/e2e-violations`)).toEqual([
    "proposed-notice.spec.ts",
  ]);
  const own = read(OWN);
  for (const held of [
    'from "../e2e/inspections-rows"',
    "const followed = followedViolation();",
    // The row of the list is found by the home the helper names and its
    // kind together, and the proposed notice inside the opened pane.
    '.filter({ has: page.getByRole("link", { name: home.label, exact: true }) })',
    'has: page.getByRole("cell", { name: KIND_NAME[kind], exact: true }),',
    "await expect(row).toHaveCount(1);",
    'await row.getByRole("link", { name: home.label, exact: true }).click();',
    'const proposed = pane.locator(".inspection-proposed-notice");',
    'name: "Proposed notice",',
    // The press that approves, and the one command it sends, as the code
    // that names them: their words stand in the file's comments too,
    // where they would hold nothing.
    'const APPROVED = "POST /api/commands/approve_proposal 200";',
    'await proposed.getByRole("button", { name: "Approve", exact: true }).click();',
    "expect(sent).toEqual([APPROVED]);",
  ]) {
    expect(own, held).toContain(held);
  }
  // Nothing in the file is found by its place among others: several
  // violations hold a proposed notice when it runs, and it must not rest
  // on which of them stands first in a list.
  expect(code(OWN)).not.toMatch(/\.(?:first|last|nth)\(/);

  // The eighth config is the first with another folder, and nothing
  // else.
  const eighth = code("playwright.violations.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(eighth).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-violations" });',
  ]);

  // `make check`: the first run of the browser files, the close desk's
  // three lines, the script that has the Inspection agent read a round
  // and that agent's own browser run, the script that loads the owners'
  // emails and their own browser run, the script that loads the world's
  // second files and three more kinds' own browser run, the script that
  // has the Owner reply agent draft and that agent's own browser run,
  // then this piece's script and this file's run, then the run of the
  // owners' questions, then the run of the vendors' invoices, then the script that seeds two
  // architectural requests and their run, then the
  // inbox's run
  // and the one script after it.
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
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-emails.config.ts",
    "scripts/check_more_kinds.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.kinds.config.ts",
    "scripts/check_owner_reply_drafts.sh",
    REPLIES_RUN,
    SCRIPT,
    RUN,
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
  // Fourteen runs of the browser in all, and this file's is the seventh:
  // directly after its script, which stands directly after the Owner
  // reply agent's run, and directly before the run of the
  // owners' questions, then the run of the vendors' invoices, then the run of the
  // architectural requests, and then the
  // inbox's, which is the last but two of the fourteen, with one script, the two
  // lines of the checks of the agent's bills and then the onboarding's two
  // lines after it.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(RUN)).toBe(6);
  expect(runs.at(-3)).toBe(INBOX_RUN);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  expect(lines.filter((line) => line === SCRIPT)).toHaveLength(1);
  const place = lines.indexOf(RUN);
  expect(lines[place - 1]).toBe(SCRIPT);
  expect(lines[place - 2]).toBe(REPLIES_RUN);
  expect(lines[place + 1]).toBe(QUESTIONS_SCRIPT);
  expect(lines[place + 2]).toBe(QUESTIONS_RUN);
  expect(lines[place + 3]).toBe(SUBMISSIONS_RUN);
  expect(lines[place + 4]).toBe(ARCHITECTURAL_SCRIPT);
  expect(lines[place + 5]).toBe(ARCHITECTURAL_RUN);
  expect(lines[place + 6]).toBe(INSURANCE_RUN);
  expect(lines[place + 7]).toBe(INBOX_RUN);
  expect(lines[place + 8]).toBe("scripts/check_return_by.sh");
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

  // The check sees what it looks for, and does not take the pane's other
  // elements, the spec or the config for it.
  expect('pane.locator(".inspection-proposed-notice")').toMatch(ELEMENT);
  expect('from "../e2e-violations/rows"').toMatch(FOLDER);
  expect('from "../e2e-violations/rows"').toMatch(IMPORTS);
  expect("// `e2e-violations/proposed-notice.spec.ts`.").toMatch(FOLDER);
  expect("// `e2e-violations/proposed-notice.spec.ts`.").not.toMatch(IMPORTS);
  expect('pane.locator(".inspection-proposed-closing")').not.toMatch(ELEMENT);
  expect('proposed.locator(".inspection-proposed-words")').not.toMatch(ELEMENT);
  expect("docs/specs/s3-a-violation-followed.md").not.toMatch(FOLDER);
  expect("playwright.violations.config.ts").not.toMatch(FOLDER);
  expect("    .first();").toMatch(/\.(?:first|last|nth)\(/);
  expect("captioned(words).nth(1)").toMatch(/\.(?:first|last|nth)\(/);
});

// protects=the one photograph of this piece is numbered after the last of the other browser files, `119`, and the file holds a run to its list, as the files that photograph before it hold a run to their own: the violation's pane with its proposed notice, taken in the zone of Los Angeles;
// fails_when=the file names another photograph than the one, or names it twice; it is not numbered 119; the file no longer keeps the list of the one or the test that holds what a run took to that list; it no longer sets the zone of Los Angeles; no other browser file names a photograph numbered `118`; or another browser file, the helper of the rows among them, names a photograph numbered `119`;
// no_claim=the file is read as text: that a run then writes the photograph is the file's own last test, in `make check`; what the photograph shows is judged by eye. A photograph numbered `120` or above is a later piece's to hold.
test("the browser file of the proposed notice names its one photograph, numbered after the last of the other browser files", () => {
  const own = read(OWN);
  // Every name of a photograph the file writes out: a number, a hyphen
  // and words, in quotation marks.
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual(PHOTOGRAPHS);
  expect(PHOTOGRAPHS.map((name) => Number(name.split("-")[0]))).toEqual([119]);
  // The list a run is held to, and the test that holds it.
  expect(own).toContain("const NAMES = [THE_PROPOSED_NOTICE];");
  expect(own).toContain("const taken: string[] = [];");
  expect(own).toContain("taken.push(name);");
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  // The photograph is taken in the zone of Los Angeles, as the look's are.
  expect(own).toContain('timezoneId: "America/Los_Angeles"');

  // The other browser files name `118`, the last before this piece's
  // one, and none of them names a photograph numbered `119`.
  const numbers: number[] = [];
  for (const folder of OTHERS) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      const text = read(`${folder}/${name}`);
      expect(text, `${folder}/${name}`).not.toMatch(/"119-/);
      for (const found of text.matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g)) {
        numbers.push(Number(found[1]));
      }
    }
  }
  expect(numbers).toContain(118);
  // The check sees what it looks for.
  expect(
    'const THE_PROPOSED_NOTICE = "119-violation-proposed-notice";',
  ).toMatch(/"119-/);
  expect('"118-agents-owner-reply-card",').not.toMatch(/"119-/);
});
