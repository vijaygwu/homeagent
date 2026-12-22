import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the insurance a vendor must carry, alone
// (docs/specs/v3-insurance-required.md, "The demo and the gate").
// `make check` runs it directly before the inbox's: every file before it
// meets a company that requires nothing and the vendors' records as they
// were loaded. It sets a requirement, which stays and marks nobody, and it
// leaves every vendor's standing as it found it, so the inbox's own file
// still runs after it, last, and meets what it always met.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-insurance" });
