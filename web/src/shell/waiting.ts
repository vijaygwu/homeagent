// How many things wait beside six links of the side navigation
// (docs/specs/u5-rows-that-name-the-thing.md): the one reading the shell
// asks for them, its key and when it is asked. The fourth count is the
// owners' emails that are not finished
// (docs/specs/m4-2-1-owner-emails.md), and the fifth the owners' questions
// that are not (docs/specs/m4-3-homeowner-assistant.md). A sixth figure,
// the invoices vendors sent that wait to be recorded
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md), is added to the invoice
// emails beside the one link of the two, and stands alone on its tab. The
// seventh is the architectural requests that wait for a decision
// (docs/specs/m2-3-architectural-requests.md).
//
// It is asked once, when the shell is first drawn, and once more whenever
// a page invalidates `WAITING_KEY`, which a page does after a command of
// its own that changes what waits, once for a run of commands. It is asked
// at no other time: not when a person moves between pages, not when the
// window is looked at again, not when the network comes back and not by a
// clock. So the answer is kept as fresh until a page says otherwise, and a
// reading that failed is not asked again by a page being drawn.
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";

export type Waiting = components["schemas"]["WaitingOut"];

/** The key the seven counts are kept under. A page whose command changes
 * what waits invalidates it. */
export const WAITING_KEY = ["work-waiting"] as const;

/** The seven counts, or nothing while the reading is on its way and when it
 * failed: the links work without them. This is the shell's, which asks. */
export function useWaiting(): Waiting | undefined {
  return useCounts(true);
}

/** The same seven, for a page inside the shell: what the shell's reading
 * holds, and never a request of the page's own. */
export function useWaitingHeld(): Waiting | undefined {
  return useCounts(false);
}

function useCounts(asks: boolean): Waiting | undefined {
  const waiting = useQuery({
    enabled: asks,
    queryKey: WAITING_KEY,
    queryFn: async (): Promise<Waiting> => {
      const { data, response } = await api.GET("/api/work/waiting");
      if (!data) {
        throw new Error(`GET /api/work/waiting answered ${response.status}`);
      }
      return data;
    },
    // Fresh until a page invalidates the key.
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    // A reading that failed is not asked again when the shell is drawn for
    // the next page.
    retryOnMount: false,
  });
  // A reading that failed gives nothing, also where an earlier one was
  // answered: a page asked again because what waits had changed, so the
  // numbers of before are not shown as the numbers of now.
  return waiting.isError ? undefined : waiting.data;
}
