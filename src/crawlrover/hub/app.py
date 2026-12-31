"""The operator's hub: serves the web interface and relays commands to the rover."""

import argparse
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from crawlrover.protocol import ArmJog, ArmPose, ArmStatus, DriveCommand, RoverStatus

INDEX = Path(__file__).parent / "static" / "index.html"


def create_app(rover_url: str, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    rover = httpx.AsyncClient(base_url=rover_url, timeout=1.0, transport=transport)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with rover:
            yield

    app = FastAPI(title="crawlrover hub", lifespan=lifespan)

    async def call_rover(method: str, path: str, body: dict | None = None) -> dict:
        try:
            response = await rover.request(method, path, json=body)
            if response.status_code == 409:  # A safety rule refused it: tell the operator why.
                raise HTTPException(409, response.json()["detail"])
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise HTTPException(502, "Rover unreachable or returned an error") from error
        return response.json()

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(INDEX)

    @app.get("/api/status")
    async def status() -> RoverStatus:
        return RoverStatus(**await call_rover("GET", "/status"))

    @app.post("/api/drive")
    async def drive(command: DriveCommand) -> RoverStatus:
        return RoverStatus(**await call_rover("POST", "/drive", command.model_dump()))

    @app.post("/api/stop")
    async def stop() -> RoverStatus:
        return RoverStatus(**await call_rover("POST", "/stop"))

    @app.get("/api/arm/status")
    async def arm_status() -> ArmStatus:
        return ArmStatus(**await call_rover("GET", "/arm/status"))

    @app.post("/api/arm/jog")
    async def arm_jog(jog: ArmJog) -> ArmStatus:
        return ArmStatus(**await call_rover("POST", "/arm/jog", jog.model_dump()))

    @app.post("/api/arm/pose")
    async def arm_pose(pose: ArmPose) -> ArmStatus:
        return ArmStatus(**await call_rover("POST", "/arm/pose", pose.model_dump()))

    @app.post("/api/arm/hold")
    async def arm_hold() -> ArmStatus:
        return ArmStatus(**await call_rover("POST", "/arm/hold"))

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the operator hub.")
    parser.add_argument("--rover-url", default="http://127.0.0.1:8001")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(create_app(args.rover_url), host=args.host, port=args.port)
