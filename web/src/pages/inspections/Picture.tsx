// A photograph of a home, drawn (docs/specs/m4-7-1-inspections.md, "A
// photograph"): the one element of the screens that shows a picture. Its
// source is the photograph's own address on this server, so it is data the
// product was given and no file of the screens, and it asks no other
// origin. `images.test.ts` holds that no other file writes such an element.
import { dayInWords } from "../../dates";
import { type Home, imageAddress, type PictureOf } from "./reading";

/**
 * The picture of one photograph. It has the stored width and height as its
 * attributes, so that nothing moves when the bytes arrive, and the style
 * sheet draws it no wider than its pane. Its alternative text names the
 * home and the day: "Photograph of", the label, the street, "taken on" and
 * the day in words. The label and the street are text, as they came.
 *
 * `picture` takes what a reading sends of a photograph to show it, and a
 * later photograph of a violation: an id, the stored width and height, and
 * the day its round was walked. `home` takes a home as every reading of
 * the page sends one.
 */
export function Picture({
  picture,
  home,
}: {
  picture: Pick<PictureOf, "id" | "width" | "height" | "walked_on">;
  home: Pick<Home, "label" | "street">;
}) {
  return (
    <img
      className="inspection-picture"
      src={imageAddress(picture.id)}
      width={picture.width}
      height={picture.height}
      alt={`Photograph of ${home.label}, ${home.street}, taken on ${dayInWords(picture.walked_on)}`}
    />
  );
}
