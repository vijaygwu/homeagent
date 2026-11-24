"""App configuration for the action layer."""

import sys
from importlib import import_module

from django.apps import AppConfig


class ActionsConfig(AppConfig):
    name = "actions"

    def ready(self) -> None:
        # Importing the commands package registers every command.
        import_module("actions.commands")
        from actions.execute import execute, record_rejected

        # Importing actions.execute bound that name on the package to the
        # module. Rebind it to the function, which is what callers mean by
        # `actions.execute`. Later imports find the module in sys.modules and
        # leave this binding alone.
        package = sys.modules["actions"]
        vars(package).update(execute=execute, record_rejected=record_rejected)
