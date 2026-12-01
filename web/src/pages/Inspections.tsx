// The Inspections page of an association
// (docs/specs/m4-7-1-inspections.md, "The page"): the frame of its views.
// Under the title stand three links with addresses, in the `nav` named
// Inspections, as the Statements page has its six: Rounds, Violations and
// Rules. The view is the one the address names, and the link of its list
// is marked: a round under Rounds, a violation and a letter under
// Violations.
//
// The frame asks one reading, what the page opens on, and hands every
// view what it needs of it: whether a photograph may be added here, the
// rule lines that stand, the rounds, and how many violations there are of
// each state. It reads who is signed in from the session the app holds and
// asks nothing for it: a page drawn without one offers no button. It is
// drawn inside the shell, under the association's header, and names the
// association in no line of its own.
//
// The views are the files under `./inspections/`; `reading.ts` there holds
// the addresses, which no view writes by hand.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { api, type StaffUser } from "../api/client";
import { SESSION_KEY } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { Letter } from "./inspections/Letter";
import { Round } from "./inspections/Round";
import { Rounds } from "./inspections/Rounds";
import { Rules } from "./inspections/Rules";
import {
  type FrameProps,
  inspectionsKey,
  type Place,
  placeOf,
  type Inspections as Reading,
  roundsAddress,
  rulesAddress,
  violationsAddress,
} from "./inspections/reading";
import { Violations } from "./inspections/Violations";

type Role = StaffUser["role"];

// The roles the server lets carry out the seven commands of this page.
// The server decides; this only chooses who is offered a button.
const MAY_ACT: readonly Role[] = ["admin", "manager"];

/** The three links, in their order: the words of each, the views it is
 * marked on, and its address for an association. */
const LINKS: {
  words: string;
  views: readonly Place["view"][];
  address: (associationId: string) => string;
}[] = [
  { words: "Rounds", views: ["rounds", "round"], address: roundsAddress },
  {
    words: "Violations",
    views: ["violations", "letter"],
    address: (associationId) => violationsAddress(associationId),
  },
  { words: "Rules", views: ["rules"], address: rulesAddress },
];

export function Inspections() {
  const { pathname } = useLocation();
  // The view and the ids, from the path alone.
  const place = placeOf(pathname);
  const associationId = place?.associationId ?? "";
  const queryClient = useQueryClient();
  // Who is signed in, as the app's one session holds it. It is read and
  // never asked for: the app fills it before any page is drawn.
  const user = queryClient.getQueryData<StaffUser | null>(SESSION_KEY) ?? null;
  const mayAct = user !== null && MAY_ACT.includes(user.role);

  const reading = useQuery({
    queryKey: inspectionsKey(associationId),
    enabled: place !== null,
    queryFn: async (): Promise<Reading | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/inspections",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: no association of the company has that id, or
        // the address holds no id at all.
        return null;
      }
      throw new Error(`GET inspections answered ${response.status}`);
    },
  });

  return (
    <section
      className={
        place === null
          ? "inspections-page"
          : `inspections-page inspections-${place.view}`
      }
    >
      <h1>Inspections</h1>
      {place !== null && (
        <nav className="inspection-views" aria-label="Inspections">
          {LINKS.map((link) => (
            <Link
              key={link.words}
              to={link.address(place.associationId)}
              aria-current={
                link.views.includes(place.view) ? "page" : undefined
              }
            >
              {link.words}
            </Link>
          ))}
        </nav>
      )}
      {place !== null && content(place)}
    </section>
  );

  function content(at: Place) {
    if (reading.isPending) {
      return <p className="status">Loading the inspections…</p>;
    }
    // A reading that failed is shown as that, also where an earlier one
    // was answered: a view asked again after a command, and what it then
    // shows must not be what stood before.
    if (reading.isError) {
      return (
        <p className="error" role="alert">
          Could not load the inspections.{" "}
          <button type="button" onClick={() => reading.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (reading.data === null) {
      return <p className="status">No such association.</p>;
    }
    const handed: FrameProps = {
      associationId: at.associationId,
      reading: reading.data,
      user,
      mayAct,
      readAgain: async () => !(await reading.refetch()).isError,
      waitingChanged: () => {
        void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      },
    };
    switch (at.view) {
      case "rounds":
        return <Rounds {...handed} />;
      case "round":
        // A round keeps its own state: another's is not carried over.
        return <Round key={at.roundId} {...handed} roundId={at.roundId} />;
      case "violations":
        return <Violations {...handed} violationId={at.violationId} />;
      case "letter":
        return (
          <Letter
            key={`${at.violationId} ${at.number}`}
            {...handed}
            violationId={at.violationId}
            number={at.number}
          />
        );
      case "rules":
        return <Rules {...handed} />;
    }
  }
}
