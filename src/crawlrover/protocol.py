"""Messages exchanged between the hub and the rover. SI units throughout."""

from pydantic import BaseModel, Field

MAX_SPEED_MPS = 2.2  # Design constraint: no faster than 5 mph (2.235 m/s).
MAX_TURN_RADPS = 3.0  # Provisional; tune on the real chassis.


class DriveCommand(BaseModel):
    """Forward speed (negative reverses) and turn rate (positive is left)."""

    speed_mps: float = Field(ge=-MAX_SPEED_MPS, le=MAX_SPEED_MPS, allow_inf_nan=False)
    turn_radps: float = Field(ge=-MAX_TURN_RADPS, le=MAX_TURN_RADPS, allow_inf_nan=False)


class RoverStatus(BaseModel):
    speed_mps: float
    turn_radps: float
    link_ok: bool  # False when no drive command has arrived recently.
