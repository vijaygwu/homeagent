"""App configuration for the owner portal."""

from importlib import import_module

from django.apps import AppConfig


class PortalConfig(AppConfig):
    name = "portal"

    def ready(self) -> None:
        # Importing the commands package registers the portal's commands.
        import_module("portal.commands")
