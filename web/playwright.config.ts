import { defineConfig, devices } from "@playwright/test";

// Run in the `e2e` Compose service, against the `web` and `server` services
// that `make up` started and the world that `scripts/check_full_world.sh`
// loaded. `make check` does all three in that order.
export default defineConfig({
  testDir: "e2e",
  retries: 0,
  reporter: "line",
  use: {
    baseURL: process.env.E2E_BASE_URL,
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
