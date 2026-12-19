"""The hardware supervisor (rdk hardware) against the pretend ESP32: the real
serial path through a pseudo-terminal, the real checks."""
import time

import pytest

pytest.importorskip("serial")

from rdk.hw.irservo import side_of
from rdk.hw.session import STARTER, HwSupervisor


def test_rule():
    assert side_of([1, 1, 0, 0, 0]) == "left"
    assert side_of([1, 0, 0, 0, 0]) == "left"
    assert side_of([0, 1, 1, 0, 0]) == "middle"
    assert side_of([0, 0, 1, 0, 0]) == "middle"
    assert side_of([0, 0, 0, 1, 1]) == "right"
    assert side_of([0, 0, 0, 0, 0]) is None and side_of([1] * 5) is None


@pytest.fixture
def hw(tmp_path):
    said = []
    s = HwSupervisor(tmp_path, said.append, fake=True)
    s.said = said
    s.start()
    s.start_session("Tester")
    for _ in range(50):
        if s.proj.raw is not None:
            break
        time.sleep(0.1)
    s.fake.set(line=[1] * 5); time.sleep(0.4); s.calibrate("white")
    s.fake.set(line=[0] * 5); time.sleep(0.4); s.calibrate("black")
    yield s
    s.link.stop()


def _walk(s, seconds=6):
    for pat in ([1, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 1]):
        s.fake.set(line=pat)
        time.sleep(seconds / 3)


def ids(s, kind=None):
    return {m["id"] for m in s.said if m.get("type") == "say" and m.get("id") and (kind is None or m["kind"] == kind)}


def test_starter_is_clean(hw):
    hw.uploaded(STARTER.read_text())
    time.sleep(2)
    _walk(hw)
    assert not ids(hw), ids(hw)
    assert set(hw.proj.verdicts) == {"left", "middle", "right"}


def test_code_mistakes(hw):
    src = STARTER.read_text()
    bad = (src.replace("{25, 33, 32, 35, 34}", "{25, 32, 33, 35, 26}")
              .replace("SERVO_PIN  = 19", "SERVO_PIN  = 18")
              .replace("servo.write(180)", "servo.write(0)"))
    hw.uploaded(bad)
    time.sleep(2.5)
    _walk(hw)
    got = ids(hw)
    assert {"code:pins:missing", "code:pins:extra", "code:servopin", "code:angle:left"} <= got, got
    # fix it all: every one of them is announced as fixed
    hw.uploaded(src)
    time.sleep(2.5)
    _walk(hw)
    fixed = {m["fixed_id"] for m in hw.said if m.get("kind") == "ok"}
    assert got <= fixed, (got, fixed)


def test_polarity_and_order(hw):
    src = STARTER.read_text()
    hw.uploaded(src.replace("LIT = LOW", "LIT = HIGH").replace("{25, 33, 32, 35, 34}", "{33, 25, 32, 35, 34}"))
    time.sleep(2.5)
    _walk(hw)
    got = ids(hw)
    assert {"code:polarity", "code:order"} <= got, got


def test_loose_wire_and_power(hw):
    hw.fake.set(loose=[33]); time.sleep(2.5)
    assert "hw:wire:33" in ids(hw, "hw")
    hw.fake.set(loose=[25, 32, 33]); time.sleep(2.5)
    assert "hw:irpower" in ids(hw, "hw")
    hw.fake.set(loose=[]); time.sleep(2.5)
    fixed = {m["fixed_id"] for m in hw.said if m.get("kind") == "ok"}
    assert {"hw:wire:33", "hw:irpower"} <= fixed
