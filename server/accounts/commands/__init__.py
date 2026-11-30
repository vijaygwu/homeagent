"""The staff's commands. Importing this package registers the one."""

from importlib import import_module

for _module in ("set_staff_name",):
    import_module(f"{__name__}.{_module}")
