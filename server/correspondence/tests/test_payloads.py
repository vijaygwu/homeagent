"""The payload classes of a reply's sources (docs/specs/m4-2-1-owner-emails.md,
"Commands"): `ReplySectionSourcePayload` and `ReplyFigureSourcePayload`
have the fields and the limits of `SectionSourcePayload` and
`FigureSourcePayload` of `finalize_lender_questionnaire`, and a payload
class's name is one of the whole project's. No test here reaches the
database.
"""

import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

import homeagent.api
from actions.registry import registered_commands
from agents.commands.finalize_lender_questionnaire import (
    FigureSourcePayload,
    SectionSourcePayload,
)
from correspondence.commands.finalize_owner_reply import (
    ReplyFigureSourcePayload,
    ReplySectionSourcePayload,
)

SERVER = Path(__file__).resolve().parents[2]
A_DOCUMENT = "01960000-0000-7000-8000-00000000d0c1"

# The reply's class, and the lender's it is held to.
SECTION = (ReplySectionSourcePayload, SectionSourcePayload)
FIGURE = (ReplyFigureSourcePayload, FigureSourcePayload)


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    """A class's JSON schema without its own name and its own words."""
    schema = model.model_json_schema()
    del schema["title"]
    schema.pop("description", None)
    return schema


def _errors(model: type[BaseModel], payload: dict[str, Any]) -> list[str]:
    """`field: type` for each error the payload raises; [] if it is
    valid."""
    try:
        model.model_validate(payload)
    except ValidationError as exc:
        return [
            f"{'.'.join(str(part) for part in error['loc'])}: {error['type']}"
            for error in exc.errors()
        ]
    return []


def test_the_two_pairs_of_source_classes_have_one_schema() -> None:
    """protects="Commands": a reply's two source classes have the fields
    and the limits of the lender's two, so that a source reads the same
    in both commands;
    fails_when=the JSON schema of `ReplySectionSourcePayload`, without
    its name and its words, is not that of `SectionSourcePayload`, or
    that of `ReplyFigureSourcePayload` not that of `FigureSourcePayload`:
    another field, another type, another length, another kind, or a field
    more that one of the two allows; or the schema is not the one written
    out here, as when both classes were changed together;
    no_claim=the schema pydantic gives; what a class does with a text at
    its edges is the next test's.
    """
    assert _schema(SECTION[0]) == _schema(SECTION[1])
    assert _schema(FIGURE[0]) == _schema(FIGURE[1])
    assert _schema(ReplySectionSourcePayload) == {
        "additionalProperties": False,
        "properties": {
            "kind": {"const": "section", "title": "Kind", "type": "string"},
            "document_id": {"format": "uuid", "title": "Document Id", "type": "string"},
            "section": {
                "maxLength": 20,
                "minLength": 1,
                "title": "Section",
                "type": "string",
            },
        },
        "required": ["kind", "document_id", "section"],
        "type": "object",
    }
    assert _schema(ReplyFigureSourcePayload) == {
        "additionalProperties": False,
        "properties": {
            "kind": {"const": "figure", "title": "Kind", "type": "string"},
            "figure": {
                "maxLength": 100,
                "minLength": 1,
                "title": "Figure",
                "type": "string",
            },
            "value": {
                "maxLength": 200,
                "minLength": 1,
                "title": "Value",
                "type": "string",
            },
        },
        "required": ["kind", "figure", "value"],
        "type": "object",
    }


def _section(**fields: Any) -> dict[str, Any]:
    return {"kind": "section", "document_id": A_DOCUMENT, "section": "4.2", **fields}


def _figure(**fields: Any) -> dict[str, Any]:
    return {"kind": "figure", "figure": "owed", "value": "$0.00", **fields}


EDGES: list[
    tuple[str, tuple[type[BaseModel], type[BaseModel]], dict[str, Any], list[str]]
] = [
    ("a section as it is cited", SECTION, _section(), []),
    ("a number of one character", SECTION, _section(section="7"), []),
    ("a number of 20 characters", SECTION, _section(section="1" * 20), []),
    (
        "a number of 21 characters",
        SECTION,
        _section(section="1" * 21),
        ["section: string_too_long"],
    ),
    (
        "a number of no character",
        SECTION,
        _section(section=""),
        ["section: string_too_short"],
    ),
    (
        "a number of white space alone",
        SECTION,
        _section(section="  \t"),
        ["section: string_too_short"],
    ),
    (
        "a number of 20 characters between white space",
        SECTION,
        _section(section=f" {'1' * 20}\n"),
        [],
    ),
    (
        "a document that is no id",
        SECTION,
        _section(document_id="the declaration"),
        ["document_id: uuid_parsing"],
    ),
    (
        "a section of the other kind",
        SECTION,
        _section(kind="figure"),
        ["kind: literal_error"],
    ),
    (
        "a section with a field more",
        SECTION,
        _section(heading="Pets"),
        ["heading: extra_forbidden"],
    ),
    (
        "a section with no number",
        SECTION,
        {"kind": "section", "document_id": A_DOCUMENT},
        ["section: missing"],
    ),
    ("a figure as it is cited", FIGURE, _figure(), []),
    ("a name of one character", FIGURE, _figure(figure="f"), []),
    ("a name of 100 characters", FIGURE, _figure(figure="f" * 100), []),
    (
        "a name of 101 characters",
        FIGURE,
        _figure(figure="f" * 101),
        ["figure: string_too_long"],
    ),
    (
        "a name of no character",
        FIGURE,
        _figure(figure=""),
        ["figure: string_too_short"],
    ),
    ("a value of one character", FIGURE, _figure(value="0"), []),
    ("a value of 200 characters", FIGURE, _figure(value="v" * 200), []),
    (
        "a value of 201 characters",
        FIGURE,
        _figure(value="v" * 201),
        ["value: string_too_long"],
    ),
    (
        "a value of white space alone",
        FIGURE,
        _figure(value=" \n "),
        ["value: string_too_short"],
    ),
    (
        "a value that is a number",
        FIGURE,
        _figure(value=150),
        ["value: string_type"],
    ),
    (
        "a figure of the other kind",
        FIGURE,
        _figure(kind="section"),
        ["kind: literal_error"],
    ),
    (
        "a figure with its text",
        FIGURE,
        _figure(text="Amount owed"),
        ["text: extra_forbidden"],
    ),
    (
        "a figure with no value",
        FIGURE,
        {"kind": "figure", "figure": "owed"},
        ["value: missing"],
    ),
]


