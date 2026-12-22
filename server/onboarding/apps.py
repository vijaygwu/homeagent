"""App configuration for onboarding an association from its documents."""

from importlib import import_module

from django.apps import AppConfig


class OnboardingConfig(AppConfig):
    name = "onboarding"

    def ready(self) -> None:
        # Importing the commands package registers the app's three commands.
        import_module("onboarding.commands")
