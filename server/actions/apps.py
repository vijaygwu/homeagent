"""App configuration for the action layer."""

from importlib import import_module

from django.apps import AppConfig


class ActionsConfig(AppConfig):
    name = "actions"

    def ready(self) -> None:
        # Importing the commands package registers every command.
        import_module("actions.commands")
