"""Fixtures shared by the tests of who checked and what was sent."""

import pytest

from actions.tests.world import ROLES, World, build_world
from conftest import ApiClient, TwoCompanies


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}
