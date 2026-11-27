"""The board packet's commands. Importing this package registers the one."""

from importlib import import_module

for _module in ("make_board_packet",):
    import_module(f"{__name__}.{_module}")
