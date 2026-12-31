"""Offline, disjoint role inputs, sealed observations and operator-defined signals."""

import json

import pytest

from alienqa.llm import load_config
from alienqa.visits import engine
from alienqa.visits.report import load, render, save_report
from alienqa.visits.spec import study
from test_simulated_visits import CONFIG, FakeBrowser, decide, fake_provider, spec


def trial(tmp_path, *, interpret=True):
    data = spec(tmp_path)
    data.update(
        schema_version=2,
        title="private-arm",
        fragment="private-route",
        evaluation=dict(
            question="private-question",
            interpret=interpret,
            indicators=[
                dict(event="clicked", label="More"),
                dict(event="transfer_intent", label=""),
            ],
        ),
    )
    data["personas"] = [
        dict(name="private-label", role="Reader", mode="general"),
        dict(
            name="second",
            mode="situated",
            role="Editor",
            context="own-context",
            terms="own-term",
            intent="own-purpose",
        ),
    ]
    return data


def blind():
    return dict(
        observed="Looked at a detail",
        uncertain="Cannot infer a decision",
        frames=[1],
        changes=[
            dict(
                dimension="understanding",
                basis="self_report",
                reading="New information mentioned",
                frames=[1, 2],
            )
        ],
    )


def reading():
    return dict(
        support=[1],
        counter=[2],
        interpretation="Looked further, then left",
        limitation="A choice is unknown",
    )


def respond(messages):
    body = messages[1]["content"]
    x = json.loads(body[0]["text"])
    if "question" in x:
        return reading()
    if "trace" in x:
        return blind()
    if x["frame"] == 1:
        return decide("click", 1, expected="See details", aim="Explore")
    return decide(learned="Saw details", question="What else?", next="Think about it")


def run(tmp_path, monkeypatch, data, response=respond, browser=FakeBrowser, label="trial"):
    cfg = load_config(CONFIG)
    dest = tmp_path / label
    fake_provider(monkeypatch, response)
    engine.create(dest, data, "en", cfg)
    state = engine.execute(dest, cfg, browser)
    return dest, state


def test_roles_and_frozen_order(tmp_path, monkeypatch):
    data = trial(tmp_path)
    calls = []

    class Isolated(FakeBrowser):
        def __init__(self, settings, profile, document):
            assert set(settings) == {"browser", "target", "fragment"}
            assert set(profile) == {"width", "height", "terms"}
            super().__init__(settings, profile, document)

        def observe(self):
            view, png, frame = super().observe()
            view["private"] = "server-note"
            view["controls"][0]["binding"] = "selector-note"
            return view, png, frame

    def intercept(messages):
        body = messages[1]["content"]
        text = json.dumps(messages)
        x = json.loads(body[0]["text"])
        assert not any(
            s in text
            for s in (
                "private-arm",
                "private-label",
                "private-route",
                "server-note",
                "selector-note",
                "own-term",
            )
        )
        if "trace" in x:
            assert "control_changes" not in x["trace"][0]
            changes = x["trace"][1]["control_changes"]
            assert changes["appeared"] == ["Less"] and changes["disappeared"] == ["More"]
        if "question" in x:
            calls.append("value")
            saved = json.loads((tmp_path / "trial/state.json").read_text())
            assert saved["evidence_hash"] and all(p["stop"] == "finish" for p in saved["visitors"])
            assert x["question"] == "private-question" and x["signals"][0]["frames"] == [1]
            assert "Looked at a detail" not in text and len(body) == 1
        elif "trace" in x:
            calls.append("blind")
            assert "private-question" not in text and len(body) == 1
            assert x["trace"][0]["expected"] == "See details"
            assert x["trace"][1]["learned"] == "Saw details"
        else:
            calls.append("visitor")
            assert len(body) == 2 and "private-question" not in text and "indicators" not in text
            assert "Looked at a detail" not in text and "mode" not in x["profile"]
            if x["frame"] == 1:
                assert not x["discoveries"] and not x["recent"]
            assert ("own-context" in text) == (x["profile"]["role"] == "Editor")
            return respond(messages)
        assert "own-context" not in text and "own-purpose" not in text and "profile" not in x
        return respond(messages)

    path, state = run(tmp_path, monkeypatch, data, intercept, Isolated)
    assert calls == ["visitor", "visitor", "blind"] * 2 + ["value"] * 2, state
    assert state["attempts"] == 8 and state["status"] == "done"
    for p in state["visitors"]:
        assert p["attempts"] == 4 and p["value"]["support"] == [1]
        assert p["signals"][0]["status"] == "observed"
        assert p["signals"][1]["status"] == "not_observed"
        assert p["review"]["changes"][0]["frames"] == [1, 2]
    assert load(path)[0] == state
    save_report(path)
    report = (path / "visits.html").read_text()
    assert "private-question" in report and "New information mentioned" in report
    assert "Looked further" in report and "A choice is unknown" in report
    assert "Newly visible controls" in report


