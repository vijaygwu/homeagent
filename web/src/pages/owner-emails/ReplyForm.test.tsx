// The reply's form (docs/specs/m4-2-1-owner-emails.md, "The reply's form",
// and criterion 18): what it chooses already, what it offers with and
// without a home, how a section and a figure are added, what a change of
// the association or of the home does to the sources, and how many
// answers it holds. The letter it then reviews and finalizes is held by
// `ReplyLetter.test.tsx`.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { queryClient } from "../../api/client";
import { pillClass, SECTION } from "../../states";
import { json } from "../../test/helpers";
import type { Sender } from "./reading";
import {
  ABBOTT,
  ASSOCIATIONS_ROUTE,
  addFigure,
  addSection,
  answerField,
  associationField,
  BIRCH,
  CEDAR,
  choices,
  detail,
  detailOf,
  FEES,
  FEES_WORDS,
  HOME_12B,
  HOME_101,
  HOME_204,
  hit,
  home,
  homeField,
  LIST,
  LIST_PATH,
  letterOf,
  letterPathOf,
  OLD_PETS,
  OWNER_OF_ONE,
  OWNER_OF_SEVERAL,
  OWNER_OF_TWO_HERE,
  OWNS_NO_HOME,
  openFigures,
  openReply,
  PETS,
  PETS_WORDS,
  page,
  pane,
  paneButtons,
  part,
  partButtons,
  partCount,
  pointField,
  replyForm,
  row,
  search,
  searchOf,
  sentTo,
  sheet,
  sheetOf,
  sourcesOf,
  staff,
  stub,
  UNKNOWN,
} from "./support";

const ASK_ASSOCIATION =
  "Change the association? Every source added to this reply will be removed.";
const ASK_HOME =
  "Change the home? Every figure of the account added to this reply will be removed.";
const NO_BOOKS = "This association has no books in the product.";
const OWED = "Amount owed: $125.00";

/** An email that waits, from `sender`. */
function from(sender: Sender) {
  return row(1, "new", { sender });
}

/** The routes an email's form asks: the email, the documents' search of
 * Abbott and Birch, and the home's sheet. */
function routesOf(of = from(OWNER_OF_ONE)) {
  return {
    [LIST]: () => json(200, page([of])),
    [detailOf(of)]: () => json(200, detail(of)),
    [searchOf(ABBOTT)]: () => json(200, { items: [PETS, OLD_PETS, FEES] }),
    [searchOf(BIRCH)]: () => json(200, { items: [] }),
    [sheetOf(of)]: () => json(200, sheet()),
  };
}

/** The question the form is asking, or null. */
function question(): HTMLElement | null {
  return replyForm().querySelector<HTMLElement>(".owner-email-question");
}

