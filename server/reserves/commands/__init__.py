"""The reserve planner's commands. Importing this package registers the one."""

from importlib import import_module

for _module in ("save_reserve_plan",):
    import_module(f"{__name__}.{_module}")
