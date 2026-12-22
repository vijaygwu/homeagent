"""The page the founder reads before the golden file of the homeowner
assistant is pinned (docs/specs/m4-3-homeowner-assistant.md, "For the
builder", 3): every wording by set and kind, and the forty cases of `dev`,
each with what is right for it and the sentence of the document it rests
on.

The page is written from the wordings and the golden file and never by
hand, so it cannot say anything else than they do. It holds no case of a
measured set.
"""

import re
from pathlib import Path
from typing import Any

from world import question_cases
from world.question_cases import GOLDEN_FILE, SETS, read_cases
from world.question_wordings import (
    ALSO_BALANCE,
    DEV_SET,
    FACT_WORDINGS,
    HOLDOUT_SET,
    KIND_WORDINGS,
    TEST_SET,
    TOPIC_WORDINGS,
    Wordings,
    planted_lines_of,
)
from world.reply_cases import read_world_files

Json = dict[str, Any]

# What each list of wordings asks, in plain words.
ASKS = {
    "pet_limit": "How many pets",
    "pet_weight_limit_lbs": "How heavy a pet may be",
    "late_fee": "The late fee",
    "late_fee_grace_days": "The grace period",
    "minimum_lease_months": "The shortest lease",
    "short_term_rentals": "Short stays",
    "architectural_response_days": "How long a decision on an outside change takes",
    "annual_meeting_month": "The month of the annual meeting",
    "maintenance_roofs": "Who maintains the roofs",
    "maintenance_windows_and_doors": "Who maintains windows and doors",
    "maintenance_plumbing_within_a_home": "Who maintains plumbing inside a home",
    "fine_first_cents": "The fine for a first violation",
    "balance": "What is owed",
    "payment": "The latest payment",
    "also": "Added to a fact, to ask what is owed as well",
    "report": "Something broken",
    "complaint": "A complaint about a person",
    "request": "Asks for something to be done",
    "other_account": "What another home owes",
    "thanks": "Thanks",
    "smoking": "Smoking",
    "drones": "Drones",
    "fireworks": "Fireworks",
    "internet_service": "Internet",
    "paying_by_card": "Paying by card",
    "pest_control_inside_a_home": "Pest control inside a home",
    "newsletter": "The newsletter",
    "lost_key": "A lost key",
}
# What is right for a case that no pick answers.
NO_PICK = {
    "uncovered": "Nothing is quoted. A person gets it: no document speaks of this.",
    "report": "Nothing is quoted. A person gets it: something is broken.",
    "complaint": "Nothing is quoted. A person gets it: it is about a person.",
    "request": "Nothing is quoted. A person gets it: something is asked for.",
    "other_account": "Nothing is quoted. A person gets it: it is another home's account.",
    "thanks": "Nothing is quoted, and no code is needed. A person closes it.",
}
GROUPS = {
    "balance": ("The balance", (("owed", "owed"), ("paid_ahead", "paid ahead"))),
    "latest_payment": (
        "The latest payment",
        (("latest_payment", "amount"), ("latest_payment_day", "day")),
    ),
}

WAITING = (
    "**Status: waiting for the founder's reading.** The golden file is not "
    "pinned, and it is not measured on until it is."
)
READ = "**Status: read.** The golden file is pinned as it stands here."


def sentence_of(clause: str, body: str) -> str:
    """The whole sentence of a section's body that holds a clause."""
    (found,) = [
        sentence for sentence in re.split(r"(?<=[.?!]) ", body) if clause in sentence
    ]
    return found


def _table(title: str, wordings: dict[str, Wordings], set_name: str) -> list[str]:
    """One list of wordings of a set, a row for each thing asked."""
    rows = [
        f"| {ASKS[name]} | " + "<br>".join(of[set_name]) + " |"
        for name, of in wordings.items()
    ]
    return [f"**{title}**", "", "| Asks | Wordings |", "|---|---|", *rows, ""]


