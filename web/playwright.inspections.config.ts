import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the agent that reads the photographs, alone
// (docs/specs/m4-7-2-photograph-reading.md). `make check` runs it after
// the close desk's file and after `scripts/check_photograph_readings.sh`
// has had the Inspection agent read the round of March of `assoc-001`
// with a stand-in for the model: the files under `e2e/` hold what waits
// and which runs there are, and meet the world they have always met, in
// which nothing was read and no proposal of a finding or of a closing
// waits. They never meet this one, which the run of `playwright.config.ts`
// does not read. The inbox's own file still runs after it, last.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-inspections" });
