// An owner's email, open beside the list
// (docs/specs/m4-2-1-owner-emails.md, "An open email", and criterion 18):
// its parts in the spec's order, whose record its address is on, what a
// finished email shows, what each role is offered, and that nothing of an
// email or of a reply is ever set as HTML.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import { dayInWords } from "../../dates";
import {
  OWNER_EMAIL,
  OWNER_EMAIL_REASON,
  pillClass,
  STATES,
} from "../../states";
import { json, zoneForThisTest } from "../../test/helpers";
import { timeInWords } from "../../times";
import type { Sender } from "./reading";
import {
  ABBOTT,
  ACTING,
  DOCUMENT_ID,
  detail,
  detailOf,
  LETTER,
  LIST,
  LIST_PATH,
  OWNER_OF_ONE,
  OWNER_OF_SEVERAL,
  OWNS_NO_HOME,
  open,
  page,
  pane,
  paneButtons,
  RECORD_SENTENCES,
  ROLES,
  renderPage,
  reply,
  row,
  SECOND_DOCUMENT_ID,
  setAside,
  staff,
  stub,
  TWO_OWN_NONE,
  TWO_OWN_ONE,
  TWO_OWN_SEVERAL,
  UNKNOWN,
} from "./support";

const NEW = row(1, "new");
const REPLIED = row(2, "replied", { subject: "Late fees" });
const SET_ASIDE = row(3, "set_aside", { subject: "Thank you" });

const CHOOSE_THE_HOME =
  "Choose the home this is about before you add a figure.";
const NO_FIGURE = "A reply to this address can hold no figure of an account.";

/** The parts of the pane, in order, each as its tag and its class. */
function parts(): string[] {
  return Array.from(pane().children).map((part) =>
    part.className === ""
      ? part.tagName.toLowerCase()
      : `${part.tagName.toLowerCase()}.${part.className.split(" ").join(".")}`,
  );
}

// protects=M4-2-1 criterion 18 and "An open email", items 1 to 5: an email that is not finished holds, from the top, the way back to the list and its subject as the heading, whose record its address is on today, the day received in words and the sender's line as written, its text, and its two buttons, "Write a reply" and "Set aside", and nothing else; an email with no subject is headed "(no subject)";
// fails_when=a part is missing, stands in another place or is drawn twice, the record's line or the text is left out, the day is shown as stored, the sender's line is changed, the text is cut or drawn anywhere but in its own element, a pill or a third button is drawn on an email that waits, or an empty subject leaves an empty heading;
// no_claim=the answers are stubbed; how the pane looks is the photographs'. What the two buttons open is the forms' own tests.
test("an email that is not finished holds its parts in the spec's order, and its two buttons", async () => {
  stub({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(NEW)]: () => json(200, detail(NEW)),
  });
  const view = await open(staff("manager"), NEW);

  expect(parts()).toEqual([
    "p.owner-email-close",
    "h2",
    "p.owner-email-record",
    "dl.owner-email-head",
    "div.owner-email-text",
    "div.form-buttons.owner-email-next",
  ]);
  // 1. The subject as the heading, and the link "Close".
  expect(within(pane()).getByRole("heading", { level: 2 }).textContent).toBe(
    "A second dog",
  );
  expect(
    within(pane())
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Close", "/owner-emails"]]);
  // 2. Whose record the address is on today, in the list's words.
  expect(pane().querySelector(".owner-email-record")?.textContent).toBe(
    "On the record of Imogen Vale, owner of home 101, Abbott Townhomes",
  );
  // 3. The day received, by `dayInWords`, and the sender's line as
  // written.
  expect(
    Array.from(pane().querySelectorAll(".owner-email-head > *")).map((part) => [
      part.tagName,
      part.textContent,
    ]),
  ).toEqual([
    ["DT", "Received"],
    ["DD", "Mar 5, 2025"],
    ["DT", "From"],
    ["DD", "Imogen Vale <imogen.vale@example.com>"],
  ]);
  expect(dayInWords(NEW.received_date)).toBe("Mar 5, 2025");
  // 4. The text, whole, with its line breaks, in an element of its own.
  expect(pane().querySelector(".owner-email-text")?.textContent).toBe(
    "May I keep a second dog?\n\nImogen Vale",
  );
  // 5. The two buttons, and no pill: an email that waits shows none here.
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
  expect(pane().querySelector(".pill")).toBeNull();
  expect(pane().querySelector("form")).toBeNull();
  view.unmount();
  queryClient.clear();

  // An email with no subject.
  const bare = row(4, "new", { subject: "" });
  stub({
    [LIST]: () => json(200, page([bare])),
    [detailOf(bare)]: () => json(200, detail(bare)),
  });
  await open(staff("manager"), bare, "(no subject)");
  expect(within(pane()).getByRole("heading", { level: 2 }).textContent).toBe(
    "(no subject)",
  );
});

