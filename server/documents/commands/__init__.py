"""The documents' commands. Importing this package registers the one there is."""

from importlib import import_module

for _module in ("record_document",):
    import_module(f"{__name__}.{_module}")
