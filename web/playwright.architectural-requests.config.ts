import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the architectural requests, alone
// (docs/specs/m2-3-architectural-requests.md, "The gate"). `make check` runs
// it directly after `scripts/check_architectural_requests.sh`, which leaves
// two requests that wait, and directly before the inbox's: every file before
// the two meets a company with no request, and holds counts beside the side
// links and lines of Work that one which waits would change. The file decides
// the two first. The one request it leaves undecided was sent again, and the
// later is decided, so nothing it leaves waits, and no proposed day does.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({
  ...base,
  testDir: "e2e-architectural-requests",
});
