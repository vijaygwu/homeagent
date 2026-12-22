"""The company the tests of an association's rule sheet share."""

import pytest

from actions.tests.world import World, build_world
from conftest import TwoCompanies


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)