// protects=M4-2-1 criterion 18, "The reply's form", and look rule 14: "Write a reply" opens the form in the place of the email's two buttons, with the keyboard's place in its first field; Association lists the company's associations, the sender's first, and is chosen already where the sender's homes are of one association; Home is shown only where the sender owns a home of the chosen association, holds those homes and "No home", and is chosen already where there is exactly one; and Cancel closes the form, with the keyboard's place back on the button;
// fails_when=the form stands beside the two buttons or is open before the button is pressed, an association is chosen for a sender whose homes are of two or who owns none, none is chosen for a sender whose homes are of one, the sender's associations do not stand first or one of the company's is missing, Home is drawn where the sender owns no home of the chosen association or is missing where the sender owns one, a home of another association is offered, a home is chosen where the sender owns two there or none is where the sender owns one, or "No home" is not offered;
// no_claim=the answers are stubbed with a sender of each standing and three associations. That a home is the sender's by the address on an owner's record today is the server's rule and the command's to hold: the form only chooses what it offers.
test("the form chooses the association where the sender's homes are of one, and the home where there is exactly one", async () => {
  const placeholder: [string, string] = ["", "Choose an association"];
  const all = [ABBOTT, BIRCH, CEDAR].map(
    ({ id, name }) => [id, name] as [string, string],
  );
  const noHome: [string, string] = ["", "No home"];
  const cases: {
    sender: Sender;
    association: string;
    offered: [string, string][];
    home: string | null;
    homes: [string, string][] | null;
  }[] = [
    // One home: its association and the home are chosen already.
    {
      sender: OWNER_OF_ONE,
      association: ABBOTT.id,
      offered: all,
      home: HOME_101.unit_id,
      homes: [[HOME_101.unit_id, "101"], noHome],
    },
    // Two homes of one association: the association is chosen, and the
    // home is not.
    {
      sender: OWNER_OF_TWO_HERE,
      association: ABBOTT.id,
      offered: all,
      home: "",
      homes: [[HOME_101.unit_id, "101"], [HOME_204.unit_id, "204"], noHome],
    },
    // Homes of two associations: neither is chosen, and no Home is drawn.
    {
      sender: OWNER_OF_SEVERAL,
      association: "",
      offered: [placeholder, ...all],
      home: null,
      homes: null,
    },
    // Nobody's home: every association, none chosen, and no Home.
    {
      sender: OWNS_NO_HOME,
      association: "",
      offered: [placeholder, ...all],
      home: null,
      homes: null,
    },
    {
      sender: UNKNOWN,
      association: "",
      offered: [placeholder, ...all],
      home: null,
      homes: null,
    },
    // The sender's association stands first, whatever its place in the
    // company's list.
    {
      sender: { ...OWNER_OF_ONE, homes: [home(7, "9", CEDAR)] },
      association: CEDAR.id,
      offered: [
        [CEDAR.id, CEDAR.name],
        [ABBOTT.id, ABBOTT.name],
        [BIRCH.id, BIRCH.name],
      ],
      home: home(7, "9", CEDAR).unit_id,
      homes: [[home(7, "9", CEDAR).unit_id, "9"], noHome],
    },
  ];
  for (const one of cases) {
    const waiting = from(one.sender);
    const label = `${one.sender.standing} of ${one.sender.homes.length}`;
    stub(routesOf(waiting));
    const view = await openReply(staff("manager"), waiting);
    await waitFor(() =>
      expect(choices(associationField()), label).toEqual(one.offered),
    );
    expect(associationField().value, label).toBe(one.association);
    expect(associationField().required, label).toBe(true);
    const field = homeField();
    if (one.homes === null) {
      expect(field, label).toBeNull();
    } else {
      expect(choices(field as HTMLSelectElement), label).toEqual(one.homes);
      expect(field?.value, label).toBe(one.home);
    }
    view.unmount();
    queryClient.clear();
  }

  // The form stands in the place of the two buttons, with the keyboard's
  // place in its first field, and Cancel brings the buttons back.
  const waiting = from(OWNER_OF_SEVERAL);
  stub(routesOf(waiting));
  await openReply(staff("manager"), waiting);
  expect(pane().querySelector(".owner-email-next")).toBeNull();
  expect(paneButtons()).toEqual([
    "Add a section",
    "Add another answer",
    "Review the letter",
    "Cancel",
  ]);
  expect(document.activeElement).toBe(associationField());
  expect(
    Array.from(replyForm().children).map((child) =>
      child.tagName === "LABEL"
        ? (child.firstChild?.textContent ?? "")
        : child.tagName === "FIELDSET"
          ? (child.querySelector("legend")?.textContent ?? "")
          : `${child.tagName.toLowerCase()}.${child.className}`,
    ),
  ).toEqual([
    "Association",
    "Answer 1",
    "div.form-buttons",
    "div.form-buttons",
  ]);

  // Homes of two associations: the home of the association that is
  // chosen is chosen with it, and an association where the sender owns
  // none has no Home.
  await userEvent.selectOptions(associationField(), BIRCH.name);
  expect(associationField().value).toBe(BIRCH.id);
  // Once one is chosen, the words that ask for one are gone.
  expect(choices(associationField()).map(([, name]) => name)).toEqual([
    ABBOTT.name,
    BIRCH.name,
    CEDAR.name,
  ]);
  expect(choices(homeField() as HTMLSelectElement)).toEqual([
    [HOME_12B.unit_id, "12B"],
    ["", "No home"],
  ]);
  expect(homeField()?.value).toBe(HOME_12B.unit_id);
  await userEvent.selectOptions(associationField(), CEDAR.name);
  expect(homeField()).toBeNull();
  await userEvent.selectOptions(associationField(), ABBOTT.name);
  expect(homeField()?.value).toBe(HOME_204.unit_id);

  await userEvent.click(within(pane()).getByRole("button", { name: "Cancel" }));
  expect(pane().querySelector("form")).toBeNull();
  expect(paneButtons()).toEqual(["Write a reply", "Set aside"]);
  expect(document.activeElement).toBe(
    within(pane()).getByRole("button", { name: "Write a reply" }),
  );
});

