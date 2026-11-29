"""App configuration for the vendors' records."""

from importlib import import_module

from django.apps import AppConfig


class VendorsConfig(AppConfig):
    name = "vendors"

    def ready(self) -> None:
        # Importing the commands package registers the app's three commands.
        import_module("vendors.commands")
