import { useInfiniteQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { signInAddress } from "../portal/company";
import { useSession } from "../session";
import { OWNER_ACCESS, pillClass, type State } from "../states";
import { utcDay } from "./packetText";

type Owner = components["schemas"]["OwnerOut"];
type OwnerPage = components["schemas"]["OwnerPage"];
type Role = StaffUser["role"];

const PAGE_SIZE = 50;

// The roles the server lets invite an owner, take a link and change a
// person's access. The server decides; this only chooses who is shown the
// buttons.
const MAY_ACT: readonly Role[] = ["admin", "manager"];

const CHANGED = "This has changed. The list has been refreshed.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";

// What a 409 says, by the command's error code.
const REFUSALS: Record<string, string> = {
  no_email: "This person has no email on file.",
  not_an_owner: "This person does not own a home today.",
  login_disabled: "This login is disabled. Enable it first.",
  email_in_use: "Another login already uses this email.",
  no_access: CHANGED,
};

/** How a request of a row ended. */
type Answer<Result> =
  | { kind: "done"; result: Result }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed, so the result is not known.
  | { kind: "unknown" };

function refusalText(status: number, errorCode: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 409 && errorCode !== undefined) {
    return REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

/** The day a link expires, in words: the UTC day of the time the server
 * sends, as it always was. The page shows no time of day. */
function dayOf(time: string): string {
  return dayInWords(utcDay(time));
}

/** The state of an owner's access, as the one table has it; null for an
 * owner who is invited, whose sentence is no state and has no pill. */
function accessState(owner: Owner): State | null {
  if (owner.portal === "invited" && owner.invite) {
    return null;
  }
  if (owner.portal === "active") {
    return OWNER_ACCESS.active;
  }
  if (owner.portal === "disabled") {
    return OWNER_ACCESS.disabled;
  }
  return OWNER_ACCESS.none;
}

function accessText(owner: Owner): string {
  if (owner.portal === "invited" && owner.invite) {
    return `Invited, link expires ${dayOf(owner.invite.expires_at)}`;
  }
  return accessState(owner)?.text ?? "";
}

/** The class of the pill a state of access is shown in; a sentence that
 * begins "Invited" has none. */
function accessPill(owner: Owner): string | null {
  const state = accessState(owner);
  return state === null ? null : pillClass(state);
}

async function postInvite(
  key: string,
  personId: string,
): Promise<Answer<{ inviteId: string; expiresAt: string }>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/invite_owner",
      { body: { idempotency_key: key, payload: { person_id: personId } } },
    );
    return data
      ? {
          kind: "done",
          result: {
            inviteId: data.result.invite_id,
            expiresAt: data.result.expires_at,
          },
        }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postAccess(
  key: string,
  personId: string,
  active: boolean,
): Promise<Answer<null>> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/set_portal_access",
      {
        body: {
          idempotency_key: key,
          payload: { person_id: personId, active },
        },
      },
    );
    return data
      ? { kind: "done", result: null }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

/** Take the link of an invite. The answer is the link's path. */
async function takeLink(inviteId: string): Promise<Answer<string>> {
  try {
    const { data, response } = await api.POST(
      "/api/portal-invites/{invite_id}/link",
      { params: { path: { invite_id: inviteId } } },
    );
    return data
      ? { kind: "done", result: data.path }
      : { kind: "refused", status: response.status, errorCode: undefined };
  } catch {
    return { kind: "unknown" };
  }
}

/** A link a staff member has just taken, to hand to the owner. */
type ShownLink = {
  address: string;
  expiresOn: string;
  /** When the person's access had last been changed, as the link was made. */
  accessChangedAt: string | null;
};

type RowProps = {
  owner: Owner;
  user: StaffUser | null;
  /** Fetches the list again. */
  onRefresh: () => Promise<unknown>;
};

