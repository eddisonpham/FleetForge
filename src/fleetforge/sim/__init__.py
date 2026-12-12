"""Simulator facade (docs/03 layer 8)."""

from fleetforge.native.bridge import available as native_available
from fleetforge.native.bridge import ready as native_ready
from fleetforge.sim.simulator import Simulator, StepResult

__all__ = ["Simulator", "StepResult", "native_available", "native_ready"]
