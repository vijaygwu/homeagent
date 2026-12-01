"""`load_owner_emails` on a copy a person has used (criterion 17 of
docs/specs/m4-2-1-owner-emails.md, at the loader's own level): a release
runs the load on a hosted copy whose visitors reply to emails, set them
aside, take emails in and record amendments, and a row of the three
tables is never changed or deleted. Each such copy must still load and
end well.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction. One loaded world serves several copies: what a
visitor does and the loads after it run inside a savepoint that is
rolled back. Every test here is rolled back.
"""

import dataclasses
from pathlib import Path
from uuid import UUID

import pytest

from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from correspondence.models import OwnerEmail, OwnerEmailHandling
from tenancy.context import set_company
from world import owner_mail_load
from world.tests.conftest import Written
from world.tests.loading import Ran, read_id_map
from world.tests.owner_mailing import (
    ADMIN,
    FINALIZE,
    LEFT,
    MANAGER,
    RECEIVE,
    REPLIED,
    SET_ASIDE,
    SET_ASIDE_EMAIL,
    SMALL_ROWS,
    Json,
    a_reply,
    amend,
    entries,
    load,
    of_type,
    prepared,
    reply_to,
    report_of,
    row_counts,
    set_aside,
    take_in,
    taken_in_as_the_load_takes_it,
    verify,
    visitors_part,
    written,
)

# What the load says of a line it passed over, by why.
REPLACED = "replaced_source"
OTHERWISE = "finished_otherwise"
EMAIL_PASSED_OVER = "email_passed_over"
NO_LINE_NAMES = "of the company that no line of owner-emails.jsonl names"


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, its documents recorded
    and the file of its owners' emails built."""
    return prepared(tmp_path, small_world)


def passed(line: int, kind: str, email: str, reason: str) -> Json:
    """A line the load passed over, as the report names it."""
    return {"line": line, "type": kind, "email": email, "reason": reason}


def said_passed(entry: Json) -> str:
    """The line the command prints for a line it passed over."""
    return (
        f"passed over: line {entry['line']}, {entry['type']}, {entry['email']}: "
        f"{entry['reason']}\n"
    )


def ended_well(ran: Ran, counted: str, *over: Json) -> None:
    """A load that exited 0, said its counts and named each line it
    passed over, and whose report names the same lines."""
    assert ran.exit_code == 0, ran.output
    assert f" lines: {counted}, in " in ran.output, ran.output
    assert ran.output.count("passed over: ") == len(over), ran.output
    for entry in over:
        assert said_passed(entry) in ran.output, ran.output


def audit_count() -> int:
    return AuditEntry.objects.count()


# --- A copy a visitor used after the first load ----------------------------------------


@pytest.mark.django_db
def test_a_copy_a_visitor_used_after_the_first_load_still_loads(folder: Path) -> None:
    """protects=a release on a hosted copy whose visitors have used the
    owners' emails ends well and loads nothing more: what a visitor made
    stands, and the world's rows are not sent again;
    fails_when=a load after the first fails, executes a command, sends a
    call for a reply or the setting aside, writes a row or an audit
    entry, or names a line as passed over, on a copy where a visitor
    replied to an email the file does not answer, set one aside, took in
    an email of their own, or recorded an amendment that replaces a
    section one of the four replies cites;
    no_claim=seed 1, small scale; each copy is one savepoint on from the
    first load. The amendment is the admin's, by `record_document`.
    """
    ids = read_id_map(folder)
    company = UUID(ids["company"])
    first = load(folder)
    ended_well(
        first,
        "issued 21 commands, executed 21, replayed 0, refused 0; held 0 lines and "
        "passed over 0",
    )
    report = report_of(folder)
    left = report["emails"][LEFT]
    assert row_counts() == SMALL_ROWS
    replays = (
        "issued 16 commands, executed 0, replayed 16, refused 0; held 5 lines and "
        "passed over 0"
    )

    def loads_as_a_replay() -> None:
        """A load that sends nothing but the emails' replays, and whose
        report is the first load's but for its counts."""
        rows, audits = row_counts(), audit_count()
        ended_well(load(folder), replays)
        assert (row_counts(), audit_count()) == (rows, audits)
        again = report_of(folder)
        assert again["passed_over"] == []
        assert {name: again[name] for name in ("emails", "replies", "set_aside")} == {
            name: report[name] for name in ("emails", "replies", "set_aside")
        }
        assert again["commands_executed"] == 0

    # A visitor replied to one of the emails the file does not answer.
    with rolled_back(company):
        a_reply(folder, ids, left, [visitors_part("assoc-001:bylaws", "2.1")])
        assert row_counts() == {
            **SMALL_ROWS,
            "owner_reply": 5,
            "owner_email_handling": 6,
        }
        loads_as_a_replay()
        # The check is for a copy no person has used.
        assert verify(folder).exit_code == 1
    # A visitor set one of them aside.
    with rolled_back(company):
        set_aside(ids, left)
        loads_as_a_replay()
        assert verify(folder).exit_code == 1
    # A visitor took in an email of their own.
    with rolled_back(company):
        assert take_in(ids, "a-visitors-own-key").outcome == "executed"
        loads_as_a_replay()
        assert verify(folder).exit_code == 1
    # An amendment replaced a section one of the four replies cites,
    # after the reply was made: the email is finished by the line's own
    # row, so the line is held, the report names nothing, and the check
    # passes, since no row of the three tables is a person's.
    line = reply_to(written(folder), "owner-mail-001")
    assert line["parts"][0]["sources"] == [
        {"document": "assoc-001:declaration", "section": "5.3"}
    ]
    with rolled_back(company):
        amend(folder, ids, "assoc-001:declaration", "5.3")
        loads_as_a_replay()
        checked = verify(folder, "--expect-replay")
        assert checked.exit_code == 0, checked.output
        assert "4 replies" in checked.output and "0 lines were passed" in checked.output
    # Nothing of this is left: the copy is as the first load left it.
    assert row_counts() == SMALL_ROWS
    assert verify(folder).exit_code == 0


