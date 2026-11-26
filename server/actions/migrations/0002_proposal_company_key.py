"""`UNIQUE (company_id, id)` on `proposal`.

The table lacked the key every other fenced table has. A coding of an
invoice email names the proposal it became, and that reference has to be a
same-company one, which needs this key to point at.
"""

from django.db import migrations

from tenancy.rls import company_unique


class Migration(migrations.Migration):
    dependencies = (("actions", "0001_initial"),)

    operations = (*company_unique("proposal"),)
