#!/bin/sh
# The owners' emails check (docs/specs/m4-2-1-owner-emails.md, "What
# `make check` and the demo run"). Runs on the host, like the Makefile,
# after the browser file of the agent that reads the photographs and
# before this piece's own browser file, on the full world that
# scripts/check_full_world.sh loaded and whose documents
# scripts/check_documents.sh recorded, and stops at the first failing
# command. It calls no model and needs no API key. It needs no books and
# gives none.
#
# It stands after the browser files under web/e2e/, the close desk's own
# and the Inspection agent's own, which hold what waits: they meet a
# company with no owner's email, and no count of theirs moves. This
# piece's own browser file, web/e2e-owner-emails/owner-emails.spec.ts,
# runs directly after this script, alone, on the twelve emails it leaves
# for a person. The inbox's own browser file stays the last browser file,
# with scripts/check_return_by.sh after it, and opens no owner's email.
#
# The first command writes the world's owners' emails beside the world:
# seventeen emails that owners and residents of the made-up company are
# said to have written, four replies of the company and the one email it
# set aside; it exits 1 unless the file has the hash pinned in the code.
# The second records every line through the action layer: an email as the
# system actor, and a reply and the setting aside as the staff member the
# line names, each reply with the letter that is written from the cited
# section as the documents are recorded. The third checks that the
# database holds exactly the rows of the file, each stored letter the one
# the file's parts give, and no row more. Then the load is run again,
# which must execute no command: the seventeen emails are replays and
# nothing is sent for the five other lines; and the check with it, which
# fails unless that load's report says it executed nothing. The last
# command reads in the database, by the one rule of an email's status
# (server/correspondence/status.py), that the company holds 17 emails: 4
# replied, 1 set aside and 12 not finished. The first two commands are
# the 70th and 71st steps of the demo a hosted copy shows (`DEMO_STEPS` of
# server/world/demo.py), and scripts/check_prod.sh reads the same four
# counts there.
#
# protects=the world's owners' emails are the pinned ones and are in the
# database exactly as written, once, each reply and the setting aside by
# the staff member its line names, and twelve emails are left for a
# person;
# fails_when=the file's hash differs, a line is refused or passed over, a
# row is missing, altered or one too many, a stored letter is not the one
# the file's parts give, the second load executes a command, or the
# company holds another number of emails than 17, of emails replied to
# than 4, of emails set aside than 1 or of emails not finished than 12;
# no_claim=seed 1; the emails and the replies are made up, written for
# this project; nothing here calls a model and nothing is sent to anyone;
# the check is for a copy no person has used, and fails by design once a
# person has replied to an email, set one aside or added one: what a load
# does on such a copy is server/world/tests/test_owner_mail_copies.py's
# and server/world/tests/test_owner_emails_demo.py's, at the small scale;
# what the pages show of the emails is the browser file's, which runs
# next.
set -eu
cd "$(dirname "$0")/.."

WORLD=/repo/var/world/seed-1-full

make owner-emails SEED=1 SCALE=full
make load-owner-emails SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_owner_emails --dir "$WORLD"
make load-owner-emails SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_owner_emails --dir "$WORLD" --expect-replay
docker compose run --rm -T server uv run manage.py shell -c "
import json
from uuid import UUID
from django.db import transaction
from correspondence.models import OwnerEmail
from correspondence.status import owner_emails_not_finished, owner_emails_with_status
from tenancy.context import set_company
ids = json.load(open('$WORLD/id-map.json'))
with transaction.atomic():
    set_company(UUID(ids['company']))
    found = {
        'emails': OwnerEmail.objects.count(),
        'replied': OwnerEmail.objects.filter(owner_emails_with_status('replied')).count(),
        'set aside': OwnerEmail.objects.filter(owner_emails_with_status('set_aside')).count(),
        'not finished': OwnerEmail.objects.filter(owner_emails_not_finished()).count(),
    }
wanted = {'emails': 17, 'replied': 4, 'set aside': 1, 'not finished': 12}
assert found == wanted, found
print('the company holds 17 emails of owners: 4 replied, 1 set aside and 12 not finished')
"