# --- A copy a visitor used before the replies were made --------------------------------


@pytest.mark.django_db
def test_an_amendment_before_the_first_load_leaves_its_email_not_finished(
    folder: Path,
) -> None:
    """protects=a first release on a copy where a person has recorded an
    amendment ends well: a reply that cites a section the amendment
    replaced is not made, its email is left for a person, and the report
    says so; and a later release leaves what a visitor then did with
    that email;
    fails_when=the load fails on the replaced section, sends a call for
    that reply, finishes the email, does not name the line in its report
    and its output, names it only once and not at the next load, makes
    another of the replies less, the check fails on the line passed
    over, a second load executes anything, or a load after a visitor
    replied to that email sends a call for it or does not name it;
    no_claim=seed 1, small scale; the amendment replaces section 5.3 of
    the declaration of `assoc-001`, which the first of the four replies
    cites and no other.
    """
    ids = read_id_map(folder)
    set_company(ids["company"])
    lines = written(folder)
    cites = [
        (line["email"], source["document"], source["section"])
        for line in of_type(lines, "reply")
        for part in line["parts"]
        for source in part["sources"]
    ]
    assert cites[0] == ("owner-mail-001", "assoc-001:declaration", "5.3")
    assert [cited[1:] for cited in cites].count(cites[0][1:]) == 1
    amend(folder, ids, "assoc-001:declaration", "5.3")
    audits = audit_count()
    over = passed(17, "reply", "owner-mail-001", REPLACED)

    first = load(folder)
    ended_well(
        first,
        "issued 20 commands, executed 20, replayed 0, refused 0; held 0 lines and "
        "passed over 1",
        over,
    )
    report = report_of(folder)
    assert report["passed_over"] == [over]
    assert sorted(report["replies"]) == REPLIED[1:]
    assert sorted(report["set_aside"]) == [SET_ASIDE_EMAIL]
    assert len(report["emails"]) == 16
    # The email is taken in and is not finished, and no call was sent for
    # its reply: three replies were made, and none was refused.
    email_id = report["emails"]["owner-mail-001"]
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()
    assert row_counts() == {
        "owner_email": 16,
        "owner_reply": 3,
        "owner_email_handling": 4,
    }
    assert [entry.outcome for entry in entries(FINALIZE)] == ["executed"] * 3
    assert audit_count() == audits + 20
    # The check takes the line as it finds it.
    checked = verify(folder)
    assert checked.exit_code == 0, checked.output
    assert (
        "16 emails, 3 replies and 1 set aside are in the database as written, "
        "and 1 lines were passed over"
    ) in checked.output
    assert verify(folder, "--expect-replay").exit_code == 1

    # A second load executes nothing, sends nothing for the line and
    # names it again.
    second = load(folder)
    ended_well(
        second,
        "issued 16 commands, executed 0, replayed 16, refused 0; held 4 lines and "
        "passed over 1",
        over,
    )
    assert report_of(folder)["passed_over"] == [over]
    assert audit_count() == audits + 20
    assert verify(folder, "--expect-replay").exit_code == 0

    # A visitor replied to the email the load passed over: the next load
    # sends nothing for it and names it again, now as finished otherwise.
    a_reply(folder, ids, email_id, [visitors_part("assoc-001:bylaws", "2.1")])
    audits = audit_count()
    rows = row_counts()
    assert rows["owner_reply"] == 4
    otherwise = passed(17, "reply", "owner-mail-001", OTHERWISE)
    third = load(folder)
    ended_well(
        third,
        "issued 16 commands, executed 0, replayed 16, refused 0; held 4 lines and "
        "passed over 1",
        otherwise,
    )
    assert report_of(folder)["passed_over"] == [otherwise]
    assert (row_counts(), audit_count()) == (rows, audits)
    # The visitor's reply is a row no line names.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f": a reply {NO_LINE_NAMES}" in checked.output
    assert "2 problems" in checked.output