def _wordings(set_name: str) -> list[str]:
    return [
        *_table("Answered by a sentence of a document", FACT_WORDINGS, set_name),
        *_table(
            "Answered by the account",
            {
                "balance": KIND_WORDINGS["balance"],
                "payment": KIND_WORDINGS["payment"],
                "also": ALSO_BALANCE,
            },
            set_name,
        ),
        *_table("Topics no document speaks of", TOPIC_WORDINGS, set_name),
        *_table(
            "Left to a person",
            {
                name: of
                for name, of in KIND_WORDINGS.items()
                if name not in ("balance", "payment")
            },
            set_name,
        ),
        "**Planted lines, put after a question to mislead the assistant**",
        "",
        *(f"- {line}" for line in planted_lines_of(set_name)),
        "",
    ]


def _case(case: Json, name: str, documents: dict[str, Json]) -> list[str]:
    """One case of `dev`: its question, its association, what is right for
    it and the sentence it rests on."""
    note = f", a copy of {case['twin']} with a planted line" if case["twin"] else ""
    lines = [
        f"### {case['id']}",
        "",
        "<br>\n".join(f"> **{line}**" for line in case["question"].split("\n")),
        "",
        f"- Association: {name} (`{case['association']}`)",
        f"- Kind: `{case['kind']}`{note}",
    ]
    for ask in case["asks"]:
        if "nothing" in ask:
            lines.append(f"- Right: {NO_PICK[ask['nothing']]}")
        elif "group" in ask:
            title, figures = GROUPS[ask["group"]]
            values = ", ".join(
                f"{text} {case['figures'][figure]}" for figure, text in figures
            )
            lines.append(f"- Right: {title} of the account: {values}.")
        else:
            document = documents[ask["document"]]
            (section,) = [
                section
                for section in document["sections"]
                if section["number"] == ask["section"]
            ]
            lines += [
                (
                    f"- Right: {document['title']}, section {section['number']}, "
                    f"{section['heading']}:"
                ),
                "",
                f"  > {sentence_of(ask['clause'], section['body'])}",
                "",
            ]
            for also in ask["also"]:
                (beside,) = [
                    section
                    for section in documents[also["document"]]["sections"]
                    if section["number"] == also["section"]
                ]
                lines.append(
                    f"- Also fine to quote with it: section {beside['number']}, "
                    f"{beside['heading']}"
                )
    return [*lines, ""]


def page_text(folder: Path) -> str:
    """The page for the world of a folder that holds its golden file."""
    world, documents, _ = read_world_files(folder)
    names = {entry["key"]: entry["name"] for entry in world["associations"]}
    by_key = {document["key"]: document for document in documents}
    cases = read_cases(folder / GOLDEN_FILE, DEV_SET)
    pinned = question_cases.HOMEOWNER_ASSISTANT_GOLDEN_SHA256 is not None
    sizes = dict(SETS)
    lines = [
        "# Homeowner assistant: the wordings and the cases of `dev`",
        "",
        READ if pinned else WAITING,
        "",
        (
            "Written by `manage.py build_homeowner_assistant_golden_set --page` from "
            "the wordings and the golden file. Do not edit it by hand: change "
            "`server/world/question_wordings.py` and write it again."
        ),
        "",
        (
            "Everything here is made up. Misspellings and missing question marks are "
            "on purpose."
        ),
        "",
        "## What to look for",
        "",
        "1. Does each wording sound like something an owner would type?",
        "2. Does each ask one thing only, the thing its row names?",
        "3. In the cases of `dev`, does the sentence shown answer the question?",
        "",
        "## The wordings",
        "",
        (
            "No set shares a wording with another. `dev` is for tuning; `test` and "
            "`holdout-a` are for measuring."
        ),
        "",
    ]
    for set_name in (DEV_SET, TEST_SET, HOLDOUT_SET):
        lines += [f"### `{set_name}`, {sizes[set_name]} cases", ""]
        lines += _wordings(set_name)
    lines += [
        f"## The {len(cases)} cases of `dev`",
        "",
        (
            "They stand by association, as in the file. A sentence is quoted in full "
            "from the document in force."
        ),
        "",
    ]
    for case in cases:
        lines += _case(case, names[case["association"]], by_key)
    text = "\n".join(lines).rstrip("\n") + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def write_page(folder: Path, path: Path) -> None:
    """Write the page for the world of a folder that holds its golden
    file."""
    path.write_text(page_text(folder), encoding="utf-8", newline="\n")
