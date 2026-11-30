# Written by hand for docs/specs/w1-when-it-is-due.md.

from django.db import migrations, models

# `lender_questionnaire` gains four columns, each null for a questionnaire
# that came without it: the day the lender asks for the answers by, and the
# lender's contact, a name, an email address and a phone number. Adding a
# column with no default writes no row, so the table's append-only triggers
# are not asked, and every questionnaire taken in before reads null in all
# four. The checks are lengths in characters. Each says IS NULL in so many
# words: a comparison with a null is null, and a check that comes out null
# passes. The reverse drops the checks and the columns, and changes no
# other data.
CHECKS_SQL = """
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_name_check
  CHECK (contact_name IS NULL OR char_length(contact_name) BETWEEN 1 AND 200);
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_email_check
  CHECK (contact_email IS NULL OR char_length(contact_email) BETWEEN 1 AND 320);
ALTER TABLE lender_questionnaire
  ADD CONSTRAINT lender_questionnaire_contact_phone_check
  CHECK (contact_phone IS NULL OR char_length(contact_phone) BETWEEN 1 AND 40);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_phone_check;
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_email_check;
ALTER TABLE lender_questionnaire
  DROP CONSTRAINT lender_questionnaire_contact_name_check;
"""


class Migration(migrations.Migration):
    dependencies = (("agents", "0006_inbox_next_step"),)

    operations = (
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="return_by",
            field=models.DateField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_name",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_email",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="lenderquestionnaire",
            name="contact_phone",
            field=models.TextField(null=True),
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
    )
