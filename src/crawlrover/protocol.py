"""Messages exchanged between the hub and the rover. SI units throughout."""

from typing import Literal

from pydantic import BaseModel, Field

MAX_SPEED_MPS = 2.2  # Design constraint: no faster than 5 mph (2.235 m/s).
ARM_OUT_MAX_SPEED_MPS = 0.3  # Limit while the arm is not folded.
MAX_TURN_RADPS = 3.0  # Provisional; tune on the real chassis.


class DriveCommand(BaseModel):
    """Forward speed (negative reverses) and turn rate (positive is left)."""

    speed_mps: float = Field(ge=-MAX_SPEED_MPS, le=MAX_SPEED_MPS, allow_inf_nan=False)
    turn_radps: float = Field(ge=-MAX_TURN_RADPS, le=MAX_TURN_RADPS, allow_inf_nan=False)


class RoverStatus(BaseModel):
    speed_mps: float
    turn_radps: float
    link_ok: bool  # False when no drive command has arrived recently.


Joint = Literal["base", "shoulder", "elbow", "wrist", "pan"]
PoseName = Literal["folded", "forward", "look_up", "look_down"]


class ArmAngles(BaseModel):
    """Joint angles in degrees, as defined in docs/arm-build-guide.md."""

    base: float = Field(ge=-150, le=150, allow_inf_nan=False)
    shoulder: float = Field(ge=-10, le=185, allow_inf_nan=False)
    elbow: float = Field(ge=-150, le=20, allow_inf_nan=False)
    wrist: float = Field(ge=-110, le=110, allow_inf_nan=False)
    pan: float = Field(ge=-90, le=90, allow_inf_nan=False)


class ArmJog(BaseModel):
    joint: Joint
    direction: Literal[-1, 1]


class ArmPose(BaseModel):
    name: PoseName


class ArmStatus(BaseModel):
    angles: ArmAngles  # Commanded, not measured: the servos report nothing back.
    moving: bool
    folded: bool
    blocked: bool  # The last move stopped because it would have hit the rover or ground.
