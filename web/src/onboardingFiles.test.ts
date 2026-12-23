// Where the browser file of onboarding stands, read from the files
// themselves (docs/specs/m5-1-association-onboarding.md, "The gate"): every
// other browser file meets the 50 associations of the world, and this
// piece's script adds one more. So the script and the file it seeds for are
// the last two lines of `make check`.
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

const FOLDER = "e2e-onboarding";
const OWN = `${FOLDER}/onboarding.spec.ts`;
const RUN_WITH =
  "$(COMPOSE) --profile e2e run --rm e2e npx playwright test --config";

/** Every folder of browser files but this piece's. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name) && name !== FOLDER);
}

// What only a file that adds an association or a document, or has one read,
// would name: the demo's association, the buttons, and the commands.
const ONBOARDS =
  /Quillmere|Add an association|Save the document|Rule sheet|Confirm this group|create_association|record_document|request_sheet_reading|record_association_rules/;

// The browser files that draw the pages from made-up answers and send no
// command.
const DRAWN = /^zz-/;

// protects=every other browser file meets the world's 50 associations with nothing of this piece in them, and this piece's file runs alone, by a config that changes the folder and nothing else, once, as the last line of the gate, directly after its own script;
// fails_when=a browser file of another folder that reaches the server names the demo's association, a button or a command of this piece; the folder holds another file or none; the file no longer reads Quillmere Commons, confirms a group, settles the contradiction, changes a value, looks for what waits on Work, or adds an association and two documents of which one has a wrong number, or runs at one size alone; it takes a photograph; the config sets anything but `testDir`; or `make check` runs the script or the file twice, never, or in another place;
// no_claim=the files are read as text: a press written another way would not be seen, and a file whose name begins `zz-` is passed over. That Playwright runs what the file says is `make check`'s own run.
test("the browser file of onboarding runs alone and last, directly after its script", () => {
  expect(others()).toHaveLength(13);
  for (const folder of others()) {
    for (const name of files.readdirSync(`${WEB}/${folder}`)) {
      if (!DRAWN.test(name)) {
        expect(
          ONBOARDS.exec(code(`${folder}/${name}`)),
          `${folder}/${name}`,
        ).toBeNull();
      }
    }
  }
  expect(files.readdirSync(`${WEB}/${FOLDER}`)).toEqual(["onboarding.spec.ts"]);
  const own = code(OWN);
  expect(ONBOARDS.test(own)).toBe(true);
  for (const held of [
    'const QUILLMERE = "Quillmere Commons";',
    "const WIDE = { width: 1440, height: 960 };",
    "const NARROW = { width: 390, height: 844 };",
    'await confirms(page, "Money owed");',
    '"This one stands: $50.00"',
    '"Keep this change"',
    'await page.goto("/work");',
    'name: "Add its documents"',
    'name: "Use 3"',
    "await expect(save).toBeDisabled();",
  ]) {
    expect(own, held).toContain(held);
  }
  // It takes no photograph, so the numbers of the others' stay theirs.
  expect(own).not.toMatch(/screenshot|"\d{2,3}-[a-z]/);

  expect(code("playwright.onboarding.config.ts").replace(/\s+/g, " ")).toBe(
    ` import { defineConfig } from "@playwright/test"; import base from "./playwright.config"; export default defineConfig({ ...base, testDir: "${FOLDER}" }); `.trimStart(),
  );

  const target = /^check:\n((?:\t.*\n)+)/m.exec(code("../Makefile"))?.[1] ?? "";
  const lines = target
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  const run = `${RUN_WITH} playwright.onboarding.config.ts`;
  const script = "scripts/check_onboarding.sh";
  expect(lines.filter((line) => line === run)).toHaveLength(1);
  expect(lines.filter((line) => line === script)).toHaveLength(1);
  expect(lines.slice(-3)).toEqual([
    `${RUN_WITH} playwright.invoice-checks.config.ts`,
    script,
    run,
  ]);
});

// protects=`make check-prod` compares what each name was read as: this piece's counts once took the name of the answer sheets' count, and the check could then never pass;
// fails_when=the check of the database in `scripts/check_prod.sh` gives one name two values, outside the lines that are further in than its first block;
// no_claim=that the counts are right is `make check-prod`'s own run.
test("the check of the production database gives no name two values", () => {
  const script = read("../scripts/check_prod.sh");
  const check = script.slice(
    script.indexOf("\nimport datetime, json"),
    script.indexOf("\nsys.exit("),
  );
  const names = [...check.matchAll(/^(?: {4})?([a-z_0-9]+) = /gm)].map(
    (found) => found[1],
  );
  expect(names.length).toBeGreaterThan(40);
  expect(names.filter((name, at) => names.indexOf(name) !== at)).toEqual([]);
});

// protects=the count of associations that the smoke test holds is never let go by a setting that is empty or is no count: `Number("")` is 0, and a missing variable of a script would otherwise hold a count nobody meant;
// fails_when=the smoke test reads `E2E_ASSOCIATIONS` and does not first fail on what is not a positive whole number;
// no_claim=read as text: the smoke test itself runs in `make check` and `make check-prod`.
test("the smoke test fails on a count of associations that is no count", () => {
  const smoke = code("e2e/smoke.spec.ts").replace(/\s+/g, " ");
  expect(smoke).toContain(
    'const ASSOCIATIONS_GIVEN = process.env.E2E_ASSOCIATIONS ?? "50";',
  );
  const guard =
    /expect\(ASSOCIATIONS_GIVEN, [^)]*\)\.toMatch\( ?\/([^/]+)\//.exec(smoke);
  expect(guard).not.toBeNull();
  // It stands before anything is opened.
  expect(guard?.index).toBeLessThan(smoke.indexOf("page.goto("));
  const count = new RegExp(guard?.[1] ?? "");
  for (const good of ["1", "50", "51"]) {
    expect(count.test(good), good).toBe(true);
  }
  for (const bad of ["", " ", "0", "-1", "5.5", "fifty", "50 "]) {
    expect(count.test(bad), bad).toBe(false);
  }
});

// protects=a script of the gate holds counts that were worked out, and none that is marked as still to be;
// fails_when=one of this piece's two scripts carries a mark of a count that waits for a run;
// no_claim=that the counts are right is each script's own run.
test("no count of this piece's scripts waits for a run", () => {
  for (const script of ["check_prod.sh", "check_onboarding.sh"]) {
    expect(read(`../scripts/${script}`), script).not.toContain("TODO-RUN");
  }
});
