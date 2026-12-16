"""Error log -> report -> "Replace ___" challenge -> email."""
import email
import time

import pytest

from rdk import config
from rdk.challenge import build, check_wiring_answer, create_challenge
from rdk.report import build_report_data
from rdk.revision import due_students, run_revision
from rdk.sketch import blanks_left
from rdk.store import Store


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTBOX_DIR", tmp_path / "outbox")
    for k in ("RDK_SMTP_HOST", "RDK_SMTP_USER", "RDK_SMTP_PASS"):
        monkeypatch.delenv(k, raising=False)
    return Store(tmp_path / "t.sqlite")


def add(store, sid, sess, concept, rule, project="car", *, t=30, opened=0, fixed=True, kind="code"):
    return store.record_mistake(
        student_id=sid, session_id=sess, fingerprint=f"{project}:{rule}", rule=rule, kind=kind,
        concept=concept, fn="f", channel=project, line=1, evidence=rule, hint_question="q",
        hint_answer="a", hint_source="robot", first_seen_at=time.time(),
        fixed_at=time.time() if fixed else None, time_to_fix_s=t, answer_opened=opened, source="session")


def test_ranking_uses_frequency_time_and_answers(store):
    s = store.get_or_create_student("Mina", "mina@example.com")
    s1 = store.start_session(s["id"])
    add(store, s["id"], s1, "stopping", "code:stopCar", t=20)
    add(store, s["id"], s1, "turn-direction", "code:goLeft", t=400, opened=1)
    data = build_report_data(store, s["id"])
    assert data["top_concepts"][0]["concept"] == "turn-direction"


def test_challenge_blanks_only_what_was_wrong(store):
    s = store.get_or_create_student("Ravi")
    s1 = store.start_session(s["id"])
    add(store, s["id"], s1, "turn-direction", "code:goLeft")
    ch = create_challenge(store, s["id"])
    spec = ch["spec"]
    assert spec["project"] == "car" and spec["levels"] == {"turn-direction": 1}
    assert blanks_left(spec["sketch"]) == 4                 # one turn function, four IN pins
    assert {b["concept"] for b in spec["blanks"]} == {"turn-direction"}
    assert "void turnRight" in spec["sketch"] and "goLeft" not in spec["sketch"]   # a new context
    assert "SPEED);  analogWrite(RDK_ENB, SPEED)" in spec["sketch"]           # the rest is written


def test_a_pattern_gets_more_blanks(store):
    s = store.get_or_create_student("Lin")
    for _ in range(2):
        sess = store.start_session(s["id"])
        add(store, s["id"], sess, "turn-direction", "code:goLeft")
        store.end_session(sess)
    spec = create_challenge(store, s["id"])["spec"]
    assert spec["levels"] == {"turn-direction": 2} and blanks_left(spec["sketch"]) == 8


def test_each_project_has_blank_templates():
    lf = build("lf", {"sensor-weights": 1, "steering-sign": 1}, [])
    assert "{ ___, -1, 0, 1, ___ }" in lf["sketch"] and "BASE_SPEED ___ STEER" in lf["sketch"]
    bal = build("bal", {"angle-units": 1, "feedback-sign": 1}, ["i2c-wiring"])
    assert "rdk.___()" in bal["sketch"] and "rdk.drive(___, ___)" in bal["sketch"]
    ch = {"spec": bal}
    assert check_wiring_answer(ch, "i2c-sda", " a4 ") and not check_wiring_answer(ch, "i2c-sda", "A5")


def test_filled_challenge_compiles(tmp_path):
    from rdk.simboard import compile_sketch
    spec = build("car", {"turn-direction": 2, "stopping": 1}, [])
    code, i = [], 0
    for line in spec["sketch"].split("\n"):
        if not line.lstrip().startswith("//"):
            while "___" in line:
                line = line.replace("___", spec["blanks"][i]["answer"], 1)
                i += 1
        code.append(line)
    f = tmp_path / "c.cpp"
    f.write_text("\n".join(code))
    assert i == len(spec["blanks"]) and compile_sketch(f).ok


def test_full_revision_emails_the_blank_sketch(store):
    s = store.get_or_create_student("Mina", "mina@example.com")
    s1 = store.start_session(s["id"])
    add(store, s["id"], s1, "feedback-sign", "code:push-sign", project="bal", fixed=False)
    add(store, s["id"], s1, "i2c-wiring", "hw:mpu", project="bal", kind="hw")
    store.end_session(s1)
    r = run_revision(store, s["id"])
    assert r["challenge"]["spec"]["project"] == "bal"
    assert r["challenge"]["spec"]["wiring"]
    eml = next((config.OUTBOX_DIR).glob("*.eml"))
    msg = email.message_from_bytes(eml.read_bytes())
    names = [p.get_filename() for p in msg.walk() if p.get_filename()]
    assert any(n.endswith(".cpp") for n in names)
    html = open(r["html_path"]).read()
    assert "Replace every ___ with your code" in html and "rdk.drive(" in html


def test_scheduler_picks_students_before_next_session(store):
    s = store.get_or_create_student("Ana", "ana@example.com")
    s1 = store.start_session(s["id"])
    store.end_session(s1)
    store.update_student(s["id"], next_session_at=time.time() + 3600)
    assert [x["name"] for x in due_students(store)] == ["Ana"]
