// Who is shown by what (docs/specs/n1-names-and-records.md, N1-42): a
// person is shown by the label the server sends, and no page puts a name
// together or reads a staff member's email address to show a person. So
// the sources of the screens are read as text: the name `email` of a
// person stands in the few files written out here, each for its own
// reason, `actor_email` in the Audit log's page and in the file's rows
// alone, and the words the pages write for an actor that is no named
// person are words a staff member can never be named.
//
// This is a test of the screens and not of the server: the `web` service
// has the whole repository at `/repo`, so the server's module of the
// rules of a name is read from the disk, as text, as
// `web/src/commands.test.ts` reads the server's files.
import { expect, test } from "vitest";

/**
 * The files of the repository, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the style sheet's test describes its own. Vitest runs in `web/`.
 */
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { recursive: true }): string[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
const WEB = node.process.cwd();

/** Every source file of the screens that is no test, by its path from
 * `web/`, with its text: the tests, what the tests share and the generated
 * types aside. */
function sources(): Map<string, string> {
  const found = new Map<string, string>();
  for (const name of files.readdirSync(`${WEB}/src`, { recursive: true })) {
    const path = `src/${name}`;
    if (
      /\.(ts|tsx)$/.test(path) &&
      !/\.test\.(ts|tsx)$/.test(path) &&
      !path.startsWith("src/test/") &&
      !path.endsWith(".d.ts")
    ) {
      found.set(path, files.readFileSync(`${WEB}/${path}`, "utf8"));
    }
  }
  return found;
}

/** A source without its comments: those between a slash and a star, a
 * page's own among them, and the lines that are a comment. */
function code(source: string): string {
  return source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
}

// How the code of a file names `email` as a value: read from a thing
// (`person.email`), read by its name as a text (`person["email"]`), bound
// to a name of its own (`const [email, setEmail]`), or handed on or taken
// out of a thing under its own name (`{ email, password }`). A key that is
// given a value (`email: null`), a class, a text of a page and a name that
// only ends in it (`actor_email`, `read_email`) are none of these.
const NAMES_AN_EMAIL = [
  /\.email\b/,
  /\[\s*["'`]email["'`]\s*\]/,
  /\b(?:const|let|var)\s+[[{]?\s*email\b/,
  /[{,]\s*email\s*[,}]/,
];

function namesAnEmail(source: string): boolean {
  const text = code(source);
  return NAMES_AN_EMAIL.some((form) => form.test(text));
}

// The files of the screens whose code names `email` as a value, tests
// aside, each with whose address it is. No other file does: a page that
// shows a staff member reads the label the server sent.
const WHOSE_EMAIL: Record<string, string> = {
  "src/pages/InvoiceInbox.tsx": "an email that came in, and no person's",
  "src/pages/InvoiceInboxCheck.tsx": "an email that came in",
  "src/pages/InvoiceInboxNextStep.tsx": "an email that came in",
  "src/pages/Owners.tsx": "an owner's",
  "src/pages/Questionnaires.tsx":
    "a lender's contact's, who is no staff member (docs/specs/w1-when-it-is-due.md)",
  "src/pages/SignIn.tsx": "what a staff member signs in with",
  "src/pages/Staff.tsx": "a login's, on the page that lists the logins",
  "src/pages/Vendor.tsx": "a vendor's",
  "src/pages/packetText.ts": "a reconciler's, as a packet's content saved it",
  "src/portal/Activate.tsx": "an owner's",
  "src/portal/PortalSignIn.tsx": "what an owner signs in with",
  "src/vendor-portal/VendorActivate.tsx":
    "a vendor's login's, the address its invite was made for (docs/specs/m3-5-a-vendors-own-view.md)",
  "src/vendor-portal/VendorSignIn.tsx": "what a vendor signs in with",
};

// protects=N1-42, N1-29 and the rule that a person's label has one place: outside the tests the name `email` of a person stands in the thirteen files written out here, each for its own reason, sign-in, the Staff page, the shape a packet's content saved, an owner, a vendor, a vendor's own login, a lender's contact and an email that came in, and in no other file of the screens; a packet's maker is read by the label and only what the content saved by the email; who finalized a sheet is read by the label, on a page that reads a lender's contact's address and no other; and `actor_email`, the address under an actor's label, is named in the Audit log's page and in the file's rows and nowhere else, so that no other page draws an address beside a label;
// fails_when=a page, the shell or `App.tsx` reads `.email` of a thing, takes `email` out of an answer or hands it on, as the Board packets page drawing a maker's address beside the label, the side navigation showing the address of the person signed in, a run's page or an answer sheet reading an address; one of the nine files no longer names it, so that the list is out of date; `packetText.ts` reads `.email` in `makerText`, or more than once; or a file other than `AuditLog.tsx` and `reportCsv.ts` names `actor_email`;
// no_claim=the sources are read as text, the tests, what the tests share and the generated types aside: an address taken out under another name (`const { email: address } = person`), a name put together from parts, and a key that is given a value are not seen, and the type check refuses most of them, since the answers of a maker, a finalizer and an actor hold no `email`. That the nine reasons are true of the nine files was read, not tested. What the pages draw is held by the page tests.
test("the name email of a person stands in the files written out, and actor_email in the Audit log's two", () => {
  const every = sources();
  expect(every.size).toBeGreaterThan(40);

  // The files whose code names `email` as a value: exactly the thirteen.
  const naming = [...every]
    .filter(([, source]) => namesAnEmail(source))
    .map(([path]) => path)
    .sort();
  expect(naming).toEqual(Object.keys(WHOSE_EMAIL).sort());

  // The pages that show a staff member, and what stands around them, are
  // not among them: each shows the label it was sent.
  for (const path of [
    "src/App.tsx",
    "src/shell/Shell.tsx",
    "src/session.ts",
    "src/things.tsx",
    "src/pages/AuditLog.tsx",
    "src/pages/reportCsv.ts",
    "src/pages/AgentRuns.tsx",
    "src/pages/BoardPacket.tsx",
    "src/pages/BoardPackets.tsx",
    "src/pages/TrialBalance.tsx",
    "src/pages/ledgerSheets.tsx",
    "src/pages/Work.tsx",
    "src/pages/Bills.tsx",
    "src/pages/Bank.tsx",
  ]) {
    expect(every.has(path), path).toBe(true);
    expect(naming, path).not.toContain(path);
  }

  // The questionnaires' page names an address since when a thing is due
  // (docs/specs/w1-when-it-is-due.md): a lender's contact's, who is no
  // staff member and takes no label. It reads `.email` once, of the
  // contact, and binds the form's own field once, to send it; who
  // finalized a sheet is still read by the label, and by no address.
  const questionnaires = code(every.get("src/pages/Questionnaires.tsx") ?? "");
  expect(questionnaires.match(/\.email\b/g)).toHaveLength(1);
  expect(questionnaires).toMatch(/\bcontact\.email\b/);
  expect(questionnaires).toMatch(/\bconst email = clean\(contactEmail\)/);
  expect(questionnaires).toMatch(/\bfinalized_by\.label\b/);
  expect(questionnaires).not.toMatch(/\bfinalized_by\.email\b/);

  // A packet: the maker by the label, and what the content saved of a
  // reconciler by the email, read once, in the function for the saved
  // shape and not in the maker's.
  const packetText = code(every.get("src/pages/packetText.ts") ?? "");
  expect(packetText.match(/\.email\b/g)).toHaveLength(1);
  const saved = packetText.indexOf("export function savedActorText");
  const maker = packetText.indexOf("export function makerText");
  expect(maker).toBeGreaterThan(-1);
  expect(saved).toBeGreaterThan(maker);
  expect(packetText.slice(maker, saved)).toMatch(/\.label\b/);
  expect(packetText.slice(maker, saved)).not.toMatch(/\.email\b/);
  expect(packetText.slice(saved)).toMatch(/\.email\b/);
  expect(packetText.slice(saved)).not.toMatch(/\.label\b/);

  // The address under an actor's label: named in the Audit log's page and
  // in the rows of its file, in code or in a comment, and nowhere else.
  const address = [...every]
    .filter(([, source]) => source.includes("actor_email"))
    .map(([path]) => path)
    .sort();
  expect(address).toEqual(["src/pages/AuditLog.tsx", "src/pages/reportCsv.ts"]);
  // The generated type holds the name, so the scan looks for what the
  // reading sends.
  expect(files.readFileSync(`${WEB}/src/api/schema.d.ts`, "utf8")).toContain(
    "actor_email?: string | null;",
  );

  // The scan sees each form where one stands, and none where none does.
  for (const [line, named] of [
    ["<td>{item.made_by.email}</td>", true],
    ['const address = maker["email"];', true],
    ["const [email, setEmail] = useState('');", true],
    ["const { email } = user;", true],
    ["body: { company_id: companyId, email, password },", true],
    ["label={user.email}", true],
    ["// the email a person signs in with: user.email", false],
    ["{/* person.email is not read here */}", false],
    ["payload: { full_name: 'Pat Example', email: null },", false],
    ['<span className="actor-email">{entry.actor_email}</span>', false],
    ["read_email: { text: 'Read the email' },", false],
    ["<p>Fetch the email again</p>", false],
  ] as const) {
    expect(namesAnEmail(line), line).toBe(named);
  }
});

// The words the pages write for an actor that is no named person, by the
// file that writes them: a packet's maker and reconciler, a run's step
// "Finalized by", and an answer sheet's line.
const ACTOR_WORDS_OF_THE_PAGES: Record<string, string[]> = {
  "src/pages/AgentRuns.tsx": ["an agent", "the system"],
  "src/pages/Questionnaires.tsx": ["an agent", "the system"],
  "src/pages/packetText.ts": ["A staff member", "An agent", "The system"],
};

/** The texts a source's code writes between quotes that are, whatever
 * their case, one of the three ways a page says an actor that is no named
 * person: each once, A to Z. */
function actorWordsIn(source: string): string[] {
  const found = new Set<string>();
  for (const [, , text] of code(source).matchAll(/(["'`])([^"'`\n]*)\1/g)) {
    if (/^(the system|an agent|a staff member)$/i.test(text ?? "")) {
      found.add(text ?? "");
    }
  }
  return [...found].sort();
}

// protects=N1-42 and the guard on a name (name rule 5): a staff member can never be named by a word a page says of an actor that is no named person: each of the five the pages write, "the system", "an agent", "The system", "An agent" and "A staff member", stands in lower case in `ACTOR_WORDS` of `server/accounts/names.py`, which the command and the database refuse as a name; and the three files that write them are the three this test names;
// fails_when=one of the five words is taken out of `ACTOR_WORDS`, so that a person could be named "The system" and a packet's cover or an answer sheet would read as if no person had acted; a page comes to write one of them in a fourth file, or one of the three files writes another of them, without this list being brought to it; or the server's tuple is no longer the six words it was;
// no_claim=the pages' sources and the server's module are read as text: a new word for an actor that is none of the three, as "The agent", would not be seen here, and whoever adds one adds it to the tuple and to a migration's check, as the spec says. That the command and the database refuse the six is the server tests'. The types `system`, `agent` and `staff`, which the code compares and no page shows, are in the tuple too and are not looked for in the pages.
test("the words a page writes for an actor are words no staff member can be named", () => {
  const every = sources();
  const writing = new Map(
    [...every]
      .map(([path, source]): [string, string[]] => [path, actorWordsIn(source)])
      .filter(([, words]) => words.length > 0),
  );
  expect(Object.fromEntries(writing)).toEqual(ACTOR_WORDS_OF_THE_PAGES);
  // Between them the three files write the five words of the spec.
  const written = [...new Set([...writing.values()].flat())].sort();
  expect(written).toEqual([
    "A staff member",
    "An agent",
    "The system",
    "an agent",
    "the system",
  ]);

  // The server's tuple, read from its module as text: the six words, each
  // in lower case.
  const names = files.readFileSync(
    `${WEB}/../server/accounts/names.py`,
    "utf8",
  );
  const tuple = /^ACTOR_WORDS\s*=\s*\(([^)]*)\)/m.exec(names);
  expect(tuple).not.toBeNull();
  const reserved = [...(tuple?.[1] ?? "").matchAll(/"([^"]*)"/g)].map(
    ([, word]) => word ?? "",
  );
  expect(reserved).toEqual([
    "system",
    "the system",
    "agent",
    "an agent",
    "staff",
    "a staff member",
  ]);
  for (const word of written) {
    expect(reserved, word).toContain(word.toLowerCase());
  }

  // The scan sees a word between quotes, in any case, and not in a
  // comment or as part of a longer text.
  expect(actorWordsIn('return "The System";')).toEqual(["The System"]);
  expect(actorWordsIn("by === 'agent' ? 'an agent' : by")).toEqual([
    "an agent",
  ]);
  expect(actorWordsIn('// "the system" is a word of the pages')).toEqual([]);
  expect(actorWordsIn('"Assign a staff member to an association"')).toEqual([]);
});
