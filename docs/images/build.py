"""Write the light and the dark file of every diagram from its one source.

A source, `src/NAME.svg`, names its colours as `{{ground}}`, `{{ink}}` and so
on. This script writes `NAME.light.svg` and `NAME.dark.svg` beside this file,
with each name exchanged for the theme's value. `python3 build.py` builds;
`python3 build.py --check` builds nothing and fails where a built file is
missing or is not what its source gives.

Standard library only. The colours' values are here and nowhere else;
STYLE.md says what each name is for.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
PALETTE = {
    "light": {
        "ground": "#FAF9F5",
        "surface": "#FFFFFF",
        "ink": "#1F1E1D",
        "muted": "#63625D",
        "line": "#B9B7AE",
        "accent": "#B5532F",
        "accent-tint": "#F7E9E2",
        "person": "#34617F",
        "person-tint": "#E6EEF3",
        "stored": "#4F6B3F",
        "stored-tint": "#E8EEE3",
    },
    "dark": {
        "ground": "#1F1E1D",
        "surface": "#2A2927",
        "ink": "#F0EEE6",
        "muted": "#ABA9A1",
        "line": "#5C5A55",
        "accent": "#E58F6C",
        "accent-tint": "#3A2A23",
        "person": "#94BBD6",
        "person-tint": "#25313A",
        "stored": "#A9C398",
        "stored-tint": "#2A3325",
    },
}
NAME = re.compile(r"\{\{([a-z-]+)\}\}")


def built(source: str, theme: str) -> str:
    colours = PALETTE[theme]

    def value(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in colours:
            raise SystemExit(f"build: no colour is named {name}")
        return colours[name]

    return NAME.sub(value, source)


def main() -> int:
    check = sys.argv[1:] == ["--check"]
    wrong = 0
    for path in sorted((HERE / "src").glob("*.svg")):
        source = path.read_text(encoding="utf-8")
        for theme in PALETTE:
            target = HERE / f"{path.stem}.{theme}.svg"
            text = built(source, theme)
            if not check:
                target.write_text(text, encoding="utf-8")
            elif not target.exists() or target.read_text(encoding="utf-8") != text:
                print(f"build: {target.name} is not what its source gives")
                wrong += 1
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
