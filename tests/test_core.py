"""Fast checks without running a sketch: the kit, the sketch reader, the
protocol, and the robot's judgement on made-up samples."""
from rdk.protocol import parse_line
from rdk.sketch import blanks_left, goal_kind, line_weights, read
from rdk.watchers import watch_bal, watch_car_move, wheel_checks
from rdk.wiring import FULL_SPEED, Bench, commanded, line_reads, mpu_ok, wheels
from rdk import config

FWD = {5: 200, 7: 255, 8: 0, 6: 200, 9: 255, 10: 0}


def test_protocol_lines():
    assert parse_line("#RDK1 FN t=10 fn=goLeft").fields["fn"] == "goLeft"
    assert parse_line("hello").kind == "TEXT"


def test_kit_drives_both_wheels_when_fully_wired():
    l, r, v = wheels(FWD, Bench("car"))
    assert l > 0.3 and r > 0.3 and v < 7.6
    assert commanded(FWD) == (200 / 255, 200 / 255)
    assert 0.5 < FULL_SPEED <= 1


def test_unplugged_wires_and_flat_battery():
    assert wheels(FWD, Bench("car", {"nano.GND1>drv.GND"}))[:2] == (0, 0)
    l, r, _ = wheels(FWD, Bench("car", {"drv.OUT1>ml.M+"}))
    assert l == 0 and r > 0
    assert wheels(FWD, Bench("car", battery_v=5.0))[0] < wheels(FWD, Bench("car"))[0] / 2
    assert line_reads([1, 1, 1, 1, 1], Bench("lf", {"nano.A1>ir.S2"})) == [1, 0, 1, 1, 1]
    assert line_reads([1] * 5, Bench("lf", {"nano.5V>ir.VCC"})) == [0] * 5
    assert mpu_ok(Bench("bal")) and not mpu_ok(Bench("bal", {"nano.A4>mpu.SDA"}))


def test_bench_ignores_wires_from_other_projects():
    b = Bench.from_dict({"project": "car", "unplugged": ["nano.A4>mpu.SDA", "nano.GND1>drv.GND"]})
    assert b.unplugged == {"nano.GND1>drv.GND"}


def test_sketch_reader_finds_goals_settings_and_blanks():
    sk = read(config.PROJECTS["car"][1].read_text())
    assert [f.name for f in sk.goals] == ["goForward", "goLeft", "goRight", "stopCar"]
    assert sk.functions["goLeft"].kind == "left" and sk.settings["SPEED"] == 200
    assert line_weights(read(config.PROJECTS["lf"][1].read_text())) == [-2, -1, 0, 1, 2]
    assert goal_kind("bring the robot to a halt") == "stop"
    assert blanks_left("// replace ___\nx = ___;") == 1


def _car_samples(fn, cl, cr):
    return [{"fn": fn, "age": 1.0, "cl": cl, "cr": cr, "ol": cl, "or": cr, "el": cl, "er": cr, "vload": 6.9}] * 20


def test_car_goal_mismatch_and_match():
    sk = read(config.PROJECTS["car"][1].read_text())
    found, covers = watch_car_move(sk, "goLeft", _car_samples("goLeft", 0.78, 0.78))
    assert found[0].id == "code:goLeft" and found[0].concept == "turn-direction"
    assert "turn" in found[0].text and "IN1" not in found[0].text      # a hint, not the answer
    found, covers = watch_car_move(sk, "goLeft", _car_samples("goLeft", -0.78, 0.78))
    assert not found and covers("code:goLeft", {}) and not covers("code:goRight", {})


def test_wheel_checks_need_evidence():
    assert wheel_checks([]) is None
    dead = [{"ol": 0, "or": 0, "el": .5, "er": .5, "vload": 7.6}] * 20
    assert wheel_checks(dead)[0].id == "hw:nowheels"
    weak = [{"ol": .1, "or": .1, "el": .5, "er": .5, "vload": 5.5}] * 20
    assert wheel_checks(weak)[0].id == "hw:battery"


def test_balancer_wrong_way_is_code_frozen_sensor_is_hardware():
    sk = read(config.PROJECTS["bal"][1].read_text())
    wrong = [{"th": 5 + i, "push": -100, "vload": 6.9, "sensor_ok": True} for i in range(40)]
    assert watch_bal(sk, wrong, fell=True)[0][0].id == "code:push-sign"
    frozen = [{"th": 5 + i, "push": 0, "vload": 7.6, "sensor_ok": False} for i in range(40)]
    assert watch_bal(sk, frozen, fell=True)[0][0].id == "hw:mpu"


def test_world_steps_before_the_sketch_says_anything():
    """The physics can run before the first "#RDK1 FN" line arrives (a race on slower machines)."""
    from rdk.world import World
    for p in ("car", "lf", "bal"):
        w = World(p)
        for _ in range(20):
            w.step(0.005, {}, Bench(p), None)
        assert w.samples
