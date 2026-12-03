import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The browser file of the agent that drafts replies to owners' emails,
// alone (docs/specs/m4-2-2-owner-reply-agent.md). `make check` runs it
// after `scripts/check_owner_reply_drafts.sh` has had the Owner reply
// agent draft, with a stand-in, the world's emails that nobody has
// finished. That is after every file under `e2e/`, after the close desk's
// file, after the file of the agent that reads the photographs, after the
// owners' emails' file and after three more kinds' file: those meet a
// company with no drafted reply and a sixth card on the Agents page whose
// counts hold nothing, and never meet this one, which the run of
// `playwright.config.ts` does not read. It finalizes four replies and sets
// two emails aside, and the inbox's own file, which opens no owner's
// email, still runs after it, last.
//
// Every setting is that config's. `testDir` alone is another folder.
export default defineConfig({ ...base, testDir: "e2e-owner-replies" });
