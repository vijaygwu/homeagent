"""Fixtures shared by the ledger tests."""

import pytest

from actions.tests.world import World, build_world
from conftest import TwoCompanies
from ledger.tests.books import Books, books_of


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def books(world: World) -> Books:
    """The ledger the fixture set up on company A's first association: the
    twelve periods of 2025, all open, with three entries dated in January."""
    return books_of(world.association_id)
