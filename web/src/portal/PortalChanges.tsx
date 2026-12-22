import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import {
  type FormEvent,
  type RefObject,
  useEffect,
  useRef,
  useState,
} from "react";
import { Link } from "react-router";
import { ChangeDecision } from "../changeDecision";
import { dayInWords } from "../dates";
import { randomKey } from "../idempotency";
import { CHANGE_KIND, OWN_CHANGE, pillClass } from "../states";
import {
  type PortalChange,
  type PortalChangePage,
  type PortalMe,
  type PortalUnit,
  portalApi,
} from "./client";
import { homeInWords } from "./homeWords";
import { PortalHeader, type SignOut } from "./PortalHeader";
import { NO_HOME } from "./PortalHome";
import { SignedOut, useLeaveWhenSignedOut, usePortalUnits } from "./readings";
import { PORTAL_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

const PAGE_SIZE = 50;
// The most characters the server takes in a request.
const MAX_LENGTH = 2000;

// The owner's home keeps its first page of the same list under a key that
// begins with this one: a request that was sent makes both old.
const CHANGES_KEY = [PORTAL_DATA_KEY, "changes"];

type Kind = PortalChange["kind"];
const KINDS = Object.keys(CHANGE_KIND) as Kind[];

/** What stands in the form. */
type Draft = { unitId: string; kind: Kind | ""; text: string };
const EMPTY: Draft = { unitId: "", kind: "", text: "" };

/** What the page says of a request that was not sent, or may not have
 * been. */
type Problem = { text: string; field?: "home" | "kind" | "text" };

// No answer, or one that does not say what became of the request: the page
// cannot know whether it was stored, and says so. The same request goes
// under the same press, so it is stored once.
const UNKNOWN =
  "We could not confirm that your request was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";

/** The two refusals that say the earlier request is not what the page
 * showed. */
function hasChanged(code: string | undefined): boolean {
  return code === "cannot_be_followed" || code === "already_followed";
}

/** What the page says of an answer that is neither the request nor 401. */
function refusal(
  status: number,
  code: string | undefined,
  company: string,
): string {
  if (status === 409 && code === "too_many_today") {
    return `You have sent five requests today. You can send more tomorrow, or contact ${company} directly.`;
  }
  if (status === 409 && code === "login_disabled") {
    return `This login can no longer send requests. Contact ${company} directly.`;
  }
  if (status === 409 && hasChanged(code)) {
    return "This request has changed since you opened the page. It is shown here as it is now.";
  }
  if (status === 409 && code === "key_reuse_mismatch") {
    return "Your request was not accepted. Try again.";
  }
  if (status === 404) {
    return `This login cannot ask about that home today. Contact ${company} directly.`;
  }
  if (status === 422) {
    return "Your request was not accepted as it is written. Change it and try again.";
  }
  return UNKNOWN;
}

/** The form: which home, what is to change, how, and the button that sends
 * it. The page keeps what stands in it, since a request of the list can
 * put its own words there. */
function ChangeForm({
  homes,
  company,
  draft,
  follows,
  away,
  kindField,
  onDraft,
  onAway,
  onSent,
  onCancel,
  onSignedOut,
}: {
  /** The homes the owner owns today: one at least. */
  homes: PortalUnit[];
  company: string;
  draft: Draft;
  /** The earlier request this one follows. */
  follows: PortalChange | null;
  away: boolean;
  kindField: RefObject<HTMLSelectElement | null>;
  onDraft: (draft: Draft) => void;
  onAway: (away: boolean) => void;
  onSent: (stored: PortalChange) => void;
  onCancel: () => void;
  onSignedOut: () => void;
}) {
  const queryClient = useQueryClient();
  const [sent, setSent] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [signedOut, setSignedOut] = useState<SignedOut | null>(null);
  // Whether a request is away, for a second press that comes before the
  // button is drawn as one that cannot be pressed.
  const sending = useRef(false);
  // The press of each request that was sent since the last one that was
  // answered as stored, by all that it says.
  const presses = useRef(new Map<string, string>());
  const homeField = useRef<HTMLSelectElement>(null);
  const textField = useRef<HTMLTextAreaElement>(null);
  useLeaveWhenSignedOut(signedOut, onSignedOut);

  // What was said of one request is not said of the next that is opened.
  const followsId = follows?.id ?? null;
  useEffect(() => {
    if (followsId !== null) {
      setSent(false);
      setProblem(null);
    }
  }, [followsId]);

  // The home of an earlier request is not the owner's to change here.
  const fixed = follows?.unit ?? (homes.length === 1 ? homes[0]?.unit : null);
  // A choice that is no home of the owner's any more is no choice.
  const home =
    fixed ?? homes.find(({ unit }) => unit.id === draft.unitId)?.unit;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) {
      return;
    }
    setSent(false);
    if (home === undefined) {
      setProblem({ text: "Choose a home.", field: "home" });
      homeField.current?.focus();
      return;
    }
    if (draft.kind === "") {
      setProblem({ text: "Choose what you want to change.", field: "kind" });
      kindField.current?.focus();
      return;
    }
    // As the server stores it: with no white space around it.
    const words = draft.text.trim();
    if (words === "") {
      setProblem({ text: "Describe the change.", field: "text" });
      textField.current?.focus();
      return;
    }
    const asked = JSON.stringify([followsId, home.id, draft.kind, words]);
    const press = presses.current.get(asked) ?? randomKey();
    presses.current.set(asked, press);
    sending.current = true;
    onAway(true);
    setProblem(null);
    try {
      const { data, error, response } = await portalApi.POST(
        "/api/portal/architectural-requests",
        {
          body: {
            press_id: press,
            unit_id: home.id,
            kind: draft.kind,
            text: words,
            follows_id: followsId,
          },
        },
      );
      if (data) {
        presses.current.clear();
        setSent(true);
        onSent(data);
        void queryClient.invalidateQueries({ queryKey: CHANGES_KEY });
        return;
      }
      if (response.status === 401) {
        setSignedOut(new SignedOut());
        return;
      }
      // A refusal that is no JSON, as one for the CSRF token, is a text.
      const code =
        typeof error === "object" && error !== null && "error" in error
          ? error.error
          : undefined;
      if (code === "key_reuse_mismatch") {
        // The press stands for another request: this one needs its own.
        presses.current.delete(asked);
      }
      if (hasChanged(code)) {
        void queryClient.invalidateQueries({ queryKey: CHANGES_KEY });
      }
      if (response.status === 403) {
        // A missing or an old CSRF token is mended by nothing else here.
        await portalApi.GET("/api/auth/csrf").catch(() => undefined);
      }
      setProblem({ text: refusal(response.status, code, company) });
    } catch {
      setProblem({ text: UNKNOWN });
    } finally {
      sending.current = false;
      onAway(false);
    }
  }

  /** What a field says of itself where it is the one that is missing. */
  function marks(field: Problem["field"], also?: string) {
    const wrong = problem?.field === field;
    return {
      "aria-invalid": wrong,
      "aria-describedby":
        [also, wrong ? "changes-problem" : undefined]
          .filter(Boolean)
          .join(" ") || undefined,
    };
  }

  return (
    <form
      className="home-card changes-form"
      aria-label="Your request"
      onSubmit={submit}
      noValidate
    >
      {follows && (
        <p className="changes-follows">
          This follows your request of {dayInWords(follows.sent_on)}.
        </p>
      )}
      {fixed ? (
        <p>Your request is about {homeInWords(fixed)}.</p>
      ) : (
        <label>
          Home
          <select
            ref={homeField}
            value={home?.id ?? ""}
            disabled={away}
            {...marks("home")}
            onChange={(event) =>
              onDraft({ ...draft, unitId: event.target.value })
            }
          >
            <option value="">Choose a home</option>
            {homes.map(({ unit }) => (
              <option key={unit.id} value={unit.id}>
                {homeInWords(unit)}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        What do you want to change?
        <select
          ref={kindField}
          value={draft.kind}
          disabled={away}
          {...marks("kind")}
          onChange={(event) =>
            onDraft({ ...draft, kind: event.target.value as Draft["kind"] })
          }
        >
          <option value="">Choose one</option>
          {KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {CHANGE_KIND[kind]}
            </option>
          ))}
        </select>
      </label>
      <label htmlFor="changes-text">Describe the change</label>
      {/* Read-only and not disabled while a request is away, so that the
          keyboard's place is not lost. */}
      <textarea
        id="changes-text"
        ref={textField}
        rows={6}
        maxLength={MAX_LENGTH}
        value={draft.text}
        readOnly={away}
        {...marks("text", "changes-say changes-limit")}
        onChange={(event) => onDraft({ ...draft, text: event.target.value })}
      />
      <p id="changes-say" className="changes-note">
        Say where it is, its size, its materials and its colors. This page takes
        no drawings or samples: give those to {company} directly.
      </p>
      <p id="changes-limit" className="changes-note">
        At most 2,000 characters.
      </p>
      {problem && (
        <p id="changes-problem" className="error" role="alert">
          {problem.text}
        </p>
      )}
      {sent && (
        <p className="status" role="status">
          Your request was sent to the staff of {company}.
        </p>
      )}
      <div className="changes-buttons">
        <button type="submit" className="changes-button" disabled={away}>
          Send request
        </button>
        {follows && (
          <button
            type="button"
            className="changes-button"
            disabled={away}
            onClick={() => {
              setProblem(null);
              onCancel();
            }}
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

/** One request: where it stands, what it asks to change, when and for which
 * home, the owner's own words, and what was decided. */
function Change({
  change,
  company,
  sentAgainOn,
  mayFollow,
  away,
  onFollow,
}: {
  change: PortalChange;
  company: string;
  /** The day of the request that follows this one. */
  sentAgainOn: string | null;
  /** Whether the page has a form to open. */
  mayFollow: boolean;
  away: boolean;
  onFollow: (button: HTMLButtonElement) => void;
}) {
  const { decision, state } = change;
  const mark = OWN_CHANGE[state];
  return (
    <li className="home-card changes-request">
      <span className={pillClass(mark)}>{mark.text}</span>
      <h3>{CHANGE_KIND[change.kind]}</h3>
      <p className="changes-note">
        {homeInWords(change.unit)}, sent on {dayInWords(change.sent_on)}
      </p>
      {change.follows_sent_on && (
        <p className="changes-note">
          This follows your request of {dayInWords(change.follows_sent_on)}.
        </p>
      )}
      <p className="changes-words">{change.text}</p>
      <div className="changes-decision">
        <ChangeDecision
          outcome={state}
          decided_by={decision?.decided_by ?? null}
          decided_on={decision?.decided_on ?? null}
          text={decision?.text ?? null}
          section={decision?.section ?? null}
          association={change.association.name}
          company={company}
          corrects_shown_on={change.corrects_shown_on}
        />
        {sentAgainOn !== null ? (
          <p>You sent this again on {dayInWords(sentAgainOn)}.</p>
        ) : (
          change.may_send_again &&
          mayFollow && (
            <button
              type="button"
              className="changes-button"
              disabled={away}
              onClick={(event) => onFollow(event.currentTarget)}
            >
              {state === "denied" ? "Send a new request" : "Send it again"}
            </button>
          )
        )}
      </div>
    </li>
  );
}

/** What this login has asked to change, newest first, a page at a time. */
function useOwnChanges(onSignedOut: () => void) {
  const changes = useInfiniteQuery({
    queryKey: CHANGES_KEY,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<PortalChangePage> => {
      const { data, response } = await portalApi.GET(
        "/api/portal/architectural-requests",
        { params: { query: { limit: PAGE_SIZE, cursor: pageParam } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET requests answered ${response.status}`);
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
  useLeaveWhenSignedOut(changes.error, onSignedOut);
  return changes;
}

/**
 * Changes to your home: the owner asks their association to let them change
 * the outside of a home they own today, and reads here what was decided.
 * The page says that the association decides and the staff pass it on, and
 * shows no day to decide by. What the owner and the staff wrote is drawn as
 * text and never set as HTML.
 */
export function PortalChanges({
  owner,
  signOut,
  onSignedOut,
}: {
  owner: PortalMe;
  /** The two facts of a sign-out and the press, for the header. */
  signOut: SignOut;
  /** A request answered 401: the session ended without the owner. */
  onSignedOut: () => void;
}) {
  const units = usePortalUnits(onSignedOut);
  const changes = useOwnChanges(onSignedOut);
  const company = owner.company.name;
  const homes = units.data?.items ?? [];

  const [draft, setDraft] = useState(EMPTY);
  const [follows, setFollows] = useState<PortalChange | null>(null);
  const [away, setAway] = useState(false);
  // The requests followed from this page, with the day: they are shown so
  // at once, whether or not the list can be read again.
  const [followed, setFollowed] = useState<Record<string, string>>({});
  // What stood in the form before an earlier request was put there.
  const aside = useRef(EMPTY);
  const opener = useRef<HTMLButtonElement | null>(null);
  const kindField = useRef<HTMLSelectElement>(null);

  /** Opens the form on an earlier request's own words. One that is open
   * already keeps what the owner has changed since. */
  function follow(change: PortalChange, button: HTMLButtonElement) {
    if (follows?.id !== change.id) {
      if (follows === null) {
        aside.current = draft;
      }
      setFollows(change);
      setDraft({
        unitId: change.unit.id,
        kind: change.kind,
        text: change.text,
      });
    }
    opener.current = button;
    kindField.current?.focus();
  }

  function cancel() {
    setFollows(null);
    setDraft(aside.current);
    if (opener.current?.isConnected) {
      opener.current.focus();
    } else {
      // The request has changed since, and shows no button any more.
      kindField.current?.focus();
    }
  }

  function sent(stored: PortalChange) {
    if (follows !== null) {
      setFollowed((was) => ({ ...was, [follows.id]: stored.sent_on }));
      setFollows(null);
    }
    setDraft(EMPTY);
  }

  return (
    <>
      <PortalHeader owner={owner} signOut={signOut} />
      <main className="portal-changes">
        <h1>Changes to your home</h1>
        <p className="changes-back">
          <Link to="/portal">Back to your homes</Link>
        </p>
        <p className="changes-line">
          Your association decides whether the outside of a home may be changed.
          The staff of {company} pass your request on and show the decision
          here. Sending a request is not an approval.
        </p>
        <p className="changes-line">
          Your association's documents may set a time limit for the decision.
          This page does not show it: ask {company}.
        </p>
        {form()}
        <h2 className="changes-heading">Your requests</h2>
        {list()}
      </main>
    </>
  );

  function form() {
    if (units.isPending) {
      return <p className="status">{LOADING}</p>;
    }
    if (units.data === undefined) {
      return (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    if (homes.length === 0) {
      return <p className="status">{NO_HOME}</p>;
    }
    return (
      <ChangeForm
        homes={homes}
        company={company}
        draft={draft}
        follows={follows}
        away={away}
        kindField={kindField}
        onDraft={setDraft}
        onAway={setAway}
        onSent={sent}
        onCancel={cancel}
        onSignedOut={onSignedOut}
      />
    );
  }

  function list() {
    if (changes.isPending) {
      return <p className="status">{LOADING}</p>;
    }
    if (changes.data === undefined) {
      return (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    const items = changes.data.pages.flatMap((page) => page.items);
    return (
      <>
        {items.length === 0 ? (
          <p className="status">You have not sent a request yet.</p>
        ) : (
          <ul className="changes-list">
            {items.map((change) => (
              <Change
                key={change.id}
                change={change}
                company={company}
                sentAgainOn={
                  change.sent_again_on ?? followed[change.id] ?? null
                }
                mayFollow={homes.length > 0}
                away={away}
                onFollow={(button) => follow(change, button)}
              />
            ))}
          </ul>
        )}
        {changes.isError && (
          <p className="error" role="alert">
            {FAILED}
          </p>
        )}
        {changes.hasNextPage && (
          <button
            type="button"
            className="load-more changes-button"
            disabled={changes.isFetchingNextPage}
            onClick={() => changes.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
