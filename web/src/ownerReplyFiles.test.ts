// Where the browser file of the agent that drafts replies stands, read
// from the files themselves (docs/specs/m4-2-2-owner-reply-agent.md, "What
// `make check` and the demo run" and "The browser file"): the browser
// files under `web/e2e/`, the close desk's own, the Inspection agent's
// own, the owners' emails' own and three more kinds' own meet a company
// with no drafted reply, and a sixth card on the Agents page whose counts
// hold nothing. So the file that reads the drafts and decides their
// proposals must never be among them. It runs alone, after the script
// that has the agent draft with a stand-in, and before the inbox's own
// file, which stays the last but the checks of the agent's bills' and the onboarding's and opens no owner's email.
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
// leaves: the folder of this piece's browser file, or the element of a
// draft, whose class no other page's element has. A run of the agent has
// that class's words in its address as well, and no run of it is there
// before the script. The agent's card is none of these: it is drawn for
// every kind of record whatever rows there are, and three of the earlier
// files hold it by its agent's name, with nothing in its counts.
const NEEDS = /e2e-owner-replies|owner-reply-draft/;

// The folders of the browser files that are not this piece's: the first
// run's, the four that run alone before this piece's script, and the
// inbox's own, which runs after this piece's and opens no owner's email.
const OTHERS = [
  "e2e",
  "e2e-close",
  "e2e-inspections",
  "e2e-owner-emails",
  "e2e-kinds",
  "e2e-inbox",
];

const OWN = "e2e-owner-replies/owner-reply-drafts.spec.ts";

// The script of this piece, and the runs of this piece's browser file, of
// three more kinds' own before it and of the inbox's own after it, as
// `make check` writes them.
const SCRIPT = "scripts/check_owner_reply_drafts.sh";
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-replies.config.ts";
const KINDS_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.kinds.config.ts";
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
// between this file's run and the inbox's since
// docs/specs/s3-a-violation-followed.md.
const FOLLOW_SCRIPT = "scripts/check_violation_follow.sh";
const FOLLOW_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.violations.config.ts";

// The three photographs the file writes, numbered after the last of the
// other browser files, which is three more kinds' `115`.
const PHOTOGRAPHS = [
  "116-owner-emails-drafted",
  "117-owner-email-drafted-reply",
  "118-agents-owner-reply-card",
];

