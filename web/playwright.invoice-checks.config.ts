import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the checks of the Invoice agent's bills, alone
// (docs/specs/a1-agent-track-record.md). `make check` runs it
// directly after `scripts/check_invoice_checks.sh`, which takes in the three
// emails it checks, and before onboarding's script and browser file, which
// end the gate: the inbox's own browser file counts exactly three emails, so
// three more may not be there before it.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-invoice-checks" });
