// Where the browser file of the reserve plans stands, read from the files
// themselves (docs/specs/f1-reserve-fund-planner.md, "The gate"): it saves
// a plan, which adds an entry to the Audit log, and other browser files
// count that log's entries. So it stands last in the folder of the first
// run, whose files run in the order of their names.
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

const FOLDER = "e2e";
const OWN = "zzz-reserve-plan.spec.ts";

/** Every other file of every folder of browser files, by its path. */
function others(): string[] {
  return files
    .readdirSync(WEB)
    .filter((name) => /^e2e(-[a-z-]+)?$/.test(name))
    .flatMap((folder) =>
      files.readdirSync(`${WEB}/${folder}`).map((name) => `${folder}/${name}`),
    )
    .filter((path) => path !== `${FOLDER}/${OWN}`);
}

// protects=the browser file of the reserve plans runs after every other file of its folder, and no other browser file saves a plan or reads that there is none;
// fails_when=a file is added whose name comes after it, it is moved to another folder, or another browser file presses the button that saves a plan;
// no_claim=the files are read as text, and Playwright's own order is the names' with one worker, as its config says.
test("the browser file of the reserve plans stands last in its folder", () => {
  const specs = files
    .readdirSync(`${WEB}/${FOLDER}`)
    .filter((name) => name.endsWith(".spec.ts"))
    .sort();
  expect(specs.at(-1)).toBe(OWN);
  expect(read("playwright.config.ts")).toContain("workers: 1,");
  for (const path of others()) {
    expect(read(path), path).not.toMatch(
      /Save this plan|save_reserve_plan|Make a plan/,
    );
  }
});

// protects=the two photographs of this file are its own;
// fails_when=the file names another photograph than the two, no longer holds what a run took to its list, or another browser file names one of the two numbers;
// no_claim=what a photograph shows is judged by eye.
test("the browser file of the reserve plans names its two photographs", () => {
  const own = read(`${FOLDER}/${OWN}`);
  const numbered = /"(\d{2,3})-[a-z][a-z0-9-]*"/g;
  expect([...own.matchAll(numbered)].map(([name]) => name)).toEqual([
    '"132-reserve-plan-form"',
    '"133-reserve-plan-saved"',
  ]);
  expect(own).toContain("expect(taken).toEqual(NAMES);");
  const elsewhere = others().flatMap((path) =>
    [...read(path).matchAll(numbered)].map((found) => Number(found[1])),
  );
  expect(elsewhere).not.toContain(132);
  expect(elsewhere).not.toContain(133);
});
