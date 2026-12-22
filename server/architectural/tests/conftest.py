"""Fixtures shared by the tests of architectural requests."""

import pytest

from actions.tests.world import World, build_world
from architectural import api as architectural_api
from architectural.tests.support import Asker, new_asker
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


@pytest.fixture(autouse=True)
def nothing_reads_a_request(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request sent through the endpoint stays as it was sent, with nothing
    read for it, as one does whose reading failed: most tests here begin from
    such a request, and say themselves what is read of it. The settings are
    not touched. A test that is about the stand-in's reading asks for
    `the_stand_in_reads`, and meets the endpoint as it is."""
    if "the_stand_in_reads" not in request.fixturenames:
        monkeypatch.setattr(architectural_api, "read_at_once", lambda *sent: None)


@pytest.fixture
def the_stand_in_reads() -> None:
    """The endpoint as it is, with the setting as it is where it is unset:
    the stand-in reads a request in the request that stores it."""
