import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of a violation that is followed, alone
// (docs/specs/s3-a-violation-followed.md, "The gate"). `make check` runs
// it directly after `scripts/check_violation_follow.sh` has run a worker
// that follows the violations of the loaded world and has left a proposed
// notice, waiting, for each one whose condition was seen again after its
// notice's day to put it right. That is after every file under `e2e/`,
// after the close desk's file, after the file of the agent that reads the
// photographs, after the owners' emails' file, after three more kinds'
// file and after the file of the agent that drafts replies: those meet a
// company in which no notice was proposed, and never meet this one, which
// the run of `playwright.config.ts` does not read. It approves one
// proposed notice, and the inbox's own file, which opens no inspection,
// still runs after it, last.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-violations" });
