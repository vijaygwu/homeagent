// Where the browser file of the invoices vendors send stands, read from
// the files themselves (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The
// demo and the gate"): every other browser file meets an inbox with no
// invoice from a vendor, and counts beside the side links that one which
// waits would change. So this file runs alone, after the owners'
// questions' own file and before the architectural requests' and the inbox's.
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

const FOLDER = "e2e-vendor-submissions";
const OWN = `${FOLDER}/vendor-submissions.spec.ts`;
const RUN_WITH =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config";

/** Every folder of browser files but this piece's. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
}

// What only a file that sends an invoice as a vendor, or finishes one,
// would name: the vendor's form, the button that sends, the two that
// return, and the two commands.
const SENDS =
  /form\.invoice-form|Send invoice|Return to the vendor|Return invoice|submit_vendor_invoice|return_vendor_submission/;

// protects=every other browser file meets a company to which no vendor has sent an invoice: none names the vendor's form, the button that sends one, the buttons that return one or either command; and this piece's file runs alone, by a config that changes the folder and nothing else, once, directly after the owners' questions' run and directly before the script that seeds two architectural requests, whose own run stands directly before that of the insurance a vendor must carry and then the inbox's, the last browser run but that of the checks of the agent's bills and the onboarding's;
// fails_when=a browser file of another folder names one of them; the folder holds another file or none; the file no longer chooses its vendor from the world's files, holds it apart from the vendors `zz-vendor-choice.ts` names, sends, records and returns; the config sets anything but `testDir`; or `make check` runs the file twice, never, or in another place;
// no_claim=the files are read as text: a press written another way would not be seen, and a file that opens the vendor's page of the form or the staff's tab and presses nothing is allowed. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of the vendors' invoices runs alone, after the owners' questions' and before the architectural requests' and the inbox's", () => {
  expect(others()).toHaveLength(13);
  for (const folder of others()) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      expect(SENDS.test(read(`${folder}/${name}`)), `${folder}/${name}`).toBe(
        false,
      );
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual([
    "vendor-submissions.spec.ts",
  ]);
  const own = code(OWN);
  for (const held of [
    'from "../e2e/zz-vendor-choice"',
    "const chosen = chooseVendor();",
    'const ASSOCIATION_KEY = "assoc-001";',
    'form.getByRole("button", { name: "Send invoice" }).click();',
    'record.getByRole("button", { name: "Record bill" }).click();',
    'pane.getByRole("button", { name: "Return invoice" }).click();',
    '"record_vendor_invoice",',
    '"return_vendor_submission",',
  ]) {
    expect(own, held).toContain(held);
  }

  expect(
    code("playwright.vendor-submissions.config.ts")
      .trim()
      .split(/\s*\n\s*/),
  ).toEqual([
    'import { defineConfig } from "@playwright/test";',
    'import base from "./playwright.config";',
    `export default defineConfig({ ...base, testDir: "${FOLDER}" });`,
  ]);

  const target = /^check:\n((?:\t.*\n)+)/m.exec(code("../Makefile"))?.[1] ?? "";
  const lines = target
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  const run = `${RUN_WITH} playwright.vendor-submissions.config.ts`;
  expect(lines.filter((line) => line === run)).toHaveLength(1);
  const place = lines.indexOf(run);
  expect(lines[place - 1]).toBe(
    `${RUN_WITH} playwright.owner-questions.config.ts`,
  );
  expect(lines[place + 1]).toBe("scripts/check_architectural_requests.sh");
  expect(lines[place + 2]).toBe(
    `${RUN_WITH} playwright.architectural-requests.config.ts`,
  );
  expect(lines[place + 3]).toBe(`${RUN_WITH} playwright.insurance.config.ts`);
  expect(lines[place + 4]).toBe(`${RUN_WITH} playwright.inbox.config.ts`);
  // Fourteen runs of the browser in all, and this file's is the ninth.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(run)).toBe(8);
});

// protects=the two photographs of this piece are numbered `122` and `123`, between the owners' questions' first two and its later two, and the file holds a run to its list;
// fails_when=the file names another photograph than the two or one twice, no longer holds what a run took to its list, or another browser file names one of the two numbers or one above 135;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the vendors' invoices names its two photographs", () => {
  const own = read(OWN);
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual([
    "122-vendor-invoice-record-form",
    "123-vendor-sends-invoice",
  ]);
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  const elsewhere = others().flatMap((folder) =>
    files
      .readdirSync(`${WEB}/${folder}`)
      .flatMap((name) => [
        ...read(`${folder}/${name}`).matchAll(/"(\d{2,3})-[a-z][a-z0-9-]*"/g),
      ])
      .map((found) => Number(found[1])),
  );
  // The owners' questions' file, which runs before this one, gained two more
  // once these two were taken, and the architectural requests', which runs
  // after it, has the four after those, that of the insurance a vendor must
  // carry the two after them, the reserve plans' the two after those,
  // and the checks' of the agent's bills the last two.
  expect(elsewhere).not.toContain(122);
  expect(elsewhere).not.toContain(123);
  expect([...elsewhere].sort((a, b) => a - b).slice(-11)).toEqual([
    125, 126, 127, 128, 129, 130, 131, 132, 133, 134, 135,
  ]);
});
