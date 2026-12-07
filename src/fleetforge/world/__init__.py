"""World layer: plain state, canonical form, hash, snapshot and invariants (docs/03 layer 4)."""

from fleetforge.world.build import build_initial_world, empty_world
from fleetforge.world.canonical import (
    canonical_json,
    canonical_state,
    chain_next,
    chain_start,
    state_bytes,
    state_hash,
)
from fleetforge.world.events import Event
from fleetforge.world.invariants import assert_invariants, check_invariants, container_of
from fleetforge.world.privileged import VECTOR_LENGTH, privileged_vector
from fleetforge.world.snapshot import restore_world, snapshot_world
from fleetforge.world.state import Amr, Belt, Box, Claw, Counters, Overlays, World

__all__ = [
    "Amr",
    "Belt",
    "Box",
    "Claw",
    "Counters",
    "Event",
    "Overlays",
    "VECTOR_LENGTH",
    "World",
    "assert_invariants",
    "build_initial_world",
    "canonical_json",
    "canonical_state",
    "chain_next",
    "chain_start",
    "check_invariants",
    "container_of",
    "empty_world",
    "privileged_vector",
    "restore_world",
    "snapshot_world",
    "state_bytes",
    "state_hash",
]
