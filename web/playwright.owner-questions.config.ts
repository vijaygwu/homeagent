import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the questions owners ask in the portal, alone
// (docs/specs/m4-3-homeowner-assistant.md, "The gate"). `make check` runs
// it directly after the violations' own file and directly before the
// vendors' invoices' and then the inbox's: every file before it meets a company with no question and an
// owner's page with none, and holds counts beside the side links that a
// question which waits would change. It asks one question and has it
// answered, so nothing it leaves waits, and the two files that run
// after it, the inbox's the last, open no question.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-owner-questions" });
