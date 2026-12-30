"""Motion control with the communication-loss stop."""

import time
from collections.abc import Callable

from crawlrover.protocol import DriveCommand, RoverStatus
from crawlrover.rover.drive import Drive

LINK_TIMEOUT_S = 0.5


class MotionController:
    """Stops the drive unless drive commands keep arriving.

    The operator interface repeats its command while a control is held. If the
    network drops or the interface crashes, the commands cease and the rover stops.
    """

    def __init__(
        self,
        drive: Drive,
        timeout_s: float = LINK_TIMEOUT_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._drive = drive
        self._timeout_s = timeout_s
        self._clock = clock
        self._last_command_at: float | None = None
        self.stop()

    def command(self, command: DriveCommand) -> None:
        self._drive.set_motion(command)
        self._motion = command
        self._last_command_at = self._clock()

    def stop(self) -> None:
        self._drive.stop()
        self._motion = DriveCommand(speed_mps=0, turn_radps=0)

    def check_link(self) -> None:
        """Call often. Stops the drive once the link has gone quiet."""
        if not self._link_ok():
            self.stop()

    def status(self) -> RoverStatus:
        return RoverStatus(**self._motion.model_dump(), link_ok=self._link_ok())

    def _link_ok(self) -> bool:
        return (
            self._last_command_at is not None
            and self._clock() - self._last_command_at < self._timeout_s
        )
