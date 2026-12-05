// The tabs of one browser share one session of the vendor's portal, and no
// answer of the portal names a login. So a tab that shows one login's page
// cannot learn from what it reads that another login has signed in, or
// that the session was ended, in another tab. The tabs tell each other
// (docs/specs/c2-a-second-round-of-repairs.md, R4): a `BroadcastChannel`
// of the portal's own name carries one word, with no data, from the tab
// where a sign-in, a password set by a link or a sign-out was answered.
// A tab that hears it forgets what it cached and asks who is signed in.
//
// Nothing is kept in the browser's storage for it, and a channel is open
// only while the signed pages are drawn, but for the moment in which the
// page a link opens posts its one word. A window that has no
// `BroadcastChannel`, or refuses to make one, hears nothing and tells
// nothing, and the portal is as it was without one.
//
// The name is the vendor portal's own: the owner's portal has another,
// and neither hears the other.

/** The channel's name. */
const SESSION_CHANNEL = "homeagent.vendor-portal.session";

/** The one word the channel carries: who is signed in may have changed. */
const CHANGED = "changed";

/**
 * Open a channel of the portal's, and where `heard` is given, hand it
 * every word of another tab. A tab's own words are posted on the object
 * it listens on, which never hands a word to itself. Null where the
 * window has no `BroadcastChannel` or making one throws.
 */
export function openTabs(heard?: () => void): BroadcastChannel | null {
  try {
    if (typeof BroadcastChannel === "undefined") {
      return null;
    }
    const channel = new BroadcastChannel(SESSION_CHANNEL);
    if (heard !== undefined) {
      channel.onmessage = (event: MessageEvent) => {
        if (event.data === CHANGED) {
          heard();
        }
      };
    }
    return channel;
  } catch {
    return null;
  }
}

/** Say the word to the browser's other tabs, on a channel that is open.
 * With no channel, nothing is told. */
export function tellTabs(channel: BroadcastChannel | null): void {
  try {
    channel?.postMessage(CHANGED);
  } catch {
    // A channel that cannot post tells nothing: the other tabs learn of
    // the change at their next request, as they did without one.
  }
}

/** Close a channel that was opened here. */
export function closeTabs(channel: BroadcastChannel | null): void {
  try {
    channel?.close();
  } catch {
    // Nothing more can be done with it.
  }
}

/**
 * Say the word once, from a page that holds no channel of its own: the
 * page a link opens, which does not listen. A channel is made for the one
 * word, and closed as soon as the word is posted.
 */
export function tellTabsOnce(): void {
  const channel = openTabs();
  tellTabs(channel);
  closeTabs(channel);
}
