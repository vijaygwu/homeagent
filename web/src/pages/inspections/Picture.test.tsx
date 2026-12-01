// A photograph, drawn (docs/specs/m4-7-1-inspections.md, "A photograph",
// and the rule proposed as inspection rule 13): the one element of the
// screens that shows a picture has the photograph's own address on this
// server as its source, the stored width and height, and an alternative
// text that names the home and the day.
import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { Picture } from "./Picture";
import type { Home, LaterPhotograph, PictureOf } from "./reading";

const PHOTOGRAPH_ID = "01960000-0000-7000-8000-0000000000f5";
const ROUND_ID = "01960000-0000-7000-8000-0000000000f1";
const PICTURE: PictureOf = {
  id: PHOTOGRAPH_ID,
  round_id: ROUND_ID,
  walked_on: "2025-02-12",
  width: 800,
  height: 600,
};
const HOME: Home = {
  id: "01960000-0000-7000-8000-0000000000b1",
  label: "0042",
  street: "961 Ashlee Grove",
};

// protects=a photograph is shown from this server's own address for it and from nowhere else, with the stored width and height on its element so that nothing moves when the bytes arrive, and a person who cannot see it is told which home it is of and on which day it was taken;
// fails_when=the element's source is another address than the image's own, a width or a height is missing or is not the stored one, the alternative text lacks the label, the street or the day, writes the day as stored, or is empty, more than one element is drawn, or the picture is given a link or a caption of its own;
// no_claim=jsdom decodes no picture and lays nothing out: that the picture is drawn no wider than its pane is the style sheet's rule, held by `styles.test.ts`, and what a browser decodes is the browser file's.
test("a picture has the image's address, the stored size and an alternative text that names the home and the day", () => {
  const { container } = render(<Picture picture={PICTURE} home={HOME} />);
  const drawn = container.querySelectorAll("img");
  expect(drawn).toHaveLength(1);
  const picture = drawn[0] as HTMLImageElement;
  expect(picture.getAttribute("src")).toBe(
    `/api/inspection-photographs/${PHOTOGRAPH_ID}/image`,
  );
  expect(picture.getAttribute("width")).toBe("800");
  expect(picture.getAttribute("height")).toBe("600");
  expect(picture.getAttribute("alt")).toBe(
    "Photograph of 0042, 961 Ashlee Grove, taken on Feb 12, 2025",
  );
  expect(picture.className).toBe("inspection-picture");
  // The element and nothing around it: the view that draws it says the
  // rest.
  expect(container.children).toHaveLength(1);
  expect(container.firstElementChild).toBe(picture);
  expect(container.textContent).toBe("");
  // It names no other origin and no file of the screens.
  expect(picture.getAttribute("src")).toMatch(/^\/api\//);
  expect(picture.hasAttribute("srcset")).toBe(false);
});

// protects=a later photograph of a violation, which a reading sends with its pickup day beside its size, is drawn by the same element, with its own size; and a label or a street a person recorded is shown as text, character for character;
// fails_when=the element takes a size from anything but what it is handed, a later photograph cannot be handed to it, or a label that holds markup is set as markup in the alternative text or anywhere else;
// no_claim=the values are written by the test.
test("a later photograph is drawn with its own size, and a home's words are text", () => {
  const later: LaterPhotograph = {
    id: "01960000-0000-7000-8000-0000000000f6",
    round_id: "01960000-0000-7000-8000-0000000000f2",
    walked_on: "2025-03-12",
    pickup_day: false,
    width: 640,
    height: 480,
  };
  const { container } = render(
    <Picture
      picture={later}
      home={{ label: '<b>7</b> "A"', street: "1 Elm & Oak Way" }}
    />,
  );
  const picture = container.querySelector("img") as HTMLImageElement;
  expect(picture.getAttribute("src")).toBe(
    "/api/inspection-photographs/01960000-0000-7000-8000-0000000000f6/image",
  );
  expect([
    picture.getAttribute("width"),
    picture.getAttribute("height"),
  ]).toEqual(["640", "480"]);
  expect(picture.getAttribute("alt")).toBe(
    'Photograph of <b>7</b> "A", 1 Elm & Oak Way, taken on Mar 12, 2025',
  );
  expect(container.querySelector("b")).toBeNull();
});
