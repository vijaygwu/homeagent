// Where the browser file of the owners' emails stands, read from the files
// themselves (docs/specs/m4-2-1-owner-emails.md, "What `make check` and
// the demo run" and "The browser file"): the browser files under
// `web/e2e/`, the close desk's own and the Inspection agent's own hold
// what waits, and meet a company with no owner's email. So the file that
// answers the owners' emails must never be among them. It runs alone,
// after the script that loads the world's owners' emails and before the
// inbox's own file, which stays the last but the checks of the agent's bills' and the onboarding's and opens no owner's email.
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

// What only this piece's browser file does, by the words a file would
// have to hold to send one of the three commands. A command's name, as a
// file that watches what is sent writes it. The button that opens the
// form that adds an email, which is also the one that sends it, and the
// three buttons a reply is written, reviewed and finalized with. And,
// since the button that sets an owner's email aside is named as the
// invoice inbox's is, what a file must hold to come to that button: an
// open email's own address, which stands under the list's; the world's
// file of the emails, by whose lines an email is found in the list; or a
// class of the page, each of which begins `owner-email-`. The last is the
// folder of this piece's browser file.
//
// The side navigation's link is none of these: five files under `e2e/`
// hold its name, "Owner emails", and one its address, `/owner-emails`,
// with nothing after it.
const SENDS =
  /receive_owner_email|finalize_owner_reply|set_owner_email_aside|Add an owner's email|Write a reply|Review the letter|Finalize the reply|\/owner-emails\/|owner-emails\.jsonl|owner-email-|e2e-owner-emails/;

// The folders of the browser files that are not this piece's: the first
// run's, and the three that run alone.
const OTHERS = ["e2e", "e2e-close", "e2e-inspections", "e2e-inbox"];

const OWN = "e2e-owner-emails/owner-emails.spec.ts";

// The run of this piece's browser file, of the three more kinds' own,
// which stands after it since docs/specs/m4-7-3-three-more-kinds.md, the
// script and the run of the agent that drafts replies, which follow that
// one since docs/specs/m4-2-2-owner-reply-agent.md, and the run of the
// inbox's own, as `make check` writes them.
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.owner-emails.config.ts";
const KINDS_RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.kinds.config.ts";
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

// The three photographs the file writes, numbered after the Inspection
// agent's last.
const PHOTOGRAPHS = [
  "106-owner-emails-list",
  "107-owner-email-reply-form",
  "108-owner-email-replied",
];

// The photographs `web/e2e/zz-look.spec.ts` gained after this piece's own
// three, by name. `web/src/inspectionFiles.test.ts` holds the same list: a
// later piece that adds a photograph to the look's file adds its name to
// both.
const LOOK_GAINED_SINCE = [
  "109-owner-assessments",
  "110-vendor-invoices",
  "111-vendor-portal-access",
];