function OwnerRow({ owner, user, onRefresh }: RowProps) {
  // Kept in the row for as long as the page is open: fetching the list
  // again does not take a shown link away. Another link made for the row
  // replaces it.
  const [made, setLink] = useState<ShownLink | null>(null);
  // And it goes away when the person's access is changed, from this row,
  // from another row of theirs or by somebody else: a change of access
  // spends every link made before it.
  const link =
    made !== null && made.accessChangedAt === owner.access_changed_at
      ? made
      : null;
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const { person } = owner;
  const mayAct =
    user !== null && MAY_ACT.includes(user.role) && person.email !== null;

  /**
   * The key of a call for this row belongs to the row as it is now: the
   * person, their newest invite, the state of their access and when it
   * last changed. So a retry of a call whose answer was lost reuses its
   * key, and the same button pressed after any of those has changed, such
   * as a second link once the first was used, sends a new one.
   */
  function keyOf(command: string, payload: unknown): string {
    const rowId = [
      person.id,
      owner.last_invite_id ?? "none",
      owner.portal,
      owner.access_changed_at ?? "none",
    ].join(":");
    return keyFor({ userId: user?.id ?? "", command, rowId }, payload);
  }

  function refuse(status: number, errorCode: string | undefined) {
    const text = refusalText(status, errorCode);
    setMessage(text);
    return text === CHANGED ? onRefresh() : undefined;
  }

  /** Invite the person, then take the invite's link and show it. */
  async function makeLink() {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload = { person_id: person.id };
    const invited = await postInvite(keyOf("invite_owner", payload), person.id);
    if (invited.kind === "unknown") {
      // Nothing is fetched again: the row stays as it is, so that the same
      // button sends the same key, and the server answers with what it
      // stored if the invite had in fact been made.
      setMessage(NOT_SAVED);
    } else if (invited.kind === "refused") {
      await refuse(invited.status, invited.errorCode);
    } else {
      // A link shown before is spent now: the new invite took its place.
      setLink(null);
      const taken = await takeLink(invited.result.inviteId);
      if (taken.kind === "done") {
        setLink({
          address: `${window.location.origin}${taken.result}`,
          expiresOn: dayOf(invited.result.expiresAt),
          // An invite does not change it: this is what the list says now.
          accessChangedAt: owner.access_changed_at,
        });
      } else if (taken.kind === "refused" && taken.status === 404) {
        setMessage(CHANGED);
      } else if (taken.kind === "refused" && taken.status === 403) {
        setMessage(NOT_ALLOWED);
      } else {
        setMessage(NOT_SAVED);
      }
      // The command was carried out, whatever became of the link.
      await onRefresh();
    }
    setBusy(false);
  }

  async function setAccess(active: boolean) {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload = { person_id: person.id, active };
    const answer = await postAccess(
      keyOf("set_portal_access", payload),
      person.id,
      active,
    );
    if (answer.kind === "unknown") {
      setMessage(NOT_SAVED);
    } else if (answer.kind === "refused") {
      await refuse(answer.status, answer.errorCode);
    } else {
      await onRefresh();
    }
    setBusy(false);
  }

  /** To the clipboard where the browser has one; otherwise the field's
   * text is selected, for the person to copy by hand. */
  async function copy(address: string) {
    try {
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(address);
        return;
      }
    } catch {
      // Refused by the browser: fall through to selecting the text.
    }
    field.current?.select();
  }

  function buttons() {
    if (!mayAct) {
      return null;
    }
    const linkName =
      owner.portal === "none"
        ? "Invite"
        : owner.portal === "invited"
          ? "New link"
          : owner.portal === "active"
            ? "Reset link"
            : null;
    return (
      <div className="row-actions">
        {linkName !== null && (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={makeLink}
          >
            {linkName}
          </button>
        )}
        {(owner.portal === "invited" || owner.portal === "active") && (
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => setAccess(false)}
          >
            Disable
          </button>
        )}
        {owner.portal === "disabled" && (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={() => setAccess(true)}
          >
            Enable
          </button>
        )}
      </div>
    );
  }

  const fieldId = `sign-up-link-${owner.unit.id}-${person.id}`;
  const pill = accessPill(owner);
  return (
    <tr>
      <td>{owner.unit.label}</td>
      <td>{person.full_name}</td>
      <td>{person.email ?? "No email on file"}</td>
      <td>
        {pill === null ? (
          accessText(owner)
        ) : (
          <span className={pill}>{accessText(owner)}</span>
        )}
      </td>
      <td>
        {buttons()}
        {link !== null && (
          <div className="sign-up-link">
            <label htmlFor={fieldId}>Sign-up link</label>
            <input
              id={fieldId}
              ref={field}
              type="text"
              readOnly
              value={link.address}
            />
            <button type="button" onClick={() => copy(link.address)}>
              Copy
            </button>
            <p>
              Give this link to the owner. It works once and expires on{" "}
              {link.expiresOn}.
            </p>
          </div>
        )}
        {message !== null && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
      </td>
    </tr>
  );
}

export function Owners() {
  const { associationId = "" } = useParams();
  const session = useSession();

  const owners = useInfiniteQuery({
    queryKey: ["owners", associationId],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<OwnerPage> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/owners",
        {
          params: {
            path: { association_id: associationId },
            query: { limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (!data) {
        throw new Error(`GET owners answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  return (
    <section>
      <h1>Owners</h1>
      {session.data && (
        <p className="owners-address">
          Owners sign in at{" "}
          <span>{signInAddress(session.data.company.id)}</span>
        </p>
      )}
      {content()}
    </section>
  );

  function content() {
    if (owners.isPending) {
      return <p className="status">Loading owners…</p>;
    }
    // A failed first load has nothing to show. A failed refresh keeps the
    // rows it had, with any link shown in them, and says so above them.
    if (owners.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the owners.{" "}
          <button type="button" onClick={() => owners.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = owners.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">No owners on file.</p>;
    }
    return (
      <>
        {owners.isError && (
          <p className="error" role="alert">
            Could not load the owners.{" "}
            <button type="button" onClick={() => owners.refetch()}>
              Try again
            </button>
          </p>
        )}
        <div className="table-card">
          <table className="owners">
            <thead>
              <tr>
                <th scope="col">Unit</th>
                <th scope="col">Owner</th>
                <th scope="col">Email</th>
                <th scope="col">Portal access</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((owner) => (
                <OwnerRow
                  key={`${owner.unit.id}:${owner.person.id}`}
                  owner={owner}
                  user={session.data ?? null}
                  onRefresh={() => owners.refetch()}
                />
              ))}
            </tbody>
          </table>
        </div>
        {owners.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={owners.isFetchingNextPage}
            onClick={() => owners.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}