def test_changing_only_operator_inputs_preserves_requests(tmp_path, monkeypatch):
    logs = []
    for i in (1, 2):
        data = trial(tmp_path, interpret=False)
        data["title"] += str(i)
        data["evaluation"]["question"] += str(i)
        data["evaluation"]["indicators"][0]["label"] = "More" if i == 1 else "Never"
        sent = []

        def track(messages):
            sent.append(messages)
            return respond(messages)

        dest, state = run(tmp_path, monkeypatch, data, track, label=str(i))
        assert state["attempts"] == 6
        assert state["visitors"][0]["signals"][0]["frames"] == ([1] if i == 1 else [])
        logs.append(sent)
    assert logs[0] == logs[1]
    assert "Different research criteria" in render(dest, tmp_path / "1")


def test_v1_is_not_relabelled_and_v2_rejects_leaks(tmp_path):
    old = spec(tmp_path)
    assert "mode" not in study(old)["personas"][0] and "evaluation" not in study(old)
    with pytest.raises(ValueError):
        study(dict(old, evaluation={}))
    data = trial(tmp_path)
    assert study(study(data)) == study(data)
    for change in (
        {"context": "private"},
        {"intent": "specific"},
        {"terms": "hidden"},
        {"mode": "invented"},
        {"score": 2},
    ):
        with pytest.raises(ValueError):
            study(dict(data, personas=[dict(data["personas"][0], **change)]))
    e = data["evaluation"]
    for invalid in (
        None,
        [],
        dict(e, question=" "),
        dict(e, interpret=1),
        dict(e, prompt="bad"),
        dict(e, indicators=[{"event": "click", "label": "A"}]),
        dict(e, indicators=[{"event": "clicked", "label": ""}]),
        dict(e, indicators=e["indicators"] * 2),
        dict(e, indicators=[], interpret=False),
    ):
        with pytest.raises(ValueError):
            study(dict(data, evaluation=invalid))


@pytest.mark.parametrize("field", ["result", "review", "signals", "value"])
def test_modified_evidence_does_not_support_a_report(tmp_path, monkeypatch, field):
    path, state = run(tmp_path, monkeypatch, trial(tmp_path))
    v = state["visitors"][0]
    if field == "result":
        v["frames"][0]["result"] = "transfer_intent"
    else:
        v[field] = []
    (path / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="changed"):
        render(path)


def test_value_limit_does_not_steal_visit_budget(tmp_path, monkeypatch):
    path, state = run(tmp_path, monkeypatch, dict(trial(tmp_path), max_calls=6))
    assert state["status"] == "partial" and state["attempts"] == 6
    for p in state["visitors"]:
        assert p["review"] and p["stop"] == "finish" and p["signals"][0]["frames"] == [1]
        assert "call_budget" in p["value_error"] and "value" not in p
    assert "call_budget" in render(path)


def test_unbound_claims_rejected_without_erasing_actions(tmp_path, monkeypatch):
    def invalid(messages):
        row = respond(messages)
        if "support" in row:
            row["support"] = [99]
        if "changes" in row:
            row["changes"][0]["frames"] = [0]
        return row

    path, state = run(tmp_path, monkeypatch, trial(tmp_path), invalid)
    assert state["status"] == "partial"
    assert all(
        "review_error" in p and "value_error" in p and p["signals"][0]["frames"] == [1]
        for p in state["visitors"]
    )
    assert "Looked further" not in render(path)