// protects=the browser files that were there meet the company they have always met, with no owner's email: the first run of `make check` reads `web/e2e/`, where no file sends one of the three commands of the owners' emails, nor does the close desk's file, the Inspection agent's or the inbox's, which runs after this piece's and opens no owner's email; and this piece's own file runs alone, by a config that changes the folder and nothing else, directly after the script that loads the world's owners' emails and before the inbox's file, which stays the last, with the script and the browser run of the three more kinds, then those of the agent that drafts replies, then those of a violation that is followed, then the browser run of the owners' questions and then the browser run of the vendors' invoices between the two and nothing else;
// fails_when=this piece's browser file is put under `web/e2e/`; a file of `web/e2e/`, `web/e2e-close/`, `web/e2e-inspections/` or `web/e2e-inbox/` names one of the three commands, the button "Add an owner's email", "Write a reply", "Review the letter" or "Finalize the reply", an address under `/owner-emails/`, the world's file owner-emails.jsonl, a class of the page that begins `owner-email-`, or this folder; the folder `web/e2e-owner-emails/` holds another file or none; the file there no longer holds the three commands' names and the buttons that send them; `playwright.owner-emails.config.ts` sets anything but `testDir` or does not take the first config's settings; `make check` does not end with the twenty-six lines written here, runs the browser another number of times than fourteen, or runs this file anywhere but fourth of the fourteen, directly after `scripts/check_owner_emails.sh` and directly before `scripts/check_more_kinds.sh`, whose own browser run stands directly before `scripts/check_owner_reply_drafts.sh`, whose own browser run stands directly before `scripts/check_violation_follow.sh`, whose own browser run stands directly before the run of the owners' questions, which stands directly before the run of the vendors' invoices, which stands directly before `scripts/check_architectural_requests.sh`, whose own browser run stands directly before the run of the insurance a vendor must carry, which stands directly before the inbox's run;
// no_claim=the files are read as text, with their comments: a press written another way would not be seen, as a file that came to an owner's email by the side link and a row's link found by no class of the page, and pressed "Set aside" there. That Playwright then runs what they say is `make check`'s own run, whose counts the progress file records.
test("the browser file of the owners' emails stands outside the first run, and runs alone, after its script and before the inbox's", () => {
  // The first run reads `e2e`, and nothing there is this piece's file.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /owner-emails/i.test(name))).toEqual([]);
  // No file there sends one of the three commands, and neither does a
  // file of the three folders that run alone.
  for (const folder of OTHERS) {
    const held = files.readdirSync(`${WEB}/${folder}`);
    expect(held.length, folder).toBeGreaterThan(0);
    for (const name of held) {
      expect(read(`${folder}/${name}`), `${folder}/${name}`).not.toMatch(SENDS);
    }
  }

  // This piece's own folder holds its one file, which does send them.
  expect(files.readdirSync(`${WEB}/e2e-owner-emails`)).toEqual([
    "owner-emails.spec.ts",
  ]);
  const own = read(OWN);
  for (const pressed of [
    "Add an owner's email",
    "Write a reply",
    "Review the letter",
    "Finalize the reply",
    "Set aside",
    "receive_owner_email",
    "finalize_owner_reply",
    "set_owner_email_aside",
    "owner-emails.jsonl",
  ]) {
    expect(own, pressed).toContain(pressed);
  }

  // The fifth config is the first with another folder, and nothing else.
  const fifth = code("playwright.owner-emails.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(fifth).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-owner-emails" });',
  ]);

  // `make check`: the first run of the browser files, the close desk's
  // three lines, the script that has the Inspection agent read a round
  // and that agent's own browser run, then the script that loads the
  // owners' emails and this file's run, then the script that loads the
  // world's second files and the browser run of the three more kinds
  // (docs/specs/m4-7-3-three-more-kinds.md), then the script that has the
  // Owner reply agent draft and that agent's own browser run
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
    RUN,
    "scripts/check_more_kinds.sh",
    KINDS_RUN,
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
  // Fourteen runs of the browser in all, and this file's is the fourth:
  // directly after its script, and before the inbox's run, which is the
  // last but two of the fourteen. Between the two stand the script and the run of
  // the three more kinds, then the script and the run of the agent that
  // drafts replies, then the script and the run of a violation that is
  // followed, then the runs of the owners' questions and of the vendors'
  // invoices, and nothing else.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(RUN)).toBe(3);
  expect(runs.at(-3)).toBe(INBOX_RUN);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  const place = lines.indexOf(RUN);
  expect(lines[place - 1]).toBe("scripts/check_owner_emails.sh");
  expect(lines[place + 1]).toBe("scripts/check_more_kinds.sh");
  expect(lines[place + 2]).toBe(KINDS_RUN);
  // What follows the run of the three more kinds: the script of the agent
  // that drafts replies, where the inbox's run stood, then that agent's
  // own run, then the script and the run of a violation that is
  // followed, then the runs of the owners' questions and of the vendors'
  // invoices, and then the inbox's.
  expect(lines[place + 3]).toBe(REPLIES_SCRIPT);
  expect(lines[place + 4]).toBe(REPLIES_RUN);
  expect(lines[place + 5]).toBe(FOLLOW_SCRIPT);
  expect(lines[place + 6]).toBe(FOLLOW_RUN);
  expect(lines[place + 7]).toBe(QUESTIONS_SCRIPT);
  expect(lines[place + 8]).toBe(QUESTIONS_RUN);
  expect(lines[place + 9]).toBe(SUBMISSIONS_RUN);
  expect(lines[place + 10]).toBe(ARCHITECTURAL_SCRIPT);
  expect(lines[place + 11]).toBe(ARCHITECTURAL_RUN);
  expect(lines[place + 12]).toBe(INSURANCE_RUN);
  expect(lines[place + 13]).toBe(INBOX_RUN);

  // The check sees what it looks for, and does not take the side
  // navigation's link for it.
  expect('"POST /api/commands/set_owner_email_aside 200"').toMatch(SENDS);
  expect('getByRole("button", { name: "Finalize the reply" })').toMatch(SENDS);
  expect('main.getByRole("button", { name: "Add an owner\'s email" })').toMatch(
    SENDS,
  );
  expect('pane.locator("form.owner-email-aside-form")').toMatch(SENDS);
  expect('page.goto("/owner-emails/0190a1b2")').toMatch(SENDS);
  expect('linesOf("owner-emails.jsonl")').toMatch(SENDS);
  expect('from "../e2e-owner-emails/rows"').toMatch(SENDS);
  expect('["Owner emails", "/owner-emails", "Owner emails"],').not.toMatch(
    SENDS,
  );
  expect('link("Owner emails")').not.toMatch(SENDS);
});