// protects=M4-2-1 criterion 18 and owner email rule 4, as far as a page reaches: no figure of an account is offered without a home: "Add a figure of the account" is drawn only with a home chosen, for an address on no record and for one whose people own no home never, and for an owner of two homes only once one is chosen; it asks the home's sheet for the chosen home, by the email, and lists its six figures under the day they are of, each as the server sent it, a day among them; a figure that is added stands among the answer's sources with its value; and where the sheet answers that the association has no books the form says so in the figures' place and offers none;
// fails_when=the button is drawn with "No home" chosen or with no field Home at all, is missing with a home chosen, the sheet is asked for another home or without the email, a figure is missing, reworded or its value changed, as a day written another way, the day the figures are of is left out or shown as stored, an added figure is listed without its value, `no_books` is shown as a failure to load or still offers a figure, or `not_the_senders_home` reads otherwise than the table has it;
// no_claim=the answers are stubbed. That a figure is cited only for a home the sender owns today is the command's to hold, whatever a page offers: the server's test. The page shows what the sheet sends and works out nothing of an account.
test("no figure is offered without a home, and a home's figures are the sheet's, under the day they are of", async () => {
  const figure = (number: number) =>
    within(part(number)).queryByRole("button", {
      name: "Add a figure of the account",
    });

  // An address on no record, and one whose people own no home: no Home,
  // and no figure, whichever association is chosen.
  for (const sender of [UNKNOWN, OWNS_NO_HOME]) {
    const waiting = from(sender);
    stub(routesOf(waiting));
    const view = await openReply(staff("manager"), waiting);
    expect(figure(1), sender.standing).toBeNull();
    await waitFor(() => expect(choices(associationField())).toHaveLength(4));
    for (const association of [ABBOTT, BIRCH, CEDAR]) {
      await userEvent.selectOptions(associationField(), association.name);
      expect(homeField(), sender.standing).toBeNull();
      expect(figure(1), sender.standing).toBeNull();
      expect(partButtons(1), sender.standing).toEqual(["Add a section"]);
    }
    view.unmount();
    queryClient.clear();
  }

  // An owner of two homes of one association: none until a home is
  // chosen, and none again with "No home".
  const two = from(OWNER_OF_TWO_HERE);
  stub(routesOf(two));
  const second = await openReply(staff("manager"), two);
  expect(homeField()?.value).toBe("");
  expect(figure(1)).toBeNull();
  await userEvent.selectOptions(homeField() as HTMLSelectElement, "204");
  expect(figure(1)).not.toBeNull();
  await userEvent.selectOptions(homeField() as HTMLSelectElement, "No home");
  expect(figure(1)).toBeNull();
  second.unmount();
  queryClient.clear();

  // An owner of one home: the home is chosen, and the figures are the
  // sheet's, for that home.
  const one = from(OWNER_OF_ONE);
  const { seen } = stub(routesOf(one));
  const third = await openReply(staff("manager"), one);
  expect(partButtons(1)).toEqual([
    "Add a section",
    "Add a figure of the account",
  ]);
  await openFigures(1);
  expect(seen().filter((request) => request.includes("/home-sheet"))).toEqual([
    `GET ${LIST_PATH}/${one.id}/home-sheet?unit_id=${HOME_101.unit_id}`,
  ]);
  const figures = part(1).querySelector(".owner-email-figures") as HTMLElement;
  // Under the day they are of, in words.
  expect(figures.firstElementChild?.textContent).toBe(
    "Figures as of Mar 12, 2025",
  );
  expect(
    Array.from(figures.querySelectorAll(".owner-email-figure")).map(
      (line) => line.textContent,
    ),
  ).toEqual([
    OWED,
    "Amount paid ahead: $0.00",
    "Latest payment received: $310.00",
    // A value is shown as the server sent it, a day among them.
    "Day of the latest payment: February 3, 2025",
    "Latest charge: $310.00",
    "Day the latest charge was due: March 1, 2025",
  ]);
  expect(
    within(figures).getAllByRole("button", { name: "Add this figure" }),
  ).toHaveLength(6);
  await userEvent.click(
    within(figures).getByRole("button", { name: "Close the figures" }),
  );
  expect(part(1).querySelector(".owner-email-figures")).toBeNull();
  expect(sourcesOf(1)).toEqual([]);

  // A figure that is added stands among the sources, with its value, and
  // the list closes. The same figure is not added twice.
  await addFigure(1);
  expect(sourcesOf(1)).toEqual([OWED]);
  expect(part(1).querySelector(".owner-email-figures")).toBeNull();
  await addFigure(1);
  await addFigure(1, "Day of the latest payment");
  expect(sourcesOf(1)).toEqual([
    OWED,
    "Day of the latest payment: February 3, 2025",
  ]);
  third.unmount();
  queryClient.clear();

  // An association with no books: the sentence, in the figures' place.
  for (const [code, words, alert] of [
    ["no_books", NO_BOOKS, false],
    [
      "not_the_senders_home",
      "The sender's address is not on the record of an owner of that home today.",
      true,
    ],
  ] as const) {
    stub({
      ...routesOf(one),
      [sheetOf(one)]: () => json(409, { error_code: code }),
    });
    const view = await openReply(staff("manager"), one);
    await openFigures(1);
    const shown = part(1).querySelector(".owner-email-figures") as HTMLElement;
    expect(shown.firstElementChild?.textContent, code).toBe(words);
    expect(shown.firstElementChild?.getAttribute("role"), code).toBe(
      alert ? "alert" : null,
    );
    expect(
      within(shown).queryByRole("button", { name: "Add this figure" }),
      code,
    ).toBeNull();
    expect(shown.textContent, code).not.toContain("Figures as of");
    view.unmount();
    queryClient.clear();
  }

  // A sheet that cannot be read says so, and is no sentence about books.
  stub({
    ...routesOf(one),
    [sheetOf(one)]: () => json(500, { detail: "Server error" }),
  });
  await openReply(staff("manager"), one);
  await openFigures(1);
  expect(within(part(1)).getByRole("alert").textContent).toBe(
    "Could not load the figures. Try again",
  );
});

