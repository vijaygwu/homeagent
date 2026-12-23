// Where the browser file of the agent that reads the photographs stands,
// read from the files themselves (docs/specs/m4-7-2-photograph-reading.md,
// "What `make check` and the demo run"): the browser files under
// `web/e2e/` hold what waits and which runs there are, and meet a world
// in which no photograph was read and no proposal of a finding or of a
// closing waits. So the file that decides those proposals must never be
// among them. It runs alone, after the close desk's file and after the
// script that has the agent read a round, and before the inbox's file,
// which stays the last but the checks of the agent's bills' and the onboarding's.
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

// What only this piece's browser file does, by the words no other browser
// file holds: it finds the element of a proposed finding, of a proposed
// closing or of their two buttons, to decide the proposal, and it marks a
// photograph as looked at, by the button's name or the command's.
const DECIDES =
  /inspection-proposal|inspection-proposed-closing|inspection-decide|Mark as looked at|record_photograph_looked_at/;

// The folder of this piece's browser file.
const FOLDER = /e2e-inspections/;

// The helper that names the rows a browser file of the inspections
// changes. It names the file that changes them, as inspection rule 16
// asks, and presses nothing.
const ROWS = "inspections-rows.ts";

const OWN = "e2e-inspections/photograph-reading.spec.ts";

// The run of this piece's browser file, as `make check` writes it.
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inspections.config.ts";

// The four photographs the file writes, numbered after the look's last.
const PHOTOGRAPHS = [
  "102-round-as-read",
  "103-photograph-proposed-finding",
  "104-violation-proposed-closing",
  "105-agents-inspection-card",
];

// The photographs `web/e2e/zz-look.spec.ts` gained after this piece's own
// four, by name. `web/src/ownerEmailFiles.test.ts` holds the same list: a
// later piece that adds a photograph to the look's file adds its name to
// both.
const LOOK_GAINED_SINCE = [
  "109-owner-assessments",
  "110-vendor-invoices",
  "111-vendor-portal-access",
];

// protects=the browser files that were there meet the world they have always met, in which nothing was read and no proposal of a finding or of a closing waits: the first run of `make check` reads `web/e2e/`, where no file decides such a proposal or marks a photograph as looked at, and this piece's own file runs alone, by a config that changes the folder and nothing else, after the close desk's file and the script that has the agent read a round, and before the inbox's file, which stays the last;
// fails_when=this piece's browser file is put under `web/e2e/`, a file of `web/e2e/`, `web/e2e-close/` or `web/e2e-inbox/` names the element of a proposed finding, of a proposed closing or of their buttons, presses "Mark as looked at" or sends `record_photograph_looked_at`, a file there but the helper of the rows names this folder, the helper does not name the file, the folder `web/e2e-inspections/` holds another file or none, the file there decides nothing, `playwright.inspections.config.ts` sets anything but `testDir` or does not take the first config's settings, `make check` does not end with the twenty-six lines written here, runs the browser another number of times than fourteen, or runs this file anywhere but third of the fourteen, directly after `scripts/check_photograph_readings.sh`, which stands directly after `scripts/check_close_desk_closed.sh`;
// no_claim=the files are read as text, with their comments: a press written another way would not be seen. That Playwright then runs what they say is `make check`'s own run, whose counts the progress file records.
test("the browser file of the readings stands outside the first run, and runs alone, after the close desk's and before the inbox's", () => {
  // The first run reads `e2e`, and nothing there decides a proposal of
  // this piece or is this piece's file.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /photograph-reading/i.test(name))).toEqual([]);
  for (const name of first) {
    expect(read(`e2e/${name}`), name).not.toMatch(DECIDES);
    if (name !== ROWS) {
      expect(read(`e2e/${name}`), name).not.toMatch(FOLDER);
    }
  }
  // The helper names the file that changes the rows it names.
  expect(first).toContain(ROWS);
  expect(read(`e2e/${ROWS}`)).toContain(OWN);
  // Neither does a file of the two folders that run alone.
  for (const folder of ["e2e-close", "e2e-inbox", "e2e-owner-emails"]) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      expect(read(`${folder}/${name}`), name).not.toMatch(DECIDES);
      expect(read(`${folder}/${name}`), name).not.toMatch(FOLDER);
    }
  }

  // This piece's own folder holds its one file, which does decide.
  expect(files.readdirSync(`${WEB}/e2e-inspections`)).toEqual([
    "photograph-reading.spec.ts",
  ]);
  const own = read(OWN);
  for (const pressed of [
    ".inspection-proposal",
    ".inspection-proposed-closing",
    "Mark as looked at",
    "approve_proposal",
    "reject_proposal",
    "record_photograph_looked_at",
    "record_inspection_finding",
  ]) {
    expect(own, pressed).toContain(pressed);
  }

  // The fourth config is the first with another folder, and nothing else.
  const fourth = code("playwright.inspections.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(fourth).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-inspections" });',
  ]);

  // `make check`: the first run of the browser files, the close desk's
  // three lines, then the script that has the agent read a round and this
  // file's run, then the script that loads the owners' emails and their
  // own browser run (docs/specs/m4-2-1-owner-emails.md), then the script
  // that loads the world's second files and the browser run of the three
  // more kinds (docs/specs/m4-7-3-three-more-kinds.md), then the script
  // that has the Owner reply agent draft and that agent's own browser run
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
    RUN,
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
  // Fourteen runs of the browser in all, and this file's is the third: after
  // its script, which stands after the close desk's last, and before the
  // owners' emails' run, the run of the three more kinds, the Owner reply
  // agent's run, the runs of the proposed notice, of the owners'
  // questions and of the vendors' invoices, and the inbox's run.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(RUN)).toBe(2);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  const place = lines.indexOf(RUN);
  expect(lines[place - 1]).toBe("scripts/check_photograph_readings.sh");
  expect(lines[place - 2]).toBe("scripts/check_close_desk_closed.sh");
  // The check sees what it looks for.
  expect('pane.locator(".inspection-proposal")').toMatch(DECIDES);
  expect('getByRole("button", { name: "Mark as looked at" })').toMatch(DECIDES);
  expect('from "../e2e-inspections/rows"').toMatch(FOLDER);
});

