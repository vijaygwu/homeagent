// The one place that hands a file to the browser
// (docs/specs/b1-the-boards-monthly-list.md). The bytes are made in the
// page, by `web/src/csv.ts`: nothing is asked of the server, and no other
// file of the screens makes such an object, an address for one or a link
// that saves.
//
// Nothing here builds a calendar object or reads a clock.

// How long the address is kept after the press, in milliseconds.
const KEPT_FOR = 60_000;

/**
 * Hands a file of comma-separated values to the browser under a name: an
 * object of that type made from the bytes, an address of the page's own
 * for it, and a link with the name, which is pressed. The address is given up
 * a minute after that.
 */
export function saveFile(name: string, bytes: Uint8Array<ArrayBuffer>): void {
  const file = new Blob([bytes], { type: "text/csv;charset=utf-8" });
  const address = URL.createObjectURL(file);
  try {
    const link = document.createElement("a");
    link.href = address;
    link.download = name;
    // The link stands in the page only for the press.
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
  } finally {
    // Not at once: a browser may read the address only after the press has
    // returned.
    window.setTimeout(() => URL.revokeObjectURL(address), KEPT_FOR);
  }
}
