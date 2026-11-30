// What the browser tests hold a person's label to (docs/specs/
// n1-names-and-records.md, N1-43 and N1-44): each staff member of the
// world as the pages show one. It is worked out here from the two files
// beside the world, which the `e2e` service sees at /repo, and from
// nothing the product answers.
//
// The rule of a label is written out here again, on purpose: a staff
// member is shown by the name where one is set, and by the email address
// where none is. The names are those of `staff-names.jsonl`, one object a
// line with a staff member's key and name, which the gate sets through
// the action layer before the first browser file runs. A staff member the
// file has no line for has no name, and is shown by the address.
import { readFileSync } from "node:fs";

const WORLD_DIR = "/repo/var/world/seed-1-full";

type WorldStaff = { key: string; email: string; role: string };

type NameLine = { key: string; name: string };

/** A staff member of the world, as the pages show one. */
export type NamedStaff = {
  key: string;
  /** What the person signs in with. */
  email: string;
  /** The role as stored: `admin`, `manager`, `accountant` or `read_only`. */
  role: string;
  /** The name the file gives the key, or null where it gives none. */
  name: string | null;
  /** The name where one is set, and the email where none is. */
  label: string;
};

/** The lines of staff-names.jsonl, in file order. */
export function nameLines(): NameLine[] {
  return readFileSync(`${WORLD_DIR}/staff-names.jsonl`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as NameLine);
}

/** How many lines staff-names.jsonl has: the staff members the gate gave
 * a name, each by one call of the command. */
export function nameLineCount(): number {
  return nameLines().length;
}

/** The world's staff, in the order of world.json, each with the name the
 * file gives its key and the label that follows from it. */
export function worldStaff(): NamedStaff[] {
  const world = JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
  const names = new Map<string, string>();
  for (const line of nameLines()) {
    if (names.has(line.key)) {
      throw new Error(`staff-names.jsonl names ${line.key} twice`);
    }
    names.set(line.key, line.name);
  }
  const staff = (world.staff as WorldStaff[]).map((member) => {
    const name = names.get(member.key) ?? null;
    return {
      key: member.key,
      email: member.email,
      role: member.role,
      name,
      label: name ?? member.email,
    };
  });
  for (const key of names.keys()) {
    if (!staff.some((member) => member.key === key)) {
      throw new Error(
        `staff-names.jsonl names ${key}, who is not in world.json`,
      );
    }
  }
  return staff;
}

/** The label of the staff member who signs in with this email. */
export function labelOf(email: string): string {
  const found = worldStaff().filter((member) => member.email === email);
  if (found.length !== 1) {
    throw new Error(`world.json holds ${found.length} staff members ${email}`);
  }
  return (found[0] as NamedStaff).label;
}

/** A text written so that a regular expression finds it as it stands: an
 * address holds a dot, and a name may hold one. */
export function inPattern(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** The label of the staff member who signs in with this email, written
 * for a regular expression. */
export function labelPattern(email: string): string {
  return inPattern(labelOf(email));
}

/** What the Audit log's cell Actor holds for the staff member who signs in
 * with this email, as the cell's one text: the label and, where the label
 * is a name, the address after it, which the page draws under the label in
 * a `span.actor-email`. A person with no name is shown by the address
 * once. White space between the two is the page's own to choose. */
export function actorCell(email: string): RegExp {
  const label = labelOf(email);
  const under = label === email ? "" : `\\s*${inPattern(email)}`;
  return new RegExp(`^${inPattern(label)}${under}$`);
}

/** The world's staff in the order of the Staff page: by the label in
 * lower case, and then by the email. Two texts are compared unit by unit,
 * as the server compares them, and not by a language's own order. */
export function staffInPageOrder(): NamedStaff[] {
  const before = (first: string, second: string) =>
    first < second ? -1 : first > second ? 1 : 0;
  return worldStaff().sort(
    (first, second) =>
      before(first.label.toLowerCase(), second.label.toLowerCase()) ||
      before(first.email, second.email),
  );
}
