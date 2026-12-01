"""Fixtures shared by the tests of the inspections."""

import pytest
from pytest_django.fixtures import Settings

from actions.tests.world import ROLES, World, build_world
from conftest import ApiClient, TwoCompanies


@pytest.fixture(autouse=True)
def uploads_on(settings: Settings) -> None:
    """Every test of this folder runs on a copy that takes in a photograph
    from a person, whatever the environment says: a test that wants a
    copy that does not, sets it so itself."""
    settings.PHOTOGRAPH_UPLOADS = True


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}