// protects=the browser files that were there meet the company they have always met, with no drafted reply: the first run of `make check` reads `web/e2e/`, where no file names this piece's folder or the element of a draft, nor does the close desk's file, the Inspection agent's, the owners' emails', three more kinds' or the inbox's, which runs after this piece's and opens no owner's email; and this piece's own file runs alone, by the seventh config, which changes the folder and nothing else, directly after the script that has the agent draft, which stands directly after three more kinds' run, and directly before the script and the browser run of a violation that is followed, with the inbox's run the last;
// fails_when=this piece's browser file is put under `web/e2e/`; a file of `web/e2e/`, `web/e2e-close/`, `web/e2e-inspections/`, `web/e2e-owner-emails/`, `web/e2e-kinds/` or `web/e2e-inbox/` names this folder or the class `owner-reply-draft`; the folder `web/e2e-owner-replies/` holds another file or none; the file there no longer finds a draft by its class, presses "Finalize as drafted" or "Finalize with changes", or no longer holds the four commands its presses send; `playwright.owner-replies.config.ts` sets anything but `testDir` or does not take the first config's settings; `web/` holds another number of Playwright configurations than fourteen, or `make check` does not run each of them exactly once; `make check` does not end with the twenty-six lines written here, runs the browser another number of times than fourteen, runs the script or this file twice, or runs this file anywhere but sixth of the fourteen, directly after `scripts/check_owner_reply_drafts.sh`, which stands directly after three more kinds' run, and directly before `scripts/check_violation_follow.sh`, whose own browser run stands directly before the run of the owners' questions, which stands directly before the run of the vendors' invoices, which stands directly before `scripts/check_architectural_requests.sh`, whose own browser run stands directly before the run of the insurance a vendor must carry, which stands directly before the inbox's run, with `scripts/check_return_by.sh` the last line but the two of the checks of the agent's bills and the onboarding's two;
// no_claim=the files are read as text: the two presses that decide a proposal are held as the lines of code that name and press them, and every other word with the file's comments, so that a command named in a comment alone would pass; a press written another way would not be seen, as a file that came to a drafted email by the side link and a row's link and pressed "Review the letter" there, which the owners' emails' own test holds against every folder but its own and three more kinds'. That Playwright then runs what the files say is `make check`'s own run, whose counts the progress file records.
test("the browser file of the drafted replies stands outside the first run, and runs alone, after its script and before the inbox's", () => {
  // The first run reads `e2e`, and nothing there is this piece's file.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /owner-repl/i.test(name))).toEqual([]);
  // No file of the six folders names this piece's folder or the element
  // of a draft.
  for (const folder of OTHERS) {
    const held = files.readdirSync(`${WEB}/${folder}`);
    expect(held.length, folder).toBeGreaterThan(0);
    for (const name of held) {
      expect(read(`${folder}/${name}`), `${folder}/${name}`).not.toMatch(NEEDS);
    }
  }

  // This piece's own folder holds its one file, which reads a draft and
  // decides its proposal.
  expect(files.readdirSync(`${WEB}/e2e-owner-replies`)).toEqual([
    "owner-reply-drafts.spec.ts",
  ]);
  const own = read(OWN);
  for (const held of [
    ".owner-reply-draft",
    "Finalize as drafted",
    "Finalize with changes",
    "Review the letter",
    "Set aside",
    "approve_proposal",
    "reject_proposal",
    "finalize_owner_reply",
    "set_owner_email_aside",
    "owner-emails.jsonl",
  ]) {
    expect(own, held).toContain(held);
  }
  // The two presses that decide a proposal are held as the code that
  // names and presses them: their words stand in the file's comments too,
  // where they would hold nothing.
  for (const line of [
    'const AS_DRAFTED = "Finalize as drafted";',
    'const WITH_CHANGES = "Finalize with changes";',
    "asDrafted: button(AS_DRAFTED),",
    "withChanges: button(WITH_CHANGES),",
    "await read.asDrafted.click();",
    "await read.withChanges.click();",
  ]) {
    expect(own, line).toContain(line);
  }

  // The seventh config is the first with another folder, and nothing
  // else.
  const seventh = code("playwright.owner-replies.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(seventh).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-owner-replies" });',
  ]);

  // `make check`: the first run of the browser files, the close desk's
  // three lines, the script that has the Inspection agent read a round
  // and that agent's own browser run, the script that loads the owners'
  // emails and their own browser run, the script that loads the world's
  // second files and three more kinds' own browser run, then this piece's
  // script and this file's run, then the script that follows the
  // violations and the browser run of the proposed notice
  // (docs/specs/s3-a-violation-followed.md), then the run of the owners'
  // questions (docs/specs/m4-3-homeowner-assistant.md), then the run of the
  // vendors' invoices (docs/specs/m3-6-a-vendor-sends-an-invoice.md), then
  // the script that seeds two architectural requests and their run
  // (docs/specs/m2-3-architectural-requests.md), then the run
  // of the insurance a vendor must carry
  // (docs/specs/v3-insurance-required.md), then
  // the inbox's run and the
  // one script after it.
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
    KINDS_RUN,
    SCRIPT,
    RUN,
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
  // Fourteen runs of the browser in all, and this file's is the sixth:
  // directly after its script, which stands directly after three more
  // kinds' run, and directly before the script of a violation that is
  // followed, whose own run stands before the runs of the owners' questions
  // , of the vendors' invoices, of the architectural requests and then the inbox's, which is the last but
  // two of the fourteen.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(RUN)).toBe(5);
  expect(runs.at(-3)).toBe(INBOX_RUN);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  expect(lines.filter((line) => line === SCRIPT)).toHaveLength(1);
  const place = lines.indexOf(RUN);
  expect(lines[place - 1]).toBe(SCRIPT);
  expect(lines[place - 2]).toBe(KINDS_RUN);
  expect(lines[place + 1]).toBe(FOLLOW_SCRIPT);
  expect(lines[place + 2]).toBe(FOLLOW_RUN);
  expect(lines[place + 3]).toBe(QUESTIONS_SCRIPT);
  expect(lines[place + 4]).toBe(QUESTIONS_RUN);
  expect(lines[place + 5]).toBe(SUBMISSIONS_RUN);
  expect(lines[place + 6]).toBe(ARCHITECTURAL_SCRIPT);
  expect(lines[place + 7]).toBe(ARCHITECTURAL_RUN);
  expect(lines[place + 8]).toBe(INSURANCE_RUN);
  expect(lines[place + 9]).toBe(INBOX_RUN);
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

  // The check sees what it looks for, and does not take the agent's card
  // or the agent's spec for it.
  expect('pane.locator(".owner-reply-draft")').toMatch(NEEDS);
  expect('from "../e2e-owner-replies/rows"').toMatch(NEEDS);
  expect("/agents/owner-reply-draft:0190a1b2").toMatch(NEEDS);
  expect('name: "Owner reply agent",').not.toMatch(NEEDS);
  expect("docs/specs/m4-2-2-owner-reply-agent.md").not.toMatch(NEEDS);
  expect("playwright.owner-replies.config.ts").not.toMatch(NEEDS);
});

