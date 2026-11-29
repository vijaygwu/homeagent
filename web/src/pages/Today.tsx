// The board of every association (docs/specs/m2-2-work-in-view.md): one
// square for each, saying whether anything waits there. It reads
// GET /api/work/board and writes nothing. A count carries its noun, and a
// month is written in words (docs/specs/u3-one-set-of-words.md).
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { monthInWords } from "../dates";
import { BOARD_COUNT, BOOKS, pillOf } from "../states";

type Board = components["schemas"]["BoardOut"];
type Square = components["schemas"]["BoardItemOut"];
export type Scope = Board["scope"];

const SCOPES: readonly Scope[] = ["mine", "all"];
const SCOPE_TEXT: Record<Scope, string> = { mine: "Mine", all: "All" };

/** The scope an address asks for; undefined when it asks for none, or for
 * one there is not. */
export function scopeOf(value: string | null): Scope | undefined {
  return SCOPES.find((scope) => scope === value);
}

/**
 * The two links that choose whose work is shown, to `path` with the scope
 * in its address. The one the answer names is marked; while there is no
 * answer, neither is.
 */
export function ScopeLinks({
  path,
  used,
}: {
  path: string;
  /** The scope the server used, once it has answered. */
  used: Scope | undefined;
}) {
  return (
    <p className="scope-links">
      {SCOPES.map((scope) => (
        <Link
          key={scope}
          to={`${path}?scope=${scope}`}
          aria-current={scope === used ? "page" : undefined}
        >
          {SCOPE_TEXT[scope]}
        </Link>
      ))}
    </p>
  );
}

/** What a square says of its association: the items that wait there are
 * counted with their noun. */
function stateText(square: Square): string {
  if (square.state === "no_books") {
    return BOOKS.no_books.text;
  }
  if (square.state === "clear") {
    return "Nothing waiting";
  }
  return square.waiting === 1
    ? "1 item waiting"
    : `${square.waiting} items waiting`;
}

/** How many of the squares are in a state. */
function inState(squares: Square[], state: Square["state"]): number {
  return squares.filter((square) => square.state === state).length;
}

// What each of the three counts says of the associations it counts.
const COUNT_TEXT: Record<Square["state"], string> = {
  waiting: "with work waiting",
  clear: "with nothing waiting",
  no_books: "with no books yet",
};

/** A count of associations with its noun: "2 associations with work
 * waiting", and "1 association" for one. */
function countText(squares: Square[], state: Square["state"]): string {
  const count = inState(squares, state);
  const noun = count === 1 ? "association" : "associations";
  return `${count} ${noun} ${COUNT_TEXT[state]}`;
}

export function Today() {
  const [searchParams] = useSearchParams();
  const asked = scopeOf(searchParams.get("scope"));

  const board = useQuery({
    // The scope is part of the key, so choosing the other fetches afresh.
    queryKey: ["work-board", asked ?? "default"],
    queryFn: async (): Promise<Board> => {
      // With no scope in the address none is asked for: the server chooses.
      const { data, response } = await api.GET("/api/work/board", {
        params: { query: { scope: asked } },
      });
      if (!data) {
        throw new Error(`GET /api/work/board answered ${response.status}`);
      }
      return data;
    },
  });

  return (
    <section>
      <h1>Today</h1>
      <ScopeLinks path="/today" used={board.data?.scope} />
      {content()}
    </section>
  );

  function content() {
    if (board.isPending) {
      return <p className="status">Loading the board…</p>;
    }
    if (board.isError) {
      return (
        <p className="error" role="alert">
          Could not load the board.{" "}
          <button type="button" onClick={() => board.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const { items, unplaced, scope } = board.data;
    return (
      <>
        {unplaced !== 0 && (
          <p className="unplaced">
            <Link to="/work">
              {unplaced === 1
                ? "1 item belongs to no association"
                : `${unplaced} items belong to no association`}
            </Link>
          </p>
        )}
        <p className="board-counts">
          <span className={pillOf(BOARD_COUNT.waiting)}>
            {countText(items, "waiting")}
          </span>{" "}
          <span className={pillOf(BOARD_COUNT.clear)}>
            {countText(items, "clear")}
          </span>{" "}
          <span className={pillOf(BOARD_COUNT.no_books)}>
            {countText(items, "no_books")}
          </span>
        </p>
        <ul className="board">
          {items.map((square) => (
            <li key={square.association_id}>
              <Link
                // Under All, an association that is the asker's own has a
                // rule around it.
                className={
                  scope === "all" && square.mine
                    ? `square ${square.state} mine`
                    : `square ${square.state}`
                }
                to={`/work?association_id=${square.association_id}`}
              >
                <span className="square-name">{square.name}</span>{" "}
                <span className="square-state">{stateText(square)}</span>
                {square.closed_through !== null && (
                  <>
                    {" "}
                    <span className="square-closed">
                      Closed through {monthInWords(square.closed_through)}
                    </span>
                  </>
                )}
                {scope === "all" && square.mine && (
                  <>
                    {" "}
                    <span className="visually-hidden">Yours</span>
                  </>
                )}
              </Link>
            </li>
          ))}
        </ul>
      </>
    );
  }
}
