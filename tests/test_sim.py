"""The real thing: compile the student's sketch with g++, run it on the
simulated robot in real time, and check what the robot says. Slow (a few
seconds each) because the robot has to actually do something first."""
import shutil
import time

import pytest

from rdk import config
from rdk.session import Supervisor
from rdk.store import Store

pytestmark = pytest.mark.skipif(not shutil.which("g++"), reason="needs g++")


def run(project, seconds, swaps=(), bench=None):
    said = []
    sup = Supervisor(Store(), lambda m: said.append(m) if m["type"] == "say" else None)
    sup.start_session("pytest")
    sup.select_project(project)
    code = config.PROJECTS[project][1].read_text()
    for a, b in swaps:
        assert a in code
        code = code.replace(a, b)
    if bench:
        sup.set_bench(bench)
    assert sup.run(code)["ok"]
    time.sleep(seconds)
    sup.stop()
    return [m.get("id") or m["kind"] for m in said], sup


def test_working_car_says_nothing():
    assert run("car", 7)[0] == []


def test_car_turn_mistake_is_found_from_behaviour():
    bad = ("void goLeft() {\n  RDK_FN();\n  digitalWrite(RDK_IN1, LOW);   digitalWrite(RDK_IN2, HIGH)",
           "void goLeft() {\n  RDK_FN();\n  digitalWrite(RDK_IN1, HIGH);  digitalWrite(RDK_IN2, LOW)")
    assert "code:goLeft" in run("car", 6, [bad])[0]


def test_unplugged_ground_is_hardware():
    assert run("car", 5, bench={"unplugged": ["nano.GND1>drv.GND"]})[0] == ["hw:nowheels"]


def test_line_follower_reversed_weights():
    ids, _ = run("lf", 14, [("{ -2, -1, 0, 1, 2 }", "{ 2, 1, 0, -1, -2 }")])
    assert "code:steer-away" in ids


def test_balancer_stands_and_finds_a_wrong_sign():
    ids, sup = run("bal", 10)
    assert ids == []
    ids, _ = run("bal", 5, [("float push  = KP", "float push  = -KP")])
    assert "code:push-sign" in ids


def test_robot_is_quiet_after_an_edit_until_run():
    said = []
    sup = Supervisor(Store(), lambda m: said.append(m) if m["type"] == "say" else None)
    sup.start_session("pytest-quiet")
    sup.select_project("car")
    code = config.PROJECTS["car"][1].read_text()
    sup.run(code)
    time.sleep(0.5)
    sup.edited(code.replace("digitalWrite(RDK_IN3, HIGH);  digitalWrite(RDK_IN4, LOW);   // right wheel\n  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);\n}\n\n// GOAL: turn the car right",
                            "digitalWrite(RDK_IN3, LOW);  digitalWrite(RDK_IN4, LOW);   // right wheel\n  analogWrite(RDK_ENA, SPEED);  analogWrite(RDK_ENB, SPEED);\n}\n\n// GOAL: turn the car right"))
    assert sup.stale
    sup.set_bench({"unplugged": ["nano.GND1>drv.GND"]})     # even a real fault is not judged while stale
    time.sleep(5)
    sup.stop()
    assert said == []


def test_blanks_are_refused_before_compiling():
    sup = Supervisor(Store(), lambda m: None)
    sup.start_session("pytest-blank")
    r = sup.run("void setup() { int x = ___; }\nvoid loop() {}")
    assert not r["ok"] and "___" in r["error"]