// protects=M4-2-1 criterion 18, "The reply's form", and document rule 3: "Add a section" opens a search of the chosen association's documents, by the documents' own search endpoint; each result shows its document's title, its section's number and heading and its snippet, as text; a result an amendment has replaced is shown as replaced, by the one table's pill, and cannot be added; a section that is added stands among the answer's sources, and "Remove" takes it out; the search's box asks on Enter and never sends the reply; with five sources no more is offered; and with no association chosen the search does not open;
// fails_when=the search asks another endpoint or another association, a replaced result has a button that adds it or is not marked as replaced, a result in force has none, an added section is listed otherwise than by its title, its number and its heading, "Remove" takes out another source, Enter in the box sends the letter's reading, a sixth source can be added, or the search opens with no association and asks for one that is not there;
// no_claim=the answers are stubbed. That the command refuses a replaced section and one of another association is the server's test: the form only keeps the first from being added.
test("a section is added through the documents' own search, and a replaced one is shown as replaced and cannot be added", async () => {
  const waiting = from(OWNER_OF_ONE);
  const { calls, seen } = stub(routesOf(waiting));
  const first = await openReply(staff("manager"), waiting);

  await search(1, "pets");
  expect(
    seen().filter((request) => request.includes("/document-search")),
  ).toEqual([`GET /api/associations/${ABBOTT.id}/document-search?q=pets`]);
  // Three results, each with its title, its section and its snippet.
  const results = Array.from(
    part(1).querySelectorAll<HTMLElement>(".owner-email-hits > li"),
  );
  expect(
    results.map((result) => [
      result.querySelector(".owner-email-hit-title")?.textContent,
      result.querySelector(".owner-email-hit-section")?.textContent,
      result.querySelector(".owner-email-hit-snippet")?.textContent,
    ]),
  ).toEqual([
    [PETS.title, "7.2 Pets: Number", "An owner may keep two pets."],
    [OLD_PETS.title, "7.1 Pets: Kinds", "Only household pets may be kept."],
    [FEES.title, "4.1 Late Fees", "A late fee is charged on pets of no kind."],
  ]);
  // The replaced one is marked as replaced, by the one table, and has no
  // button; the two in force have one each.
  const replaced = hit(1, "7.1");
  const mark = replaced.querySelector(".replaced");
  expect(mark?.className).toBe(`replaced ${pillClass(SECTION.replaced)}`);
  expect(mark?.textContent).toBe("Replaced");
  expect(replaced.querySelector("button")).toBeNull();
  expect(
    results.map((result) =>
      Array.from(result.querySelectorAll("button")).map(
        (button) => button.textContent,
      ),
    ),
  ).toEqual([["Add this section"], [], ["Add this section"]]);
  expect(part(1).querySelectorAll(".replaced")).toHaveLength(1);

  // Added: it stands among the sources, and the search closes.
  await userEvent.click(
    within(hit(1, "7.2")).getByRole("button", { name: "Add this section" }),
  );
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(part(1).querySelector(".owner-email-search")).toBeNull();
  // The same section is not added twice; another is.
  await addSection(1, "7.2");
  await addSection(1, "4.1");
  expect(sourcesOf(1)).toEqual([PETS_WORDS, FEES_WORDS]);
  // The sources are numbered in the order they were added, and each has
  // its own "Remove".
  const listed = Array.from(
    part(1).querySelectorAll(".owner-email-sources li"),
  );
  expect(listed.map((line) => line.parentElement?.tagName)).toEqual([
    "OL",
    "OL",
  ]);
  await userEvent.click(
    within(listed[0] as HTMLElement).getByRole("button", { name: "Remove" }),
  );
  expect(sourcesOf(1)).toEqual([FEES_WORDS]);

  // Enter in the box searches, and sends no reply.
  await userEvent.click(
    within(part(1)).getByRole("button", { name: "Add a section" }),
  );
  const box = within(part(1)).getByLabelText("Search the documents");
  expect(document.activeElement).toBe(box);
  fireEvent.change(box, { target: { value: "fees" } });
  await userEvent.type(box, "{Enter}");
  await waitFor(() =>
    expect(part(1).querySelector(".owner-email-hits")).not.toBeNull(),
  );
  expect(
    seen()
      .filter((request) => request.includes("/document-search"))
      .pop(),
  ).toBe(`GET /api/associations/${ABBOTT.id}/document-search?q=fees`);
  expect(await sentTo(calls, letterPathOf(waiting))).toEqual([]);
  // Closing the search adds nothing, and the keyboard's place goes back
  // to the button that opened it.
  await userEvent.click(
    within(part(1)).getByRole("button", { name: "Close the search" }),
  );
  expect(sourcesOf(1)).toEqual([FEES_WORDS]);
  expect(document.activeElement).toBe(
    within(part(1)).getByRole("button", { name: "Add a section" }),
  );
  first.unmount();
  queryClient.clear();

  // An answer rests on at most five sources: with five, no more is
  // offered.
  const five = [1, 2, 3, 4, 5].map((number) => ({
    ...PETS,
    number: `9.${number}`,
    heading: `Rule ${number}`,
  }));
  stub({
    ...routesOf(waiting),
    [searchOf(ABBOTT)]: () => json(200, { items: five }),
  });
  const second = await openReply(staff("manager"), waiting);
  for (const one of five) {
    expect(partButtons(1)).toContain("Add a section");
    await addSection(1, one.number);
  }
  expect(sourcesOf(1)).toHaveLength(5);
  expect(partButtons(1)).toEqual([
    "Remove",
    "Remove",
    "Remove",
    "Remove",
    "Remove",
  ]);
  second.unmount();
  queryClient.clear();

  // With no association chosen there is nothing to search: the search
  // does not open, and the keyboard's place is put in Association.
  const unknown = from(UNKNOWN);
  const { seen: asked } = stub(routesOf(unknown));
  await openReply(staff("manager"), unknown);
  await userEvent.click(
    within(part(1)).getByRole("button", { name: "Add a section" }),
  );
  expect(part(1).querySelector(".owner-email-search")).toBeNull();
  expect(document.activeElement).toBe(associationField());
  expect(asked().filter((request) => request.includes("search"))).toEqual([]);
});

