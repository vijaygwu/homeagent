// The staff: the people of the company who sign in, each with a name or
// none, an email address and a role (docs/specs/n1-names-and-records.md).
// It is where a person is given a name: an admin for anyone, and each
// person for themself. The page manages no login: it shows an email and a
// role and changes neither.
//
// A name is set by the one command, `set_staff_name`, from a form that
// stands behind a row's button and opens in the card, under the table. The
// server decides who may and what a name can be; the page only chooses who
// is offered a button, and words each refusal.
//
// A press that sets a name is its own call. Its key holds the person, the
// name sent, the name the list last showed for them and the replays the
// page has met for them, so that a name sent again after another change is
// carried out and not replayed. Where the server's answer is a replay all
// the same, which the page knows by an `audit_id` it has had before, the
// page says that nothing was changed.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { SESSION_KEY, useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { NO_NAME, STAFF_ROLE } from "../states";

type Member = components["schemas"]["StaffMemberOut"];
type Payload = components["schemas"]["SetStaffNamePayload"];

/** The key the list of the staff is kept under. */
const STAFF_KEY = ["staff"] as const;

/** The longest name the field takes: the server's limit. */
const MAX_NAME_LENGTH = 100;

const SAVE_WORDS = "Save the name";
const REMOVE_WORDS = "Remove the name";

const SAVED = "Name saved.";
const REMOVED = "Name removed.";
const NOT_ALLOWED = "Your role cannot do this.";
const TAKEN = "Another person of this company already has that name.";
const OF_AGENT = "An agent of this company has that name.";
const KEPT_FOR_AGENT = "That name is kept for one of the product's agents.";
const RESERVED =
  "That is a word the product uses for the system, an agent or a staff member, and cannot be a name.";
const NOT_A_NAME =
  "A name is 1 to 100 characters, and holds no @ and no character that is not drawn.";
const NO_SUCH_MEMBER = "No such staff member.";
const NOT_SAVED = "Could not save. Try again.";
const NOT_KNOWN = "The result is not known. The page has been read again.";

/** What the page says of an answer that was a replay: the button it names
 * is the one that was pressed. */
function replayWords(button: string): string {
  return `Nothing was changed. This page sent the same name for this person before, and the server answered from its record. Press ${button} again to send it anew.`;
}

// What the page knows of the answers it has had: the `audit_id` of each,
// and for each staff member how many answers were replays. Both live as
// long as the document is open, beside what `keyFor` remembers, and are no
// state of React: a person who leaves the page and comes back finds the
// key of a press and what the page knows of it together, so a replay is
// known after the page was drawn anew.
const answersHad = new Set<string>();
const replaysMet = new Map<string, number>();

/** How a command the form sent ended. */
type Sent =
  | { kind: "done"; auditId: string }
  | { kind: "refused"; status: number; code: string | null; auditId: string }
  // No answer came: the connection failed, so the result is not known.
  | { kind: "unknown" };

async function postName(key: string, payload: Payload): Promise<Sent> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/set_staff_name",
      { body: { idempotency_key: key, payload } },
    );
    if (data) {
      return { kind: "done", auditId: data.audit_id };
    }
    return {
      kind: "refused",
      status: response.status,
      code: error?.error_code ?? null,
      auditId: error?.audit_id ?? "",
    };
  } catch {
    return { kind: "unknown" };
  }
}

/** The words for a call that was not carried out, by its status and, for
 * a refusal of the handler, by its code. */
function refusalWords(status: number, code: string | null): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 404) {
    return NO_SUCH_MEMBER;
  }
  if (status === 422) {
    return NOT_A_NAME;
  }
  if (status === 409) {
    switch (code) {
      case "name_taken":
      case "duplicate":
        return TAKEN;
      case "name_of_agent":
        return OF_AGENT;
      case "name_kept_for_agent":
        return KEPT_FOR_AGENT;
      case "name_reserved":
        return RESERVED;
    }
  }
  return NOT_SAVED;
}

