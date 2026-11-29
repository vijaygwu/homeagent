import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { randomKey } from "../idempotency";
import { useSession } from "../session";
import { makerText, monthInWords, utcDay } from "./packetText";

type PacketList = components["schemas"]["BoardPacketList"];
type PacketItem = components["schemas"]["BoardPacketItemOut"];
type Period = components["schemas"]["PeriodOut"];
type Payload = components["schemas"]["MakeBoardPacketPayload"];
type Role = StaffUser["role"];

// The roles the server lets make a packet. The server decides; this only
// chooses who is shown the form.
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

function PacketTable({
  associationId,
  items,
}: {
  associationId: string;
  items: PacketItem[];
}) {
  if (items.length === 0) {
    return <p className="status">No packet yet.</p>;
  }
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
          {items.map((item) => (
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
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The form that makes a packet for one of the closed months. */
function PacketForm({
  associationId,
  closed,
}: {
  associationId: string;
  /** The association's closed months, the latest first. */
  closed: Period[];
}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // The month chosen; until one is, the latest closed month.
  const [month, setMonth] = useState<string | null>(null);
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
      navigate(packetPath(associationId, answer.packetId));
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

  return (
    <form className="packet-form" onSubmit={submit}>
      <label>
        Month
        <select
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
  const session = useSession();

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
  // The months: the form offers the closed ones.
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
    const role = session.data?.role;
    const mayMake = role !== undefined && MAY_MAKE.includes(role);
    const closed = (periods.data ?? [])
      .filter((period) => period.status === "closed")
      .sort((left, right) => (left.label < right.label ? 1 : -1));
    return (
      <>
        {periods.data === null ? (
          <p className="status">This association has no ledger yet.</p>
        ) : (
          <>
            <PacketTable
              associationId={associationId}
              items={packets.data.items}
            />
            {mayMake && (
              <>
                <h2 className="packet-form-heading">Make a packet</h2>
                {closed.length === 0 ? (
                  <p className="status">No month is closed yet.</p>
                ) : (
                  <PacketForm associationId={associationId} closed={closed} />
                )}
              </>
            )}
          </>
        )}
      </>
    );
  }
}
