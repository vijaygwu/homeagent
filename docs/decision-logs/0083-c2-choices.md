# 0083: the builder's choices in clean-up piece 2, a second round of small repairs

Date: 2026-12-04
Decided by: the builder of `docs/specs/c2-a-second-round-of-repairs.md`, for every choice the spec left open. Each is the builder's and can be changed by the founder's session. None changes an answer of the server, what is kept in a browser's storage, a table, a command or a file outside the spec's list: where a choice would have, it is a stop in `docs/progress/c2-repairs.md` and not an item here.

The list is kept as the build goes. Items are added at the end and never renumbered.

## R1, the documents page

1. **The boolean is a constant of the component, `listed`**, worked out beside `shown`: `list.data !== undefined && list.data !== null`. The effect names it in its condition and in its dependencies, so that the hook's own rule of dependencies holds with no suppression.
2. **A Vitest test knows that the page was drawn with the document, before it lets the list answer, from the page's own cache.** The page shows nothing of a document while its list is away, so there is nothing in the page to wait for. The helper `drawnWithDocument` waits until the cache holds the document's answer and then for one timer of zero: the cache tells its listeners by a timer of zero that was set when the answer was stored, timers of one length run in the order they were set, and React draws a store's change in that timer's own turn. It names the page's key for a document, `["document", id]`, which the test file's `leave` already reaches past by clearing the cache.
3. **"A list read again" is `queryClient.refetchQueries` of the list's key, in the test.** The page itself reads its list again only after a failure; a browser that comes back on line reads it again by the cache's own rule, and the test does what that does.
4. **One Vitest test more than the criteria name**: the list that failed and is read on **Try again** after the document arrived, which "Proposed Change" says scrolls once. It fails on the code as it was.
5. **No test for the list answered 404.** Nothing could fail it: see the progress file.
6. **The browser test makes the order of the two answers itself.** It holds the request of the list back with `page.route`, waits until the document's answer is finished and the page has painted twice, reads that the page still says "Loading documents…" with no document drawn, and lets the list go on to the server. It opens the address from a blank page, so that the address is loaded and not only its part after `#` changed. It takes the declaration's last section, and first reads that this section is out of view while the page is at its top, so that "in view" can only be the scroll's doing. Its `no_claim` says what the two paints do not prove.
