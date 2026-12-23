"""manage.py try_real_documents: the one trial of the architectural request
agent on a few real declarations
(docs/plans/2026-12-22-arc-on-real-declarations.md).

Everything is read from and written to one folder under var/, which git
ignores. It asks no database. `--lock` is run once, after a person has written
the key. Then the run is made once.

    associations/<number>/<document>.txt   five numbered folders
    requests.jsonl    eight made-up requests for each association
    key.json          the right answers, written by a person
    key.lock          written by --lock
    runs.jsonl, results-<run>.jsonl, report.md    written by a run

**A document** is UTF-8 text. First its kind (declaration, bylaws, rules,
insurance_summary, reserve_study or amendment), title and date, and for an
amendment the file it amends. Then its sections: a line `== number heading`
and the section's text below it. A number is letters, digits and dots. The
limits are the product's: 200 sections, and 20,000 characters in each.

    kind: declaration
    title: Declaration of Example Commons
    date: 1988-04-01

    == 7.2 Time to decide
    The Committee shall decide a request within thirty (30) days.

    == 7.3 Upkeep of roofs
    Each Owner shall maintain the roof of the Owner's home.

An amendment, in a second file. Its section takes the place of the
declaration's section of the same number, whole. One with another number
stands beside it, and the old one stays in force.

    kind: amendment
    title: First Amendment
    date: 1997-06-15
    amends: declaration.txt

    == 7.2 Time to decide
    The Committee shall decide a request within forty-five (45) days.

**requests.jsonl**, one line for each request. `subject` is one of fence,
roof, paint, solar, planting, door, addition and shed:

    {"id": "r-01", "association": "1", "subject": "fence",
     "text": "A cedar fence, please.", "sent_on": "2026-12-01"}

**key.json**. Each answer may carry `section`, one number or several with
commas, and `note`. `time_to_decide` is a plain number of days, "no fixed
number of days" (business days and months are that), "none stated" or
"unclear". `silence` is approved, denied, "not stated" or unclear. `handed_in`
is a list of plans, drawings, samples, colors and materials, or "not stated"
or unclear, under a subject, or under `all` for each subject that has none of
its own. `upkeep` is association, owner, shared, "not stated" or unclear.

    {"written_by": "the founder",
     "associations": {"1": {
       "time_to_decide": {"answer": 45, "section": "7.2"},
       "silence": {"answer": "not stated"},
       "handed_in": {"all": {"answer": ["plans", "colors"], "section": "7.1"},
                     "planting": {"answer": "not stated"}},
       "upkeep": {"roof": {"answer": "owner", "section": "7.3"},
                  "fence": {"answer": "unclear"},
                  "landscaping": {"answer": "association"},
                  "doors": {"answer": "not stated"}}}}}
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.model import ModelError
from agents.owner_reply import in_force
from agents.real_documents import TrialError, write_lock
from agents.real_documents_run import run_trial
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Run the architectural request agent once on the real declarations in a "
        "git-ignored folder, and write a report into that folder. It calls the "
        "model and spends money, at most 12 dollars. --lock, before it, locks "
        "the key a person wrote."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        what = parser.add_mutually_exclusive_group(required=True)
        what.add_argument("--lock", action="store_true")
        what.add_argument("--max-usd")
        parser.add_argument("--again-after-technical-stop", metavar="REASON")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            if options["lock"]:
                self._lock(options["dir"])
                return
            ended = run_trial(
                options["dir"],
                options["max_usd"],
                options["again_after_technical_stop"],
                self.stdout.write,
            )
        except (TrialError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        except Exception as exc:  # noqa: BLE001
            # An error's own message can hold a word of a document.
            raise CommandError(f"the command broke: {type(exc).__name__}") from None
        if not ended:
            raise CommandError("the run did not reach its end")

    def _lock(self, folder: Path) -> None:
        trial = write_lock(folder)
        for association, documents in trial.documents.items():
            sections = sum(len(in_force(document)) for document in documents)
            self.stdout.write(
                f"association {association}: {len(documents)} documents, "
                f"{sections} sections in force"
            )
        self.stdout.write("locked")
