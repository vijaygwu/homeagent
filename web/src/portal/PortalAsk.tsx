import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { AssistantAnswer } from "../assistantAnswer";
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

// While a question is looked at, the page asks again every five seconds, and
// for one question at most this many times, which is two minutes.
const ASK_AGAIN_MS = 5_000;
const ASK_AGAIN_TIMES = 24;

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

// What the page says where a press of "Ask a person" was not carried out.
const PRESS_NOT_NEEDED =
  "This question has changed since you opened the page. It is shown here as it is now.";
const PRESS_GONE = "The question you opened is no longer shown to you.";
const PRESS_UNKNOWN =
  "We could not confirm that a person was asked. Try again: it will not be sent twice.";

function homeName({ unit }: PortalUnit): string {
  return `${unit.label}, ${unit.street}`;
}

/** The form: which home, the question, and the button that sends it. */
function AskForm({
  homes,
  suggested,
  company,
  onSignedOut,
}: {
  /** The homes the owner owns today: one at least. */
  homes: PortalUnit[];
  /** The questions the page offers as buttons, in the server's order. */
  suggested: string[];
  company: string;
  onSignedOut: () => void;
}) {
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState("");
  const [text, setText] = useState("");
  const [away, setAway] = useState(false);
  // What the page says of a question that was stored.
  const [sent, setSent] = useState<string | null>(null);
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
    setSent(null);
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
        // Whether it is with the staff is the server's to say.
        setSent(
          data.state === "with_staff" && data.answer === null
            ? `Your question was sent to the staff of ${company}.`
            : "Your question was sent.",
        );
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

  /** Puts a suggested question in the text box. Nothing is sent. */
  function suggest(words: string) {
    setText(words);
    setProblem(null);
    setSent(null);
    textField.current?.focus();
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
      {suggested.length > 0 && (
        <fieldset className="ask-suggested">
          <legend>Suggested questions</legend>
          {suggested.map((words) => (
            <button
              key={words}
              type="button"
              className="quiet"
              disabled={away}
              onClick={() => suggest(words)}
            >
              {words}
            </button>
          ))}
        </fieldset>
      )}
      {problem && (
        <p id="ask-problem" className="error" role="alert">
          {problem.text}
        </p>
      )}
      {sent && (
        <p className="status" role="status">
          {sent}
        </p>
      )}
      <button type="submit" disabled={away}>
        Send question
      </button>
    </form>
  );
}

/** Under an answer: the button that sends the question to a person. The
 * server stores the press once, however often it is sent. */
function AskPerson({
  questionId,
  onPress,
  onSettled,
  onSignedOut,
}: {
  questionId: string;
  /** A press is on its way: what an earlier one came to is not said. */
  onPress: () => void;
  /** The server's answer changes the question, which is then read again and
   * mostly shown without this button: what is said of it stands above. */
  onSettled: (changed: boolean) => void;
  onSignedOut: () => void;
}) {
  const queryClient = useQueryClient();
  const [away, setAway] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [signedOut, setSignedOut] = useState<SignedOut | null>(null);
  const sending = useRef(false);
  useLeaveWhenSignedOut(signedOut, onSignedOut);

  async function press() {
    if (sending.current) {
      return;
    }
    sending.current = true;
    setAway(true);
    setProblem(null);
    onPress();
    try {
      const { data, response } = await portalApi.POST(
        "/api/portal/questions/{question_id}/person",
        { params: { path: { question_id: questionId } } },
      );
      if (response.status === 401) {
        setSignedOut(new SignedOut());
        return;
      }
      if (response.status === 403) {
        await portalApi.GET("/api/auth/csrf").catch(() => undefined);
      }
      const changed = response.status === 409 || response.status === 404;
      if (data === undefined && !changed) {
        setProblem(PRESS_UNKNOWN);
      } else {
        onSettled(data === undefined);
        await queryClient.invalidateQueries({ queryKey: QUESTIONS_KEY });
      }
    } catch {
      setProblem(PRESS_UNKNOWN);
    } finally {
      sending.current = false;
      setAway(false);
    }
  }

  return (
    <div className="ask-person">
      <p>Did this not answer your question?</p>
      <button type="button" className="quiet" disabled={away} onClick={press}>
        Ask a person
      </button>
      {problem !== null && (
        <p className="error" role="alert">
          {problem}
        </p>
      )}
    </div>
  );
}

/** One question: its home and day, its words, and what became of it. An
 * answer is shown whatever the state, and what is left of the question
 * after it. */
