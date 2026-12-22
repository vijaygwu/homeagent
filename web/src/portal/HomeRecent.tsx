import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { dayInWords } from "../dates";
import { OWN_CHANGE, OWN_QUESTION, pillClass, type State } from "../states";
import {
  type PortalChangePage,
  type PortalQuestionPage,
  portalApi,
} from "./client";
import { SignedOut, useLeaveWhenSignedOut } from "./readings";
import { PORTAL_DATA_KEY } from "./session";

const PAGE_SIZE = 50;
// How many a home shows, of both kinds together.
const SHOWN = 3;

/** One line of the card: a question or a request to change the home. */
type Line = {
  id: string;
  unitId: string;
  day: string;
  words: string;
  how: string;
  state: State;
  to: string;
};

/** The first page of what this login has asked and has asked to change.
 * The keys are the home's own: the two pages keep their lists page by page
 * under other keys, in another shape. A question or a request sent from one
 * of them makes everything of its list old, by the start of the key. */
export function useRecent(onSignedOut: () => void) {
  const questions = useQuery({
    queryKey: [PORTAL_DATA_KEY, "questions", "home"],
    queryFn: async (): Promise<PortalQuestionPage> => {
      const { data, response } = await portalApi.GET("/api/portal/questions", {
        params: { query: { limit: PAGE_SIZE } },
      });
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET questions answered ${response.status}`);
    },
  });
  const changes = useQuery({
    queryKey: [PORTAL_DATA_KEY, "changes", "home"],
    queryFn: async (): Promise<PortalChangePage> => {
      const { data, response } = await portalApi.GET(
        "/api/portal/architectural-requests",
        { params: { query: { limit: PAGE_SIZE } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET requests answered ${response.status}`);
    },
  });
  // Each by itself: one that failed for another reason hides no 401.
  useLeaveWhenSignedOut(questions.error, onSignedOut);
  useLeaveWhenSignedOut(changes.error, onSignedOut);

  const lines: Line[] = [
    ...(questions.data?.items ?? []).map((question) => ({
      id: question.id,
      unitId: question.unit.id,
      day: question.asked_on,
      words: question.text,
      how: "Asked",
      state: OWN_QUESTION[question.state],
      to: "/portal/ask",
    })),
    ...(changes.data?.items ?? [])
      // One that was sent again needs nothing more: the later stands for it.
      .filter((change) => change.sent_again_on === null)
      .map((change) => ({
        id: change.id,
        unitId: change.unit.id,
        day: change.sent_on,
        words: change.text,
        how: "Requested",
        state: OWN_CHANGE[change.state],
        to: "/portal/changes",
      })),
  ];
  return {
    // Newest first. Of one day each list keeps the order it was sent in.
    lines: lines.sort((a, b) => (a.day < b.day ? 1 : a.day > b.day ? -1 : 0)),
    failed:
      (questions.isError && questions.data === undefined) ||
      (changes.isError && changes.data === undefined),
  };
}

/** What the owner asked about one home, newest first, each with where it
 * stands. Nothing is drawn where the home has none. */
export function HomeRecent({
  unitId,
  recent,
}: {
  unitId: string;
  recent: ReturnType<typeof useRecent>;
}) {
  const lines = recent.lines
    .filter((line) => line.unitId === unitId)
    .slice(0, SHOWN);
  if (lines.length === 0 && !recent.failed) {
    return null;
  }
  return (
    <div className="home-card home-recent">
      <h2>Your questions and requests</h2>
      {lines.length > 0 && (
        <ul>
          {lines.map((line) => (
            <li className="home-line" key={line.id}>
              <Link to={line.to}>{line.words}</Link>
              <span className="home-note home-line-day">
                {line.how} {dayInWords(line.day)}
              </span>
              <span className={pillClass(line.state)}>{line.state.text}</span>
            </li>
          ))}
        </ul>
      )}
      {recent.failed && (
        <p className="home-note" role="status">
          Some of these could not load. Reload the page to try again.
        </p>
      )}
    </div>
  );
}
