"""What a draft's row holds of the answers that were asked for again
(docs/specs/m4-2-3-owner-reply-repair.md, "The table and its command").
Written by hand, in the form of agents/migrations/0004.

`owner_reply_draft` gains three columns. `repair_calls`: for how many
answers code left out the agent asked once more with a request that was
sent, 0 to 3. `repaired`: how many of those then passed the checks, 0 to
`repair_calls`. `repair_version`: the name of the repair's fixed text, 1
to 200 characters, present exactly when `repair_calls` is over 0.

The two counts have a database default of 0, and the version may be null:
so every draft written before this migration reads 0, 0 and none, and so
does a row that names none of the three. Adding a column with a constant
default writes no row, so the table's append-only triggers are not asked.
The reverse drops the three checks, each by its name, and the three
columns, and changes no other data. It names no other table.
"""

import django.db.models.functions.text
import django.db.models.lookups
from django.db import migrations, models

Length = django.db.models.functions.text.Length


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0005_owner_reply_agent_name"),
        ("actions", "0002_proposal_company_key"),
        ("correspondence", "0002_reply_drafts"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.AddField(
            model_name="ownerreplydraft",
            name="repair_calls",
            field=models.SmallIntegerField(db_default=0),
        ),
        migrations.AddField(
            model_name="ownerreplydraft",
            name="repaired",
            field=models.SmallIntegerField(db_default=0),
        ),
        migrations.AddField(
            model_name="ownerreplydraft",
            name="repair_version",
            field=models.TextField(null=True),
        ),
        migrations.AddConstraint(
            model_name="ownerreplydraft",
            constraint=models.CheckConstraint(
                condition=models.Q(("repair_calls__gte", 0), ("repair_calls__lte", 3)),
                name="owner_reply_draft_repair_calls_check",
            ),
        ),
        migrations.AddConstraint(
            model_name="ownerreplydraft",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("repaired__gte", 0),
                    ("repaired__lte", models.F("repair_calls")),
                ),
                name="owner_reply_draft_repaired_check",
            ),
        ),
        # Each side that could be null says so in so many words: a check
        # that comes out null passes.
        migrations.AddConstraint(
            model_name="ownerreplydraft",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("repair_calls", 0), ("repair_version__isnull", True)),
                    models.Q(
                        ("repair_calls__gt", 0),
                        ("repair_version__isnull", False),
                        django.db.models.lookups.GreaterThanOrEqual(
                            Length("repair_version"), 1
                        ),
                        django.db.models.lookups.LessThanOrEqual(
                            Length("repair_version"), 200
                        ),
                    ),
                    _connector="OR",
                ),
                name="owner_reply_draft_repair_version_check",
            ),
        ),
    )
