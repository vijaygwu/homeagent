# 0038: the look of the screens

Date: 2026-11-27
Decided by: the founder for the three choices below; the founder's session for the drawing and the design that follows, which the founder saw as a drawing and chose.

## Decision

Every screen that exists gets one look, drawn in `docs/design/look.html` and specified in `docs/specs/d1-look-of-the-screens.md`: a light page, white cards, a navigation at the side, tabs for an association's pages, pills for a state, and an agent's coding shown as a list with ticks.

### The founder's choices

| Question | Choice |
|---|---|
| Which pages | All that exist: the staff's and the owner's |
| Whose look | homeagent's own, with the feel of the pictures the founder showed |
| New screens seen in those pictures | Not in this piece |

### The design that follows

1. **A drawing first.** The founder was shown five screens as a page that opens in a browser, and said yes to it before anything was built. The drawing is kept in the repository as the reference.
2. **The stylesheet first, the markup second, the behaviour not at all.** The piece changes how screens look and how a person moves between them. The shell asks the server nothing, so no page makes a request it did not make before.
3. **Values with names.** Every colour is named once at the top of the stylesheet, and a test holds the stylesheet to that and to a contrast of 4.5 to 1.
4. **Nothing from outside.** No font file, no icon set, no framework, no dependency, no request to another origin. The type is the machine's own; the icons and the mark are drawn in the code.
5. **Existing tests stay.** Where the new navigation gives a second link of a name a test looked for, the test's query is narrowed to where it meant to look, and each such change is listed. Nothing else in an existing test changes.
6. **The side navigation is `header.app-header`.** What hides the header when a packet is printed hides the navigation, and the packet's print stays as it is.

## Why

- The demo is shown to the owner of a management firm, who compares it with what they use. A product that looks unfinished is taken for one.
- The clean-room rule of `CLAUDE.md` forbids copying a competitor's screens, text or name. A feel, which every product of this kind shares, is not a screen: light cards, a navigation at the side and pills are common practice. So the look was drawn anew, the implementing agent is not shown the pictures, and the spec's rule 6 says so.
- The screens' whole look was one stylesheet and one header, which makes this cheap now. It costs more with every page added.

## Revisit

- When the first new screen of those left out is specified: a dashboard needs counts the server does not give today.
- When a firm asks for its own colours or mark: the named values are where that would be done.
- When the lender questionnaire's page is merged: it takes the look then.
