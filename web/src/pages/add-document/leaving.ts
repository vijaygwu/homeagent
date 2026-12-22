// Asks a person who presses a link away from the documents page while a
// pasted text is held (docs/specs/m5-1-association-onboarding.md, "The two
// forms"): it is not saved, and is kept in this tab's memory alone. The
// browser's Back is not asked about, and loses nothing either: `drafts.ts`
// keeps the text, and warns before a reload or a closed tab.
import { useEffect } from "react";
import { LEAVING } from "./words";

/** `path` is the page that holds the text: a link to it or to what is under
 * it asks nothing. */
export function useAskOnLeaving(held: boolean, path: string) {
  useEffect(() => {
    if (!held) {
      return;
    }
    const click = (event: MouseEvent) => {
      const link =
        event.target instanceof Element ? event.target.closest("a") : null;
      if (
        link === null ||
        link.target === "_blank" ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }
      const { origin, pathname } = new URL(link.href);
      // Another origin is another load, and has the browser's own warning.
      const stays =
        origin !== window.location.origin ||
        pathname === path ||
        pathname.startsWith(`${path}/`);
      if (!stays && !window.confirm(LEAVING)) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    // Before the router hears of the press.
    document.addEventListener("click", click, true);
    return () => document.removeEventListener("click", click, true);
  }, [held, path]);
}
