"""A staff member's name (docs/specs/n1-names-and-records.md): two columns,
both null where no name is set. `name` is the name as it is shown, and
`name_folded` the same name folded for comparing. It is the accounts app's
third migration and depends on its second."""

from django.db import migrations, models

# What a stored name may be, for every role and for a row written around
# the command: 1 to 100 characters, in Unicode's compatibility form, no
# space at either end and no two together, no `@`, and none of the
# characters of the class below.
#
# The class is written in escapes alone, four hexadecimal digits after a
# small u and eight after a capital U, and holds no character as itself:
# most of them are not drawn, and one turns a line round. The text is raw,
# so that the database reads the escapes and Python does not. In its order,
# by code point:
#   U+0001 to U+001F and U+007F to U+009F   the controls
#   U+00AD                                  the soft hyphen
#   U+034F                                  the combining grapheme joiner
#   U+0600 to U+0605, U+061C, U+06DD,
#   U+070F, U+0890, U+0891, U+08E2          the Arabic and Syriac format marks
#   U+115F, U+1160                          the two Hangul fillers
#   U+1680                                  the Ogham space mark, the one
#                                           space the compatibility form leaves
#   U+17B4, U+17B5                          the two Khmer inherent vowels
#   U+180B to U+180F                        the Mongolian variation selectors
#                                           and vowel separator
#   U+200B to U+200F                        the zero-width space, the two
#                                           joiners and the two marks of direction
#   U+2028 to U+202E                        the separators of lines and of
#                                           paragraphs, and the embeddings and
#                                           overrides of direction
#   U+2060 to U+206F                        the word joiner, the invisible
#                                           operators and the isolates of direction
#   U+2800                                  the blank braille pattern
#   U+E000 to U+F8FF                        the private-use characters
#   U+FE00 to U+FE0F                        the variation selectors
#   U+FEFF                                  the zero-width no-break space
#   U+FFF0 to U+FFFB                        the specials before the replacement
#                                           characters, the interlinear marks
#                                           among them
#   U+110BD, U+110CD                        the two Kaithi number signs
#   U+13430 to U+1343F                      the format controls of the
#                                           Egyptian hieroglyphs
#   U+16FE4                                 the Khitan small script filler
#   U+1BCA0 to U+1BCA3                      the format controls of shorthand
#   U+1D159                                 the musical null notehead
#   U+1D173 to U+1D17A                      the musical format controls
#   U+E0000 to U+E0FFF                      the tags and the variation
#                                           selectors of the supplement
#   U+F0000 to U+10FFFF                     the two private-use planes
# It is every character of Unicode's categories of control, format and
# private-use characters, every character of UNDRAWN_OTHERS in
# server/accounts/names.py, and the white space the compatibility form
# leaves, with the unassigned characters the ranges run over. A test holds
# it to that module, character by character.
NAME_CHECK_SQL = r"""
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_check CHECK (
  name IS NULL
  OR (
    char_length(name) BETWEEN 1 AND 100
    AND name IS NFKC NORMALIZED
    AND name = btrim(name)
    AND position('  ' in name) = 0
    AND position('@' in name) = 0
    AND name !~ '[\u0001-\u001F\u007F-\u009F\u00AD\u034F\u0600-\u0605\u061C\u06DD\u070F\u0890-\u0891\u08E2\u115F-\u1160\u1680\u17B4-\u17B5\u180B-\u180F\u200B-\u200F\u2028-\u202E\u2060-\u206F\u2800\uE000-\uF8FF\uFE00-\uFE0F\uFEFF\uFFF0-\uFFFB\U000110BD\U000110CD\U00013430-\U0001343F\U00016FE4\U0001BCA0-\U0001BCA3\U0001D159\U0001D173-\U0001D17A\U000E0000-\U000E0FFF\U000F0000-\U0010FFFF]'
  )
);
"""
NAME_CHECK_REVERSE_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_check;
"""

# The folded name stands exactly where a name does, and is none of the ten
# words: the six a page or the log says of an actor that is no named
# person, and the four runners' names for their agents, each folded.
FOLDED_CHECK_SQL = """
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_folded_check CHECK (
  (name IS NULL) = (name_folded IS NULL)
  AND (
    name_folded IS NULL
    OR (
      char_length(name_folded) >= 1
      AND name_folded NOT IN (
        'system', 'the system', 'agent', 'an agent', 'staff', 'a staff member',
        'invoice agent', 'lender questionnaire agent', 'board report agent',
        'close agent'
      )
    )
  )
);
"""
FOLDED_CHECK_REVERSE_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_folded_check;
"""

# Within a company a folded name names one person. Two calls that set one
# name at once are parted here.
NAME_UNIQUE_SQL = """
CREATE UNIQUE INDEX staff_user_company_name_folded_uniq
  ON staff_user (company_id, name_folded)
  WHERE name_folded IS NOT NULL;
"""
NAME_UNIQUE_REVERSE_SQL = """
DROP INDEX staff_user_company_name_folded_uniq;
"""


class Migration(migrations.Migration):
    dependencies = (("accounts", "0002_staff_emails_taken"),)

    operations = (
        migrations.AddField(
            model_name="staffuser",
            name="name",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="staffuser",
            name="name_folded",
            field=models.TextField(null=True),
        ),
        migrations.RunSQL(sql=NAME_CHECK_SQL, reverse_sql=NAME_CHECK_REVERSE_SQL),
        migrations.RunSQL(sql=FOLDED_CHECK_SQL, reverse_sql=FOLDED_CHECK_REVERSE_SQL),
        migrations.RunSQL(sql=NAME_UNIQUE_SQL, reverse_sql=NAME_UNIQUE_REVERSE_SQL),
    )
