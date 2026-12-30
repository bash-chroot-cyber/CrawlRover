"""Chassis drivers. Each supported chassis implements `Drive`."""

from typing import Protocol

from crawlrover.protocol import DriveCommand


class Drive(Protocol):
    def set_motion(self, command: DriveCommand) -> None: ...

    def stop(self) -> None: ...


class SimulatedDrive:
    """Remembers the last motion instead of moving motors."""

    def __init__(self) -> None:
        self.stop()

    def set_motion(self, command: DriveCommand) -> None:
        self.motion = command

    def stop(self) -> None:
        self.motion = DriveCommand(speed_mps=0, turn_radps=0)