// What an email that is not finished says after whose record its address
// is on, by the sender: nothing for an owner of one home.
const MORE: [Sender, string | null][] = [
  [OWNER_OF_ONE, null],
  [OWNER_OF_SEVERAL, CHOOSE_THE_HOME],
  [OWNS_NO_HOME, NO_FIGURE],
  [UNKNOWN, NO_FIGURE],
  [TWO_OWN_ONE, null],
  [TWO_OWN_SEVERAL, CHOOSE_THE_HOME],
  [TWO_OWN_NONE, NO_FIGURE],
];

// protects=M4-2-1 criterion 18 and "An open email", item 2: in the pane each of the four standings reads in the list's own words, the spec's seven sentences, and an email that is not finished says one sentence more for a standing other than the owner of one home: to choose the home before a figure is added, for an owner of several, and that a reply to the address can hold no figure of an account, for an address whose people own no home and for one on no record; a finished email says none, and an owner of one home's email none;
// fails_when=a sentence of the pane differs from the list's or from the spec's by a letter, the plural forms are used for one person, the sentence more is missing, is the other's, is joined to the record's line or is said for an owner of one home, or a finished email still says it;
// no_claim=the answers are stubbed with a sender of each standing; that a figure really cannot be cited for such an address is the command's to hold, and the server's test.
test.each(RECORD_SENTENCES)(
  "in the pane an address on the record of %s reads in the list's words, with what follows for a figure",
  async (_, sender, sentence) => {
    const more = MORE.find(([one]) => one === sender)?.[1];
    expect(more).not.toBeUndefined();
    const waiting = row(1, "new", { sender });
    stub({
      [LIST]: () => json(200, page([waiting])),
      [detailOf(waiting)]: () => json(200, detail(waiting)),
    });
    const view = await open(staff("manager"), waiting);
    // The pane's line is the row's, letter for letter.
    const inList = document.querySelector(
      ".owner-email-table .owner-email-record",
    );
    const inPane = pane().querySelector(".owner-email-record");
    expect(inList?.textContent).toBe(sentence);
    expect(inPane?.textContent).toBe(sentence);
    expect(inPane?.tagName).toBe("P");
    // The sentence more is an element of its own, after the line.
    const after = pane().querySelector(".owner-email-record-more");
    if (more === null) {
      expect(after).toBeNull();
    } else {
      expect(after?.textContent).toBe(more);
      expect(after?.previousElementSibling).toBe(inPane);
    }
    view.unmount();
    queryClient.clear();

    // A finished email reads the same line, and says nothing more.
    for (const status of ["replied", "set_aside"] as const) {
      const finished = row(2, status, { sender });
      stub({
        [LIST]: () => json(200, page([finished])),
        [detailOf(finished)]: () => json(200, detail(finished)),
      });
      const again = await open(staff("manager"), finished);
      expect(pane().querySelector(".owner-email-record")?.textContent).toBe(
        sentence,
      );
      expect(pane().querySelector(".owner-email-record-more")).toBeNull();
      expect(pane().textContent).not.toContain(CHOOSE_THE_HOME);
      expect(pane().textContent).not.toContain(NO_FIGURE);
      again.unmount();
      queryClient.clear();
    }
  },
);