// protects=M4-2-1 criterion 18, "The reply's form": changing the association empties every source, of every answer, after the form asks: a source belongs to the association it was chosen for. While the form asks, nothing has changed; "Cancel" of the question changes nothing, and the keyboard's place goes back to the field; "Change the association" changes it, chooses the home again and empties the sources, and what was typed stays. With no source added the form asks nothing;
// fails_when=a change of the association empties the sources before the form has asked, or leaves a section or a figure of the association before, "Cancel" of the question changes the association, the home or a source, the question's words differ from those the report gives, a typed point or answer is lost with the sources, the home of the association before stays chosen, or the form asks with nothing to empty;
// no_claim=the answers are stubbed. That the command refuses a section of another association's documents is the server's test.
test("changing the association empties every source, after the form asks, and Cancel of the question changes nothing", async () => {
  const waiting = from(OWNER_OF_SEVERAL);
  stub(routesOf(waiting));
  await openReply(staff("manager"), waiting);
  await waitFor(() => expect(choices(associationField())).toHaveLength(4));

  // With no source added the form asks nothing.
  await userEvent.selectOptions(associationField(), BIRCH.name);
  expect(question()).toBeNull();
  await userEvent.selectOptions(associationField(), ABBOTT.name);
  expect(question()).toBeNull();
  expect(homeField()?.value).toBe(HOME_204.unit_id);

  // Two answers, with a section and a figure in the first and a section
  // in the second.
  fireEvent.change(pointField(1), { target: { value: "Pets" } });
  fireEvent.change(answerField(1), {
    target: { value: "An owner may keep two pets." },
  });
  await addSection(1, "7.2");
  await addFigure(1);
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Add another answer" }),
  );
  fireEvent.change(answerField(2), { target: { value: "A late fee is due." } });
  await addSection(2, "4.1");
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);
  expect(sourcesOf(2)).toEqual([FEES_WORDS]);

  // Another association is chosen: the form asks, and nothing has
  // changed yet.
  await userEvent.selectOptions(associationField(), BIRCH.name);
  expect(question(), "the form asks before it changes anything").not.toBeNull();
  const asked = question() as HTMLElement;
  expect(asked.querySelector("p")?.textContent).toBe(ASK_ASSOCIATION);
  expect(document.activeElement).toBe(asked.querySelector("p"));
  expect(
    Array.from(asked.querySelectorAll("button")).map(
      (button) => button.textContent,
    ),
  ).toEqual(["Change the association", "Cancel"]);
  expect(associationField().value).toBe(ABBOTT.id);
  expect(homeField()?.value).toBe(HOME_204.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);
  expect(sourcesOf(2)).toEqual([FEES_WORDS]);
  // While it asks, the letter is not reviewed.
  expect(
    within(replyForm()).getByRole("button", { name: "Review the letter" }),
  ).toHaveProperty("disabled", true);

  // Cancel of the question: nothing changes.
  await userEvent.click(within(asked).getByRole("button", { name: "Cancel" }));
  expect(question()).toBeNull();
  expect(associationField().value).toBe(ABBOTT.id);
  expect(homeField()?.value).toBe(HOME_204.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);
  expect(sourcesOf(2)).toEqual([FEES_WORDS]);
  expect(document.activeElement).toBe(associationField());
  // The form is still open, with what was typed.
  expect(answerField(1).value).toBe("An owner may keep two pets.");

  // Asked again, and answered: the association changes, its home is
  // chosen, and every source of both answers is gone.
  await userEvent.selectOptions(associationField(), BIRCH.name);
  await userEvent.click(
    within(question() as HTMLElement).getByRole("button", {
      name: "Change the association",
    }),
  );
  expect(question()).toBeNull();
  expect(associationField().value).toBe(BIRCH.id);
  expect(homeField()?.value).toBe(HOME_12B.unit_id);
  expect(sourcesOf(1)).toEqual([]);
  expect(sourcesOf(2)).toEqual([]);
  // What was typed stays.
  expect(pointField(1).value).toBe("Pets");
  expect(answerField(1).value).toBe("An owner may keep two pets.");
  expect(answerField(2).value).toBe("A late fee is due.");
  expect(partCount()).toBe(2);
});

