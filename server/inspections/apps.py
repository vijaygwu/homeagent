"""App configuration for the inspections."""

from importlib import import_module

from django.apps import AppConfig


class InspectionsConfig(AppConfig):
    name = "inspections"

    def ready(self) -> None:
        # Importing the commands package registers the app's seven commands.
        import_module("inspections.commands")
