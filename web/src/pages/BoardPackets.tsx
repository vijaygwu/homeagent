// The board packets of an association: the list of them, and the form that
// makes one, which waits behind a button and says which version it would
// make (docs/specs/u4-what-waits-first.md). With `?make=YYYY-MM` in the
// address the form opens on that month.
//
// The page also says what waits and what is missing
// (docs/specs/u5-rows-that-name-the-thing.md): a line for each month whose
// drafted report waits for a decision, which leads to that draft, and a row
// for every closed month, also for one that has no packet yet.
//
// Last on the page, where a month is closed, stands what boards commonly
// review, for a closed month (docs/specs/b1-the-boards-monthly-list.md).
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { randomKey } from "../idempotency";
import { useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { BoardList } from "./BoardList";
import { makerText, monthInWords, utcDay } from "./packetText";

type PacketList = components["schemas"]["BoardPacketList"];
type PacketItem = components["schemas"]["BoardPacketItemOut"];
type Period = components["schemas"]["PeriodOut"];
type Payload = components["schemas"]["MakeBoardPacketPayload"];
type Role = StaffUser["role"];

// What boards commonly review is drawn by `BoardList.tsx`, which reads
// this file for the key and the address of a packet: each of the two files
// reads the other, and neither uses the other before a page is drawn.

// The roles the server lets make a packet. The server decides; this only
// chooses who is shown the button that opens the form.
const MAY_MAKE: readonly Role[] = ["admin", "accountant", "manager"];

/** The most characters a note may hold. */
export const MAX_NOTE_LENGTH = 5000;

const NOT_CLOSED = "That month is not closed.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_MADE = "The packet could not be made.";
const NOT_KNOWN = "The result is not known.";

/**
 * The key every cached answer about an association's packets starts with:
 * the list is kept under it, and each packet under it and the packet's id.
 * Removing everything that starts with it makes both be read afresh.
 */
export function packetsKey(associationId: string): string[] {
  return ["board-packets", associationId];
}

/** Where a packet is shown. */
export function packetPath(associationId: string, packetId: string): string {
  return `/associations/${associationId}/board-packets/${packetId}`;
}

/** One call of the command: the key it goes out under, and what it sends. */
type Call = { key: string; payload: Payload };

/** How a call ended. */
type Answer =
  | { kind: "executed"; packetId: string }
  | { kind: "refused"; message: string }
  // No answer came, or one that says nothing of the command: the packet may
  // or may not have been made.
  | { kind: "unknown" };

/** The command's error code in an answer's body, if the body carries one. */
function errorCode(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

async function postPacket(call: Call): Promise<Answer> {
  let status: number;
  let code: string | undefined;
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/make_board_packet",
      { body: { idempotency_key: call.key, payload: call.payload } },
    );
    if (data) {
      return { kind: "executed", packetId: data.result.board_packet_id };
    }
    status = response.status;
    code = errorCode(error);
  } catch {
    return { kind: "unknown" };
  }
  if (status === 403) {
    return { kind: "refused", message: NOT_ALLOWED };
  }
  if (code !== undefined) {
    return {
      kind: "refused",
      message:
        code === "period_open"
          ? NOT_CLOSED
          : `The packet could not be made: ${code}`,
    };
  }
  if (status >= 400 && status < 500) {
    return { kind: "refused", message: NOT_MADE };
  }
  // An answer of 500 or more with no code, such as a gateway's.
  return { kind: "unknown" };
}

/** How many more characters the note box takes. */
function charactersLeft(typed: number): string {
  const left = MAX_NOTE_LENGTH - typed;
  return left === 1
    ? "1 character left"
    : `${left.toLocaleString("en-US")} characters left`;
}

/** The address of the drafted report of one month, where that month's
 * draft stands alone. */
function draftPath(associationId: string, month: string): string {
  return `/associations/${associationId}/board-packets/reports?period=${month}`;
}

