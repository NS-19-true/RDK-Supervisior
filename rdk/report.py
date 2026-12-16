"""Error report: rank the student's own mistakes and write a readable summary.

Counting and ranking are plain code (testable, cheap). The AI only writes
the friendly summary paragraph, with a template fallback.
"""
from __future__ import annotations

import html
import time
from collections import defaultdict

from . import llm
from .watchers import CONCEPTS, concept_title as title
from .store import Store

# How much each signal adds to a concept's "needs revision" score.
W_OCCURRENCE = 1.0     # each time the mistake happened
W_MINUTE = 0.5         # each minute it cost before it was fixed
W_ANSWER = 1.5         # student had to open the answer
W_UNFIXED = 1.0        # never fixed in that session
W_REPEAT = 1.0         # appeared again in a later session (a habit forming)
RECENT_BOOST = 1.5     # mistakes from the latest session count more
REVISED_FACTOR = 0.3   # mistakes made before the student passed a challenge on that concept


def _fmt_dur(s: float | None) -> str:
    if not s:
        return "–"
    return f"{s / 60:.1f} min" if s >= 60 else f"{s:.0f} s"


def build_report_data(store: Store, student_id: int) -> dict:
    everything = store.mistakes(student_id)
    # Mistakes inside a revision challenge are the traps it set on purpose;
    # they are reported as challenge attempts, not counted as new mistakes.
    mistakes = [m for m in everything if m["source"] == "session"]
    sessions = [s for s in store.sessions(student_id) if s["kind"] == "practice"]
    latest = max((m["session_id"] for m in mistakes), default=None)
    prev = store.last_report(student_id)
    prev_at = prev["created_at"] if prev else 0.0
    all_challenges = store.challenges(student_id)
    passed = [(set(ch["concepts"]), ch["passed_at"]) for ch in all_challenges if ch["status"] == "passed"]

    def revised_at(concept: str, after: float = 0.0) -> float | None:
        times = [t for cs, t in passed if concept in cs and t and t > after]
        return min(times) if times else None

    per: dict[str, dict] = defaultdict(lambda: {
        "occurrences": 0, "time_s": 0.0, "answers_opened": 0, "unfixed": 0,
        "sessions": set(), "since_last_report": 0, "score": 0.0, "examples": [],
        "last_seen": 0.0})
    for m in mistakes:
        c = per[m["concept"]]
        c["last_seen"] = max(c["last_seen"], m["first_seen_at"])
        boost = RECENT_BOOST if m["session_id"] == latest else 1.0
        if revised_at(m["concept"], after=m["first_seen_at"]):
            boost *= REVISED_FACTOR
        c["occurrences"] += m["occurrences"]
        c["time_s"] += m["time_to_fix_s"] or 0.0
        c["answers_opened"] += m["answer_opened"]
        c["unfixed"] += 0 if m["fixed_at"] else 1
        c["sessions"].add(m["session_id"])
        if m["first_seen_at"] >= prev_at:
            c["since_last_report"] += m["occurrences"]
        c["score"] += boost * (W_OCCURRENCE * m["occurrences"]
                               + W_MINUTE * (m["time_to_fix_s"] or 0) / 60
                               + W_ANSWER * m["answer_opened"]
                               + W_UNFIXED * (0 if m["fixed_at"] else 1))
        c["examples"].append({
            "mistake_id": m["id"], "rule": m["rule"], "fn": m["fn"], "channel": m["channel"],
            "title": m["evidence"],
            "evidence": m["evidence"], "when": m["first_seen_at"], "fixed": bool(m["fixed_at"]),
            "answer_opened": bool(m["answer_opened"]), "code": m["code"], "kind": m["kind"],
            "source": m["source"]})
    for c in per.values():
        c["score"] += W_REPEAT * max(0, len(c["sessions"]) - 1)

    concepts = []
    for name, c in per.items():
        last_pass = max((t for cs, t in passed if name in cs and t), default=None)
        concepts.append({
            "revised": bool(last_pass and last_pass > c["last_seen"]),
            "concept": name, "title": title(name), "kind": CONCEPTS.get(name, {}).get("kind", "?"),
            "occurrences": c["occurrences"], "time_s": round(c["time_s"], 1),
            "answers_opened": c["answers_opened"], "unfixed": c["unfixed"],
            "sessions": len(c["sessions"]), "since_last_report": c["since_last_report"],
            "score": round(c["score"], 2), "examples": c["examples"][-3:]})
    concepts.sort(key=lambda c: -c["score"])

    # Improvement: concepts flagged in the previous report and their trend since.
    improvement = []
    if prev:
        for old in prev["data"].get("top_concepts", []):
            now_c = next((c for c in concepts if c["concept"] == old["concept"]), None)
            new_count = now_c["since_last_report"] if now_c else 0
            improvement.append({"concept": old["concept"], "title": title(old["concept"]),
                                "before": old["occurrences"], "since": new_count,
                                "improved": new_count < max(1, old["since_last_report"] or old["occurrences"])})
    challenges = [{"id": ch["id"], "concepts": ch["concepts"], "status": ch["status"],
                   "passed_at": ch["passed_at"],
                   "trap_mistakes": sum(1 for m in everything if m["source"] == "challenge"
                                        and m["first_seen_at"] >= ch["created_at"]
                                        and (not ch["passed_at"] or m["first_seen_at"] <= ch["passed_at"]))}
                  for ch in all_challenges]

    return {
        "generated_at": time.time(),
        "sessions_total": len(sessions),
        "mistakes_total": sum(c["occurrences"] for c in concepts),
        "top_concepts": concepts[:3],
        "concepts": concepts,
        "most_frequent": sorted(concepts, key=lambda c: -c["occurrences"])[:3],
        "most_time": sorted(concepts, key=lambda c: -c["time_s"])[:3],
        "needed_answer": [c for c in concepts if c["answers_opened"]][:3],
        "improvement": improvement,
        "challenges": challenges,
    }


