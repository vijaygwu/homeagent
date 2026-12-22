"""The ninth runner's name joins the words a staff member's name may not
be (docs/specs/m5-1-association-onboarding.md): "Onboarding agent",
the name the runner that reads an association's documents for its rule sheet
gives its agent. It is the accounts app's eighth migration and depends on
its seventh.

A staff member may hold that name already. The check on the folded column
is asked on every later update of a row, and signing in updates a staff
member's row, so a row that held the name could never be written again.
So the migration first takes that name away, both columns of the row,
where the stored `name_folded` is the fold of the name, in whatever case
and width it was given: that person then reads by their email address
until they set another name. It says whose in its output, by the staff
member's id and by no address and no name. No command runs for it and no
audit entry is written, which name rule 6 otherwise forbids, as for the
names before it. On a copy where nobody holds the name no row is changed.

Then the check is made again with fifteen words. Taking the migration back
puts the fourteen-word check in its place and gives no name back.

This file is written in ASCII alone, as the third to the seventh migrations
are.
"""

from typing import Any

from django.db import migrations

# The fold of the runner's name, as `fold_name` of accounts/names.py gives
# it and as the folded column stores it.
FOLDED_NAME = "onboarding agent"


def take_the_name_away(apps: Any, schema_editor: Any) -> None:
    """Set both columns of the name to null for every staff member whose
    folded name is the runner's, and say whose, by id."""
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "UPDATE staff_user SET name = NULL, name_folded = NULL "
            "WHERE name_folded = %s RETURNING id",
            [FOLDED_NAME],
        )
        taken = sorted(str(row[0]) for row in cursor.fetchall())
    for staff_user_id in taken:
        print(
            f"accounts.0008: the name of staff member {staff_user_id} was taken "
            "away: it is kept for an agent. The staff member reads by their "
            "email address until another name is set.",
            flush=True,
        )


def give_nothing_back(apps: Any, schema_editor: Any) -> None:
    """Taking the migration back gives no name back: it was stored
    nowhere."""


# The folded name stands exactly where a name does, and is none of the
# fifteen words: the six a page or the log says of an actor that is no
# named person, and the nine runners' names for their agents, each folded.
FOLDED_CHECK_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_folded_check;
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_folded_check CHECK (
  (name IS NULL) = (name_folded IS NULL)
  AND (
    name_folded IS NULL
    OR (
      char_length(name_folded) >= 1
      AND name_folded NOT IN (
        'system', 'the system', 'agent', 'an agent', 'staff', 'a staff member',
        'invoice agent', 'lender questionnaire agent', 'board report agent',
        'close agent', 'inspection agent', 'owner reply agent',
        'homeowner assistant', 'architectural request agent',
        'onboarding agent'
      )
    )
  )
);
"""
# The check as the seventh migration made it, with its fourteen words.
FOLDED_CHECK_REVERSE_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_folded_check;
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_folded_check CHECK (
  (name IS NULL) = (name_folded IS NULL)
  AND (
    name_folded IS NULL
    OR (
      char_length(name_folded) >= 1
      AND name_folded NOT IN (
        'system', 'the system', 'agent', 'an agent', 'staff', 'a staff member',
        'invoice agent', 'lender questionnaire agent', 'board report agent',
        'close agent', 'inspection agent', 'owner reply agent',
        'homeowner assistant', 'architectural request agent'
      )
    )
  )
);
"""


class Migration(migrations.Migration):
    dependencies = (("accounts", "0007_architectural_request_agent_name"),)

    operations = (
        migrations.RunPython(take_the_name_away, give_nothing_back),
        migrations.RunSQL(sql=FOLDED_CHECK_SQL, reverse_sql=FOLDED_CHECK_REVERSE_SQL),
    )
