"""manage.py create_staff: add a staff user to an existing company."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.bootstrap import BootstrapError, create_staff, read_password
from accounts.models import STAFF_ROLES


class Command(BaseCommand):
    help = (
        "Add a staff user to a company. The password comes from "
        "HA_STAFF_PASSWORD or a prompt. Prints the user id."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument("--role", choices=STAFF_ROLES, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        password = read_password()
        try:
            with transaction.atomic():
                user_id = create_staff(
                    options["company"], options["email"], options["role"], password
                )
        except BootstrapError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(str(user_id))
