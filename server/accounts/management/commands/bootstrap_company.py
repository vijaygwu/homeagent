"""manage.py bootstrap_company: create a management company and its first admin."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.bootstrap import BootstrapError, create_company, read_password


class Command(BaseCommand):
    help = (
        "Create a management company and its first admin. The password comes "
        "from HA_STAFF_PASSWORD or a prompt. Prints the company id."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--name", required=True)
        parser.add_argument("--admin-email", required=True)
        parser.add_argument("--company-id", type=UUID, default=None)

    def handle(self, *args: Any, **options: Any) -> None:
        password = read_password()
        try:
            with transaction.atomic():
                company_id, _ = create_company(
                    options["name"],
                    options["admin_email"],
                    password,
                    company_id=options["company_id"],
                )
        except BootstrapError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(str(company_id))