// protects=M4-2-1 criterion 18, "The reply's form": changing the home removes every figure, of every answer, after the form asks, and keeps the sections: a figure belongs to the home it was chosen for, and a section to the association. "Cancel" of the question changes nothing. With no figure added the form asks nothing, also where sections were added;
// fails_when=a change of the home removes a figure before the form has asked, leaves a figure of the home before, as one that would then be sent for another home, removes a section, "Cancel" of the question changes the home or a source, the question's words differ from those the report gives, or the form asks where only sections were added;
// no_claim=the answers are stubbed. That the command refuses a figure whose value is not the chosen home's is the server's test.
test("changing the home removes every figure, after the form asks, and keeps the sections", async () => {
  const waiting = from(OWNER_OF_TWO_HERE);
  stub(routesOf(waiting));
  await openReply(staff("manager"), waiting);
  const homeNow = () => homeField() as HTMLSelectElement;

  // Sections alone: the home is changed, and the form asks nothing.
  await addSection(1, "7.2");
  await userEvent.selectOptions(homeNow(), "101");
  expect(question()).toBeNull();
  expect(homeNow().value).toBe(HOME_101.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);

  // A figure in each of two answers, with a section between them.
  await addFigure(1);
  await userEvent.click(
    within(replyForm()).getByRole("button", { name: "Add another answer" }),
  );
  await addFigure(2, "Latest charge");
  await addSection(2, "4.1");
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);
  expect(sourcesOf(2)).toEqual(["Latest charge: $310.00", FEES_WORDS]);

  // Another home is chosen: the form asks, and nothing has changed yet.
  await userEvent.selectOptions(homeNow(), "204");
  expect(question(), "the form asks before it changes anything").not.toBeNull();
  const asked = question() as HTMLElement;
  expect(asked.querySelector("p")?.textContent).toBe(ASK_HOME);
  expect(
    Array.from(asked.querySelectorAll("button")).map(
      (button) => button.textContent,
    ),
  ).toEqual(["Change the home", "Cancel"]);
  expect(homeNow().value).toBe(HOME_101.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);

  // Cancel of the question: nothing changes.
  await userEvent.click(within(asked).getByRole("button", { name: "Cancel" }));
  expect(question()).toBeNull();
  expect(homeNow().value).toBe(HOME_101.unit_id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS, OWED]);
  expect(sourcesOf(2)).toEqual(["Latest charge: $310.00", FEES_WORDS]);
  expect(document.activeElement).toBe(homeNow());

  // Asked again, and answered: every figure is gone, and the sections
  // stay.
  await userEvent.selectOptions(homeNow(), "204");
  await userEvent.click(
    within(question() as HTMLElement).getByRole("button", {
      name: "Change the home",
    }),
  );
  expect(question()).toBeNull();
  expect(homeNow().value).toBe(HOME_204.unit_id);
  expect(associationField().value).toBe(ABBOTT.id);
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(sourcesOf(2)).toEqual([FEES_WORDS]);

  // To "No home", with a figure again: asked, and then no figure is
  // offered any more.
  await addFigure(1);
  await userEvent.selectOptions(homeNow(), "No home");
  expect(question()?.querySelector("p")?.textContent).toBe(ASK_HOME);
  await userEvent.click(
    within(question() as HTMLElement).getByRole("button", {
      name: "Change the home",
    }),
  );
  expect(homeNow().value).toBe("");
  expect(sourcesOf(1)).toEqual([PETS_WORDS]);
  expect(partButtons(1)).not.toContain("Add a figure of the account");
});