function Question({
  question,
  company,
  changed,
  onChanged,
  onSignedOut,
}: {
  question: PortalQuestion;
  company: string;
  /** A press found that the question was not what the page showed. */
  changed: boolean;
  onChanged: (changed: boolean) => void;
  onSignedOut: () => void;
}) {
  const { state, answer, reply, may_ask_for_a_person: mayAsk } = question;
  const item = useRef<HTMLLIElement>(null);
  // A press was answered: once its button is gone, the keyboard's place is
  // put on the question.
  const settled = useRef(false);
  useEffect(() => {
    if (!mayAsk && settled.current) {
      settled.current = false;
      item.current?.focus();
    }
  }, [mayAsk]);
  return (
    <li ref={item} tabIndex={-1}>
      <p className="ask-note">
        Home {question.unit.label}, asked on {dayInWords(question.asked_on)}
      </p>
      <p className="ask-words">{question.text}</p>
      {state === "looking" && (
        <p>Looking for an answer. You can leave this page and come back.</p>
      )}
      {answer && <AssistantAnswer parts={answer.parts} asOf={answer.as_of} />}
      {state === "with_staff" &&
        (answer && !question.person_asked ? (
          <p>The rest of your question was sent to the staff of {company}.</p>
        ) : (
          <p>Sent to the staff of {company}. Their reply will be shown here.</p>
        ))}
      {changed && (
        <p className="error" role="alert">
          {PRESS_NOT_NEEDED}
        </p>
      )}
      {mayAsk && (
        <AskPerson
          questionId={question.id}
          onPress={() => onChanged(false)}
          onSettled={(was) => {
            settled.current = true;
            onChanged(was);
          }}
          onSignedOut={onSignedOut}
        />
      )}
      {state === "closed" && (
        <p>Closed by the staff of {company} without a written reply.</p>
      )}
      {reply && (
        <div className="ask-reply">
          <p className="ask-note">
            Reply from the staff of {company}, {dayInWords(reply.day)}
          </p>
          <p className="ask-words">{reply.text}</p>
        </div>
      )}
      {(reply || state === "closed") && (
        <p className="ask-note">Still need help? Ask a new question.</p>
      )}
    </li>
  );
}

/** What this login has asked, a page at a time, and the questions the page
 * offers. The form and the list share the one reading. While a question is
 * looked at it is asked again by itself, for so long. */
function useOwnQuestions(onSignedOut: () => void) {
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

  const looking = (questions.data?.pages ?? [])
    .flatMap((page) => page.items)
    .filter((question) => question.state === "looking")
    .map((question) => question.id)
    .join(" ");
  // How often each question was asked for again since the page was opened.
  const again = useRef(new Map<string, number>());
  const { refetch } = questions;
  useEffect(() => {
    if (looking === "") {
      return;
    }
    const timer = setInterval(() => {
      const still = looking
        .split(" ")
        .filter((id) => (again.current.get(id) ?? 0) < ASK_AGAIN_TIMES);
      if (still.length === 0) {
        clearInterval(timer);
        return;
      }
      for (const id of still) {
        again.current.set(id, (again.current.get(id) ?? 0) + 1);
      }
      // One that is on its way is left to arrive.
      void refetch({ cancelRefetch: false });
    }, ASK_AGAIN_MS);
    return () => clearInterval(timer);
  }, [looking, refetch]);
  return questions;
}

/** What this login has asked, newest first. */
function Questions({
  questions,
  company,
  onSignedOut,
}: {
  questions: ReturnType<typeof useOwnQuestions>;
  company: string;
  onSignedOut: () => void;
}) {
  // The question a press found changed. It may be gone from the list.
  const [changed, setChanged] = useState<string | null>(null);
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
      {changed !== null && !items.some(({ id }) => id === changed) && (
        <p className="error" role="alert">
          {PRESS_GONE}
        </p>
      )}
      {items.length === 0 ? (
        <p className="status">You have not asked a question yet.</p>
      ) : (
        <ul className="ask-list">
          {items.map((question) => (
            <Question
              key={question.id}
              question={question}
              company={company}
              changed={changed === question.id}
              onChanged={(was) => setChanged(was ? question.id : null)}
              onSignedOut={onSignedOut}
            />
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
 * Ask a question: the owner asks about a home they own today, and reads
 * here what they asked before, what the assistant answered and what the
 * staff replied. The page says that an automated assistant answers, from
 * what, and who has what it cannot answer. A question's, an answer's and a
 * reply's words are drawn as text and never set as HTML.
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
  const questions = useOwnQuestions(onSignedOut);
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
          An automated assistant answers from your association's documents and
          your account. It quotes them and adds nothing. What it cannot answer
          goes to the staff of {company}.
        </p>
        <p className="ask-line">
          For anything urgent, contact {company} directly. Questions here may
          not be read right away.
        </p>
        {form()}
        <h2 className="ask-heading">Your questions</h2>
        <Questions
          questions={questions}
          company={company}
          onSignedOut={onSignedOut}
        />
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
        suggested={questions.data?.pages[0]?.suggested ?? []}
        company={company}
        onSignedOut={onSignedOut}
      />
    );
  }
}