// protects=M4-2-1 criterion 18 and "An open email", item 6: a replied email shows, under its text, the pill "Replied" on green, "Finalized by" and the label the answer sends with the time of day by `web/src/times.tsx`, in the reader's zone with the UTC value in its title, the sentence that the product sends nothing, and the letter as text in an element of its own, whole, with its line breaks; under it, for each part, its point where it has one and its section sources as links to their documents, named by the document's title, the section's number and its heading; and no button, whoever reads it;
// fails_when=the pill is missing, has other words or another colour, the line names another person or cuts the stored time, the time is not in a `time` element or does not move with the reader's zone, the sentence is changed, the letter is cut, joined into one line's worth of elements or drawn with the email's text, a point is left out, a section's link leads to another document, another association or no section, a figure is listed as a link, or a button is offered on a finished email;
// no_claim=the answer is stubbed; that the letter is the one the command made is the server's test. That a browser keeps the letter's line breaks is the style sheet's, held as text by this folder's own test of it.
test("a replied email shows who finalized it and when, that nothing was sent, the letter and its sections", async () => {
  const shown = detail(REPLIED, {
    reply: reply({
      unit_id: OWNER_OF_ONE.homes[0]?.unit_id ?? null,
      unit_label: "101",
      parts: [
        {
          point: "Pets",
          answer: 'In the rules: "An owner may keep two pets."',
          sources: [
            {
              kind: "section",
              document_id: DOCUMENT_ID,
              section: "7.2",
              title: "Rules of Abbott Townhomes",
              heading: "Pets: Number",
            },
            {
              kind: "figure",
              figure: "owed",
              text: "Amount owed",
              value: "$125.00",
            },
            {
              kind: "section",
              document_id: SECOND_DOCUMENT_ID,
              section: "4.1",
              title: "Declaration of Abbott Townhomes",
              heading: "Assessments",
            },
          ],
        },
        // A part with no point and no source says nothing under the
        // letter.
        { point: null, answer: "Thank you for writing.", sources: [] },
        // A part with a point alone.
        { point: "The fee", answer: "The fee is due.", sources: [] },
      ],
    }),
  });
  stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () => json(200, shown),
  });
  const view = await open(staff("manager"), REPLIED);

  expect(parts()).toEqual([
    "p.owner-email-close",
    "h2",
    "p.owner-email-record",
    "dl.owner-email-head",
    "div.owner-email-text",
    "div.owner-email-outcome",
  ]);
  const outcome = pane().querySelector(".owner-email-outcome") as HTMLElement;
  expect(Array.from(outcome.children).map((part) => part.className)).toEqual([
    "pill green",
    "owner-email-by",
    "owner-email-note",
    "owner-email-letter",
    "owner-email-parts",
  ]);
  // The pill, by the one table.
  const pill = outcome.firstElementChild;
  expect(pill?.className).toBe(pillClass(OWNER_EMAIL.replied));
  expect(pill?.textContent).toBe("Replied");
  expect(STATES.ownerEmail.replied).toEqual({
    text: "Replied",
    colour: "green",
  });
  // Who finalized, and when: the time by `times.tsx`, in the reader's
  // zone, with the value sent and the UTC value.
  const by = outcome.querySelector(".owner-email-by") as HTMLElement;
  expect(by.textContent).toBe(
    "Finalized by Dana Whitcombe · Nov 26, 2026, 5:30 PM PST",
  );
  const time = by.querySelector("time");
  expect(time?.textContent).toBe(
    timeInWords("2026-11-27T01:30:00.000000Z", false),
  );
  expect(time?.getAttribute("datetime")).toBe("2026-11-27T01:30:00.000000Z");
  expect(time?.getAttribute("title")).toBe("2026-11-27 01:30:00 UTC");
  expect(pane().querySelectorAll("time")).toHaveLength(1);
  // The product sends nothing.
  expect(outcome.querySelector(".owner-email-note")?.textContent).toBe(
    "The product sends nothing. Copy this letter and send it yourself.",
  );
  // The letter: one element, whose text is the letter, line breaks and
  // all, and which holds no element.
  const letters = pane().querySelectorAll(".owner-email-letter");
  expect(letters).toHaveLength(1);
  expect(letters[0]?.textContent).toBe(LETTER);
  expect(LETTER).toContain("\n");
  expect(letters[0]?.children).toHaveLength(0);
  // Under it: the first part's point and its two sections, each a link to
  // its section in the reply's association's documents; the third part's
  // point; and nothing of the second part. A figure is no link.
  const listed = Array.from(
    outcome.querySelectorAll(".owner-email-parts > li"),
  ).map((part) =>
    Array.from(part.children).map((line) => [line.className, line.textContent]),
  );
  expect(listed).toEqual([
    [
      ["owner-email-point", "Pets"],
      [
        "owner-email-cited",
        "Rules of Abbott Townhomes, section 7.2, Pets: Number",
      ],
      [
        "owner-email-cited",
        "Declaration of Abbott Townhomes, section 4.1, Assessments",
      ],
    ],
    [["owner-email-point", "The fee"]],
  ]);
  expect(
    within(outcome)
      .getAllByRole("link")
      .map((link) => link.getAttribute("href")),
  ).toEqual([
    `/associations/${ABBOTT.id}/documents/${DOCUMENT_ID}#s-7.2`,
    `/associations/${ABBOTT.id}/documents/${SECOND_DOCUMENT_ID}#s-4.1`,
  ]);
  expect(outcome.textContent).not.toContain("Amount owed");
  // A finished email offers nothing.
  expect(paneButtons()).toEqual([]);
  view.unmount();
  queryClient.clear();

  // For a reader in Kolkata the time of day is that reader's, and the
  // UTC value under it is the same.
  zoneForThisTest("Asia/Kolkata");
  stub({
    [LIST]: () => json(200, page([REPLIED])),
    [detailOf(REPLIED)]: () => json(200, shown),
  });
  await open(staff("manager"), REPLIED);
  const east = pane().querySelector(".owner-email-by time");
  expect(east?.textContent).toBe("Nov 27, 2026, 7:00 AM GMT+5:30");
  expect(east?.getAttribute("title")).toBe("2026-11-27 01:30:00 UTC");
  // The day received is the server's, and does not move.
  expect(pane().querySelector(".owner-email-head dd")?.textContent).toBe(
    "Mar 5, 2025",
  );
});

