"""The rover daemon's HTTP API."""

import argparse
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import uvicorn
from fastapi import FastAPI

from crawlrover.protocol import DriveCommand, RoverStatus
from crawlrover.rover.controller import MotionController
from crawlrover.rover.drive import Drive, SimulatedDrive

LINK_CHECK_INTERVAL_S = 0.05


def create_app(drive: Drive) -> FastAPI:
    controller = MotionController(drive)

    async def watch_link() -> None:
        while True:
            controller.check_link()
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
        controller.command(command)
        return controller.status()

    @app.post("/stop")
    async def stop() -> RoverStatus:
        controller.stop()
        return controller.status()

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the rover daemon (simulated drive).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    uvicorn.run(create_app(SimulatedDrive()), host=args.host, port=args.port)
