import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the questions owners ask in the portal, alone
// (docs/specs/m4-3-homeowner-assistant.md, "The gate"). `make check` runs
// it directly after scripts/check_owner_questions.sh, which stands directly
// after the violations' own file, and directly before the vendors' invoices'
// and then the inbox's: every file before the script meets a company with no
// question and an owner's page with none, and holds counts beside the side
// links that a question which waits would change. It asks two questions and
// has one answered and the other replied to, so of its own nothing waits; the
// script's four still do. The two files that run after it, the inbox's the
// last, open no question.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-owner-questions" });