// protects=the three photographs of this piece are numbered after the Inspection agent's last, `106` to `108`, in the order they are taken, and the file holds a run to that list, as the Inspection agent's own file holds a run to its own: the list as it opens, an open email with the reply's form, and a replied email, each taken in the zone of Los Angeles;
// fails_when=the file names another photograph than the three, in another order, or one of them twice; it no longer keeps the list of the three or the test that holds what a run took to that list; it no longer sets the zone of Los Angeles; the Inspection agent's own list no longer ends at `105`; a name of the list of what the look's file gained since does not stand in that file exactly once; the look's file names a photograph numbered `106` or above that is not one of those names; or another browser file names a photograph numbered `106` or above;
// no_claim=the file is read as text: that a run then writes the three is the file's own last test, in `make check`; what a photograph shows is judged by eye.
test("the browser file of the owners' emails names its three photographs, numbered after the Inspection agent's last", () => {
  const own = read(OWN);
  // Every name of a photograph the file writes out: a number, a hyphen
  // and words, in quotation marks.
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual(PHOTOGRAPHS);
  // The list a run is held to, and the test that holds it.
  expect(own).toContain(
    "const NAMES = [THE_LIST, THE_REPLY_FORM, A_REPLIED_EMAIL];",
  );
  expect(own).toContain("const taken: string[] = [];");
  expect(own).toContain("taken.push(name);");
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  // A replied email shows a time of day: the zone is Los Angeles's.
  expect(own).toContain('timezoneId: "America/Los_Angeles"');

  // The Inspection agent's own list ends at 105: this piece's three come
  // after it.
  const before = read("e2e-inspections/photograph-reading.spec.ts");
  const numbers = [...before.matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g)].map(
    (found) => Number(found[1]),
  );
  expect(numbers).toHaveLength(4);
  expect(Math.max(...numbers)).toBe(105);
  // Every name the look's file gained since stands in it exactly once,
  // with its quotation marks, so that the list above cannot go stale.
  const look = read("e2e/zz-look.spec.ts");
  for (const gained of LOOK_GAINED_SINCE) {
    expect(look.split(`"${gained}"`).length - 1, gained).toBe(1);
  }
  // And no other browser file names a photograph of this piece's or
  // after. The look's own file is held with exactly the names it gained
  // since taken out, each with its quotation marks, and nothing else.
  for (const folder of OTHERS) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      const text =
        `${folder}/${name}` === "e2e/zz-look.spec.ts"
          ? LOOK_GAINED_SINCE.reduce(
              (left, gained) => left.replaceAll(`"${gained}"`, ""),
              read(`${folder}/${name}`),
            )
          : read(`${folder}/${name}`);
      // The reserve plans' file has its own two, held by its own test.
      expect(
        text.replace(/"13[23]-reserve-plan-(form|saved)"/g, ""),
        `${folder}/${name}`,
      ).not.toMatch(/"1(0[6-9]|[1-9]\d)-/);
    }
  }
});
