"""App configuration for the management company and its staff."""

from importlib import import_module

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self) -> None:
        # Importing the commands package registers the staff's command.
        import_module("accounts.commands")
