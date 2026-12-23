"""App configuration for the reserve fund planner."""

from importlib import import_module

from django.apps import AppConfig


class ReservesConfig(AppConfig):
    name = "reserves"

    def ready(self) -> None:
        # Importing the commands package registers the planner's command.
        import_module("reserves.commands")
