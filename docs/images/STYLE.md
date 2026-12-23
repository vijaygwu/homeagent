# The diagrams' style

The pictures of the README are drawn to one style, so that twelve of them read as one set. This file is the style; `build.py` holds the colours' values.

## Files

- `src/NN-name.svg` is a diagram's one source, written by hand. It names its colours as `{{ground}}`, `{{ink}}` and so on.
- `python3 build.py` writes `NN-name.light.svg` and `NN-name.dark.svg` from each source. Only a source is edited.
- `python3 build.py --check` fails where a built file is missing or stale.
- A source lists, in a comment under its `<desc>`, the files its boxes were traced to.

## One idea each

A diagram answers one question, stated in its subtitle. It holds about 40 words at most. A label is a noun or a short phrase, in sentence case.

## Canvas

1600 × 900 for a wide diagram, 1600 × 1100 for a tall one. A margin of 60. Positions are multiples of 10 where they can be.

## Colours

| Name | Used for |
|---|---|
| `ground` | The page |
| `surface` | The inside of a box of code |
| `ink` | Text, and the stroke of a box of code |
| `muted` | Notes, tags and plain arrows |
| `line` | The stroke of a group and of a dashed band |
| `accent`, `accent-tint` | The one path the eye should follow; an agent |
| `person`, `person-tint` | A person, or a screen a person uses |
| `stored`, `stored-tint` | Data at rest |

Measured on 2026-12-21, in both themes: every pair of text and ground a diagram uses holds at least 4.5 to 1. The lowest is `accent` on `ground` in the light theme, 4.7. Whoever changes a value measures the pairs again.

No colour is written in a source: a source uses the names alone.

## Shapes

| Thing | Shape | Class |
|---|---|---|
| A person, or a person's screen | A pill | `person` |
| Code | A rounded rectangle, radius 10 | `box` |
| An agent | A rectangle with cut corners | `agent` |
| Stored data | A cylinder | `stored` |
| The box a diagram is about | A rounded rectangle with a stroke of 3 in `accent` | `key` |
| Things that run together | A rounded outline, radius 16 | `group` |
| A boundary, such as "laptop only" | A dashed outline | `band` |

No shadow, no gradient, no picture inside a picture. Nothing is told by colour alone: each kind has its own shape, and diagram 3 holds the legend.

## Type

The stack is `-apple-system, "Segoe UI", Helvetica, Arial, sans-serif`. GitHub shows an SVG as an image, and an image loads no font from elsewhere.

| Class | Size | Used for |
|---|---|---|
| `title` | 34, weight 600 | The diagram's name |
| `sub` | 20, muted | The question it answers |
| `label` | 22, weight 600, centred | A box's name |
| `step` | 17, weight 600, centred | The name of a box in a row of eight |
| `note` | 17, muted, centred | One or two lines under or inside a box |
| `tag` | 17, muted | A group's name, a plain arrow's word |
| `on-accent` | 17, weight 600, accent | A word on the main path |

A label fills at most 80% of its box's width as drawn, since the fonts of the stack differ in width.

## Arrows

- `flow`: muted, 1.5 wide, for an ordinary step.
- `main`: accent, 2.5 wide, for the path the diagram is about. A diagram has one main path.
- Lines run level or upright, with square corners. An arrow carries a word only where the word says something.

## What a source must not hold

No `<script>`, no `<foreignObject>`, no outside font, image or style sheet, and no real person's name, address or account number.

## Checking a diagram

1. `python3 build.py`.
2. Render both themes at 900 wide, the light one at 450 wide, and the light one with Arial in the place of the stack. Look at each: no text clipped or touching an edge, and readable when small.
3. Show the picture alone to someone who has not seen it and ask what it says. The answer should be the subtitle.
