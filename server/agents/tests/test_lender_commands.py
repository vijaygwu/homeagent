"""The three commands of the lender questionnaire agent (A6-1, A6-9,
A6-10): taking a questionnaire in, logging what the agent made of it, and
finalizing the answers a lender is told."""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.models import AutonomySetting, Proposal
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
    table_rows,
)
from agents.datasheet import data_sheet, sheet_values
from agents.models import (
    PLACEHOLDER_ANSWER,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.tests.lender_support import (
    FINALIZE,
    LENDER,
    Desk,
    build_desk,
    figure_of,
    found,
    not_found,
    section_of,
)
from conftest import executed, run_command
from documents.tests.support import record, section
from ledger.tests.actors import system_actor
from ledger.tests.books import new_books, run_sql

Json = dict[str, Any]


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


def refused(outcome: Any) -> tuple[str, str | None]:
    return (outcome.outcome, outcome.error_code)


# --- A6-1: receive_lender_questionnaire ----------------------------------------------


@pytest.mark.django_db
def test_receive_questionnaire(desk: Desk) -> None:
    """protects=a lender's questions are stored as they came, for one home;
    fails_when=a question is changed, reordered or lost, or a home of
    another association is taken;
    no_claim=one association.
    """
    questions = [
        "  How many units are in the project? ",
        "\tIs the project\n in a   flood zone?\n",
        "What is the balance of the reserve account, in dollars?",
    ]
    before = table_counts()
    outcome = run_command(
        "receive_lender_questionnaire",
        desk.payload(questions, lender_name="  Tessway Mortgage \n"),
        desk.admin,
    )
    assert outcome.outcome == "executed" and outcome.result is not None
    stored = LenderQuestionnaire.objects.get(pk=outcome.result["questionnaire_id"])
    # Each text with the white space at its two ends removed, and nothing
    # inside it changed; the questions in the lender's order.
    assert stored.questions == [
        "How many units are in the project?",
        "Is the project\n in a   flood zone?",
        "What is the balance of the reserve account, in dollars?",
    ]
    assert (
        stored.lender_name,
        stored.received_date.isoformat(),
        stored.association_id,
        stored.unit_id,
        stored.company_id,
    ) == (
        "Tessway Mortgage",
        "2025-02-10",
        desk.association_id,
        desk.unit_ids[0],
        desk.company_id,
    )
    assert (stored.received_by_type, stored.received_by_id) == (
        "staff",
        desk.admin.id,
    )
    assert audit_entry_of(outcome).association_id == desk.association_id
    assert table_counts() == {
        **before,
        "lender_questionnaire": before["lender_questionnaire"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }

    # A home of another association of the company.
    rows = table_rows()
    other = run_command(
        "receive_lender_questionnaire",
        desk.payload(unit_id=str(desk.world.company.unit_ids[0])),
        desk.admin,
    )
    assert refused(other) == ("rejected_invalid", "wrong_association")
    # An unknown home and an unknown association.
    nowhere: list[Json] = [{"unit_id": str(uuid4())}, {"association_id": str(uuid4())}]
    for parts in nowhere:
        unknown = run_command(
            "receive_lender_questionnaire", desk.payload(**parts), desk.admin
        )
        assert refused(unknown) == ("rejected_invalid", "not_found")
    after = table_rows()
    assert after["lender_questionnaire"] == rows["lender_questionnaire"]
    assert len(after["audit_entry"]) == len(rows["audit_entry"]) + 3


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("label", "parts", "error"),
    [
        ("no question", {"questions": []}, "questions: too_short"),
        (
            "21 questions",
            {"questions": [f"Question {n}?" for n in range(21)]},
            "questions: too_long",
        ),
        (
            "a question of no character",
            {"questions": ["A question?", "   "]},
            "questions.1: string_too_short",
        ),
        (
            "a question of 1,001",
            {"questions": ["x" * 1001]},
            "questions.0: string_too_long",
        ),
        (
            "a lender's name of 201",
            {"lender_name": "L" * 201},
            "lender_name: string_too_long",
        ),
        ("no lender", {"lender_name": " "}, "lender_name: string_too_short"),
        ("a date that is none", {"received_date": "2025-02-30"}, "received_date"),
    ],
)
def test_receive_questionnaire_payload_rules(
    desk: Desk, label: str, parts: Json, error: str
) -> None:
    """No question, 21 questions, a question of no character or of 1,001
    and a lender's name of 201 each end `validation_error` and store
    nothing."""
    before = table_counts()["lender_questionnaire"]
    outcome = run_command(
        "receive_lender_questionnaire", desk.payload(**parts), desk.admin
    )
    assert refused(outcome) == ("rejected_invalid", "validation_error"), label
    assert f"payload.{error}" in (outcome.detail or ""), outcome.detail
    assert table_counts()["lender_questionnaire"] == before


@pytest.mark.django_db
def test_receive_questionnaire_takes_the_most_it_allows(desk: Desk) -> None:
    """Twenty questions of 1,000 characters and a lender's name of 200 are
    taken, in process and over HTTP."""
    payload = desk.payload(["q" * 1000] * 20, lender_name="L" * 200)
    result = executed("receive_lender_questionnaire", payload, desk.admin)
    stored = LenderQuestionnaire.objects.get(pk=result["questionnaire_id"])
    assert len(stored.questions) == 20 and len(stored.lender_name) == 200
    response = post_command(
        desk.world.client(), "receive_lender_questionnaire", payload
    )
    assert response.status_code == 200, response.content
    assert response.json()["outcome"] == "executed"
    # Over HTTP a refusal has its status: 409 for a home of another
    # association, 422 for a payload outside the rules, 404 for a home that
    # is none.
    client = desk.world.client("manager")
    wrong = post_command(
        client,
        "receive_lender_questionnaire",
        desk.payload(unit_id=str(desk.world.company.unit_ids[0])),
    )
    assert (wrong.status_code, wrong.json()["error_code"]) == (409, "wrong_association")
    invalid = post_command(
        client, "receive_lender_questionnaire", desk.payload(questions=[])
    )
    assert (invalid.status_code, invalid.json()["error_code"]) == (
        422,
        "validation_error",
    )
    missing = post_command(
        client, "receive_lender_questionnaire", desk.payload(unit_id=str(uuid4()))
    )
    assert (missing.status_code, missing.json()["error_code"]) == (404, "not_found")


@pytest.mark.django_db
def test_receive_questionnaire_roles(desk: Desk) -> None:
    """`admin`, `manager` and `accountant` get `executed`; `read_only` gets
    `denied_permission`."""
    for role in ROLES:
        outcome = run_command(
            "receive_lender_questionnaire", desk.payload(), desk.world.actors[role]
        )
        expected = (
            ("denied_permission", "forbidden")
            if role == "read_only"
            else ("executed", None)
        )
        assert refused(outcome) == expected, role
    response = post_command(
        desk.world.client("read_only"), "receive_lender_questionnaire", desk.payload()
    )
    assert response.status_code == 403


# --- A6-9: log_questionnaire_draft ---------------------------------------------------


def log_payload(desk: Desk, questionnaire_id: UUID, /, **parts: Any) -> Json:
    """A draft of a questionnaire that needs a person, as of the desk's
    closed January."""
    return {
        "questionnaire_id": str(questionnaire_id),
        "agent_id": str(desk.agent.id),
        "as_of_period_id": str(desk.period().id),
        "outcome": "needs_person",
        "disposition": "refused",
        "reason": "the model declined to answer",
        "unusable": [],
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **parts,
    }


@pytest.mark.django_db
def test_only_the_system_logs_a_draft(desk: Desk) -> None:
    """`log_questionnaire_draft` ends `denied_permission` for every staff
    role and for an agent at every level, with no proposal created, and
    `executed` for the system actor."""
    questionnaire_id = desk.take_in()
    payload = log_payload(desk, questionnaire_id)
    for role in ROLES:
        outcome = run_command(
            "log_questionnaire_draft", payload, desk.world.actors[role]
        )
        assert refused(outcome) == ("denied_permission", "forbidden"), role
    # The payload validator refuses an autonomy row for a control command,
    # so the row that tries to open the door is inserted through the ORM.
    setting = AutonomySetting.objects.create(
        company_id=desk.company_id,
        command_name="log_questionnaire_draft",
        level="suggest",
    )
    proposals = Proposal.objects.count()
    for level in ("off", "suggest", "auto"):
        setting.level = level
        setting.save(update_fields=["level"])
        outcome = run_command("log_questionnaire_draft", payload, desk.agent)
        assert refused(outcome) == ("denied_permission", "forbidden"), level
    assert Proposal.objects.count() == proposals
    assert not QuestionnaireDraft.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()

    before = table_counts()
    logged = run_command(
        "log_questionnaire_draft", payload, system_actor(desk.company_id)
    )
    assert logged.outcome == "executed" and logged.result is not None
    draft = QuestionnaireDraft.objects.get(pk=logged.result["draft_id"])
    assert (
        draft.questionnaire_id,
        draft.agent_id,
        draft.as_of_period_id,
        draft.outcome,
        draft.disposition,
        draft.proposal_id,
        draft.reason,
        draft.unusable,
        draft.model,
        draft.prompt_version,
    ) == (
        questionnaire_id,
        desk.agent.id,
        desk.period().id,
        "needs_person",
        "refused",
        None,
        "the model declined to answer",
        [],
        "stand-in",
        "stand-in",
    )
    assert audit_entry_of(logged).association_id == desk.association_id
    assert table_counts() == {
        **before,
        "questionnaire_draft": before["questionnaire_draft"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }


@pytest.mark.django_db
def test_a_draft_is_logged_once_for_a_closed_month_of_its_association(
    desk: Desk,
) -> None:
    """A month of another association ends `wrong_association`, an open
    month `period_open`, and a second draft of one questionnaire
    `already_drafted`; a payload whose fields do not go together ends
    `validation_error`; and an unknown questionnaire, agent or month ends
    `not_found`. None of them stores a draft."""
    system = system_actor(desk.company_id)
    questionnaire_id = desk.take_in()
    # The closed January of the fixture's second association.
    ((other_period,),) = run_sql(
        "SELECT id FROM ledger_period WHERE association_id = %s AND first_day = "
        "DATE '2025-01-01'",
        [desk.world.company.association_ids[1]],
    )
    cases: list[tuple[Json, str]] = [
        ({"as_of_period_id": str(other_period)}, "wrong_association"),
        ({"as_of_period_id": str(desk.period("2025-02").id)}, "period_open"),
        ({"questionnaire_id": str(uuid4())}, "not_found"),
        ({"agent_id": str(uuid4())}, "not_found"),
        ({"as_of_period_id": str(uuid4())}, "not_found"),
        ({"outcome": "proposed"}, "validation_error"),
        ({"disposition": "drafted"}, "validation_error"),
        ({"reason": None}, "validation_error"),
        ({"proposal_id": str(desk.world.company.proposal_id)}, "validation_error"),
        (
            {"unusable": [{"question": 1, "rule": "uncited_value"}]},
            "validation_error",
        ),
        ({"disposition": "declined"}, "validation_error"),
        ({"reason": "r" * 501}, "validation_error"),
        ({"input_tokens": -1}, "validation_error"),
    ]
    for parts, code in cases:
        outcome = run_command(
            "log_questionnaire_draft",
            log_payload(desk, questionnaire_id, **parts),
            system,
        )
        assert refused(outcome) == ("rejected_invalid", code), parts
    assert not QuestionnaireDraft.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()

    executed("log_questionnaire_draft", log_payload(desk, questionnaire_id), system)
    again = run_command(
        "log_questionnaire_draft",
        log_payload(desk, questionnaire_id, reason="another reason"),
        system,
    )
    assert refused(again) == ("rejected_invalid", "already_drafted")
    assert (
        QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire_id).count()
        == 1
    )

    # A draft that is proposed names its proposal, and lists the answers
    # that were set aside, each once and in order.
    second = desk.take_in()
    proposal_id = desk.world.propose(
        FINALIZE, desk.finalize_payload(second, [not_found(1)])
    )
    proposed = {
        "outcome": "proposed",
        "disposition": "drafted",
        "reason": None,
        "proposal_id": str(proposal_id),
    }
    for unusable in (
        [{"question": 2, "rule": "uncited_value"}, {"question": 1, "rule": "x"}],
        [
            {"question": 2, "rule": "uncited_value"},
            {"question": 1, "rule": "text_length"},
        ],
        [
            {"question": 1, "rule": "uncited_value"},
            {"question": 1, "rule": "text_length"},
        ],
        [{"question": 0, "rule": "uncited_value"}],
    ):
        outcome = run_command(
            "log_questionnaire_draft",
            log_payload(desk, second, **proposed, unusable=unusable),
            system,
        )
        assert refused(outcome) == ("rejected_invalid", "validation_error"), unusable
    logged = executed(
        "log_questionnaire_draft",
        log_payload(
            desk,
            second,
            **proposed,
            unusable=[{"question": 1, "rule": "missing_answer"}],
        ),
        system,
    )
    draft = QuestionnaireDraft.objects.get(pk=logged["draft_id"])
    assert (draft.proposal_id, draft.reason) == (proposal_id, None)
    assert draft.unusable == [{"question": 1, "rule": "missing_answer"}]


@pytest.mark.django_db
def test_a_draft_is_logged_with_how_often_its_reply_was_asked_for(desk: Desk) -> None:
    """protects=a draft's row says how many replies were asked for it, from
    1 to 3, and a caller that names no number still fits and stores 1;
    fails_when=0, 4 or a text is taken, a number from 1 to 3 is refused or
    stored as another, or a payload without `calls` is refused;
    no_claim=the payload is the test's own; that the runner hands in the
    number of its calls is held in `test_lender_runner.py`. (S2-11)
    """
    system = system_actor(desk.company_id)
    for calls in (1, 2, 3):
        logged = executed(
            "log_questionnaire_draft",
            log_payload(desk, desk.take_in(), calls=calls),
            system,
        )
        assert QuestionnaireDraft.objects.get(pk=logged["draft_id"]).calls == calls
    # A payload that names none, as a caller written before the runner
    # asked again sends it: 1.
    unnamed = log_payload(desk, desk.take_in())
    assert "calls" not in unnamed
    logged = executed("log_questionnaire_draft", unnamed, system)
    assert QuestionnaireDraft.objects.get(pk=logged["draft_id"]).calls == 1

    # Any other value is refused as any payload that does not fit is, and
    # stores nothing.
    questionnaire_id = desk.take_in()
    before = table_counts()["questionnaire_draft"]
    outside: list[Any] = [0, 4, "two", "2", -1, 2.0, True, None]
    for given in outside:
        outcome = run_command(
            "log_questionnaire_draft",
            log_payload(desk, questionnaire_id, calls=given),
            system,
        )
        assert refused(outcome) == ("rejected_invalid", "validation_error"), given
        assert "payload.calls" in (outcome.detail or ""), outcome.detail
    assert table_counts()["questionnaire_draft"] == before
    assert not QuestionnaireDraft.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()


# --- A6-9, A6-10: finalize_lender_questionnaire --------------------------------------


@pytest.mark.django_db
def test_agent_cannot_finalize(desk: Desk) -> None:
    """protects=an agent proposes answers and a person finalizes;
    fails_when=the agent's call is carried out at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    questionnaire_id = desk.take_in(["One?", "Two?"])
    payload = desk.finalize_payload(questionnaire_id, [not_found(1), not_found(2)])

    # At the default level the agent's call ends `proposed`.
    proposed = run_command(FINALIZE, payload, desk.agent)
    assert proposed.outcome == "proposed" and proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.association_id, proposal.status) == (
        FINALIZE,
        desk.association_id,
        "pending",
    )
    assert desk.sheet_of(questionnaire_id) is None

    # `auto` cannot be set for it, for the association or for the company.
    for scope in ({"association_id": str(desk.association_id)}, {}):
        refusal = run_command(
            "set_autonomy_level",
            {**scope, "command_name": FINALIZE, "level": "auto"},
            desk.admin,
        )
        assert refused(refusal) == ("rejected_invalid", "validation_error")
    # `suggest` and `off` can.
    executed(
        "set_autonomy_level",
        {"command_name": FINALIZE, "level": "suggest"},
        desk.admin,
    )

    # With a stored row of `auto`, written around the command, the agent's
    # call still ends `proposed`.
    run_sql(
        "INSERT INTO autonomy_setting (company_id, association_id, command_name, "
        "level) VALUES (%s, %s, %s, 'auto')",
        [desk.company_id, desk.association_id, FINALIZE],
    )
    again = run_command(FINALIZE, payload, desk.agent)
    assert again.outcome == "proposed"
    assert desk.sheet_of(questionnaire_id) is None
    assert (
        QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire_id
        ).count()
        == 0
    )

    # With the level `off` the agent's call is blocked.
    run_sql(
        "UPDATE autonomy_setting SET level = 'off' WHERE association_id = %s AND "
        "command_name = %s",
        [desk.association_id, FINALIZE],
    )
    blocked = run_command(FINALIZE, payload, desk.agent)
    assert refused(blocked) == ("blocked_off", "blocked_off")

    # A staff member who approves the first proposal gets the sheet stored
    # with that staff member as the one who finalized it.
    manager = desk.world.actors["manager"]
    executed("approve_proposal", {"proposal_id": str(proposal.id)}, manager)
    sheet = desk.sheet_of(questionnaire_id)
    assert sheet is not None
    assert (sheet.finalized_by_type, sheet.finalized_by_id) == ("staff", manager.id)


def sheet_now(desk: Desk) -> dict[str, str]:
    """The data sheet's values for the desk's first home and January."""
    figures = data_sheet(desk.association_id, desk.unit_ids[0], desk.period())
    return {name: figure.value for name, figure in sheet_values(figures).items()}


@pytest.mark.django_db
def test_a_person_finalizes_answers(desk: Desk) -> None:
    """`finalize_lender_questionnaire` called by an admin and by a manager,
    with an answer that has no source under each of the three labels, with
    sources of both kinds, and for a questionnaire with no draft, ends
    `executed` and stores the sheet as given; by an accountant and a
    read-only user it ends `denied_permission`."""
    values = sheet_now(desk)
    questionnaire_id = desk.take_in(["One?", "Two?", "Three?", "Four?", "Five?"])
    answers = [
        # A person's word is the source: no source under each label.
        found(1, "yes", sentence="  Yes, by the board's own minutes. "),
        found(2, "12", label="needs_confirmation"),
        not_found(3),
        found(4, "3", section_of(desk.declaration_id, "2.2")),
        found(
            5,
            values["units_rented"],
            figure_of("units_rented", values["units_rented"]),
            figure_of("as_of_date", values["as_of_date"]),
            label="needs_confirmation",
        ),
    ]
    for role in ("accountant", "read_only"):
        denied = desk.finalize(questionnaire_id, answers, desk.world.actors[role])
        assert refused(denied) == ("denied_permission", "forbidden"), role
    assert desk.sheet_of(questionnaire_id) is None

    before = table_counts()
    outcome = desk.finalize(questionnaire_id, answers, desk.world.actors["manager"])
    assert outcome.outcome == "executed" and outcome.result is not None
    sheet = QuestionnaireAnswerSheet.objects.get(pk=outcome.result["answer_sheet_id"])
    assert (
        sheet.questionnaire_id,
        sheet.as_of_period_id,
        sheet.finalized_by_type,
        sheet.finalized_by_id,
    ) == (
        questionnaire_id,
        desk.period().id,
        "staff",
        desk.world.actors["manager"].id,
    )
    # As given, each text stripped, and each figure with the text and the
    # value the data sheet gives for that month.
    assert sheet.answers == [
        {
            "question": 1,
            "label": "supported",
            "answer": "Yes, by the board's own minutes.",
            "value": "yes",
            "sources": [],
        },
        {
            "question": 2,
            "label": "needs_confirmation",
            "answer": "An answer.",
            "value": "12",
            "sources": [],
        },
        {
            "question": 3,
            "label": "not_found",
            "answer": "Nothing on file answers this.",
            "value": None,
            "sources": [],
        },
        {
            "question": 4,
            "label": "supported",
            "answer": "An answer.",
            "value": "3",
            "sources": [
                {
                    "kind": "section",
                    "document_id": str(desk.declaration_id),
                    "section": "2.2",
                }
            ],
        },
        {
            "question": 5,
            "label": "needs_confirmation",
            "answer": "An answer.",
            "value": "1",
            "sources": [
                {
                    "kind": "figure",
                    "figure": "units_rented",
                    "text": "Homes lived in by someone who is not an owner",
                    "value": "1",
                },
                {
                    "kind": "figure",
                    "figure": "as_of_date",
                    "text": "Figures as of",
                    "value": "2025-01-31",
                },
            ],
        },
    ]
    assert audit_entry_of(outcome).association_id == desk.association_id
    assert table_counts() == {
        **before,
        "questionnaire_answer_sheet": before["questionnaire_answer_sheet"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }

    # By an admin, over HTTP, for another questionnaire.
    second = desk.take_in()
    response = post_command(
        desk.world.client(), FINALIZE, desk.finalize_payload(second, [not_found(1)])
    )
    assert response.status_code == 200, response.content
    stored = desk.sheet_of(second)
    assert stored is not None
    assert str(stored.id) == response.json()["result"]["answer_sheet_id"]
    assert (stored.finalized_by_type, stored.finalized_by_id) == (
        "staff",
        desk.admin.id,
    )
    forbidden = post_command(
        desk.world.client("accountant"),
        FINALIZE,
        desk.finalize_payload(desk.take_in(), [not_found(1)]),
    )
    assert forbidden.status_code == 403


VALIDATION_CASES: list[tuple[str, Json]] = [
    (
        "a not_found answer with a value",
        {**not_found(1), "value": "no"},
    ),
    (
        "a not_found answer with a source",
        {**not_found(1), "sources": [figure_of("units_total", "3")]},
    ),
    ("another label with no value", {**found(1, "3"), "value": None}),
    (
        "a section source that lacks its section",
        found(1, "3", {"kind": "section", "document_id": str(uuid4())}),
    ),
    (
        "a section source that lacks its document",
        found(1, "3", {"kind": "section", "section": "2.2"}),
    ),
    (
        "a figure source that lacks its value",
        found(1, "3", {"kind": "figure", "figure": "units_total"}),
    ),
    (
        "a figure source that lacks its figure",
        found(1, "3", {"kind": "figure", "value": "3"}),
    ),
    ("a source of no kind", found(1, "3", {"figure": "units_total", "value": "3"})),
    ("a source of another kind", found(1, "3", {"kind": "title", "value": "3"})),
    ("a sentence of no character", found(1, "3", sentence="  ")),
    ("a sentence of 601", found(1, "3", sentence="s" * 601)),
    ("a value of no character", found(1, " ")),
    ("a value of 201", found(1, "v" * 201)),
    ("a label that is none", found(1, "3", label="confirmed")),
    ("a question number of zero", found(0, "3")),
    ("a field that is not one", {**found(1, "3"), "confidence": "high"}),
]


@pytest.mark.django_db
@pytest.mark.parametrize(("label", "given"), VALIDATION_CASES)
def test_finalize_payload_rules(desk: Desk, label: str, given: Json) -> None:
    """Each of the four cases the command names ends `validation_error` and
    stores nothing: a `not_found` answer with a value or a source, another
    label with no value, a source that lacks a field of its kind, and a
    text outside its length."""
    questionnaire_id = desk.take_in()
    outcome = desk.finalize(questionnaire_id, [given])
    assert refused(outcome) == ("rejected_invalid", "validation_error"), label
    assert desk.sheet_of(questionnaire_id) is None


@pytest.mark.django_db
def test_finalize_refusals(desk: Desk) -> None:
    """protects=a questionnaire is finalized once, for a closed month, with
    an answer to each question;
    fails_when=a refused call stores anything, or a second sheet is made;
    no_claim=one association per case.
    """
    values = sheet_now(desk)
    questionnaire_id = desk.take_in(["One?", "Two?"])
    both = [not_found(1), not_found(2)]
    sheets = QuestionnaireAnswerSheet.objects.count()

    def refuses(code: str, answers: list[Json], **options: Any) -> None:
        outcome = desk.finalize(questionnaire_id, answers, **options)
        assert refused(outcome) == ("rejected_invalid", code), (code, answers)
        assert QuestionnaireAnswerSheet.objects.count() == sheets

    # The month: one the ledger does not have, and one that is open.
    refuses("no_period", both, as_of="2024-12")
    refuses("period_open", both, as_of="2025-02")
    # Exactly one answer for each question, numbered from 1 in order.
    refuses("answers_do_not_fit", [not_found(1)])
    refuses("answers_do_not_fit", [*both, not_found(3)])
    refuses("answers_do_not_fit", [not_found(1), not_found(1)])
    refuses("answers_do_not_fit", [not_found(2), not_found(1)])
    # A source that is none: a section of another association's document,
    # a section number the document does not have, a figure name that does
    # not exist, and a document that is none.
    refuses(
        "unknown_source",
        [found(1, "x", section_of(desk.world.company.document_id, "1")), not_found(2)],
    )
    refuses(
        "unknown_source",
        [found(1, "x", section_of(desk.declaration_id, "9.9")), not_found(2)],
    )
    refuses(
        "unknown_source",
        [found(1, "x", figure_of("units_sold", "3")), not_found(2)],
    )
    refuses("unknown_source", [found(1, "x", section_of(uuid4(), "1.1")), not_found(2)])
    # A section an amendment has replaced.
    refuses(
        "replaced_source",
        [found(1, "20", section_of(desk.declaration_id, "6.2")), not_found(2)],
    )
    # A figure whose value is not, to the letter, the data sheet's.
    refuses(
        "figure_changed",
        [found(1, "4", figure_of("units_total", "4")), not_found(2)],
    )
    refuses(
        "figure_changed",
        [found(1, "3", figure_of("units_total", "3.0")), not_found(2)],
    )
    # The stand-in sentence of an answer that was set aside.
    refuses("placeholder_left", [not_found(1, PLACEHOLDER_ANSWER), not_found(2)])
    refuses(
        "placeholder_left", [not_found(1), found(2, "3", sentence=PLACEHOLDER_ANSWER)]
    )
    # They come in the order of the steps: an unknown source before a
    # replaced one, a replaced one before a changed figure, and that before
    # the stand-in sentence.
    replaced = found(1, "20", section_of(desk.declaration_id, "6.2"))
    changed = found(2, "4", figure_of("units_total", "4"))
    unknown = found(2, "4", figure_of("units_sold", "4"))
    refuses("unknown_source", [replaced, unknown])
    refuses("replaced_source", [replaced, changed])
    refuses(
        "figure_changed",
        [{**changed, "question": 1}, not_found(2, PLACEHOLDER_ANSWER)],
    )
    refuses("answers_do_not_fit", [replaced])
    refuses("period_open", [replaced], as_of="2025-02")

    # The amendment's own section and a figure as the sheet gives it are
    # taken, and then the questionnaire is finalized for good.
    good = [
        found(1, "10", section_of(desk.amendment_id, "6.2")),
        found(2, "3", figure_of("units_total", values["units_total"])),
    ]
    first = desk.finalize(questionnaire_id, good)
    assert first.outcome == "executed"
    sheets += 1
    refuses("already_finalized", good)
    refuses("already_finalized", both, as_of="2024-12")
    refuses("already_finalized", [not_found(1)])
    # Over HTTP each of the new codes answers 409.
    response = post_command(
        desk.world.client("manager"),
        FINALIZE,
        desk.finalize_payload(questionnaire_id, both),
    )
    assert (response.status_code, response.json()["error_code"]) == (
        409,
        "already_finalized",
    )


@pytest.mark.django_db
def test_a_budget_figure_of_a_month_with_no_budget_is_no_source(world: World) -> None:
    """A budget figure for a month with no budget ends `unknown_source`: a
    figure that is left out of the data sheet for that home and month is
    not a name on it."""
    desk = build_desk(world)
    # An association with books, a home and a closed month, and no budget.
    bare = new_books(desk.admin)
    unit_id = executed(
        "create_unit",
        {
            "association_id": str(bare.association_id),
            "label": "1",
            "street": "1 Bare Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        desk.admin,
    )["unit_id"]
    executed(
        "close_period",
        {"association_id": str(bare.association_id), "period": "2025-01"},
        desk.admin,
    )
    questionnaire_id = UUID(
        executed(
            "receive_lender_questionnaire",
            {
                "association_id": str(bare.association_id),
                "unit_id": unit_id,
                "lender_name": LENDER,
                "received_date": "2025-02-10",
                "questions": ["What is the total of assessments in the budget?"],
            },
            desk.admin,
        )["questionnaire_id"]
    )
    for figure, value in (
        ("budget_annual_assessments", "0.00"),
        ("budget_reserve_share_percent", "0.00"),
        ("unit_latest_charge", "0.00"),
    ):
        outcome = desk.finalize(
            questionnaire_id, [found(1, value, figure_of(figure, value))]
        )
        assert refused(outcome) == ("rejected_invalid", "unknown_source"), figure
    # A figure that is on that sheet is taken.
    outcome = desk.finalize(
        questionnaire_id, [found(1, "1", figure_of("units_total", "1"))]
    )
    assert outcome.outcome == "executed"


@pytest.mark.django_db
def test_a_source_that_changed_after_the_draft_is_refused(desk: Desk) -> None:
    """`replaced_source` for a section that an amendment recorded after
    the draft has replaced, and `figure_changed` when a unit is added to
    the association after the draft, also when the draft's proposal is
    approved, and when a draft's answers are finalized for another month
    than the draft's; `placeholder_left` when a proposal with an unusable
    answer is approved; and `already_finalized` for a proposal approved
    after a direct finalize."""
    values = sheet_now(desk)
    quorum = found(1, "25", section_of(desk.bylaws_id, "2.3"))
    homes = found(2, "3", figure_of("units_total", values["units_total"]))
    cash = found(
        3,
        values["operating_cash"],
        figure_of("operating_cash", values["operating_cash"]),
    )

    def proposed(answers: list[Json]) -> tuple[UUID, UUID]:
        questionnaire_id = desk.take_in(["One?", "Two?", "Three?"])
        proposal_id = desk.world.propose(
            FINALIZE, desk.finalize_payload(questionnaire_id, answers)
        )
        return questionnaire_id, proposal_id

    def approving(proposal_id: UUID) -> Any:
        return run_command(
            "approve_proposal",
            {"proposal_id": str(proposal_id)},
            desk.world.actors["manager"],
        )

    by_section, section_proposal = proposed([quorum, not_found(2), not_found(3)])
    by_figure, figure_proposal = proposed([not_found(1), homes, not_found(3)])
    by_month, month_proposal = proposed([not_found(1), not_found(2), cash])
    unusable, unusable_proposal = proposed(
        [not_found(1), not_found(2, PLACEHOLDER_ANSWER), not_found(3)]
    )
    direct, direct_proposal = proposed([not_found(1), not_found(2), not_found(3)])

    # An amendment to the bylaws, recorded after the drafts, replaces the
    # section on the quorum.
    record(
        desk.admin,
        desk.association_id,
        kind="amendment",
        title="First Amendment to Bylaws of Desk Association",
        effective_date="2021-01-01",
        amends=desk.bylaws_id,
        sections=[section("2.3", "Meetings of Owners: Quorum", "A quorum of 30.")],
    )
    direct_answers = [quorum, not_found(2), not_found(3)]
    assert refused(desk.finalize(by_section, direct_answers)) == (
        "rejected_invalid",
        "replaced_source",
    )
    assert refused(approving(section_proposal)) == (
        "rejected_invalid",
        "replaced_source",
    )

    # A unit is added to the association after the drafts.
    desk.world.fresh_unit(desk.association_id)
    assert sheet_now(desk)["units_total"] == "4"
    assert refused(desk.finalize(by_figure, [not_found(1), homes, not_found(3)])) == (
        "rejected_invalid",
        "figure_changed",
    )
    assert refused(approving(figure_proposal)) == (
        "rejected_invalid",
        "figure_changed",
    )

    # The draft's answers finalized for another month than the draft's:
    # February, once it is closed, holds another figure for the cash.
    executed(
        "record_owner_payment",
        {
            "unit_id": str(desk.unit_ids[1]),
            "received_date": "2025-02-03",
            "amount_cents": 10_000,
            "method": "check",
            "reference": "Desk check 2",
        },
        desk.admin,
    )
    desk.close("2025-02")
    assert refused(
        desk.finalize(by_month, [not_found(1), not_found(2), cash], as_of="2025-02")
    ) == ("rejected_invalid", "figure_changed")
    # For its own month the same answers are taken, also through the
    # proposal, which carries that month.
    assert approving(month_proposal).outcome == "executed"
    sheet = desk.sheet_of(by_month)
    assert sheet is not None and sheet.as_of_period_id == desk.period("2025-01").id

    # A proposal with an unusable answer cannot be approved as it is.
    assert refused(approving(unusable_proposal)) == (
        "rejected_invalid",
        "placeholder_left",
    )
    # A proposal approved after a direct finalize.
    assert (
        desk.finalize(direct, [not_found(1), not_found(2), not_found(3)]).outcome
        == "executed"
    )
    assert refused(approving(direct_proposal)) == (
        "rejected_invalid",
        "already_finalized",
    )
    # Every refused approval left its proposal pending and stored nothing.
    for proposal_id in (
        section_proposal,
        figure_proposal,
        unusable_proposal,
        direct_proposal,
    ):
        assert Proposal.objects.get(pk=proposal_id).status == "pending"
    for questionnaire_id in (by_section, by_figure, unusable):
        assert desk.sheet_of(questionnaire_id) is None