// protects=the four photographs of this piece are numbered after the look's last, `102` to `105`, in the order they are taken, and the file holds a run to that list, as `zz-look.spec.ts` holds a run to its own: the round as it opens, a photograph with a proposed finding, a violation with a proposed closing, and the agent's card with a run;
// fails_when=the file names another photograph than the four, in another order, or one of them twice; it no longer keeps the list of the four or the test that holds what a run took to that list; a name of the list of what the look's file gained since does not stand in that file exactly once; the look's own list, with the numbers of those names set apart, no longer ends at `101`; the look's file names a photograph numbered `102` or above that is not one of those names; or another browser file names a photograph numbered `102` or above;
// no_claim=the file is read as text: that a run then writes the four is the file's own last test, in `make check`; what a photograph shows is judged by eye.
test("the browser file of the readings names its four photographs, numbered after the look's last", () => {
  const own = read(OWN);
  // Every name of a photograph the file writes out: a number, a hyphen
  // and words, in quotation marks.
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual(PHOTOGRAPHS);
  // The list a run is held to, and the test that holds it.
  expect(own).toContain(
    "const NAMES = [ROUND_AS_READ, PROPOSED_FINDING, PROPOSED_CLOSING, AGENTS_CARD];",
  );
  expect(own).toContain("const taken: string[] = [];");
  expect(own).toContain("taken.push(name);");
  expect(own).toContain("expect(taken).toEqual(NAMES);");

  // The look's own list ends at 101: this piece's four come after it.
  const look = read("e2e/zz-look.spec.ts");
  // Every name the look's file gained since stands in it exactly once,
  // with its quotation marks, so that the list above cannot go stale.
  for (const gained of LOOK_GAINED_SINCE) {
    expect(look.split(`"${gained}"`).length - 1, gained).toBe(1);
  }
  const numbers = [...look.matchAll(/^\s*"(\d{2,3})-[a-z][a-z0-9-]*",$/gm)].map(
    (found) => Number(found[1]),
  );
  expect(numbers.length).toBeGreaterThan(90);
  // The numbers of the names it gained since are set apart before the
  // greatest is held.
  const since = LOOK_GAINED_SINCE.map((gained) => Number(gained.split("-")[0]));
  const rest = numbers.filter((number) => !since.includes(number));
  expect(Math.max(...rest)).toBe(101);
  // And no other browser file names a photograph of theirs or after. The
  // look's own file is held with exactly the names it gained since taken
  // out, each with its quotation marks, and nothing else.
  for (const folder of ["e2e", "e2e-close", "e2e-inbox"]) {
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
        name,
      ).not.toMatch(/"1(0[2-9]|[1-9]\d)-/);
    }
  }
});
