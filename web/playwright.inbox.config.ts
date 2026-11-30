import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The inbox's own browser file, alone
// (docs/specs/i2-a-next-step-in-the-inbox.md). `make check` runs it last,
// after every other browser file and after the close desk's: it finishes
// the two emails of the inbox that need a person and records one more bill
// of `assoc-001`, and the files under `e2e/` meet an inbox whose two emails
// need a person, and never this one, which the run of
// `playwright.config.ts` does not read.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-inbox" });
