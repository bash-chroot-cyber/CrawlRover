"""The rover daemon's HTTP API."""

import argparse
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import uvicorn
from fastapi import FastAPI, HTTPException

from crawlrover.protocol import (
    ARM_OUT_MAX_SPEED_MPS,
    ArmJog,
    ArmPose,
    ArmStatus,
    DriveCommand,
    RoverStatus,
)
from crawlrover.rover.arm import Arm, ArmController, SimulatedArm
from crawlrover.rover.controller import MotionController
from crawlrover.rover.drive import Drive, SimulatedDrive

LINK_CHECK_INTERVAL_S = 0.05


def create_app(drive: Drive, arm: Arm) -> FastAPI:
    controller = MotionController(drive)
    arm_controller = ArmController(arm)

    async def watch_link() -> None:
        while True:
            controller.check_link()
            arm_controller.update()
            await asyncio.sleep(LINK_CHECK_INTERVAL_S)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        watcher = asyncio.create_task(watch_link())
        try:
            yield
        finally:
            watcher.cancel()
            with suppress(asyncio.CancelledError):
                await watcher
            controller.stop()

    app = FastAPI(title="crawlrover rover", lifespan=lifespan)

    # Handlers are async so they share one thread with the link watcher.
    @app.get("/status")
    async def status() -> RoverStatus:
        return controller.status()

    @app.post("/drive")
    async def drive_rover(command: DriveCommand) -> RoverStatus:
        if abs(command.speed_mps) > ARM_OUT_MAX_SPEED_MPS and not arm_controller.folded:
            raise HTTPException(409, "Fold the arm before driving faster than 0.3 m/s")
        controller.command(command)
        return controller.status()

    @app.post("/stop")
    async def stop() -> RoverStatus:
        controller.stop()
        return controller.status()

    def check_speed_for_arm() -> None:
        if abs(controller.status().speed_mps) > ARM_OUT_MAX_SPEED_MPS:
            raise HTTPException(409, "Slow down before moving the arm")

    @app.get("/arm/status")
    async def arm_status() -> ArmStatus:
        return arm_controller.status()

    @app.post("/arm/jog")
    async def arm_jog(jog: ArmJog) -> ArmStatus:
        check_speed_for_arm()
        arm_controller.jog(jog)
        return arm_controller.status()

    @app.post("/arm/pose")
    async def arm_pose(pose: ArmPose) -> ArmStatus:
        check_speed_for_arm()
        arm_controller.move_to(pose.name)
        return arm_controller.status()

    @app.post("/arm/hold")
    async def arm_hold() -> ArmStatus:
        arm_controller.hold()
        return arm_controller.status()

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the rover daemon (simulated drive and arm).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    uvicorn.run(create_app(SimulatedDrive(), SimulatedArm()), host=args.host, port=args.port)
