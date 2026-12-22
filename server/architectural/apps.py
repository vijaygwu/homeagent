"""App configuration for architectural requests."""

from importlib import import_module

from django.apps import AppConfig


class ArchitecturalConfig(AppConfig):
    name = "architectural"

    def ready(self) -> None:
        # Importing the commands package registers the app's three commands.
        import_module("architectural.commands")
