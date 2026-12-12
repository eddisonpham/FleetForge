"""Event target index space, derived from the layout (docs/06 section 3, decision D-037).

A plant with ``n`` conveyor lines and ``m`` AMRs numbers its event targets:

===================  ==================  =========================
target               index               name
===================  ==================  =========================
conveyor line ``i``  ``i``               ``belt_a``/``belt_b`` (n = 2), else ``belt_i``
claw                 ``n``               ``claw``
AMR ``j``            ``n + 1 + j``       ``amr_j``
demand               ``n + 1 + m``       ``demand``
sensor               ``n + 2 + m``       ``sensor``
===================  ==================  =========================

With two lines and two AMRs this is exactly 0..6, so the default layout and every recorded
episode keep their indices. A layout with four lines and six AMRs spans 0..12, and any line
can be faulted.
"""

from __future__ import annotations

from dataclasses import dataclass

from fleetforge.errors import FleetForgeError


class UnknownTarget(FleetForgeError):
    """A target name or index does not exist in this layout's target space."""


DEFAULT_BELT_COUNT = 2
CONVEYOR_TYPES = (0, 1)
CLAW_TYPES = (2, 3)
AMR_TYPE = 4
DEMAND_TYPE = 5
SENSOR_TYPE = 6


@dataclass(frozen=True, slots=True)
class TargetSpace:
    """The event target space of one layout."""

    belt_count: int = DEFAULT_BELT_COUNT
    amr_count: int = 2

    def __post_init__(self) -> None:
        if self.belt_count < 1:
            raise UnknownTarget(f"belt_count must be at least 1, got {self.belt_count}")
        if self.amr_count < 1:
            raise UnknownTarget(f"amr_count must be at least 1, got {self.amr_count}")

    @property
    def size(self) -> int:
        """Number of distinct targets in this space."""
        return self.belt_count + self.amr_count + 3

    @property
    def claw(self) -> int:
        return self.belt_count

    @property
    def demand(self) -> int:
        return self.belt_count + 1 + self.amr_count

    @property
    def sensor(self) -> int:
        return self.belt_count + 2 + self.amr_count

    def amr_target(self, amr: int) -> int:
        """Index of AMR ``amr``, or ``UnknownTarget``."""
        if not 0 <= amr < self.amr_count:
            raise UnknownTarget(f"amr_{amr} is not in this layout's space")
        return self.belt_count + 1 + amr

    def line_names(self) -> tuple[str, ...]:
        """Names of the conveyor lines: belt_a/belt_b for two lines, else belt_0..belt_n-1."""
        if self.belt_count == 2:
            return ("belt_a", "belt_b")
        return tuple(f"belt_{line}" for line in range(self.belt_count))

    def name(self, target: int) -> str:
        """Name of a target index in this space."""
        if not 0 <= target < self.size:
            raise UnknownTarget(f"target index {target} is not in this layout's space")
        if target < self.belt_count:
            return self.line_names()[target]
        if target == self.claw:
            return "claw"
        if target < self.demand:
            return f"amr_{target - self.belt_count - 1}"
        if target == self.demand:
            return "demand"
        return "sensor"

    def index(self, name: str) -> int:
        """Index of a target name, or ``UnknownTarget``.

        ``belt_a`` is line 0 and ``belt_b`` is the last line, so a scenario written for a
        two-line floor still loads on a longer chain. ``belt_i`` addresses line ``i``.
        """
        if name == "belt_a":
            return 0
        if name == "belt_b":
            return self.belt_count - 1
        if name.startswith("belt_"):
            suffix = name[len("belt_") :]
            if not suffix.isdigit():
                raise UnknownTarget(name)
            line = int(suffix)
            if line >= self.belt_count:
                raise UnknownTarget(f"{name} is not in this layout's space")
            return line
        if name == "claw":
            return self.claw
        if name.startswith("amr_"):
            suffix = name[len("amr_") :]
            if not suffix.isdigit():
                raise UnknownTarget(name)
            return self.amr_target(int(suffix))
        if name == "demand":
            return self.demand
        if name == "sensor":
            return self.sensor
        raise UnknownTarget(name)

    def line_of(self, target: int) -> int | None:
        """The conveyor line a target index addresses, or None."""
        return target if 0 <= target < self.belt_count else None

    def eligible(self, type_index: int) -> tuple[int, ...]:
        """Targets a generated event of this type may pick (docs/06 section 4)."""
        if type_index in CONVEYOR_TYPES:
            return tuple(range(self.belt_count))
        if type_index in CLAW_TYPES:
            return (self.claw,)
        if type_index == AMR_TYPE:
            return tuple(self.belt_count + 1 + amr for amr in range(self.amr_count))
        if type_index == DEMAND_TYPE:
            return (self.demand,)
        if type_index == SENSOR_TYPE:
            return (self.sensor,)
        raise UnknownTarget(f"unknown event type index {type_index}")

    def roots(self, target: int) -> tuple[int, ...]:
        """Root stages of a target (docs/06 section 7)."""
        if self.line_of(target) is not None:
            return (1,)
        if target == self.claw:
            return (2,)
        if target < self.demand:
            return (0, 3)
        if target == self.demand:
            return (0,)
        return ()


DEFAULT_SPACE = TargetSpace()


def is_line(target: int, space: TargetSpace) -> bool:
    """True when the target index addresses a conveyor line."""
    return space.line_of(target) is not None


__all__ = [
    "AMR_TYPE",
    "CLAW_TYPES",
    "CONVEYOR_TYPES",
    "DEFAULT_BELT_COUNT",
    "DEFAULT_SPACE",
    "DEMAND_TYPE",
    "SENSOR_TYPE",
    "TargetSpace",
    "UnknownTarget",
    "is_line",
]
