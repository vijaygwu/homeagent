"""App configuration for the product agents."""

from importlib import import_module

from django.apps import AppConfig


class AgentsConfig(AppConfig):
    name = "agents"

    def ready(self) -> None:
        # Importing the commands package registers the agents' commands.
        import_module("agents.commands")
