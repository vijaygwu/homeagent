"""Test support: the system actor, for the shared fixture.

`server/conftest.py` approves each test company's bill as the system actor,
and a system actor may be built only by the loader, the replay and files in
a tests folder (`test_system_actor_is_built_only_by_the_loader_and_tests`).
The shared fixture is not in one, so it gets the actor from here. This
module imports nothing from `conftest`, which imports it.

Not a test module.
"""

from uuid import UUID

from actions.actor import Actor


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company."""
    return Actor.system(company_id)