def test_legacy_visitor_without_rubric_limits_and_old_observer(tmp_path, monkeypatch):
    data = spec(tmp_path)
    path, state = run(tmp_path, monkeypatch, data)
    assert "assessment_hash" not in state
    assert not (path / "assessment.json").exists()
    assert "Unclassified" in render(path)
    assert "Business value assessment" not in render(path)
    cfg = load_config(CONFIG)
    cfg.roles["behavior"] = cfg.roles["judge"]
    cfg.roles["value_evaluator"] = cfg.roles["judge"]
    dest = tmp_path / "custom"
    engine.create(dest, trial(tmp_path), "zh", cfg)
    result = engine.execute(dest, cfg, FakeBrowser)
    assert result["status"] == "done"
    roles = [json.loads(p.read_text())["role"] for p in (dest / "llm/calls").glob("*.json")]
    assert roles.count("behavior") == roles.count("value_evaluator") == 2
    assert "支持线索" in render(dest)


def test_isolation_fail_closed_and_mode_separation(tmp_path, monkeypatch):
    from alienqa.visits.analysis import actor_profile, visible_screen, indicator_evidence
    from alienqa.ui import create_ui_app

    assert actor_profile(
        {"mode": "general", "role": "A", "secret": "B", "terms": "C", "intent": "D"}
    ) == {"role": "A"}
    with pytest.raises(ValueError):
        visible_screen({"controls": [{"options": [{"internal": "bad"}]}]})
    app = create_ui_app(CONFIG, str(tmp_path / "settings"), str(tmp_path / "runs"))
    root = app.config["visits_root"]
    name = "a" * 32
    data = trial(tmp_path, interpret=False)
    data["personas"] += [
        dict(name="Directed", mode="assigned", intent="Try a task"),
        dict(name="Back", mode="returning", context="Previous visit"),
    ]
    path, state = run(tmp_path, monkeypatch, data, label=str(root / name))
    save_report(path)
    summary = json.loads((path / "assessment.json").read_text())
    assert set(summary["by_mode"]) == {"general", "situated", "assigned", "returning"}
    assert all(s[0]["observed"] == 1 for s in summary["by_mode"].values())
    assert app.test_client().get("/visits/" + name + "/assessment").json == summary
    assert "own-purpose" not in json.dumps(summary)
    assert "observed" in render(path, path).lower()
    frame = state["visitors"][0]["frames"][0]
    item = dict(label="More", event="clicked")
    frame["view"]["controls"].append(dict(label="More", id=2))
    assert indicator_evidence({"stop": "finish", "frames": [frame]}, item)["status"] == "ambiguous"
    frame["result"] = "action_limit"
    assert (
        indicator_evidence({"stop": "action_limit", "frames": [frame]}, item)["status"]
        == "incomplete"
    )
    frame["result"] = "external_intent"
    assert indicator_evidence(
        {"stop": "external_intent", "frames": [frame]}, dict(event="external_intent", label="")
    )["frames"] == [1]


def test_partial_visit_and_unattempted_actions(tmp_path, monkeypatch):
    data = dict(trial(tmp_path), max_calls=1)
    dest, state = run(tmp_path, monkeypatch, data)
    assert state["attempts"] == 1
    assert state["visitors"][0]["value_error"] == "incomplete_visit"
    save_report(dest)
    results = json.loads((dest / "assessment.json").read_text())
    assert results["by_mode"]["general"][0]["observed"] == 1
    assert results["by_mode"]["general"][1]["incomplete"] == 1
    assert results["by_mode"]["situated"][0]["not_started"] == 1


def test_rejected_evidence_types(tmp_path):
    from alienqa.visits.analysis import validate_changes, validate_value, seal, verify_evidence

    trace = [{"frame": 1, "action": None, "reported_exit": "partial"}]
    for change in (
        {"basis": "action", "frames": [1], "dimension": "ability", "reading": "claim"},
        {"basis": "self_report", "frames": [1], "dimension": "score", "reading": "claim"},
    ):
        with pytest.raises(ValueError):
            validate_changes([change], trace)
    with pytest.raises(ValueError):
        validate_changes({}, trace)
    with pytest.raises(ValueError):
        validate_value(dict(reading(), counter=[1]), trace)
    with pytest.raises(ValueError):
        validate_value(dict(reading(), limitation=""), trace)
    with pytest.raises(ValueError):
        seal({"visitors": [{"stop": "running"}]}, {})
    with pytest.raises(ValueError):
        verify_evidence({"status": "done"}, {"question": "missing"})


