import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of onboarding, alone
// (docs/specs/m5-1-association-onboarding.md, "The gate"). `make check` runs
// it last, directly after `scripts/check_onboarding.sh`, which adds one
// association more: every file before it meets the 50 of the world.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-onboarding" });
