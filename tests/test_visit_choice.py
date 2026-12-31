"""Visitor choices, execution results and bounded model roles are distinct."""

import json
import pytest
from alienqa.llm import load_config
from alienqa.visits import analysis, engine, report
from alienqa.visits.spec import digest
from test_simulated_visits import CONFIG, FakeBrowser, decide, fake_provider, spec


def exercise(tmp_path, monkeypatch, result, label="More", terminal=False, path="run"):
    d = tmp_path / path
    data = spec(tmp_path)
    data.update(
        schema_version=2,
        personas=[dict(name="Private", mode="general")],
        evaluation=dict(
            question="unseen objective",
            interpret=True,
            indicators=[
                dict(event="submit_intent", label=label),
                dict(event="clicked", label=label),
            ],
        ),
    )
    cfg = load_config(CONFIG)
    sent = []

    class Local(FakeBrowser):
        def act(self, decision, frame):
            before = json.loads((d / "state.json").read_text())["visitors"][0]["frames"][0]
            assert before["result"] == "planned" and before["decision"] == decision
            assert before["selected"] == label and before["decision"]["expected"] == "See a receipt"
            super().act(decision, frame)
            return result

    def reply(messages):
        body = json.loads(messages[-1]["content"][0]["text"])
        sent.append((messages[0]["content"], body))
        if "question" in body:
            return dict(support=[1], counter=[], interpretation="Unclear", limitation="No proof")
        if "trace" in body:
            return dict(observed="One screen", uncertain="Unknown", frames=[1], changes=[])
        if terminal or body["frame"] > 1:
            return decide(next="May act later")
        return decide("click", 1, expected="See a receipt")

    fake_provider(monkeypatch, reply)
    engine.create(d, data, "en", cfg)
    state = engine.execute(d, cfg, Local)
    return d, state, sent


@pytest.mark.parametrize("result", ["submit_intent", "transfer_intent", "external_intent"])
def test_choice_is_not_a_completed_action(tmp_path, monkeypatch, result):
    d, state, sent = exercise(tmp_path, monkeypatch, result)
    assert state["status"] == "done" and state["attempts"] == 3
    system, visitor = sent[0]
    assert "submit" not in system.lower() and "send" not in system.lower()
    assert "ask for help" not in system.lower()
    assert "unseen objective" not in json.dumps(sent[:2])
    assert not visitor["recent"] and not visitor["discoveries"]
    assert "intercept" not in str(sent[0]).lower()
    assert "disjoint" in sent[2][0]
    for _, data in sent[1:]:
        row = data["trace"][0]
        assert row["choice"] == "click" and row["execution"] == "intercepted"
        assert row["action"] is None and row["target"] == "More"
        assert row["expected"] == "See a receipt" and row["outcome"] == result
        assert "reported_exit" not in row
    p = state["visitors"][0]
    assert p["signals"][0]["frames"] == ([1] if result == "submit_intent" else [])
    assert not p["signals"][1]["frames"]
    assert state["actor_prompt_hash"] == digest(engine.ACTOR)
    report.save_report(d)
    raw = json.loads((d / "assessment.json").read_text())
    assert raw["visitors"][0]["interceptions"] == [
        {"frame": 1, "event": result, "choice": "click", "target": "More"}
    ]
    assert "See a receipt" not in json.dumps(raw)
    assert "Intercepted" in (d / "visits.html").read_text()
    assert raw["actor_prompt_hash"] == state["actor_prompt_hash"]


def test_exit_and_stale_choices_stay_separate(tmp_path, monkeypatch):
    for effect, terminal, tag in (
        ("clicked", True, "voluntary_exit"),
        ("stale_target", False, "unconfirmed"),
        ("clicked", False, "performed"),
    ):
        d, state, sent = exercise(tmp_path, monkeypatch, effect, terminal=terminal, path=tag)
        v = state["visitors"][0]
        row = analysis.trace_of(v)[0]
        assert row["execution"] == tag
        assert row["choice"] == ("finish" if terminal else "click")
        assert row["action"] == ("click" if tag == "performed" else None)
        assert ("reported_exit" in row) == terminal
        assert analysis.assessment(*report.load(d))["visitors"][0]["interceptions"] == []
        assert not v["signals"][0]["frames"]
    f = v["frames"][0]
    for effect in ("time_budget", "action_limit"):
        row = analysis.trace_of({"frames": [dict(f, result=effect)]})[0]
        assert row["execution"] == "limit" and row["choice"] is None
        assert row["action"] is None and not row["target"] and not row["expected"]


def test_changed_actor_is_detected_before_any_request(tmp_path, monkeypatch):
    d = tmp_path / "queued"
    cfg = load_config(CONFIG)
    fake_provider(monkeypatch, lambda _: pytest.fail("No requests permitted"))
    engine.create(d, spec(tmp_path), "en", cfg)
    monkeypatch.setattr(engine, "ACTOR", engine.ACTOR + " Changed")
    with pytest.raises(ValueError, match="changed"):
        engine.execute(d, cfg, FakeBrowser)


def test_prompt_comparison_and_integrity(tmp_path, monkeypatch):
    d, st, _ = exercise(tmp_path, monkeypatch, "submit_intent")
    monkeypatch.setattr(engine, "ACTOR", engine.ACTOR + " Variant")
    other, _, _ = exercise(tmp_path, monkeypatch, "submit_intent", path="next")
    assert "Visitor instructions differ" in report.render(other, d)
    st["actor_prompt_hash"] = "modified"
    (d / "state.json").write_text(json.dumps(st))
    with pytest.raises(ValueError, match="evidence changed"):
        report.load(d)


def test_pre_fingerprint_assessment_can_still_be_read(tmp_path, monkeypatch):
    d, st, _ = exercise(tmp_path, monkeypatch, "clicked")
    st.pop("actor_prompt_hash")
    st["evidence_hash"] = analysis.evidence_hash(st)
    st["assessment_hash"] = analysis.assessment_hash(st)
    (d / "state.json").write_text(json.dumps(st))
    assert "Same profile" in report.render(d, d)
    other, _, _ = exercise(tmp_path, monkeypatch, "clicked", path="other")
    assert "Visitor instructions differ" in report.render(other, d)
    assert "Visitor instruction digest" not in report.render(d)
