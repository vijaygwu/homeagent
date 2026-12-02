import type { PortalMe } from "./client";

/**
 * The header every signed-in page of the portal stands under: the
 * management company's name, the owner's name and "Sign out".
 */
export function PortalHeader({
  owner,
  onSignOut,
}: {
  owner: PortalMe;
  /** The owner pressed "Sign out". */
  onSignOut: () => void;
}) {
  return (
    <header className="app-header top">
      <span className="brand">{owner.company.name}</span>
      <span className="who">{owner.person.full_name}</span>
      <button type="button" onClick={onSignOut}>
        Sign out
      </button>
    </header>
  );
}
