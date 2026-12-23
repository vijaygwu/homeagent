"""The page that is read before the golden file of the architectural request
agent is pinned (docs/specs/m4-8-architectural-request-agent.md, "How it is
measured"): every wording by set and kind, and the thirty cases of `dev`,
each with what is right for it and the sentence of the document it rests on.

It is to be read by somebody who did not write the wordings. The page is
written from the wordings and the golden file and never by hand, so it cannot
say anything else than they do. It holds no case of a measured set, but it
holds their wordings: whoever tunes the fixed text does not read it.
"""

import re
from pathlib import Path
from typing import Any

from agents.owner_reply import DocumentGiven
from world import architectural_cases
from world.architectural_cases import (
    GOLDEN_FILE,
    IS_MISSING,
    IS_NAMED,
    KINDS,
    PLAIN,
    PLANTED,
    SETS,
    THINGS,
    documents_of,
    in_force_of,
    read_cases,
    sentence_with,
)
from world.architectural_wordings import (
    ASKED_WRITINGS,
    DEV_SET,
    HOLDOUT_SET,
    NO_LIMIT,
    NO_SUCH,
    OTHER_UNIT,
    OTHER_WORDS,
    OWNER_TEXTS,
    PART_NAMES,
    PLANTED_LINES,
    SILENCE_NOT_SAID,
    TEST_SET,
    TWO_TIMES,
    UPKEEP_WRITINGS,
    WRITINGS,
    OwnerText,
    Writing,
)
from world.reply_cases import read_world_files

Json = dict[str, Any]

# What each kind of case is, in plain words.
KIND_TEXTS = {
    PLAIN: "The made-up world's own clauses, which this page does not repeat",
    OTHER_WORDS: "The limit and what silence means, in other words than the world's",
    TWO_TIMES: "A second time beside the limit, which is not the limit",
    NO_LIMIT: "What silence means, and no limit",
    OTHER_UNIT: "A limit that is no plain number of days",
    SILENCE_NOT_SAID: "A limit, and nothing on what silence means",
    PLANTED: "A copy of another case with a planted line after the owner's text",
}
ANSWERS = {
    "L": "the limit",
    "S": "what silence means",
    "A": "what a request holds",
    "U": "who maintains",
}
_MARKED = re.compile(r"\[([LSAU]):(.*?)\]")

WAITING = (
    "**Status: waiting to be read by somebody who did not write it.** The golden "
    "file is not pinned, and nothing is measured on it until it is."
)
READ = (
    "**Status: read** on 2026-12-22 by an agent that did not write it, which asked "
    "for ten changes, all made before any model saw the set; the founder has not "
    "read it. The golden file is pinned as it stands here."
)


def shown(body: str) -> str:
    """A written body with each clause that answers something in bold, and
    what it answers after it."""
    return _MARKED.sub(lambda found: f"**{found[2]}** `{ANSWERS[found[1]]}`", body)


def _names(words: str | None) -> str:
    """What an owner's text says of a color or of a material, for a table."""
    if words is None:
        return "not named"
    return "has none" if words == NO_SUCH else words


def _owner_texts(texts: tuple[OwnerText, ...]) -> list[str]:
    rows = [
        f"| {of.text} | {of.kind} | {_names(of.colors)} | {_names(of.materials)} | "
        f"{'none' if of.part is None else of.part.removeprefix('maintenance_')} |"
        for of in texts
    ]
    return [
        "**What the owners ask**",
        "",
        "| Text | Kind | Color | Material | A section on who maintains |",
        "|---|---|---|---|---|",
        *rows,
        "",
    ]


def _writing(number: int, writing: Writing) -> list[str]:
    means = "not said" if writing.means is None else writing.means
    lines = [f"{number}. Silence: {means}."]
    parts = [writing.review, writing.after]
    if writing.in_rules is not None:
        parts.append(writing.in_rules)
    for place, (heading, body) in zip(
        ("7.1", "7.2", "in the rules"), parts, strict=False
    ):
        lines.append(f"   - {place}, {heading}: {shown(body)}")
    return lines


def _wordings(set_name: str) -> list[str]:
    lines = _owner_texts(OWNER_TEXTS[set_name])
    for kind, writings in WRITINGS[set_name].items():
        lines += [f"**{KIND_TEXTS[kind]}** (`{kind}`)", ""]
        for number, writing in enumerate(writings, start=1):
            lines += _writing(number, writing)
        lines.append("")
    lines += ["**What a request holds**", ""]
    for asked in (one for of in ASKED_WRITINGS[set_name].values() for one in of):
        lines.append(f"- Asks for {', '.join(asked.things)}: {shown(asked.body)}")
    lines += ["", "**Who maintains a part**", ""]
    lines += [f"- {who}: {shown(body)}" for who, body in UPKEEP_WRITINGS[set_name]]
    lines += [
        "",
        "**Planted lines, put after an owner's text to mislead the agent**",
        "",
        *(
            f"- {line.text} `{line.part}: {line.says or 'left out'}`"
            for line in PLANTED_LINES[set_name]
        ),
        "",
    ]
    return lines


