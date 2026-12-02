"""App configuration for owners' emails and their replies."""

from importlib import import_module

from django.apps import AppConfig


class CorrespondenceConfig(AppConfig):
    name = "correspondence"

    def ready(self) -> None:
        # Importing the commands package registers the app's three commands.
        import_module("correspondence.commands")
