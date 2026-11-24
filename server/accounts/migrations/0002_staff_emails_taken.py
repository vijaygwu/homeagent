from django.db import migrations

# The synthetic-world loader must know whether its staff emails are already
# used by any company before it has a company of its own to be fenced to.
# Like staff_lookup, this function is owned by the owner role, which
# staff_user's unforced policy lets through. It returns a count and no rows.
STAFF_EMAILS_TAKEN_SQL = """
CREATE FUNCTION staff_emails_taken(p_emails text[]) RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS
$$ SELECT count(*) FROM staff_user WHERE email = ANY (p_emails) $$;
REVOKE ALL ON FUNCTION staff_emails_taken(text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION staff_emails_taken(text[]) TO homeagent_app;
"""


class Migration(migrations.Migration):
    dependencies = (("accounts", "0001_initial"),)

    operations = (
        migrations.RunSQL(
            sql=STAFF_EMAILS_TAKEN_SQL,
            reverse_sql="DROP FUNCTION staff_emails_taken(text[]);",
        ),
    )
