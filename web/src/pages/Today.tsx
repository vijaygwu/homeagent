// The board of every association (docs/specs/m2-2-work-in-view.md), led by
// the work (docs/specs/u4-what-waits-first.md): what waits by kind, each a
// link to that kind on Work; then the associations in three groups, those
// with work first and the most work first, those with nothing waiting, and
// those with no books behind a button. It reads GET /api/work/board and
// writes nothing. A count carries its noun, and a month is written in
// words (docs/specs/u3-one-set-of-words.md).
import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { monthInWords } from "../dates";
import { BOARD_COUNT, BOOKS, pillOf } from "../states";
import { KINDS, type Kind, kindCount } from "../work";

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
 * in its address, and the kind where the page shows one. The one the answer
 * names is marked; while there is no answer, neither is.
 */
export function ScopeLinks({
  path,
  used,
  kind,
}: {
  path: string;
  /** The scope the server used, once it has answered. */
  used: Scope | undefined;
  /** The kind of work the page shows alone, which both links keep. */
  kind?: Kind;
}) {
  const kept = kind === undefined ? "" : `&kind=${kind}`;
  return (
    <p className="scope-links">
      {SCOPES.map((scope) => (
        <Link
          key={scope}
          to={`${path}?scope=${scope}${kept}`}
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

// What each of the three counts says of the associations it counts.
const COUNT_TEXT: Record<Square["state"], string> = {
  waiting: "with work waiting",
  clear: "with nothing waiting",
  no_books: "with no books yet",
};

/** A count of associations with its noun: "2 associations with work
 * waiting", and "1 association" for one. */
function countText(count: number, state: Square["state"]): string {
  const noun = count === 1 ? "association" : "associations";
  return `${count} ${noun} ${COUNT_TEXT[state]}`;
}

/** What waits by kind: each kind that has an item in the scope, in the
 * order of the kinds, as a link to Work on that kind. A link is no pill: a
 * pill is a state and is not pressed. */
function WhatWaits({
  totals,
  scope,
}: {
  totals: Board["totals"];
  scope: Scope;
}) {
  const waiting = KINDS.filter((kind) => (totals[kind] ?? 0) > 0);
  if (waiting.length === 0) {
    return <p className="status">Nothing waits.</p>;
  }
  return (
    <ul className="board-kinds" aria-label="What waits">
      {waiting.map((kind) => (
        <li key={kind}>
          <Link to={`/work?scope=${scope}&kind=${kind}`}>
            {kindCount(kind, totals[kind] ?? 0)}
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** One association. Only a square with work is a link: one with nothing
 * waiting or with no books would lead to a page that says so. */
function SquareOf({ square, scope }: { square: Square; scope: Scope }) {
  // Under All, an association that is the asker's own has a rule around it.
  const yours = scope === "all" && square.mine;
  const className = yours
    ? `square ${square.state} mine`
    : `square ${square.state}`;
  const words = (
    <>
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
      {yours && (
        <>
          {" "}
          <span className="visually-hidden">Yours</span>
        </>
      )}
    </>
  );
  return square.state === "waiting" ? (
    <Link
      className={className}
      to={`/work?association_id=${square.association_id}`}
    >
      {words}
    </Link>
  ) : (
    <div className={className}>{words}</div>
  );
}

/**
 * The associations of one state: a region named by its pill, which says how
 * many they are, and under it their squares. A group with no association is
 * not drawn, so no count of zero is written. With `folded` the squares
 * stand behind a button, which is closed when the page opens.
 */
function Group({
  state,
  squares,
  scope,
  folded = false,
}: {
  state: Square["state"];
  squares: Square[];
  scope: Scope;
  folded?: boolean;
}) {
  const pillId = useId();
  const [open, setOpen] = useState(false);
  if (squares.length === 0) {
    return null;
  }
  return (
    <section className="board-group" aria-labelledby={pillId}>
      <p className="board-counts">
        <span id={pillId} className={pillOf(BOARD_COUNT[state])}>
          {countText(squares.length, state)}
        </span>
        {folded && (
          <>
            {" "}
            <button
              type="button"
              className="quiet"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {open ? "Hide them" : "Show them"}
            </button>
          </>
        )}
      </p>
      {(!folded || open) && (
        <ul className="board">
          {squares.map((square) => (
            <li key={square.association_id}>
              <SquareOf square={square} scope={scope} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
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
    const { items, unplaced, scope, totals } = board.data;
    const inState = (state: Square["state"]) =>
      items.filter((square) => square.state === state);
    // The associations with work stand by the number of their items, the
    // most first. The sort keeps the answer's order, by name and then id,
    // for two with the same number.
    const waiting = inState("waiting").sort(
      (left, right) => right.waiting - left.waiting,
    );
    return (
      <>
        <WhatWaits totals={totals} scope={scope} />
        {unplaced !== 0 && (
          <p className="unplaced">
            <Link to="/work">
              {unplaced === 1
                ? "1 item belongs to no association"
                : `${unplaced} items belong to no association`}
            </Link>
          </p>
        )}
        <Group state="waiting" squares={waiting} scope={scope} />
        <Group state="clear" squares={inState("clear")} scope={scope} />
        <Group
          state="no_books"
          squares={inState("no_books")}
          scope={scope}
          folded
        />
      </>
    );
  }
}