// protects=M4-2-1 criterion 18, "The reply's form": a reply holds one answer to begin with and at most twelve: "Add another answer" adds one, and is gone at twelve; each answer but the first has "Remove this answer", which takes that answer out and leaves the others as they were typed, in their order; and each answer holds "What this answers", "Answer", which is required, and "Sources";
// fails_when=a thirteenth answer can be added, the button is gone before twelve, the first answer can be removed, a later one cannot, removing an answer takes out another or moves what was typed into another answer's fields, or an answer's block lacks one of its three parts;
// no_claim=the form alone; that the command refuses more than twelve parts is the payload's rule and the server's test.
test("Add another answer stops at twelve, and the first answer has no Remove this answer", async () => {
  const waiting = from(OWNER_OF_ONE);
  stub(routesOf(waiting));
  await openReply(staff("manager"), waiting);
  const another = () =>
    within(replyForm()).queryByRole("button", { name: "Add another answer" });

  // One answer to begin with, with its three parts, and no way to take
  // it out.
  expect(partCount()).toBe(1);
  expect(
    Array.from(part(1).children).map((child) =>
      child.tagName === "LABEL"
        ? (child.firstChild?.textContent ?? "")
        : child.tagName.toLowerCase(),
    ),
  ).toEqual(["legend", "What this answers", "Answer", "div"]);
  expect(part(1).querySelector(".owner-email-sources h3")?.textContent).toBe(
    "Sources",
  );
  expect(pointField(1).required).toBe(false);
  expect(answerField(1).required).toBe(true);
  expect(partButtons(1)).not.toContain("Remove this answer");

  // Up to twelve.
  for (let count = 2; count <= 12; count += 1) {
    await userEvent.click(another() as HTMLElement);
    expect(partCount()).toBe(count);
    fireEvent.change(answerField(count), {
      target: { value: `Answer number ${count}` },
    });
  }
  expect(another()).toBeNull();
  expect(
    Array.from(replyForm().querySelectorAll("legend")).map(
      (legend) => legend.textContent,
    ),
  ).toEqual(
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((number) => `Answer ${number}`),
  );
  // Each but the first can be taken out.
  expect(partButtons(1)).not.toContain("Remove this answer");
  for (let number = 2; number <= 12; number += 1) {
    expect(partButtons(number), String(number)).toContain("Remove this answer");
  }

  // The fifth is removed: the others keep what was typed, in their
  // order, and one more can be added again.
  fireEvent.change(answerField(1), { target: { value: "The first answer" } });
  await userEvent.click(
    within(part(5)).getByRole("button", { name: "Remove this answer" }),
  );
  expect(partCount()).toBe(11);
  expect(
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map(
      (number) => answerField(number).value,
    ),
  ).toEqual([
    "The first answer",
    "Answer number 2",
    "Answer number 3",
    "Answer number 4",
    "Answer number 6",
    "Answer number 7",
    "Answer number 8",
    "Answer number 9",
    "Answer number 10",
    "Answer number 11",
    "Answer number 12",
  ]);
  expect(another()).not.toBeNull();
  expect(partButtons(1)).not.toContain("Remove this answer");
  expect(screen.queryByRole("group", { name: "Answer 12" })).toBeNull();
});

// protects=M4-2-1, "The reply's form": the form asks the company's associations once, by the reading the questionnaire's form asks, and nothing else until a person searches or opens a home's figures; and it asks no letter until "Review the letter" is pressed;
// fails_when=opening the form asks the home's sheet, the documents or the letter unasked, asks the associations twice, or asks them through another reading;
// no_claim=the answers are stubbed, with one page of associations.
test("opening the form asks the company's associations and nothing else", async () => {
  const waiting = from(OWNER_OF_ONE);
  const { seen, calls } = stub(routesOf(waiting));
  await openReply(staff("manager"), waiting);
  await waitFor(() => expect(choices(associationField())).toHaveLength(3));
  expect(seen().sort()).toEqual(
    [
      `GET ${LIST_PATH}?status=waiting&limit=50`,
      `GET ${LIST_PATH}/${waiting.id}`,
      `${ASSOCIATIONS_ROUTE}?limit=200`,
    ].sort(),
  );
  expect(await sentTo(calls, letterPathOf(waiting))).toEqual([]);
  expect(letterOf(waiting)).toBe(`POST ${LIST_PATH}/${waiting.id}/letter`);
});