// protects=M4-2-1 criterion 18 and "An open email", item 7: an email that was set aside shows the pill "Set aside" on grey, the reason in the words of `OWNER_EMAIL_REASON`, each of the five, the note of "Other" as text, and who set it aside and when, by the label and with the time of day by `web/src/times.tsx`; and no button;
// fails_when=the pill is missing or is not the quiet one, a reason is shown as stored or in other words, the note is left out or shown for a reason that has none, the line names nobody or cuts the stored time, or a button is offered;
// no_claim=the answers are stubbed with an email of each reason.
test("an email that was set aside shows the reason in words, the note, and who set it aside and when", async () => {
  const reasons: [string, string][] = [
    ["no_reply_needed", "No reply needed"],
    ["not_for_us", "Not for us"],
    ["answered_another_way", "Answered another way"],
    ["duplicate", "A duplicate"],
    ["other", "Other"],
  ];
  expect(Object.entries(OWNER_EMAIL_REASON)).toEqual(reasons);
  for (const [reason, words] of reasons) {
    const note = reason === "other" ? "The owner called the office" : null;
    stub({
      [LIST]: () => json(200, page([SET_ASIDE])),
      [detailOf(SET_ASIDE)]: () =>
        json(200, detail(SET_ASIDE, { handling: setAside({ reason, note }) })),
    });
    const view = await open(staff("accountant"), SET_ASIDE);
    expect(parts(), reason).toEqual([
      "p.owner-email-close",
      "h2",
      "p.owner-email-record",
      "dl.owner-email-head",
      "div.owner-email-text",
      "div.owner-email-outcome",
    ]);
    const outcome = pane().querySelector(".owner-email-outcome") as HTMLElement;
    expect(
      Array.from(outcome.children).map((part) => [
        part.className,
        part.textContent,
      ]),
      reason,
    ).toEqual([
      ["pill grey", "Set aside"],
      ["owner-email-reason", words],
      ...(note === null ? [] : [["owner-email-aside-note", note]]),
      [
        "owner-email-by",
        "Set aside by Dana Whitcombe · Nov 26, 2026, 5:30 PM PST",
      ],
    ]);
    expect(outcome.firstElementChild?.className).toBe(
      pillClass(OWNER_EMAIL.set_aside),
    );
    const time = outcome.querySelector("time");
    expect(time?.getAttribute("datetime")).toBe("2026-11-27T01:30:00.000000Z");
    expect(time?.getAttribute("title")).toBe("2026-11-27 01:30:00 UTC");
    // No letter, and no button.
    expect(pane().querySelector(".owner-email-letter")).toBeNull();
    expect(paneButtons(), reason).toEqual([]);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M4-2-1 criterion 18 and vendor record rule 10: an email that is not finished offers its two buttons to an admin, a manager and an accountant; the read-only role, and a page drawn with nobody signed in, read the email whole, its record's line and its text among it, and are offered no button; a finished email is read by everyone and offers nobody anything;
// fails_when=the read-only role or a page with no session is drawn "Write a reply" or "Set aside", one of the three roles is not, the email's text or its record's line is hidden from a reader who may not act, or the pane asks who is signed in;
// no_claim=the answers are stubbed; that the server refuses the read-only role's call of each of the two commands is the server's test.
test("the read-only role reads an email and is offered no button, and the three roles are offered two", async () => {
  for (const user of [...ROLES.map((role) => staff(role)), null]) {
    const who = user?.role ?? "nobody";
    const { seen } = stub({
      [LIST]: () => json(200, page([NEW])),
      [detailOf(NEW)]: () => json(200, detail(NEW)),
    });
    const view = await open(user, NEW);
    expect(paneButtons(), who).toEqual(
      user !== null && ACTING.includes(user.role)
        ? ["Write a reply", "Set aside"]
        : [],
    );
    // Whoever reads it reads it whole.
    expect(pane().querySelector(".owner-email-text")?.textContent, who).toBe(
      "May I keep a second dog?\n\nImogen Vale",
    );
    expect(pane().querySelector(".owner-email-record")?.textContent).toBe(
      "On the record of Imogen Vale, owner of home 101, Abbott Townhomes",
    );
    // The list and the email, and nothing more: the session is not asked.
    expect(seen().sort(), who).toEqual(
      [
        `GET ${LIST_PATH}?status=waiting&limit=50`,
        `GET ${LIST_PATH}/${NEW.id}`,
      ].sort(),
    );
    view.unmount();
    queryClient.clear();
  }

  // A finished email offers nobody a button.
  for (const role of ROLES) {
    stub({
      [LIST]: () => json(200, page([REPLIED])),
      [detailOf(REPLIED)]: () => json(200, detail(REPLIED)),
    });
    const view = await open(staff(role), REPLIED);
    expect(paneButtons(), role).toEqual([]);
    expect(pane().querySelector(".owner-email-letter")?.textContent).toBe(
      LETTER,
    );
    view.unmount();
    queryClient.clear();
  }
});

// A text that would be markup if it were ever set as HTML: a bold tag, a
// script and a picture whose failure would run code.
function markup(what: string): string {
  return `<b>${what}</b><script>window.planted = "${what}"</script><img src=x onerror="window.planted = 1">`;
}

// protects=M4-2-1 criterion 18, owner email rule 7 and document rule 4: nothing of an email or of a reply is ever set as HTML: a subject, a sender's line and a text, in the list and in the pane, and a reply's letter, a point, a section's title and heading and a note, each of which holds a tag, are in the document as those characters, and no such element exists and nothing ran;
// fails_when=a subject, a sender's line, an email's text, a letter, a point, a section's name or a note is set as HTML anywhere on the page, so that a `b`, a `script` or an `img` element stands in the document or the planted code ran, or a text is cut at its first tag;
// no_claim=the answers are stubbed. The reply's form and the letter it reviews are held to the same by their own test; a browser file reads a real email's text.
test("a subject, a sender's line, a text, a letter, a point and a note that hold a tag are shown as text", async () => {
  const planted = () => (window as unknown as { planted?: unknown }).planted;
  const elements = () =>
    document.body.querySelectorAll("b, script, img").length;
  const marked = row(1, "new", {
    subject: markup("subject"),
    from_address: markup("from"),
    sender: { ...OWNER_OF_ONE, name: markup("name") },
  });

  // An email that is not finished: its subject, its sender's line, the
  // record's name and its text.
  stub({
    [LIST]: () => json(200, page([marked])),
    [detailOf(marked)]: () =>
      json(200, detail(marked, { body: `${markup("body")}\nSecond line` })),
  });
  const first = await open(staff("manager"), marked, markup("subject"));
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  // In the list: the subject as the link's name, and the sender's line.
  expect(
    document.querySelector(".owner-email-table a.row-link")?.textContent,
  ).toBe(markup("subject"));
  expect(
    document.querySelector(".owner-email-table .owner-email-from")?.textContent,
  ).toBe(markup("from"));
  expect(
    document.querySelector(".owner-email-table .owner-email-record")
      ?.textContent,
  ).toBe(
    `On the record of ${markup("name")}, owner of home 101, Abbott Townhomes`,
  );
  // In the pane: the heading, the sender's line and the text, whole.
  expect(pane().querySelector("h2")?.textContent).toBe(markup("subject"));
  expect(
    pane().querySelector(".owner-email-head dd:last-child")?.textContent,
  ).toBe(markup("from"));
  expect(pane().querySelector(".owner-email-text")?.textContent).toBe(
    `${markup("body")}\nSecond line`,
  );
  // Each holds text alone.
  for (const selector of ["h2", ".owner-email-text", ".owner-email-record"]) {
    expect(pane().querySelector(selector)?.children, selector).toHaveLength(0);
  }
  first.unmount();
  queryClient.clear();

  // A replied email: the letter, a point and a section's title and
  // heading.
  const replied = { ...marked, status: "replied" as const };
  stub({
    [LIST]: () => json(200, page([replied])),
    [detailOf(replied)]: () =>
      json(
        200,
        detail(replied, {
          body: markup("body"),
          reply: reply({
            letter: `${markup("letter")}\nSource: a section.`,
            finalized_by: markup("by"),
            parts: [
              {
                point: markup("point"),
                answer: markup("answer"),
                sources: [
                  {
                    kind: "section",
                    document_id: DOCUMENT_ID,
                    section: "7.2",
                    title: markup("title"),
                    heading: markup("heading"),
                  },
                ],
              },
            ],
          }),
        }),
      ),
  });
  const second = await open(staff("manager"), replied, markup("subject"));
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  expect(pane().querySelector(".owner-email-letter")?.textContent).toBe(
    `${markup("letter")}\nSource: a section.`,
  );
  expect(pane().querySelector(".owner-email-point")?.textContent).toBe(
    markup("point"),
  );
  expect(pane().querySelector(".owner-email-cited a")?.textContent).toBe(
    `${markup("title")}, section 7.2, ${markup("heading")}`,
  );
  expect(pane().querySelector(".owner-email-by")?.textContent).toContain(
    `Finalized by ${markup("by")}`,
  );
  second.unmount();
  queryClient.clear();

  // An email that was set aside: the note.
  const aside = { ...marked, status: "set_aside" as const };
  stub({
    [LIST]: () => json(200, page([aside])),
    [detailOf(aside)]: () =>
      json(
        200,
        detail(aside, {
          handling: setAside({ reason: "other", note: markup("note") }),
        }),
      ),
  });
  await open(staff("manager"), aside, markup("subject"));
  expect(elements()).toBe(0);
  expect(planted()).toBeUndefined();
  expect(pane().querySelector(".owner-email-aside-note")?.textContent).toBe(
    markup("note"),
  );
});

// protects=M4-2-1, "Reading": an id that names no email of the company says so, and an email that cannot be read says so with a way to try again; neither draws an email's parts or a button;
// fails_when=a 404 is shown as a failure to load, a failed reading as an empty pane or as "No such email.", or either still draws a button;
// no_claim=the answers are stubbed.
test("an id that names no email says so, and an email that cannot be read can be asked again", async () => {
  const missing = row(8, "new");
  let fails = true;
  stub({
    [LIST]: () => json(200, page([NEW])),
    [detailOf(missing)]: () => json(404, { detail: "not found" }),
    [detailOf(NEW)]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, detail(NEW)),
  });
  const first = renderPage(staff("manager"), `/owner-emails/${missing.id}`);
  expect((await screen.findByText("No such email.")).className).toBe("status");
  expect(paneButtons()).toEqual([]);
  expect(within(pane()).getByRole("link", { name: "Close" })).toBeTruthy();
  first.unmount();
  queryClient.clear();

  renderPage(staff("manager"), `/owner-emails/${NEW.id}`);
  const alert = await within(pane()).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the email. Try again");
  expect(pane().querySelector("h2")).toBeNull();
  fails = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await screen.findByRole("heading", { level: 2, name: "A second dog" });
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
});