export function Staff() {
  const queryClient = useQueryClient();
  // Who is signed in, from the session the app holds: the page asks
  // nothing for it, and a page drawn without one offers no button.
  const user = useSession().data ?? null;

  const staff = useQuery({
    queryKey: STAFF_KEY,
    queryFn: async (): Promise<Member[]> => {
      const { data, response } = await api.GET("/api/staff");
      if (!data) {
        throw new Error(`GET /api/staff answered ${response.status}`);
      }
      return data.items;
    },
  });

  // The staff member whose form is open: none when the page opens, and one
  // at most.
  const [openId, setOpenId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{
    text: string;
    tone: "status" | "alert";
  } | null>(null);

  // The keyboard's place (look rule 14): in the form's field when the form
  // opens, and on the row's button when it closes, on Cancel and once its
  // command is carried out.
  const field = useRef<HTMLInputElement>(null);
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  const wasOpen = useRef<string | null>(null);
  useEffect(() => {
    if (openId !== null && openId !== wasOpen.current) {
      field.current?.focus();
    } else if (openId === null && wasOpen.current !== null) {
      buttons.current.get(wasOpen.current)?.focus();
    }
    wasOpen.current = openId;
  }, [openId]);

  /** Whether the person signed in is offered a button on a row: an admin
   * on every row, and every other person on their own. The server
   * decides; this only chooses who is offered one. */
  function mayName(member: Member): boolean {
    return user !== null && (user.role === "admin" || user.id === member.id);
  }

  function openFor(member: Member) {
    // A command that is out is answered before another form opens.
    if (busy) {
      return;
    }
    setMessage(null);
    setText(member.name ?? "");
    setOpenId(member.id);
  }

  function close() {
    setOpenId(null);
    setText("");
  }

  /**
   * Sends the one command for `member` with `name`, a text or null for a
   * removal, under the key of this press: the person signed in, the
   * command, and a row that holds the staff member, the name the list last
   * showed for them and the replays met for them.
   */
  async function send(member: Member, name: string | null, button: string) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload: Payload = { staff_user_id: member.id, name };
    const key = keyFor(
      {
        userId: user?.id ?? "",
        command: "set_staff_name",
        rowId: JSON.stringify([
          member.id,
          member.name,
          replaysMet.get(member.id) ?? 0,
        ]),
      },
      payload,
    );
    const sent = await postName(key, payload);
    if (sent.kind === "done") {
      if (answersHad.has(sent.auditId)) {
        // The answer of an earlier call: the server set nothing. The next
        // press goes out under a new key.
        replaysMet.set(member.id, (replaysMet.get(member.id) ?? 0) + 1);
        await staff.refetch();
        setMessage({ text: replayWords(button), tone: "alert" });
      } else {
        answersHad.add(sent.auditId);
        close();
        if (user !== null && user.id === member.id) {
          // The person signed in has another label: the session the app
          // holds is asked again, so that the side navigation shows it.
          // The page works no label out.
          const { data } = await api.GET("/api/me");
          if (data) {
            queryClient.setQueryData(SESSION_KEY, data);
          }
        }
        // Every reading the browser holds may show the old label: all are
        // marked stale by this one call, and the list of this page, which
        // is drawn, is read again by it. The session was just answered,
        // and a name changes nothing that waits.
        await queryClient.invalidateQueries({
          predicate: (query) =>
            query.queryKey[0] !== SESSION_KEY[0] &&
            query.queryKey[0] !== WAITING_KEY[0],
        });
        setMessage({ text: name === null ? REMOVED : SAVED, tone: "status" });
      }
    } else if (sent.kind === "refused") {
      answersHad.add(sent.auditId);
      // The form stays as it is, so that the same press sends the same key.
      setMessage({
        text: refusalWords(sent.status, sent.code),
        tone: "alert",
      });
    } else {
      close();
      await staff.refetch();
      setMessage({ text: NOT_KNOWN, tone: "alert" });
    }
    setBusy(false);
  }

  return (
    <section className="staff-page">
      <h1>Staff</h1>
      <p className="staff-note">
        A person is shown by name wherever the product names them, and by email
        address where no name is set. The email address is what a person signs
        in with.
      </p>
      {content()}
    </section>
  );

  function content() {
    if (staff.isPending) {
      return <p className="status">Loading the staff…</p>;
    }
    if (staff.isError) {
      return (
        <p className="error" role="alert">
          Could not load the staff.{" "}
          <button type="button" onClick={() => staff.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const members = staff.data;
    // The staff member the form is for, as the list last showed them.
    const open = members.find((member) => member.id === openId) ?? null;
    return (
      <div className="table-card staff-card">
        <table className="staff">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Email</th>
              <th scope="col">Role</th>
              <th scope="col">
                <span className="visually-hidden">Change</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {members.map((member) => (
              <tr key={member.id}>
                <td>
                  {member.name ?? (
                    <span className="staff-no-name">{NO_NAME}</span>
                  )}
                </td>
                <td>{member.email}</td>
                <td>{STAFF_ROLE[member.role]}</td>
                <td className="staff-change">
                  {mayName(member) && (
                    <button
                      type="button"
                      className="primary"
                      ref={(element) => {
                        if (element === null) {
                          buttons.current.delete(member.id);
                        } else {
                          buttons.current.set(member.id, element);
                        }
                      }}
                      onClick={() => openFor(member)}
                    >
                      {member.name === null ? "Set a name" : "Change the name"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {open !== null && mayName(open) && (
          <form
            className="staff-form"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              const name = text.trim();
              // An empty field sends nothing.
              if (name !== "") {
                void send(open, name, SAVE_WORDS);
              }
            }}
          >
            {/* The field is the one thing of the page a label names "Name":
                the form has no name of its own, so that a test finds the
                field by its label alone. */}
            <h2>Name for {open.email}</h2>
            <label>
              Name
              <input
                type="text"
                ref={field}
                maxLength={MAX_NAME_LENGTH}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
            </label>
            <div className="form-buttons">
              <button type="submit" disabled={busy || text.trim() === ""}>
                {SAVE_WORDS}
              </button>
              {open.name !== null && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void send(open, null, REMOVE_WORDS)}
                >
                  {REMOVE_WORDS}
                </button>
              )}
              <button type="button" disabled={busy} onClick={close}>
                Cancel
              </button>
            </div>
          </form>
        )}
        {message !== null && (
          <p
            className={
              message.tone === "alert" ? "error staff-message" : "staff-message"
            }
            role={message.tone}
          >
            {message.text}
          </p>
        )}
      </div>
    );
  }
}
