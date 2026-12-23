// Where the browser file of the questions owners ask in the portal stands,
// read from the files themselves (docs/specs/m4-3-homeowner-assistant.md,
// "The gate"): every other browser file meets a company with no question,
// and counts beside the side links that a question which waits would
// change. So this file runs alone, after its own
// script, which stands after the violations' own file, and before the vendors' invoices' and the inbox's.
import { expect, test } from "vitest";

/** The files of the repository, read from the disk, described here as
 * `violationFiles.test.ts` describes them. Vitest runs in `web/`. */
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

const FOLDER = "e2e-owner-questions";
// The folder of the browser file that runs directly after this one, whose
// photographs are numbered after this one's
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
const NEXT = "e2e-vendor-submissions";
const LAST = "e2e-architectural-requests";
// And the insurance a vendor must carry, which has the two photographs after
// those.
const INSURANCE = "e2e-insurance";
// And the checks of the agent's bills, after them all.
const CHECKS = "e2e-invoice-checks";
const OWN = `${FOLDER}/owner-questions.spec.ts`;
const RUN_WITH =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config";

/** Every folder of browser files but this piece's. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
}

// What only a file that asks or answers a question would name: the owner's
// page, the button that sends, and the classes of the staff's pane.
const ASKS = /\/portal\/ask|Send question|owner-question-/;

// protects=every other browser file meets a company in which no owner has asked a question: none names the owner's page, the button that sends a question or a class of the staff's pane; and this piece's file runs alone, by a config that changes the folder and nothing else, once, directly after its own script, which stands directly after the violations' run, and directly before the run of the vendors' invoices, which stands directly before the script that seeds two architectural requests, whose own run stands directly before the inbox's;
// fails_when=a browser file of another folder names one of the three; the folder holds another file or none; the config sets anything but `testDir`; or `make check` runs the file twice, never, or in another place;
// no_claim=the files are read as text: a file that came to the owner's page by the words of its link alone would not be seen. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of the owners' questions runs alone, after the violations' and before the vendors' invoices' and the inbox's", () => {
  expect(others()).toHaveLength(13);
  for (const folder of others()) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      expect(ASKS.test(read(`${folder}/${name}`)), `${folder}/${name}`).toBe(
        false,
      );
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual([
    "owner-questions.spec.ts",
  ]);
  expect(ASKS.test(read(OWN))).toBe(true);

  expect(
    code("playwright.owner-questions.config.ts")
      .trim()
      .split(/\s*\n\s*/),
  ).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    `export default defineConfig({ ...base, testDir: "${FOLDER}" });`,
  ]);

  const target = /^check:\n((?:\t.*\n)+)/m.exec(code("../Makefile"))?.[1] ?? "";
  const lines = target.split("\n").map((line) => line.trim());
  const own = `${RUN_WITH} playwright.owner-questions.config.ts`;
  expect(lines.filter((line) => line === own)).toHaveLength(1);
  const place = lines.indexOf(own);
  expect(lines[place - 1]).toBe("scripts/check_owner_questions.sh");
  expect(lines[place - 2]).toBe(`${RUN_WITH} playwright.violations.config.ts`);
  expect(lines[place + 1]).toBe(
    `${RUN_WITH} playwright.vendor-submissions.config.ts`,
  );
  expect(lines[place + 2]).toBe("scripts/check_architectural_requests.sh");
  expect(lines[place + 3]).toBe(
    `${RUN_WITH} playwright.architectural-requests.config.ts`,
  );
  expect(lines[place + 4]).toBe(`${RUN_WITH} playwright.insurance.config.ts`);
  expect(lines[place + 5]).toBe(`${RUN_WITH} playwright.inbox.config.ts`);
});

// protects=the four photographs of this piece are numbered after the last of the browser files before it, `119`, around the two of the vendors' invoices, whose file took `122` and `123` first, and the file holds a run to its list;
// fails_when=the file names another photograph than the four or one twice, no longer holds what a run took to its list, or another browser file but the four that took theirs later names a photograph numbered 120 or above but the reserve plans' 132 and 133, or those name others than 122 and 123, 126 to 129, 130 and 131, and 134 and 135;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the owners' questions names its four photographs", () => {
  const own = read(OWN);
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual([
    "120-owner-asked-question",
    "121-owner-question-staff",
    "124-owner-question-drafted-answer",
    "125-agents-homeowner-assistant-card",
  ]);
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  const numbersIn = (folder: string) =>
    files
      .readdirSync(`${WEB}/${folder}`)
      .flatMap((name) => [
        ...read(`${folder}/${name}`).matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g),
      ])
      .map((found) => Number(found[1]));
  const before = others().filter(
    (folder) => ![NEXT, LAST, INSURANCE, CHECKS].includes(folder),
  );
  expect(before).toHaveLength(9);
  // The reserve plans' file has 132 and 133, held by its own test.
  const numbers = before.flatMap(numbersIn);
  expect(Math.max(...numbers.filter((number) => number < 132))).toBe(119);
  expect(numbers.filter((number) => number > 131)).toEqual([132, 133]);
  expect(numbersIn(NEXT)).toEqual([122, 123]);
  expect(numbersIn(LAST)).toEqual([126, 127, 128, 129]);
  expect(numbersIn(INSURANCE)).toEqual([130, 131]);
  expect(numbersIn(CHECKS)).toEqual([134, 135]);
});
