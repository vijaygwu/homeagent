import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The owners' emails' own browser file, alone
// (docs/specs/m4-2-1-owner-emails.md). `make check` runs it after
// `scripts/check_owner_emails.sh` has loaded the world's owners' emails,
// which is after every file under `e2e/`, after the close desk's file and
// after the file of the agent that reads the photographs: those hold what
// waits, and meet the company they have always met, with no owner's
// email. They never meet this one, which the run of `playwright.config.ts`
// does not read. It finalizes a reply, sets an email aside and adds one,
// and the inbox's own file, which opens no owner's email, still runs
// after it, last.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-owner-emails" });