def test_record_exposure_separately_from_action(tmp_path, monkeypatch):
    data = trial(tmp_path, interpret=False)
    data["evaluation"]["indicators"] += [
        dict(event="clicked", label="Less"),
        dict(event="selected", label="Unseen"),
    ]
    path, state = run(tmp_path, monkeypatch, data)
    indicators = state["visitors"][0]["signals"]
    assert indicators[0]["available_frames"] == [1]
    assert indicators[2]["available_frames"] == [2] and indicators[2]["status"] == "not_observed"
    assert indicators[3]["available_frames"] == [] and indicators[3]["status"] == "unavailable"
    assert "Label not seen" in render(path)


def test_private_mutation_before_start_refused(tmp_path, monkeypatch):
    fake_provider(monkeypatch, lambda _: pytest.fail("Attempted to run a modified visit"))
    data = trial(tmp_path)
    cfg = load_config(CONFIG)
    path = tmp_path / "run"
    state = engine.create(path, data, "en", cfg)
    state["visitors"][0]["frames"].append({"number": 0, "decision": {"aim": "prior answer"}})
    (path / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="changed"):
        engine.execute(path, cfg, FakeBrowser)


def test_no_change_inferred_from_one_frame():
    from alienqa.visits.analysis import validate_changes

    trace = [dict(frame=i, action="click", self_report="I saw a list") for i in (1, 2)]
    for basis in ("action", "self_report"):
        for refs in ([1], [2, 1], [2, 2]):
            with pytest.raises(ValueError):
                validate_changes(
                    [dict(basis=basis, dimension="interest", reading="Changed", frames=refs)], trace
                )
        validate_changes(
            [dict(basis=basis, dimension="interest", reading="Changed", frames=[1, 2])], trace
        )


def test_entry_point_is_distinct_from_discovery(tmp_path, monkeypatch):
    from alienqa.visits.analysis import entry_kind

    data = trial(tmp_path, interpret=False)
    left, _ = run(tmp_path, monkeypatch, data, label="first")
    save_report(left)
    result = json.loads((left / "assessment.json").read_text())
    assert result["entry"] == "fragment" and "private-route" not in json.dumps(result)
    assert "Preset fragment" in render(left)
    data["fragment"] = ""
    right, _ = run(tmp_path, monkeypatch, data, label="second")
    assert "Different starting points" in render(right, left)
    assert entry_kind(data) == "document"
    for last, kind in (
        ("", "url_root"),
        ("/", "url_root"),
        ("/sub", "url_route"),
        ("/?x=1", "url_route"),
    ):
        assert entry_kind(dict(data, target="https://example.org" + last)) == kind


def test_cli_previews_cost_and_exports_assessment(tmp_path, monkeypatch, capsys):
    from alienqa.visits import __main__ as cli

    data = trial(tmp_path)
    source = tmp_path / "input.json"
    source.write_text(json.dumps(data))
    fake_provider(monkeypatch, respond)
    monkeypatch.setattr(cli, "execute", lambda path, cfg: engine.execute(path, cfg, FakeBrowser))
    assert cli.main([str(source)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["evaluation"] == "actions_and_model" and summary["planned_interpretations"] == 2
    assert "private-question" not in str(summary)
    assert (
        cli.main([str(source), "--run", "--config", CONFIG, "--output", str(tmp_path / "archive")])
        == 0
    )
    file = next((tmp_path / "archive").glob("*/assessment.json"))
    assert str(file) in capsys.readouterr().out
    data["evaluation"]["interpret"] = False
    source.write_text(json.dumps(data))
    assert cli.main([str(source)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["evaluation"] == "actions" and summary["planned_interpretations"] == 0


def test_visible_feedback_is_bounded_and_omits_private_fields():
    from alienqa.visits.analysis import control_changes

    def frame(entries):
        return dict(view=dict(controls=entries))

    start = dict(
        label="Daily", role="checkbox", checked=False, terms=["private term"], binding="private"
    )
    after = dict(start, checked=True)
    prior, current = frame([start]), frame([after])
    changes = control_changes(prior, current)
    assert changes["states"] == [
        {"label": "Daily", "field": "checked", "before": False, "after": True}
    ]
    assert "private" not in json.dumps(changes)
    assert not control_changes(prior, frame([after, after]))["states"]
    assert not control_changes(prior, frame([dict(after, role="switch")]))["states"]
    many = frame([dict(label=str(n)) for n in range(11)])
    truncated = control_changes(prior, many)
    assert truncated["truncated"] and len(truncated["appeared"]) == 4
    assert not control_changes(prior, prior)["truncated"]