// protects=the three photographs of this piece are numbered after the last of the other browser files, `116` to `118`, in the order they are taken, and the file holds a run to that list, as the files that photograph before it hold a run to their own: the list with its drafted emails, a drafted email with its form, and the agent's card, each taken in the zone of Los Angeles;
// fails_when=the file names another photograph than the three, in another order, or one of them twice; the three are not numbered 116, 117 and 118; it no longer keeps the list of the three or the test that holds what a run took to that list; it no longer sets the zone of Los Angeles; no other browser file names a photograph numbered `115`; or another browser file names a photograph numbered `116` to `118`;
// no_claim=the file is read as text: that a run then writes the three is the file's own last test, in `make check`; what a photograph shows is judged by eye. A photograph numbered `119` or above is a later piece's to hold.
test("the browser file of the drafted replies names its three photographs, numbered after the last of the other browser files", () => {
  const own = read(OWN);
  // Every name of a photograph the file writes out: a number, a hyphen
  // and words, in quotation marks.
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual(PHOTOGRAPHS);
  expect(PHOTOGRAPHS.map((name) => Number(name.split("-")[0]))).toEqual([
    116, 117, 118,
  ]);
  // The list a run is held to, and the test that holds it.
  expect(own).toContain(
    "const NAMES = [THE_DRAFTED_LIST, A_DRAFTED_EMAIL, THE_AGENTS_CARD];",
  );
  expect(own).toContain("const taken: string[] = [];");
  expect(own).toContain("taken.push(name);");
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  // A draft and a replied email show a time of day: the zone is Los
  // Angeles's.
  expect(own).toContain('timezoneId: "America/Los_Angeles"');

  // The other browser files name `115`, the last before this piece's
  // three, and none of them names one of the three numbers.
  const numbers: number[] = [];
  for (const folder of OTHERS) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      const text = read(`${folder}/${name}`);
      expect(text, `${folder}/${name}`).not.toMatch(/"11[6-8]-/);
      for (const found of text.matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g)) {
        numbers.push(Number(found[1]));
      }
    }
  }
  expect(numbers).toContain(115);
  // The check sees what it looks for.
  expect('const THE_DRAFTED_LIST = "116-owner-emails-drafted";').toMatch(
    /"11[6-8]-/,
  );
  expect('"115-notice-about-mildew",').not.toMatch(/"11[6-8]-/);
});
