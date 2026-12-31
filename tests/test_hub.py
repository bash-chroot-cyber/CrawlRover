import httpx
from fastapi.testclient import TestClient

from crawlrover.hub.app import create_app
from crawlrover.rover.arm import SimulatedArm
from crawlrover.rover.drive import SimulatedDrive
from crawlrover.rover.service import create_app as create_rover


def test_drive_and_stop_reach_the_rover():
    drive = SimulatedDrive()
    transport = httpx.ASGITransport(app=create_rover(drive, SimulatedArm()))
    with TestClient(create_app("http://rover", transport)) as client:
        client.post("/api/drive", json={"speed_mps": 0.3, "turn_radps": 1})
        assert drive.motion.speed_mps == 0.3
        assert client.post("/api/stop").json()["speed_mps"] == 0


def test_reports_unreachable_rover():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    with TestClient(create_app("http://rover", httpx.MockTransport(refuse))) as client:
        assert client.get("/api/status").status_code == 502


def test_serves_web_interface():
    with TestClient(create_app("http://rover")) as client:
        assert "crawlrover" in client.get("/").text
