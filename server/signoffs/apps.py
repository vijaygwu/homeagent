"""App configuration for the records of who checked and what was sent."""

from importlib import import_module

from django.apps import AppConfig


class SignoffsConfig(AppConfig):
    name = "signoffs"

    def ready(self) -> None:
        # Importing the commands package registers the app's four commands.
        import_module("signoffs.commands")
