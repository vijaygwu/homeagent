// Where the browser file of the checks of the agent's bills stands, read
// from the files themselves (docs/specs/a1-agent-track-record.md, "The demo,
// and the gate"): it takes three more emails into the inbox, and the inbox's
// own browser file counts exactly three, so its script and its run are the
// last two lines of `make check`.
import { expect, test } from "vitest";

/**
 * The files of the repository, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the inbox's test describes its own. Vitest runs in `web/`.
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

const FOLDER = "e2e-invoice-checks";
const OWN = `${FOLDER}/invoice-checks.spec.ts`;
const SCRIPT = "scripts/check_invoice_checks.sh";
const RUN =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.invoice-checks.config.ts";

// What only a file that checks a bill would name.
const CHECKS =
  /check_invoice_coding|settle_invoice_check|report_invoice_mistake|CHECK-000|inbox-check|record-count/;

// protects=A1, "The demo, and the gate": every other browser file meets an inbox without the three bills to check: none names one of them, a command of the check or a class of its card; and this piece's file runs alone, once, by a config that changes the folder and nothing else, directly after its own script, with the inbox's run and `scripts/check_return_by.sh` before the two, and the two lines of the onboarding, which end `make check`, after them;
// fails_when=a browser file of another folder names one of them; the folder holds another file or none; the config sets anything but `testDir`; the two lines are missing, stand twice, stand in another order or before the inbox's run; the script does not run the seed twice and compare the audit entries; or that script or `scripts/check_prod.sh` does not read the three picked bills, each of 125000 cents;
// no_claim=the files are read as text: a press written another way would not be seen. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of the checks of the agent's bills runs alone, after the inbox's", () => {
  const others = files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
  expect(others.length).toBeGreaterThan(9);
  for (const folder of others) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      expect(read(`${folder}/${name}`), `${folder}/${name}`).not.toMatch(
        CHECKS,
      );
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual([
    "invoice-checks.spec.ts",
  ]);
  expect(code(OWN)).toMatch(CHECKS);

  expect(
    code("playwright.invoice-checks.config.ts")
      .trim()
      .split(/\s*\n\s*/),
  ).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    'export default defineConfig({ ...base, testDir: "e2e-invoice-checks" });',
  ]);

  const target = /^check:\n((?:\t.*\n)+)/m.exec(code("../Makefile"))?.[1] ?? "";
  const lines = target
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  expect(lines.slice(-6)).toEqual([
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.inbox.config.ts",
    "scripts/check_return_by.sh",
    SCRIPT,
    RUN,
    "scripts/check_onboarding.sh",
    "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config playwright.onboarding.config.ts",
  ]);
  expect(lines.filter((line) => line === RUN)).toHaveLength(1);
  expect(lines.filter((line) => line === SCRIPT)).toHaveLength(1);

  const script = code(`../${SCRIPT}`);
  expect(script).toContain("manage.py seed_invoice_checks --dir");
  expect(script).toContain(
    'seed\nbefore=$(audit_entries)\nseed\nafter=$(audit_entries)\nif [ "$before" != "$after" ]; then',
  );

  // The step ends well where it did not get its bills, so each of the two
  // gates reads them in the database.
  const three = [1, 2, 3].map((place) => `CHECK-000${place}', 125000)`);
  for (const gate of [script, read("../scripts/check_prod.sh")]) {
    expect(gate).toContain("InvoiceCoding.objects.filter(drawn=True)");
    for (const bill of three) {
      expect(gate).toContain(bill);
    }
  }
  expect(script).toContain("assert found == expected, found");
});

// protects=the two photographs of this piece have numbers of their own, `134` and `135`, and the file holds a run to its list and to the order the spec gives: the third email first, wrong, and ruled otherwise by another person before the two that match;
// fails_when=the file names another photograph or one twice, another browser file has one of the two numbers, or the order changes;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the checks names its two photographs", () => {
  const own = read(OWN);
  expect(
    [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map((found) => found[1]),
  ).toEqual(["134-invoice-check-side-by-side", "135-agent-track-record"]);
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  const places = [
    'await press(card(page), "The agent\'s answer is wrong");',
    'await press(pane(other), "I see it otherwise");',
    '["CHECK-0001", "Approve"],',
  ].map((step) => own.indexOf(step));
  expect(places.every((place) => place > 0)).toBe(true);
  expect([...places].sort((a, b) => a - b)).toEqual(places);
});

// protects=what a small window shows beside a check: of the email its subject and its own text alone, so that the text begins at the top of the part that scrolls, and "Close" is as high as a finger needs; and an answer found wrong has no tick;
// fails_when=the head or the marks of the email stand before its text again while two answers are compared or confirmed, "Close" loses its height, or the rule that takes the ticks away is gone or stands before the one that draws them;
// no_claim=the style sheet is read as text: what is in view is measured by the browser file.
test("on a small window the email beside a check begins with its text", () => {
  const sheet = code("src/styles.css").replace(/\s+/g, " ");
  const small = sheet.slice(
    sheet.indexOf("@media (max-width: 1100px)"),
    sheet.indexOf("@media (max-width: 900px)"),
  );
  expect(small).toContain(
    ".inbox:has(> .inbox-check .check-body) > .inbox-detail > :not(.pane-head, h2, .email-body, .error) { display: none; }",
  );
  expect(small).toMatch(
    /\.inbox-detail \.pane-close a \{ display: inline-flex; align-items: center; min-height: 44px; \}/,
  );
  const drawn = sheet.indexOf('.coding dt::before { content: "";');
  expect(drawn).toBeGreaterThan(0);
  expect(
    sheet.indexOf(".check-wrong dt::before { content: none; }"),
  ).toBeGreaterThan(drawn);
});
