"""The action layer: every change to data is a typed, permissioned, audited
command, and `actions.execute` is the only way to run one.

`execute` and `record_rejected` are defined in actions/execute.py. That
module needs the models, which cannot be imported while Django is still
loading apps, so ActionsConfig.ready() binds the two names here once the
apps are loaded. From then on `actions.execute(...)`, `from actions import
execute` and `from actions.execute import execute` are the same function.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from actions.execute import execute as execute
    from actions.execute import record_rejected as record_rejected
