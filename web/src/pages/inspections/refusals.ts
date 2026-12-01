// What became of a command a form of the Inspections page sent, and what
// a refusal says (docs/specs/m4-7-1-inspections.md, "What a refusal
// says"): the one table of the page, code to words. No view writes a
// refusal's words itself.
//
// The file holds words and no state, draws nothing and sends nothing: a
// view hands `sent` the request it made through `web/src/api/client.ts`.

/** How a command a form sent ended. */
export type Sent<Result> =
  | { kind: "done"; result: Result }
  // The server answered, and nothing was carried out: its status and,
  // where the answer holds one, the command's code.
  | { kind: "refused"; status: number; code: string | undefined }
  // No answer came: the connection failed, so the result is not known.
  // Nothing more is sent until the reading has been asked again.
  | { kind: "unknown" };

/** What `api.POST` gives for a command, and for the endpoint that takes a
 * photograph's file in the place of its command. */
type Answered<Result> = {
  data?: { result: Result };
  error?: unknown;
  response: Response;
};

/** The command's code in an answer's body, if the body carries one. */
function codeOf(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

/**
 * How a command ended, from the request a view made:
 *
 *     const answer = await sent(
 *       api.POST("/api/commands/start_inspection_round", {
 *         body: { idempotency_key: key, payload },
 *       }),
 *     );
 *
 * A request that fails with no answer is `unknown`, and never thrown.
 */
export async function sent<Result>(
  request: PromiseLike<Answered<Result>>,
): Promise<Sent<Result>> {
  try {
    const { data, error, response } = await request;
    if (data) {
      return { kind: "done", result: data.result };
    }
    return { kind: "refused", status: response.status, code: codeOf(error) };
  } catch {
    return { kind: "unknown" };
  }
}

/** What a form says of a role that may not act: any answer of 403. */
export const NOT_ALLOWED = "Your role cannot do this.";

/** What a form says of every refusal the table does not list. */
export const NOT_SAVED = "Could not save. Try again.";

/** What a form says after a call with no answer, once the page's reading
 * has been asked again and was answered. */
export const NOT_KNOWN =
  "The result is not known. The page has been read again.";

/** The spec's table, code to words. Two codes that say one thing each
 * hold the words. */
export const REFUSALS: Record<string, string> = {
  round_exists: "This association already has a round for that day.",
  not_an_image: "That file is not a PNG picture.",
  not_a_world_picture:
    "Only a picture the made-up company already holds can be added.",
  image_too_large:
    "That picture has no size, or is wider or taller than 4,096 pixels.",
  duplicate: "This home already has that file in this round.",
  uploads_off: "Photographs cannot be added or withdrawn on this copy.",
  wrong_association: "That does not belong to this association.",
  no_such_section: "That document has no such section.",
  in_use:
    "This photograph holds a finding, is named by a notice or a closing, or has a proposal waiting, and stays.",
  already_withdrawn: "This photograph was withdrawn.",
  withdrawn: "This photograph was withdrawn.",
  no_rule: "No rule of this kind is in force for this association.",
  already_recorded: "This photograph already holds a finding of this kind.",
  shows_it_put_right:
    "This photograph was used to close a violation of this kind as put right.",
  not_after_cure:
    "A violation of this kind was put right at this home in the same round or a later one.",
  closed: "This violation is closed.",
  already_closed: "This violation is closed.",
  before_last_seen:
    "The notice cannot be dated before the day this was last seen.",
  letter_too_long: "The letter would be too long to store.",
  draft_changed:
    "Something was recorded since this draft was made. Read it again.",
  before_last_notice: "The notice cannot be dated before the notice before it.",
  wrong_home: "That photograph is of another home.",
  not_later: "That photograph was not taken after the last sighting.",
  still_seen: "That photograph holds a finding of this kind.",
  pickup_day:
    "That photograph was taken on the pickup day or the day before it, when containers may stand out.",
  // The codes that came with the agent that reads the photographs
  // (docs/specs/m4-7-2-photograph-reading.md).
  finding_waits:
    "A proposed finding of this kind waits on a later photograph. Decide it first.",
  premise_changed: "What this proposal rested on has changed. Reject it.",
  already_looked_at: "This photograph was marked as looked at already.",
  proposal_not_pending: "This proposal was decided already.",
};

/** What stands under the words of a refused approval, with **Reject**
 * beside it: a proposal whose command its handler refuses stays pending,
 * and can only be rejected. */
export const NO_LONGER =
  "This proposal can no longer be carried out. Reject it.";

// The codes of a refused approval that are not the word of the proposal's
// own command: somebody decided the proposal meanwhile, or the call's key
// was used for another call.
const NOT_THE_COMMANDS = ["proposal_not_pending", "key_reuse_mismatch"];

/** Whether a refused approval is one the proposal's own command refused,
 * so that the proposal still waits and can only be rejected: a refusal
 * with a code, but for a role that may not act, a proposal that somebody
 * decided meanwhile, a key used for another call, and a call that failed
 * on the server, which says nothing of the proposal. */
export function canOnlyBeRejected(refused: {
  status: number;
  code: string | undefined;
}): boolean {
  return (
    refused.status !== 403 &&
    refused.status < 500 &&
    refused.code !== undefined &&
    !NOT_THE_COMMANDS.includes(refused.code)
  );
}

/** The one form whose words for a code are not the table's: the form that
 * starts a round, where two calls at once for one day end `duplicate`. */
export type RefusingForm = "start_round";

/**
 * The words of a refusal: the page's words for a role that may not act,
 * the table's for a code it lists, and the page's words for anything
 * else. `duplicate` says that the home already has the file, but in the
 * form that starts a round, where it says what `round_exists` says: name
 * that form as `form` there, and nothing anywhere else.
 */
export function refusalWords(
  refused: { status: number; code: string | undefined },
  form?: RefusingForm,
): string {
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  const { code } = refused;
  if (code === undefined) {
    return NOT_SAVED;
  }
  if (form === "start_round" && code === "duplicate") {
    return REFUSALS.round_exists ?? NOT_SAVED;
  }
  return Object.hasOwn(REFUSALS, code)
    ? (REFUSALS[code] ?? NOT_SAVED)
    : NOT_SAVED;
}
