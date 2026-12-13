"""Post allocation: one post per robot, no post for the spare crew (docs/08 section 2.1)."""

from __future__ import annotations

import pytest

from fleetforge.controllers.allocation import (
    SUPPLY,
    TAKE,
    post_for,
    post_of,
    roster,
    stations,
)
from fleetforge.controllers.base import static_map_for
from fleetforge.scenario.layouts import DEFAULT_LAYOUT
from fleetforge.scenario.plants import PLANT_LAYOUTS

LAYOUTS = (DEFAULT_LAYOUT, *PLANT_LAYOUTS.values())


@pytest.mark.parametrize("layout", LAYOUTS, ids=lambda layout: layout.id)
def test_posts_cover_every_lane_and_every_staging_pick(layout) -> None:
    """Each supply lane and each staging pickup cell is a real post."""
    static = static_map_for(layout)
    pool = stations(static)
    supply = [post for post in pool if post.kind == SUPPLY]
    assert len(supply) == len(static.supply)
    assert {post.pickup for post in supply} <= set(static.pickups)
    assert [post.pickup for post in pool if post.kind == TAKE] == list(static.staging)
    assert len({post.drop for post in pool if post.kind == SUPPLY}) == len(supply)


@pytest.mark.parametrize("layout", LAYOUTS, ids=lambda layout: layout.id)
def test_takeaway_posts_use_their_own_pad(layout) -> None:
    """Two takers never queue for one pad; the pads are handed out round robin."""
    static = static_map_for(layout)
    pads = [post.drop for post in stations(static) if post.kind == TAKE]
    assert len(set(pads)) == len(pads)
    assert set(pads) <= set(static.pads)


def test_post_of_stops_at_the_post_count() -> None:
    """A robot above the post count owns nothing, so it cannot squat a station."""
    assert post_of(0, 3) == 0
    assert post_of(2, 3) == 2
    assert post_of(3, 3) is None
    assert post_of(0, 0) is None


def test_roster_gives_every_post_to_one_agent_near_it() -> None:
    """The roster is a one-to-one match, and each robot gets the closest post left."""
    static = static_map_for(PLANT_LAYOUTS["plant_hub"])
    pool = stations(static)
    assigned = roster(static)
    assert len(set(assigned.values())) == len(assigned) == len(pool)
    assert all(post in pool for post in assigned.values())
    for index in range(len(pool)):
        assert post_for(static, index) == assigned[index]
    assert post_for(static, len(pool)) is None


def test_roster_is_the_same_every_time() -> None:
    static = static_map_for(PLANT_LAYOUTS["plant_express"])
    assert roster(static) == roster(static)


@pytest.mark.parametrize("layout", PLANT_LAYOUTS.values(), ids=lambda layout: layout.id)
def test_a_plant_has_a_post_for_nearly_its_whole_crew(layout) -> None:
    """The plants are built so that at most two robots of a crew have no station to work."""
    posts = len(stations(static_map_for(layout)))
    assert posts >= len(layout.amr_starts) - 2
    assert posts >= 2


@pytest.mark.parametrize("layout", PLANT_LAYOUTS.values(), ids=lambda layout: layout.id)
def test_every_post_cell_is_reachable(layout) -> None:
    """A post a robot can never stand on is not a post."""
    static = static_map_for(layout)
    for post in stations(static):
        assert static.fields[post.pickup], f"{post.pickup} is unreachable on {layout.id}"
        assert static.fields[post.drop], f"{post.drop} is unreachable on {layout.id}"