_SYSTEM = """You write a short, warm, honest progress note (max 90 words) for a
university robotics beginner, based on their own mistake statistics. Mention the
top 1-2 concepts to revise, praise any improvement, and encourage them to do the
attached revision challenge before their next session. No lists, no markdown."""


def summarize(data: dict, student_name: str, use_ai: bool = True) -> tuple[str, str]:
    top = data["top_concepts"]
    if not top or all(c["revised"] for c in data["concepts"]):
        if top:
            return (f"Well done, {student_name}! You revised every mistake from your earlier sessions "
                    "and none of them came back. Start something new next session.", "template")
        return (f"Great work, {student_name}! No mistakes were recorded since your last report. "
                "Keep going — try something new in your next session.", "template")
    if use_ai:
        facts = {"name": student_name,
                 "top": [{k: c[k] for k in ("title", "occurrences", "time_s", "answers_opened", "sessions")}
                         for c in top],
                 "improvement": data["improvement"]}
        ans = llm.complete(_SYSTEM, str(facts), timeout=25)
        if ans and 20 < len(ans.text) < 900:
            return ans.text.strip(), f"ai:{ans.provider}"
    first = top[0]
    s = (f"Hi {student_name}, your most important topic to revise is "
         f"{first['title'].lower()}: it happened {first['occurrences']} time(s) and cost you "
         f"{_fmt_dur(first['time_s'])}")
    s += " — and you needed to open the answer." if first["answers_opened"] else "."
    if len(top) > 1:
        s += f" Next is {top[1]['title'].lower()}."
    better = [i["title"].lower() for i in data["improvement"] if i["improved"]]
    if better:
        s += f" You improved on {', '.join(better)} since last time — well done!"
    revised = [c["title"].lower() for c in data["concepts"] if c["revised"]]
    if revised:
        s += f" You already revised {', '.join(revised)} in a challenge."
    if any(not c["revised"] for c in data["concepts"]):
        s += " Do the revision challenge below before your next session so these don't become habits."
    return s, "template"


