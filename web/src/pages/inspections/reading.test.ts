// The addresses of the Inspections page and the place an address names
// (docs/specs/m4-7-1-inspections.md, the table of addresses under "The
// page"): each of the six is written in `reading.ts` and nowhere else, and
// `placeOf` reads it back.
import { expect, test } from "vitest";
import {
  documentAddress,
  imageAddress,
  inspectionsKey,
  letterAddress,
  placeOf,
  roundAddress,
  roundsAddress,
  rulesAddress,
  violationAddress,
  violationsAddress,
} from "./reading";

const A = "01960000-0000-7000-8000-0000000000a1";
const ROUND = "01960000-0000-7000-8000-0000000000f1";
const PHOTOGRAPH = "01960000-0000-7000-8000-0000000000f5";
const VIOLATION = "01960000-0000-7000-8000-0000000000f3";
const DOCUMENT = "01960000-0000-7000-8000-0000000000d1";
const UNDER = `/associations/${A}/inspections`;

// protects=M4-7-1 criterion 21 and the spec's table of addresses: each of the six addresses of the page is the one the spec's table gives, with a round's filter and its open photograph and a list's filter after the question mark, so that a link, a thing of the Audit log and a line of Work all lead to the same place;
// fails_when=an address is written otherwise than here, a name with no value is written into an address or ends it in `null` or `undefined`, the filter of a round stands after its photograph, a value is not escaped, or the image's address is another than the reading's own;
// no_claim=the functions alone; that each address opens its view is `Inspections.test.tsx`'s, and that the server answers at the image's address is the server's tests'.
test("the six addresses are the spec's, and a name with no value is no part of one", () => {
  expect(roundsAddress(A)).toBe(UNDER);
  expect(roundAddress(A, ROUND)).toBe(`${UNDER}/rounds/${ROUND}`);
  expect(roundAddress(A, ROUND, {})).toBe(`${UNDER}/rounds/${ROUND}`);
  expect(roundAddress(A, ROUND, { photograph: PHOTOGRAPH })).toBe(
    `${UNDER}/rounds/${ROUND}?photograph=${PHOTOGRAPH}`,
  );
  expect(roundAddress(A, ROUND, { state: "all" })).toBe(
    `${UNDER}/rounds/${ROUND}?state=all`,
  );
  expect(
    roundAddress(A, ROUND, {
      state: "finding_recorded",
      photograph: PHOTOGRAPH,
    }),
  ).toBe(
    `${UNDER}/rounds/${ROUND}?state=finding_recorded&photograph=${PHOTOGRAPH}`,
  );
  // A name that holds nothing is left out.
  expect(roundAddress(A, ROUND, { state: null, photograph: null })).toBe(
    `${UNDER}/rounds/${ROUND}`,
  );
  expect(
    roundAddress(A, ROUND, { state: undefined, photograph: PHOTOGRAPH }),
  ).toBe(`${UNDER}/rounds/${ROUND}?photograph=${PHOTOGRAPH}`);

  expect(violationsAddress(A)).toBe(`${UNDER}/violations`);
  expect(violationsAddress(A, { status: null })).toBe(`${UNDER}/violations`);
  expect(violationsAddress(A, { status: "to_notice" })).toBe(
    `${UNDER}/violations?status=to_notice`,
  );
  expect(violationAddress(A, VIOLATION)).toBe(
    `${UNDER}/violations/${VIOLATION}`,
  );
  expect(violationAddress(A, VIOLATION, { status: "closed" })).toBe(
    `${UNDER}/violations/${VIOLATION}?status=closed`,
  );
  expect(letterAddress(A, VIOLATION, 2)).toBe(
    `${UNDER}/violations/${VIOLATION}/notices/2`,
  );
  expect(rulesAddress(A)).toBe(`${UNDER}/rules`);

  // A value is written so that it stays one value.
  expect(violationsAddress(A, { status: "a&b=c" })).toBe(
    `${UNDER}/violations?status=a%26b%3Dc`,
  );
  for (const address of [
    roundsAddress(A),
    roundAddress(A, ROUND, { state: null }),
    violationsAddress(A, {}),
    violationAddress(A, VIOLATION, { status: undefined }),
    rulesAddress(A),
  ]) {
    expect(address).not.toMatch(/null|undefined|\?$/);
  }

  // The one address of an image, and a document's on its own page.
  expect(imageAddress(PHOTOGRAPH)).toBe(
    `/api/inspection-photographs/${PHOTOGRAPH}/image`,
  );
  expect(documentAddress(A, DOCUMENT)).toBe(
    `/associations/${A}/documents/${DOCUMENT}`,
  );
  // The page's reading is kept for one association.
  expect(inspectionsKey(A)).toEqual(["inspections", A]);
  expect(inspectionsKey("b")).not.toEqual(inspectionsKey(A));
});

// protects=M4-7-1 criterion 21: the view is read from the path alone, as the shell reads its tabs: each of the six addresses names its view with the ids it holds, and a path that is none of the six names no view, so that the frame never draws a view under an address that is another's;
// fails_when=an address `reading.ts` writes is read as another view or loses an id, a path of another page, a path with a part too many or an empty part between two strokes is read as a view, a letter is read without its number, or what follows the question mark changes the view;
// no_claim=the function alone, with paths written here; the router hands the frame a path without what follows the question mark.
test("placeOf reads each of the six addresses back, and no other path", () => {
  expect(placeOf(roundsAddress(A))).toEqual({
    view: "rounds",
    associationId: A,
  });
  expect(placeOf(`${UNDER}/`)).toEqual({ view: "rounds", associationId: A });
  expect(placeOf(roundAddress(A, ROUND))).toEqual({
    view: "round",
    associationId: A,
    roundId: ROUND,
  });
  expect(placeOf(violationsAddress(A))).toEqual({
    view: "violations",
    associationId: A,
    violationId: undefined,
  });
  expect(placeOf(violationAddress(A, VIOLATION))).toEqual({
    view: "violations",
    associationId: A,
    violationId: VIOLATION,
  });
  expect(placeOf(letterAddress(A, VIOLATION, 2))).toEqual({
    view: "letter",
    associationId: A,
    violationId: VIOLATION,
    number: "2",
  });
  expect(placeOf(rulesAddress(A))).toEqual({ view: "rules", associationId: A });
  // The number of a letter is the address's own text.
  expect(placeOf(`${UNDER}/violations/${VIOLATION}/notices/x`)).toEqual({
    view: "letter",
    associationId: A,
    violationId: VIOLATION,
    number: "x",
  });

  for (const path of [
    "/",
    "/associations",
    `/associations/${A}`,
    `/associations/${A}/documents`,
    `/associations/${A}/inspection`,
    `/associations//inspections`,
    `/portal/${A}/inspections`,
    `${UNDER}/rounds`,
    `${UNDER}/rounds/${ROUND}/more`,
    `${UNDER}/rounds//`,
    `${UNDER}/rules/more`,
    `${UNDER}/violations/${VIOLATION}/notices`,
    `${UNDER}/violations/${VIOLATION}/letters/1`,
    `${UNDER}/violations/${VIOLATION}/notices/1/more`,
    `${UNDER}//rules`,
    `${UNDER}/photographs`,
  ]) {
    expect(placeOf(path), path).toBeNull();
  }
});
