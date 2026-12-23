// Where the close desk's browser file stands, read from the files
// themselves (docs/specs/m4-5-1-close-desk.md, CD-14 and its rule 8): the
// existing browser files meet the world they meet today, in which
// `assoc-001` alone has books, so the desk's own file must never be among
// them. It runs alone, after them, once its month has been prepared.
import { expect, test } from "vitest";

/**
 * The files of the repository, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the style sheet's test describes its own. Vitest runs in `web/`.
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

// protects=the browser files that were there meet the world they have always met: the first run of `make check` reads `web/e2e/` and nothing of the close desk, and the desk's own file runs alone, afterwards, by a config that changes the folder and nothing else;
// fails_when=the desk's browser file is put under `web/e2e/`, the folder `web/e2e-close/` holds another file or none, `playwright.config.ts` reads another folder than `e2e`, `playwright.close.config.ts` sets anything but `testDir` or does not take the first config's settings, or `make check` runs the desk's file before the others or before its month is prepared, or does not run it, or its three lines are not followed by the script that has the Inspection agent read a round and that agent's own browser run, then the script that loads the owners' emails and their own browser run, then the script that loads the world's second files and the browser run of the three more kinds, then the script that has the Owner reply agent draft and that agent's own browser run, then the script that follows the violations and the browser run of the proposed notice, then the browser run of the owners' questions, then the browser run of the vendors' invoices, then the inbox's own run, then `scripts/check_return_by.sh`, the script and the run of the checks of the agent's bills and the onboarding's script and run, and nothing else, or runs the browser another number of times than fourteen;
// no_claim=the files are read as text; that Playwright then runs what they say is `make check`'s own run, whose counts the progress file records.
test("the desk's browser file stands outside the first run, and runs alone after it", () => {
  // The first run reads `e2e`, and nothing there is the close desk's.
  expect(code("playwright.config.ts")).toMatch(/\btestDir: "e2e",/);
  const first = files.readdirSync(`${WEB}/e2e`);
  expect(first.length).toBeGreaterThan(10);
  expect(first.filter((name) => /close/i.test(name))).toEqual([]);
  for (const name of first) {
    expect(read(`e2e/${name}`), name).not.toMatch(
      /close-desk|Approve and close|e2e-close/,
    );
  }
  // The desk's own folder holds its one file.
  expect(files.readdirSync(`${WEB}/e2e-close`)).toEqual(["close-desk.spec.ts"]);

  // The second config is the first with another folder, and nothing else.
  const second = code("playwright.close.config.ts")
    .trim()
    .split(/\s*\n\s*/);
  expect(second).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-close" });',
  ]);

  // `make check`: every line it had, the first run of the browser files
  // among them, then the desk's three, in this order, then the script
  // that has the Inspection agent read a round and that agent's own
  // browser run (docs/specs/m4-7-2-photograph-reading.md), then the
  // script that loads the owners' emails and their own browser run
  // (docs/specs/m4-2-1-owner-emails.md), then the script that loads the
  // world's second files and the browser run of the three more kinds
  // (docs/specs/m4-7-3-three-more-kinds.md), then the script that has
  // the Owner reply agent draft and that agent's own browser run
  // (docs/specs/m4-2-2-owner-reply-agent.md), then the script that
  // follows the violations and the browser run of the proposed notice
  // (docs/specs/s3-a-violation-followed.md), then the run of the owners'
  // questions (docs/specs/m4-3-homeowner-assistant.md), then the run of the
  // vendors' invoices (docs/specs/m3-6-a-vendor-sends-an-invoice.md), then
  // the script that seeds two architectural requests and their run
  // (docs/specs/m2-3-architectural-requests.md), then the run
  // of the insurance a vendor must carry
  // (docs/specs/v3-insurance-required.md), then
  // the inbox's own run
  // (docs/specs/i2-a-next-step-in-the-inbox.md), and last the script
  // that takes in a questionnaire with a return-by day
  // (docs/specs/w1-when-it-is-due.md), after every browser file.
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
  expect(lines.filter((line) => line.includes("--profile e2e"))).toHaveLength(
    14,
  );
  // The `e2e` service itself runs every file of the first config.
  expect(code("../docker-compose.yml")).toMatch(
    /\n {4}command: npx playwright test\n/,
  );
});
