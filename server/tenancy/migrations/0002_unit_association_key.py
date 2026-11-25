"""One more key on `unit`, so that a row elsewhere can be required to name a
unit of its own association: the ledger's journal lines are the first."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = (("tenancy", "0001_initial"),)

    operations = (
        migrations.RunSQL(
            sql=(
                "ALTER TABLE unit ADD CONSTRAINT unit_company_association_id_uniq "
                "UNIQUE (company_id, association_id, id);"
            ),
            reverse_sql=(
                "ALTER TABLE unit DROP CONSTRAINT unit_company_association_id_uniq;"
            ),
        ),
    )