@pytest.mark.parametrize(
    ("pair", "payload", "expected"),
    [case[1:] for case in EDGES],
    ids=[case[0] for case in EDGES],
)
def test_the_two_pairs_do_the_same_at_their_edges(
    pair: tuple[type[BaseModel], type[BaseModel]],
    payload: dict[str, Any],
    expected: list[str],
) -> None:
    """protects="Commands": the limits of a reply's source are the
    lender's, at their edges: a section's number of 1 to 20 characters, a
    figure's name of 1 to 100 and its value of 1 to 200, each measured
    after the white space at its two ends is removed, and no field more;
    fails_when=the reply's class and the lender's give different errors
    for one payload, or either gives another than the one written out
    here; or a text one of them takes is not trimmed alike by both;
    no_claim=the cases written out above, each sent to both classes.
    """
    ours, theirs = pair
    assert _errors(ours, payload) == expected
    assert _errors(theirs, payload) == expected
    if not expected:
        assert ours.model_validate(payload).model_dump(
            mode="json"
        ) == theirs.model_validate(payload).model_dump(mode="json")


def _models_of(module_name: str) -> list[type[BaseModel]]:
    """The pydantic classes a module defines itself, at its top."""
    module = sys.modules[module_name]
    return [
        value
        for value in vars(module).values()
        if isinstance(value, type)
        and issubclass(value, BaseModel)
        and value.__module__ == module_name
    ]


def _project_modules() -> list[str]:
    """Every module of the server that is loaded, tests apart."""
    return sorted(
        name
        for name, module in list(sys.modules.items())
        if ".tests" not in name
        and getattr(module, "__file__", None)
        and Path(module.__file__ or "").resolve().is_relative_to(SERVER)
    )


COMMAND_MODULES = (
    "correspondence.commands.finalize_owner_reply",
    "correspondence.commands.receive_owner_email",
    "correspondence.commands.set_owner_email_aside",
)


def test_a_payload_classs_name_is_one_of_the_whole_projects() -> None:
    """protects="Commands", "a payload class's name is one of the whole
    project's": each command's payload and result, and a reply's part and
    source classes, get a typed body of their own in the exported schema;
    fails_when=two registered commands' payload or result classes share
    a name; a pydantic class of the three command modules of owners'
    emails, or of their readings, has the name of another pydantic class
    of the server, as when a reply's source class is named as the
    lender's is; or the three command modules define another set of
    classes than the nine written out here;
    no_claim=the modules of the server that are loaded once the API is,
    which this test imports, tests apart; a class made inside a function
    is not seen.
    """
    assert homeagent.api.api is not None
    commands = registered_commands().values()
    registered = [command.Payload for command in commands] + [
        command.Result for command in commands
    ]
    names = [model.__name__ for model in registered]
    assert sorted(name for name in set(names) if names.count(name) > 1) == []

    ours = [model for name in COMMAND_MODULES for model in _models_of(name)]
    readings = _models_of("correspondence.api")
    assert ours and readings

    # Every pydantic class of the server, by its name.
    named: defaultdict[str, set[type[BaseModel]]] = defaultdict(set)
    modules = _project_modules()
    assert "agents.commands.finalize_lender_questionnaire" in modules
    for module_name in modules:
        for model in _models_of(module_name):
            named[model.__name__].add(model)
    assert len(named) > 300
    for model in (*registered, *ours, *readings):
        assert named[model.__name__] == {model}, model.__name__

    assert sorted(model.__name__ for model in ours) == [
        "FinalizeOwnerReplyPayload",
        "FinalizeOwnerReplyResult",
        "ReceiveOwnerEmailPayload",
        "ReceiveOwnerEmailResult",
        "ReplyFigureSourcePayload",
        "ReplyPartPayload",
        "ReplySectionSourcePayload",
        "SetOwnerEmailAsidePayload",
        "SetOwnerEmailAsideResult",
    ]
