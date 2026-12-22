"""Fixtures shared by the tests of owners' questions."""

import pytest

from actions.tests.world import World, build_world
from assistant.tests.support import Asker, new_asker
from conftest import TwoCompanies


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def asker(world: World) -> Asker:
    """An owner of one home of A, signed in to the portal."""
    return new_asker(world)
