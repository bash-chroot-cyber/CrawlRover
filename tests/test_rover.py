import time

import pytest
from fastapi.testclient import TestClient

from crawlrover.protocol import DriveCommand
from crawlrover.rover.arm import SimulatedArm
from crawlrover.rover.controller import MotionController
from crawlrover.rover.drive import SimulatedDrive
from crawlrover.rover.service import create_app

FORWARD = {"speed_mps": 0.3, "turn_radps": 0}


def test_stops_only_after_link_goes_quiet():
    now = 0.0
    drive = SimulatedDrive()
    controller = MotionController(drive, timeout_s=0.5, clock=lambda: now)
    controller.command(DriveCommand(**FORWARD))

    now = 0.4
    controller.check_link()
    assert drive.motion.speed_mps == 0.3

    now = 0.5
    controller.check_link()
    assert drive.motion.speed_mps == 0
    assert not controller.status().link_ok


def test_running_service_stops_itself_when_commands_cease():
    drive = SimulatedDrive()
    with TestClient(create_app(drive, SimulatedArm())) as client:
        assert client.post("/drive", json=FORWARD).json()["speed_mps"] == 0.3
        deadline = time.monotonic() + 3
        while drive.motion.speed_mps and time.monotonic() < deadline:
            time.sleep(0.02)
        assert drive.motion.speed_mps == 0


def test_stop_endpoint():
    drive = SimulatedDrive()
    with TestClient(create_app(drive, SimulatedArm())) as client:
        client.post("/drive", json=FORWARD)
        client.post("/stop")
        assert drive.motion.speed_mps == 0


@pytest.mark.parametrize("speed", ["3", "-3", "NaN", "Infinity"])
def test_rejects_unsafe_speed(speed):
    drive = SimulatedDrive()
    with TestClient(create_app(drive, SimulatedArm()), raise_server_exceptions=False) as client:
        response = client.post(
            "/drive",
            content=f'{{"speed_mps": {speed}, "turn_radps": 0}}',
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code >= 400
        assert drive.motion.speed_mps == 0