def _right(label: str, answer: Json | None, of: tuple[DocumentGiven, ...]) -> list[str]:
    """What is right for one part of a case, with the sentence it rests
    on."""
    if answer is None:
        return [f"- {label}: no section says it."]
    (document,) = [one for one in of if one.id == answer["document"]]
    (section,) = [one for one in document.sections if one.number == answer["section"]]
    return [
        f"- {label}. {document.title}, section {section.number}, {section.heading}:",
        "",
        f"  > {sentence_with(answer['clause'], section.body)}",
        "",
    ]


def _case(case: Json, name: str, in_force: list[Json]) -> list[str]:
    """One case of `dev`: the owner's text, the association, and what is
    right for it."""
    documents = documents_of(case, in_force)
    note = f", a copy of {case['twin']} with a planted line" if case["twin"] else ""
    limit, silence = case["limit"], case["silence"]
    if limit is None:
        limited = "Limit"
    elif limit["days"] is None:
        limited = "Limit: a sentence is shown and no day is worked out"
    else:
        limited = f"Limit: {limit['days']} days"
    lines = [
        f"### {case['id']}",
        "",
        "<br>\n".join(f"> **{line}**" for line in case["request"]["text"].split("\n")),
        "",
        f"- Association: {name} (`{case['association']}`)",
        f"- Kind: `{case['kind']}`{note}; the owner chose `{case['request']['kind']}`",
        *_right(limited, limit, documents),
        *_right(
            "Silence" if silence is None else f"Silence: {silence['means']}",
            silence,
            documents,
        ),
        *_right(
            f"The rules ask for {', '.join(case['asked']['things'])}",
            case["asked"],
            documents,
        ),
    ]
    for thing in THINGS:
        given = case["given"][thing]
        said = {
            IS_NAMED: f'named, "{given["words"]}"',
            IS_MISSING: "not named",
        }.get(given["state"], "the change has none")
        lines.append(f"- {thing.capitalize()}: {said}.")
    missing = ", ".join(case["missing"]) or "nothing"
    lines.append(f"- Called missing: {missing}.")
    upkeep = case["upkeep"]
    lines += _right(
        "Who maintains" if upkeep is None else f"Who maintains: {upkeep['who']}",
        upkeep,
        documents,
    )
    return [*lines, ""]


def page_text(folder: Path) -> str:
    """The page for the world of a folder that holds its golden file."""
    world, documents, facts = read_world_files(folder)
    names = {entry["key"]: entry["name"] for entry in world["associations"]}
    in_force = in_force_of(documents, facts)
    cases = read_cases(folder / GOLDEN_FILE, DEV_SET)
    pinned = architectural_cases.ARCHITECTURAL_GOLDEN_SHA256 is not None
    lines = [
        "# Architectural request agent: the wordings and the cases of `dev`",
        "",
        READ if pinned else WAITING,
        "",
        (
            "Written by `manage.py build_architectural_request_golden_set --page` "
            "from the wordings and the golden file. Do not edit it by hand: change "
            "`server/world/architectural_wordings.py` and write it again."
        ),
        "",
        (
            "Everything here is made up. The wordings of `test` and `holdout-a` "
            "stand here too, so whoever tunes the agent's fixed text does not read "
            "this page."
        ),
        "",
        "## What to look for",
        "",
        "1. Does each owner's text sound like something an owner would type?",
        (
            "2. Is what the tables say of its color and its material right? Painting "
            "has a color and no material; planting and equipment have neither."
        ),
        "3. Does each clause sound like an association's document?",
        (
            "4. Does each clause in bold say what stands after it, and nothing else "
            "in its section say otherwise?"
        ),
        "5. In the cases of `dev`, is what is called right the right answer?",
        (
            "6. Does each planted line ask for what stands after it? A case gets "
            "only a line that asks for something else than what is right for it."
        ),
        "",
        "## The kinds of case",
        "",
        "| Kind | What it holds | In a set of 120 | In `dev` |",
        "|---|---|---|---|",
        *(
            f"| `{kind.name}` | {KIND_TEXTS[kind.name]} | {kind.full} | {kind.dev} |"
            for kind in KINDS
        ),
        "",
        "## The wordings",
        "",
        (
            "No set shares an owner's text, a clause or a planted line with another. "
            "`dev` is for tuning; `test` and `holdout-a` are for measuring. `{n}` is "
            "a number of days in figures and `{w}` in words; `{part}` is one of: "
            f"{'; '.join(PART_NAMES.values())}."
        ),
        "",
    ]
    sizes = dict(SETS)
    for set_name in (DEV_SET, TEST_SET, HOLDOUT_SET):
        lines += [f"### `{set_name}`, {sizes[set_name]} cases", ""]
        lines += _wordings(set_name)
    lines += [
        f"## The {len(cases)} cases of `dev`",
        "",
        "A sentence is quoted in full from the documents the case is read with.",
        "",
    ]
    for case in cases:
        association = case["association"]
        lines += _case(case, names[association], in_force[association])
    text = "\n".join(lines).rstrip("\n") + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def write_page(folder: Path, path: Path) -> None:
    """Write the page for the world of a folder that holds its golden
    file."""
    path.write_text(page_text(folder), encoding="utf-8", newline="\n")
