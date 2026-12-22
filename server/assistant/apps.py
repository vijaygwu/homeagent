"""App configuration for owners' questions."""

from importlib import import_module

from django.apps import AppConfig


class AssistantConfig(AppConfig):
    name = "assistant"

    def ready(self) -> None:
        # Importing the commands package registers the app's three commands.
        import_module("assistant.commands")
