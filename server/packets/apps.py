"""App configuration for the board packet."""

from importlib import import_module

from django.apps import AppConfig


class PacketsConfig(AppConfig):
    name = "packets"

    def ready(self) -> None:
        # Importing the commands package registers the packet's command.
        import_module("packets.commands")
