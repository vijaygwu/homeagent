import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useRef, useState } from "react";
import { Link } from "react-router";
import { dayInWords } from "../dates";
import { randomKey } from "../idempotency";
import {
  type PortalMe,
  type PortalQuestion,
  type PortalQuestionPage,
  type PortalUnit,
  portalApi,
} from "./client";
import { PortalHeader, type SignOut } from "./PortalHeader";
import {
  NO_HOME,
  SignedOut,
  useLeaveWhenSignedOut,
  usePortalUnits,
} from "./PortalHome";
import { PORTAL_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

const PAGE_SIZE = 50;
// The most characters the server takes in a question.
const MAX_LENGTH = 1000;

const QUESTIONS_KEY = [PORTAL_DATA_KEY, "questions"];

/** What the page says of a question that was not sent, or may not have
 * been. */
type Problem = { text: string; field?: "home" | "text" };

// No answer, or one that does not say what became of the question: the
// page cannot know whether it was stored, and says so. The same words for
// the same home go under the same press, so they are stored once.
const UNKNOWN =
  "We could not confirm that your question was sent. It may or may not have been. Try again without changing it: it will not be sent twice.";

/** What the page says of an answer that is neither the question nor 401. */
function refusal(
  status: number,
  code: string | undefined,
  company: string,
): string {
  if (status === 409 && code === "too_many_today") {
    return `You have asked ten questions today. You can ask more tomorrow, or contact ${company} directly.`;
  }
  if (status === 409 && code === "login_disabled") {
    return `This login can no longer ask questions. Contact ${company} directly.`;
  }
  if (status === 409) {
    return "Your question was not accepted. Try again.";
  }
  if (status === 404) {
    return `This login cannot ask about that home today. Contact ${company} directly.`;
  }
  if (status === 422) {
    return "Your question was not accepted as it is written. Change it and try again.";
  }
  if (status === 403) {
    return "Your question was not accepted. Try again, or reload the page.";
  }
  return UNKNOWN;
}

function homeName({ unit }: PortalUnit): string {
  return `${unit.label}, ${unit.street}`;
}

/** The form: which home, the question, and the button that sends it. */
function AskForm({
  homes,
  company,
  onSignedOut,
}: {
  /** The homes the owner owns today: one at least. */
  homes: PortalUnit[];
  company: string;
  onSignedOut: () => void;
}) {
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState("");
  const [text, setText] = useState("");
  const [away, setAway] = useState(false);
  const [sent, setSent] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [signedOut, setSignedOut] = useState<SignedOut | null>(null);
  // Whether a question is away, for a second press that comes before the
  // button is drawn as one that cannot be pressed.
  const sending = useRef(false);
  // The press of each question that was sent since the last one that was
  // answered as stored, by its home and its words.
  const presses = useRef(new Map<string, string>());
  const homeField = useRef<HTMLSelectElement>(null);
  const textField = useRef<HTMLTextAreaElement>(null);
  useLeaveWhenSignedOut(signedOut, onSignedOut);

  const only = homes.length === 1 ? homes[0] : undefined;
  // A choice that is no home of the owner's any more is no choice.
  const home = only ?? homes.find(({ unit }) => unit.id === chosen);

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
    // As the server stores it: with no white space around it.
    const words = text.trim();
    if (words === "") {
      setProblem({ text: "Write your question.", field: "text" });
      textField.current?.focus();
      return;
    }
    const asked = JSON.stringify([home.unit.id, words]);
    const press = presses.current.get(asked) ?? randomKey();
    presses.current.set(asked, press);
    sending.current = true;
    setAway(true);
    setProblem(null);
    try {
      const { data, error, response } = await portalApi.POST(
        "/api/portal/questions",
        { body: { press_id: press, unit_id: home.unit.id, text: words } },
      );
      if (data) {
        presses.current.clear();
        setText("");
        setSent(true);
        void queryClient.invalidateQueries({ queryKey: QUESTIONS_KEY });
        return;
      }
      if (response.status === 401) {
        setSignedOut(new SignedOut());
        return;
      }
      // A refusal that is no JSON, as one for the CSRF token, is a text.
      const code =
        typeof error === "object" && "error" in error ? error.error : undefined;
      if (code === "key_reuse_mismatch") {
        // The press stands for another question: this one needs its own.
        presses.current.delete(asked);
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
      setAway(false);
    }
  }

  return (
    <form className="ask-form" onSubmit={submit} noValidate>
      {only ? (
        <p>Your question is about {homeName(only)}.</p>
      ) : (
        <label className="ask-home">
          Home
          <select
            ref={homeField}
            value={home?.unit.id ?? ""}
            disabled={away}
            aria-invalid={problem?.field === "home"}
            aria-describedby={
              problem?.field === "home" ? "ask-problem" : undefined
            }
            onChange={(event) => setChosen(event.target.value)}
          >
            <option value="">Choose a home</option>
            {homes.map((one) => (
              <option key={one.unit.id} value={one.unit.id}>
                {homeName(one)}
              </option>
            ))}
          </select>
        </label>
      )}
      <label htmlFor="ask-text">Your question</label>
      {/* Read-only and not disabled while a question is away, so that the
          keyboard's place is not lost. */}
      <textarea
        id="ask-text"
        ref={textField}
        rows={5}
        maxLength={MAX_LENGTH}
        value={text}
        readOnly={away}
        aria-invalid={problem?.field === "text"}
        aria-describedby={
          problem?.field === "text" ? "ask-limit ask-problem" : "ask-limit"
        }
        onChange={(event) => setText(event.target.value)}
      />
      <p id="ask-limit" className="ask-note">
        At most 1,000 characters.
      </p>
      {problem && (
        <p id="ask-problem" className="error" role="alert">
          {problem.text}
        </p>
      )}
      {sent && (
        <p className="status" role="status">
          Your question was sent to the staff of {company}.
        </p>
      )}
      <button type="submit" disabled={away}>
        Send question
      </button>
    </form>
  );
}

/** One question: its home and day, its words, and what became of it. */
function Question({
  question,
  company,
}: {
  question: PortalQuestion;
  company: string;
}) {
  const { state, reply } = question;
  return (
    <li>
      <p className="ask-note">
        Home {question.unit.label}, asked on {dayInWords(question.asked_on)}
      </p>
      <p className="ask-words">{question.text}</p>
      {state === "with_staff" && (
        <p>Sent to the staff of {company}. Their reply will be shown here.</p>
      )}
      {state === "closed" && (
        <p>Closed by the staff of {company} without a written reply.</p>
      )}
      {state === "answered" && reply && (
        <div className="ask-reply">
          <p className="ask-note">
            Reply from the staff of {company}, {dayInWords(reply.day)}
          </p>
          <p className="ask-words">{reply.text}</p>
        </div>
      )}
      {state !== "with_staff" && (
        <p className="ask-note">Still need help? Ask a new question.</p>
      )}
    </li>
  );
}

/** What this login has asked, newest first, a page at a time. */
function Questions({
  company,
  onSignedOut,
}: {
  company: string;
  onSignedOut: () => void;
}) {
  const questions = useInfiniteQuery({
    queryKey: QUESTIONS_KEY,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<PortalQuestionPage> => {
      const { data, response } = await portalApi.GET("/api/portal/questions", {
        params: { query: { limit: PAGE_SIZE, cursor: pageParam } },
      });
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET questions answered ${response.status}`);
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
  useLeaveWhenSignedOut(questions.error, onSignedOut);

  if (questions.isPending) {
    return <p className="status">{LOADING}</p>;
  }
  if (questions.data === undefined) {
    return (
      <p className="error" role="alert">
        {FAILED}
      </p>
    );
  }
  const items = questions.data.pages.flatMap((page) => page.items);
  return (
    <>
      {items.length === 0 ? (
        <p className="status">You have not asked a question yet.</p>
      ) : (
        <ul className="ask-list">
          {items.map((question) => (
            <Question key={question.id} question={question} company={company} />
          ))}
        </ul>
      )}
      {questions.isError && (
        <p className="error" role="alert">
          {FAILED}
        </p>
      )}
      {questions.hasNextPage && (
        <button
          type="button"
          className="load-more"
          disabled={questions.isFetchingNextPage}
          onClick={() => questions.fetchNextPage()}
        >
          Load more
        </button>
      )}
    </>
  );
}

/**
 * Ask a question: the owner writes to the management company's staff about
 * a home they own today, and reads here what they asked before and what
 * the staff replied. A person answers, and the page says so. A question's
 * and a reply's words are drawn as text and never set as HTML.
 */
export function PortalAsk({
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
  const company = owner.company.name;

  return (
    <>
      <PortalHeader owner={owner} signOut={signOut} />
      <main className="portal-ask">
        <h1>Ask a question</h1>
        <p className="ask-line">
          <Link to="/portal">Back to your homes</Link>
        </p>
        <p className="ask-line">
          Ask the staff of {company}. Their reply will be shown on this page.
        </p>
        <p className="ask-line">
          For anything urgent, contact {company} directly. Questions here may
          not be read right away.
        </p>
        {form()}
        <h2 className="ask-heading">Your questions</h2>
        <Questions company={company} onSignedOut={onSignedOut} />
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
    if (units.data.items.length === 0) {
      return <p className="status">{NO_HOME}</p>;
    }
    return (
      <AskForm
        homes={units.data.items}
        company={company}
        onSignedOut={onSignedOut}
      />
    );
  }
}