/**
 * The table of the packets, by month: every closed month of the
 * association, the latest first, and with them the month of any packet the
 * page does not hold as closed, in its place. A month that has packets
 * holds their rows in the order the list gave them, the highest version
 * first, so its first row is its latest packet. A month with none holds one
 * row that says so. With no closed month and no packet there is no table.
 */
function PacketTable({
  associationId,
  items,
  closed,
}: {
  associationId: string;
  items: PacketItem[];
  /** The association's closed months. */
  closed: Period[];
}) {
  if (items.length === 0 && closed.length === 0) {
    return <p className="status">No packet yet.</p>;
  }
  // A month is written YYYY-MM, so the order of the texts is the order of
  // the months.
  const months = Array.from(
    new Set([
      ...closed.map((period) => period.label),
      ...items.map((item) => item.period.label),
    ]),
  ).sort((left, right) => (left < right ? 1 : -1));
  return (
    <div className="table-card">
      <table className="packets" aria-label="Board packets">
        <thead>
          <tr>
            <th scope="col">Month</th>
            <th scope="col" className="number">
              Version
            </th>
            <th scope="col">Made</th>
            <th scope="col">By</th>
            <th scope="col">Note</th>
          </tr>
        </thead>
        <tbody>
          {months.map((month) => {
            const ofMonth = items.filter((item) => item.period.label === month);
            if (ofMonth.length === 0) {
              // A closed month with no packet: the month as text, since
              // there is nothing to open, and one cell across the other
              // four.
              return (
                <tr key={month}>
                  <td>{monthInWords(month)}</td>
                  <td className="no-packet" colSpan={4}>
                    No packet yet
                  </td>
                </tr>
              );
            }
            return ofMonth.map((item) => (
              <tr key={item.id}>
                <td>
                  <Link
                    className="row-link"
                    to={packetPath(associationId, item.id)}
                  >
                    {monthInWords(item.period.label)}
                  </Link>
                </td>
                <td className="number">{item.version}</td>
                {/* The UTC day the packet was made, in words. */}
                <td>{dayInWords(utcDay(item.made_at))}</td>
                <td>{makerText(item.made_by)}</td>
                <td>{item.has_note ? "With a note" : ""}</td>
              </tr>
            ));
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Which version a packet of a month would be: the month in words, the
 * highest version of it in the list the page holds, and the next number.
 * Null for a month with no packet in that list. The command numbers the
 * version, as it does; this says which, and asks nothing. */
function versionText(month: string, items: PacketItem[]): string | null {
  const versions = items
    .filter((item) => item.period.label === month)
    .map((item) => item.version);
  if (versions.length === 0) {
    return null;
  }
  const highest = Math.max(...versions);
  return `${monthInWords(month)} already has version ${highest}. This makes version ${highest + 1}.`;
}

/** The form that makes a packet for one of the closed months. It is drawn
 * only while it is open, and keeps nothing once it is closed. */
function PacketForm({
  associationId,
  closed,
  items,
  startOn,
  onMade,
  onCancel,
}: {
  associationId: string;
  /** The association's closed months, the latest first. */
  closed: Period[];
  /** The packets the page holds, for the sentence of the version. */
  items: PacketItem[];
  /** The month the form opens on; null for the latest closed month. */
  startOn: string | null;
  /** Called with the packet that was made, to go to it. */
  onMade: (packetId: string) => void;
  /** Closes the form. Nothing is sent, and what was typed is gone. */
  onCancel: () => void;
}) {
  const queryClient = useQueryClient();
  // The form's first field: the keyboard's place is put there when the
  // form opens.
  const first = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  // The month chosen; until one is, the month the form opened on, or the
  // latest closed month.
  const [month, setMonth] = useState<string | null>(startOn);
  const [note, setNote] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A call whose result is not known. Until it is, nothing else is sent:
  // the same call goes out again under the same key, so that the server
  // finds the packet it already made or makes it now, and never makes two.
  const [unanswered, setUnanswered] = useState<Call | null>(null);

  const chosen =
    month !== null && closed.some((period) => period.label === month)
      ? month
      : (closed[0]?.label ?? "");
  const locked = busy || unanswered !== null;

  async function send(call: Call) {
    setBusy(true);
    setMessage(null);
    const answer = await postPacket(call);
    if (answer.kind === "executed") {
      // Every cached answer about the association's packets goes, the list
      // and each packet, so that both are read afresh: every earlier
      // version of that month now names a newer one.
      queryClient.removeQueries({ queryKey: packetsKey(associationId) });
      // A packet that was made changes what waits: the count beside the
      // side links is asked again.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      onMade(answer.packetId);
      return;
    }
    if (answer.kind === "unknown") {
      setUnanswered(call);
    } else {
      setUnanswered(null);
      setMessage(answer.message);
    }
    setBusy(false);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (locked || chosen === "") {
      return;
    }
    // A NUL character cannot be recorded by the server, so none is sent.
    // What is left is trimmed, and an empty note is no note.
    const text = note.replaceAll("\u0000", "").trim();
    // Each press is a new call, under a new key: a second press that was
    // meant makes the next version.
    return send({
      key: randomKey(),
      payload: {
        association_id: associationId,
        period: chosen,
        note: text === "" ? null : text,
      },
    });
  }

  function tryAgain() {
    if (busy || unanswered === null) {
      return;
    }
    return send(unanswered);
  }

  const version = versionText(chosen, items);

  return (
    <form className="packet-form" onSubmit={submit}>
      <h2 className="packet-form-heading">Make a packet</h2>
      <label>
        Month
        <select
          ref={first}
          value={chosen}
          disabled={locked}
          onChange={(event) => setMonth(event.target.value)}
        >
          {closed.map((period) => (
            <option key={period.label} value={period.label}>
              {monthInWords(period.label)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Manager's note (optional)
        <textarea
          rows={6}
          maxLength={MAX_NOTE_LENGTH}
          value={note}
          disabled={locked}
          onChange={(event) =>
            setNote(event.target.value.slice(0, MAX_NOTE_LENGTH))
          }
        />
      </label>
      <p className="characters-left">{charactersLeft(note.length)}</p>
      {version !== null && <p className="packet-version">{version}</p>}
      <div className="form-buttons">
        {unanswered !== null ? (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={tryAgain}
          >
            Try again
          </button>
        ) : (
          <button type="submit" disabled={busy}>
            Make packet
          </button>
        )}
        {/* Not while a call is on its way, nor while its result is not
            known. */}
        <button
          type="button"
          className="quiet"
          disabled={locked}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
      {unanswered !== null && (
        <p className="error" role="alert">
          {NOT_KNOWN}
        </p>
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </form>
  );
}

export function BoardPackets() {
  const { associationId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const session = useSession();
  // The form that makes a packet: null while it is closed, and otherwise
  // the month it opened on, null for the latest closed month. It opens by
  // its button, which is not drawn while it is open, or by `make` of the
  // address. When it closes, the keyboard's place is put on that button.
  const [form, setForm] = useState<{ month: string | null } | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && form === null) {
      opener.current?.focus();
    }
    wasOpen.current = form !== null;
  }, [form]);

  const packets = useQuery({
    queryKey: packetsKey(associationId),
    queryFn: async (): Promise<PacketList | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/board-packets",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not an error: there is no such association.
        return null;
      }
      throw new Error(`GET board-packets answered ${response.status}`);
    },
  });
  // The months: the table lists the closed ones, and the form offers them.
  const periods = useQuery({
    queryKey: ["periods", associationId],
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/periods",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data.items;
      }
      if (response.status === 404) {
        // Not an error: the association has no ledger.
        return null;
      }
      throw new Error(`GET periods answered ${response.status}`);
    },
  });

  const role = session.data?.role;
  const mayMake = role !== undefined && MAY_MAKE.includes(role);
  const closed = (periods.data ?? [])
    .filter((period) => period.status === "closed")
    .sort((left, right) => (left.label < right.label ? 1 : -1));

  // `make` of the address is read once, when the packets and the months
  // have first come back: for a person who may make a packet and a month
  // that is closed, the form opens on that month. Any other value is
  // ignored: it stays in the address and does nothing more.
  const loaded =
    packets.data !== undefined &&
    packets.data !== null &&
    periods.data !== undefined;
  const makeRead = useRef(false);
  useEffect(() => {
    if (!loaded || makeRead.current) {
      return;
    }
    makeRead.current = true;
    const asked = searchParams.get("make");
    if (
      asked !== null &&
      mayMake &&
      closed.some((period) => period.label === asked)
    ) {
      setForm({ month: asked });
    }
  });

  /** The address without `make`, and the rest of it as it is; null when
   * the address holds no `make`. */
  function withoutMake(): string | null {
    if (!searchParams.has("make")) {
      return null;
    }
    const rest = new URLSearchParams(searchParams);
    rest.delete("make");
    return rest.toString();
  }

  /** A form that closes takes `make` out of the address and adds no step
   * of history: the browser's Back then leads to the page before. */
  function takeMakeOut() {
    const rest = withoutMake();
    if (rest !== null) {
      setSearchParams(rest, { replace: true });
    }
  }

  function closeForm() {
    setForm(null);
    takeMakeOut();
  }

  /** On success the page goes to the new packet, and the form goes with
   * the page: nothing of this page is drawn again in between, so the list
   * that was just removed is not asked for here. `make` is taken out of
   * the address first, so that Back from the packet leads to the list and
   * not to the form again. */
  function made(packetId: string) {
    takeMakeOut();
    navigate(packetPath(associationId, packetId));
  }

  return (
    <section>
      <h1>Board packets</h1>
      {/* The one link that neither the tabs nor the side navigation has. */}
      <p className="page-links">
        <Link to={`/associations/${associationId}/board-packets/reports`}>
          Drafted reports
        </Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    // The list's answer is looked at first, whatever the months answer.
    if (packets.data === null) {
      return <p className="status">No such association.</p>;
    }
    // A read that failed wins over one that is still on its way.
    if (packets.isError || periods.isError) {
      return (
        <p className="error" role="alert">
          Could not load the packets.{" "}
          <button
            type="button"
            disabled={packets.isFetching || periods.isFetching}
            onClick={() => {
              packets.refetch();
              periods.refetch();
            }}
          >
            Read again
          </button>
        </p>
      );
    }
    if (packets.data === undefined || periods.data === undefined) {
      return <p className="status">Loading packets…</p>;
    }
    if (periods.data === null) {
      return <p className="status">This association has no ledger yet.</p>;
    }
    return (
      <>
        {/* Under the line of links, above the button and the table: one
            line for each month whose drafted report waits for a decision,
            the earliest first, as the list gave them. */}
        {packets.data.drafts_to_decide.map((month) => (
          <p key={month.label} className="waiting-note">
            A drafted report waits for a decision.{" "}
            <Link to={draftPath(associationId, month.label)}>
              Read the draft of {monthInWords(month.label)}
            </Link>
          </p>
        ))}
        {/* Above the table: the button, and in its place the form while it
            is open. */}
        {mayMake && making()}
        <PacketTable
          associationId={associationId}
          items={packets.data.items}
          closed={closed}
        />
        {/* Last, for an association with a closed month: what boards
            commonly review, for a closed month. Every role sees it. */}
        {closed.length > 0 && (
          <BoardList
            associationId={associationId}
            closed={closed}
            items={packets.data.items}
          />
        )}
      </>
    );
  }

  /** What a person who may make a packet has above the table. */
  function making() {
    if (closed.length === 0) {
      return <p className="status">No month is closed yet.</p>;
    }
    if (form === null) {
      return (
        <p className="packet-open">
          <button
            type="button"
            ref={opener}
            onClick={() => setForm({ month: null })}
          >
            Make a packet
          </button>
        </p>
      );
    }
    return (
      <PacketForm
        associationId={associationId}
        closed={closed}
        items={packets.data?.items ?? []}
        startOn={form.month}
        onMade={made}
        onCancel={closeForm}
      />
    );
  }
}
