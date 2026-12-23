// Where the browser file of the insurance a vendor must carry stands, read
// from the files themselves (docs/specs/v3-insurance-required.md, "The demo
// and the gate"): every other browser file meets a company that requires
// nothing, and the vendors' certificates as they were loaded. So this file
// runs alone, directly before the inbox's, which opens two vendors this one
// leaves alone.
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

const FOLDER = "e2e-insurance";
const OWN = `${FOLDER}/insurance-required.spec.ts`;
const RUN_WITH =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config";

/** Every folder of browser files but this piece's. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
}

// What only a file that sets a requirement or records a certificate would
// name: the buttons that send, and the commands. "Record a certificate",
// which opens a form and sends nothing, is another file's to press.
const SENDS =
  /Set what is required|Record certificate|set_liability_requirement|record_insurance_certificate|record_vendor_insurance/;

// protects=every other browser file meets a company that requires nothing and the certificates that were loaded: none names a button that sends a requirement or a certificate, or one of their commands; and this piece's file runs alone, by a config that changes the folder and nothing else, once, directly after the architectural requests' run and directly before the inbox's, the last browser run but that of the checks of the agent's bills and the onboarding's;
// fails_when=a browser file of another folder names one of them; the folder holds another file or none; the file no longer reads its vendor from the Bills page, keeps the world's first vendor and the one with no tax form out of it, records a certificate below what is required and then one that is enough, or holds who is marked to what it was; the config sets anything but `testDir`; or `make check` runs the file twice, never, or in another place;
// no_claim=the files are read as text: a press written another way would not be seen, and a file that opens the form and presses nothing in it is allowed. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of the insurance a vendor must carry runs alone, directly before the inbox's", () => {
  expect(others()).toHaveLength(13);
  for (const folder of others()) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      expect(SENDS.test(read(`${folder}/${name}`)), `${folder}/${name}`).toBe(
        false,
      );
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual([
    "insurance-required.spec.ts",
  ]);
  const own = code(OWN);
  expect(SENDS.test(own)).toBe(true);
  for (const held of [
    "chooseVendor().firstVendorByKey",
    'one.state === "no_tax_form"',
    ".filter((one) => one.mark === null && !kept.includes(one.name))",
    'const LAST_DAY = "2031-06-01";',
    'name: "Set what is required", exact: true',
    'name: "Record certificate", exact: true',
    '"set_liability_requirement",',
    '"record_insurance_certificate",',
  ]) {
    expect(own, held).toContain(held);
  }
  // Who is marked is held before anything is sent, once the requirement is
  // set, and after the second certificate.
  expect(
    own.split("expect(await listedMarks()).toEqual(marked);").length - 1,
  ).toBe(3);

  expect(
    code("playwright.insurance.config.ts")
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
  const run = `${RUN_WITH} playwright.insurance.config.ts`;
  expect(lines.filter((line) => line === run)).toHaveLength(1);
  const place = lines.indexOf(run);
  expect(lines[place - 1]).toBe(
    `${RUN_WITH} playwright.architectural-requests.config.ts`,
  );
  expect(lines[place + 1]).toBe(`${RUN_WITH} playwright.inbox.config.ts`);
  // Fourteen runs of the browser in all, and this file's is the eleventh:
  // the inbox's and the onboarding's (docs/specs/m5-1-association-onboarding.md)
  // come after it.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(run)).toBe(10);
});

// protects=the two photographs of this file are numbered `130` and `131`, after every other browser file's but the two of the reserve plans and the two of the checks of the agent's bills, and the file holds a run to its list;
// fails_when=the file names another photograph than the two or one twice, no longer holds what a run took to its list, or another browser file names one numbered 130 or above but the reserve plans' 132 and 133 and the checks' 134 and 135;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the insurance a vendor must carry names its two photographs", () => {
  const own = read(OWN);
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual([
    "130-insurance-required",
    "131-vendor-insurance-below",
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
  // The reserve plans' file has 132 and 133, and that of the checks of the
  // agent's bills 134 and 135, each held by its own test.
  expect(Math.max(...elsewhere.filter((number) => number < 132))).toBe(129);
  expect(elsewhere.filter((number) => number > 131)).toEqual([
    132, 133, 134, 135,
  ]);
});
