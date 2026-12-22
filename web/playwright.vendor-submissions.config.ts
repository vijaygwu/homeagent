import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the invoices vendors send from their portal, alone
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The demo and the gate").
// `make check` runs it directly after the owners' questions' own file and
// directly before the inbox's: every file before it meets an inbox with no
// invoice from a vendor, and holds counts beside the side links that one
// which waits would change. It sends two invoices and has one recorded and
// the other returned, so nothing it leaves waits, and the inbox's own file,
// which opens no invoice from a vendor, still runs after it, last, and
// meets the count it always met.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-vendor-submissions" });
