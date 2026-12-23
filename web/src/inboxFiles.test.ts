// Where the inbox's own browser file stands, read from the files
// themselves (I2-36 of docs/specs/i2-a-next-step-in-the-inbox.md, and its
// rule 9): the browser files under `web/e2e/` meet an inbox whose two
// emails need a person, so the file that finishes them must never be among
// them. It runs alone, last, after every other browser file.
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

// The three commands of the inbox's next step, and the button that sends
// the ledger's own command from the form.
const ISSUES =
  /mark_email_recorded|mark_email_set_aside|mark_emails_different|Record bill|Set this email aside|Finish this email|Record as different invoices|e2e-inbox/;

// protects=I2-36 and rule 9 of the piece: the browser files that were there meet the inbox they have always met, with two emails that need a person: the first run of `make check` reads `web/e2e/`, where no file issues a command of the inbox's next step, and the inbox's own file runs alone, last, by a config that changes the folder and nothing else;
// fails_when=the inbox's browser file is put under `web/e2e/`, a file there sends one of the three commands or presses "Record bill", "Set this email aside", "Finish this email" or "Record as different invoices", the folder `web/e2e-inbox/` holds another file or none, `playwright.inbox.config.ts` sets anything but `testDir` or does not take the first config's settings, `make check` does not end with the four lines it had, then the script that has the Inspection agent read a round and that agent's own browser run, then the script that loads the owners' emails and their own browser run, then the script that loads the world's second files and the browser run of the three more kinds, then the script that has the Owner reply agent draft and that agent's own browser run, then the script that follows the violations and the browser run of the proposed notice, then the browser run of the owners' questions, then the browser run of the vendors' invoices, then the browser run of the insurance a vendor must carry, then the inbox's run and then `scripts/check_return_by.sh`, the script and the run of the checks of the agent's bills and the onboarding's script and run, or runs the browser another number of times than fourteen;
// no_claim=the files are read as text, with their comments: a press written another way would not be seen. That Playwright then runs what they say is `make check`'s own run, whose counts the progress file records.
test("the inbox's browser file stands outside the first run, and runs alone, last", () => {
  // The first run reads `e2e`, and nothing there issues a command of the
  // inbox's next step.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /by-hand/i.test(name))).toEqual([]);
  for (const name of first) {
    expect(read(`e2e/${name}`), name).not.toMatch(ISSUES);
  }
  // The inbox's own folder holds its one file, which does issue them.
  expect(files.readdirSync(`${WEB}/e2e-inbox`)).toEqual([
    "inbox-by-hand.spec.ts",
  ]);
  const own = read("e2e-inbox/inbox-by-hand.spec.ts");
  for (const pressed of [
    "Record bill",
    "Set this email aside",
    "mark_email_recorded",
    "mark_email_set_aside",
    "record_vendor_invoice",
  ]) {
    expect(own, pressed).toContain(pressed);
  }
  // And the close desk's folder holds nothing of the inbox, nor does the
  // folder of the agent that reads the photographs, whose file runs
  // before the inbox's as well.
  for (const folder of ["e2e-close", "e2e-inspections", "e2e-owner-emails"]) {
    const held = files.readdirSync(`${WEB}/${folder}`);
    expect(held, folder).toHaveLength(1);
    for (const name of held) {
      expect(read(`${folder}/${name}`), name).not.toMatch(ISSUES);
    }
  }

  // The third config is the first with another folder, and nothing else.
  const third = code("playwright.inbox.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(third).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-inbox" });',
  ]);

  // `make check`: the four lines it ended with, then the two of the agent
  // that reads the photographs, its script and its own browser run
  // (docs/specs/m4-7-2-photograph-reading.md), then the two of the
  // owners' emails, their script and their own browser run
  // (docs/specs/m4-2-1-owner-emails.md), then the two of the three more
  // kinds, their script and their own browser run
  // (docs/specs/m4-7-3-three-more-kinds.md), then the two of the agent
  // that drafts replies to owners' emails, its script and its own browser
  // run (docs/specs/m4-2-2-owner-reply-agent.md), then the two of a
  // violation that is followed, its script and its own browser run
  // (docs/specs/s3-a-violation-followed.md), then the run of the owners'
  // questions (docs/specs/m4-3-homeowner-assistant.md), then the run of the
  // vendors' invoices (docs/specs/m3-6-a-vendor-sends-an-invoice.md), then
  // the script that seeds two architectural requests and their run
  // (docs/specs/m2-3-architectural-requests.md), then the run
  // of the insurance a vendor must carry
  // (docs/specs/v3-insurance-required.md), then
  // the inbox's run,
  // and after it one line more, the script that takes in a questionnaire
  // with a return-by day (docs/specs/w1-when-it-is-due.md), and last the
  // script that seeds an association more, with its run
  // (docs/specs/m5-1-association-onboarding.md).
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
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-replies.config.ts",
    "scripts/check_violation_follow.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.violations.config.ts",
    "scripts/check_owner_questions.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-questions.config.ts",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.vendor-submissions.config.ts",
    "scripts/check_architectural_requests.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.architectural-requests.config.ts",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.insurance.config.ts",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inbox.config.ts",
    "scripts/check_return_by.sh",
    "scripts/check_invoice_checks.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.invoice-checks.config.ts",
    "scripts/check_onboarding.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.onboarding.config.ts",
  ]);
  // Fourteen runs of the browser in all, and the inbox's is the last
  // but two: after it come a script that runs no browser, the script and
  // the run of the checks of the agent's bills
  // (docs/specs/a1-agent-track-record.md), whose three emails would be
  // counted here, and the onboarding's, which end the check
  // (docs/specs/m5-1-association-onboarding.md).
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(lines.at(-6)).toBe(runs.at(-3));
  expect(lines.at(-5)).toBe("scripts/check_return_by.sh");
  // The check sees what it looks for.
  expect('getByRole("button", { name: "Record bill" })').toMatch(ISSUES);
});
