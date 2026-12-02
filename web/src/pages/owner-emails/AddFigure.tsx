// The figures of a home's account, from which one is added to an answer
// of a reply (docs/specs/m4-2-1-owner-emails.md, "The reply's form"). It
// is offered only with a home chosen, and asks the home's sheet, which the
// server gives only for a home the sender owns today: the page holds
// nothing of that, and the command holds it again when the reply is
// finalized.
//
// A figure's text and its value are shown as the server sent them, a day
// among them. The six stand under the day they are of.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "../../api/client";
import { dayInWords } from "../../dates";
import { codeOf } from "./calls";
import type { HomeFigure, HomeSheet } from "./reading";
import { figureWords, NO_BOOKS, refusalWords } from "./words";

/** What the sheet's reading came to: the sheet, or the code it refused
 * with. */
type Read =
  | { kind: "sheet"; sheet: HomeSheet }
  | { kind: "refused"; code: string | undefined };

/** A home's sheet for the sender of an email. Where the command would
 * refuse a figure the reading answers 409 with the command's own code;
 * any other answer is a failure to load. */
async function readSheet(emailId: string, unitId: string): Promise<Read> {
  const { data, error, response } = await api.GET(
    "/api/owner-emails/{email_id}/home-sheet",
    { params: { path: { email_id: emailId }, query: { unit_id: unitId } } },
  );
  if (data) {
    return { kind: "sheet", sheet: data };
  }
  if (response.status === 409) {
    return { kind: "refused", code: codeOf(error) };
  }
  throw new Error(`GET home sheet answered ${response.status}`);
}

type Props = {
  emailId: string;
  unitId: string;
  /** Adds a figure, and closes the list. */
  onAdd: (figure: HomeFigure) => void;
  /** Closes the list. Nothing is added. */
  onClose: () => void;
};

export function AddFigure({ emailId, unitId, onAdd, onClose }: Props) {
  // The keyboard's place is put on the list's own button when it opens: a
  // figure is added by a press of its own.
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    close.current?.focus();
  }, []);

  const sheet = useQuery({
    queryKey: ["owner-email-home-sheet", emailId, unitId],
    // A figure is of the moment it was asked for: none is kept once the
    // list is closed, so that the list asks afresh each time it opens.
    gcTime: 0,
    queryFn: () => readSheet(emailId, unitId),
  });

  return (
    <div className="owner-email-figures">
      {figures()}
      <div className="form-buttons">
        <button type="button" className="quiet" ref={close} onClick={onClose}>
          Close the figures
        </button>
      </div>
    </div>
  );

  function figures() {
    if (sheet.isPending) {
      return <p className="status">Loading the figures…</p>;
    }
    if (sheet.isError) {
      return (
        <p className="error" role="alert">
          Could not load the figures.{" "}
          <button type="button" onClick={() => sheet.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (sheet.data.kind === "refused") {
      // An association with no books has no figures: the sentence stands
      // in their place. Any other refusal is said as the table says it.
      return sheet.data.code === "no_books" ? (
        <p className="status">{NO_BOOKS}</p>
      ) : (
        <p className="error" role="alert">
          {refusalWords({
            status: 409,
            code: sheet.data.code,
            detail: undefined,
          })}
        </p>
      );
    }
    const { as_of, figures: listed } = sheet.data.sheet;
    return (
      <>
        <p className="owner-email-as-of">Figures as of {dayInWords(as_of)}</p>
        <ul className="owner-email-figure-list">
          {listed.map((figure) => (
            <li key={figure.name}>
              <span className="owner-email-figure">
                {figureWords(figure.text, figure.value)}
              </span>{" "}
              <button type="button" onClick={() => onAdd(figure)}>
                Add this figure
              </button>
            </li>
          ))}
        </ul>
      </>
    );
  }
}