def render_html(data: dict, summary: str, student_name: str, challenge: dict | None) -> str:
    e = html.escape

    def row(c):
        revised = " ✅ revised" if c["revised"] else ""
        return (f"<tr><td>{e(c['title'])}{revised}</td><td>{e(c['kind'])}</td><td>{c['occurrences']}</td>"
                f"<td>{_fmt_dur(c['time_s'])}</td><td>{c['answers_opened']}</td>"
                f"<td>{c['sessions']}</td><td><b>{c['score']}</b></td></tr>")

    rows = "".join(row(c) for c in data["concepts"]) or "<tr><td colspan=7>No mistakes recorded.</td></tr>"
    examples = ""
    for c in data["top_concepts"]:
        for ex in c["examples"][-1:]:
            when = time.strftime("%b %d %H:%M", time.localtime(ex["when"]))
            where = f"in <code>{e(ex['fn'])}()</code>" if ex["fn"] else "on the hardware"
            examples += (f"<li><b>{e(c['title'])}</b> — {when}, {where}: {e(ex['evidence'] or '')}"
                         f"{'' if ex['fixed'] else ' <i>(not fixed)</i>'}"
                         f"{' <i>(answer opened)</i>' if ex['answer_opened'] else ''}</li>")
    improvement = "".join(
        f"<li>{e(i['title'])}: {i['before']} before → {i['since']} since "
        f"{'✅ improved' if i['improved'] else '⚠️ still happening'}</li>" for i in data["improvement"])
    ch_html = ""
    if challenge:
        ch_html = challenge_html(challenge["spec"])
    return f"""<!DOCTYPE html><html><body style="font-family:Arial,sans-serif;max-width:720px;margin:auto;color:#222">
<h1 style="color:#1e5aa8">RDK revision report — {e(student_name)}</h1>
<p style="font-size:15px;background:#f3f6fb;padding:12px;border-radius:8px">{e(summary)}</p>
<p>Sessions so far: {data['sessions_total']} · mistakes recorded: {data['mistakes_total']}</p>
<h2>What to revise (ranked)</h2>
<table border=1 cellpadding=6 cellspacing=0 style="border-collapse:collapse;font-size:13px">
<tr style="background:#eee"><th>Concept</th><th>Type</th><th>Times</th><th>Time cost</th><th>Answer opened</th><th>Sessions</th><th>Score</th></tr>
{rows}</table>
<p style="font-size:12px;color:#666">Score = times × {W_OCCURRENCE} + minutes × {W_MINUTE} + answers opened × {W_ANSWER} + unfixed × {W_UNFIXED} + extra sessions × {W_REPEAT} (latest session × {RECENT_BOOST}).</p>
<h2>Your own examples</h2><ul>{examples or '<li>None</li>'}</ul>
{'<h2>Since your last report</h2><ul>' + improvement + '</ul>' if improvement else ''}
{_challenge_history(data)}
{ch_html}
</body></html>"""


def challenge_html(spec: dict) -> str:
    """The challenge as it appears in the email: the sketch with every ___
    highlighted, and the wiring blanks."""
    e = html.escape
    code = e(spec["sketch"]).replace("___", '<b style="background:#fde68a;padding:0 3px">___</b>')
    wiring = "".join(f"<li>{e(q['q']).replace('___', '<b>___</b>')}</li>" for q in spec.get("wiring", []))
    return (f"<h2>🧩 Your revision challenge: {e(spec['title'])}</h2>"
            f"<p><b>Replace every ___ with your code.</b> {e(spec['intro'])}</p>"
            f"<pre style=\"background:#f6f8fb;padding:12px;border-radius:8px;font-size:12px;overflow:auto\">{code}</pre>"
            + (f"<h3>Wiring — fill in the blanks</h3><ul>{wiring}</ul>" if wiring else "")
            + "<p>Open the RDK dashboard and press <b>Start challenge</b>. You pass when the robot does what "
              "every GOAL says — there is no answer sheet to match.</p>")


def _challenge_history(data: dict) -> str:
    if not data["challenges"]:
        return ""
    items = []
    for c in data["challenges"]:
        names = ", ".join(title(x).lower() for x in c["concepts"])
        if c["status"] == "passed":
            outcome = "✅ passed"
        else:
            outcome = c["status"]
        items.append(f"<li>Challenge #{c['id']} ({html.escape(names)}): {outcome}</li>")
    return f"<h2>Revision challenges</h2><ul>{''.join(items)}</ul>"


def render_text(data: dict, summary: str, challenge: dict | None) -> str:
    lines = [summary, "", "What to revise:"]
    for i, c in enumerate(data["top_concepts"], 1):
        lines.append(f" {i}. {c['title']} — {c['occurrences']}x, {_fmt_dur(c['time_s'])}, "
                     f"answer opened {c['answers_opened']}x")
    if challenge:
        spec = challenge["spec"]
        lines += ["", f"Revision challenge: {spec['title']}", "Replace every ___ with your code. " + spec["intro"],
                  "", spec["sketch"]]
        if spec.get("wiring"):
            lines += ["Wiring — fill in the blanks:"] + [f" - {q['q']}" for q in spec["wiring"]]
    return "\n".join(lines)
