import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of three more kinds, alone
// (docs/specs/m4-7-3-three-more-kinds.md). `make check` runs it after
// `scripts/check_more_kinds.sh` has loaded the world's second files, the
// standards of upkeep with a rule line for weeds, mildew and mailboxes
// and one more round of photographs, and after the Inspection agent has
// read that round with a stand-in. That is after every file under `e2e/`,
// after the close desk's file, after the file of the agent that reads the
// photographs and after the owners' emails' file: those meet the company
// they have always met, with the three rule lines and the two rounds the
// world gives its first association, and never meet this one, which the
// run of `playwright.config.ts` does not read. It approves three proposed
// findings and makes one notice, and the inbox's own file, which opens no
// inspection, still runs after it, last.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-kinds" });
