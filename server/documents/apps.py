"""App configuration for the governing documents."""

from importlib import import_module

from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    name = "documents"

    def ready(self) -> None:
        # Importing the commands package registers the app's one command.
        import_module("documents.commands")