@pytest.mark.django_db
def test_an_amendment_between_the_look_and_the_call_is_no_failure_of_the_load(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the founder's decision of 2026-12-01: a release still ends
    well where a person records an amendment in the moment between the
    load's look at a reply's sections and its call: the call ends
    `rejected_invalid` with `replaced_source`, which is the fourth code
    that is no failure of the load, the line is named as passed over
    exactly as where the load saw the section replaced when it looked,
    and its email is left for a person;
    fails_when=the load exits otherwise than 0 on the refused call, writes
    no report, does not name the line as passed over with the reason
    `replaced_source` in its report and its output, counts no call as
    refused, finishes the email, makes another of the replies less or
    does not set the thanks aside, the check fails on the line passed
    over, or a second load, which sees the section replaced when it
    looks, sends a call for that line, writes an audit entry or does not
    name the line again;
    no_claim=seed 1, small scale. No second thread stands between the
    look and the call: the load's look, `_recorded`, is replaced for the
    first load by a stand-in that reads the sections as the load does and
    says that none is replaced, while an amendment has replaced section
    5.3 of the declaration of `assoc-001`, which the first of the four
    replies cites. So the call is sent as it would be had the amendment
    been recorded a moment after the look, and the command refuses it.
    """
    ids = read_id_map(folder)
    set_company(ids["company"])
    cites = [
        (line["email"], source["document"], source["section"])
        for line in of_type(written(folder), "reply")
        for part in line["parts"]
        for source in part["sources"]
    ]
    assert cites[0] == ("owner-mail-001", "assoc-001:declaration", "5.3")
    amend(folder, ids, "assoc-001:declaration", "5.3")
    audits = audit_count()
    over = passed(17, "reply", "owner-mail-001", REPLACED)

    looked = owner_mail_load._recorded
    asked: list[bool] = []

    def as_a_moment_before(
        line: Json, named: owner_mail_load._Named, where: Path
    ) -> owner_mail_load._Sections:
        """What the look saw before the amendment: every section stands."""
        seen = looked(line, named, where)
        asked.append(seen.replaced)
        return dataclasses.replace(seen, replaced=False)

    with monkeypatch.context() as patched:
        patched.setattr(owner_mail_load, "_recorded", as_a_moment_before)
        first = load(folder)
    # The stand-in was asked, and the section was replaced when it was.
    assert True in asked
    ended_well(
        first,
        "issued 21 commands, executed 20, replayed 0, refused 1; held 0 lines and "
        "passed over 1",
        over,
    )
    report = report_of(folder)
    assert report["passed_over"] == [over]
    assert report["commands_refused"] == 1
    assert sorted(report["replies"]) == REPLIED[1:]
    assert sorted(report["set_aside"]) == [SET_ASIDE_EMAIL]
    assert len(report["emails"]) == 16
    # The call was sent and refused by the command, with the command's own
    # code and the source at fault, and its entry is in the log.
    assert [
        (entry.outcome, entry.error_code, entry.error_detail)
        for entry in entries(FINALIZE)
    ] == [
        ("rejected_invalid", REPLACED, "part 1, source 1"),
        ("executed", None, None),
        ("executed", None, None),
        ("executed", None, None),
    ]
    assert audit_count() == audits + 21
    # The email is taken in and is not finished: three replies were made.
    email_id = report["emails"]["owner-mail-001"]
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()
    assert row_counts() == {
        "owner_email": 16,
        "owner_reply": 3,
        "owner_email_handling": 4,
    }
    # The check takes the line as it finds it.
    checked = verify(folder)
    assert checked.exit_code == 0, checked.output
    assert (
        "16 emails, 3 replies and 1 set aside are in the database as written, "
        "and 1 lines were passed over"
    ) in checked.output
    assert verify(folder, "--expect-replay").exit_code == 1

    # A second load, with the load's own look: it sees the section
    # replaced, sends nothing for the line and names it again.
    assert owner_mail_load._recorded is looked
    second = load(folder)
    ended_well(
        second,
        "issued 16 commands, executed 0, replayed 16, refused 0; held 4 lines and "
        "passed over 1",
        over,
    )
    assert report_of(folder)["passed_over"] == [over]
    assert audit_count() == audits + 21
    assert len(entries(FINALIZE)) == 4
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()
    assert verify(folder, "--expect-replay").exit_code == 0


@pytest.mark.django_db
def test_an_email_a_visitor_finished_before_its_line_is_passed_over(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a release that is still loading while the app serves: a
    visitor who replies to an email of the world, or sets it aside,
    before the load reaches the line of the made-up company's own reply
    keeps what they made, and the load ends well;
    fails_when=the load fails, sends a call for the line, writes an audit
    entry for the line, or does not name the line as finished otherwise;
    it takes for the line's own a reply by another person, with another
    answer, with a point or for a home, a setting aside where the line is
    a reply, a reply where the line is the setting aside, or a setting
    aside for another reason; a reply that is the line's own row is not
    held; or a call that ends `already_finished` after a look that saw
    nothing stops the load or is not named;
    no_claim=seed 1, small scale. The email is taken in before the load
    exactly as the load takes it, which is what a load that has not yet
    reached the replies has done. The look that sees nothing is a
    stand-in for a visitor's row that lands between the look and the
    call: the test puts the row there first and blinds the look.
    """
    ids = read_id_map(folder)
    company = UUID(ids["company"])
    lines = written(folder)
    email = lines[0]
    assert email["key"] == "owner-mail-001"
    line = reply_to(lines, "owner-mail-001")
    assert line["staff"] == MANAGER
    aside = lines[13]
    assert aside["key"] == SET_ASIDE_EMAIL
    (part,) = line["parts"]
    # The email's own call is a replay, and nothing is sent for the line.
    one_passed = (
        "issued 20 commands, executed 19, replayed 1, refused 0; held 0 lines and "
        "passed over 1"
    )

    def taken_in(of: Json) -> str:
        return taken_in_as_the_load_takes_it(ids, of)

    # A visitor's reply that is not the line's own row: by another person
    # with the line's own parts; by the line's staff member with another
    # answer; by that staff member with the line's parts and a point; and
    # by that staff member with the line's parts, for the sender's home.
    (home,) = email["homes"]
    for staff, parts, for_home in (
        (ADMIN, line["parts"], None),
        (MANAGER, [visitors_part("assoc-001:bylaws", "2.1")], None),
        (MANAGER, [{**part, "point": "Who keeps the windows"}], None),
        (MANAGER, line["parts"], home),
    ):
        with rolled_back(company):
            made = a_reply(folder, ids, taken_in(email), parts, staff, for_home)
            audits = audit_count()
            over = passed(17, "reply", "owner-mail-001", OTHERWISE)
            ended_well(load(folder), one_passed, over)
            report = report_of(folder)
            assert report["passed_over"] == [over]
            assert sorted(report["replies"]) == REPLIED[1:]
            # Nothing was sent for the line: every call of a reply that
            # the load made was carried out, and none was refused.
            assert audit_count() == audits + 19
            assert [entry.outcome for entry in entries(FINALIZE)] == ["executed"] * 4
            # The visitor's reply stands, and is the email's one reply.
            assert row_counts() == SMALL_ROWS
            (handling,) = OwnerEmailHandling.objects.filter(
                email_id=report["emails"]["owner-mail-001"]
            )
            assert str(handling.reply_id) == made["reply_id"]
            # A second load names it again and executes nothing.
            ended_well(
                load(folder),
                "issued 16 commands, executed 0, replayed 16, refused 0; held 4 "
                "lines and passed over 1",
                over,
            )
            assert audit_count() == audits + 19
            assert verify(folder).exit_code == 1

    # A visitor set the email aside: the reply's line is passed over.
    with rolled_back(company):
        set_aside(ids, taken_in(email))
        audits = audit_count()
        over = passed(17, "reply", "owner-mail-001", OTHERWISE)
        ended_well(load(folder), one_passed, over)
        assert audit_count() == audits + 19
        assert len(entries(FINALIZE)) == 3
    # A visitor finished the email the made-up company sets aside: by a
    # reply, and by setting it aside for another reason.
    for by_reply in (True, False):
        with rolled_back(company):
            email_id = taken_in(aside)
            if by_reply:
                a_reply(folder, ids, email_id, [visitors_part("assoc-001:rules", "1")])
            else:
                set_aside(ids, email_id, MANAGER)
            audits = audit_count()
            over = passed(21, "set_aside", SET_ASIDE_EMAIL, OTHERWISE)
            ended_well(load(folder), one_passed, over)
            assert report_of(folder)["set_aside"] == {}
            assert audit_count() == audits + 19
            # No call was sent for the line: the one call there is, if any,
            # is the visitor's own.
            asides = [entry.outcome for entry in entries(SET_ASIDE)]
            assert asides == ([] if by_reply else ["executed"])

    # The line's own row: a reply by the line's staff member, of its
    # association, for no home, with its parts. Whoever sent it, it is
    # the reply the line would make, and the line is held.
    with rolled_back(company):
        made = a_reply(folder, ids, taken_in(email), line["parts"], MANAGER)
        audits = audit_count()
        ended_well(
            load(folder),
            "issued 20 commands, executed 19, replayed 1, refused 0; held 1 lines "
            "and passed over 0",
        )
        report = report_of(folder)
        assert report["passed_over"] == []
        assert report["replies"]["owner-mail-001"] == made["reply_id"]
        assert audit_count() == audits + 19
        assert row_counts() == SMALL_ROWS
        assert verify(folder).exit_code == 0

    # A call that all the same ends `already_finished`: the look saw
    # nothing, and the email was finished by the time the call came.
    with rolled_back(company):
        a_reply(folder, ids, taken_in(email), [visitors_part("assoc-001:rules", "1")])
        set_aside(ids, taken_in(aside))
        audits = audit_count()
        reply_over = passed(17, "reply", "owner-mail-001", "already_finished")
        aside_over = passed(21, "set_aside", SET_ASIDE_EMAIL, "already_finished")
        with monkeypatch.context() as blinded:
            blinded.setattr(owner_mail_load, "_finished_by", lambda *given: None)
            ended_well(
                load(folder),
                "issued 21 commands, executed 17, replayed 2, refused 2; held 0 "
                "lines and passed over 2",
                reply_over,
                aside_over,
            )
        report = report_of(folder)
        assert report["passed_over"] == [reply_over, aside_over]
        assert report["commands_refused"] == 2
        # Each refusal is in the audit log, as the staff member's.
        assert audit_count() == audits + 19
        refused = [
            (entry.command_name, entry.outcome, entry.error_code)
            for entry in (*entries(FINALIZE), *entries(SET_ASIDE))
            if entry.outcome != "executed"
        ]
        assert refused == [
            (FINALIZE, "rejected_invalid", "already_finished"),
            (SET_ASIDE, "rejected_invalid", "already_finished"),
        ]


@pytest.mark.django_db
def test_an_email_taken_in_under_a_key_of_the_worlds_is_passed_over(
    folder: Path,
) -> None:
    """protects=a visitor who takes an email in under a source key of the
    world's, or under the world's own idempotency key, before the load
    reaches that email cannot stop a release: the load ends well, leaves
    the visitor's email alone and makes no reply to it;
    fails_when=the load fails on `duplicate` or on `key_reuse_mismatch`,
    does not name the email's line, sends the reply or the setting aside
    that names that email, does not name that later line, changes the
    visitor's email, or fails at the next load;
    no_claim=seed 1, small scale. On such a copy every load sends the
    email's call again, which is refused again: one refused call in the
    audit log for each load.
    """
    ids = read_id_map(folder)
    company = UUID(ids["company"])

    # Under the source key of an email the made-up company replied to.
    with rolled_back(company):
        taken = take_in(ids, "owner-mail-001")
        assert taken.outcome == "executed" and taken.result is not None
        audits = audit_count()
        over = [
            passed(1, "email", "owner-mail-001", "duplicate"),
            passed(17, "reply", "owner-mail-001", EMAIL_PASSED_OVER),
        ]
        ended_well(
            load(folder),
            "issued 20 commands, executed 19, replayed 0, refused 1; held 0 lines "
            "and passed over 2",
            *over,
        )
        report = report_of(folder)
        assert report["passed_over"] == over
        assert "owner-mail-001" not in report["emails"]
        assert sorted(report["replies"]) == REPLIED[1:]
        assert len(report["emails"]) == 15
        # The visitor's email is the one email of that key, a person's,
        # and nothing finished it: no reply was sent for it.
        (email,) = OwnerEmail.objects.filter(source_key="owner-mail-001")
        assert str(email.id) == taken.result["email_id"]
        assert (email.received_by_type, email.subject) == (
            "staff",
            "A made-up question",
        )
        assert not OwnerEmailHandling.objects.filter(email_id=email.id).exists()
        assert row_counts() == {
            "owner_email": 16,
            "owner_reply": 3,
            "owner_email_handling": 4,
        }
        assert [entry.outcome for entry in entries(FINALIZE)] == ["executed"] * 3
        # The one refused call is the email's, under the world's key.
        refused = [entry for entry in entries(RECEIVE) if entry.outcome != "executed"]
        assert [
            (entry.outcome, entry.error_code, entry.actor_type, entry.idempotency_key)
            for entry in refused
        ] == [
            (
                "rejected_invalid",
                "duplicate",
                "system",
                f"world:1:small:{RECEIVE}:owner-mail-001",
            )
        ]
        assert audit_count() == audits + 20
        # The next load ends well too, names the two lines again and
        # executes nothing; the email's call is refused once more.
        ended_well(
            load(folder),
            "issued 16 commands, executed 0, replayed 15, refused 1; held 4 lines "
            "and passed over 2",
            *over,
        )
        assert report_of(folder)["passed_over"] == over
        assert audit_count() == audits + 21
        assert row_counts()["owner_reply"] == 3
        # The lines passed over are taken as they are found, and the
        # visitor's email is a row no line names.
        checked = verify(folder)
        assert checked.exit_code == 1
        assert f"{email.id}: an email {NO_LINE_NAMES}" in checked.output
        assert "1 problems" in checked.output

    # Under the source key of the email the made-up company sets aside.
    with rolled_back(company):
        assert take_in(ids, SET_ASIDE_EMAIL).outcome == "executed"
        over = [
            passed(14, "email", SET_ASIDE_EMAIL, "duplicate"),
            passed(21, "set_aside", SET_ASIDE_EMAIL, EMAIL_PASSED_OVER),
        ]
        ended_well(
            load(folder),
            "issued 20 commands, executed 19, replayed 0, refused 1; held 0 lines "
            "and passed over 2",
            *over,
        )
        assert report_of(folder)["set_aside"] == {}
        assert entries(SET_ASIDE) == []
        assert row_counts() == {
            "owner_email": 16,
            "owner_reply": 4,
            "owner_email_handling": 4,
        }

    # Under the world's own idempotency key, with a source key of the
    # visitor's own: the load's call is another call under that key.
    with rolled_back(company):
        taken = take_in(
            ids, "a-visitors-own-key", f"world:1:small:{RECEIVE}:owner-mail-002"
        )
        assert taken.outcome == "executed"
        over = [
            passed(2, "email", "owner-mail-002", "key_reuse_mismatch"),
            passed(18, "reply", "owner-mail-002", EMAIL_PASSED_OVER),
        ]
        ended_well(
            load(folder),
            "issued 20 commands, executed 19, replayed 0, refused 1; held 0 lines "
            "and passed over 2",
            *over,
        )
        report = report_of(folder)
        assert report["passed_over"] == over
        assert sorted(report["replies"]) == [REPLIED[0], *REPLIED[2:]]
        # The world's email of that key was not taken in.
        assert not OwnerEmail.objects.filter(source_key="owner-mail-002").exists()
        assert row_counts() == {
            "owner_email": 16,
            "owner_reply": 3,
            "owner_email_handling": 4,
        }
        ended_well(
            load(folder),
            "issued 16 commands, executed 0, replayed 15, refused 1; held 4 lines "
            "and passed over 2",
            *over,
        )
