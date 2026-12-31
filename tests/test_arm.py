import itertools

import httpx
import pytest
from fastapi.testclient import TestClient

from crawlrover.hub.app import create_app as create_hub
from crawlrover.protocol import ArmAngles, ArmJog
from crawlrover.rover.arm import POSES, ArmController, SimulatedArm, is_clear
from crawlrover.rover.drive import SimulatedDrive
from crawlrover.rover.service import create_app


class Bench:
    """A controller on a hand-driven clock."""

    def __init__(self):
        self.now = 0.0
        self.arm = SimulatedArm()
        self.controller = ArmController(self.arm, clock=lambda: self.now)

    def run(self, command, seconds=30.0):
        """Repeat a command, as the web page does while a button is held."""
        for _ in range(round(seconds / 0.05)):
            command()
            self.tick()

    def tick(self, seconds=0.05):
        self.now += seconds
        self.controller.update()


@pytest.mark.parametrize("start,end", list(itertools.permutations(POSES, 2)))
def test_every_pose_is_reachable_from_every_other(start, end):
    bench = Bench()
    bench.run(lambda: bench.controller.move_to(start))
    bench.run(lambda: bench.controller.move_to(end))
    assert bench.arm.angles == POSES[end]
    assert not bench.controller.status().blocked


def test_holds_position_when_commands_stop():
    bench = Bench()
    bench.run(lambda: bench.controller.move_to("forward"), seconds=2)
    for _ in range(10):
        bench.tick()
    held = bench.arm.angles
    assert held not in (POSES["folded"], POSES["forward"])
    for _ in range(40):
        bench.tick()
    assert bench.arm.angles == held


def test_late_update_does_not_jump():
    bench = Bench()
    bench.controller.move_to("forward")
    bench.tick(0.4)
    assert bench.arm.angles.shoulder >= 180 - 1.5


def test_jog_stops_at_joint_limit():
    bench = Bench()
    bench.run(lambda: bench.controller.jog(ArmJog(joint="pan", direction=1)))
    assert bench.arm.angles.pan == 90


def test_jog_into_the_deck_is_blocked():
    bench = Bench()
    bench.run(lambda: bench.controller.move_to("look_down"))
    bench.run(lambda: bench.controller.jog(ArmJog(joint="shoulder", direction=-1)))
    assert is_clear(bench.arm.angles)
    assert bench.arm.angles.shoulder > -10
    assert bench.controller.status().blocked


def test_camera_may_not_hit_the_arm_base():
    tucked = ArmAngles(base=0, shoulder=35, elbow=-150, wrist=0, pan=0)
    assert is_clear(tucked)
    assert not is_clear(tucked.model_copy(update={"wrist": -60.0}))


def test_low_arm_may_not_swing_sideways():
    low = POSES["look_down"]
    assert is_clear(low)
    assert not is_clear(low.model_copy(update={"base": 45.0}))
    assert is_clear(POSES["folded"].model_copy(update={"base": 45.0}))


def test_rejects_angles_outside_limits():
    with pytest.raises(ValueError):
        ArmAngles(base=0, shoulder=200, elbow=0, wrist=0, pan=0)


def test_speed_and_arm_rules_reach_the_operator():
    fast = {"speed_mps": 1.0, "turn_radps": 0}
    rover = create_app(SimulatedDrive(), SimulatedArm())
    # The hub reaches the rover in-process, so run the rover's own loop as well.
    with (
        TestClient(rover) as direct,
        TestClient(create_hub("http://rover", httpx.ASGITransport(app=rover))) as hub,
    ):
        assert hub.post("/api/drive", json=fast).status_code == 200
        refused = hub.post("/api/arm/pose", json={"name": "forward"})
        assert refused.status_code == 409
        assert "Slow down" in refused.json()["detail"]

        hub.post("/api/stop")
        assert hub.post("/api/arm/pose", json={"name": "forward"}).status_code == 200
        for _ in range(200):
            if not direct.get("/arm/status").json()["folded"]:
                break
        else:
            pytest.fail("arm never moved")
        refused = hub.post("/api/drive", json=fast)
        assert refused.status_code == 409
        assert "Fold the arm" in refused.json()["detail"]
        assert hub.post("/api/arm/hold").json()["moving"] is False
