// Where the browser file of the architectural requests stands, read from the
// files themselves (docs/specs/m2-3-architectural-requests.md, "The gate"):
// every other browser file meets a company with no request, and holds counts
// beside the side links and lines of Work that one which waits would change.
// So this file runs alone, after the vendors' invoices' own file and before
// the inbox's, directly after the script that seeds the two requests it
// decides first (docs/specs/m4-8-architectural-request-agent.md, "The demo
// and the gate").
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

const FOLDER = "e2e-architectural-requests";
const OWN = `${FOLDER}/architectural-requests.spec.ts`;
const RUN_WITH =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config";

/** Every folder of browser files but this piece's. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
}

// What only a file that asks to change a home, or decides one, would name:
// the owner's page and its button, the classes of the staff's pane and of
// the decision, and the two commands a person sends.
const ASKS =
  /\/portal\/changes|Send request|architectural-(pane|table|form)|change-decision|record_architectural_decide_by_day|decide_architectural_request/;

// The browser files that draw the pages from made-up answers and send no
// command: they may name the owner's page, which their home links to.
const DRAWN = /^zz-/;

// protects=every other browser file meets a company in which no owner has asked to change a home: none that reaches the real server names the owner's page, the button that sends, a class of the staff's pane or either command a person sends; none but this one names the fourth association or its manager; and this piece's file runs alone, by a config that changes the folder and nothing else, once, directly after its own script, which stands directly after the vendors' invoices' run, and directly before the run of the insurance a vendor must carry, after which the inbox's stays the last browser run but that of the checks of the agent's bills and the onboarding's;
// fails_when=a browser file of another folder names one of them; the folder holds another file or none; the file no longer works in `assoc-004`, decides the two seeded requests before it invites anyone, records a proposed day and two days by hand, fills in what to ask for, or corrects a decision; the config sets anything but `testDir`; or `make check` runs the file twice, never, or in another place;
// no_claim=the files are read as text: a press written another way would not be seen, and a file whose name begins `zz-` is passed over for the owner's page alone. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of the architectural requests runs alone, after the vendors' invoices' and before the inbox's", () => {
  expect(others()).toHaveLength(13);
  for (const folder of others()) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      const text = read(`${folder}/${name}`);
      const asks = DRAWN.test(name)
        ? text.replaceAll("/portal/changes", "")
        : text;
      expect(ASKS.test(asks), `${folder}/${name}`).toBe(false);
      expect(text, `${folder}/${name}`).not.toMatch(/assoc-004|manager4@/);
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual([
    "architectural-requests.spec.ts",
  ]);
  const own = code(OWN);
  expect(ASKS.test(own)).toBe(true);
  for (const held of [
    'const ASSOCIATION_KEY = "assoc-004";',
    'timezoneId: "UTC"',
    "await dayField.fill(dayFromToday(-1));",
    "await dayField.fill(dayFromToday(30));",
    'pane.getByRole("button", { name: "Correct this" }).click();',
    'const SEEDED_ROOF = "Replace the roof with standing seam metal in dark bronze.";',
    'const SEEDED_PERGOLA = "Add a pergola over the back patio.";',
    'card.getByRole("button", { name: "Record this day" }).click();',
    'card.getByRole("button", { name: "Ask for these" }).click();',
    "await another.click();",
    '"approve_proposal",',
    '"reject_proposal",',
    '"record_architectural_decide_by_day",',
    '"decide_architectural_request",',
  ]) {
    expect(own, held).toContain(held);
  }

  // The seeded two are decided first: the rest begins where nothing waits.
  const seededFirst = own.indexOf("await decidesTheSeeded(staff, company);");
  expect(seededFirst).toBeGreaterThan(0);
  expect(own.indexOf('{ name: "Invite", exact: true }')).toBeGreaterThan(
    seededFirst,
  );

  expect(
    code("playwright.architectural-requests.config.ts").replace(/\s+/g, " "),
  ).toBe(
    ` import { defineConfig } from "@playwright/test"; import base from "./playwright.config"; export default defineConfig({ ...base, testDir: "${FOLDER}", }); `.trimStart(),
  );

  const target = /^check:\n((?:\t.*\n)+)/m.exec(code("../Makefile"))?.[1] ?? "";
  const lines = target
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  const run = `${RUN_WITH} playwright.architectural-requests.config.ts`;
  expect(lines.filter((line) => line === run)).toHaveLength(1);
  const place = lines.indexOf(run);
  expect(lines[place - 1]).toBe("scripts/check_architectural_requests.sh");
  expect(lines[place - 2]).toBe(
    `${RUN_WITH} playwright.vendor-submissions.config.ts`,
  );
  expect(lines[place + 1]).toBe(`${RUN_WITH} playwright.insurance.config.ts`);
  expect(lines[place + 2]).toBe(`${RUN_WITH} playwright.inbox.config.ts`);
  // Fourteen runs of the browser in all, and this file's is the tenth.
  const runs = lines.filter((line) => line.includes("--profile e2e"));
  expect(runs).toHaveLength(14);
  expect(runs.indexOf(run)).toBe(9);
});

// protects=the four photographs of this file are numbered `126` to `129`, after every other browser file's but the two of the insurance a vendor must carry, which runs after it, the two of the reserve plans and the two of the checks of the agent's bills, and the file holds a run to its list;
// fails_when=the file names another photograph than the four or one twice, no longer holds what a run took to its list, or another browser file names one numbered 126 or above other than 130 to 135;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the architectural requests names its four photographs", () => {
  const own = read(OWN);
  const named = [...own.matchAll(/"(\d{2,3}-[a-z][a-z0-9-]*)"/g)].map(
    (found) => found[1],
  );
  expect(named).toEqual([
    "126-architectural-request-staff-form",
    "127-owner-change-approved-with-conditions",
    "128-architectural-request-found-in-documents",
    "129-architectural-request-ask-for-these",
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
  // The file of the insurance a vendor must carry runs after this one and
  // has the two after these, the reserve plans' file, held by its own test,
  // the two after them, and the checks of the agent's bills the last two.
  expect(elsewhere.filter((number) => number > 125).sort()).toEqual([
    130, 131, 132, 133, 134, 135,
  ]);
  expect(elsewhere).toContain(125);
});
