"""Arm control: limits, poses, collision checks and the hold rule.

Dimensions are millimetres from docs/arm-design.html. Several are estimates, so measure
the real arm and update them before connecting servos.
"""

import math
import time
from collections.abc import Callable
from typing import Protocol

from crawlrover.protocol import ArmAngles, ArmJog, ArmStatus, PoseName

SPEED_DPS = 15.0
COMMAND_TIMEOUT_S = 0.5
MAX_STEP_S = 0.1  # A late update must not turn into one large jump.

SHOULDER_HEIGHT = 285
UPPER_ARM, FOREARM, HEAD = 192, 144, 60
UPPER_RADIUS, FOREARM_RADIUS, HEAD_RADIUS, ELBOW_RADIUS = 24, 14, 25, 37
DECK_HEIGHT, DECK_HALF_LENGTH = 147, 241
COMPUTER_TOP, COMPUTER_BACK, COMPUTER_FRONT = 222, -232, -120
COLUMN_HALF_WIDTH, COLUMN_TOP, SHOULDER_RADIUS = 45, 244, 37
SIDEWAYS_CLEARANCE = 225  # Above the side tabs (195) and the computer (222).
FACING_FORWARD_DEG = 10

POSES: dict[PoseName, ArmAngles] = {
    "folded": ArmAngles(base=0, shoulder=180, elbow=-145, wrist=-35, pan=0),
    "forward": ArmAngles(base=0, shoulder=55, elbow=-70, wrist=15, pan=0),
    "look_up": ArmAngles(base=0, shoulder=150, elbow=-130, wrist=70, pan=0),
    "look_down": ArmAngles(base=0, shoulder=35, elbow=-95, wrist=0, pan=0),
}


class Arm(Protocol):
    def set_angles(self, angles: ArmAngles) -> None: ...


class SimulatedArm:
    """Remembers its position instead of moving servos."""

    def __init__(self) -> None:
        self.angles = POSES["folded"]

    def set_angles(self, angles: ArmAngles) -> None:
        self.angles = angles


def is_clear(angles: ArmAngles) -> bool:
    """Whether the arm misses the rover and the ground. It cannot know about pipes or joists."""
    x, y, direction = 0.0, float(SHOULDER_HEIGHT), 0.0
    shapes: list[tuple[float, float, float]] = []
    for length, radius, turn in (
        (UPPER_ARM, UPPER_RADIUS, angles.shoulder),
        (FOREARM, FOREARM_RADIUS, angles.elbow),
        (HEAD, HEAD_RADIUS, angles.wrist),
    ):
        direction += math.radians(turn)
        dx, dy = length * math.cos(direction), length * math.sin(direction)
        shapes += [(x + dx * i / 20, y + dy * i / 20, radius) for i in range(21)]
        x, y = x + dx, y + dy
        if length == UPPER_ARM:
            shapes.append((x, y, ELBOW_RADIUS))

    # The forearm and camera must also miss the arm's own base and shoulder gearbox.
    beyond_elbow = shapes[22:]
    if any(
        math.hypot(x, y - SHOULDER_HEIGHT) < SHOULDER_RADIUS + radius
        or (abs(x) < COLUMN_HALF_WIDTH + radius and y - radius < COLUMN_TOP)
        for x, y, radius in beyond_elbow
    ):
        return False

    if abs(angles.base) > FACING_FORWARD_DEG:
        return all(y - radius >= SIDEWAYS_CLEARANCE for _, y, radius in shapes)
    return not any(
        y - radius < 0
        or (abs(x) - radius < DECK_HALF_LENGTH and y - radius < DECK_HEIGHT)
        or (COMPUTER_BACK - radius < x < COMPUTER_FRONT + radius and y - radius < COMPUTER_TOP)
        for x, y, radius in shapes
    )


class ArmController:
    """Moves slowly toward a target and holds position when commands stop.

    Holding means the servos keep their last angles. Cutting their signal or power
    could drop the arm.
    """

    def __init__(self, arm: Arm, clock: Callable[[], float] = time.monotonic) -> None:
        self._arm = arm
        self._clock = clock
        # Servos report no position, so the arm must be folded by hand before start-up.
        self._angles = self._target = POSES["folded"]
        self._updated_at = self._commanded_at = clock()
        self._blocked = False
        arm.set_angles(self._angles)

    @property
    def folded(self) -> bool:
        return self._angles == POSES["folded"]

    def move_to(self, pose: PoseName) -> None:
        self._command(POSES[pose])

    def jog(self, jog: ArmJog) -> None:
        limits = ArmAngles.model_json_schema()["properties"][jog.joint]
        limit = limits["maximum" if jog.direction > 0 else "minimum"]
        self._command(self._angles.model_copy(update={jog.joint: float(limit)}))

    def hold(self) -> None:
        self._target = self._angles

    def update(self) -> None:
        """Call often. Takes one small step, or holds if commands have stopped."""
        now = self._clock()
        step = SPEED_DPS * min(now - self._updated_at, MAX_STEP_S)
        self._updated_at = now
        if now - self._commanded_at >= COMMAND_TIMEOUT_S:
            self.hold()
        if self._target == self._angles:
            return
        target = self._target.model_dump()
        following = ArmAngles(
            **{
                joint: angle + max(-step, min(step, target[joint] - angle))
                for joint, angle in self._angles.model_dump().items()
            }
        )
        if not is_clear(following):
            self._blocked = True
            self.hold()
            return
        self._arm.set_angles(following)
        self._angles = following

    def status(self) -> ArmStatus:
        return ArmStatus(
            angles=self._angles,
            moving=self._target != self._angles,
            folded=self.folded,
            blocked=self._blocked,
        )

    def _command(self, target: ArmAngles) -> None:
        self._target = target
        self._commanded_at = self._clock()
        self._blocked = False
