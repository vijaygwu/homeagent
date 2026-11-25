"""App configuration for the ledger."""

from importlib import import_module

from django.apps import AppConfig


class LedgerConfig(AppConfig):
    name = "ledger"

    def ready(self) -> None:
        # Importing the commands package registers the ledger's commands.
        import_module("ledger.commands")
