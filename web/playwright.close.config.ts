import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The close desk's own browser file, alone (docs/specs/m4-5-1-close-desk.md).
// `make check` runs it after every other browser file and after
// `scripts/check_close_desk.sh` has given January 2025 of `assoc-003` its
// books and prepared its close: the files under `e2e/` meet the world they
// have always met, in which `assoc-001` alone has books, and never this
// one, which the run of `playwright.config.ts` does not read.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-close" });
