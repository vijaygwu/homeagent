"""Migration helpers that build the company fence.

Each helper returns RunSQL operations with reverse SQL and is called from the
migration that creates the table.
"""

from django.db import migrations

# staff_user has the policy but is not forced, so the owner-owned
# staff_lookup function can find a user by email before the company is known.
RLS_NOT_FORCED = {"staff_user"}

_COMPANY_SETTING = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def enable_rls(
    table: str, column: str = "company_id", force: bool = True
) -> list[migrations.RunSQL]:
    """Fence `table`: rows are visible and writable only for the set company."""
    operations = [
        migrations.RunSQL(
            sql=f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;",
            reverse_sql=f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;",
        )
    ]
    if force:
        operations.append(
            migrations.RunSQL(
                sql=f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;",
                reverse_sql=f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;",
            )
        )
    operations.append(
        migrations.RunSQL(
            sql=(
                f"CREATE POLICY tenant_isolation ON {table} "
                f"USING ({column} = {_COMPANY_SETTING}) "
                f"WITH CHECK ({column} = {_COMPANY_SETTING});"
            ),
            reverse_sql=f"DROP POLICY tenant_isolation ON {table};",
        )
    )
    return operations


def company_unique(parent: str) -> list[migrations.RunSQL]:
    """Give `parent` the (company_id, id) key that same_company_fk points at."""
    name = f"{parent}_company_id_uniq"
    return [
        migrations.RunSQL(
            sql=f"ALTER TABLE {parent} ADD CONSTRAINT {name} UNIQUE (company_id, id);",
            reverse_sql=f"ALTER TABLE {parent} DROP CONSTRAINT {name};",
        )
    ]


def same_company_fk(child: str, column: str, parent: str) -> list[migrations.RunSQL]:
    """Require the row `child.column` points at to belong to the same company.

    Foreign-key checks do not go through row-level security, so a plain
    single-column key would accept another company's row.
    """
    name = f"{child}_{column}_same_company"
    return [
        migrations.RunSQL(
            sql=(
                f"ALTER TABLE {child} ADD CONSTRAINT {name} "
                f"FOREIGN KEY (company_id, {column}) REFERENCES {parent} (company_id, id);"
            ),
            reverse_sql=f"ALTER TABLE {child} DROP CONSTRAINT {name};",
        )
    ]
