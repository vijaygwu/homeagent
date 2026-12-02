"""App configuration for the vendor's portal."""

from importlib import import_module

from django.apps import AppConfig


class VendorPortalConfig(AppConfig):
    name = "vendorportal"

    def ready(self) -> None:
        # Importing the commands package registers the app's commands.
        import_module("vendorportal.commands")
