import { defineConfig, devices } from "@playwright/test";

// Run in the `e2e` Compose service, against the `web` and `server` services
// that `make up` started and the world that `scripts/check_full_world.sh`
// loaded. `make check` does all three in that order.
//
// One worker, so the files run one after another, in the order of their
// names. Two of them change the bills of `assoc-001`: `bills.spec.ts` counts
// the bills that still offer Approve, and `invoice-inbox.spec.ts` approves a
// coding, which records one more open bill there. Run side by side, the
// count would depend on which got there first. In name order the bills test
// is done before the inbox test starts.
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  retries: 0,
  reporter: "line",
  use: {
    baseURL: process.env.E2E_BASE_URL,
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
